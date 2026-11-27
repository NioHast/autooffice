"""Tes alat render dan pemeriksa manifest gambar."""

import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.figures import build

PNG_RED = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAFUlEQVR4nGP8z8Dwn4GBgYEJRIAwAB8XAgICR7MUAAAAAElFTkSuQmCC"
)
PNG_BLUE = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAFUlEQVR4nGNkYPj/n4GBgYEJRIAwAB0ZAgKxZ5H2AAAAAElFTkSuQmCC"
)
PLANTUML_ENVIRONMENT = {
    "AUTOOFFICE_JAVA": "java",
    "AUTOOFFICE_PLANTUML": "plantuml.jar",
}


class FakeRunner:
    """Runner PlantUML palsu dan delegasi nyata untuk skrip Python."""

    def __init__(self, *, png: bytes = PNG_RED, fail_stems: set[str] | None = None) -> None:
        self.png = png
        self.fail_stems = fail_stems or set()
        self.commands: list[tuple[tuple[str, ...], Path]] = []

    def __call__(
        self,
        command: tuple[str, ...],
        cwd: Path,
    ) -> subprocess.CompletedProcess[bytes]:
        self.commands.append((tuple(command), cwd))
        if "-jar" not in command:
            return subprocess.run(command, cwd=cwd, capture_output=True, check=False)
        source = Path(command[-1])
        resolved_source = source if source.is_absolute() else cwd / source
        if not resolved_source.is_file():
            return subprocess.CompletedProcess(command, 50, b"", b"No file found")
        if resolved_source.stem in self.fail_stems:
            return subprocess.CompletedProcess(command, 1, b"", b"render gagal")
        output_directory = Path(command[command.index("-o") + 1])
        (output_directory / f"{resolved_source.stem}.png").write_bytes(self.png)
        return subprocess.CompletedProcess(command, 0, b"", b"")


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write_manifest(root: Path, payload: object) -> Path:
    return _write(
        root,
        build.MANIFEST_RELATIVE,
        json.dumps(payload, indent=2),
    )


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _entry(source: Path, output: str, *, output_data: bytes = PNG_RED) -> dict[str, str]:
    return {
        "output": output,
        "source_sha256": _sha256(source.read_bytes()),
        "output_sha256": _sha256(output_data),
    }


def _manifest(root: Path) -> dict[str, dict[str, str]]:
    return json.loads((root / build.MANIFEST_RELATIVE).read_text(encoding="utf-8"))


def _render_puml(root: Path, runner: FakeRunner | None = None) -> tuple[str, ...]:
    source = _write(root, "figures/src/alur.puml", "@startuml\nA -> B\n@enduml\n")
    assert source.is_file()
    return build.render_figures(
        root,
        runner=runner or FakeRunner(),
        environment=PLANTUML_ENVIRONMENT,
    )


def test_render_plantuml_writes_png_and_manifest(tmp_path: Path) -> None:
    runner = FakeRunner()

    problems = _render_puml(tmp_path, runner)

    manifest = _manifest(tmp_path)
    entry = manifest["figures/src/alur.puml"]
    assert problems == ()
    assert entry["output"] == "figures/out/alur.png"
    assert entry["source_sha256"] == _sha256((tmp_path / "figures/src/alur.puml").read_bytes())
    assert entry["output_sha256"] == _sha256(PNG_RED)
    assert (tmp_path / "figures/out/alur.png").read_bytes() == PNG_RED
    command, cwd = runner.commands[0]
    assert command[0] == "java"
    assert command[1:3] == ("-jar", "plantuml.jar")
    assert "-secure" in command
    assert "-nometadata" in command
    assert "-tpng" in command
    assert cwd == tmp_path


def test_render_python_runs_script_and_writes_png(tmp_path: Path) -> None:
    script = _write(
        tmp_path,
        "figures/src/grafik.py",
        "from pathlib import Path\n"
        "import sys\n"
        f"Path(sys.argv[1]).write_bytes(bytes.fromhex('{PNG_RED.hex()}'))\n",
    )
    runner = FakeRunner()

    problems = build.render_figures(tmp_path, runner=runner, environment={})

    entry = _manifest(tmp_path)["figures/src/grafik.py"]
    command, cwd = runner.commands[0]
    assert problems == ()
    assert entry["output"] == "figures/out/grafik.png"
    assert (tmp_path / "figures/out/grafik.png").read_bytes() == PNG_RED
    assert command[:2] == (sys.executable, str(script))
    assert command[2].endswith(".png")
    assert cwd == tmp_path


def test_render_plantuml_accepts_relative_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyek"
    _write(project, "figures/src/alur.puml", "@startuml\nA -> B\n@enduml\n")
    monkeypatch.chdir(tmp_path)
    runner = FakeRunner()

    problems = build.render_figures(
        Path("proyek"),
        runner=runner,
        environment=PLANTUML_ENVIRONMENT,
    )

    command, cwd = runner.commands[0]
    assert problems == ()
    assert (project / "figures/out/alur.png").read_bytes() == PNG_RED
    assert Path(command[-1]).is_absolute()
    assert Path(command[command.index("-o") + 1]).is_absolute()
    assert cwd.is_absolute()


def test_render_python_accepts_relative_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyek"
    _write(
        project,
        "figures/src/grafik.py",
        "from pathlib import Path\n"
        "import sys\n"
        f"Path(sys.argv[1]).write_bytes(bytes.fromhex('{PNG_RED.hex()}'))\n",
    )
    monkeypatch.chdir(tmp_path)
    runner = FakeRunner()

    problems = build.render_figures(Path("proyek"), runner=runner, environment={})

    command, cwd = runner.commands[0]
    assert problems == ()
    assert (project / "figures/out/grafik.png").read_bytes() == PNG_RED
    assert Path(command[1]).is_absolute()
    assert Path(command[2]).is_absolute()
    assert cwd.is_absolute()


def test_cli_render_accepts_relative_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyek"
    _write(
        project,
        "figures/src/grafik.py",
        "from pathlib import Path\n"
        "import sys\n"
        f"Path(sys.argv[1]).write_bytes(bytes.fromhex('{PNG_RED.hex()}'))\n",
    )
    monkeypatch.chdir(tmp_path)

    code = build.main(["--root", "proyek", "--render"])

    assert code == 0
    assert (project / "figures/out/grafik.png").read_bytes() == PNG_RED


def test_check_accepts_relative_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyek"
    _write(project, "figures/src/alur.puml", "@startuml\nA -> B\n@enduml\n")
    assert (
        build.render_figures(
            project,
            runner=FakeRunner(),
            environment=PLANTUML_ENVIRONMENT,
        )
        == ()
    )
    monkeypatch.chdir(tmp_path)

    assert build.check_figures(Path("proyek")) == ()


def test_check_python_accepts_relative_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyek"
    _write(
        project,
        "figures/src/grafik.py",
        "from pathlib import Path\n"
        "import sys\n"
        f"Path(sys.argv[1]).write_bytes(bytes.fromhex('{PNG_RED.hex()}'))\n",
    )
    assert build.render_figures(project, runner=FakeRunner(), environment={}) == ()
    monkeypatch.chdir(tmp_path)

    assert build.check_figures(Path("proyek")) == ()


def test_strict_plantuml_accepts_relative_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyek"
    _write(project, "figures/src/alur.puml", "@startuml\nA -> B\n@enduml\n")
    assert (
        build.render_figures(
            project,
            runner=FakeRunner(),
            environment=PLANTUML_ENVIRONMENT,
        )
        == ()
    )
    monkeypatch.chdir(tmp_path)

    problems = build.strict_figures(
        Path("proyek"),
        runner=FakeRunner(),
        environment=PLANTUML_ENVIRONMENT,
    )

    assert problems == ()


def test_strict_python_accepts_relative_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "proyek"
    _write(
        project,
        "figures/src/grafik.py",
        "from pathlib import Path\n"
        "import sys\n"
        f"Path(sys.argv[1]).write_bytes(bytes.fromhex('{PNG_RED.hex()}'))\n",
    )
    assert build.render_figures(project, runner=FakeRunner(), environment={}) == ()
    monkeypatch.chdir(tmp_path)

    problems = build.strict_figures(
        Path("proyek"),
        runner=FakeRunner(),
        environment={},
    )

    assert problems == ()


def test_render_requires_java_and_plantuml_environment(tmp_path: Path) -> None:
    _write(tmp_path, "figures/src/alur.puml", "@startuml\n@enduml\n")

    problems = build.render_figures(tmp_path, runner=FakeRunner(), environment={})

    assert any("AUTOOFFICE_JAVA" in problem for problem in problems)
    assert not (tmp_path / build.MANIFEST_RELATIVE).exists()


def test_render_rejects_invalid_png_and_keeps_manifest_absent(tmp_path: Path) -> None:
    _write(tmp_path, "figures/src/alur.puml", "@startuml\n@enduml\n")

    problems = build.render_figures(
        tmp_path,
        runner=FakeRunner(png=b"bukan png"),
        environment=PLANTUML_ENVIRONMENT,
    )

    assert any("validasi PNG" in problem for problem in problems)
    assert not (tmp_path / build.MANIFEST_RELATIVE).exists()


def test_render_failure_keeps_existing_manifest(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    manifest_before = (tmp_path / build.MANIFEST_RELATIVE).read_bytes()
    _write(tmp_path, "figures/src/gagal.puml", "@startuml\n@enduml\n")

    problems = build.render_figures(
        tmp_path,
        runner=FakeRunner(fail_stems={"gagal"}),
        environment=PLANTUML_ENVIRONMENT,
    )

    assert problems
    assert (tmp_path / build.MANIFEST_RELATIVE).read_bytes() == manifest_before
    assert not (tmp_path / "figures/out/gagal.png").exists()


def test_render_removes_output_absent_from_new_manifest(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write(tmp_path, "figures/src/lama.puml", "@startuml\nA -> B\n@enduml\n")
    _write(tmp_path, "figures/src/alur.puml", "@startuml\nA -> B\n@enduml\n")
    assert (
        build.render_figures(
            tmp_path,
            runner=FakeRunner(),
            environment=PLANTUML_ENVIRONMENT,
        )
        == ()
    )
    (tmp_path / "figures/src/lama.puml").unlink()

    problems = build.render_figures(
        tmp_path,
        runner=FakeRunner(),
        environment=PLANTUML_ENVIRONMENT,
    )

    output = capsys.readouterr().out
    assert problems == ()
    assert not (tmp_path / "figures/out/lama.png").exists()
    assert "figures/src/lama.puml" not in _manifest(tmp_path)
    assert (tmp_path / "figures/out/alur.png").is_file()
    assert "figures/out/lama.png" in output


def test_render_without_sources_fails_and_keeps_manifest(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    manifest_before = (tmp_path / build.MANIFEST_RELATIVE).read_bytes()
    (tmp_path / "figures/src/alur.puml").unlink()

    problems = build.render_figures(
        tmp_path,
        runner=FakeRunner(),
        environment=PLANTUML_ENVIRONMENT,
    )

    assert any("tidak ada source" in problem for problem in problems)
    assert (tmp_path / build.MANIFEST_RELATIVE).read_bytes() == manifest_before
    assert (tmp_path / "figures/out/alur.png").is_file()
    assert build.main(["--root", str(tmp_path), "--render"]) == 1


def test_check_detects_output_without_manifest_entry(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    (tmp_path / "figures/out/yatim.png").write_bytes(PNG_BLUE)
    (tmp_path / "figures/out/foto.jpg").write_bytes(PNG_BLUE)

    problems = build.check_figures(tmp_path)

    assert "figures/out/yatim.png: output tanpa entri manifest" in problems
    assert "figures/out/foto.jpg: output tanpa entri manifest" in problems
    assert build.main(["--root", str(tmp_path), "--check"]) == 1


def test_check_detects_png_left_after_source_removed(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    manifest = _manifest(tmp_path)
    del manifest["figures/src/alur.puml"]
    _write_manifest(tmp_path, manifest)
    (tmp_path / "figures/src/alur.puml").unlink()

    problems = build.check_figures(tmp_path)

    assert "figures/out/alur.png: output tanpa entri manifest" in problems


def test_check_reports_non_utf8_manifest(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    (tmp_path / build.MANIFEST_RELATIVE).write_bytes(b"\xff\xfe{}")

    problems = build.check_figures(tmp_path)

    assert any("manifest tidak dapat dibaca" in problem for problem in problems)
    assert build.main(["--root", str(tmp_path), "--check"]) == 1


def test_check_reports_symlink_loop_manifest(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    manifest = tmp_path / build.MANIFEST_RELATIVE
    manifest.unlink()
    try:
        manifest.symlink_to(manifest)
    except OSError as error:
        pytest.skip(f"symlink tidak tersedia: {error}")

    problems = build.check_figures(tmp_path)

    assert any("manifest tidak dapat dibaca" in problem for problem in problems)


def test_render_rejects_output_directory_outside_root(tmp_path: Path) -> None:
    project = tmp_path / "proyek"
    _write(project, "figures/src/alur.puml", "@startuml\nA -> B\n@enduml\n")
    outside = tmp_path / "luar"
    outside.mkdir()
    try:
        (project / "figures/out").symlink_to(outside, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"symlink tidak tersedia: {error}")

    problems = build.render_figures(
        project,
        runner=FakeRunner(),
        environment=PLANTUML_ENVIRONMENT,
    )

    assert any("keluar dari root" in problem for problem in problems)
    assert list(outside.iterdir()) == []
    assert not (project / build.MANIFEST_RELATIVE).exists()


def test_render_rejects_output_file_symlink_outside_root(tmp_path: Path) -> None:
    project = tmp_path / "proyek"
    _write(project, "figures/src/alur.puml", "@startuml\nA -> B\n@enduml\n")
    outside = tmp_path / "luar" / "alur.png"
    outside.parent.mkdir()
    outside.write_bytes(PNG_BLUE)
    output = project / "figures/out/alur.png"
    output.parent.mkdir(parents=True)
    try:
        output.symlink_to(outside)
    except OSError as error:
        pytest.skip(f"symlink tidak tersedia: {error}")

    problems = build.render_figures(
        project,
        runner=FakeRunner(),
        environment=PLANTUML_ENVIRONMENT,
    )

    assert any("keluar dari root" in problem for problem in problems)
    assert outside.read_bytes() == PNG_BLUE
    assert not (project / build.MANIFEST_RELATIVE).exists()


def test_check_passes_after_render(tmp_path: Path) -> None:
    _render_puml(tmp_path)

    assert build.check_figures(tmp_path) == ()


def test_check_detects_changed_source(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    _write(tmp_path, "figures/src/alur.puml", "@startuml\nA -> C\n@enduml\n")

    problems = build.check_figures(tmp_path)

    assert any("hash source berubah" in problem for problem in problems)


def test_check_detects_changed_png(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    (tmp_path / "figures/out/alur.png").write_bytes(PNG_BLUE)

    problems = build.check_figures(tmp_path)

    assert any("hash output berubah" in problem for problem in problems)


def test_check_detects_missing_png(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    (tmp_path / "figures/out/alur.png").unlink()

    problems = build.check_figures(tmp_path)

    assert any("output tidak ditemukan" in problem for problem in problems)


def test_check_detects_missing_manifest(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    (tmp_path / build.MANIFEST_RELATIVE).unlink()

    problems = build.check_figures(tmp_path)

    assert any("manifest tidak ditemukan" in problem for problem in problems)


def test_check_detects_source_without_entry(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    _write(tmp_path, "figures/src/baru.puml", "@startuml\n@enduml\n")

    problems = build.check_figures(tmp_path)

    assert any("source tanpa entri manifest" in problem for problem in problems)


def test_check_detects_entry_without_source(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    (tmp_path / "figures/src/alur.puml").unlink()

    problems = build.check_figures(tmp_path)

    assert any("entri manifest tanpa source" in problem for problem in problems)


@pytest.mark.parametrize(
    ("source", "output"),
    [
        ("figures/src/../alur.puml", "figures/out/alur.png"),
        ("figures/src/alur.puml", "figures/out/../../alur.png"),
        ("C:/alur.puml", "figures/out/alur.png"),
        ("figures/src/alur.puml", "/tmp/alur.png"),
    ],
)
def test_check_rejects_unsafe_paths(tmp_path: Path, source: str, output: str) -> None:
    _write(tmp_path, "figures/src/alur.puml", "@startuml\n@enduml\n")
    _write_manifest(
        tmp_path,
        {source: _entry(tmp_path / "figures/src/alur.puml", output)},
    )

    problems = build.check_figures(tmp_path)

    assert any(
        ".." in problem or "POSIX" in problem or "wajib berada" in problem for problem in problems
    )


def test_check_never_calls_renderer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _render_puml(tmp_path)

    def fail(*args: object, **kwargs: object) -> bytes:
        raise AssertionError("check tidak boleh merender")

    monkeypatch.setattr(build, "_render_source", fail)

    assert build.check_figures(tmp_path) == ()


def test_strict_passes_after_render(tmp_path: Path) -> None:
    _render_puml(tmp_path)

    assert (
        build.strict_figures(
            tmp_path,
            runner=FakeRunner(),
            environment=PLANTUML_ENVIRONMENT,
        )
        == ()
    )


def test_strict_detects_different_bytes(tmp_path: Path) -> None:
    _render_puml(tmp_path)
    output = tmp_path / "figures/out/alur.png"
    output.write_bytes(PNG_BLUE)
    manifest = _manifest(tmp_path)
    manifest["figures/src/alur.puml"]["output_sha256"] = _sha256(PNG_BLUE)
    _write_manifest(tmp_path, manifest)
    assert build.check_figures(tmp_path) == ()

    problems = build.strict_figures(
        tmp_path,
        runner=FakeRunner(),
        environment=PLANTUML_ENVIRONMENT,
    )

    assert any("byte berbeda dari hasil render" in problem for problem in problems)


def test_cli_rejects_missing_mode(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as error:
        build.main(["--root", str(tmp_path)])

    assert error.value.code == 2


def test_cli_rejects_missing_root(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as error:
        build.main(["--root", str(tmp_path / "tidak-ada"), "--check"])

    assert error.value.code == 2


def test_cli_rejects_file_root(tmp_path: Path) -> None:
    path = tmp_path / "berkas"
    path.write_text("bukan direktori", encoding="utf-8")

    with pytest.raises(SystemExit) as error:
        build.main(["--root", str(path), "--check"])

    assert error.value.code == 2
