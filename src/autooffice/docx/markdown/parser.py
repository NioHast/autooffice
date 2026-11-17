"""Parser Markdown bersama untuk aturan blok dan code span.

Satu konfigurasi ``MarkdownIt`` dipakai oleh :mod:`fences` dan :mod:`blocks`
agar tabel dikenali sama di seluruh pipeline. Parser ini hanya menambah rule
``table`` di atas CommonMark.
"""

from markdown_it import MarkdownIt

MARKDOWN = MarkdownIt("commonmark").enable("table")

__all__ = ["MARKDOWN"]
