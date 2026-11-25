"""Tes pemeriksaan versi Pandoc minimum 3.13 pada perintah doctor."""

from types import SimpleNamespace

import pytest

from autooffice.cli import doctor


def _patch_doctor(monkeypatch: pytest.MonkeyPatch, version_output: str) -> None:
    """Isolasi doctor dari tool nyata dan kembalikan versi Pandoc sintetis."""
    monkeypatch.setattr(doctor, "_find_tool", lambda name: "pandoc" if name == "pandoc" else None)
    monkeypatch.setattr(doctor, "_plantuml_status", lambda: (False, "tidak ditemukan"))
    monkeypatch.setattr(doctor, "_font_assets_status", lambda: (True, "aset font siap"))
    monkeypatch.setattr(doctor, "_google_status", lambda: (True, "google siap"))
    monkeypatch.setattr(doctor.os, "access", lambda *_args: True)

    def fake_run(command: list[str], **_kwargs: object) -> SimpleNamespace:
        assert command == ["pandoc", "--version"]
        return SimpleNamespace(returncode=0, stdout=f"{version_output}\n", stderr="")

    monkeypatch.setattr(doctor.subprocess, "run", fake_run)


def _pandoc_check(report: doctor.DoctorReport) -> doctor.DoctorCheck:
    return next(check for check in report.checks if check.name == "pandoc")


def test_minimum_pandoc_version_is_three_thirteen() -> None:
    assert doctor.MIN_PANDOC_VERSION == (3, 13)


@pytest.mark.parametrize("release", ["pandoc 3.13", "pandoc 3.13.1", "pandoc 3.14.0.1"])
def test_pandoc_at_or_above_minimum_passes(
    monkeypatch: pytest.MonkeyPatch,
    release: str,
) -> None:
    _patch_doctor(monkeypatch, release)

    report = doctor.doctor_report(("docx",))

    check = _pandoc_check(report)
    assert check.ok is True
    assert check.required is True
    assert release in check.detail
    assert "butuh >=3.13" in check.detail
    assert report.ok is True


@pytest.mark.parametrize("release", ["pandoc 3.12.1", "pandoc 3.1.11", "pandoc 2.19.2"])
def test_pandoc_below_minimum_fails(
    monkeypatch: pytest.MonkeyPatch,
    release: str,
) -> None:
    _patch_doctor(monkeypatch, release)

    report = doctor.doctor_report(("docx",))

    check = _pandoc_check(report)
    assert check.ok is False
    assert release in check.detail
    assert "butuh >=3.13" in check.detail
    assert report.ok is False


def test_pandoc_unreadable_version_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_doctor(monkeypatch, "pandoc versi tidak jelas")

    report = doctor.doctor_report(("docx",))

    check = _pandoc_check(report)
    assert check.ok is False
    assert "versi tidak terbaca" in check.detail
    assert "butuh >=3.13" in check.detail
    assert report.ok is False


def test_pandoc_missing_reports_minimum(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(doctor, "_find_tool", lambda _name: None)
    monkeypatch.setattr(doctor, "_plantuml_status", lambda: (False, "tidak ditemukan"))
    monkeypatch.setattr(doctor, "_font_assets_status", lambda: (True, "aset font siap"))
    monkeypatch.setattr(doctor, "_google_status", lambda: (True, "google siap"))
    monkeypatch.setattr(doctor.os, "access", lambda *_args: True)

    def fail_run(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("subprocess tidak boleh dipanggil tanpa executable")

    monkeypatch.setattr(doctor.subprocess, "run", fail_run)

    check = _pandoc_check(doctor.doctor_report(("docx",)))

    assert check.ok is False
    assert "tidak ditemukan" in check.detail
    assert "3.13" in check.detail


def test_render_doctor_prints_pandoc_version(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _patch_doctor(monkeypatch, "pandoc 3.13.1")

    report = doctor.doctor_report(("docx",))
    status = doctor.render_doctor(report, json_output=False)

    output = capsys.readouterr().out
    assert status == 0
    assert "[OK] pandoc" in output
    assert "pandoc 3.13.1" in output


def test_doctor_json_detail_contains_pandoc_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_doctor(monkeypatch, "pandoc 3.12.4")

    payload = doctor.doctor_report(("docx",)).to_dict()
    checks = {check["name"]: check for check in payload["checks"]}

    assert payload["ok"] is False
    assert "pandoc 3.12.4" in checks["pandoc"]["detail"]
    assert "butuh >=3.13" in checks["pandoc"]["detail"]


@pytest.mark.parametrize(
    ("release", "expected"),
    [
        ("pandoc 3.13.1", (3, 13, 1)),
        ("pandoc.exe 3.13", (3, 13, 0)),
        ("Pandoc 2.19.2.1", (2, 19, 2)),
        ("tanpa versi", None),
    ],
)
def test_version_tuple_extracts_numbers(
    release: str,
    expected: tuple[int, ...] | None,
) -> None:
    assert doctor._version_tuple(release) == expected
