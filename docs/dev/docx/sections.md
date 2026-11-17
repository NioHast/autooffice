# Section, Header, dan Footer

Halaman ini menjelaskan section break, margin, ukuran halaman, header, dan
footer. Kontrak ada di [contracts/docx.md](../../contracts/docx.md).

`src/autooffice/docx/package/sections.py` adalah satu-satunya pintu untuk membaca dan
mengubah `w:sectPr`, format nomor halaman, serta part header/footer. Stage
tidak memakai `zipfile` atau regex terhadap `document.xml`; semua perubahan
melewati helper di modul ini.

`sections.py` memakai `heading_level` dan `paragraph_style_id` dari
`paragraphs.py` untuk mengenali heading batas section, tetapi tidak memiliki
penomoran heading. `apply_heading_numbering` dan `is_unnumbered` ada di
`heading_numbering.py`, yang tidak menyentuh section, header/footer, atau
geometri halaman. Nomor heading sendiri dihasilkan `native_numbering.py`.

Section pada OOXML diakhiri `w:sectPr`; section terakhir memakai `w:sectPr` di
akhir `w:body`, sedangkan section lain memakai `w:sectPr` di dalam `w:pPr`
paragraf pemutus. Boundary juga boleh berada di dalam wrapper transparan
(`w:sdt`, `w:ins`, `w:moveTo`, `w:customXml`); `w:tbl` tetap batas struktur.
Model `Section` memakai indeks child langsung `w:body` agar stabil untuk
pembacaan dan penyisipan, sehingga host wrapper dipakai sebagai indeks.

## Header dan footer

Stage `page_numbers` menulis header body kosong dan field `PAGE` di footer.
Footer front matter rata kanan, footer body biasa rata kanan, dan footer
halaman pertama bab rata tengah. Semua footer terlihat; tidak ada `w:vanish`
pada nomor halaman. Format Romawi/Arab tetap diatur `w:pgNumType` per section.
Cover tidak memiliki part header/footer.

## Referensi resmi

Label registry yang dipakai halaman ini: `WordprocessingML API reference`.
URL resminya ada di [registry referensi](../references.md).

## Halaman terkait

- [page.md](page.md) untuk ukuran halaman dan `content_width`.
- [numbering.md](numbering.md) untuk penomoran heading.
- [paragraphs.md](paragraphs.md) untuk helper heading.
- [../pipeline/stages.md](../pipeline/stages.md) untuk stage `sections` dan
  `page_numbers`.
