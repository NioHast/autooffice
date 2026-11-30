"""Tes schema, loader, dan IR deck."""

import textwrap
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

import pytest

from autooffice.deck import load_deck
from autooffice.deck.config.loader import MAX_DEPTH, MAX_FILE_BYTES
from autooffice.deck.config.schema import SCHEMA_ID, AreaRule, _block, validate_deck
from autooffice.deck.errors import (
    DECK_INPUT,
    DECK_SCHEMA,
    DECK_UNKNOWN_KEY,
    DECK_YAML,
    DeckError,
)
from autooffice.deck.model.ir import BlockIR, DeckIR
from autooffice.deck.template.spec import Spec, default_spec

DEFAULT_META = "meta:\n  title: Laporan\n  author: Penulis"
DEFAULT_THEME = "theme:\n  name: indigo"


def _deck(
    slide: str,
    *,
    schema: str = SCHEMA_ID,
    meta: str = DEFAULT_META,
    theme: str = DEFAULT_THEME,
    extra: str = "",
) -> str:
    return f"schema: {schema}\n{meta}\n{theme}\nslides:\n{textwrap.indent(slide, '  ')}\n{extra}"


def _slide(layout: str, body: str, *, slide_id: str = "s01") -> str:
    text = textwrap.dedent(body).strip()
    if layout != "cover" and "kicker:" not in text:
        text = f"kicker: KONTEKS\n{text}"
    fields = f"layout: {layout}\n{text}"
    return f"- id: {slide_id}\n{textwrap.indent(fields, '  ')}"


def _valid(layout: str, body: str) -> str:
    return _deck(_slide(layout, body))


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "deck.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _load(tmp_path: Path, text: str) -> DeckIR:
    return load_deck(_write(tmp_path, text))


def _expect_error(tmp_path: Path, text: str, code: str, path: str) -> None:
    deck_path = _write(tmp_path, text)
    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == code
    assert caught.value.path == path
    assert code in str(caught.value)
    assert path in str(caught.value)


COVER_FULL = _slide(
    "cover",
    """
    title: Judul
    author: Penulis
    kicker: LAPORAN
    subtitle: Subjudul
    role: Ketua
    summary:
      value: 18%
      label: Pertumbuhan
    """,
)
CONTENT_SLIDE = _slide(
    "content",
    """
    title: Isi
    points: [Satu, Dua, Tiga]
    note: "Sumber: data internal"
    """,
)
CHART_BAR = _slide(
    "chart",
    """
    title: Grafik
    chart1:
      kind: bar
      alt: Grafik tren bulanan
      categories: [Jan, Feb]
      series:
        - name: A
          values: [1, 2]
        - name: B
          values: [3, 4]
      unit: persen
      orientation: horizontal
      legend: [A, B]
    note: "Sumber: data internal"
    """,
)

VALID_CASES = [
    pytest.param(_deck(COVER_FULL), "cover", id="cover-full"),
    pytest.param(
        _valid(
            "cover",
            """
            title: Judul
            author: Penulis
            """,
        ),
        "cover",
        id="cover-minimal",
    ),
    pytest.param(
        _valid(
            "toc",
            """
            title: Daftar Isi
            group1: [Satu, Dua]
            group2: [Tiga]
            group3: [Empat, Lima]
            """,
        ),
        "toc",
        id="toc-full",
    ),
    pytest.param(_deck(CONTENT_SLIDE), "content", id="content-full"),
    pytest.param(
        _valid(
            "background",
            """
            title: Latar
            kicker: KONTEKS
            point1: {heading: Kondisi, text: Saat ini}
            point2: {text: Tantangan utama}
            point3: {heading: Peluang, text: Terbuka}
            """,
        ),
        "background",
        id="background-full",
    ),
    pytest.param(
        _valid(
            "flow",
            """
            title: Alur
            step1: {heading: "01", text: Riset}
            step2: {heading: "02", text: Rancang}
            step3: {heading: "03", text: Bangun}
            step4: {heading: "04", text: Evaluasi}
            """,
        ),
        "flow",
        id="flow-full",
    ),
    pytest.param(
        _valid(
            "kpi",
            """
            title: KPI
            kpi1: {value: "92%", label: Kepuasan, status: success}
            kpi2: {value: "3,4x", label: Percepatan}
            kpi3: {value: "18%", label: Pertumbuhan, status: warning}
            kpi4: {value: "12", label: Mitra, status: neutral}
            note: "Sumber: data internal"
            """,
        ),
        "kpi",
        id="kpi-full",
    ),
    pytest.param(
        _valid(
            "table",
            """
            title: Tabel
            table1:
              columns: [Nama, Nilai]
              rows:
                - [A, "1"]
                - [B, "2"]
              emphasis_column: 2
            note: "Sumber: data internal"
            """,
        ),
        "table",
        id="table-full",
    ),
    pytest.param(_deck(CHART_BAR), "chart", id="chart-bar"),
    pytest.param(
        _valid(
            "chart",
            """
            title: Grafik
            chart1:
              kind: line
              alt: Grafik tren
              categories: [Jan, Feb, Mar]
              series:
                - name: A
                  values: [1, 2, 3]
              unit: unit
            """,
        ),
        "chart",
        id="chart-line",
    ),
    pytest.param(
        _valid(
            "chart",
            """
            title: Grafik
            chart1:
              kind: donut
              alt: Diagram donat komposisi
              categories: [A, B, C]
              series:
                - name: Porsi
                  values: [10, 20, 70]
              legend: [A, B, C]
            """,
        ),
        "chart",
        id="chart-donut",
    ),
    pytest.param(
        _valid(
            "diagram",
            """
            title: Diagram
            diagram1: {source: assets/flow.png, alt: Diagram alur proses}
            """,
        ),
        "diagram",
        id="diagram-image",
    ),
    pytest.param(
        _valid(
            "closing",
            """
            title: Terima kasih
            contact: nama@kampus.ac.id
            note: "Sumber: data internal"
            """,
        ),
        "closing",
        id="closing-full",
    ),
    pytest.param(
        _valid(
            "toc",
            """
            title: Daftar Isi
            group2: [Satu]
            """,
        ),
        "toc",
        id="toc-single-group",
    ),
    pytest.param(
        _valid(
            "kpi",
            """
            title: KPI
            kpi3: {value: "1", label: Satu}
            """,
        ),
        "kpi",
        id="kpi-single",
    ),
    pytest.param(
        _deck(
            _slide(
                "content",
                """
                title: Isi
                points: [Satu]
                notes: Catatan pembicara
                """,
            ),
            meta=(
                "meta:\n"
                "  title: Laporan\n"
                "  author: Penulis\n"
                "  subtitle: Subjudul\n"
                "  organization: Kampus\n"
                '  date: "2026"\n'
                "  language: id\n"
                "  description: Deskripsi"
            ),
        ),
        "content",
        id="optional-meta-and-notes",
    ),
    pytest.param(
        _valid(
            "prose",
            """
            title: Prosa
            body: "Paragraf pertama.\\n\\nParagraf kedua."
            note: "Sumber: data internal"
            """,
        ),
        "prose",
        id="prose-full",
    ),
    pytest.param(
        _valid(
            "image-full",
            """
            title: Gambar Penuh
            image1: {source: assets/foto.png, alt: Foto suasana kegiatan}
            credit: "Foto: dokumentasi tim"
            """,
        ),
        "image-full",
        id="image-full-full",
    ),
    pytest.param(
        _valid(
            "image-split",
            """
            title: Gambar Samping
            body: "Paragraf yang menjelaskan gambar di samping."
            image1: {source: assets/foto.png, alt: Foto suasana kegiatan}
            """,
        ),
        "image-split",
        id="image-split-full",
    ),
    pytest.param(
        _valid(
            "chart-split",
            """
            title: Grafik dan Teks
            chart1:
              kind: bar
              alt: Grafik tren
              categories: [Jan, Feb]
              series:
                - name: A
                  values: [1, 2]
            text1: "Teks pendamping grafik."
            note: "Sumber: data internal"
            """,
        ),
        "chart-split",
        id="chart-split-full",
    ),
    pytest.param(
        _valid(
            "comparison",
            """
            title: Perbandingan
            left_heading: Sebelum
            left_points: [Lambat, Mahal]
            right_heading: Sesudah
            right_points: [Cepat, Efisien]
            note: "Sumber: data internal"
            """,
        ),
        "comparison",
        id="comparison-full",
    ),
    pytest.param(
        _valid(
            "matrix",
            """
            title: Matriks
            q1: {heading: Kekuatan, text: Faktor internal yang menguatkan}
            q2: {heading: Peluang, text: Faktor eksternal yang mendukung}
            q3: {heading: Kelemahan, text: Faktor internal yang membatasi}
            q4: {heading: Ancaman, text: Faktor eksternal yang menantang}
            note: "Sumber: data internal"
            """,
        ),
        "matrix",
        id="matrix-full",
    ),
]


@pytest.mark.parametrize(("text", "layout"), VALID_CASES)
def test_valid_deck_by_layout(tmp_path: Path, text: str, layout: str) -> None:
    deck = _load(tmp_path, text)

    assert deck.schema == SCHEMA_ID
    assert deck.theme_name == "indigo"
    assert deck.meta["title"] == "Laporan"
    assert deck.meta["author"] == "Penulis"
    assert len(deck.slides) == 1
    assert deck.slides[0].slide_id == "s01"
    assert deck.slides[0].layout == layout
    assert deck.slides[0].order == 0
    assert any(block.slot == "title" for block in deck.slides[0].blocks)


def test_lead_field_is_unknown(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "content",
            """
            title: Isi
            lead: Ringkasan yang tidak lagi didukung
            points: [Satu]
            """,
        )
    )

    _expect_error(tmp_path, text, DECK_UNKNOWN_KEY, "slides[0].lead")


def test_chart_title_field_is_unknown(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "chart",
            """
            title: Grafik
            chart1:
              kind: bar
              title: Judul chart lama
              alt: Grafik tren
              categories: [A, B]
              series:
                - name: A
                  values: [1, 2]
            """,
        )
    )

    _expect_error(tmp_path, text, DECK_UNKNOWN_KEY, "slides[0].chart1.title")


@pytest.mark.parametrize("layout", ["diagram", "image-full"])
def test_media_subtitle_field_is_unknown(tmp_path: Path, layout: str) -> None:
    text = _deck(
        _slide(
            layout,
            """
            title: Media
            subtitle: Subjudul media tidak lagi didukung
            """,
        )
    )

    _expect_error(tmp_path, text, DECK_UNKNOWN_KEY, "slides[0].subtitle")


@pytest.mark.parametrize("field", ["x", "width"])
def test_slide_rejects_author_coordinates(tmp_path: Path, field: str) -> None:
    text = _deck(
        _slide(
            "content",
            f"""
            {field}: 1
            title: Isi
            points: [Satu]
            """,
        )
    )

    _expect_error(tmp_path, text, DECK_UNKNOWN_KEY, f"slides[0].{field}")


def test_blocks_preserve_slot_kind_and_payload(tmp_path: Path) -> None:
    deck = _load(tmp_path, _deck(COVER_FULL))
    blocks = {block.slot: block for block in deck.slides[0].blocks}

    assert isinstance(blocks["title"], BlockIR)
    assert blocks["title"].kind == "text"
    assert blocks["title"].payload["text"] == "Judul"
    assert blocks["summary"].kind == "metric"
    assert blocks["summary"].payload["value"] == "18%"
    assert blocks["summary"].payload["label"] == "Pertumbuhan"


def test_content_notes_and_bullets(tmp_path: Path) -> None:
    deck = _load(tmp_path, _deck(CONTENT_SLIDE))
    blocks = {block.slot: block for block in deck.slides[0].blocks}

    assert deck.slides[0].notes == "Sumber: data internal"
    assert "note" not in blocks
    assert blocks["points"].kind == "bullets"
    assert blocks["points"].payload["items"] == ("Satu", "Dua", "Tiga")


def test_notes_and_optional_meta_are_loaded(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "content",
            """
            title: Isi
            points: [Satu]
            note: Catatan pembicara
            """,
        ),
        meta=(
            "meta:\n"
            "  title: Laporan\n"
            "  author: Penulis\n"
            "  subtitle: Subjudul\n"
            "  organization: Kampus\n"
            '  date: "2026"\n'
            "  language: id\n"
            "  description: Deskripsi"
        ),
    )
    deck = _load(tmp_path, text)

    assert deck.slides[0].notes == "Catatan pembicara"
    assert deck.meta["subtitle"] == "Subjudul"
    assert deck.meta["organization"] == "Kampus"
    assert deck.meta["date"] == "2026"
    assert deck.meta["language"] == "id"
    assert deck.meta["description"] == "Deskripsi"


def test_note_false_loads_as_empty_speaker_notes(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "content",
            """
            title: Isi
            points: [Satu]
            note: false
            """,
        )
    )

    deck = _load(tmp_path, text)

    assert deck.slides[0].notes is None


def test_note_rejects_non_text_non_false(tmp_path: Path) -> None:
    for value in ("12", "true", "[Satu]", "null", '""'):
        text = _deck(
            _slide(
                "content",
                f"title: Isi\npoints: [Satu]\nnote: {value}",
            )
        )
        _expect_error(tmp_path, text, DECK_SCHEMA, "slides[0].note")


def test_note_and_legacy_notes_cannot_be_combined(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "content",
            "title: Isi\npoints: [Satu]\nnote: Catatan\nnotes: Catatan lama",
        )
    )

    _expect_error(tmp_path, text, DECK_SCHEMA, "slides[0].note")


def test_kicker_is_required_on_non_cover_layouts(tmp_path: Path) -> None:
    text = _deck(
        """- id: s01
  layout: content
  title: Isi
  points: [Satu]
"""
    )

    deck_path = _write(tmp_path, text)
    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].kicker"
    assert "kicker wajib diisi pada layout non-cover" in caught.value.message


def test_cover_does_not_require_kicker(tmp_path: Path) -> None:
    deck = _load(
        tmp_path,
        _deck(
            _slide(
                "cover",
                "title: Judul\nauthor: Penulis",
            )
        ),
    )

    assert deck.slides[0].layout == "cover"


def test_multiple_slides_keep_order(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "cover",
            """
            title: Judul
            author: Penulis
            """,
        )
        + "\n"
        + _slide(
            "content",
            """
            title: Isi
            points: [Satu]
            """,
            slide_id="s002",
        )
    )
    deck = _load(tmp_path, text)

    assert tuple(slide.slide_id for slide in deck.slides) == ("s01", "s002")
    assert tuple(slide.order for slide in deck.slides) == (0, 1)


def test_ir_is_immutable(tmp_path: Path) -> None:
    deck = _load(tmp_path, _deck(COVER_FULL))
    block = next(item for item in deck.slides[0].blocks if item.slot == "title")

    with pytest.raises(TypeError):
        deck.meta["title"] = "Lain"
    with pytest.raises(TypeError):
        block.payload["text"] = "Lain"


INVALID_CASES = [
    pytest.param(
        _deck(COVER_FULL, extra="1: nilai\n"),
        DECK_SCHEMA,
        "$",
        id="non-string-top-level-key",
    ),
    pytest.param(
        f"schema: {SCHEMA_ID}\n{DEFAULT_META}\n{DEFAULT_THEME}\nslides: 12\n",
        DECK_SCHEMA,
        "slides",
        id="slides-not-array",
    ),
    pytest.param(
        f"schema: {SCHEMA_ID}\n{DEFAULT_META}\n{DEFAULT_THEME}\nslides: [teks]\n",
        DECK_SCHEMA,
        "slides[0]",
        id="slide-not-mapping",
    ),
    pytest.param(
        _deck(COVER_FULL, meta="meta: [x]"),
        DECK_SCHEMA,
        "meta",
        id="meta-not-mapping",
    ),
    pytest.param(
        _deck(COVER_FULL, meta="meta:\n  title: Laporan\n  author: Penulis\n  1: x"),
        DECK_SCHEMA,
        "meta",
        id="non-string-meta-key",
    ),
    pytest.param(
        _deck(COVER_FULL, theme="theme: {}\n"),
        DECK_SCHEMA,
        "theme.name",
        id="theme-without-name",
    ),
    pytest.param(
        _deck(COVER_FULL, extra="defaults: {}\n"),
        DECK_UNKNOWN_KEY,
        "defaults",
        id="unknown-top-level-key",
    ),
    pytest.param(
        _deck(COVER_FULL, schema="autooffice.deck/v1"),
        DECK_SCHEMA,
        "schema",
        id="wrong-schema",
    ),
    pytest.param(
        _deck(COVER_FULL, meta="meta:\n  author: Penulis"),
        DECK_SCHEMA,
        "meta.title",
        id="meta-without-title",
    ),
    pytest.param(
        _deck(
            COVER_FULL,
            meta="meta:\n  title: Laporan\n  author: Penulis\n  version: 1",
        ),
        DECK_UNKNOWN_KEY,
        "meta.version",
        id="meta-unknown-key",
    ),
    pytest.param(
        _deck(COVER_FULL, theme="theme:\n  name: biru"),
        DECK_SCHEMA,
        "theme.name",
        id="unknown-theme",
    ),
    pytest.param(
        _deck(
            COVER_FULL,
            theme="theme:\n  name: indigo\n  accent: merah",
        ),
        DECK_UNKNOWN_KEY,
        "theme.accent",
        id="theme-unknown-key",
    ),
    pytest.param(
        _deck("  []"),
        DECK_SCHEMA,
        "slides",
        id="empty-slides",
    ),
    pytest.param(
        _deck(COVER_FULL + "\n  blocks: []"),
        DECK_UNKNOWN_KEY,
        "slides[0].blocks",
        id="old-block-field",
    ),
    pytest.param(
        _deck(_slide("cover", "title: Judul\nauthor: Penulis", slide_id="s1")),
        DECK_SCHEMA,
        "slides[0].id",
        id="invalid-id",
    ),
    pytest.param(
        _deck(
            _slide("content", "title: Isi\npoints: [Satu]")
            + "\n"
            + _slide("content", "title: Isi\npoints: [Dua]")
        ),
        DECK_SCHEMA,
        "slides[1].id",
        id="duplicate-id",
    ),
    pytest.param(
        _deck(_slide("hero", "title: Judul")),
        DECK_SCHEMA,
        "slides[0].layout",
        id="unknown-layout",
    ),
    pytest.param(
        _deck(_slide("content", "points: [Satu]")),
        DECK_SCHEMA,
        "slides[0].title",
        id="missing-title",
    ),
    pytest.param(
        _deck(_slide("toc", "title: Daftar Isi")),
        DECK_SCHEMA,
        "slides[0].group1",
        id="toc-without-group",
    ),
    pytest.param(
        _deck(_slide("content", "title: Isi\npoints: []")),
        DECK_SCHEMA,
        "slides[0].points",
        id="empty-points",
    ),
    pytest.param(
        _deck(_slide("content", 'title: Isi\npoints: [Satu, ""]')),
        DECK_SCHEMA,
        "slides[0].points[1]",
        id="empty-point-item",
    ),
    pytest.param(
        _deck(
            _slide(
                "background",
                "title: Latar\npoint1: {heading: Kondisi}\n"
                "point2: {text: Dua}\npoint3: {text: Tiga}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].point1.text",
        id="background-point-without-text",
    ),
    pytest.param(
        _deck(
            _slide(
                "background",
                "title: Latar\n"
                "point1: {text: Satu, extra: x}\n"
                "point2: {text: Dua}\npoint3: {text: Tiga}",
            )
        ),
        DECK_UNKNOWN_KEY,
        "slides[0].point1.extra",
        id="background-point-unknown-key",
    ),
    pytest.param(
        _deck(
            _slide(
                "flow",
                'title: Alur\nstep1: {text: ""}\nstep2: {text: Dua}\n'
                "step3: {text: Tiga}\nstep4: {text: Empat}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].step1.text",
        id="empty-step-text",
    ),
    pytest.param(
        _deck(_slide("kpi", "title: KPI")),
        DECK_SCHEMA,
        "slides[0].kpi1",
        id="kpi-without-metric",
    ),
    pytest.param(
        _deck(
            _slide(
                "kpi",
                'title: KPI\nkpi1: {value: "1", label: Satu, status: naik}',
            )
        ),
        DECK_SCHEMA,
        "slides[0].kpi1.status",
        id="invalid-metric-status",
    ),
    pytest.param(
        _deck(_slide("kpi", 'title: KPI\nkpi1: {value: "1"}')),
        DECK_SCHEMA,
        "slides[0].kpi1.label",
        id="metric-without-label",
    ),
    pytest.param(
        _deck(
            _slide(
                "cover",
                'title: Judul\nauthor: Penulis\nsummary: {value: "", label: Satu}',
            )
        ),
        DECK_SCHEMA,
        "slides[0].summary.value",
        id="empty-summary-value",
    ),
    pytest.param(
        _deck(
            _slide(
                "cover",
                "title: Judul\nauthor: Penulis\n"
                'summary: {value: "18%", label: Satu, status: success}',
            )
        ),
        DECK_UNKNOWN_KEY,
        "slides[0].summary.status",
        id="summary-status-unknown",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: []\n  rows:\n    - [A]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.columns",
        id="table-empty-columns",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: [A, B]\n  rows:\n    - [a, b]\n    - [c]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.rows[1]",
        id="table-ragged-row",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n"
                "  columns: [c1, c2, c3, c4, c5, c6, c7, c8, c9, c10, c11, c12, c13]\n"
                "  rows:\n"
                "    - [a, b, c, d, e, f, g, h, i, j, k, l, m]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.columns",
        id="table-too-many-columns",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: [A, B]\n  rows:\n"
                + "\n".join("    - [a, b]" for _ in range(31)),
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.rows",
        id="table-too-many-rows",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: [A, B]\n"
                "  rows:\n    - [a, b]\n  emphasis_column: 3",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.emphasis_column",
        id="table-emphasis-out-of-range",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                'title: Tabel\ntable1:\n  columns: [A, B]\n  rows:\n    - [a, ""]',
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.rows[0][1]",
        id="table-empty-cell",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: [A, B]\n  rows: []",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.rows",
        id="table-empty-rows",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: [A, B]\n"
                "  rows:\n    - [a, b]\n  emphasis_column: true",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.emphasis_column",
        id="table-emphasis-not-integer",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: [A]\n  rows:\n    - [a]\n  size: xl",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.size",
        id="table-invalid-size",
    ),
    pytest.param(
        _deck(
            _slide(
                "table",
                "title: Tabel\ntable1:\n  columns: [A, B]\n  rows: [teks]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].table1.rows[0]",
        id="table-row-not-array",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: bar\n"
                "  alt: Grafik tren\n  categories: [A, B]\n  series: []",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.series",
        id="chart-empty-series",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: bar\n"
                "  alt: Grafik tren\n  categories: [A, B]\n  series: [teks]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.series[0]",
        id="chart-series-not-mapping",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: bar\n"
                "  alt: Grafik tren\n  categories: A\n  series: []",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.categories",
        id="chart-categories-not-array",
    ),
    pytest.param(
        _deck(CHART_BAR.replace("    legend: [A, B]", "    legend: A")),
        DECK_SCHEMA,
        "slides[0].chart1.legend",
        id="chart-legend-not-array",
    ),
    pytest.param(
        _deck(CHART_BAR.replace("kind: bar", "kind: pie")),
        DECK_SCHEMA,
        "slides[0].chart1.kind",
        id="chart-invalid-kind",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: bar\n"
                "  alt: Grafik tren\n  categories: [A, B]\n  series:\n"
                + "\n".join(f"    - name: S{i}\n      values: [1, 2]" for i in range(5)),
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.series",
        id="chart-too-many-series",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: donut\n"
                "  alt: Diagram donat\n  categories: [A, B]\n  series:\n"
                "    - name: A\n      values: [1, 2]\n"
                "    - name: B\n      values: [3, 4]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.series",
        id="donut-multiple-series",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: donut\n"
                "  alt: Diagram donat\n  categories: [A, B, C, D, E]\n"
                "  series:\n    - name: A\n      values: [1, 2, 3, 4, 5]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.categories",
        id="donut-too-many-categories",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: bar\n"
                "  alt: Grafik tren\n  categories: [A, B]\n  series:\n"
                "    - name: A\n      values: [1]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.series[0].values",
        id="chart-values-length",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: bar\n"
                "  alt: Grafik tren\n  categories: [A, B]\n  series:\n"
                "    - name: A\n      values: [satu, 2]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.series[0].values[0]",
        id="chart-value-not-number",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart",
                "title: Grafik\nchart1:\n  kind: bar\n"
                "  alt: Grafik tren\n  categories: [A, B]\n  series:\n"
                "    - name: A\n      values: [.nan, 2]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].chart1.series[0].values[0]",
        id="chart-value-not-finite",
    ),
    pytest.param(
        _deck(CHART_BAR.replace("alt: Grafik tren bulanan", 'alt: ""')),
        DECK_SCHEMA,
        "slides[0].chart1.alt",
        id="chart-empty-alt",
    ),
    pytest.param(
        _deck(
            CHART_BAR.replace("        values: [1, 2]", "        values: [1, 2]\n        extra: x")
        ),
        DECK_UNKNOWN_KEY,
        "slides[0].chart1.series[0].extra",
        id="chart-series-unknown-key",
    ),
    pytest.param(
        _deck(CHART_BAR.replace("    legend: [A, B]", "    legend: []")),
        DECK_SCHEMA,
        "slides[0].chart1.legend",
        id="chart-empty-legend",
    ),
    pytest.param(
        _deck(CHART_BAR.replace("categories: [Jan, Feb]", 'categories: [Jan, ""]')),
        DECK_SCHEMA,
        "slides[0].chart1.categories[1]",
        id="chart-empty-category",
    ),
    pytest.param(
        _deck(CHART_BAR.replace("orientation: horizontal", "orientation: diagonal")),
        DECK_SCHEMA,
        "slides[0].chart1.orientation",
        id="chart-invalid-orientation",
    ),
    pytest.param(
        _deck(
            _slide(
                "diagram",
                "title: Diagram\n"
                "diagram1: {kind: diagram, source: assets/flow.png, alt: Diagram alur}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].diagram1.kind",
        id="diagram-kind-rejected",
    ),
    pytest.param(
        _deck(
            _slide(
                "diagram",
                "title: Diagram\ndiagram1: {source: diagrams/flow.puml, alt: Diagram alur}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].diagram1.source",
        id="diagram-puml-source-rejected",
    ),
    pytest.param(
        _deck(_slide("content", 'title: Isi\npoints: [Satu]\nnotes: ""')),
        DECK_SCHEMA,
        "slides[0].notes",
        id="empty-notes",
    ),
    pytest.param(
        _deck(_slide("cover", "title: 12\nauthor: Penulis")),
        DECK_SCHEMA,
        "slides[0].title",
        id="title-not-text",
    ),
    pytest.param(
        _deck(_slide("prose", "title: Prosa")),
        DECK_SCHEMA,
        "slides[0].body",
        id="prose-without-body",
    ),
    pytest.param(
        _deck(_slide("prose", "title: Prosa\nbody: [Paragraf]")),
        DECK_SCHEMA,
        "slides[0].body",
        id="prose-body-not-text",
    ),
    pytest.param(
        _deck(_slide("image-full", "title: Gambar")),
        DECK_SCHEMA,
        "slides[0].image1",
        id="image-full-without-image",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-full",
                "title: Gambar\nimage1: {source: https://example.com/foto.png, alt: Foto}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].image1.source",
        id="image-url-source",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-full",
                "title: Gambar\nimage1: {source: ../foto.png, alt: Foto}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].image1.source",
        id="image-parent-source",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-full",
                "title: Gambar\nimage1: {source: /tmp/foto.png, alt: Foto}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].image1.source",
        id="image-absolute-source",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-full",
                "title: Gambar\nimage1: {source: assets/foto.svg, alt: Foto}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].image1.source",
        id="image-wrong-extension",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-full",
                "title: Gambar\nimage1: {source: assets/foto.webp, alt: Foto}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].image1.source",
        id="image-webp-rejected",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-full",
                'title: Gambar\nimage1: {source: assets/foto.png, alt: ""}',
            )
        ),
        DECK_SCHEMA,
        "slides[0].image1.alt",
        id="image-empty-alt",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-split",
                "title: Gambar\nbody: Paragraf",
            )
        ),
        DECK_SCHEMA,
        "slides[0].image1",
        id="image-split-without-image",
    ),
    pytest.param(
        _deck(
            _slide(
                "image-split",
                "title: Gambar\nimage1: {source: assets/foto.png, alt: Foto}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].body",
        id="image-split-without-body",
    ),
    pytest.param(
        _deck(_slide("chart-split", "title: Grafik\ntext1: Teks")),
        DECK_SCHEMA,
        "slides[0].chart1",
        id="chart-split-without-chart",
    ),
    pytest.param(
        _deck(
            _slide(
                "chart-split",
                "title: Grafik\nchart1:\n  kind: bar\n  alt: Grafik tren\n"
                "  categories: [A, B]\n  series:\n    - name: A\n      values: [1, 2]",
            )
        ),
        DECK_SCHEMA,
        "slides[0].text1",
        id="chart-split-without-text",
    ),
    pytest.param(
        _deck(
            _slide(
                "comparison",
                "title: Banding\nleft_heading: Kiri\nleft_points: [Satu]\nright_heading: Kanan",
            )
        ),
        DECK_SCHEMA,
        "slides[0].right_points",
        id="comparison-without-right-points",
    ),
    pytest.param(
        _deck(
            _slide(
                "comparison",
                "title: Banding\nleft_heading: Kiri\nleft_points: [Satu]\n"
                "right_heading: Kanan\nright_points: []",
            )
        ),
        DECK_SCHEMA,
        "slides[0].right_points",
        id="comparison-empty-right-points",
    ),
    pytest.param(
        _deck(
            _slide(
                "matrix",
                "title: Matriks\nq1: {heading: Satu, text: Isi}\nq2: {heading: Dua, text: Isi}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].q3",
        id="matrix-without-quadrant",
    ),
    pytest.param(
        _deck(
            _slide(
                "matrix",
                "title: Matriks\nq1: {heading: Satu}\n"
                "q2: {heading: Dua, text: Isi}\nq3: {heading: Tiga, text: Isi}\n"
                "q4: {heading: Empat, text: Isi}",
            )
        ),
        DECK_SCHEMA,
        "slides[0].q1.text",
        id="matrix-quadrant-without-text",
    ),
]


@pytest.mark.parametrize(("text", "code", "path"), INVALID_CASES)
def test_invalid_deck_names_code_and_path(
    tmp_path: Path,
    text: str,
    code: str,
    path: str,
) -> None:
    _expect_error(tmp_path, text, code, path)


def test_diagram_kind_error_points_to_image_replacement(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "diagram",
            "title: Diagram\ndiagram1: {kind: diagram, source: assets/flow.png, alt: Diagram alur}",
        )
    )

    with pytest.raises(DeckError) as caught:
        load_deck(_write(tmp_path, text))

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].diagram1.kind"
    assert "image" in caught.value.message


def test_diagram_puml_source_error_points_to_image_replacement(tmp_path: Path) -> None:
    text = _deck(
        _slide(
            "diagram",
            "title: Diagram\ndiagram1: {source: diagrams/flow.puml, alt: Diagram alur}",
        )
    )

    with pytest.raises(DeckError) as caught:
        load_deck(_write(tmp_path, text))

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].diagram1.source"
    assert "image" in caught.value.message


def test_duplicate_yaml_key_is_rejected(tmp_path: Path) -> None:
    text = _deck(COVER_FULL).replace("  author: Penulis", "  author: Penulis\n  author: Lain", 1)
    deck_path = _write(tmp_path, text)

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_YAML
    assert caught.value.path.startswith("yaml:")


def test_custom_yaml_tag_is_rejected(tmp_path: Path) -> None:
    deck_path = _write(tmp_path, _deck(COVER_FULL, schema="!deck autooffice.deck/v2"))

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_YAML
    assert caught.value.path.startswith("yaml:")


def test_malformed_yaml_is_rejected(tmp_path: Path) -> None:
    deck_path = _write(tmp_path, "schema: [belum ditutup\n")

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_YAML
    assert caught.value.path.startswith("yaml:")


def test_deck_file_over_limit_is_rejected(tmp_path: Path) -> None:
    text = _deck(COVER_FULL) + ("#" + "x" * MAX_FILE_BYTES)
    deck_path = _write(tmp_path, text)

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_INPUT
    assert caught.value.path == str(deck_path)


def test_deck_depth_over_limit_is_rejected(tmp_path: Path) -> None:
    nested = "[" * (MAX_DEPTH + 1) + "1" + "]" * (MAX_DEPTH + 1)
    deck_path = _write(tmp_path, _deck(COVER_FULL, extra=f"deep: {nested}\n"))

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path.startswith("deep")


def test_circular_yaml_alias_is_rejected(tmp_path: Path) -> None:
    deck_path = _write(tmp_path, _deck(COVER_FULL, extra="cycle: &x [*x]\n"))

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path.startswith("cycle")


def test_circular_mapping_alias_is_rejected(tmp_path: Path) -> None:
    deck_path = _write(tmp_path, _deck(COVER_FULL, extra="cycle: &x {self: *x}\n"))

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path.startswith("cycle")


def test_missing_deck_file_is_rejected(tmp_path: Path) -> None:
    missing = tmp_path / "missing.yaml"

    with pytest.raises(DeckError) as caught:
        load_deck(missing)
    assert caught.value.code == DECK_INPUT
    assert caught.value.path == str(missing)


def test_non_utf8_deck_file_is_rejected(tmp_path: Path) -> None:
    deck_path = tmp_path / "deck.yaml"
    deck_path.write_bytes(b"\xff\xfe\x00\x00")

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_INPUT
    assert caught.value.path == str(deck_path)


def test_empty_yaml_is_rejected(tmp_path: Path) -> None:
    deck_path = _write(tmp_path, "")

    with pytest.raises(DeckError) as caught:
        load_deck(deck_path)
    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "$"


def _payload(layout: str, **fields: object) -> dict[str, object]:
    """Payload deck satu slide untuk validasi tanpa berkas."""
    slide: dict[str, object] = {"id": "s01", "layout": layout, "kicker": "KONTEKS"}
    slide.update(fields)
    return {
        "schema": SCHEMA_ID,
        "meta": {"title": "Laporan", "author": "Penulis"},
        "theme": {"name": "indigo"},
        "slides": [slide],
    }


def _spec_with_body_kinds(kinds: tuple[str, ...]) -> Spec:
    """Spec bawaan dengan area body menerima kind yang diuji."""
    base = default_spec()
    slots = dict(base.slots)
    slots["body"] = replace(base.slots["body"], kind=kinds[0], kinds=kinds)
    return Spec(
        version=base.version,
        columns=base.columns,
        layouts=base.layouts,
        slots=MappingProxyType(slots),
    )


def _spec_with_body_kind(kind: str) -> Spec:
    """Spec bawaan dengan area body berubah menjadi kind yang diuji."""
    return _spec_with_body_kinds((kind,))


def test_code_payload_keeps_indentation_and_only_text() -> None:
    deck = validate_deck(
        _payload(
            "prose",
            title="Kode",
            body={"kind": "code", "text": "if x:\n    pass"},
        ),
        spec=_spec_with_body_kind("code"),
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == "code"
    assert block.payload == {"text": "if x:\n    pass"}


def test_quote_payload_accepts_optional_source() -> None:
    deck = validate_deck(
        _payload(
            "prose",
            title="Kutipan",
            body={"text": "Satu kutipan", "source": "Wawancara"},
        ),
        spec=_spec_with_body_kind("quote"),
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == "quote"
    assert block.payload["text"] == "Satu kutipan"
    assert block.payload["source"] == "Wawancara"


def test_code_payload_requires_non_empty_text() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload("prose", title="Kode", body={"kind": "code", "text": "  "}),
            spec=_spec_with_body_kind("code"),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body.text"


def test_quote_payload_rejects_unknown_field() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload(
                "prose",
                title="Kutipan",
                body={"kind": "quote", "text": "Isi", "author": "A"},
            ),
            spec=_spec_with_body_kind("quote"),
        )

    assert caught.value.code == DECK_UNKNOWN_KEY
    assert caught.value.path == "slides[0].body.author"


def test_code_payload_contains_only_text() -> None:
    deck = validate_deck(
        _payload("prose", title="Kode", body={"kind": "code", "text": "print('halo')"}),
        spec=_spec_with_body_kind("code"),
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == "code"
    assert block.payload == {"text": "print('halo')"}


def test_code_payload_rejects_tab_character() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload(
                "prose",
                title="Kode",
                body={"kind": "code", "text": "if x:\n\tpass"},
            ),
            spec=_spec_with_body_kind("code"),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body.text"
    assert "karakter tab" in caught.value.message
    assert "spasi" in caught.value.message


def test_code_payload_rejects_non_text() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload("prose", title="Kode", body={"kind": "code", "text": 1}),
            spec=_spec_with_body_kind("code"),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body.text"
    assert "wajib berupa teks" in caught.value.message


def test_quote_payload_rejects_non_text() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload("prose", title="Kutipan", body={"kind": "quote", "text": 1}),
            spec=_spec_with_body_kind("quote"),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body.text"
    assert "wajib berupa teks" in caught.value.message


def test_discriminator_rejects_kind_outside_accepted_kinds() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload(
                "prose",
                title="Kutipan",
                body={"text": "Kutipan", "source": "Wawancara"},
            ),
            spec=_spec_with_body_kinds(("text", "code")),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body"
    assert "kind wajib" in caught.value.message


def test_body_string_rejected_when_text_not_accepted() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload("prose", title="Kode", body="teks biasa"),
            spec=_spec_with_body_kinds(("code", "quote")),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body"
    assert "kind wajib" in caught.value.message


def test_body_rejects_kind_outside_accepted_kinds() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload("prose", title="Prosa", body={"kind": "chart", "text": "Isi"}),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body.kind"
    assert "tidak diterima area ini" in caught.value.message


def test_block_rejects_kind_without_builder() -> None:
    rule = AreaRule(name="body", kind="text", kinds=("matrix",))

    with pytest.raises(DeckError) as caught:
        _block(rule, {"kind": "matrix", "text": "Isi"}, "slides[0].body")

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body"
    assert "tidak dapat diisi langsung" in caught.value.message


def test_table_size_absent_stays_out_of_payload(tmp_path: Path) -> None:
    deck = _load(
        tmp_path,
        _valid(
            "table",
            """
            title: Tabel
            table1:
              columns: [A]
              rows:
                - [a]
            """,
        ),
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "table1")

    assert "size" not in block.payload


def test_table_size_accepts_small_and_large(tmp_path: Path) -> None:
    for size in ("s", "m", "l"):
        deck = _load(
            tmp_path,
            _valid(
                "table",
                f"""
                title: Tabel
                table1:
                  columns: [A]
                  rows:
                    - [a]
                  size: {size}
                """,
            ),
        )
        block = next(item for item in deck.slides[0].blocks if item.slot == "table1")
        assert block.payload["size"] == size


def test_body_accepts_explicit_code() -> None:
    deck = validate_deck(
        _payload(
            "prose",
            title="Kode",
            body={"kind": "code", "text": "print('halo')"},
        )
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == "code"
    assert block.payload == {"text": "print('halo')"}


def test_body_accepts_quote_with_source() -> None:
    deck = validate_deck(
        _payload(
            "prose",
            title="Kutipan",
            body={"text": "Kutipan uji", "source": "Wawancara"},
        )
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == "quote"
    assert block.payload["source"] == "Wawancara"


def test_body_accepts_explicit_kind_without_optional_field() -> None:
    deck = validate_deck(
        _payload(
            "prose",
            title="Kutipan",
            body={"kind": "quote", "text": "Kutipan tanpa sumber"},
        )
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == "quote"
    assert block.payload["text"] == "Kutipan tanpa sumber"


@pytest.mark.parametrize(
    ("body", "expected_kind", "expected_payload"),
    [
        ({"text": "Paragraf biasa"}, "text", {"text": "Paragraf biasa"}),
        ({"kind": "text", "text": "Paragraf eksplisit"}, "text", {"text": "Paragraf eksplisit"}),
        (
            {"text": "Kutipan uji", "source": "Wawancara"},
            "quote",
            {"text": "Kutipan uji", "source": "Wawancara"},
        ),
        ({"kind": "code", "text": "print('halo')"}, "code", {"text": "print('halo')"}),
        (
            {"kind": "quote", "text": "Kutipan tanpa sumber"},
            "quote",
            {"text": "Kutipan tanpa sumber"},
        ),
    ],
    ids=("text", "kind-text", "source-quote", "kind-code", "kind-quote"),
)
def test_body_payload_kind_is_deterministic(
    body: dict[str, object],
    expected_kind: str,
    expected_payload: dict[str, object],
) -> None:
    deck = validate_deck(_payload("prose", title="Prosa", body=body), spec=default_spec())
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == expected_kind
    assert block.payload == expected_payload


@pytest.mark.parametrize(
    "body",
    [
        {"text": "print('halo')", "language": "python"},
        {"kind": "code", "text": "print('halo')", "language": "python"},
    ],
    ids=("tanpa-kind", "dengan-kind"),
)
def test_body_rejects_language_field_as_unknown(body: dict[str, object]) -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(_payload("prose", title="Kode", body=body))

    assert caught.value.code == DECK_UNKNOWN_KEY
    assert caught.value.path == "slides[0].body.language"


def test_body_requires_kind_when_text_not_accepted() -> None:
    with pytest.raises(DeckError) as caught:
        validate_deck(
            _payload("prose", title="Kode", body={"text": "print('halo')"}),
            spec=_spec_with_body_kinds(("code", "quote")),
        )

    assert caught.value.code == DECK_SCHEMA
    assert caught.value.path == "slides[0].body"
    assert "kind wajib" in caught.value.message


def test_quote_payload_accepts_literal_dollars_without_math() -> None:
    deck = validate_deck(
        _payload(
            "prose",
            title="Kutipan",
            body={"text": "Harga $5", "source": "Sumber $x$"},
        )
    )
    block = next(item for item in deck.slides[0].blocks if item.slot == "body")

    assert block.kind == "quote"
    assert block.payload["text"] == "Harga $5"
    assert block.payload["source"] == "Sumber $x$"
