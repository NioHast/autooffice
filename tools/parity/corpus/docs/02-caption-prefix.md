---
title: "Caption dengan prefix"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "02-caption-prefix"
structure: assignment
format: undip-msi
bibliography: references.bib
---

# Pendahuluan

Dokumen ini menguji caption yang sudah memuat prefix nomor dari naskah. Pipeline
harus membaca prefix lama, membuangnya, lalu menulis nomor baru berdasarkan bab
dan urutan objek.

## Tabel dengan prefix

: Tabel 1.1:Data responden

| Nama | Nilai |
| --- | --- |
| Ahmad | 90 |
| Budi | 85 |

Caption tabel di atas ditulis dengan titik dua tanpa spasi setelah angka.
Pipeline menormalkannya menjadi satu spasi sebelum judul.

## Gambar dengan prefix

![Gambar 3D](gambar/kotak.png)

Alt text gambar memakai bentuk `Gambar 3D`. Huruf `D` setelah angka membuat
`3D` bukan nomor caption, sehingga pipeline harus mempertahankan kata `3D`
sebagai bagian judul.

# Pembahasan

Paragraf ini memenuhi urutan bab. Prefix caption pada bab pertama sudah diuji.

# Penutup

Dokumen ini tidak memakai caption dengan label Inggris. Bentuk itu diuji pada
fixture error terpisah.
