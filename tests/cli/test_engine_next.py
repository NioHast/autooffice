"""Tes flag ``--engine``, penerusan ``--keep``/``--out``, dan adaptor package."""

from pathlib import Path

import pytest

from autooffice.cli import CliError
from autooffice.cli.build import build_markdown
from autooffice.cli.main import build_parser, main
from autooffice.cli.next_engine import DocumentPackageAdapter
from autooffice.docx.command import DocxResult
from autooffice.docx_next import package as package_module
from autooffice.docx_next.config.schema import DocumentConfig
from autooffice.docx_next.document import Document
from autooffice.docx_next.engine import pipeline
from autooffice.docx_next.errors import PipelineError

REPORT_NAME = "Laporan Uji"


def _markdown(tmp_path: Path) -> Path:
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'title: "Uji Engine"\n'
        'author: "Penulis"\n'
        f'report_name: "{REPORT_NAME}"\n'
        "structure: assignment\n"
        "format: undip-msi\n"
        "captions:\n"
        "  table:\n"
        '    label: "Tabel"\n'
        "  figure:\n"
        '    label: "Gambar"\n'
        "titles:\n"
        '  toc: "DAFTAR ISI"\n'
        "---\n\n"
        "# Pendahuluan\n\nTeks pendahuluan.\n",
        encoding="utf-8",
    )
    return source


def _install_pipeline(
    monkeypatch: pytest.MonkeyPatch,
    *,
    write_output: bool = True,
    write_intermediate: bool = True,
    error: Exception | None = None,
) -> list[dict[str, object]]:
    """Pasang pipeline palsu yang mencatat argumen dan menulis artefak sintetis."""
    calls: list[dict[str, object]] = []

    def fake_run(
        source: str | Path,
        output: str | Path,
        package: object,
        options: object | None = None,
    ) -> pipeline.PipelineResult:
        destination = Path(output)
        calls.append(
            {
                "source": Path(source),
                "output": destination,
                "package": package,
                "options": options,
            }
        )
        if error is not None:
            raise error
        intermediate = destination.with_name(f"{destination.stem}.pandoc.docx")
        if write_intermediate:
            intermediate.write_bytes(b"PK pandoc")
        if write_output:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(b"PK docx")
        return pipeline.PipelineResult(
            document=Document(source="", front_matter={}, body_start=0),
            config=DocumentConfig(),
            reference=Path("reference.docx"),
            intermediate=intermediate,
            output=destination,
            command=("pandoc",),
            manifest=destination.parent / "build.json",
        )

    monkeypatch.setattr(pipeline, "run_pipeline", fake_run)
    return calls


def _install_build_docx(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Pasang API DOCX lama yang mencatat input dan menulis artefak sintetis."""
    calls: list[Path] = []

    def fake_build_docx(
        *,
        input: Path,
        out: Path | None = None,
        terms: bool = False,
        keep_intermediate: bool = False,
    ) -> DocxResult:
        del out, terms, keep_intermediate
        calls.append(input)
        docx = input.parent / f"{REPORT_NAME}.docx"
        docx.write_bytes(b"PK docx lama")
        return DocxResult(
            docx=docx,
            manifest=None,
            terms=None,
            warnings=(),
            workspace=None,
        )

    def fail_pipeline(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("pipeline baru tidak boleh dipanggil")

    monkeypatch.setattr("autooffice.docx.command.build_docx", fake_build_docx)
    monkeypatch.setattr(pipeline, "run_pipeline", fail_pipeline)
    return calls


@pytest.mark.parametrize("engine", ["legacy", "next"])
def test_build_parser_accepts_engine_value(engine: str) -> None:
    args = build_parser().parse_args(["build", "document.md", "--engine", engine])

    assert args.engine == engine


def test_build_parser_defaults_to_legacy_engine() -> None:
    args = build_parser().parse_args(["build", "document.md"])

    assert args.engine == "legacy"


def test_unknown_engine_is_rejected(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)

    assert main(["build", str(source), "--target", "docx", "--engine", "turbo"]) == 2
    assert "engine tidak valid" in capsys.readouterr().err


def test_engine_next_calls_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    calls = _install_pipeline(monkeypatch)

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 0

    output = tmp_path / f"{REPORT_NAME}.docx"
    assert len(calls) == 1
    assert calls[0]["source"] == source
    assert calls[0]["output"] == output
    assert isinstance(calls[0]["package"], DocumentPackageAdapter)
    options = calls[0]["options"]
    assert isinstance(options, pipeline.PipelineOptions)
    assert options.keep is False
    assert f"[OK] Keluaran: {output}" in capsys.readouterr().out


def test_engine_legacy_calls_build_docx(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _markdown(tmp_path)
    calls = _install_build_docx(monkeypatch)

    assert main(["build", str(source), "--target", "docx", "--engine", "legacy"]) == 0
    assert calls == [source]


def test_engine_next_forwards_out_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _markdown(tmp_path)
    calls = _install_pipeline(monkeypatch)
    out = tmp_path / "hasil"

    assert (
        main(["build", str(source), "--target", "docx", "--engine", "next", "--out", str(out)]) == 0
    )

    assert calls[0]["output"] == out / f"{REPORT_NAME}.docx"
    assert (out / f"{REPORT_NAME}.docx").is_file()


def test_engine_next_keep_preserves_intermediate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    calls = _install_pipeline(monkeypatch)
    intermediate = tmp_path / f"{REPORT_NAME}.pandoc.docx"

    assert main(["build", str(source), "--target", "docx", "--engine", "next", "--keep"]) == 0

    assert intermediate.is_file()
    options = calls[0]["options"]
    assert isinstance(options, pipeline.PipelineOptions)
    assert options.keep is True
    assert f"intermediate dipertahankan: {intermediate}" in capsys.readouterr().out


def test_engine_next_without_keep_removes_intermediate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch)

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 0
    assert not (tmp_path / f"{REPORT_NAME}.pandoc.docx").exists()


def test_engine_next_cleanup_failure_reports_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch)

    def fail_unlink(_path: Path, *_args: object, **_kwargs: object) -> None:
        raise OSError("akses ditolak")

    monkeypatch.setattr(Path, "unlink", fail_unlink)

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 0
    assert "intermediate tidak dapat dihapus" in capsys.readouterr().err


def test_engine_next_dry_run_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    calls = _install_pipeline(monkeypatch)

    assert main(["build", str(source), "--target", "docx", "--engine", "next", "--dry-run"]) == 0

    output = capsys.readouterr().out
    assert calls == []
    assert "[RENCANA] target: docx" in output
    assert str(tmp_path / f"{REPORT_NAME}.docx") in output
    assert not (tmp_path / f"{REPORT_NAME}.docx").exists()


def test_engine_next_dry_run_keep_lists_intermediate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch)

    assert (
        main(["build", str(source), "--target", "docx", "--engine", "next", "--keep", "--dry-run"])
        == 0
    )

    assert f"{REPORT_NAME}.pandoc.docx" in capsys.readouterr().out


def test_engine_next_pipeline_error_becomes_cli_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch, error=PipelineError("PIPELINE-PANDOC", "pandoc gagal"))

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 1
    error = capsys.readouterr().err
    assert "PIPELINE-PANDOC" in error
    assert "Traceback" not in error


def test_engine_next_missing_artifact_is_cli_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch, write_output=False)

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 1
    assert "tidak menghasilkan DOCX" in capsys.readouterr().err


def test_engine_next_invalid_front_matter_becomes_cli_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "document.md"
    source.write_text(
        f'---\nreport_name: "{REPORT_NAME}"\nunknown_key: true\n---\n\n# Pendahuluan\n',
        encoding="utf-8",
    )

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 1
    assert "CONFIG-UNKNOWN-KEY" in capsys.readouterr().err


def test_engine_next_requires_report_name(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "document.md"
    source.write_text("---\ntitle: Tanpa Nama\n---\n\n# Pendahuluan\n", encoding="utf-8")

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 2
    assert "report_name" in capsys.readouterr().err


def test_keep_with_legacy_engine_is_rejected(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)

    assert main(["build", str(source), "--target", "docx", "--keep"]) == 2
    assert "--keep" in capsys.readouterr().err


def test_engine_next_rejects_deck_input(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    deck = tmp_path / "deck.yaml"
    deck.write_text("schema: autooffice.deck/v1\n", encoding="utf-8")

    assert main(["build", str(deck), "--target", "pptx", "--engine", "next"]) == 2
    assert "--engine next" in capsys.readouterr().err


def test_terms_with_engine_next_is_rejected(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)

    assert main(["build", str(source), "--target", "docx", "--engine", "next", "--terms"]) == 2
    assert "--terms" in capsys.readouterr().err


def test_build_markdown_rejects_unknown_engine(tmp_path: Path) -> None:
    source = _markdown(tmp_path)

    with pytest.raises(CliError, match="engine tidak valid") as error:
        build_markdown(source, ("docx",), engine="turbo")

    assert error.value.code == "CLI-ENGINE"
    assert error.value.exit_code == 2


def test_engine_next_invalid_yaml_becomes_cli_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "document.md"
    source.write_text('---\nreport_name: "Laporan"\n\n# Tanpa penutup\n', encoding="utf-8")

    assert main(["build", str(source), "--target", "docx", "--engine", "next"]) == 1
    assert "DOCUMENT-FRONT-MATTER" in capsys.readouterr().err


def test_engine_next_dry_run_requires_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    monkeypatch.setattr(pipeline, "run_pipeline", None)

    assert main(["build", str(source), "--target", "docx", "--engine", "next", "--dry-run"]) == 1
    assert "pipeline engine next tidak tersedia" in capsys.readouterr().err


def test_package_adapter_delegates_to_document_package(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[tuple[str, object]] = []

    class _FakePackage:
        def save(self, path: str | Path) -> None:
            events.append(("save", Path(path)))

    loaded = _FakePackage()

    def fake_load(path: str | Path) -> _FakePackage:
        events.append(("open", Path(path)))
        return loaded

    def fake_apply(package: object, roles: object) -> None:
        events.append(("sections", (package, tuple(roles))))

    def fake_verify(package: object) -> None:
        events.append(("verify", package))

    monkeypatch.setattr(package_module.DocumentPackage, "load", fake_load)
    monkeypatch.setattr(package_module, "apply_sections", fake_apply)
    monkeypatch.setattr(package_module, "verify_or_raise", fake_verify)

    adapter = DocumentPackageAdapter()
    adapter.open(tmp_path / "raw.docx")
    adapter.apply_sections(["body"])
    adapter.verify()
    adapter.save(tmp_path / "final.docx")

    assert events == [
        ("open", tmp_path / "raw.docx"),
        ("sections", (loaded, ("body",))),
        ("verify", loaded),
        ("save", tmp_path / "final.docx"),
    ]


def test_package_adapter_requires_open() -> None:
    adapter = DocumentPackageAdapter()

    with pytest.raises(CliError, match="belum dibuka"):
        adapter.verify()
