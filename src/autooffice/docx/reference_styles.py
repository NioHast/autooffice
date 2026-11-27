"""Style yang wajib ada pada reference sebelum Pandoc merender.

Filter menulis nama style ini ke AST. Bila reference tidak mendefinisikannya,
Pandoc membuang format yang diminta, jadi pipeline memeriksa keberadaan dan
tipe style sebelum menjalankan Pandoc.
"""

REQUIRED_STYLE_IDS = frozenset(
    {
        "Normal",
        "BodyText",
        "Heading1",
        "Heading2",
        "Heading3",
        "TableCaption",
        "ImageCaption",
        "SourceCode",
        "VerbatimChar",
        "TOC1",
        "TOC2",
        "TOC3",
        "TOCHeading",
        "ListHeading",
        "TableofFigures",
        "Table",
        "TableHeader",
        "TableCell",
        "TableCellRight",
        "TableCellCenter",
        "TableLayout",
        "FigureTable",
        "Figure",
        "ListParagraph",
        "Hyperlink",
        "Bibliography",
        "ForeignTerm",
        "AbstractBody",
        "AbstractKeywords",
        "Equation",
        "CoverTitle",
        "CoverSubtitle",
        "CoverName",
        "CoverInstitution",
        "CoverCourse",
        "CoverLecturer",
        "CoverImage",
        "CoverLine",
    }
)

LIST_HEADING_STYLE = "ListHeading"
TABLE_HEADER_STYLE = "TableHeader"
TABLE_CELL_STYLE = "TableCell"
TABLE_CELL_RIGHT_STYLE = "TableCellRight"
TABLE_CELL_CENTER_STYLE = "TableCellCenter"
TABLE_LAYOUT_STYLE = "TableLayout"
TABLE_ROLE_STYLE_IDS = (
    TABLE_HEADER_STYLE,
    TABLE_CELL_STYLE,
    TABLE_CELL_RIGHT_STYLE,
    TABLE_CELL_CENTER_STYLE,
)
REQUIRED_REFERENCE_STYLES = {
    LIST_HEADING_STYLE: "paragraph",
    TABLE_HEADER_STYLE: "paragraph",
    TABLE_CELL_STYLE: "paragraph",
    TABLE_CELL_RIGHT_STYLE: "paragraph",
    TABLE_CELL_CENTER_STYLE: "paragraph",
    TABLE_LAYOUT_STYLE: "table",
}
REQUIRED_REFERENCE_STYLE_IDS = tuple(REQUIRED_REFERENCE_STYLES)
