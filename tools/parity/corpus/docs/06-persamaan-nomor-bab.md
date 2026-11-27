---
title: "Persamaan tampil dengan nomor per bab"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "06-persamaan-nomor-bab"
structure: assignment
format: undip-msi
toc: false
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

# Pendahuluan

Persamaan tampil pada bab pertama memakai nomor yang mengikuti bab.

$$
P = \frac{N_{\text{sama}}}{N_{\text{total}}} \times 100\%
$$

Nomor persamaan ditulis oleh pipeline, bukan oleh naskah.

# Pembahasan

Persamaan pada bab kedua harus memulai ulang nomor urut dari satu.

$$
\bar{x} = \frac{1}{n}\sum_{i=1}^{n} x_i
$$

Dua persamaan pada dua bab menguji penomoran per bab.

# Penutup

Tidak ada persamaan pada bab penutup.
