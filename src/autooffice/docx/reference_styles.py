"""Style paragraf yang wajib ada pada reference sebelum Pandoc merender.

Filter menulis nama style ini ke AST. Bila reference tidak mendefinisikannya,
Pandoc membuang format yang diminta, jadi pipeline memeriksa keberadaannya
sebelum menjalankan Pandoc.
"""

LIST_HEADING_STYLE = "ListHeading"
TABLE_HEADER_STYLE = "TableHeader"
TABLE_CELL_STYLE = "TableCell"
TABLE_CELL_RIGHT_STYLE = "TableCellRight"
TABLE_CELL_CENTER_STYLE = "TableCellCenter"
TABLE_ROLE_STYLE_IDS = (
    TABLE_HEADER_STYLE,
    TABLE_CELL_STYLE,
    TABLE_CELL_RIGHT_STYLE,
    TABLE_CELL_CENTER_STYLE,
)
REQUIRED_REFERENCE_STYLE_IDS = (LIST_HEADING_STYLE, *TABLE_ROLE_STYLE_IDS)
