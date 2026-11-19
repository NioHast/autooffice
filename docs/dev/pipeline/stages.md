# Urutan Build DOCX

Halaman ini mempertahankan tautan dari panduan pengguna. Dokumentasi pipeline
lengkap ada di [Engine DOCX](../docx-engine.md).

Urutan saat ini:

```text
read document + validate front matter
-> validate Markdown
-> render PlantUML
-> siapkan Markdown materialized dan metadata Pandoc
-> Pandoc + autooffice-pandoc-filter
-> package pass (numbering heading, section, verifikasi, simpan)
-> build.json
```

Tidak ada urutan stage terpisah di package pass. Setelah Pandoc, package hanya
melakukan satu load, satu rangkaian mutasi, satu verifikasi, dan satu save.
