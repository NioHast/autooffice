"""Tes filter istilah asing, parser glosarium, dan metadata pipeline."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from autooffice.docx.config.schema import validate_front_matter
from autooffice.docx.engine import pipeline
from autooffice.docx.errors import ConfigError, FilterError
from autooffice.docx.filter import roles, terms


def _string(text: str) -> dict[str, object]:
    """Bangun node metadata ``MetaString``."""
    return {"t": "MetaString", "c": text}


def _context(*entries: str, plan: tuple[str, ...] | None = None) -> dict[str, object]:
    """Bangun konteks filter dengan metadata daftar istilah dan rencana peran."""
    metadata: dict[str, object] = {
        terms.TERMS_METADATA_KEY: {
            "t": "MetaList",
            "c": [_string(entry) for entry in entries],
        }
    }
    if plan is not None:
        metadata[roles.ROLES_METADATA_KEY] = _string(",".join(plan))
    return {"metadata": metadata}


def _section_break() -> dict[str, object]:
    """Bangun raw block marker section break yang dikenali rencana peran."""
    return {"t": "RawBlock", "c": ["html", "<!-- section-break -->"]}


def _words(text: str) -> list[dict[str, object]]:
    """Bangun inline Pandoc dari kata-kata yang dipisah spasi."""
    result: list[dict[str, object]] = []
    for index, word in enumerate(text.split(" ")):
        if index:
            result.append({"t": "Space"})
        result.append({"t": "Str", "c": word})
    return result


def _para(text: str) -> dict[str, object]:
    """Bangun blok ``Para`` dari teks sederhana."""
    return {"t": "Para", "c": _words(text)}


def _document(*blocks: dict[str, object]) -> dict[str, object]:
    """Bangun dokumen Pandoc minimal dengan blok yang diberikan."""
    return {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": list(blocks)}


def _foreign_spans(value: object) -> list[dict[str, object]]:
    """Kumpulkan semua ``Span`` yang memakai ``custom-style`` ``ForeignTerm``."""
    result: list[dict[str, object]] = []
    if isinstance(value, list):
        for item in value:
            result.extend(_foreign_spans(item))
        return result
    if not isinstance(value, dict):
        return result
    if value.get("t") == "Span" and terms._is_foreign_term(value):
        result.append(value)
    for item in value.values():
        result.extend(_foreign_spans(item))
    return result


def _span_text(span: dict[str, object]) -> str:
    """Ambil teks terlihat dari satu ``Span``."""
    content = span.get("c")
    if not isinstance(content, list) or len(content) < 2:
        return ""
    parts: list[str] = []

    def _collect(value: object) -> None:
        if isinstance(value, list):
            for item in value:
                _collect(item)
            return
        if not isinstance(value, dict):
            return
        if value.get("t") == "Str":
            parts.append(str(value.get("c")))
        elif value.get("t") == "Space":
            parts.append(" ")
        _collect(value.get("c"))

    _collect(content[1])
    return "".join(parts)


def test_single_word_term_becomes_foreign_span() -> None:
    document = _document(_para("Machine learning memakai learning."))

    result = terms.apply(document, _context("learning"))

    spans = _foreign_spans(result)
    assert [_span_text(span) for span in spans] == ["learning", "learning"]


def test_multi_word_term_is_wrapped_as_one_span() -> None:
    document = _document(_para("Model machine learning dipakai."))

    result = terms.apply(document, _context("machine learning"))

    spans = _foreign_spans(result)
    assert len(spans) == 1
    assert _span_text(spans[0]) == "machine learning"
    assert spans[0]["c"] == [
        ["", [], [["custom-style", "ForeignTerm"]]],
        [
            {"t": "Str", "c": "machine"},
            {"t": "Space"},
            {"t": "Str", "c": "learning"},
        ],
    ]


def test_matching_is_case_insensitive_and_preserves_text() -> None:
    document = _document(_para("MACHINE Learning dan Machine LEARNING."))

    result = terms.apply(document, _context("machine learning"))

    spans = _foreign_spans(result)
    assert [_span_text(span) for span in spans] == [
        "MACHINE Learning",
        "Machine LEARNING",
    ]


def test_term_in_footnote_is_wrapped() -> None:
    document = _document(
        {
            "t": "Para",
            "c": [
                {"t": "Str", "c": "Teks"},
                {"t": "Space"},
                {"t": "Str", "c": "utama"},
                {
                    "t": "Note",
                    "c": [_para("Machine learning di catatan kaki.")],
                },
            ],
        }
    )

    result = terms.apply(document, _context("machine learning", plan=("body",)))

    spans = _foreign_spans(result)
    assert len(spans) == 1
    assert _span_text(spans[0]) == "Machine learning"


def test_terms_only_process_body_role() -> None:
    document = _document(
        _para("Machine learning di sampul."),
        _section_break(),
        _para("Machine learning di front matter."),
        {"t": "Header", "c": [1, ["", [], []], _words("Pendahuluan")]},
        _para("Machine learning di body."),
    )

    result = terms.apply(
        document,
        _context("machine learning", plan=("cover", "front", "body")),
    )

    spans = _foreign_spans(result)
    assert [_span_text(span) for span in spans] == ["Machine learning"]
    assert result["blocks"][0] == _para("Machine learning di sampul.")
    assert result["blocks"][2] == _para("Machine learning di front matter.")


def test_terms_process_back_role_but_not_cover_or_front() -> None:
    document = _document(
        _para("Machine learning di sampul."),
        _section_break(),
        _para("Machine learning di front matter."),
        {"t": "Header", "c": [1, ["", [], []], _words("Pendahuluan")]},
        _para("Machine learning di body."),
        {"t": "Header", "c": [1, ["", [], []], _words("Lampiran")]},
        _para("Machine learning di lampiran."),
    )

    result = terms.apply(
        document,
        _context("machine learning", plan=("cover", "front", "body", "back")),
    )

    spans = _foreign_spans(result)
    assert [_span_text(span) for span in spans] == [
        "Machine learning",
        "Machine learning",
    ]
    assert result["blocks"][0] == _para("Machine learning di sampul.")
    assert result["blocks"][2] == _para("Machine learning di front matter.")
    assert result["blocks"][4] != _para("Machine learning di body.")
    assert result["blocks"][6] != _para("Machine learning di lampiran.")


def test_terms_skip_citeproc_bibliography_div_but_keep_appendix_prose() -> None:
    bibliography = {
        "t": "Div",
        "c": [
            ["refs", ["references", "csl-bib-body"], []],
            [_para("Machine learning di entri pustaka.")],
        ],
    }
    document = _document(
        {"t": "Header", "c": [1, ["", [], []], _words("Lampiran")]},
        _para("Machine learning di prosa lampiran."),
        bibliography,
    )
    original_bibliography = copy.deepcopy(bibliography)

    result = terms.apply(document, _context("machine learning", plan=("back",)))

    spans = _foreign_spans(result)
    assert [_span_text(span) for span in spans] == ["Machine learning"]
    assert result["blocks"][1] != _para("Machine learning di prosa lampiran.")
    assert result["blocks"][2] == original_bibliography


def test_code_span_and_code_block_are_untouched() -> None:
    document = _document(
        {
            "t": "Para",
            "c": [
                {"t": "Code", "c": [["", [], []], "machine learning"]},
                {"t": "Space"},
                {"t": "Str", "c": "machine"},
                {"t": "Space"},
                {"t": "Str", "c": "learning"},
            ],
        },
        {
            "t": "CodeBlock",
            "c": [["", [], []], "machine learning"],
        },
    )
    original = copy.deepcopy(document)

    result = terms.apply(document, _context("machine learning"))

    spans = _foreign_spans(result)
    assert len(spans) == 1
    assert result["blocks"][0]["c"][0] == original["blocks"][0]["c"][0]
    assert result["blocks"][1] == original["blocks"][1]


def test_heading_is_untouched() -> None:
    document = _document(
        {
            "t": "Header",
            "c": [1, ["", [], []], _words("Machine learning")],
        }
    )
    original = copy.deepcopy(document)

    result = terms.apply(document, _context("machine learning"))

    assert result == original
    assert _foreign_spans(result) == []


def test_link_and_math_are_untouched() -> None:
    document = _document(
        {
            "t": "Para",
            "c": [
                {
                    "t": "Link",
                    "c": [
                        ["", [], []],
                        _words("machine learning"),
                        ["https://example.test", ""],
                    ],
                },
                {"t": "Space"},
                {"t": "Math", "c": [{"t": "InlineMath"}, "machine learning"]},
            ],
        }
    )
    original = copy.deepcopy(document)

    result = terms.apply(document, _context("machine learning"))

    assert result == original


def test_table_caption_and_cell_are_untouched() -> None:
    document = _document(
        {
            "t": "Table",
            "c": [
                ["", [], []],
                [
                    None,
                    [_para("Caption machine learning")],
                ],
                [],
                [
                    ["", [], []],
                    [],
                ],
                [
                    [
                        ["", [], []],
                        0,
                        [],
                        [
                            [
                                ["", [], []],
                                [
                                    [
                                        ["", [], []],
                                        {"t": "AlignDefault"},
                                        1,
                                        1,
                                        [_para("Machine learning")],
                                    ]
                                ],
                            ]
                        ],
                    ]
                ],
                [
                    ["", [], []],
                    [],
                ],
            ],
        }
    )
    original = copy.deepcopy(document)

    result = terms.apply(document, _context("machine learning", plan=("body",)))

    assert result == original
    assert _foreign_spans(result) == []


def test_filter_is_idempotent() -> None:
    document = _document(_para("Machine learning dan learning."))

    once = terms.apply(copy.deepcopy(document), _context("machine learning", "learning"))
    twice = terms.apply(copy.deepcopy(once), _context("machine learning", "learning"))

    assert twice == once
    assert len(_foreign_spans(twice)) == 2


def test_longest_term_wins_over_overlapping_short_term() -> None:
    document = _document(_para("Machine learning."))

    result = terms.apply(document, _context("machine", "machine learning"))

    spans = _foreign_spans(result)
    assert len(spans) == 1
    assert _span_text(spans[0]) == "Machine learning"


def test_term_outside_glossary_is_untouched() -> None:
    document = _document(_para("Deep learning bukan machine learning."))

    result = terms.apply(document, _context("machine learning"))

    spans = _foreign_spans(result)
    assert [_span_text(span) for span in spans] == ["machine learning"]
    assert result["blocks"][0]["c"][0] == {"t": "Str", "c": "Deep"}


def test_parse_terms_skips_comments_blank_lines_and_trims_spaces() -> None:
    text = "\ufeff# komentar\n\n  machine learning  \ntime-to-event\n"

    assert terms.parse_terms(text) == ("machine learning", "time-to-event")


def test_parse_terms_rejects_casefold_duplicate() -> None:
    with pytest.raises(FilterError, match="TERMS-DUPLICATE"):
        terms.parse_terms("machine learning\nMachine Learning\n")


def test_empty_metadata_entry_is_rejected() -> None:
    document = _document(_para("Teks."))

    with pytest.raises(FilterError, match="TERMS-GLOSSARY"):
        terms.apply(document, _context(""))


def test_schema_validates_glossary_type_without_checking_file() -> None:
    base = {
        "captions": {
            "table": {"label": "Tabel"},
            "figure": {"label": "Gambar"},
        },
        "titles": {"toc": "DAFTAR ISI"},
    }
    config = validate_front_matter({**base, "glossary": "belum-ada.txt"})

    assert config.glossary == "belum-ada.txt"
    assert validate_front_matter({**base, "glossary": ""}).glossary == ""
    with pytest.raises(ConfigError, match="CONFIG-TYPE"):
        validate_front_matter({**base, "glossary": 3})


class _FakePackage:
    """Paket port minimal yang menulis output sintetis."""

    def open(self, path: str | Path) -> None:
        """Terima path DOCX mentah."""

    def apply_sections(self, roles: tuple[str, ...]) -> None:
        """Abaikan peran section."""

    def apply_heading_numbering(self, num_id: int) -> None:
        """Abaikan numbering heading."""

    def verify(self, *, caption_labels: dict[str, str] | None = None) -> None:
        """Abaikan verifikasi."""

    def save(
        self,
        path: str | Path,
        *,
        caption_labels: dict[str, str] | None = None,
    ) -> None:
        """Tulis output sintetis agar manifest dapat dibuat."""
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"docx")


class _RecordingRunner:
    """Pandoc palsu yang membaca metadata sebelum proses selesai."""

    def __init__(self) -> None:
        self.command: tuple[str, ...] = ()
        self.metadata: object = None
        self.metadata_path: Path | None = None

    def __call__(
        self,
        command: tuple[str, ...],
        *,
        env: dict[str, str] | None = None,
    ) -> SimpleNamespace:
        """Catat perintah dan isi metadata yang dirujuk."""
        del env
        self.command = command
        flag = next((item for item in command if item.startswith("--metadata-file=")), None)
        if flag is not None:
            self.metadata_path = Path(flag.split("=", 1)[1])
            self.metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def _source(tmp_path: Path, front_matter: str) -> Path:
    """Tulis ``document.md`` sintetis di ``tmp_path``."""
    source = tmp_path / "document.md"
    display = (
        "captions:\n"
        "  table:\n"
        '    label: "Tabel"\n'
        "  figure:\n"
        '    label: "Gambar"\n'
        "titles:\n"
        '  toc: "DAFTAR ISI"\n'
    )
    source.write_text(
        f"---\n{display}{front_matter}\n---\n\n# Bab\n\nMachine learning.\n",
        encoding="utf-8",
    )
    return source


def _build(source: Path, tmp_path: Path, runner: _RecordingRunner) -> pipeline.PipelineResult:
    """Jalankan pipeline dengan runner dan paket palsu."""
    return pipeline.build_document(
        source,
        tmp_path / "out" / "Tugas.docx",
        _FakePackage(),
        pipeline.PipelineOptions(
            reference=tmp_path / "reference.docx",
            runner=runner,
            pandoc_version="3.13",
        ),
    )


def test_pipeline_passes_glossary_as_curated_metadata(tmp_path: Path) -> None:
    source = _source(tmp_path, "glossary: istilah.txt")
    (tmp_path / "istilah.txt").write_text("# komentar\nmachine learning\n", encoding="utf-8")
    runner = _RecordingRunner()

    result = _build(source, tmp_path, runner)

    assert runner.metadata[terms.TERMS_METADATA_KEY] == ["machine learning"]
    assert runner.metadata_path is not None
    assert not runner.metadata_path.exists()
    assert any(item.startswith("--metadata-file=") for item in result.command)


def test_pipeline_reads_default_terms_txt_next_to_document(tmp_path: Path) -> None:
    source = _source(tmp_path, "title: Contoh")
    (tmp_path / "terms.txt").write_text("machine learning\n", encoding="utf-8")
    runner = _RecordingRunner()

    _build(source, tmp_path, runner)

    assert runner.metadata[terms.TERMS_METADATA_KEY] == ["machine learning"]


def test_pipeline_without_glossary_omits_terms_metadata(tmp_path: Path) -> None:
    source = _source(tmp_path, "title: Contoh")
    runner = _RecordingRunner()

    result = _build(source, tmp_path, runner)

    assert runner.metadata is not None
    assert terms.TERMS_METADATA_KEY not in runner.metadata
    assert any(item.startswith("--metadata-file=") for item in result.command)


def test_pipeline_rejects_missing_explicit_glossary(tmp_path: Path) -> None:
    source = _source(tmp_path, "glossary: hilang.txt")
    runner = _RecordingRunner()

    with pytest.raises(ConfigError, match="TERMS-GLOSSARY"):
        _build(source, tmp_path, runner)

    assert runner.command == ()
