"""Tes renderer PlantUML deck v2 dengan runner palsu dan cache deterministik."""

import base64
import subprocess
from pathlib import Path

import pytest

import autooffice.deck.render.build as build_module
from autooffice.deck.errors import DECK_INPUT, DECK_RENDER, DECK_TOOL, DeckError
from autooffice.deck.media.plantuml import (
    JAVA_ENV_VAR,
    MAX_PNG_BYTES,
    MAX_SOURCE_BYTES,
    PLANTUML_CACHE_DIR,
    PLANTUML_ENV_VAR,
    PNG_SIGNATURE,
    RENDER_TIMEOUT_SECONDS,
    PlantUmlRenderer,
    plantuml_cache_dir,
    render_plantuml,
)
from autooffice.deck.render.build import build_deck

pytestmark = pytest.mark.unit

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
DIAGRAM_DECK = """\
schema: autooffice.deck/v2
meta:
  title: Diagram Uji
  author: Penulis
theme:
  name: indigo
slides:
  - id: s01
    layout: diagram
    title: Diagram
    diagram1:
      source: diagram.puml
      alt: Diagram alur proses
"""


def _completed(
    stdout: bytes = b"",
    stderr: bytes | str = b"",
    returncode: int = 0,
) -> subprocess.CompletedProcess[bytes]:
    """Bentuk hasil proses palsu."""
    return subprocess.CompletedProcess([], returncode, stdout, stderr)  # type: ignore[arg-type]


def _tools(tmp_path: Path) -> dict[str, str]:
    """Tulis berkas Java dan jar palsu yang hanya dipakai untuk resolusi path."""
    java = tmp_path / "java"
    jar = tmp_path / "plantuml.jar"
    java.write_bytes(b"")
    jar.write_bytes(b"")
    return {JAVA_ENV_VAR: str(java), PLANTUML_ENV_VAR: str(jar)}


def _source(tmp_path: Path, text: str = "@startuml\nA -> B\n@enduml\n") -> Path:
    """Tulis satu sumber PlantUML."""
    source = tmp_path / "diagram.puml"
    source.write_text(text, encoding="utf-8")
    return source


def _render_with(tmp_path: Path, output: bytes) -> bytes:
    """Render memakai runner yang mengembalikan output tertentu."""

    def runner(
        command: object, content: bytes, timeout: float
    ) -> subprocess.CompletedProcess[bytes]:
        return _completed(stdout=output)

    return render_plantuml(
        _source(tmp_path),
        tmp_path / "cache",
        environment=_tools(tmp_path),
        runner=runner,
    )


def test_render_reads_png_from_stdout_and_writes_cache(tmp_path: Path) -> None:
    source = _source(tmp_path)
    environment = _tools(tmp_path)
    calls: list[tuple[tuple[str, ...], bytes, float]] = []

    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append((tuple(str(item) for item in command), content, timeout))  # type: ignore[arg-type]
        return _completed(stdout=PNG_1X1)

    rendered = render_plantuml(
        source,
        tmp_path / "cache",
        environment=environment,
        runner=runner,
    )

    assert rendered == PNG_1X1
    command, content, timeout = calls[0]
    assert command[0] == str(Path(environment[JAVA_ENV_VAR]).resolve())
    assert command[1] == "-Djava.awt.headless=true"
    assert "-jar" in command
    assert str(Path(environment[PLANTUML_ENV_VAR]).resolve()) in command
    assert "-pipe" in command
    assert "-tpng" in command
    assert content == source.read_bytes()
    assert timeout == RENDER_TIMEOUT_SECONDS
    cache_files = list((tmp_path / "cache").iterdir())
    assert len(cache_files) == 1
    assert cache_files[0].suffix == ".png"
    assert cache_files[0].read_bytes() == PNG_1X1


def test_cached_png_is_used_without_running_runner(tmp_path: Path) -> None:
    source = _source(tmp_path)
    environment = _tools(tmp_path)
    first = render_plantuml(
        source,
        tmp_path / "cache",
        environment=environment,
        runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
    )

    def fail(command: object, content: bytes, timeout: float) -> subprocess.CompletedProcess[bytes]:
        raise AssertionError("runner tidak boleh dipanggil saat cache hit")

    second = render_plantuml(
        source,
        tmp_path / "cache",
        environment={},
        runner=fail,
    )

    assert second == first
    assert len(list((tmp_path / "cache").iterdir())) == 1


def test_renderer_memo_avoids_disk_read_and_runner(tmp_path: Path) -> None:
    source = _source(tmp_path)
    calls: list[bytes] = []

    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append(content)
        return _completed(stdout=PNG_1X1)

    renderer = PlantUmlRenderer(
        tmp_path / "cache",
        environment=_tools(tmp_path),
        runner=runner,
    )

    assert renderer.render(source) == PNG_1X1
    next((tmp_path / "cache").iterdir()).unlink()
    assert renderer.render(source) == PNG_1X1
    assert len(calls) == 1


def test_renderer_memo_deduplicates_same_content_across_paths(tmp_path: Path) -> None:
    first = _source(tmp_path)
    second = tmp_path / "salinan.puml"
    second.write_bytes(first.read_bytes())
    calls: list[bytes] = []

    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append(content)
        return _completed(stdout=PNG_1X1)

    renderer = PlantUmlRenderer(
        tmp_path / "cache",
        environment=_tools(tmp_path),
        runner=runner,
    )

    assert renderer.render(first) == PNG_1X1
    assert renderer.render(second) == PNG_1X1
    assert len(calls) == 1


def test_invalid_cache_entry_is_replaced(tmp_path: Path) -> None:
    source = _source(tmp_path)
    environment = _tools(tmp_path)
    calls: list[int] = []

    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append(1)
        return _completed(stdout=PNG_1X1)

    render_plantuml(source, tmp_path / "cache", environment=environment, runner=runner)
    cache_file = next((tmp_path / "cache").iterdir())
    cache_file.write_bytes(b"bukan png")
    rendered = render_plantuml(source, tmp_path / "cache", environment=environment, runner=runner)

    assert rendered == PNG_1X1
    assert len(calls) == 2
    assert cache_file.read_bytes() == PNG_1X1


def test_missing_source_is_input_error(tmp_path: Path) -> None:
    with pytest.raises(DeckError) as caught:
        render_plantuml(
            tmp_path / "hilang.puml",
            tmp_path / "cache",
            environment=_tools(tmp_path),
            runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
        )

    assert caught.value.code == DECK_INPUT
    assert "tidak ditemukan" in caught.value.message


def test_non_puml_source_is_input_error(tmp_path: Path) -> None:
    source = tmp_path / "diagram.txt"
    source.write_text("@startuml\n@enduml\n", encoding="utf-8")

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            source,
            tmp_path / "cache",
            environment=_tools(tmp_path),
            runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
        )

    assert caught.value.code == DECK_INPUT
    assert ".puml" in caught.value.message


def test_oversized_source_is_input_error(tmp_path: Path) -> None:
    source = tmp_path / "diagram.puml"
    source.write_bytes(b"x" * (MAX_SOURCE_BYTES + 1))

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            source,
            tmp_path / "cache",
            environment=_tools(tmp_path),
            runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
        )

    assert caught.value.code == DECK_INPUT
    assert "melebihi batas" in caught.value.message


def test_missing_environment_names_both_variables(tmp_path: Path) -> None:
    with pytest.raises(DeckError) as caught:
        render_plantuml(
            _source(tmp_path),
            tmp_path / "cache",
            environment={},
            runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
        )

    assert caught.value.code == DECK_TOOL
    assert PLANTUML_ENV_VAR in caught.value.message
    assert JAVA_ENV_VAR in caught.value.message


def test_missing_java_file_names_java_variable(tmp_path: Path) -> None:
    environment = _tools(tmp_path)
    Path(environment[JAVA_ENV_VAR]).unlink()

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            _source(tmp_path),
            tmp_path / "cache",
            environment=environment,
            runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
        )

    assert caught.value.code == DECK_TOOL
    assert JAVA_ENV_VAR in caught.value.message


def test_non_jar_plantuml_is_tool_error(tmp_path: Path) -> None:
    environment = _tools(tmp_path)
    executable = tmp_path / "plantuml"
    executable.write_bytes(b"")
    environment[PLANTUML_ENV_VAR] = str(executable)

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            _source(tmp_path),
            tmp_path / "cache",
            environment=environment,
            runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
        )

    assert caught.value.code == DECK_TOOL
    assert ".jar" in caught.value.message


def test_empty_output_is_render_error(tmp_path: Path) -> None:
    with pytest.raises(DeckError) as caught:
        _render_with(tmp_path, b"")

    assert caught.value.code == DECK_RENDER
    assert "tidak menghasilkan PNG" in caught.value.message


def test_invalid_png_signature_is_render_error(tmp_path: Path) -> None:
    with pytest.raises(DeckError) as caught:
        _render_with(tmp_path, b"bukan png")

    assert caught.value.code == DECK_RENDER
    assert "signature" in caught.value.message


def test_truncated_png_is_render_error(tmp_path: Path) -> None:
    with pytest.raises(DeckError) as caught:
        _render_with(tmp_path, PNG_1X1[:-1])

    assert caught.value.code == DECK_RENDER
    assert "PNG" in caught.value.message


def test_data_after_iend_is_render_error(tmp_path: Path) -> None:
    with pytest.raises(DeckError) as caught:
        _render_with(tmp_path, PNG_1X1 + b"x")

    assert caught.value.code == DECK_RENDER
    assert "IEND" in caught.value.message


def test_oversized_png_is_render_error(tmp_path: Path) -> None:
    oversized = PNG_SIGNATURE + b"\0" * MAX_PNG_BYTES

    with pytest.raises(DeckError) as caught:
        _render_with(tmp_path, oversized)

    assert caught.value.code == DECK_RENDER
    assert "melebihi batas" in caught.value.message


def test_timeout_is_render_error(tmp_path: Path) -> None:
    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired("java", timeout)

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            _source(tmp_path),
            tmp_path / "cache",
            environment=_tools(tmp_path),
            runner=runner,
        )

    assert caught.value.code == DECK_RENDER
    assert "batas waktu" in caught.value.message


def test_launch_failure_is_render_error(tmp_path: Path) -> None:
    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        raise OSError("java tidak dapat dijalankan")

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            _source(tmp_path),
            tmp_path / "cache",
            environment=_tools(tmp_path),
            runner=runner,
        )

    assert caught.value.code == DECK_RENDER
    assert "gagal dijalankan" in caught.value.message


def test_nonzero_exit_is_render_error(tmp_path: Path) -> None:
    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        return _completed(stderr="syntax error", returncode=2)

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            _source(tmp_path),
            tmp_path / "cache",
            environment=_tools(tmp_path),
            runner=runner,
        )

    assert caught.value.code == DECK_RENDER
    assert "kode 2" in caught.value.message
    assert "syntax error" in caught.value.message


def test_cache_directory_file_is_render_error(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    cache.write_text("bukan direktori", encoding="utf-8")

    with pytest.raises(DeckError) as caught:
        render_plantuml(
            _source(tmp_path),
            cache,
            environment=_tools(tmp_path),
            runner=lambda command, content, timeout: _completed(stdout=PNG_1X1),
        )

    assert caught.value.code == DECK_RENDER
    assert "cache" in caught.value.message


def test_build_reuses_diagram_cache_and_stays_byte_identical(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "deck"
    root.mkdir()
    _source(root)
    (root / "deck.yaml").write_text(DIAGRAM_DECK, encoding="utf-8")
    environment = _tools(tmp_path)
    calls: list[bytes] = []
    cache_dirs: list[Path] = []

    def runner(
        command: object,
        content: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append(content)
        return _completed(stdout=PNG_1X1)

    def factory(cache_dir: Path) -> PlantUmlRenderer:
        cache_dirs.append(cache_dir)
        return PlantUmlRenderer(cache_dir, environment=environment, runner=runner)

    monkeypatch.setattr(build_module, "_create_renderer", factory)
    first = build_deck(root / "deck.yaml", tmp_path / "first" / "deck.pptx")
    second = build_deck(root / "deck.yaml", tmp_path / "second" / "deck.pptx")

    assert len(calls) == 1
    assert first.output.read_bytes() == second.output.read_bytes()
    assert cache_dirs == [plantuml_cache_dir(root), plantuml_cache_dir(root)]
    assert len(list((root / PLANTUML_CACHE_DIR).iterdir())) == 1
