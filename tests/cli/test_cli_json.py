"""Tes keluaran JSON dan ringkasan manusia untuk perintah check/build."""

import json
from pathlib import Path

import pytest

from autooffice.cli.main import main
from autooffice.docx.config.schema import DocumentConfig
from autooffice.docx.document import Document
from autooffice.docx.engine import pipeline
from autooffice.docx.errors import PipelineError
from autooffice.docx.paths import intermediate_path

DECK_V2 = """\
schema: autooffice.deck/v2
meta:
  title: Deck JSON
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Deck JSON
    author: Tim AutoOffice
  - id: s02
    layout: content
    title: Ringkasan
    points:
      - Satu
      - Dua
"""

INVALID_YAML = """\
schema: autooffice.deck/v2
meta: [
"""


def _document(tmp_path: Path, *, body: str | None = None) -> Path:
    source = tmp_path / "document.md"
    (tmp_path / "references.bib").write_text(
        "@article{pandoc2024,\n  title = {Pandoc},\n  author = {Doe, Jane},\n  year = {2024},\n}\n",
        encoding="utf-8",
    )
    content = body or (
        "# Pendahuluan\n\nTeks pendahuluan.\n\n"
        "# Pembahasan\n\nTeks pembahasan.\n\n"
        "# Penutup\n\nTeks penutup.\n"
    )
    source.write_text(
        "---\n"
        'title: "Uji JSON"\n'
        'author: "Penulis"\n'
        'report_name: "Laporan JSON"\n'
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
        f"{content}",
        encoding="utf-8",
    )
    return source


def _deck(tmp_path: Path) -> Path:
    source = tmp_path / "deck.yaml"
    source.write_text(DECK_V2, encoding="utf-8")
    return source


def _invalid_deck(tmp_path: Path) -> Path:
    source = tmp_path / "invalid.yaml"
    source.write_text(INVALID_YAML, encoding="utf-8")
    return source


def _install_pipeline(
    monkeypatch: pytest.MonkeyPatch,
    *,
    error: Exception | None = None,
    warnings: tuple[str, ...] = (),
) -> None:
    def fake_run(
        source: str | Path,
        output: str | Path,
        package: object,
        options: object | None = None,
    ) -> pipeline.PipelineResult:
        if error is not None:
            raise error
        destination = Path(output)
        intermediate = intermediate_path(destination)
        intermediate.write_bytes(b"PK pandoc")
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
            warnings=warnings,
        )

    monkeypatch.setattr(pipeline, "run_pipeline", fake_run)


def _json_result(
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> tuple[int, dict[str, object], str]:
    code = main(argv)
    captured = capsys.readouterr()
    return code, json.loads(captured.out), captured.err


def test_check_json_docx_success(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)

    code, payload, stderr = _json_result(capsys, ["check", str(source), "--json"])

    assert code == 0
    assert stderr == ""
    assert payload == {"ok": True, "kind": "docx", "issues": [], "warnings": []}


def test_check_json_docx_domain_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(
        tmp_path,
        body=(
            "<!-- section: body -->\n\n"
            "## Latar Belakang\n\nTeks.\n\n# Pendahuluan\n\nTeks pendahuluan.\n"
        ),
    )

    code, payload, stderr = _json_result(capsys, ["check", str(source), "--json"])

    assert code == 1
    assert stderr == ""
    assert payload["ok"] is False
    assert payload["kind"] == "docx"
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "CFG-BODY-ORDER"
    assert issues[0]["severity"] == "error"
    assert set(issues[0]) == {"code", "path", "severity", "message"}


def test_check_json_docx_usage_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)

    code, payload, stderr = _json_result(
        capsys,
        ["check", str(source), "--json", "--theme", "indigo"],
    )

    assert code == 2
    assert stderr == ""
    assert payload["ok"] is False
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "CLI-THEME-TARGET"


def test_check_json_argparse_usage_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _deck(tmp_path)

    code = main(["check", str(source), "--json", "--bogus"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert code == 2
    assert payload["ok"] is False
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "CLI-ARGS"
    assert "unrecognized arguments" in captured.err


def test_check_json_deck_success(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _deck(tmp_path)

    code, payload, stderr = _json_result(capsys, ["check", str(source), "--json"])

    assert code == 0
    assert stderr == ""
    assert payload == {"ok": True, "kind": "deck", "issues": [], "warnings": []}


def test_check_json_deck_domain_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _invalid_deck(tmp_path)

    code, payload, stderr = _json_result(capsys, ["check", str(source), "--json"])

    assert code == 1
    assert stderr == ""
    assert payload["ok"] is False
    assert payload["kind"] == "deck"
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert str(issues[0]["code"]).startswith("DECK-")


def test_check_json_deck_usage_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _deck(tmp_path)

    code, payload, stderr = _json_result(
        capsys,
        ["check", str(source), "--json", "--target", "docx"],
    )

    assert code == 2
    assert stderr == ""
    assert payload["ok"] is False
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "CLI-TARGET-INVALID"


def test_build_json_docx_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)
    _install_pipeline(monkeypatch)

    code, payload, stderr = _json_result(
        capsys,
        ["build", str(source), "--target", "docx", "--json"],
    )

    assert code == 0
    assert stderr == ""
    assert payload["ok"] is True
    assert payload["kind"] == "docx"
    assert payload["slides"] is None
    assert payload["pages"] is None
    assert payload["issues"] == []
    assert payload["warnings"] == []
    assert Path(str(payload["output"])).is_file()
    assert Path(str(payload["manifest"])).name == "build.json"
    assert set(payload) == {
        "ok",
        "kind",
        "output",
        "slides",
        "pages",
        "warnings",
        "issues",
        "manifest",
    }


def test_build_json_docx_domain_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)
    _install_pipeline(
        monkeypatch,
        error=PipelineError("PIPELINE-PANDOC", "pandoc gagal"),
    )

    code, payload, stderr = _json_result(
        capsys,
        ["build", str(source), "--target", "docx", "--json"],
    )

    assert code == 1
    assert stderr == ""
    assert payload["ok"] is False
    assert payload["output"] is None
    assert payload["manifest"] is None
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "PIPELINE-PANDOC"
    assert set(issues[0]) == {"code", "path", "severity", "message"}


def test_build_json_docx_verifier_issue(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)
    _install_pipeline(
        monkeypatch,
        error=PipelineError("PACKAGE-VERIFY", "1 pelanggaran: caption"),
    )

    code, payload, stderr = _json_result(
        capsys,
        ["build", str(source), "--target", "docx", "--json"],
    )

    assert code == 1
    assert stderr == ""
    assert payload["ok"] is False
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "PACKAGE-VERIFY"


def test_build_json_docx_warnings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)
    _install_pipeline(monkeypatch, warnings=("versi Pandoc diuji",))

    code, payload, stderr = _json_result(
        capsys,
        ["build", str(source), "--target", "docx", "--json"],
    )

    assert code == 0
    assert stderr == ""
    assert payload["warnings"] == ["versi Pandoc diuji"]


def test_build_json_docx_usage_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)

    code, payload, stderr = _json_result(capsys, ["build", str(source), "--json"])

    assert code == 2
    assert stderr == ""
    assert payload["ok"] is False
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "CLI-TARGET-MISSING"


def test_build_json_deck_success(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _deck(tmp_path)
    out = tmp_path / "out"

    code, payload, stderr = _json_result(
        capsys,
        ["build", str(source), "--target", "pptx", "--out", str(out), "--json"],
    )

    assert code == 0
    assert stderr == ""
    assert payload["ok"] is True
    assert payload["kind"] == "deck"
    assert payload["slides"] == 2
    assert payload["pages"] is None
    assert payload["issues"] == []
    assert Path(str(payload["output"])).is_file()
    assert Path(str(payload["manifest"])).is_file()


def test_build_json_deck_domain_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _invalid_deck(tmp_path)

    code, payload, stderr = _json_result(
        capsys,
        ["build", str(source), "--target", "pptx", "--json"],
    )

    assert code == 1
    assert stderr == ""
    assert payload["ok"] is False
    assert payload["kind"] == "deck"
    assert payload["output"] is None
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert str(issues[0]["code"]).startswith("DECK-")


def test_build_json_deck_usage_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _deck(tmp_path)

    code, payload, stderr = _json_result(capsys, ["build", str(source), "--json"])

    assert code == 2
    assert stderr == ""
    assert payload["ok"] is False
    issues = payload["issues"]
    assert isinstance(issues, list)
    assert issues[0]["code"] == "CLI-TARGET-MISSING"


def test_docx_build_human_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _document(tmp_path)
    _install_pipeline(monkeypatch)

    assert main(["build", str(source), "--target", "docx"]) == 0

    output = capsys.readouterr().out
    assert "halaman tidak diukur" in output
    assert "0 warning" in output
    assert "verifier:" in output
    assert "lulus" in output


def test_deck_build_human_summary(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = _deck(tmp_path)
    out = tmp_path / "out"

    assert main(["build", str(source), "--target", "pptx", "--out", str(out)]) == 0

    output = capsys.readouterr().out
    assert "2 slide" in output
    assert "0 chart" in output
    assert "0 tabel" in output
    assert "0 gambar" in output
    assert "0 warning" in output
    assert "verifier:" in output
    assert "lulus" in output
