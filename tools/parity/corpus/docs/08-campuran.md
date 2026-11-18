---
title: "Tabel, gambar, dan blok kode"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "08-campuran"
structure: assignment
format: undip-msi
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

<!-- daftar-isi -->

# Pendahuluan

Paragraf pengantar untuk memenuhi urutan bab.

# Pembahasan

## Tabel pengujian

: Hasil pengujian

| Kasus | Status |
| --- | --- |
| Satu | Lulus |
| Dua | Lulus |

## Gambar pengujian

![Diagram kotak](gambar/kotak.png)

## Blok kode

```python
def nilai(angka: int) -> int:
    return angka * 2
```

Tabel, gambar, dan blok kode berada dalam satu dokumen. Blok kode menjadi tabel
satu sel pada DOCX, sehingga jumlah tabel pada snapshot bertambah.

# Penutup

Paragraf penutup untuk memenuhi urutan bab.
