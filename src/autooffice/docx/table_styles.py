"""Nama style paragraf per peran sel tabel.

Filter membungkus paragraf sel dengan nama style ini, dan verifikasi reference
memastikan keduanya terdefinisi sebelum Pandoc merender dokumen.
"""

TABLE_HEADER_STYLE = "TableHeader"
TABLE_CELL_STYLE = "TableCell"
TABLE_ROLE_STYLE_IDS = (TABLE_HEADER_STYLE, TABLE_CELL_STYLE)
