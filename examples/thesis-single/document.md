---
title: "Analisis Pipeline Dokumen Akademik Berbasis Markdown dan Pandoc"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "Tugas"
structure: thesis
format: undip-msi
heading_numbering: bab_roman
captions:
  enabled: true
  table:
    label: "Tabel"
  figure:
    label: "Gambar"
  equation:
    label: "Persamaan"
  separator: " "
titles:
  toc: "DAFTAR ISI"
  tables: "DAFTAR TABEL"
  figures: "DAFTAR GAMBAR"
  equations: "DAFTAR PERSAMAAN"
  appendices: "DAFTAR LAMPIRAN"
  bibliography: "DAFTAR PUSTAKA"
bibliography: references.bib
---

<!-- section: cover -->

::: {custom-style="CoverTitle"}
ANALISIS PIPELINE DOKUMEN AKADEMIK\
BERBASIS MARKDOWN DAN PANDOC
:::

::: {custom-style="CoverLecturer"}
Dosen Pembimbing: **Dr. Nama Dosen Pembimbing, M.Kom.**
:::

\

::: {custom-style="CoverImage"}
![](logo.jpg){width=4.88cm}
:::

\

::: {custom-style="CoverLine"}
Disusun oleh:
:::

::: {custom-style="CoverName"}
**Nama Mahasiswa**
:::

::: {custom-style="CoverLine"}
30000000000000
:::

\

::: {custom-style="CoverInstitution"}
PROGRAM STUDI MAGISTER SISTEM INFORMASI
:::

::: {custom-style="CoverInstitution"}
UNIVERSITAS DIPONEGORO
:::

::: {custom-style="CoverInstitution"}
2026
:::

<!-- section-break -->

<!-- section: front -->

# LEMBAR PENGESAHAN {-}

<!-- TODO: isi teks resmi kampus: kalimat pengesahan dan blok tanda tangan. -->

**Judul:** Analisis Pipeline Dokumen Akademik Berbasis Markdown dan Pandoc

**Penulis:** Nama Mahasiswa
**NIM:** 30000000000000
**Institusi:** Universitas Diponegoro

November 2026

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# PERNYATAAN {-}

<!-- TODO: isi teks resmi kampus: kalimat pernyataan dan blok tanda tangan. -->

**Judul:** Analisis Pipeline Dokumen Akademik Berbasis Markdown dan Pandoc

**Penulis:** Nama Mahasiswa
**NIM:** 30000000000000
**Institusi:** Universitas Diponegoro

November 2026

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# KATA PENGANTAR {-}

Contoh ini disusun untuk memperlihatkan bagaimana naskah akademik dapat
ditulis sebagai Markdown dan dibangun menjadi dokumen Word dengan aturan
format yang terpisah. Ucapan terima kasih disampaikan kepada semua pihak
yang telah menyediakan dokumentasi dan perkakas sumber terbuka yang dipakai
oleh pipeline ini.

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# ABSTRAK {-}

::: {custom-style="AbstractBody"}
Penulisan laporan akademik menuntut struktur, penomoran, dan sitasi yang
konsisten. Perubahan kecil pada naskah sering menggeser tata letak ketika
dokumen disunting langsung di pengolah kata. Contoh ini membahas pipeline
AutoOffice yang memisahkan naskah Markdown dari aturan format dan struktur.
Pipeline memvalidasi front matter dan caption, merender diagram PlantUML,
memanggil Pandoc dengan filter JSON, lalu menerapkan package pass pada DOCX.
Pembahasan difokuskan pada rancangan lapisan, mekanisme validasi, dan struktur
keluaran. Hasil yang ditunjukkan adalah keluaran
contoh untuk struktur tesis, bukan pengukuran kinerja produksi.
:::

::: {custom-style="AbstractKeywords"}
**Kata Kunci:** [Markdown, Pandoc, DOCX, pipeline dokumen]{custom-style="AbstractKeywordText"}
:::

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# ABSTRACT {-}

::: {custom-style="AbstractBodyEn" lang="en-US"}
Academic reports require consistent structure, numbering, and citations.
Small edits often shift the layout when a document is edited directly in a
word processor. This example discusses the AutoOffice pipeline, which
separates Markdown manuscripts from formatting and structure rules. The
pipeline validates front matter and captions, renders PlantUML diagrams,
invokes Pandoc with a JSON filter, and then applies a package pass to the DOCX
file. The discussion focuses on the layer design, validation mechanism, and
output structure. The results show sample output
for the thesis structure rather than production performance measurements.
:::

::: {custom-style="AbstractKeywords" lang="en-US"}
**Keywords:** [Markdown, Pandoc, DOCX, document pipeline]{custom-style="AbstractKeywordText"}
:::

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

<!-- daftar-isi -->
<!-- daftar-tabel -->
<!-- daftar-gambar -->

<!-- section: body -->

# Pendahuluan

## Latar Belakang

Laporan akademik memerlukan struktur bab, penomoran bertingkat, caption, dan
daftar pustaka yang konsisten. Ketika seluruh pekerjaan dilakukan langsung di
pengolah kata, perubahan satu paragraf dapat menggeser posisi tabel, gambar,
dan nomor halaman. Pemisahan antara isi dan presentasi mengurangi masalah
tersebut karena naskah disimpan sebagai teks yang mudah diperiksa dan
dibandingkan [@gruber2004markdown; @pandoc2024].

Pendekatan berbasis Markdown juga memudahkan peninjauan melalui sistem
kontrol versi. Perubahan naskah tampil sebagai diff baris, bukan sebagai
berkas biner yang tidak terbaca. Pipeline `autooffice` memanfaatkan sifat ini
dengan menempatkan aturan visual di `reference.docx`, peran section di body,
dan isi laporan di `document.md`.

## Rumusan Masalah

1. Bagaimana merancang pipeline yang memisahkan naskah, aturan format, dan
   urutan struktur dokumen akademik?
2. Bagaimana memastikan front matter, caption, dan urutan heading tervalidasi
   sebelum proses build dijalankan?
3. Bagaimana menjaga konsistensi caption, persamaan, penomoran, dan daftar
   isi pada keluaran DOCX?

## Tujuan

Tujuan pembahasan ini adalah menjelaskan rancangan pipeline `autooffice`,
menunjukkan mekanisme validasi konfigurasi, caption, dan urutan heading, serta
mendemonstrasikan fitur Markdown yang didukung melalui contoh tesis satu berkas.

## Batasan Masalah

Pembahasan dibatasi pada format `undip-msi` dan contoh tesis lima bab. Kunci
`structure: thesis` hanya metadata kompatibilitas dan tidak menentukan urutan
bab. Keluaran utama adalah DOCX. PDF tidak dibangun oleh AutoOffice; PDF
diekspor manual dari DOCX melalui Microsoft Word setelah field diperbarui.
Contoh tidak mengukur waktu kompilasi atau kualitas tipografi secara
kuantitatif.

# Tinjauan Pustaka

## Markdown dan CommonMark

Markdown diperkenalkan sebagai format teks polos yang mudah dibaca dan
ditulis [@gruber2004markdown]. Spesifikasi CommonMark kemudian menetapkan
aturan sintaks yang lebih ketat agar hasil konversi konsisten di berbagai
perangkat [@commonmark2021]. Varian Pandoc Markdown menambahkan dukungan
tabel pipa, persamaan LaTeX, sitasi BibTeX, dan atribut blok yang dipakai
pipeline ini [@pandoc2024].

## Pandoc sebagai Konverter Dokumen

Pandoc membaca Markdown menjadi abstract syntax tree, lalu menuliskannya ke
format tujuan. Filter Lua dapat mengubah AST sebelum writer dijalankan
[@krewinkel2020pandoc]. Pada `autooffice`, transformasi isi seperti caption,
daftar isi, persamaan, daftar, istilah, dan heading dilakukan pada AST sebelum
DOCX ditulis. Package pass pada DOCX menangani hal yang tidak dapat diwakili
AST, seperti section, numbering, field, dan verifikasi.

## Office Open XML

Standar Office Open XML menyimpan dokumen Word sebagai paket ZIP yang memuat
`word/document.xml`, `word/styles.xml`, `word/numbering.xml`, dan relasi
antarbagian [@iso2021openxml]. Pipeline memanfaatkan struktur ini untuk
memberi nomor persamaan, mengganti field daftar isi, serta mengatur section
dan penomoran halaman.

: Pemetaan lapisan pipeline AutoOffice

| Lapisan | Berkas | Tanggung jawab |
| --- | --- | --- |
| Format | `reference.docx` | Margin, font, gaya caption, dan footer |
| Struktur | `document.md` | Marker section, TOC, dan `heading_numbering` |
| Konten | `document.md` | Judul, abstrak, bab, tabel, gambar, dan sitasi |
| Pipeline | `src/autooffice/docx` | Validasi, orkestrasi, dan penulisan DOCX |

# Metodologi

## Arsitektur Pipeline

Pipeline berjalan dalam dua lapis. Lapis pertama adalah filter JSON Python pada
AST Pandoc sebelum DOCX ada; transformasinya berurutan: `captions`, `toc`,
`equations`, `lists`, `terms`, lalu `frontmatter`. Lapis kedua adalah package
pass pada OOXML setelah DOCX terbentuk untuk section, numbering, field, dan
verifikasi. Hubungan antarbagian tersebut ditunjukkan pada diagram berikut.

```{.plantuml caption="Alur validasi dan build dokumen"}
@startuml
start
:document.md;
:autooffice check;
if (Valid?) then (Ya)
  :Pandoc;
  :Filter JSON + package pass;
  :out/Tugas.docx;
else (Tidak)
  :Perbaiki front matter;
endif
stop
@enduml
```

Validasi awal memeriksa caption tabel, alt text gambar, dan urutan heading
sebelum Pandoc dijalankan. Blok PlantUML dirender menjadi PNG sebelum Pandoc
membaca Markdown. Filter JSON kemudian mengubah AST; setelah Pandoc menulis
DOCX, package pass menerapkan section, numbering heading, field, dan verifikasi
paket.

## Validasi dan Pemeriksaan Awal

Perintah `autooffice check` memuat front matter, memvalidasi caption tabel dan
alt text gambar, lalu memeriksa urutan heading body. Perintah ini tidak
memanggil Word atau Pandoc sehingga aman dijalankan di lingkungan integrasi.

```bash
uv run autooffice check examples/thesis-single/document.md
uv run autooffice build examples/thesis-single/document.md --target docx
```

## Penomoran Persamaan

Persamaan display ditulis dengan LaTeX dan dikonversi Pandoc menjadi OMML.
Filter `equations` memberi nomor `(bab.n)` secara otomatis, sehingga penulis
tidak boleh menulis nomor persamaan secara manual. Rasio paritas keluaran
dapat dinyatakan sebagai berikut.

$$
P = \frac{N_{\text{sama}}}{N_{\text{total}}} \times 100\%
$$

## Pengelolaan Aset

Gambar diletakkan di direktori `gambar/` relatif terhadap `document.md`;
penulis bertanggung jawab memastikan path tidak absolut dan tidak keluar dari
direktori dokumen. Sitasi memakai kunci BibTeX dari berkas `references.bib`;
daftar pustaka dibentuk oleh `--citeproc`, bukan ditulis manual.

# Hasil dan Pembahasan

## Struktur Keluaran DOCX

Keluaran DOCX memuat naskah, gaya paragraf, penomoran, caption, dan aset
gambar dalam satu paket. Pembagian tanggung jawab antara naskah dan bagian
paket ditunjukkan pada gambar berikut.

```{.plantuml caption="Arsitektur pipeline AutoOffice dari Markdown hingga DOCX"}
@startuml
package "Naskah dan aturan" {
  [document.md\nfront matter, bab, dan aset] as MD
  [reference.docx + front matter\naturan visual dan penomoran] as CFG
}
package "Aset dokumen" {
  [gambar/] as IMG
  [references.bib] as BIB
}
[autooffice\nvalidasi dan orkestrasi] as DG
[Pandoc\nAST, sitasi, reference.docx] as PD
[out/Tugas.docx] as OUT

MD --> DG
CFG --> DG
DG --> PD
IMG --> PD
BIB --> PD
PD --> OUT
@enduml
```

## Hasil Pemeriksaan Contoh

Contoh tesis ini memuat lima bab, dua tabel, dua diagram PlantUML, satu
persamaan display, satu blok kode, dan beberapa sitasi. Hasil
pemeriksaan konfigurasi dirangkum pada tabel berikut.

: Aspek yang diperiksa `autooffice check` pada contoh tesis

| Aspek | Mekanisme | Hasil |
| --- | --- | --- |
| Front matter | Kunci dikenal dan field wajib terisi | Lulus |
| Urutan bab | Body dimulai dengan Heading 1 sebelum Heading 2/3 | Lulus |
| Caption | Tabel memiliki caption dan gambar memiliki alt text | Lulus |

## Pembahasan

Pemisahan tampilan dan naskah membuat perubahan format tidak menyentuh isi.
Urutan bab mengikuti Heading 1 di body, sedangkan aturan visual berada di
`reference.docx`. Dengan demikian, dokumen contoh dapat memakai format lain
tanpa menulis ulang isi bab.

Validasi awal juga memberi umpan balik lebih cepat. Kunci front matter yang
tidak dikenal, caption tabel yang hilang, alt text kosong, atau Heading 2/3
sebelum Heading 1 dilaporkan sebelum Pandoc dijalankan. Pendekatan ini lebih
murah daripada memperbaiki DOCX yang sudah terbentuk.

## Keterbatasan

Contoh ini tidak membuktikan paritas visual penuh dengan pedoman kampus.
Pemeriksaan `autooffice check` hanya memvalidasi front matter, caption tabel,
alt text gambar, dan urutan heading body, bukan tampilan akhir. PDF juga
bergantung pada ekspor manual dari Word, sehingga lingkungan tanpa Word hanya
dapat menghasilkan DOCX.

# Penutup

## Kesimpulan

Pipeline `autooffice` memisahkan naskah Markdown, aturan visual `reference.docx`,
dan pemrosesan DOCX. Validasi awal menangkap kesalahan konfigurasi sebelum
proses konversi; filter JSON menangani caption, persamaan, daftar isi, dan
istilah pada AST, sedangkan package pass menangani section, numbering, field,
dan verifikasi DOCX. Contoh tesis satu berkas menunjukkan bahwa fitur-fitur
tersebut dapat ditulis tanpa menyisipkan field Word manual.

## Saran

Pengembangan berikutnya dapat menambah pemeriksaan paritas visual terhadap
pedoman kampus dan memperluas contoh ke format institusi lain. Dokumentasi
juga perlu menjelaskan secara eksplisit kapan suatu fitur divalidasi oleh
`autooffice check` dan kapan fitur tersebut baru diuji saat build DOCX.

<!-- section: back -->

# Lampiran

## Berkas Contoh

- `document.md` memuat front matter dan seluruh bab.
- `references.bib` memuat entri BibTeX yang dikutip.
- Diagram arsitektur ditulis inline di `document.md`; PNG hasil render berada di
  workspace build dan tidak dilacak oleh Git.
- Direktori `out/` digunakan untuk artefak build dan tidak dilacak oleh Git.
