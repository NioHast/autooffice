---
title: "Laporan Konformasi Format"
lang: "id-ID"
format: "undip-msi"
glossary: "terms.txt"
bibliography: "references.bib"
csl: "citation.csl"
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
  bibliography: "DAFTAR PUSTAKA"
toc: true
---

<!-- section: cover -->

::: {custom-style="CoverTitle"}
LAPORAN KONFORMASI FORMAT
:::

::: {custom-style="CoverName"}
Nama Mahasiswa
:::

::: {custom-style="CoverInstitution"}
UNIVERSITAS DIPONEGORO
:::

<!-- section-break -->

<!-- section: front -->

# KATA PENGANTAR {-}

Laporan ini menguji artefak pipeline secara menyeluruh.[^glosarium]

[^glosarium]: Istilah artefak dipakai untuk berkas hasil build.

<!-- daftar-isi -->

<!-- daftar-tabel -->

<!-- daftar-gambar -->

<!-- daftar-persamaan -->

<!-- section: body -->

# Pendahuluan

Harness ini memeriksa artefak keluaran setiap format [@macfarlane2024].

: Ringkasan komponen harness

| Komponen | Peran |
| --- | --- |
| Pipeline | Membangun DOCX |
| Oracle | Memeriksa keluaran |

# Pembahasan

Bab ini membandingkan hasil oracle antar format.

: Perbandingan oracle konformasi

| Oracle | Cakupan |
| --- | --- |
| Gaya | pStyle dan rStyle |
| Halaman | pgSz dan pgMar |

![Logo format undip-msi](logo.jpg){width=3cm}

$$
y = mx + b
$$

<!-- section: back -->

# Lampiran {-}

Lampiran memuat catatan tambahan.
