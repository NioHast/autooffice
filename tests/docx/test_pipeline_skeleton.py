"""Tes skema config, pembacaan dokumen, dan urutan pipeline dengan package palsu."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.config.resolve import resolve_reference
from autooffice.docx.config.schema import (
    CaptionConfig,
    DocumentConfig,
    validate_front_matter,
)
from autooffice.docx.document import Document, read_document
from autooffice.docx.engine import pipeline
from autooffice.docx.errors import ConfigError, PipelineError
from autooffice.docx.numbering import ARABIC_DOTTED, ROMAN_CHAPTER
from autooffice.docx.package import (
    NumberingError,
    PackageOpenError,
    PackageSaveError,
    PackageVerifyError,
)


class _FakePackage:
    """Package port yang mencatat urutan panggilan tanpa menulis DOCX."""

    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.roles: tuple[str, ...] = ()
        self.saved: Path | None = None
        self.verified_caption_labels: dict[str, str] | None = None
        self.saved_caption_labels: dict[str, str] | None = None

    def open(self, path: str | Path) -> None:
        """Catat pembukaan DOCX mentah."""
        self.events.append("open")

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Catat peran section yang diminta."""
        self.events.append("apply_sections")
        self.roles = roles

    def apply_heading_numbering(self, num_id: int) -> None:
        self.events.append("apply_heading_numbering")

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        """Catat verifikasi package dan label caption yang dipakai."""
        self.events.append("verify")
        self.verified_caption_labels = caption_labels

    def save(self, path: str | Path, *, caption_labels: dict[str, str]) -> None:
        """Catat penyimpanan, label caption, dan tulis byte DOCX sintetis."""
        self.events.append("save")
        self.saved = Path(path)
        self.saved_caption_labels = caption_labels
        self.saved.write_bytes(b"docx")


class _FakeRunner:
    """Pemanggil Pandoc palsu yang mencatat perintah dan status keluar."""

    def __init__(self, events: list[str], *, returncode: int = 0) -> None:
        self.events = events
        self.returncode = returncode
        self.command: tuple[str, ...] = ()

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Catat perintah dan kembalikan hasil proses sintetis."""
        self.events.append("pandoc")
        self.command = command
        return SimpleNamespace(returncode=self.returncode, stdout="", stderr="pandoc gagal")


def _document() -> Document:
    """Dokumen sintetis dengan front matter minimal."""
    return Document(source="---\n---\n", front_matter={"format": "undip-msi"}, body_start=0)


def test_unknown_front_matter_key_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-UNKNOWN-KEY"):
        validate_front_matter({"theme": "indigo"})


def test_wrong_front_matter_type_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter({"toc": "yes"})
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter({"glossary": 1})


def test_removed_keys_are_unknown() -> None:
    for removed in ("pagination", "tables", "lists"):
        with pytest.raises(ConfigError, match="CONFIG-UNKNOWN-KEY"):
            validate_front_matter({removed: {}})


def test_valid_front_matter_is_normalized() -> None:
    config = validate_front_matter(
        {
            "title": "Contoh",
            "glossary": "terms.txt",
            "captions": {"enabled": False},
            "titles": {"toc": "DAFTAR ISI"},
            "toc": True,
        }
    )

    assert config.glossary == "terms.txt"
    assert config.captions.enabled is False
    assert config.titles.toc == "DAFTAR ISI"
    assert config.toc is True


def test_toc_defaults_to_enabled() -> None:
    config = validate_front_matter(
        {"captions": {"enabled": False}, "titles": {"toc": "DAFTAR ISI"}}
    )

    assert config.toc is True
    assert DocumentConfig().toc is True


def test_heading_numbering_defaults_to_roman_chapter() -> None:
    config = validate_front_matter({"captions": {"enabled": False}, "toc": False})

    assert config.heading_numbering == ROMAN_CHAPTER
    assert DocumentConfig().heading_numbering == ROMAN_CHAPTER


def test_heading_numbering_accepts_supported_values_case_insensitively() -> None:
    for raw, expected in (("arabic_dotted", ARABIC_DOTTED), ("BAB_ROMAN", ROMAN_CHAPTER)):
        config = validate_front_matter(
            {"captions": {"enabled": False}, "toc": False, "heading_numbering": raw}
        )

        assert config.heading_numbering == expected


def test_unknown_heading_numbering_is_rejected_with_choices() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE") as error:
        validate_front_matter({"heading_numbering": "upper_roman"})

    assert "bab_roman" in error.value.message
    assert "arabic_dotted" in error.value.message
    assert "upper_roman" in error.value.message


def test_non_text_heading_numbering_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter({"heading_numbering": 1})


def test_caption_config_is_normalized_from_front_matter() -> None:
    config = validate_front_matter(
        {
            "captions": {
                "table": {"label": " Tabel "},
                "figure": {"label": "Gambar"},
                "equation": {"label": "Persamaan"},
                "separator": ": ",
            },
            "titles": {"toc": "DAFTAR ISI"},
        }
    )

    assert config.captions == CaptionConfig(
        enabled=True,
        table_label="Tabel",
        figure_label="Gambar",
        equation_label="Persamaan",
        separator=": ",
    )


def test_missing_caption_label_is_rejected_with_key_list() -> None:
    with pytest.raises(ConfigError, match="CAPTION-CONFIG") as error:
        validate_front_matter(
            {
                "captions": {"table": {"label": "Tabel"}},
                "titles": {"toc": "DAFTAR ISI"},
            }
        )

    assert "figure.label" in error.value.message
    assert "table.label" not in error.value.message


def test_disabled_captions_do_not_require_labels() -> None:
    config = validate_front_matter(
        {
            "captions": {"enabled": False},
            "titles": {"toc": "DAFTAR ISI"},
        }
    )

    assert config.captions.enabled is False
    assert config.captions.table_label is None
    assert config.captions.figure_label is None
    assert config.captions.equation_label is None


def test_captions_true_requires_labels() -> None:
    with pytest.raises(ConfigError, match="CAPTION-CONFIG") as error:
        validate_front_matter({"captions": True, "titles": {"toc": "DAFTAR ISI"}})

    assert "table.label" in error.value.message
    assert "figure.label" in error.value.message


def test_unknown_caption_key_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-UNKNOWN-KEY"):
        validate_front_matter(
            {
                "captions": {
                    "table": {"label": "Tabel"},
                    "figure": {"label": "Gambar"},
                    "prefix": "x",
                },
                "titles": {"toc": "DAFTAR ISI"},
            }
        )


def test_duplicate_caption_labels_are_rejected() -> None:
    with pytest.raises(ConfigError, match="CAPTION-CONFIG") as error:
        validate_front_matter(
            {
                "captions": {
                    "table": {"label": "Tabel"},
                    "figure": {"label": "tabel"},
                },
                "titles": {"toc": "DAFTAR ISI"},
            }
        )

    assert "duplikat" in error.value.message


def test_multi_token_caption_label_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE") as error:
        validate_front_matter(
            {
                "captions": {
                    "table": {"label": "Tabel Data"},
                    "figure": {"label": "Gambar"},
                },
                "titles": {"toc": "DAFTAR ISI"},
            }
        )

    assert "satu token" in error.value.message


def test_non_map_caption_value_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter({"captions": "on", "titles": {"toc": "DAFTAR ISI"}})


def test_non_boolean_caption_enabled_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter(
            {
                "captions": {"enabled": "true"},
                "titles": {"toc": "DAFTAR ISI"},
            }
        )


def test_missing_toc_title_is_rejected_when_toc_active() -> None:
    with pytest.raises(ConfigError, match="TOC-TITLE"):
        validate_front_matter({"captions": {"enabled": False}})


def test_bibliography_title_is_required_for_bibliography() -> None:
    with pytest.raises(ConfigError, match="BIBLIOGRAPHY-TITLE") as error:
        validate_front_matter(
            {
                "captions": {"enabled": False},
                "titles": {"toc": "DAFTAR ISI"},
                "bibliography": "references.bib",
            }
        )

    assert "titles.bibliography" in error.value.message


def test_bibliography_title_is_required_for_csl() -> None:
    with pytest.raises(ConfigError, match="BIBLIOGRAPHY-TITLE"):
        validate_front_matter(
            {
                "captions": {"enabled": False},
                "titles": {"toc": "DAFTAR ISI"},
                "csl": "gaya.csl",
            }
        )


def test_bibliography_title_is_optional_without_citation() -> None:
    config = validate_front_matter(
        {"captions": {"enabled": False}, "titles": {"toc": "DAFTAR ISI"}}
    )

    assert config.titles.bibliography is None


def test_bibliography_title_is_normalized() -> None:
    config = validate_front_matter(
        {
            "captions": {"enabled": False},
            "titles": {"toc": "DAFTAR ISI", "bibliography": " DAFTAR PUSTAKA "},
            "bibliography": "references.bib",
        }
    )

    assert config.titles.bibliography == "DAFTAR PUSTAKA"


def test_toc_disabled_does_not_require_toc_title() -> None:
    config = validate_front_matter({"captions": {"enabled": False}, "toc": False})

    assert config.toc is False
    assert config.titles.toc is None


def test_unknown_title_key_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-UNKNOWN-KEY"):
        validate_front_matter(
            {
                "captions": {"enabled": False},
                "titles": {"toc": "DAFTAR ISI", "daftar-isi": "x"},
            }
        )


def test_non_text_title_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter(
            {
                "captions": {"enabled": False},
                "titles": {"toc": True},
            }
        )


def test_empty_title_is_rejected() -> None:
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter(
            {
                "captions": {"enabled": False},
                "titles": {"toc": "  "},
            }
        )


def test_read_document_separates_front_matter(tmp_path: Path) -> None:
    path = tmp_path / "document.md"
    path.write_text("---\ntitle: Contoh\ntoc: true\n---\n\n# Bab\n", encoding="utf-8")

    document = read_document(path)

    assert document.front_matter == {"title": "Contoh", "toc": True}
    assert document.body.strip() == "# Bab"
    assert document.source[document.body_start :] == document.body


def test_resolve_reference_uses_default_format() -> None:
    reference = resolve_reference()

    assert reference.name == "reference.docx"
    assert reference.is_file()


def test_resolve_reference_reports_missing_format(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="CONFIG-REFERENCE"):
        resolve_reference("missing", root=tmp_path)


def test_pipeline_calls_stages_in_fixed_order(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)

    def fake_read(path: str | Path) -> Document:
        events.append("read")
        return _document()

    def fake_validate(front_matter: object) -> DocumentConfig:
        events.append("validate")
        return DocumentConfig()

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    monkeypatch.setattr(pipeline, "validate_front_matter", fake_validate)
    source = tmp_path / "document.md"
    source.write_text("---\n---\n", encoding="utf-8")
    result = pipeline.build_document(
        source,
        tmp_path / "Tugas.docx",
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
        ),
    )

    assert events == [
        "read",
        "validate",
        "pandoc",
        "open",
        "apply_heading_numbering",
        "apply_sections",
        "verify",
        "save",
    ]
    assert package.roles == ("body",)
    assert package.saved is not None
    assert package.saved.parent == tmp_path
    assert package.saved.name.startswith(".Tugas.docx.")
    assert package.saved.name.endswith(".tmp")
    assert result.intermediate.name == "Tugas.pandoc.docx"
    assert result.command[0] == "pandoc"
    assert result.command[result.command.index("--filter") + 1] == "autooffice-pandoc-filter"
    assert not any(item.startswith("--metadata=captions=") for item in result.command)
    assert result.manifest == tmp_path / "build.json"
    assert result.manifest.is_file()


def test_pipeline_passes_caption_labels_to_verify_and_save(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)
    config = DocumentConfig(
        captions=CaptionConfig(
            enabled=True,
            table_label="Tab",
            figure_label="Gbr",
            equation_label="Pers",
        )
    )
    source = tmp_path / "document.md"
    source.write_text("---\n---\n", encoding="utf-8")
    monkeypatch.setattr(pipeline, "read_document", lambda path: _document())
    monkeypatch.setattr(pipeline, "validate_front_matter", lambda front_matter: config)

    pipeline.build_document(
        source,
        tmp_path / "Tugas.docx",
        package,
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
        ),
    )

    expected = {"table": "Tab", "figure": "Gbr", "equation": "Pers"}
    assert package.verified_caption_labels == expected
    assert package.saved_caption_labels == expected


def test_pipeline_wraps_package_verify_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)
    source = tmp_path / "document.md"
    source.write_text("---\n---\n", encoding="utf-8")

    def fail_verify(*, caption_labels: dict[str, str] | None = None) -> None:
        raise PackageVerifyError(
            "1 pelanggaran: PACKAGE-ABSOLUTE-PATH docProps/custom.xml: csl",
            code="PACKAGE-ABSOLUTE-PATH",
        )

    monkeypatch.setattr(pipeline, "read_document", lambda path: _document())
    monkeypatch.setattr(pipeline, "validate_front_matter", lambda front_matter: DocumentConfig())
    monkeypatch.setattr(package, "verify", fail_verify)

    with pytest.raises(PipelineError) as error:
        pipeline.build_document(
            source,
            tmp_path / "Tugas.docx",
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert error.value.code == "PACKAGE-ABSOLUTE-PATH"
    assert "PACKAGE-ABSOLUTE-PATH" in str(error.value)


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (PackageVerifyError("pelanggaran", code="PACKAGE-VERIFY"), "PACKAGE-VERIFY"),
        (PackageSaveError("disk penuh"), "PACKAGE-SAVE"),
    ],
)
def test_pipeline_wraps_package_save_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    code: str,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)
    source = tmp_path / "document.md"
    source.write_text("---\n---\n", encoding="utf-8")

    def fail_save(path: str | Path, *, caption_labels: dict[str, str]) -> None:
        del caption_labels
        raise error

    monkeypatch.setattr(pipeline, "read_document", lambda path: _document())
    monkeypatch.setattr(pipeline, "validate_front_matter", lambda front_matter: DocumentConfig())
    monkeypatch.setattr(package, "save", fail_save)

    with pytest.raises(PipelineError) as captured:
        pipeline.build_document(
            source,
            tmp_path / "Tugas.docx",
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert captured.value.code == code


@pytest.mark.parametrize(
    ("method", "error", "code"),
    [
        ("open", PackageOpenError("bukan DOCX valid"), "PACKAGE-OPEN"),
        ("apply_heading_numbering", NumberingError("numId tidak valid"), "PACKAGE-NUMBERING"),
    ],
)
def test_pipeline_wraps_package_open_and_numbering_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    error: Exception,
    code: str,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)
    source = tmp_path / "document.md"
    source.write_text("---\n---\n", encoding="utf-8")

    def fail_open(path: str | Path) -> None:
        raise error

    def fail_numbering(num_id: int) -> None:
        raise error

    monkeypatch.setattr(pipeline, "read_document", lambda path: _document())
    monkeypatch.setattr(pipeline, "validate_front_matter", lambda front_matter: DocumentConfig())
    monkeypatch.setattr(package, method, fail_open if method == "open" else fail_numbering)

    with pytest.raises(PipelineError) as captured:
        pipeline.build_document(
            source,
            tmp_path / "Tugas.docx",
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert captured.value.code == code


def test_pipeline_missing_citation_asset_uses_pipeline_asset_code(
    tmp_path: Path,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)
    source = tmp_path / "document.md"
    source.write_text(
        "---\n"
        'report_name: "Tugas"\n'
        "format: undip-msi\n"
        "toc: false\n"
        "captions:\n"
        "  enabled: false\n"
        "titles:\n"
        '  bibliography: "DAFTAR PUSTAKA"\n'
        "csl: tidak-ada.csl\n"
        "---\n\n"
        "# Bab\n\n"
        "Isi.\n",
        encoding="utf-8",
    )

    with pytest.raises(PipelineError) as error:
        pipeline.build_document(
            source,
            tmp_path / "Tugas.docx",
            package,
            pipeline.PipelineOptions(
                reference=tmp_path / "reference.docx",
                runner=runner,
                pandoc_version="3.13",
            ),
        )

    assert error.value.code == "PIPELINE-ASSET"
    assert "csl" in str(error.value)
    assert "tidak-ada.csl" in str(error.value)
    assert runner.events == []


def test_pipeline_stops_before_package_on_pandoc_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events, returncode=2)

    def fake_read(path: str | Path) -> Document:
        events.append("read")
        return _document()

    def fake_validate(front_matter: object) -> DocumentConfig:
        events.append("validate")
        return DocumentConfig(captions=CaptionConfig(enabled=False))

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    monkeypatch.setattr(pipeline, "validate_front_matter", fake_validate)

    with pytest.raises(PipelineError, match="PIPELINE-PANDOC"):
        pipeline.build_document(
            tmp_path / "document.md",
            tmp_path / "Tugas.docx",
            package,
            pipeline.PipelineOptions(reference=tmp_path / "reference.docx", runner=runner),
        )

    assert events == ["read", "validate", "pandoc"]
    assert not any(item.startswith("--metadata=captions=") for item in runner.command)


def test_pipeline_validates_before_running_pandoc(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    package = _FakePackage(events)
    runner = _FakeRunner(events)

    def fake_read(path: str | Path) -> Document:
        events.append("read")
        return Document(source="---\n---\n", front_matter={"unknown": 1}, body_start=0)

    monkeypatch.setattr(pipeline, "read_document", fake_read)

    with pytest.raises(ConfigError, match="CONFIG-UNKNOWN-KEY"):
        pipeline.build_document(
            tmp_path / "document.md",
            tmp_path / "Tugas.docx",
            package,
            pipeline.PipelineOptions(reference=tmp_path / "reference.docx", runner=runner),
        )

    assert events == ["read"]


def test_pandoc_command_includes_document_resource_path(tmp_path: Path) -> None:
    source = tmp_path / "naskah" / "document.md"
    command = pipeline.build_pandoc_command(
        source,
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
    )

    resource_argument = next(item for item in command if item.startswith("--resource-path="))
    entries = resource_argument.split("=", 1)[1].split(os.pathsep)
    assert str(source.parent) in entries
    assert str(tmp_path) in entries


def test_pipeline_options_default_keep_is_false() -> None:
    assert pipeline.PipelineOptions().keep is False


def test_pandoc_command_uses_chapter_top_level_division(tmp_path: Path) -> None:
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
    )

    assert command.count("--top-level-division=chapter") == 1


def test_pandoc_command_adds_reference_section_title(tmp_path: Path) -> None:
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        reference_section_title="DAFTAR PUSTAKA",
        citeproc=True,
    )

    assert "--metadata=reference-section-title=DAFTAR PUSTAKA" in command


def test_pandoc_command_omits_reference_section_title_without_title(tmp_path: Path) -> None:
    command = pipeline.build_pandoc_command(
        tmp_path / "document.md",
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
    )

    assert not any(item.startswith("--metadata=reference-section-title=") for item in command)


def test_pandoc_command_adds_citeproc_when_requested(tmp_path: Path) -> None:
    source = tmp_path / "document.md"
    with_citations = pipeline.build_pandoc_command(
        source,
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
        citeproc=True,
    )
    without_citations = pipeline.build_pandoc_command(
        source,
        tmp_path / "out.docx",
        tmp_path / "reference.docx",
    )

    assert with_citations.count("--citeproc") == 1
    assert "--citeproc" not in without_citations


def _command_with_front_matter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    front_matter: dict[str, object],
    *,
    reference: Path | None = None,
) -> tuple[str, ...]:
    """Jalankan pipeline palsu dengan front matter tertentu dan ambil argv."""
    events: list[str] = []
    runner = _FakeRunner(events)

    def fake_read(path: str | Path) -> Document:
        return Document(source="---\n---\n", front_matter=front_matter, body_start=0)

    monkeypatch.setattr(pipeline, "read_document", fake_read)
    source = tmp_path / "document.md"
    source.write_text("---\n---\n", encoding="utf-8")
    for key in ("csl", "bibliography"):
        value = front_matter.get(key)
        if isinstance(value, str):
            asset = tmp_path / value
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.write_text("<style/>" if key == "csl" else "@book{contoh}\n", encoding="utf-8")
    result = pipeline.build_document(
        source,
        tmp_path / "Tugas.docx",
        _FakePackage(events),
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx" if reference is None else reference,
            runner=runner,
            pandoc_version="3.13",
        ),
    )
    return result.command


def test_pipeline_enables_citeproc_for_bibliography_front_matter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _command_with_front_matter(
        tmp_path,
        monkeypatch,
        {
            "format": "undip-msi",
            "toc": False,
            "captions": {"enabled": False},
            "titles": {"bibliography": "DAFTAR PUSTAKA"},
            "bibliography": "references.bib",
        },
    )

    assert "--citeproc" in command


def test_pipeline_sends_bibliography_title_as_reference_section_title(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _command_with_front_matter(
        tmp_path,
        monkeypatch,
        {
            "format": "undip-msi",
            "captions": {"enabled": False},
            "titles": {"toc": "DAFTAR ISI", "bibliography": "DAFTAR PUSTAKA"},
            "bibliography": "references.bib",
        },
    )

    assert "--metadata=reference-section-title=DAFTAR PUSTAKA" in command


def test_pipeline_enables_citeproc_for_csl_front_matter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _command_with_front_matter(
        tmp_path,
        monkeypatch,
        {
            "format": "undip-msi",
            "toc": False,
            "captions": {"enabled": False},
            "titles": {"bibliography": "DAFTAR PUSTAKA"},
            "csl": "gaya.csl",
        },
    )

    assert "--citeproc" in command


def test_pipeline_enables_citeproc_for_sibling_bibliography(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "references.bib").write_text("@book{contoh}", encoding="utf-8")

    command = _command_with_front_matter(
        tmp_path,
        monkeypatch,
        {"format": "undip-msi", "toc": False, "captions": {"enabled": False}},
    )

    assert "--citeproc" in command


def test_pipeline_omits_citeproc_without_citation_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = _command_with_front_matter(
        tmp_path,
        monkeypatch,
        {"format": "undip-msi", "toc": False, "captions": {"enabled": False}},
    )

    assert "--citeproc" not in command


def test_pipeline_omits_citeproc_for_default_csl_without_citation_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reference_dir = tmp_path / "reference"
    reference_dir.mkdir()
    (reference_dir / "citation.csl").write_text("<style/>", encoding="utf-8")
    command = _command_with_front_matter(
        tmp_path,
        monkeypatch,
        {"format": "undip-msi", "toc": False, "captions": {"enabled": False}},
        reference=reference_dir / "reference.docx",
    )

    assert "--citeproc" not in command
    assert not any(item.startswith("--bibliography=") for item in command)
