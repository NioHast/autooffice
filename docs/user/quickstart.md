# Quickstart

Panduan singkat dari naskah kosong sampai DOCX, lalu dari `deck.yaml` sampai
PPTX/Slides. PDF diekspor manual dari Word atau PowerPoint setelah review.
Semua perintah `autooffice` dijalankan dari akar repo:

```bash
uv run autooffice <perintah> ...
```

## Daftar isi

- [1. Siapkan berkas](#1-siapkan-berkas)
- [2. Tulis front matter](#2-tulis-front-matter)
- [3. Tulis body](#3-tulis-body)
- [4. Check](#4-check)
- [5. Build](#5-build)
- [6. Periksa output](#6-periksa-output)
- [7. Quickstart deck](#7-quickstart-deck)
- [Contoh](#contoh)

## 1. Siapkan berkas

Buat direktori kerja dengan isi minimal:

```text
tugas/
|-- document.md
|-- terms.txt
|-- references.bib
`-- gambar/          # opsional, dipakai bila ada gambar
```

`terms.txt` berisi glosarium istilah asing, satu istilah per baris. Baris
komentar diawali `#`. `references.bib` berisi entri BibTeX untuk sitasi.

Cara tercepat adalah menyalin salah satu contoh dari akar repo, lalu
menyesuaikan isinya:

```bash
cp -r examples/assignment-single tugas
rm -rf tugas/out tugas/Tugas.docx tugas/build.json tugas/Tugas.build
```

Jangan menyalin `out/`, `build.json`, atau `*.build/` dari contoh. Semuanya
artefak build.

## 2. Tulis front matter

Blok YAML wajib berada di awal `document.md` dan dibatasi `---`.
`report_name` wajib diisi; kunci lain memiliki default atau opsional. Setelah
blok YAML, tulis sampul sebagai Markdown lalu akhiri dengan marker
`<!-- section-break -->`.

````markdown
---
title: "Analisis Pipeline Markdown untuk Laporan Tugas"
author: "Nama Mahasiswa"
nim: "30000000000000"
report_name: "Tugas"
format: undip-msi
heading_numbering: arabic_dotted
toc: false
captions:
  enabled: true
  table:
    label: "Tabel"
  figure:
    label: "Gambar"
titles:
  toc: "DAFTAR ISI"
  tables: "DAFTAR TABEL"
  figures: "DAFTAR GAMBAR"
  equations: "DAFTAR PERSAMAAN"
  appendices: "DAFTAR LAMPIRAN"
  bibliography: "DAFTAR PUSTAKA"
glossary: terms.txt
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

Latar belakang dengan sitasi [@pandoc2024].

# Pembahasan

Isi pembahasan.

# Penutup

Kesimpulan.
````

`captions` dan `titles` diisi seperti contoh. Judul daftar hanya wajib untuk
daftar yang dipakai. Bila `toc: true` atau `toc` tidak diisi, tambahkan marker
`<!-- daftar-isi -->`, biasanya di akhir front matter sebelum
`<!-- section: body -->`. Rincian kunci dan bentuk front matter ada di
[document-format.md](document-format.md).

## 3. Tulis body

Setiap Heading 1 adalah satu bab. Jangan menulis nomor bab; nomor ditambahkan
sesuai `heading_numbering`. Tabel data perlu baris `: Judul tabel`, gambar perlu
alt text yang menjadi caption, dan istilah yang cocok di `terms.txt` dimiringkan
sebagai istilah asing saat build.

## 4. Check

Jalankan pemeriksaan sumber sebelum build:

```bash
uv run autooffice check document.md
```

`check` memvalidasi skema front matter, caption tabel dan alt text gambar,
serta urutan heading body. Perintah ini tidak memanggil Pandoc atau PlantUML
dan tidak menulis berkas. `report_name` yang kosong baru ditolak saat build.

Aturan prosa ada di [writing-rules.md](writing-rules.md). Paket AutoOffice tidak
menyertakan pemeriksa prosa terpisah; jalankan `autooffice doctor` untuk
memeriksa perkakas build:

```bash
uv run autooffice doctor
```

Untuk diagram, pasang Java 21 dan PlantUML 1.2026.10, lalu set
`AUTOOFFICE_PLANTUML`. Rinciannya ada di [plantuml.md](plantuml.md).

## 5. Build

Bangun DOCX:

```bash
uv run autooffice build document.md --target docx
```

DOCX memakai field native Word. AutoOffice tidak mengisi hasil field. Sebelum
review atau ekspor PDF, buka DOCX di Word, tekan Ctrl+A lalu F9. Untuk daftar
isi, pengguna juga dapat memakai References > Update Table.

Tambahkan `--keep` bila intermediate `<nama>.pandoc.docx` dan workspace
`<nama>.build/` perlu diperiksa setelah build. Tanpa flag itu keduanya
dibersihkan. Diagram ditulis sebagai fence `{.plantuml caption="..."}` dan
dirender menjadi PNG saat build. Istilah dari `terms.txt` diterapkan otomatis
tanpa flag tambahan.

## 6. Periksa output

Output ditulis di direktori output. Untuk dokumen pengguna, direktori output
adalah direktori `document.md`:

```text
tugas/
|-- document.md
|-- references.bib
|-- terms.txt
|-- Tugas.docx
|-- build.json
|-- Tugas.pandoc.docx   # hanya dengan --keep
`-- Tugas.build/        # hanya dengan --keep
```

Nama berkas mengikuti `report_name` yang wajib di front matter. Tidak ada nama
default. `build.json` adalah manifest build berisi hash input dan output, versi
Pandoc, durasi, dan warning. Tidak ada `.laporan/manifest.json` dan tidak ada
bookmark `pNNNN`.

Contoh di `examples/<nama>/` menulis ke `examples/<nama>/out/`, sehingga
manifest berada di `out/build.json` dan DOCX di `out/Tugas.docx`.

PDF tidak ditulis oleh build. Setelah DOCX direview dan field diperbarui,
ekspor PDF manual dari Word; lihat [pdf-export.md](pdf-export.md).

## 7. Quickstart deck

Deck memakai satu `deck.yaml` sebagai sumber. Salin contoh demo, lalu hapus
artefak build yang terbawa:

```bash
cp -r examples/demo-deck deck-saya
rm -rf deck-saya/out deck-saya/.autooffice deck-saya/.autooffice-build
```

Edit `deck.yaml`, lalu sesuaikan `copy.yaml`, `transcripts.md`, `assets/`, dan
`diagrams/` bila ada. Path aset relatif terhadap `deck.yaml`.

Periksa sumber tanpa menulis output:

```bash
uv run autooffice check deck-saya/deck.yaml
```

`check` berjalan di Linux, macOS, dan Windows. Build `pptx` juga berjalan di
semua platform tanpa Office, COM, atau `pywin32`. PPTX memakai Arial tanpa
embedding font; layout diukur dengan Liberation Sans yang metrik-kompatibel
Arial.

Bangun PPTX:

```bash
uv run autooffice build deck-saya/deck.yaml --target pptx
```

Sinkronkan ke Google Slides setelah `uv sync --extra google` dan kredensial
OAuth siap. Tutorial OAuth ada di [google-oauth.md](google-oauth.md):

```bash
uv run autooffice build deck-saya/deck.yaml --target slides
```

PDF diekspor manual dari PowerPoint setelah PPTX direview; lihat
[pdf-export.md](pdf-export.md). Di Android, Linux, atau lingkungan tanpa
Arial, aplikasi dapat mengganti Arial dengan Liberation Sans atau font
substitusi lain, sehingga bentuk glyph dapat berbeda.

Rincian authoring ada di [deck-authoring.md](deck-authoring.md), target dan
flag di [CLI AutoOffice](cli.md), dan konsep pipeline di
[deck-pipeline.md](../learn/deck-pipeline.md).

## Contoh

- [assignment-single](../../examples/assignment-single/document.md): tiga bab,
  satu tabel, satu diagram PlantUML, dan `terms.txt`.
- [proposal-single](../../examples/proposal-single/document.md): empat bab,
  satu tabel, daftar isi, dan `terms.txt`.
- [thesis-single](../../examples/thesis-single/document.md): lima bab, front
  matter lengkap, gambar, PlantUML, persamaan, kode, lampiran, dan `terms.txt`.

Lanjutkan ke [writing-rules.md](writing-rules.md) sebelum menulis naskah
panjang. Bila ada kegagalan, lihat [troubleshooting.md](troubleshooting.md).
