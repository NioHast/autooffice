---
title: "Tabel header-only dengan caption bawah"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "01-tabel-header-only"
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

Dokumen ini menguji tabel yang hanya memiliki baris header. Caption ditulis
setelah tabel dan harus tetap terikat pada tabel yang benar.

## Tabel tanpa baris data

| Kolom A | Kolom B |
| --- | --- |

: Data header-only

Tabel di atas tidak memiliki baris data. Validasi caption harus menerima
caption bawah walaupun tabel tidak memiliki baris isi.

# Pembahasan

Paragraf ini memenuhi urutan bab pada struktur tugas. Tidak ada tabel lain di
bab ini.

# Penutup

Tabel header-only dengan caption bawah sudah diperiksa pada bab pertama.
