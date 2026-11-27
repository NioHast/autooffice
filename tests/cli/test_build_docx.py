"""Tes jalur build DOCX tunggal: parser, ``--keep``/``--out``, dan adaptor package."""

from pathlib import Path

import pytest

from autooffice.cli import CliError
from autooffice.cli.build import build_markdown
from autooffice.cli.docx_build import DocumentPackageAdapter
from autooffice.cli.main import build_parser, main
from autooffice.docx import package as package_module
from autooffice.docx.config.schema import DocumentConfig
from autooffice.docx.document import Document
from autooffice.docx.engine import pipeline
from autooffice.docx.errors import PipelineError
from autooffice.docx.paths import intermediate_path

REPORT_NAME = "Laporan Uji"


def _markdown(tmp_path: Path, report_name: str = REPORT_NAME) -> Path:
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'title: "Uji Engine"\n'
        'author: "Penulis"\n'
        f'report_name: "{report_name}"\n'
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
        intermediate = intermediate_path(destination)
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


@pytest.mark.parametrize("flag", ["--engine", "--terms", "--keep-intermediate"])
def test_build_parser_rejects_removed_flags(flag: str) -> None:
    with pytest.raises(SystemExit) as error:
        build_parser().parse_args(["build", "document.md", flag, "value"])

    assert error.value.code == 2


def test_build_parser_keeps_documented_flags() -> None:
    args = build_parser().parse_args(
        ["build", "document.md", "--target", "docx", "--out", "hasil", "--keep", "--dry-run"]
    )

    assert args.target == "docx"
    assert args.out == Path("hasil")
    assert args.keep is True
    assert args.dry_run is True
    assert not hasattr(args, "engine")


def test_build_calls_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    calls = _install_pipeline(monkeypatch)

    assert main(["build", str(source), "--target", "docx"]) == 0

    output = tmp_path / f"{REPORT_NAME}.docx"
    assert len(calls) == 1
    assert calls[0]["source"] == source
    assert calls[0]["output"] == output
    assert isinstance(calls[0]["package"], DocumentPackageAdapter)
    options = calls[0]["options"]
    assert isinstance(options, pipeline.PipelineOptions)
    assert options.keep is False
    printed = capsys.readouterr().out
    assert f"[OK] Keluaran: {output}" in printed
    assert f"[OK] Keluaran: {tmp_path / 'build.json'}" in printed


def test_build_forwards_out_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _markdown(tmp_path)
    calls = _install_pipeline(monkeypatch)
    out = tmp_path / "hasil"

    assert main(["build", str(source), "--target", "docx", "--out", str(out)]) == 0

    assert calls[0]["output"] == out / f"{REPORT_NAME}.docx"
    assert (out / f"{REPORT_NAME}.docx").is_file()


@pytest.mark.parametrize("report_name", ["Laporan Uji", "Tugas.akhir", "Tugas akhir"])
def test_build_keep_preserves_intermediate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    report_name: str,
) -> None:
    source = _markdown(tmp_path, report_name)
    calls = _install_pipeline(monkeypatch)
    intermediate = intermediate_path(tmp_path / f"{report_name}.docx")

    assert main(["build", str(source), "--target", "docx", "--keep"]) == 0

    assert intermediate.is_file()
    options = calls[0]["options"]
    assert isinstance(options, pipeline.PipelineOptions)
    assert options.keep is True
    assert f"intermediate dipertahankan: {intermediate}" in capsys.readouterr().out


@pytest.mark.parametrize("report_name", ["Laporan Uji", "Tugas.akhir", "Tugas akhir"])
def test_build_without_keep_removes_intermediate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    report_name: str,
) -> None:
    source = _markdown(tmp_path, report_name)
    _install_pipeline(monkeypatch)
    intermediate = intermediate_path(tmp_path / f"{report_name}.docx")

    assert main(["build", str(source), "--target", "docx"]) == 0
    assert not intermediate.exists()


def test_build_cleanup_failure_reports_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch)

    def fail_unlink(_path: Path, *_args: object, **_kwargs: object) -> None:
        raise OSError("akses ditolak")

    monkeypatch.setattr(Path, "unlink", fail_unlink)

    assert main(["build", str(source), "--target", "docx"]) == 0
    assert "intermediate tidak dapat dihapus" in capsys.readouterr().err


def test_build_dry_run_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    calls = _install_pipeline(monkeypatch)

    assert main(["build", str(source), "--target", "docx", "--dry-run"]) == 0

    output = capsys.readouterr().out
    assert calls == []
    assert "[RENCANA] target: docx" in output
    assert str(tmp_path / f"{REPORT_NAME}.docx") in output
    assert str(tmp_path / "build.json") in output
    assert not (tmp_path / f"{REPORT_NAME}.docx").exists()


@pytest.mark.parametrize("report_name", ["Laporan Uji", "Tugas.akhir", "Tugas akhir"])
def test_build_dry_run_keep_lists_intermediate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    report_name: str,
) -> None:
    source = _markdown(tmp_path, report_name)
    _install_pipeline(monkeypatch)
    intermediate = intermediate_path(tmp_path / f"{report_name}.docx")

    assert main(["build", str(source), "--target", "docx", "--keep", "--dry-run"]) == 0

    assert f"intermediate dipertahankan: {intermediate}" in capsys.readouterr().out


def test_pipeline_error_becomes_cli_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch, error=PipelineError("PIPELINE-PANDOC", "pandoc gagal"))

    assert main(["build", str(source), "--target", "docx"]) == 1
    error = capsys.readouterr().err
    assert "PIPELINE-PANDOC" in error
    assert "Traceback" not in error


def test_pipeline_error_notes_are_printed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    error = PipelineError("PIPELINE-COMMIT", "commit DOCX gagal")
    error.add_note("state output tidak konsisten: rollback manifest gagal")
    _install_pipeline(monkeypatch, error=error)

    assert main(["build", str(source), "--target", "docx"]) == 1
    stderr = capsys.readouterr().err
    assert "PIPELINE-COMMIT" in stderr
    assert "state output tidak konsisten" in stderr
    assert stderr.count("catatan:") == 1


@pytest.mark.parametrize(
    "code",
    ["PACKAGE-ABSOLUTE-PATH", "PACKAGE-SAVE", "PACKAGE-OPEN", "PACKAGE-NUMBERING"],
)
def test_package_error_is_clean_cli_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    code: str,
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(
        monkeypatch,
        error=PipelineError(code, f"kegagalan package: {code}"),
    )

    assert main(["build", str(source), "--target", "docx"]) == 1
    stderr = capsys.readouterr().err
    assert "[ERROR]" in stderr
    assert code in stderr
    assert "Traceback" not in stderr


def test_missing_artifact_is_cli_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    _install_pipeline(monkeypatch, write_output=False)

    assert main(["build", str(source), "--target", "docx"]) == 1
    assert "tidak menghasilkan DOCX" in capsys.readouterr().err


def test_invalid_front_matter_becomes_cli_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "document.md"
    source.write_text(
        f'---\nreport_name: "{REPORT_NAME}"\nunknown_key: true\n---\n\n# Pendahuluan\n',
        encoding="utf-8",
    )

    assert main(["build", str(source), "--target", "docx"]) == 1
    assert "CONFIG-UNKNOWN-KEY" in capsys.readouterr().err
    assert not list(tmp_path.glob("*.pandoc.docx"))


def test_build_pipeline_failure_removes_intermediate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path, "Tugas.akhir")
    intermediate = intermediate_path(tmp_path / "Tugas.akhir.docx")

    def fail_after_pandoc(
        _source: str | Path,
        _output: str | Path,
        _package: object,
        _options: object | None = None,
    ) -> pipeline.PipelineResult:
        intermediate.write_bytes(b"PK pandoc")
        raise PipelineError("PIPELINE-PANDOC", "pandoc gagal")

    monkeypatch.setattr(pipeline, "run_pipeline", fail_after_pandoc)

    assert main(["build", str(source), "--target", "docx"]) == 1
    assert "PIPELINE-PANDOC" in capsys.readouterr().err
    assert not intermediate.exists()


def test_build_requires_report_name(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "document.md"
    source.write_text("---\ntitle: Tanpa Nama\n---\n\n# Pendahuluan\n", encoding="utf-8")

    assert main(["build", str(source), "--target", "docx"]) == 2
    assert "report_name" in capsys.readouterr().err


def test_build_rejects_pdf_target(tmp_path: Path) -> None:
    source = _markdown(tmp_path)

    with pytest.raises(CliError, match="target tidak valid") as error:
        build_markdown(source, ("pdf",))

    assert error.value.code == "CLI-TARGET-INVALID"
    assert error.value.exit_code == 2


def test_build_requires_at_least_one_target(tmp_path: Path) -> None:
    with pytest.raises(CliError, match="minimal satu target") as error:
        build_markdown(tmp_path / "document.md", ())

    assert error.value.code == "CLI-TARGET-MISSING"
    assert error.value.exit_code == 2


def test_invalid_yaml_becomes_cli_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "document.md"
    source.write_text('---\nreport_name: "Laporan"\n\n# Tanpa penutup\n', encoding="utf-8")

    assert main(["build", str(source), "--target", "docx"]) == 1
    assert "DOCUMENT-FRONT-MATTER" in capsys.readouterr().err


def test_build_dry_run_requires_pipeline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _markdown(tmp_path)
    monkeypatch.setattr(pipeline, "run_pipeline", None)

    assert main(["build", str(source), "--target", "docx", "--dry-run"]) == 1
    assert "pipeline DOCX tidak tersedia" in capsys.readouterr().err


def test_build_expands_home_out(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _markdown(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    calls = _install_pipeline(monkeypatch)

    assert main(["build", str(source), "--target", "docx", "--out", "~/records"]) == 0

    assert calls[0]["output"] == home / "records" / f"{REPORT_NAME}.docx"


def test_package_adapter_delegates_to_document_package(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[tuple[str, object]] = []

    class _FakePackage:
        def save(
            self,
            path: str | Path,
            *,
            caption_labels: dict[str, str] | None = None,
        ) -> None:
            events.append(("save", Path(path), caption_labels))

    loaded = _FakePackage()

    def fake_load(path: str | Path) -> _FakePackage:
        events.append(("open", Path(path)))
        return loaded

    def fake_apply(package: object, roles: object) -> None:
        events.append(("sections", (package, tuple(roles))))

    def fake_verify(
        package: object,
        *,
        caption_labels: dict[str, str],
    ) -> None:
        events.append(("verify", (package, caption_labels)))

    monkeypatch.setattr(package_module.DocumentPackage, "load", fake_load)
    monkeypatch.setattr(package_module, "apply_sections", fake_apply)
    monkeypatch.setattr(package_module, "verify_or_raise", fake_verify)

    adapter = DocumentPackageAdapter()
    adapter.open(tmp_path / "raw.docx")
    adapter.apply_sections(["body"])
    verify_labels = {"table": "Tabel"}
    save_labels = {"table": "Tab"}
    adapter.verify(caption_labels=verify_labels)
    adapter.save(tmp_path / "final.docx", caption_labels=save_labels)

    assert events == [
        ("open", tmp_path / "raw.docx"),
        ("sections", (loaded, ("body",))),
        ("verify", (loaded, verify_labels)),
        ("save", tmp_path / "final.docx", save_labels),
    ]


def test_package_adapter_requires_open() -> None:
    adapter = DocumentPackageAdapter()

    with pytest.raises(CliError, match="belum dibuka"):
        adapter.verify(caption_labels={})
