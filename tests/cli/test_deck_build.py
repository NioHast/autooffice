"""Tes jalur CLI build dan check engine deck."""

import json
from pathlib import Path

import pytest
from pptx import Presentation

from autooffice.cli.main import main

DECK_V2 = """\
schema: autooffice.deck/v2
meta:
  title: Deck CLI v2
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: cover
    title: Deck CLI v2
    author: Tim AutoOffice
  - id: s02
    layout: content
    kicker: KONTEKS
    title: Ringkasan
    points:
      - Satu
      - Dua
  - id: s03
    layout: table
    kicker: DATA
    title: Tabel
    table1:
      columns: [Nama, Nilai]
      rows:
        - [A, "1"]
"""

INVALID_YAML = """\
schema: autooffice.deck/v2
meta: [
"""


@pytest.fixture
def deck_v2(tmp_path: Path) -> Path:
    source = tmp_path / "deck.yaml"
    source.write_text(DECK_V2, encoding="utf-8")
    return source


@pytest.fixture
def invalid_deck(tmp_path: Path) -> Path:
    source = tmp_path / "invalid.yaml"
    source.write_text(INVALID_YAML, encoding="utf-8")
    return source


def test_deck_builds_pptx_and_manifest(deck_v2: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"

    assert (
        main(
            [
                "build",
                str(deck_v2),
                "--target",
                "pptx",
                "--out",
                str(out),
                "--theme",
                "hitam",
            ]
        )
        == 0
    )

    pptx = out / "deck.pptx"
    manifest_path = out / "build.json"
    assert pptx.is_file()
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["theme"] == "hitam"
    assert len(Presentation(str(pptx)).slides) == 3


def test_deck_build_ignores_removed_engine_environment(
    deck_v2: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTOOFFICE_DECK_ENGINE", "legacy")
    out = tmp_path / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out)]) == 0
    assert (out / "deck.pptx").is_file()


def test_deck_invalid_yaml_returns_domain_error(
    invalid_deck: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["build", str(invalid_deck), "--target", "pptx", "--out", str(tmp_path / "out")])

    captured = capsys.readouterr()
    assert code == 1
    assert "DECK-" in captured.err
    assert "Traceback" not in captured.err


def test_deck_slides_without_credentials_reports_error(
    deck_v2: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("AUTOOFFICE_GOOGLE_TOKEN", str(tmp_path / "missing-token.json"))

    code = main(["build", str(deck_v2), "--target", "slides"])

    captured = capsys.readouterr()
    assert code == 1
    assert "[ERROR]" in captured.err
    assert "Traceback" not in captured.err


def test_deck_requires_target(
    deck_v2: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["build", str(deck_v2)])

    captured = capsys.readouterr()
    assert code == 2
    assert "--target" in captured.err


def test_deck_check_validates_v2_deck(
    deck_v2: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(deck_v2)]) == 0

    assert "[OK]" in capsys.readouterr().out


def test_deck_check_reports_domain_error(
    invalid_deck: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["check", str(invalid_deck)]) == 1

    captured = capsys.readouterr()
    assert "DECK-" in captured.err
    assert "Traceback" not in captured.err


def test_deck_build_keep_retains_intermediate(
    deck_v2: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out), "--keep"]) == 0

    retained = sorted(out.glob(".deck-*"))
    assert len(retained) == 1
    assert any(retained[0].iterdir())
    assert "intermediate dipertahankan" in capsys.readouterr().out


def test_deck_build_without_keep_removes_intermediate(
    deck_v2: Path,
    tmp_path: Path,
) -> None:
    out = tmp_path / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out)]) == 0
    assert list(out.glob(".deck-*")) == []


def test_deck_dry_run_writes_nothing(
    deck_v2: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out"
    before = sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*"))

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out), "--dry-run"]) == 0

    after = sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*"))
    captured = capsys.readouterr()
    assert before == after
    assert not out.exists()
    assert not (tmp_path / ".autooffice").exists()
    assert "[OK] dry-run" in captured.out
    assert "[INFO] slide: 3" in captured.out
    assert "[INFO] target: pptx" in captured.out


def test_deck_dry_run_rejects_out_blocked_by_file(
    deck_v2: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    out = blocker / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out), "--dry-run"]) == 2

    error = capsys.readouterr().err
    assert "CLI-OUT-NOT-DIR" in error
    assert blocker.is_file()
    assert not out.exists()


def test_deck_dry_run_rejects_unwritable_output_parent(
    deck_v2: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("autooffice.cli.outputs.os.access", lambda *_args: False)
    out = tmp_path / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out), "--dry-run"]) == 2

    assert "CLI-OUT-CREATE" in capsys.readouterr().err
    assert not out.exists()


def test_deck_build_rejects_out_blocked_by_file(
    deck_v2: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    out = blocker / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out)]) == 2

    error = capsys.readouterr().err
    assert "CLI-OUT-NOT-DIR" in error
    assert blocker.is_file()
    assert not out.exists()


def test_deck_dry_run_reports_copy_warning_on_stdout(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "warning.yaml"
    source.write_text(
        """\
schema: autooffice.deck/v2
meta:
  title: Deck Peringatan
  author: Tim AutoOffice
theme:
  name: indigo
slides:
  - id: s01
    layout: prose
    kicker: KONTEKS
    title: Peringatan
    body: >-
      Kalimat ini sengaja dibuat sangat panjang agar melewati batas jumlah kata
      yang ditetapkan oleh copy checker bawaan deck v2 untuk peringatan sehingga
      pengguna melihat peringatan di stdout tanpa menulis berkas
  - id: s02
    layout: table
    kicker: DATA
    title: Tabel
    table1:
      columns: [Nama, Nilai]
      rows:
        - [A, "1"]
""",
        encoding="utf-8",
    )

    assert main(["build", str(source), "--target", "pptx", "--dry-run"]) == 0

    captured = capsys.readouterr()
    assert "[PERINGATAN]" in captured.out
    assert "sentence_length" in captured.out
    assert captured.err == ""


def test_deck_dry_run_slides_does_not_require_google(
    deck_v2: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_SECRET", raising=False)
    monkeypatch.setenv("AUTOOFFICE_GOOGLE_TOKEN", str(deck_v2.parent / "missing-token.json"))

    assert main(["build", str(deck_v2), "--target", "slides", "--dry-run"]) == 0

    captured = capsys.readouterr()
    assert "[INFO] target: slides" in captured.out
    assert not (deck_v2.parent / ".autooffice").exists()


def test_deck_dry_run_invalid_yaml_returns_domain_error(
    invalid_deck: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out"

    assert (
        main(["build", str(invalid_deck), "--target", "pptx", "--out", str(out), "--dry-run"]) == 1
    )

    captured = capsys.readouterr()
    assert "DECK-" in captured.err
    assert "Traceback" not in captured.err
    assert not out.exists()


def test_deck_dry_run_validates_transcript(
    deck_v2: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (deck_v2.parent / "transcripts.md").write_text(
        """\
# Transkrip

## s01. Cover
**Perkiraan durasi:** 10 detik

### Indonesia
Pembuka deck ini menjelaskan isi presentasi secara singkat.
""",
        encoding="utf-8",
    )
    out = tmp_path / "out"

    assert main(["build", str(deck_v2), "--target", "pptx", "--out", str(out), "--dry-run"]) == 1

    captured = capsys.readouterr()
    assert "DECK-INPUT" in captured.err
    assert "s02" in captured.err
    assert not out.exists()


def test_deck_sync_rejection_does_not_advertise_slides(
    deck_v2: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["build", str(deck_v2), "--target", "slides", "--sync", "diff"]) == 2

    error = capsys.readouterr().err
    assert "--sync tidak didukung untuk input deck" in error
    assert "slides" not in error
