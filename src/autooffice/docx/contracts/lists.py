r"""Kontrak filter daftar: urutan kanonik, ``TOC \c``, marker dihormati.

Kasus memakai dokumen Pandoc kecil dan menjalankan filter ``lists``. Daftar
tabel, gambar, dan persamaan memakai ``TOC \c`` dengan identifier label
caption; daftar lampiran tetap memakai ``TC`` dan ``TOC \f``.
"""

from typing import Any

from autooffice.docx.contracts import Case, ConfigKey, Contract, Invariant
from autooffice.docx.errors import FilterError
from autooffice.docx.filter import lists

_TITLES = ("DAFTAR TABEL", "DAFTAR GAMBAR", "DAFTAR PERSAMAAN", "DAFTAR LAMPIRAN")


def _str(text: str) -> dict[str, Any]:
    """Bangun inline ``Str``."""
    return {"t": "Str", "c": text}


def _inlines(text: str) -> list[dict[str, Any]]:
    """Bangun daftar inline sederhana dari kata yang dipisah spasi."""
    items: list[dict[str, Any]] = []
    for index, word in enumerate(text.split()):
        if index:
            items.append({"t": "Space"})
        items.append(_str(word))
    return items


def _caption(text: str) -> list[Any]:
    """Bangun pasangan caption Pandoc."""
    return [None, [{"t": "Plain", "c": _inlines(text)}]]


def _table(text: str) -> dict[str, Any]:
    """Bangun node ``Table`` minimal dengan caption."""
    return {
        "t": "Table",
        "c": [["", [], []], _caption(text), [], [["", [], []], []], [], [["", [], []], []]],
    }


def _figure(text: str) -> dict[str, Any]:
    """Bangun node ``Figure`` minimal dengan caption."""
    return {"t": "Figure", "c": [["", [], []], _caption(text), []]}


def _header(text: str) -> dict[str, Any]:
    """Bangun node ``Header`` level satu."""
    return {"t": "Header", "c": [1, ["", [], []], _inlines(text)]}


def _equation(number: str) -> dict[str, Any]:
    """Bangun paragraf persamaan display dengan nomor literal."""
    return {
        "t": "Para",
        "c": [
            {"t": "Math", "c": [{"t": "DisplayMath"}, "x = y"]},
            {"t": "Space"},
            _str(number),
        ],
    }


def _marker(spec: lists.ListSpec) -> dict[str, Any]:
    """Bangun blok marker untuk satu kategori daftar."""
    return {"t": "RawBlock", "c": ["html", f"<!-- {spec.marker} -->"]}


def _title_metadata() -> dict[str, Any]:
    """Bangun konteks metadata judul daftar dan label caption."""
    return {
        "metadata": {
            "titles": {
                "tables": "DAFTAR TABEL",
                "figures": "DAFTAR GAMBAR",
                "equations": "DAFTAR PERSAMAAN",
                "appendices": "DAFTAR LAMPIRAN",
            },
            "captions": {
                "table": {"label": "Tabel"},
                "figure": {"label": "Gambar"},
                "equation": {"label": "Persamaan"},
            },
        }
    }


def _document(*blocks: dict[str, Any]) -> dict[str, Any]:
    """Bangun dokumen Pandoc minimal."""
    return {"pandoc-api-version": [1, 23, 1, 2], "meta": {}, "blocks": list(blocks)}


def _raw_texts(value: object) -> list[str]:
    """Kumpulkan seluruh isi blok dan inline OOXML mentah."""
    if isinstance(value, dict):
        found: list[str] = []
        content = value.get("c")
        if (
            value.get("t") in {"RawBlock", "RawInline"}
            and isinstance(content, list)
            and len(content) > 1
            and isinstance(content[1], str)
        ):
            found.append(content[1])
        for item in value.values():
            found.extend(_raw_texts(item))
        return found
    if isinstance(value, list):
        return [text for item in value for text in _raw_texts(item)]
    return []


def _titles(document: dict[str, Any]) -> list[str]:
    """Ambil judul daftar sesuai urutan kemunculan."""
    found: list[str] = []
    for text in _raw_texts(document):
        for title in _TITLES:
            if f">{title}<" in text:
                found.append(title)
                break
    return found


def _count(document: dict[str, Any], needle: str) -> int:
    """Hitung kemunculan teks pada seluruh fragmen OOXML."""
    return sum(text.count(needle) for text in _raw_texts(document))


def _apply(*blocks: dict[str, Any]) -> dict[str, Any]:
    """Jalankan filter daftar pada dokumen kecil."""
    return lists.apply(_document(*blocks), _title_metadata())


def _each_list_starts_new_page() -> bool:
    """Setiap judul daftar bergaya ``ListHeading`` dan memakai ``w:pageBreakBefore``."""
    result = _apply(*(_marker(spec) for spec in lists.CATEGORIES))
    raw = _raw_texts(result)
    headings = [text for text in raw if "<w:pageBreakBefore/>" in text]
    return (
        len(headings) == len(lists.CATEGORIES)
        and all('w:val="ListHeading"' in text for text in headings)
        and _titles(result) == list(_TITLES)
    )


def _tables_before_figures() -> bool:
    """Marker gambar di depan marker tabel tetap menghasilkan tabel lebih dulu."""
    table = lists.category_spec("tables")
    figures = lists.category_spec("figures")
    result = _apply(
        _marker(figures),
        _marker(table),
        _table("Tabel 1.1 Data"),
        _figure("Gambar 1.1 Diagram"),
    )
    return _titles(result) == ["DAFTAR TABEL", "DAFTAR GAMBAR"]


def _figures_before_equations() -> bool:
    """Daftar gambar selalu mendahului daftar persamaan."""
    figures = lists.category_spec("figures")
    equations = lists.category_spec("equations")
    result = _apply(
        _marker(equations),
        _marker(figures),
        _figure("Gambar 1.1 Diagram"),
        _equation("(1.1)"),
    )
    return _titles(result) == ["DAFTAR GAMBAR", "DAFTAR PERSAMAAN"]


def _equations_before_appendix() -> bool:
    """Daftar persamaan selalu mendahului daftar lampiran."""
    equations = lists.category_spec("equations")
    appendices = lists.category_spec("appendices")
    result = _apply(
        _marker(appendices),
        _marker(equations),
        _equation("(1.1)"),
        _header("Lampiran 1 Data"),
    )
    return _titles(result) == ["DAFTAR PERSAMAAN", "DAFTAR LAMPIRAN"]


def _appendix_last() -> bool:
    """Daftar lampiran menjadi daftar terakhir pada marker acak."""
    result = _apply(
        _marker(lists.category_spec("appendices")),
        _marker(lists.category_spec("equations")),
        _marker(lists.category_spec("figures")),
        _marker(lists.category_spec("tables")),
        _table("Tabel 1.1 Data"),
        _figure("Gambar 1.1 Diagram"),
        _equation("(1.1)"),
        _header("Lampiran 1 Data"),
    )
    return _titles(result) == list(_TITLES)


def _caption_list_uses_toc_c() -> bool:
    r"""Daftar caption memakai ``TOC \\c`` dan tidak menulis field ``TC``."""
    result = _apply(
        _marker(lists.category_spec("tables")),
        _table("Tabel 1.1 Data"),
    )
    repeated = lists.apply(result, {})
    return _count(repeated, 'TOC \\c "Tabel"') == 1 and _count(repeated, "TC ") == 0


def _appendix_uses_toc_f() -> bool:
    r"""Daftar lampiran tetap memakai ``TC`` dan ``TOC \\f``."""
    result = _apply(
        _marker(lists.category_spec("appendices")),
        _header("Lampiran 1 Data"),
    )
    return _count(result, 'TC "Lampiran 1 Data"') == 1 and _count(result, 'TOC \\f "Appendix"') == 1


def _missing_marker_is_ignored() -> bool:
    """Dokumen tanpa marker tidak menerima daftar maupun field."""
    document = _document(
        _table("Tabel 1.1 Data"),
        _figure("Gambar 1.1 Diagram"),
        _equation("(1.1)"),
        _header("Lampiran 1 Data"),
    )
    return lists.apply(document, {}) == document


def _missing_title_is_rejected() -> object:
    """Marker yang hadir tanpa judul daftar harus ditolak."""
    document = _document(_marker(lists.category_spec("tables")), _table("Tabel 1.1 Data"))
    return lists.apply(document, {})


def _missing_table_label_is_rejected() -> object:
    """Marker tabel tanpa label caption harus ditolak."""
    context = _title_metadata()
    context["metadata"]["captions"].pop("table")
    document = _document(_marker(lists.category_spec("tables")))
    return lists.apply(document, context)


def _missing_figure_label_is_rejected() -> object:
    """Marker gambar tanpa label caption harus ditolak."""
    context = _title_metadata()
    context["metadata"]["captions"].pop("figure")
    document = _document(_marker(lists.category_spec("figures")))
    return lists.apply(document, context)


def _missing_equation_label_is_rejected() -> object:
    """Marker persamaan tanpa label caption harus ditolak."""
    context = _title_metadata()
    captions = context["metadata"]["captions"]
    captions.pop("equation")
    document = _document(_marker(lists.category_spec("equations")))
    return lists.apply(document, context)


def _unknown_category_is_rejected() -> None:
    """Nama kategori di luar empat daftar kanonik ditolak."""
    lists.category_spec("daftar-pustaka")


CONTRACT = Contract(
    lane="2.3-lists",
    scope=(
        "src/autooffice/docx/filter/__init__.py",
        "src/autooffice/docx/filter/lists.py",
        "tests/docx/test_filter_lists.py",
    ),
    implemented=True,
    invariants=(
        Invariant("canonical_order", _appendix_last),
        Invariant("caption_list_uses_toc_c", _caption_list_uses_toc_c),
        Invariant("each_list_starts_new_page", _each_list_starts_new_page),
    ),
    error_codes=("CAPTION-CONFIG", "LIST-CATEGORY", "LIST-TITLE"),
    budget_ms=100,
    config=(
        ConfigKey(
            "titles.tables",
            "document.md",
            "marker daftar-tabel hadir",
            "missing_list_title_is_rejected",
        ),
        ConfigKey(
            "titles.figures",
            "document.md",
            "marker daftar-gambar hadir",
            "missing_list_title_is_rejected",
        ),
        ConfigKey(
            "titles.equations",
            "document.md",
            "marker daftar-persamaan hadir",
            "missing_list_title_is_rejected",
        ),
        ConfigKey(
            "titles.appendices",
            "document.md",
            "marker daftar-lampiran hadir",
            "missing_list_title_is_rejected",
        ),
        ConfigKey(
            "captions.table.label",
            "document.md",
            "marker daftar-tabel hadir",
            "missing_table_label_is_rejected",
        ),
        ConfigKey(
            "captions.figure.label",
            "document.md",
            "marker daftar-gambar hadir",
            "missing_figure_label_is_rejected",
        ),
        ConfigKey(
            "captions.equation.label",
            "document.md",
            "marker daftar-persamaan hadir",
            "missing_equation_label_is_rejected",
        ),
    ),
    literals=(r"^Lampiran\s+\d+\b",),
    literal_reasons={
        r"^Lampiran\s+\d+\b": "pola regex penanda heading lampiran; bukan teks tampilan",
    },
    cases=(
        Case("tables_list_comes_before_figures", _tables_before_figures, True),
        Case("figures_list_comes_before_equations", _figures_before_equations, True),
        Case("equations_list_comes_before_appendix", _equations_before_appendix, True),
        Case("appendix_list_is_last", _appendix_last, True),
        Case("each_list_starts_new_page", _each_list_starts_new_page, True),
        Case("caption_list_uses_toc_c", _caption_list_uses_toc_c, True),
        Case("appendix_uses_toc_f", _appendix_uses_toc_f, True),
        Case("missing_list_marker_is_ignored", _missing_marker_is_ignored, True),
        Case(
            "missing_table_label_is_rejected",
            _missing_table_label_is_rejected,
            FilterError,
            "CAPTION-CONFIG",
        ),
        Case(
            "missing_figure_label_is_rejected",
            _missing_figure_label_is_rejected,
            FilterError,
            "CAPTION-CONFIG",
        ),
        Case(
            "missing_equation_label_is_rejected",
            _missing_equation_label_is_rejected,
            FilterError,
            "CAPTION-CONFIG",
        ),
        Case(
            "missing_list_title_is_rejected",
            _missing_title_is_rejected,
            FilterError,
            "LIST-TITLE",
        ),
        Case(
            "unknown_list_category_is_rejected",
            _unknown_category_is_rejected,
            FilterError,
            "LIST-CATEGORY",
        ),
    ),
)
