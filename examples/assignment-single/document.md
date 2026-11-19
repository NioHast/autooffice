---
title: "Analisis Pipeline Markdown untuk Laporan Tugas"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "Tugas"
structure: assignment
format: undip-msi
heading_numbering: arabic_dotted
toc: false
captions:
  enabled: true
  table:
    label: "Tabel"
  figure:
    label: "Gambar"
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
ANALISIS PIPELINE MARKDOWN UNTUK LAPORAN TUGAS
:::

::: {custom-style="CoverCourse"}
**Penulisan Laporan Akademik**
:::

\

::: {custom-style="CoverImage"}
![](logo.jpg){width=4.7cm}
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

<!-- section: body -->

# Pendahuluan

## Latar Belakang

Laporan akademik menuntut struktur, penomoran, dan sitasi yang konsisten. Penulisan langsung di pengolah kata sering membuat format berpindah saat dokumen disunting ulang. Pemisahan antara naskah dan presentasi mengurangi masalah tersebut: naskah ditulis dalam Markdown, lalu dikonversi oleh Pandoc [@pandoc2024] menjadi DOCX. PDF dapat diekspor manual dari DOCX setelah review.

Pendekatan ini juga memudahkan peninjauan melalui Git. Perubahan teks tampil sebagai diff baris, bukan sebagai berkas biner yang tidak terbaca. Aturan keluaran dapat diganti tanpa menulis ulang isi laporan.

## Rumusan Masalah

1. Bagaimana menyusun naskah tugas dalam struktur bab yang baku?
2. Bagaimana memastikan format, front matter, dan sitasi konsisten saat build?
3. Bagaimana memisahkan konten dari aturan visual agar mudah dipakai ulang?

## Tujuan

Tujuan tugas ini adalah menghasilkan contoh laporan dengan format `undip-msi` dan pipeline Python `autooffice`. Kunci `structure: assignment` hanya metadata kompatibilitas dan tidak menentukan urutan bab.

# Pembahasan

## Lapisan Format

Tampilan dokumen tidak bergantung pada isi: margin, tipografi, gaya caption, dan footer berasal dari `reference.docx` format `undip-msi` yang dibangun oleh `tools/reference/build.py`. `reference.docx` menyimpan style, definisi numbering, geometri halaman, serta footer; front matter `document.md` mengatur perilaku seperti `captions`, `titles`, `toc`, dan `heading_numbering`. Nilai visual itu merujuk panduan kampus, sedangkan format yang sama juga menyediakan CSL `citation.csl`.

## Lapisan Struktur

Urutan bagian mengikuti Heading 1 di body dengan marker peran section, misalnya `<!-- section: body -->`; penomoran diatur `heading_numbering: arabic_dotted` di front matter. Contoh ini memakai penomoran Arab bertitik dengan tiga bab:

: Peran berkas dalam pipeline satu berkas

| Lapisan | Berkas | Peran |
| --- | --- | --- |
| Format | `reference.docx` | Margin, tipografi, gaya caption, dan footer |
| Struktur | `document.md` | Marker section, TOC, dan `heading_numbering` |
| Konten | `document.md` | Front matter, naskah, tabel, gambar, dan sitasi |
| Aset | `references.bib`, `gambar/` | Entri BibTeX dan gambar lokal |

Berkas `document.md` menyimpan naskah sekaligus penanda strukturnya. Dengan begitu, dokumen contoh dapat memakai format lain tanpa menulis ulang isi bab.

## Lapisan Konten dan Pipeline

Konten berisi front matter, bab Markdown, gambar, dan bibliografi. Perintah `autooffice check` memvalidasi front matter, caption tabel, alt text gambar, dan urutan heading body. Perintah `autooffice build` merender PlantUML, membuang front matter dan mengirim metadata JSON terkurasi, menjalankan Pandoc dengan filter JSON, lalu menjalankan package pass DOCX untuk section, numbering, field, dan verifikasi.

```bash
uv run --project . autooffice check examples/assignment-single/document.md
uv run --project . autooffice build examples/assignment-single/document.md --target docx
```

```{.plantuml caption="Alur check dan build satu berkas"}
@startuml
start
:document.md;
:autooffice check;
:autooffice build;
:Pandoc;
:Filter JSON + package pass;
:DOCX;
:PDF manual;
stop
@enduml
```

Pandoc menangani konversi dokumen [@pandoc2024]. Sebelum DOCX ada, filter JSON Python mengubah AST untuk caption, daftar isi, persamaan, daftar, istilah, dan heading; setelah DOCX terbentuk, package pass mengatur section, numbering, field, dan verifikasi paket Office Open XML [@iso2021openxml]. Sumber Markdown yang sama dipakai untuk DOCX. PDF diekspor manual dari DOCX melalui Microsoft Word setelah pengguna memperbarui field dengan Ctrl+A lalu F9.

# Penutup

## Kesimpulan

Pemisahan tampilan dan konten membuat laporan lebih mudah diperiksa dan dibangun ulang. Naskah tetap berupa Markdown, sedangkan aturan visual berada di `reference.docx` dan urutan bab ditandai di body. Pipeline Python `autooffice` menjalankan validasi, filter AST, dan package pass DOCX tanpa memerlukan skrip build terpisah.

## Saran

Langkah berikutnya adalah menambah format institusi lain dan memperluas pemeriksaan paritas keluaran DOCX. Contoh juga dapat diperluas dengan studi kasus yang memakai tabel dan gambar dalam jumlah lebih banyak.

<!-- section: back -->
