# Quickstart

Panduan singkat dari naskah kosong sampai DOCX, lalu dari `deck.yaml` sampai
PPTX/Slides. PDF bukan target build; ekspor dilakukan manual setelah review.
Sumber DOCX adalah satu berkas `document.md`: tidak ada direktori bab terpisah
dan `check` maupun `build` menerima path berkas itu secara langsung. Semua
perintah `autooffice` dijalankan dari akar repo. Dari luar direktori repo,
gunakan `uv run --project <repo> autooffice ...`:

```bash
uv run autooffice <perintah> ...
```

Pandoc 3.13 atau lebih baru wajib terpasang dan dapat dipanggil sebagai
`pandoc` dari `PATH` sebelum `build` DOCX atau math PPTX; suite test juga
berhenti di awal bila Pandoc tidak ditemukan. Petunjuk pemasangan ada di label
`Pandoc installation` pada [registry referensi](../dev/references.md); pastikan
`pandoc --version` berhasil dari shell yang sama.

## Daftar isi

- [1. Siapkan berkas](#1-siapkan-berkas)
- [2. Tulis front matter](#2-tulis-front-matter)
- [3. Tulis body](#3-tulis-body)
- [4. Check](#4-check)
- [5. Build](#5-build)
- [6. Periksa output](#6-periksa-output)
- [7. Quickstart deck](#7-quickstart-deck)
- [Batasan](#batasan)
- [Contoh](#contoh)

## 1. Siapkan berkas

Buat direktori kerja dengan isi minimal:

```text
tugas/
|-- document.md
|-- references.bib
|-- terms.txt          # opsional, glosarium istilah asing
|-- gambar/            # opsional, foto
|-- figures/src/       # source diagram dan gambar
`-- figures/out/       # PNG/JPEG hasil render
```

Path relatif di `document.md` dicari dari direktori berkas itu. `bibliography`,
`csl`, dan `glossary` juga menerima path absolut; hindari `..` agar naskah
portabel. Rujuk gambar hasil render di `figures/out/`; PNG wajib punya source
di `figures/src/`. `terms.txt` berisi satu istilah per baris dengan `#` untuk
komentar; `references.bib` berisi entri BibTeX untuk sitasi. Bibliografi dan
CSL lokal di-stage ke workspace build.

Cara tercepat adalah menyalin salah satu contoh dari akar repo, lalu
menyesuaikan isinya:

```bash
cp -r examples/assignment-single tugas
rm -rf tugas/out tugas/Tugas.docx tugas/build.json tugas/Tugas.build
```

Jangan menyalin `out/`, `build.json`, atau `*.build/` dari contoh; semuanya
artefak build. `references.bib` pada contoh sudah memuat entri `pandoc2024`
yang dipakai body; ganti isinya dengan pustaka sendiri.

## 2. Tulis front matter

Blok YAML wajib berada di awal `document.md` dan dibatasi `---`.
`report_name` wajib diisi dan dipakai sebagai nama DOCX; `format` default
`undip-msi`, sedangkan `heading_numbering` default `bab_roman`.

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
  table:
    label: "Tabel"
  figure:
    label: "Gambar"
  equation:
    label: "Persamaan"
bibliography: references.bib
titles:
  bibliography: "DAFTAR PUSTAKA"
---

<!-- section: cover -->

::: {custom-style="CoverTitle"}
ANALISIS PIPELINE MARKDOWN UNTUK LAPORAN TUGAS
:::

::: {custom-style="CoverName"}
**Nama Mahasiswa**
:::

<!-- section-break -->

<!-- section: body -->

# Pendahuluan

Latar belakang dengan sitasi [@pandoc2024].
````

Label `captions.table.label` dan `captions.figure.label` wajib diisi; judul
daftar wajib untuk daftar yang dipakai. `bibliography` memicu citeproc dan
mewajibkan `titles.bibliography`. Sampul, lembar pengesahan, pernyataan, kata
pengantar, abstrak, dan kata kunci adalah Markdown biasa. Baris `\` memberi
jarak vertikal sampul, `<!-- section-break -->` menutup sampul, dan raw OpenXML
`<w:br w:type="page"/>` memulai halaman baru. Aturan marker dan front matter
ada di [document-format.md](document-format.md#front-matter-markdown); contoh
sampul kerja ada di `examples/thesis-single/document.md`.

Bila `toc: true` atau `toc` tidak diisi, tambahkan marker
`<!-- daftar-isi -->`, biasanya sebelum `<!-- section: body -->`. Tanpa marker,
build gagal dengan `TOC-MARKER-MISSING`.

## 3. Tulis body

Setiap Heading 1 adalah satu bab dan body harus dimulai dengan Heading 1.
Jangan menulis nomor bab; nomor ditambahkan sesuai `heading_numbering`. Mode dan
formatnya ada di
[document-format.md](document-format.md#heading-dan-penomoran).

Heading 2 dan 3 boleh berbeda antar dokumen selama tetap bersarang dan tidak
melompati level. Urutan heading tidak ditentukan daftar bab tetap; body
mengikuti urutan Heading 1 di naskah. Tabel data perlu baris `: Judul tabel`,
gambar perlu alt text non-kosong yang menjadi caption, dan istilah yang cocok
di `terms.txt` dimiringkan sebagai istilah asing saat build.

## 4. Check

Jalankan pemeriksaan sumber sebelum build:

```bash
uv run autooffice check document.md
```

`check` memvalidasi skema front matter, caption tabel dan alt text gambar,
serta urutan heading body. Perintah ini tidak memanggil Pandoc dan tidak
menulis berkas. `report_name` yang kosong baru ditolak saat build.
Aturan prosa ada di [writing-rules.md](writing-rules.md). Jalankan
`uv run autooffice doctor` untuk memeriksa perkakas build. Untuk diagram,
tulis source di `figures/src/`, render lewat alat figures, lalu rujuk PNG di
`figures/out/`. Rinciannya ada di [figures.md](figures.md); Java/PlantUML hanya
dibutuhkan saat authoring, bukan saat build.

## 5. Build

```bash
uv run autooffice build document.md --target docx
```

Caption DOCX memakai field native dengan cache angka build; daftar turunan
tidak diisi otomatis. Sebelum review atau ekspor PDF, tekan Ctrl+A lalu F9
untuk caption dan daftar isi. DAFTAR TABEL, DAFTAR GAMBAR, dan DAFTAR
PERSAMAAN perlu References > Update Table (`TablesOfFigures.Update`); F9 saja
tidak cukup.

Flag `--keep` mempertahankan `<nama>.pandoc.docx` dan `<nama>.build/`; tanpa
flag keduanya dibersihkan. Diagram dirujuk sebagai gambar Markdown biasa dari
`figures/out/`; tidak ada fence PlantUML yang dirender saat build. Istilah dari
`terms.txt` diterapkan otomatis tanpa flag tambahan. Tidak ada target `pdf`
atau `all`; PDF diekspor manual dari Word (lihat [pdf-export.md](pdf-export.md)).

## 6. Periksa output

Output ditulis di direktori `document.md`:

```text
tugas/
|-- Tugas.docx
|-- build.json
|-- Tugas.pandoc.docx   # hanya dengan --keep
`-- Tugas.build/        # hanya dengan --keep
```

Nama berkas mengikuti `report_name`. `build.json` adalah manifest build berisi
hash input dan output, versi Pandoc, durasi, dan warning. Tidak ada nama
default, tidak ada `.laporan/manifest.json`, dan tidak ada bookmark `pNNNN`.
Contoh di `examples/<nama>/` menulis ke `examples/<nama>/out/`, dengan manifest
di `out/build.json` dan DOCX di `out/Tugas.docx`.

## 7. Quickstart deck

Deck memakai satu `deck.yaml` schema v2 sebagai sumber. Salin contoh demo,
lalu hapus artefak build yang terbawa:

```bash
cp -r examples/demo-deck deck-saya
rm -rf deck-saya/out deck-saya/.autooffice
```

Edit `deck.yaml`, lalu sesuaikan `copy.yaml`, `transcripts.md`, `assets/`,
`figures/src/`, dan `figures/out/` bila ada. Path aset relatif terhadap
`deck.yaml`.

```bash
uv run autooffice check deck-saya/deck.yaml
uv run autooffice build deck-saya/deck.yaml --target pptx
```

`check` dan build `pptx` berjalan di Linux, macOS, dan Windows tanpa Office,
COM, atau `pywin32`. PPTX memakai Arial tanpa embedding font; geometri berasal
dari template dan Liberation Sans dipakai untuk mengukur tabel. Sinkronkan ke
Google Slides setelah `uv sync --extra google` dan kredensial OAuth siap:

```bash
uv run autooffice build deck-saya/deck.yaml --target slides
```

Tutorial OAuth ada di [google-oauth.md](google-oauth.md). Rincian authoring
ada di [deck-authoring.md](deck-authoring.md), target dan flag di
[CLI AutoOffice](cli.md), dan konsep pipeline di
[arsitektur](../dev/architecture.md#alur-deck).

## Batasan

### DOCX

- Tidak ada pemecahan bab ke berkas terpisah.
- Tidak ada perintah `new` atau `list`; salin contoh atau buat berkas sendiri.
- `check` DOCX tidak memeriksa keberadaan gambar atau bibliografi.
- DOCX bukan sumber. Edit `document.md`, lalu build ulang.
- AutoOffice tidak memakai COM, `pywin32`, atau Office desktop. PDF DOCX
  diekspor manual di luar pipeline.

### Deck

- `check` deck memeriksa schema v2, kontrak template, copy, transkrip, serta
  keberadaan aset gambar. Ia tidak merender gambar atau math.
- `build` deck juga memeriksa aset saat render. Diagram memakai block `image`
  dengan PNG/JPEG dari `figures/out/`; math PPTX memerlukan Pandoc. `kind:
  diagram` dan `.puml` ditolak `DECK-SCHEMA`.
- PDF deck diekspor manual dari PowerPoint; tidak ada target `pdf` atau `all`.

## Contoh

- [assignment-single](../../examples/assignment-single/document.md): tiga bab, satu tabel, diagram, dan `terms.txt`.
- [proposal-single](../../examples/proposal-single/document.md): empat bab, satu tabel, daftar isi, dan `terms.txt`.
- [thesis-single](../../examples/thesis-single/document.md): lima bab, front matter lengkap, gambar, diagram, persamaan, kode, dan lampiran.

Lanjutkan ke [writing-rules.md](writing-rules.md) sebelum menulis naskah
panjang. Bila ada kegagalan, lihat [troubleshooting.md](troubleshooting.md).
