---
title: "Dua tabel berurutan dengan caption atas"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "03-dua-tabel-caption-atas"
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

Paragraf pengantar untuk memenuhi urutan bab.

# Pembahasan

## Dua tabel berurutan

: Data pertama

| Kode | Nilai |
| --- | --- |
| A | 10 |
| B | 20 |

: Data kedua

| Kode | Nilai |
| --- | --- |
| C | 30 |
| D | 40 |

Dua tabel di atas ditulis berurutan tanpa paragraf di antaranya. Keduanya
memakai caption atas. Pipeline harus memberi nomor tabel yang berbeda dan tidak
membiarkan satu caption dipakai oleh dua tabel.

# Penutup

Paragraf penutup untuk memenuhi urutan bab.
