# Layout Paragraf

Halaman ini menjelaskan helper layout untuk stage `normalize` dan stage DOCX
lain. Kontrak ada di [contracts/docx.md](../../contracts/docx.md).

`layout.py` adalah satu tempat untuk:

- urutan child `w:pPr`/`w:rPr` dan helper `get_or_add`;
- traversal paragraf/run yang aman terhadap text box dan tracked changes;
- pemakaian scanner field dari `fields.py`;
- penghapusan bold langsung dengan pengecualian run field;
- pembacaan/penulisan `word/document.xml` melalui `DocumentPackage`;
- deteksi `ChapterTitle`/Heading1 sebagai paragraf bab.

Tidak ada I/O ZIP di modul ini. Semua mutasi part dilakukan lewat
`DocumentPackage` agar aturan satu load/satu save tetap berlaku.

## Normalisasi layout

`normalize_layout` menulis spacing dan perataan body ke paragraf yang tidak
dikecualikan. `preserves_layout` memeriksa style, sedangkan
`_preserves_paragraph_layout` yang dipakai normalisasi juga memeriksa konteks
`w:tc`. `Compact` di dalam sel tabel mempertahankan spacing langsung dari
style (before/after 60 twip dan line 240 twip) serta perataan style,
sedangkan `Compact` di luar tabel mengikuti body 1,5 baris dan justify.
Style lain yang dipertahankan adalah `BlockText` (blockquote 1,0 baris).
Indentasi (`w:ind`) tidak pernah ditulis oleh normalisasi.

Pemisahan predikat menjaga perilaku bold: `preserves_layout` hanya melewati
penulisan spacing/jc, sedangkan `exempt_from_bold_strip` menentukan style yang
bold langsungnya dipertahankan. Paragraf seperti `Compact`, `BlockText`, dan
`Bibliography` tetap menjalani penghapusan bold.

## Referensi resmi

Label registry yang dipakai halaman ini: `WordprocessingML API reference`,
`lxml documentation`. URL resminya ada di
[registry referensi](../references.md).

## Halaman terkait

- [paragraphs.md](paragraphs.md) untuk helper paragraf.
- [runs.md](runs.md) untuk helper run.
- [fields.md](fields.md) untuk scanner field.
- [../pipeline/stages.md](../pipeline/stages.md) untuk stage `normalize`.
