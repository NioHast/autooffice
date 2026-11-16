# ADR 0021: Heading di Dalam Tabel Bukan Struktur Dokumen

- Status: diterima
- Tanggal: 2026-11-16
- Pemilik: DOCX owner
- Rujukan: [ADR 0015](0015-native-heading-numbering.md),
  [numbering DOCX](../dev/docx/numbering.md), dan
  [kontrak DOCX](../contracts/docx.md)

## Konteks

Pandoc dapat menulis heading di dalam `w:tbl`, misalnya ketika tabel memuat
teks yang kebetulan memakai style `Heading1`. Heading seperti itu bukan bab:
ia tidak boleh menambah counter bab, tidak boleh membuka section, dan tidak
boleh muncul di daftar isi atau navigation pane.

Sebelumnya iterator heading membaca seluruh paragraf di `document.xml`.
Akibatnya heading di dalam tabel ikut menjadi chapter candidate, lalu
`stages/sections.py` memanggil `children.index(heading)` terhadap daftar child
langsung `w:body` dan gagal dengan `ValueError`.

Kasus serupa muncul untuk wrapper lain. `w:ins`, `w:moveTo`, `w:sdt`, dan
`w:customXml` dapat membungkus paragraf body-level. Heading di dalam wrapper
itu tetap bagian struktur dokumen, tetapi paragrafnya bukan child langsung
`w:body`. Membedakan wrapper tabel dari wrapper transparan diperlukan agar
chapter tidak hilang diam-diam.

## Keputusan

1. **Hanya `w:tbl` yang membuat paragraf bukan struktur dokumen.** Heading di
   dalam tabel dilewati oleh `iter_chapter_candidates` dan `iter_headings`.
2. **Heading tabel tidak menjadi bab dan tidak masuk TOC.** Paragraf
   `Heading1`-`Heading3` di dalam tabel mendapat `w:outlineLvl w:val="9"`
   (body text). Override `w:numPr` dengan `numId=0` hanya ditambahkan bila
   paragraf belum memiliki `w:numPr` eksplisit; numbering yang disengaja
   tidak dihapus.
3. **Wrapper lain transparan.** `w:ins`, `w:moveTo`, `w:sdt`, dan
   `w:customXml` ditembus oleh iterator heading. Chapter di dalam wrapper
   tersebut tetap bernomor dan tetap terlihat oleh TOC.
4. **Section memakai host.** `iter_sections` memakai `body_host` untuk
   menentukan `body_start`/`back_start`. Jenis section dan deteksi cover
   memakai `_section_paragraphs`, yang menembus wrapper transparan dengan
   `w:tbl` sebagai batas. `stages/sections.py` mengindeks dan menyisipkan
   break memakai `body_host(paragraph)`, yaitu nenek moyang yang merupakan
   child langsung `w:body`, bukan paragraf di dalam wrapper. Boundary
   `w:sectPr` di dalam wrapper juga dikenali lewat host yang sama.
5. **Konten terhapus tidak dimutasi.** Heading di dalam `w:del`/`w:moveFrom`
   difilter dari `iter_chapter_candidates`, `iter_headings`, dan
   `apply_heading_numbering`; manifest juga tidak memasukkannya ke
   `heading_path`.

## Alternatif yang ditolak

| Alternatif | Alasan ditolak |
| --- | --- |
| Melewati semua wrapper, termasuk `w:ins` dan `w:sdt`. | Chapter hasil tracked insert dan body yang dibungkus sdt akan kehilangan nomor serta entri TOC secara diam-diam. |
| Menangani heading tabel hanya dengan `numId=0`. | Nomor mati, tetapi `outlineLvl` dari style tetap membuat heading muncul di TOC dan navigation pane. |
| Selalu menimpa `w:numPr` heading tabel. | Numbering eksplisit milik penulis terhapus, termasuk `ilvl` dan `numId` aslinya. |
| Menambahkan `try/except ValueError` di stage sections. | Gejala crash hilang, tetapi heading tabel tetap menggeser klasifikasi chapter dan jumlah heading. |

## Konsekuensi

- Heading di dalam tabel tidak menambah nomor bab, tidak membuka section, dan
  tidak muncul di TOC atau navigation pane.
- Heading di dalam `w:ins`, `w:moveTo`, `w:sdt`, atau `w:customXml` tetap
  berperilaku sebagai heading body.
- Section break untuk heading ber-wrapper disisipkan sebelum wrapper terluar.
  Bila beberapa chapter berada dalam satu wrapper yang sama, wrapper itu hanya
  dapat membuka satu section.
- Tidak ada fallback diam-diam: heading tabel dikeluarkan secara eksplisit
  lewat `numId=0` dan `outlineLvl=9`, sedangkan wrapper transparan tetap
  menghasilkan nomor dan entri TOC.

## Status

Diterima dan berlaku untuk pipeline DOCX saat ini.
