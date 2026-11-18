---
title: "Caption judul saja"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "02-caption-prefix"
structure: assignment
format: undip-msi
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

# Pendahuluan

Dokumen ini menguji caption yang ditulis sebagai judul saja. Filter menambahkan
label dan nomor berdasarkan bab serta urutan objek.

## Tabel judul saja

: Data responden

| Nama | Nilai |
| --- | --- |
| Ahmad | 90 |
| Budi | 85 |

Caption tabel di atas tidak memuat label maupun nomor. Filter menulis prefix
`Tabel 1.1` di depannya.

## Gambar judul saja

![Kotak](gambar/kotak.png)

Alt text gambar juga hanya memuat judul. Filter menulis prefix `Gambar 1.1` di
depan judul.

# Pembahasan

Paragraf ini memenuhi urutan bab.

# Penutup

Paragraf penutup untuk memenuhi urutan bab.
