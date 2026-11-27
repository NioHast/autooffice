"""Tes materialisasi PlantUML pada engine DOCX generasi baru."""

import base64
import json
import os
import zlib
from pathlib import Path
from types import SimpleNamespace

import pytest

import autooffice.docx.plantuml as plantuml_module
from autooffice.docx.config.schema import CaptionConfig, DocumentConfig
from autooffice.docx.document import Document
from autooffice.docx.engine import pipeline
from autooffice.docx.plantuml import (
    CACHE_FORMAT,
    PLANTUML_ENV_VAR,
    PlantUmlError,
    RenderOptions,
    RenderSettings,
    extract_blocks,
    find_plantuml,
    render_hash,
    render_plantuml_text,
    write_markdown,
)
from autooffice.docx.plantuml.options import resolve_settings

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    """Susun satu chunk PNG lengkap dengan CRC."""

    crc = zlib.crc32(payload, zlib.crc32(chunk_type)) & 0xFFFFFFFF
    return len(payload).to_bytes(4, "big") + chunk_type + payload + crc.to_bytes(4, "big")


PNG_IHDR = b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
PNG_HEADER = png_chunk(b"IHDR", PNG_IHDR)
PNG_IDAT = png_chunk(b"IDAT", b"data")
PNG_IEND = png_chunk(b"IEND", b"")
VALID_PNG = PNG_SIGNATURE + PNG_HEADER + PNG_IDAT + PNG_IEND

CODE_SEQUENCE = "@startuml\nAlice -> Bob: Halo\n@enduml"
CODE_OTHER = "@startuml\nBob -> Alice: Balasan\n@enduml"

FAKE_PLANTUML = """\
import base64
import json
import os
import pathlib
import sys

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)

arguments = sys.argv[1:]
log = os.environ.get("FAKE_PLANTUML_LOG")
if log:
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(arguments) + "\\n")

source = sys.stdin.buffer.read()
source_log = os.environ.get("FAKE_PLANTUML_SOURCE_LOG")
if source_log:
    pathlib.Path(source_log).write_bytes(source)

stderr_text = os.environ.get("FAKE_PLANTUML_STDERR")
if stderr_text:
    print(stderr_text, file=sys.stderr)

exit_code = os.environ.get("FAKE_PLANTUML_EXIT")
if exit_code:
    if not os.environ.get("FAKE_PLANTUML_EXIT_EMPTY"):
        sys.stdout.buffer.write(PNG)
    raise SystemExit(int(exit_code))

sys.stdout.buffer.write(PNG)
"""


@pytest.fixture(autouse=True)
def _isolate_plantuml_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bersihkan override engine dan Java agar tes tidak bergantung mesin lokal."""

    for name in (
        PLANTUML_ENV_VAR,
        plantuml_module.JAVA_ENV_VAR,
        plantuml_module.JAVA_HOME_ENV_VAR,
        "FAKE_PLANTUML_LOG",
        "FAKE_PLANTUML_SOURCE_LOG",
        "FAKE_PLANTUML_STDERR",
        "FAKE_PLANTUML_EXIT",
        "FAKE_PLANTUML_EXIT_EMPTY",
    ):
        monkeypatch.delenv(name, raising=False)


def plantuml_fence(
    caption: str,
    code: str = CODE_SEQUENCE,
    *,
    newline: str = "\n",
    opener: str = "```",
    closing: str | None = None,
) -> str:
    """Bangun satu code fence PlantUML dengan caption."""

    fence = "~~~" if opener.lstrip().startswith("~~~") else "```"
    end = fence if closing is None else closing
    opening = (
        opener if "plantuml" in opener.lower() else f'{opener}{{.plantuml caption="{caption}"}}'
    )
    text = f"{opening}\n{code.rstrip()}\n{end}\n"
    return text.replace("\n", newline)


def make_fake_plantuml(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "fake_plantuml.py",
) -> tuple[Path, Path]:
    """Tulis executable PlantUML palsu dan aktifkan lewat environment."""

    log = tmp_path / "plantuml-invocations.log"
    monkeypatch.setenv("FAKE_PLANTUML_LOG", str(log))
    script = tmp_path / name
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(FAKE_PLANTUML, encoding="utf-8", newline="\n")
    monkeypatch.setenv(PLANTUML_ENV_VAR, str(script))
    return script, log


def read_calls(log: Path) -> list[list[str]]:
    """Baca daftar argumen setiap pemanggilan PlantUML palsu."""

    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line]


def assert_option(arguments: list[str], flag: str, value: str) -> None:
    """Pastikan pasangan flag dan nilai muncul berurutan."""

    assert flag in arguments
    assert arguments[arguments.index(flag) + 1] == value


def render_markdown_file(
    markdown: str,
    workspace: str | Path,
    settings: RenderSettings | None = None,
    **overrides: object,
) -> Path:
    """Komposisi ``render_plantuml_text`` dan ``write_markdown`` untuk test."""
    resolved = resolve_settings(settings, dict(overrides))
    text = render_plantuml_text(markdown, workspace, resolved)
    target = Path(workspace) / resolved.filename
    write_markdown(target, text)
    return target


def test_extract_block_positions_and_caption() -> None:
    source = (
        "# BAB I\n\n" + plantuml_fence("Diagram pipeline", CODE_SEQUENCE) + "Setelah diagram.\n"
    )

    blocks = extract_blocks(source, path="bab1.md")

    assert len(blocks) == 1
    block = blocks[0]
    assert block.caption == "Diagram pipeline"
    assert block.code == CODE_SEQUENCE
    assert block.info == '{.plantuml caption="Diagram pipeline"}'
    assert block.line == 3
    assert block.start == 2
    assert block.end == 7
    assert block.indent == ""


def test_extract_ignores_regular_fence() -> None:
    source = "```python\nprint('```{.plantuml caption=\"palsu\"}')\n```\n\n" + plantuml_fence(
        "Diagram asli", CODE_OTHER
    )

    blocks = extract_blocks(source)

    assert len(blocks) == 1
    assert blocks[0].caption == "Diagram asli"
    assert blocks[0].code == CODE_OTHER


@pytest.mark.parametrize(
    ("opener", "closing"),
    [
        ('```{.plantuml caption="Diagram"}', "```"),
        ('```.plantuml caption="Diagram"', "```"),
        ('```plantuml caption="Diagram"', "```"),
        ('```{plantuml caption="Diagram"}', "```"),
        ('```{ .plantuml caption="Diagram" }', "```"),
        ('```plantuml {caption="Diagram"}', "```"),
        ('~~~plantuml caption="Diagram"', "~~~"),
        ('~~~{.plantuml caption="Diagram"}', "~~~"),
    ],
)
def test_extract_info_string_variants(opener: str, closing: str) -> None:
    source = plantuml_fence("Diagram", CODE_SEQUENCE, opener=opener, closing=closing)

    blocks = extract_blocks(source)

    assert len(blocks) == 1
    assert blocks[0].caption == "Diagram"


@pytest.mark.parametrize(
    ("opener", "caption"),
    [
        ('```{.plantuml caption="Diagram utama"}', "Diagram utama"),
        ("```{.plantuml caption='Diagram utama'}", "Diagram utama"),
        ('```{.plantuml caption="Diagram \\"kutip\\""}', 'Diagram "kutip"'),
    ],
)
def test_extract_caption_quoting(opener: str, caption: str) -> None:
    source = plantuml_fence("abaikan", CODE_SEQUENCE, opener=opener)

    blocks = extract_blocks(source)

    assert blocks[0].caption == caption


def test_extract_multiple_blocks_in_order() -> None:
    source = plantuml_fence("Pertama", CODE_SEQUENCE) + "\n" + plantuml_fence("Kedua", CODE_OTHER)

    blocks = extract_blocks(source)

    assert [block.caption for block in blocks] == ["Pertama", "Kedua"]
    assert blocks[0].start < blocks[1].start


@pytest.mark.parametrize("source", ["", "# Bab\n\nTanpa diagram.\n", "```python\nprint(1)\n```\n"])
def test_extract_no_blocks_returns_empty(source: str) -> None:
    assert extract_blocks(source) == []


def test_extract_caption_missing_rejected() -> None:
    source = "```{.plantuml}\n@startuml\nA -> B\n@enduml\n```\n"

    with pytest.raises(PlantUmlError, match="PLANTUML-INPUT"):
        extract_blocks(source, path="bab1.md")


def test_extract_caption_empty_rejected() -> None:
    source = '```{.plantuml caption=""}\n@startuml\nA -> B\n@enduml\n```\n'

    with pytest.raises(PlantUmlError, match="PLANTUML-INPUT"):
        extract_blocks(source)


def test_extract_empty_content_rejected() -> None:
    source = '```{.plantuml caption="Kosong"}\n\n```\n'

    with pytest.raises(PlantUmlError, match="PLANTUML-INPUT"):
        extract_blocks(source)


def test_extract_unclosed_plantuml_fence_rejected() -> None:
    source = '```{.plantuml caption="Diagram"}\n@startuml\nA -> B\n'

    with pytest.raises(PlantUmlError, match="tidak ditutup"):
        extract_blocks(source)


def test_extract_unclosed_regular_fence_is_ignored() -> None:
    assert extract_blocks("```python\nprint(1)\n") == []


def test_extract_four_space_indented_fence_rejected() -> None:
    source = '    ```{.plantuml caption="Diagram"}\n    A -> B\n    ```\n'

    with pytest.raises(PlantUmlError, match="diindentasi"):
        extract_blocks(source)


def test_render_hash_is_stable_for_same_source() -> None:
    assert render_hash(CODE_SEQUENCE) == render_hash(CODE_SEQUENCE + "\n\n")


def test_render_hash_changes_when_source_or_options_change() -> None:
    base = render_hash(CODE_SEQUENCE)

    assert render_hash(CODE_OTHER) != base
    assert render_hash(CODE_SEQUENCE, RenderOptions(dpi=96)) != base


@pytest.mark.parametrize("dpi", [0, -1, True, 1.5])
def test_render_options_reject_invalid_dpi(dpi: object) -> None:
    with pytest.raises(ValueError, match="dpi"):
        RenderOptions(dpi=dpi)  # type: ignore[arg-type]


def test_render_options_reject_invalid_background() -> None:
    with pytest.raises(ValueError, match="background"):
        RenderOptions(background="")


def test_render_markdown_file_writes_png_and_rewrites_markdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = tmp_path / "tugas"
    fake_plantuml, log = make_fake_plantuml(tmp_path, monkeypatch)
    source = (
        "# BAB I\n\n"
        + plantuml_fence("Diagram pipeline", CODE_SEQUENCE)
        + "\n"
        + plantuml_fence("Diagram kedua", CODE_OTHER)
        + "\nSelesai.\n"
    )

    output = render_markdown_file(source, base, plantuml=fake_plantuml)
    result = output.read_text(encoding="utf-8")

    images = sorted((base / "gambar").glob("plantuml-*.png"))
    assert len(images) == 2
    assert {image.name for image in images} == {
        f"plantuml-{render_hash(CODE_SEQUENCE)}.png",
        f"plantuml-{render_hash(CODE_OTHER)}.png",
    }
    assert all(image.read_bytes() == PNG_1X1 for image in images)
    assert len(read_calls(log)) == 2
    assert "```{.plantuml" not in result
    assert result.count("![") == 2
    assert f"![Diagram pipeline](gambar/plantuml-{render_hash(CODE_SEQUENCE)}.png)" in result
    assert f"![Diagram kedua](gambar/plantuml-{render_hash(CODE_OTHER)}.png)" in result
    assert result.startswith("# BAB I\n\n")
    assert result.endswith("Selesai.\n")

    arguments = read_calls(log)[0]
    assert "--png" in arguments
    assert_option(arguments, "--charset", "UTF-8")
    assert_option(arguments, "--threads", "1")
    assert_option(arguments, "--pragma", "layout=smetana")
    assert_option(arguments, "--skinparam", "dpi=192")
    assert "backgroundColor=white" in arguments
    assert "-secure" in arguments
    assert "-pipe" in arguments
    assert "--version" not in arguments


def test_render_markdown_file_sends_source_through_stdin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = tmp_path / "tugas"
    fake_plantuml, _ = make_fake_plantuml(tmp_path, monkeypatch)
    source_log = tmp_path / "stdin.bin"
    monkeypatch.setenv("FAKE_PLANTUML_SOURCE_LOG", str(source_log))
    source = plantuml_fence("Diagram pipeline", CODE_SEQUENCE)

    render_markdown_file(source, base, plantuml=fake_plantuml)

    assert source_log.read_bytes() == (CODE_SEQUENCE + "\n").encode("utf-8")


def test_render_markdown_file_reuses_workspace_png_without_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = tmp_path / "tugas"
    fake_plantuml, log = make_fake_plantuml(tmp_path, monkeypatch)
    source = plantuml_fence("Diagram pipeline", CODE_SEQUENCE)

    first = render_markdown_file(source, base, plantuml=fake_plantuml).read_text(encoding="utf-8")
    calls = read_calls(log)
    assert len(calls) == 1

    second = render_markdown_file(
        source,
        base,
        plantuml=tmp_path / "tidak-ada-plantuml",
    ).read_text(encoding="utf-8")

    assert second == first
    assert read_calls(log) == calls
    assert len(list((base / "gambar").glob("plantuml-*.png"))) == 1


def test_persistent_cache_is_used_without_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first_base = tmp_path / "build-1"
    second_base = tmp_path / "build-2"
    cache_dir = tmp_path / "cache"
    fake_plantuml, log = make_fake_plantuml(tmp_path, monkeypatch)
    source = plantuml_fence("Diagram pipeline", CODE_SEQUENCE)

    first = render_markdown_file(
        source,
        first_base,
        RenderSettings(plantuml=fake_plantuml, cache_dir=cache_dir),
    ).read_text(encoding="utf-8")

    cached_pngs = list(cache_dir.glob("plantuml-*.png"))
    cached_metadata = list(cache_dir.glob("plantuml-*.json"))
    assert len(cached_pngs) == 1
    assert len(cached_metadata) == 1
    payload = json.loads(cached_metadata[0].read_text(encoding="utf-8"))
    executable_stat = fake_plantuml.stat()
    assert payload["format"] == CACHE_FORMAT
    assert payload["render_hash"] == render_hash(CODE_SEQUENCE)
    assert payload["options"] == {"dpi": 192, "background": "white"}
    assert payload["source_date_epoch"] == plantuml_module.SOURCE_DATE_EPOCH
    assert payload["fingerprint"] == {
        "path": str(fake_plantuml),
        "mtime_ns": executable_stat.st_mtime_ns,
        "size": executable_stat.st_size,
    }
    assert payload["digest"] == cached_pngs[0].stem.removeprefix("plantuml-")
    calls = read_calls(log)
    assert len(calls) == 1

    second = render_markdown_file(
        source,
        second_base,
        RenderSettings(plantuml=tmp_path / "tidak-ada-plantuml", cache_dir=cache_dir),
    ).read_text(encoding="utf-8")

    assert second == first
    assert read_calls(log) == calls
    image_name = f"plantuml-{render_hash(CODE_SEQUENCE)}.png"
    assert (second_base / "gambar" / image_name).read_bytes() == PNG_1X1
    assert f"](gambar/{image_name})" in second


def test_persistent_cache_invalidated_by_source_options_fingerprint_and_epoch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache_dir = tmp_path / "cache"
    fake_plantuml, log = make_fake_plantuml(tmp_path, monkeypatch)

    render_markdown_file(
        plantuml_fence("Diagram satu", CODE_SEQUENCE),
        tmp_path / "build-1",
        RenderSettings(plantuml=fake_plantuml, cache_dir=cache_dir),
    )
    render_markdown_file(
        plantuml_fence("Diagram dua", CODE_OTHER),
        tmp_path / "build-2",
        RenderSettings(plantuml=fake_plantuml, cache_dir=cache_dir),
    )
    render_markdown_file(
        plantuml_fence("Diagram satu", CODE_SEQUENCE),
        tmp_path / "build-3",
        RenderSettings(
            plantuml=fake_plantuml,
            options=RenderOptions(dpi=96),
            cache_dir=cache_dir,
        ),
    )
    render_markdown_file(
        plantuml_fence("Diagram satu", CODE_SEQUENCE),
        tmp_path / "build-4",
        RenderSettings(
            plantuml=fake_plantuml,
            cache_dir=cache_dir,
            source_date_epoch="1700000000",
        ),
    )
    assert len(read_calls(log)) == 4
    assert len(list(cache_dir.glob("plantuml-*.png"))) == 4

    executable_stat = fake_plantuml.stat()
    os.utime(
        fake_plantuml,
        ns=(executable_stat.st_atime_ns, executable_stat.st_mtime_ns + 1_000_000_000),
    )
    render_markdown_file(
        plantuml_fence("Diagram satu", CODE_SEQUENCE),
        tmp_path / "build-5",
        RenderSettings(plantuml=fake_plantuml, cache_dir=cache_dir),
    )

    assert len(read_calls(log)) == 5
    assert len(list(cache_dir.glob("plantuml-*.png"))) == 5


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(b"bukan png", id="garbage"),
        pytest.param(VALID_PNG[:-8], id="truncated"),
    ],
)
def test_persistent_cache_corrupt_png_is_rerendered(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    payload: bytes,
) -> None:
    first_base = tmp_path / "build-1"
    second_base = tmp_path / "build-2"
    cache_dir = tmp_path / "cache"
    fake_plantuml, log = make_fake_plantuml(tmp_path, monkeypatch)
    source = plantuml_fence("Diagram pipeline", CODE_SEQUENCE)

    render_markdown_file(
        source,
        first_base,
        RenderSettings(plantuml=fake_plantuml, cache_dir=cache_dir),
    )
    cached_png = next(cache_dir.glob("plantuml-*.png"))
    cached_png.write_bytes(payload)

    render_markdown_file(
        source,
        second_base,
        RenderSettings(plantuml=fake_plantuml, cache_dir=cache_dir),
    )

    assert len(read_calls(log)) == 2
    assert cached_png.read_bytes() == PNG_1X1
    assert len(list(cache_dir.glob("plantuml-*.json"))) == 1


def test_render_markdown_file_without_blocks_writes_markdown_without_engine(
    tmp_path: Path,
) -> None:
    source = "# Bab\n\nTidak ada diagram.\n"
    workspace = tmp_path / "workspace"

    output = render_markdown_file(source, workspace, plantuml=tmp_path / "tidak-ada-plantuml")

    assert output == workspace / "document.md"
    assert output.read_text(encoding="utf-8") == source
    assert not (workspace / "gambar").exists()


def test_render_markdown_file_missing_engine_raises_clear_error(tmp_path: Path) -> None:
    source = plantuml_fence("Diagram pipeline", CODE_SEQUENCE)

    with pytest.raises(PlantUmlError, match="PLANTUML-MISSING") as error:
        render_markdown_file(
            source,
            tmp_path / "workspace",
            plantuml=tmp_path / "tidak-ada-plantuml",
        )

    assert "PlantUML tidak ditemukan" in error.value.message
    assert not (tmp_path / "workspace" / "document.md").exists()


def test_render_failure_reports_specific_error_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_plantuml, _ = make_fake_plantuml(tmp_path, monkeypatch)
    monkeypatch.setenv("FAKE_PLANTUML_EXIT", "200")
    monkeypatch.setenv("FAKE_PLANTUML_STDERR", "syntax error")

    with pytest.raises(PlantUmlError, match="PLANTUML-SYNTAX") as error:
        render_markdown_file(
            plantuml_fence("Diagram pipeline", CODE_SEQUENCE),
            tmp_path / "workspace",
            plantuml=fake_plantuml,
        )

    assert "syntax error" in error.value.message


def test_render_invalid_png_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_plantuml, _ = make_fake_plantuml(tmp_path, monkeypatch)
    script = fake_plantuml
    script.write_text(
        "import sys\nsys.stdin.buffer.read()\nsys.stdout.buffer.write(b'bukan png')\n",
        encoding="utf-8",
    )

    with pytest.raises(PlantUmlError, match="PLANTUML-OUTPUT"):
        render_markdown_file(
            plantuml_fence("Diagram pipeline", CODE_SEQUENCE),
            tmp_path / "workspace",
            plantuml=fake_plantuml,
        )


def test_existing_invalid_png_is_rerendered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_plantuml, _ = make_fake_plantuml(tmp_path, monkeypatch)
    source = plantuml_fence("Diagram pipeline", CODE_SEQUENCE)
    image = tmp_path / "workspace" / "gambar" / f"plantuml-{render_hash(CODE_SEQUENCE)}.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"bukan png")

    output = render_markdown_file(source, tmp_path / "workspace", plantuml=fake_plantuml)

    assert image.read_bytes() == PNG_1X1
    assert "plantuml-" in output.read_text(encoding="utf-8")


def test_find_plantuml_explicit_environment_and_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = tmp_path / "plantuml"
    script.write_text("", encoding="utf-8")

    assert find_plantuml(script) == str(script)
    monkeypatch.setenv(PLANTUML_ENV_VAR, str(script))
    assert find_plantuml() == str(script)
    monkeypatch.delenv(PLANTUML_ENV_VAR)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert find_plantuml() is None


def test_fence_indentation_and_container_prefix_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_plantuml, _ = make_fake_plantuml(tmp_path, monkeypatch)
    source = (
        '# Bab\n\n> ```{.plantuml caption="Diagram"}\n> @startuml\n> A -> B\n> @enduml\n> ```\n'
    )

    output = render_markdown_file(source, tmp_path / "workspace", plantuml=fake_plantuml)
    text = output.read_text(encoding="utf-8")

    assert "> ![Diagram](gambar/plantuml-" in text
    assert "```{.plantuml" not in text


def test_caption_with_square_brackets_and_backslash_escaped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_plantuml, _ = make_fake_plantuml(tmp_path, monkeypatch)
    source = plantuml_fence(r"Diagram [utama] dan \jalur", CODE_SEQUENCE)

    output = render_markdown_file(source, tmp_path / "workspace", plantuml=fake_plantuml)

    text = output.read_text(encoding="utf-8")
    assert r"![Diagram [utama\] dan \\jalur](gambar/plantuml-" in text


class _FakePackage:
    """Package port yang mencatat urutan panggilan tanpa menulis DOCX."""

    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.saved: Path | None = None

    def open(self, path: str | Path) -> None:
        """Catat pembukaan DOCX mentah."""

        self.events.append("open")

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Catat peran section yang diminta."""

        self.events.append("apply_sections")

    def apply_heading_numbering(self, num_id: int) -> None:
        self.events.append("apply_heading_numbering")

    def apply_update_fields(self) -> None:
        """Catat permintaan update field."""
        self.events.append("apply_update_fields")

    def verify(self) -> None:
        """Catat verifikasi package."""

        self.events.append("verify")

    def save(self, path: str | Path) -> None:
        """Catat penyimpanan hasil akhir dan tulis byte DOCX sintetis."""

        self.events.append("save")
        self.saved = Path(path)
        self.saved.write_bytes(b"docx")


class _FakeRunner:
    """Pemanggil Pandoc palsu yang mencatat perintah dan environment."""

    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.command: tuple[str, ...] = ()
        self.environment: dict[str, str] | None = None

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Catat perintah dan kembalikan hasil proses sintetis."""

        self.events.append("pandoc")
        self.command = command
        self.environment = env
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def _document(source: str) -> Document:
    return Document(source=source, front_matter={"format": "undip-msi"}, body_start=0)


def test_pipeline_materializes_plantuml_before_pandoc(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_plantuml, log = make_fake_plantuml(tmp_path, monkeypatch)
    source_text = "---\n---\n\n# Bab\n\n" + plantuml_fence("Diagram pipeline", CODE_SEQUENCE)
    source = tmp_path / "document.md"
    source.write_text(source_text, encoding="utf-8")
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)

    def fake_read(path: str | Path) -> Document:
        events.append("read")
        return _document(source_text)

    def fake_validate(front_matter: object) -> DocumentConfig:
        events.append("validate")
        return DocumentConfig(captions=CaptionConfig(enabled=False))

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    monkeypatch.setattr(pipeline, "validate_front_matter", fake_validate)
    output = tmp_path / "out" / "Tugas.docx"
    output.parent.mkdir()

    result = pipeline.build_document(
        source,
        output,
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
            plantuml=fake_plantuml,
            keep=True,
        ),
    )

    assert events == [
        "read",
        "validate",
        "pandoc",
        "open",
        "apply_heading_numbering",
        "apply_update_fields",
        "apply_sections",
        "verify",
        "save",
    ]
    assert result.materialized is not None
    materialized_text = result.materialized.read_text(encoding="utf-8")
    assert "```{.plantuml" not in materialized_text
    assert f"![Diagram pipeline](gambar/plantuml-{render_hash(CODE_SEQUENCE)}.png)" in (
        materialized_text
    )
    assert result.command[1] == str(result.materialized)
    assert len(read_calls(log)) == 1
    assert runner.environment is not None
    assert runner.environment["SOURCE_DATE_EPOCH"] == plantuml_module.SOURCE_DATE_EPOCH
    assert f"--resource-path={result.materialized.parent}{os.pathsep}{source.parent}" in (
        result.command
    )


def test_pipeline_keep_false_discards_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_text = "---\n---\n\n# Bab\n\nTanpa diagram.\n"
    source = tmp_path / "document.md"
    source.write_text(source_text, encoding="utf-8")
    events: list[str] = []
    runner = _FakeRunner(events)

    def fake_read(path: str | Path) -> Document:
        return _document(source_text)

    def fake_validate(front_matter: object) -> DocumentConfig:
        return DocumentConfig(captions=CaptionConfig(enabled=False))

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    monkeypatch.setattr(pipeline, "validate_front_matter", fake_validate)
    result = pipeline.build_document(
        source,
        tmp_path / "out" / "Tugas.docx",
        _FakePackage(events),
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
            keep=False,
        ),
    )

    assert result.workspace is not None
    assert not result.workspace.exists()
    assert result.materialized is not None
    assert not result.materialized.exists()


def test_pipeline_keep_true_preserves_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_text = "---\n---\n\n# Bab\n\nTanpa diagram.\n"
    source = tmp_path / "document.md"
    source.write_text(source_text, encoding="utf-8")
    events: list[str] = []

    def fake_read(path: str | Path) -> Document:
        return _document(source_text)

    def fake_validate(front_matter: object) -> DocumentConfig:
        return DocumentConfig(captions=CaptionConfig(enabled=False))

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    monkeypatch.setattr(pipeline, "validate_front_matter", fake_validate)
    result = pipeline.build_document(
        source,
        tmp_path / "out" / "Tugas.docx",
        _FakePackage(events),
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=_FakeRunner(events),
            pandoc_version="3.13",
            keep=True,
        ),
    )

    assert result.workspace is not None
    assert result.workspace.is_dir()
    assert result.materialized is not None
    assert result.materialized.is_file()


def test_pipeline_failure_discards_workspace_without_keep(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_text = "---\n---\n\n# Bab\n\nTanpa diagram.\n"
    source = tmp_path / "document.md"
    source.write_text(source_text, encoding="utf-8")
    events: list[str] = []

    def fake_read(path: str | Path) -> Document:
        return _document(source_text)

    def fake_validate(front_matter: object) -> DocumentConfig:
        return DocumentConfig(captions=CaptionConfig(enabled=False))

    def failing_runner(
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        del command, env
        events.append("pandoc")
        return SimpleNamespace(returncode=2, stdout="", stderr="pandoc gagal")

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    monkeypatch.setattr(pipeline, "validate_front_matter", fake_validate)
    workspace = tmp_path / "out" / "Tugas.build"
    with pytest.raises(pipeline.PipelineError, match="PIPELINE-PANDOC"):
        pipeline.build_document(
            source,
            tmp_path / "out" / "Tugas.docx",
            _FakePackage(events),
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=failing_runner,
                pandoc_version="3.13",
            ),
        )

    assert not workspace.exists()
