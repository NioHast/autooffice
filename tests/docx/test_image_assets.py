"""Tes validasi aset gambar dan penolakan fence PlantUML pada pipeline DOCX."""

import os
import struct
import zlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.engine import pipeline
from autooffice.docx.engine.assets import document_resource_paths
from autooffice.docx.validate import (
    ASSET_CODE,
    AssetError,
    ImageReference,
    image_references,
    validate_image_assets,
)

pytestmark = pytest.mark.unit

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SCAN = b"\x00\x01\xff\x00\x02\xff\xd0\x03"


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    """Bentuk satu chunk PNG lengkap dengan CRC."""
    checksum = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)


def png_bytes(width: int = 2, height: int = 2) -> bytes:
    """Bentuk PNG valid lengkap: signature, IHDR, IDAT, dan IEND."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    row = b"\x00" + b"\xff\xff\xff" * width
    return (
        PNG_SIGNATURE
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(row * height))
        + _png_chunk(b"IEND", b"")
    )


def jpeg_bytes(width: int = 2, height: int = 2) -> bytes:
    """Bentuk JPEG valid lengkap dengan SOF0, SOS, scan, dan EOI."""
    frame = struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"
    sof = b"\xff\xc0" + struct.pack(">H", len(frame) + 2) + frame
    sos_header = b"\x01" + b"\x01\x00" + b"\x00\x3f\x00"
    sos = b"\xff\xda" + struct.pack(">H", len(sos_header) + 2) + sos_header
    return b"\xff\xd8" + sof + sos + JPEG_SCAN + b"\xff\xd9"


def document(body: str) -> str:
    """Bungkus body dengan front matter minimal tanpa caption otomatis."""
    return (
        "---\n"
        'report_name: "Tugas"\n'
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "---\n\n"
        "# Bab\n\n"
        f"{body}"
    )


class _FakePackage:
    """Package port yang menulis byte DOCX sintetis tanpa membaca intermediate."""

    def open(self, path: str | Path) -> None:
        """Abaikan DOCX mentah karena runner palsu tidak menulis berkas."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Abaikan rencana peran section."""

    def apply_heading_numbering(self, num_id: int) -> None:
        """Abaikan numbering heading."""

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        """Abaikan verifikasi package."""

    def save(
        self,
        path: str | Path,
        *,
        caption_labels: dict[str, str] | None = None,
    ) -> None:
        """Tulis byte sintetis agar manifest punya tujuan nyata."""
        Path(path).write_bytes(b"docx")


class _RecordingRunner:
    """Pandoc palsu yang mencatat perintah dan selalu sukses."""

    def __init__(self) -> None:
        self.commands: list[tuple[str, ...]] = []

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Simpan argv lalu laporkan proses sukses."""
        del env
        self.commands.append(tuple(command))
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def build_document(
    tmp_path: Path,
    markdown: str,
    *,
    directory: str | None = None,
    runner: _RecordingRunner | None = None,
) -> tuple[pipeline.PipelineResult, _RecordingRunner]:
    """Jalankan pipeline pada ``document.md`` di ``tmp_path`` dengan runner palsu."""
    root = tmp_path / directory if directory is not None else tmp_path
    root.mkdir(parents=True, exist_ok=True)
    source = root / "document.md"
    source.write_text(markdown, encoding="utf-8", newline="\n")
    format_dir = tmp_path / "format"
    format_dir.mkdir(parents=True, exist_ok=True)
    recorder = _RecordingRunner() if runner is None else runner
    result = pipeline.build_document(
        source,
        root / "out" / "Tugas.docx",
        _FakePackage(),
        pipeline.PipelineOptions(
            reference=format_dir / "reference.docx",
            runner=recorder,
            pandoc_version="3.13",
        ),
    )
    return result, recorder


def test_valid_png_and_jpeg_images_build_succeeds(tmp_path: Path) -> None:
    image_dir = tmp_path / "naskah" / "gambar"
    image_dir.mkdir(parents=True)
    (image_dir / "logo.png").write_bytes(png_bytes(640, 480))
    (image_dir / "foto.jpg").write_bytes(jpeg_bytes(800, 600))
    markdown = document(
        "![Logo](gambar/logo.png){width=3cm}\n\n![Foto](gambar/foto.jpg){width=5cm}\n"
    )

    result, runner = build_document(tmp_path, markdown, directory="naskah")

    assert result.output.is_file()
    assert len(runner.commands) == 1


def test_image_only_in_format_asset_dir_builds(tmp_path: Path) -> None:
    format_dir = tmp_path / "format"
    format_dir.mkdir()
    (format_dir / "logo.jpg").write_bytes(jpeg_bytes())
    markdown = document("![Logo](logo.jpg)\n")

    result, _ = build_document(tmp_path, markdown, directory="naskah")

    assert result.output.is_file()


def test_default_format_logo_is_valid(tmp_path: Path) -> None:
    reference = resolve_reference()
    source = tmp_path / "naskah" / "document.md"

    assert (reference.parent / "logo.jpg").is_file()
    assert (
        validate_image_assets(
            "![Logo](logo.jpg)\n",
            source,
            resource_dirs=document_resource_paths(source, reference),
        )
        is None
    )


def test_document_folder_wins_over_format_asset_dir(tmp_path: Path) -> None:
    source_dir = tmp_path / "naskah"
    format_dir = tmp_path / "format"
    source_dir.mkdir()
    format_dir.mkdir()
    (source_dir / "logo.png").write_bytes(png_bytes())
    (format_dir / "logo.png").write_bytes(b"bukan png")
    markdown = document("![Logo](logo.png)\n")

    result, _ = build_document(tmp_path, markdown, directory="naskah")

    assert result.output.is_file()


def test_image_missing_from_document_and_format_rejected(tmp_path: Path) -> None:
    markdown = document("![Logo](logo.jpg)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown, directory="naskah")

    assert error.value.code == ASSET_CODE
    assert "logo.jpg" in str(error.value)
    assert "tidak ditemukan" in str(error.value)


def test_format_asset_dir_without_logo_rejected(tmp_path: Path) -> None:
    format_dir = tmp_path / "format"
    format_dir.mkdir()
    (format_dir / "lain.txt").write_text("bukan gambar", encoding="utf-8")
    markdown = document("![Logo](logo.jpg)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown, directory="naskah")

    assert error.value.code == ASSET_CODE
    assert "logo.jpg" in str(error.value)
    assert "tidak ditemukan" in str(error.value)


def test_absolute_image_path_rejected(tmp_path: Path) -> None:
    format_dir = tmp_path / "format"
    format_dir.mkdir()
    logo = format_dir / "logo.jpg"
    logo.write_bytes(jpeg_bytes())
    markdown = document(f"![Logo]({logo.as_posix()})\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown, directory="naskah")

    assert error.value.code == ASSET_CODE
    assert "path absolut tidak didukung" in str(error.value)


def test_pandoc_resource_path_prioritizes_document_folder(tmp_path: Path) -> None:
    source = tmp_path / "naskah" / "document.md"
    reference = tmp_path / "format" / "reference.docx"

    command = pipeline.build_pandoc_command(source, tmp_path / "out.docx", reference)

    argument = next(item for item in command if item.startswith("--resource-path="))
    entries = argument.split("=", 1)[1].split(os.pathsep)
    assert entries == [str(source.parent), str(reference.parent)]


def test_workspace_image_shadows_document_and_is_validated(tmp_path: Path) -> None:
    source_dir = tmp_path / "naskah"
    source_dir.mkdir()
    (source_dir / "logo.png").write_bytes(png_bytes())
    workspace = source_dir / "out" / "Tugas.build"
    workspace.mkdir(parents=True)
    (workspace / "logo.png").write_bytes(b"bukan png")
    markdown = document("![Logo](logo.png)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown, directory="naskah")

    assert error.value.code == ASSET_CODE
    assert "logo.png" in str(error.value)
    assert "signature PNG tidak valid" in str(error.value)


def test_workspace_image_wins_and_matches_pandoc_resource_path(tmp_path: Path) -> None:
    source_dir = tmp_path / "naskah"
    source_dir.mkdir()
    (source_dir / "logo.png").write_bytes(b"bukan png")
    workspace = source_dir / "out" / "Tugas.build"
    workspace.mkdir(parents=True)
    (workspace / "logo.png").write_bytes(png_bytes())
    format_dir = tmp_path / "format"
    format_dir.mkdir()
    markdown = document("![Logo](logo.png)\n")

    result, runner = build_document(tmp_path, markdown, directory="naskah")

    assert result.output.is_file()
    argument = next(item for item in runner.commands[0] if item.startswith("--resource-path="))
    entries = argument.split("=", 1)[1].split(os.pathsep)
    assert entries == [str(workspace), str(source_dir), str(format_dir)]


def test_missing_image_reports_reference_and_line(tmp_path: Path) -> None:
    markdown = document("![Hilang](gambar/hilang.png)\n")
    source = tmp_path / "document.md"
    line = markdown[: markdown.index("![Hilang]")].count("\n") + 1

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert error.value.source == source
    assert error.value.line == line
    assert "gambar/hilang.png" in str(error.value)
    assert "tidak ditemukan" in str(error.value)
    assert f"{source}:{line}:" in str(error.value)


def test_image_outside_document_directory_rejected(tmp_path: Path) -> None:
    (tmp_path / "luar.png").write_bytes(png_bytes())
    markdown = document("![Luar](../luar.png)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown, directory="naskah")

    assert error.value.code == ASSET_CODE
    assert "di luar root" in str(error.value)


def test_parent_segment_inside_root_rejected(tmp_path: Path) -> None:
    image_dir = tmp_path / "gambar"
    image_dir.mkdir()
    (tmp_path / "logo.png").write_bytes(png_bytes())
    markdown = document("![Logo](gambar/../logo.png)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "di luar root" in str(error.value)


def test_symlink_outside_root_rejected_despite_format_fallback(tmp_path: Path) -> None:
    outside = tmp_path / "luar.jpg"
    outside.write_bytes(jpeg_bytes())
    source_dir = tmp_path / "naskah"
    format_dir = tmp_path / "format"
    source_dir.mkdir()
    format_dir.mkdir()
    (format_dir / "logo.jpg").write_bytes(jpeg_bytes())
    _symlink_or_skip(source_dir / "logo.jpg", outside)
    markdown = document("![Logo](logo.jpg)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown, directory="naskah")

    assert error.value.code == ASSET_CODE
    assert "logo.jpg" in str(error.value)
    assert "di luar root" in str(error.value)


def test_symlink_inside_same_root_allowed(tmp_path: Path) -> None:
    source_dir = tmp_path / "naskah"
    image_dir = source_dir / "gambar"
    image_dir.mkdir(parents=True)
    (image_dir / "logo.png").write_bytes(png_bytes())
    _symlink_or_skip(source_dir / "logo.png", image_dir / "logo.png")
    markdown = document("![Logo](logo.png)\n")

    result, _ = build_document(tmp_path, markdown, directory="naskah")

    assert result.output.is_file()


def test_windows_drive_relative_path_rejected(tmp_path: Path) -> None:
    markdown = document("![Logo](C:logo.png)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "path absolut tidak didukung" in str(error.value)


def test_corrupt_image_rejected(tmp_path: Path) -> None:
    (tmp_path / "rusak.png").write_bytes(b"bukan png")
    markdown = document("![Rusak](rusak.png)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "signature PNG tidak valid" in str(error.value)


def test_image_with_angle_destination_and_space_builds(tmp_path: Path) -> None:
    image_dir = tmp_path / "gambar"
    image_dir.mkdir()
    (image_dir / "logo besar.png").write_bytes(png_bytes())
    markdown = document("![Logo](<gambar/logo besar.png>)\n")

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


def test_image_with_title_and_parentheses_builds(tmp_path: Path) -> None:
    image_dir = tmp_path / "gambar"
    image_dir.mkdir()
    (image_dir / "logo(1).png").write_bytes(png_bytes())
    markdown = document('![Logo](gambar/logo(1).png "judul gambar")\n')

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


@pytest.mark.parametrize(
    ("opening", "closing"),
    [
        ('```{.plantuml caption="Alur"}', "```"),
        ("```plantuml", "```"),
        ("~~~{.plantuml}", "~~~"),
        ("```{ .foo .plantuml }", "```"),
    ],
)
def test_plantuml_fence_rejected(opening: str, closing: str, tmp_path: Path) -> None:
    markdown = document(f"{opening}\n@startuml\nA -> B: Halo\n@enduml\n{closing}\n")
    runner = _RecordingRunner()

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown, runner=runner)

    assert error.value.code == ASSET_CODE
    message = str(error.value)
    assert "fence plantuml tidak didukung" in message
    assert "render" in message
    assert "PNG" in message
    assert "gambar" in message
    assert runner.commands == []


@pytest.mark.parametrize(
    "body",
    [
        "```markdown\n![Hilang](hilang.png)\n```\n",
        "    ![Hilang](hilang.png)\n",
        "`![Hilang](hilang.png)`\n",
        "<pre>\n![Hilang](hilang.png)\n</pre>\n",
    ],
)
def test_image_in_code_context_ignored(body: str, tmp_path: Path) -> None:
    markdown = document(body)

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


def test_escaped_image_marker_is_text(tmp_path: Path) -> None:
    markdown = document("\\![Bukan gambar](hilang.png)\n")

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


def test_image_inside_html_comment_ignored(tmp_path: Path) -> None:
    markdown = document("<!-- ![Hilang](hilang.png) -->\n")

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


def test_inline_pre_image_ignored(tmp_path: Path) -> None:
    markdown = document("Teks <pre>![Hilang](hilang.png)</pre> lanjut\n")

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


def test_positioned_pre_text_does_not_mask_images(tmp_path: Path) -> None:
    markdown = document("`<pre>` lalu <!-- <pre> --> lalu ![Hilang](hilang.png)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "hilang.png" in str(error.value)
    assert "tidak ditemukan" in str(error.value)


def test_inline_code_image_is_validated(tmp_path: Path) -> None:
    markdown = document("<code>![Hilang](hilang.png)</code>\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "hilang.png" in str(error.value)
    assert "tidak ditemukan" in str(error.value)


def test_image_references_ignores_html_comment_and_inline_pre() -> None:
    markdown = "<!-- ![A](a.png) -->\nTeks <pre>![B](b.png)</pre> ![C](c.png)\n"

    assert image_references(markdown) == (ImageReference(2, "c.png"),)


def _symlink_or_skip(link: Path, target: Path) -> None:
    """Buat symlink berkas atau lewati tes bila platform tidak mengizinkan."""
    try:
        link.symlink_to(target)
    except OSError as exc:  # pragma: no cover - izin symlink Windows
        pytest.skip(f"symlink berkas tidak tersedia: {exc}")


@pytest.mark.parametrize(
    "target",
    [
        "https://example.com/gambar.png",
        "data:image/png;base64,AAAA",
        "HTTP://example.com/gambar.png",
    ],
)
def test_remote_image_references_rejected(target: str, tmp_path: Path) -> None:
    markdown = document(f"![Remote]({target})\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "gambar dari URL tidak didukung" in str(error.value)
    assert "unduh ke folder dokumen sebagai PNG/JPEG" in str(error.value)


def test_image_references_parses_inline_and_marks_reference_style() -> None:
    markdown = (
        "![Satu](a.png)\n"
        "![Dua](b.png){width=2cm}\n"
        "\\![Tiga](c.png)\n"
        "![Empat][referensi]\n"
        "\n"
        "[referensi]: d.png\n"
        "```\n"
        "![Lima](e.png)\n"
        "```\n"
    )

    assert image_references(markdown) == (
        ImageReference(1, "a.png"),
        ImageReference(2, "b.png"),
        ImageReference(4, "d.png", reference=True),
    )


@pytest.mark.parametrize(
    "body",
    [
        "![Empat][ref]\n\n[ref]: gambar/logo.png\n",
        "![Empat][]\n\n[Empat]: gambar/logo.png\n",
        "![Empat]\n\n[Empat]: gambar/logo.png\n",
    ],
)
def test_reference_style_image_rejected(body: str, tmp_path: Path) -> None:
    image_dir = tmp_path / "gambar"
    image_dir.mkdir()
    (image_dir / "logo.png").write_bytes(png_bytes())
    markdown = document(body)

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "gambar referensi tidak didukung" in str(error.value)
    assert "gunakan ![alt](path) inline" in str(error.value)


def test_reference_style_remote_image_rejected(tmp_path: Path) -> None:
    markdown = document("![Remote][ref]\n\n[ref]: https://example.com/gambar.png\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "gambar referensi tidak didukung" in str(error.value)


def test_image_references_handles_multiline_alt() -> None:
    assert image_references("![Alt\ntext](a.png)\n") == (ImageReference(1, "a.png"),)


def test_multiline_alt_image_is_validated(tmp_path: Path) -> None:
    image_dir = tmp_path / "gambar"
    image_dir.mkdir()
    (image_dir / "logo.png").write_bytes(png_bytes())
    markdown = document("![Alt\ntext](gambar/logo.png)\n")

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


def test_image_references_handles_nested_alt_and_escaped_destination() -> None:
    markdown = (
        "![Alt [nested]](gambar/a\\)b.png)\n"
        "![Alt \\[x\\]](gambar/c.png)\n"
        "![Angle](<gambar/a\\>b.png>)\n"
    )

    assert image_references(markdown) == (
        ImageReference(1, "gambar/a)b.png"),
        ImageReference(2, "gambar/c.png"),
        ImageReference(3, "gambar/a>b.png"),
    )


@pytest.mark.parametrize(
    "markdown",
    [
        "![Alt](a.png (judul))\n",
        "![Alt](a.png 'judul')\n",
        '![Alt](a.png "judul")\n',
    ],
)
def test_image_references_accepts_title_forms(markdown: str) -> None:
    assert image_references(markdown) == (ImageReference(1, "a.png"),)


@pytest.mark.parametrize(
    "markdown",
    [
        "![Alt\n",
        "![Alt] tanpa tujuan\n",
        "![Alt](gambar.png\n",
        "![Alt](<gambar.png)\n",
        "![Alt](gambar(1.png)\n",
        '![Alt](gambar.png "judul)\n',
        "![Alt](gambar.png (judul)\n",
        "![Alt](gambar.png [x])\n",
        '![Alt](gambar.png "judul" tambahan)\n',
    ],
)
def test_image_references_ignores_malformed_inline_images(markdown: str) -> None:
    assert image_references(markdown) == ()


def test_fence_without_plantuml_info_is_not_rejected(tmp_path: Path) -> None:
    markdown = document("```\nplantuml\n```\n\n```{.plantuml-extra}\nteks\n```\n")

    result, _ = build_document(tmp_path, markdown)

    assert result.output.is_file()


def test_remote_prefix_is_case_insensitive(tmp_path: Path) -> None:
    markdown = document("![Remote](HTTP://example.com/gambar.png)\n")

    with pytest.raises(AssetError) as error:
        build_document(tmp_path, markdown)

    assert error.value.code == ASSET_CODE
    assert "gambar dari URL tidak didukung" in str(error.value)


def test_validate_image_assets_accepts_document_without_images(tmp_path: Path) -> None:
    assert (
        validate_image_assets(
            document("Teks tanpa gambar.\n"),
            tmp_path / "document.md",
            resource_dirs=(tmp_path,),
        )
        is None
    )
