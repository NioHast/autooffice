---
title: "Pemetaan Sebaran Terumbu Karang dengan Pesawat Nirawak"
author: "Nama Peneliti"
nim: "21000000000001"
lecturer: "Dr. Nama Pembimbing"
lecturer_label: "Pembimbing:"
institution: "Universitas Alien"
faculty: "Program Studi Ilmu Kelautan"
year: "2026"
date: "November 2026"
lang: "id-ID"
report_name: "Laporan Alien"
structure: thesis
format: alien
captions:
  enabled: true
  table:
    label: "Grafik"
  figure:
    label: "Diagram"
  equation:
    label: "Persamaan"
  separator: ":"
titles:
  toc: "ISI"
  tables: "DAFTAR GRAFIK"
  figures: "DAFTAR DIAGRAM"
  equations: "DAFTAR RUMUS"
  appendices: "LAMPIRAN"
---

<!-- section: cover -->

::: {custom-style="CoverTitle"}
PEMETAAN SEBARAN TERUMBU KARANG\
DENGAN PESAWAT NIRAWAK
:::

\

::: {custom-style="CoverImage"}
![](logo.jpg){width=4.5cm}
:::

\

::: {custom-style="CoverLine"}
Disusun oleh:
:::

::: {custom-style="CoverName"}
**Nama Peneliti**
:::

::: {custom-style="CoverLine"}
21000000000001
:::

\

::: {custom-style="CoverInstitution"}
PROGRAM STUDI ILMU KELAUTAN
:::

::: {custom-style="CoverInstitution"}
UNIVERSITAS ALIEN
:::

::: {custom-style="CoverInstitution"}
2026
:::

<!-- section-break -->

<!-- section: front -->

# KATA PENGANTAR {-}

Laporan ini disusun untuk mendokumentasikan pengolahan citra udara menjadi
peta sebaran terumbu karang. Penulis mengucapkan terima kasih kepada tim
lapangan yang telah membantu proses akuisisi dan verifikasi data.

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# ABSTRAK {-}

Penelitian ini memetakan sebaran terumbu karang dari citra udara. Klasifikasi
dilakukan dengan pendekatan pembelajaran mesin, sedangkan validasi lapangan
memakai transek dan titik kontrol. Hasil awal menunjukkan bahwa peta yang
dihasilkan dapat memisahkan kelas karang hidup, karang mati, dan substrat
dasar.

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

<!-- daftar-isi -->

<!-- daftar-tabel -->

<!-- daftar-gambar -->

<!-- daftar-persamaan -->

<!-- daftar-lampiran -->

<!-- section: body -->

# Pendahuluan

Pemetaan terumbu karang membutuhkan data spasial yang konsisten dan dapat
diperbarui. Pendekatan machine learning dipakai untuk mengklasifikasi citra
udara menjadi kelas tutupan dasar laut[^ml].

[^ml]: Machine learning adalah pendekatan yang melatih model dari contoh
    berlabel, lalu memakai model itu untuk memprediksi kelas pada citra baru.

# Metode Penelitian

## Akuisisi Data

Citra dikumpulkan dengan pesawat nirawak pada ketinggian tetap. Koreksi
radiometrik dan ortorektifikasi dilakukan sebelum citra masuk ke tahap
klasifikasi. Data remote sensing ini menjadi masukan utama model.

## Pengolahan Data

Sampel ground truth diambil dari transek lapangan dan dipadankan dengan
koordinat citra. Model dilatih dengan pembagian data latih dan data uji yang
terpisah agar evaluasi tidak bias.

$$
F_1 = 2 \cdot \frac{P \cdot R}{P + R}
$$

# Hasil dan Pembahasan

## Evaluasi Model

Model mencapai nilai F1 sebesar 0,91 pada data uji. Grafik berikut merangkum
perbandingan metrik evaluasi.

| Metrik | Nilai |
| --- | ---: |
| Akurasi | 0,93 |
| Presisi | 0,89 |
| Recall | 0,92 |

: Perbandingan metrik evaluasi model

## Diagram Alur

Diagram berikut menunjukkan alur pengolahan citra dari akuisisi sampai peta
akhir.

![Alur pengolahan citra udara](logo.jpg){width=6cm}

<!-- section: back -->

# Lampiran 1 Data Pengujian

Data pengujian memuat koordinat transek, kelas tutupan, dan nilai metrik per
lokasi. Berkas mentah disimpan terpisah dari naskah agar ukuran dokumen tetap
kecil.
