# Alur Satu Berkas

`autooffice` memakai satu berkas Markdown sebagai sumber: `document.md`.
Berkas itu memuat front matter YAML, front matter Markdown (sampul dan halaman
pendahulu), dan seluruh body. Tidak ada direktori `chapters/`, tidak ada
`manifest.yaml`, dan tidak ada perintah `build-file` terpisah. Perintah `check`
dan `build` menerima path `document.md` secara langsung.

Alur ini cocok untuk tugas, proposal, dan tesis yang ditulis sebagai satu
naskah. Setiap Heading 1 adalah satu bab; urutan bab mengikuti urutan heading
di naskah.

## Daftar isi

- [Bentuk direktori](#bentuk-direktori)
- [Front matter](#front-matter)
- [Body dan bab](#body-dan-bab)
- [Aset](#aset)
- [Perintah](#perintah)
- [Output](#output)
- [Batasan](#batasan)

## Bentuk direktori

```text
laporan/
|-- document.md
|-- references.bib
|-- terms.txt          # opsional, glosarium istilah asing
`-- gambar/
    |-- diagram.png
    `-- plantuml-<hash>.png
```

Path relatif di `document.md` dicari dari direktori berkas itu. Gambar tidak
divalidasi; `bibliography`, `csl`, dan `glossary` juga menerima path absolut.
Hindari `..` agar naskah portabel.

## Front matter

Blok YAML metadata wajib di awal berkas, diikuti front matter Markdown:

```markdown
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

::: {custom-style="CoverName"}
**Nama Mahasiswa**
:::

<!-- section-break -->

<!-- section: body -->

# Pendahuluan

Naskah dimulai di sini.
```

`report_name` wajib diisi dan dipakai sebagai nama berkas DOCX. `format`
default `undip-msi`; `heading_numbering` default `bab_roman`. Label caption dan
judul daftar wajib ditulis di `document.md` karena tidak ada nilai cadangan di
kode. `bibliography` memicu citeproc, dan `titles.bibliography` wajib diisi bila
kunci itu ada.

Bila `toc: true` atau `toc` tidak diisi, tambahkan marker
`<!-- daftar-isi -->` pada posisi daftar isi. Tanpa marker, build gagal dengan
`TOC-MARKER-MISSING`.

Sampul, lembar pengesahan, pernyataan, kata pengantar, abstrak, dan kata kunci
adalah Markdown biasa. Baris `\` memberi jarak vertikal sampul,
`<!-- section-break -->` menutup sampul, dan blok raw OpenXML berisi
`<w:br w:type="page"/>` memulai halaman baru. Bentuk lengkap ada di
[document-format.md](document-format.md#front-matter-markdown).

## Body dan bab

Setiap Heading 1 adalah satu bab. Jangan menulis nomor bab manual; nomor
ditambahkan sesuai `heading_numbering`:

- `bab_roman`: `BAB I`, `1.1.`, `1.1.1.`
- `arabic_dotted`: `1.`, `1.1.`, `1.1.1.`

Heading 2 dan Heading 3 boleh berbeda antar dokumen selama tetap bersarang dan
tidak melompati level. Body harus dimulai dengan Heading 1 sebelum Heading 2
atau 3. `check` menegakkan urutan ini dan urutan heading tidak ditentukan oleh
daftar bab tetap.

## Aset

| Aset | Aturan |
| --- | --- |
| Gambar | Letakkan di `gambar/` bila memungkinkan, rujuk dengan path relatif, dan beri alt text non-kosong; path tidak divalidasi. |
| Bibliografi | Berkas `.bib` di direktori dokumen, subdirektori, atau path absolut, dirujuk lewat `bibliography`. |
| Glosarium | `terms.txt` di samping `document.md`, satu istilah per baris dan `#` untuk komentar. |
| PlantUML | Tulis blok `{.plantuml caption="..."}`; PNG dibuat saat build dengan Java 21 dan PlantUML 1.2026.10. |

Path gambar tidak divalidasi engine; gunakan path relatif yang benar dan
pastikan berkasnya ada. Bibliografi dan CSL boleh relatif atau absolut; aset
lokal di-stage ke workspace. `check` memvalidasi bentuk front matter, caption,
dan urutan heading; keberadaan gambar dan bibliografi tidak diperiksa `check`.

## Perintah

```bash
uv run --project <repo> autooffice check document.md
uv run --project <repo> autooffice build document.md --target docx
```

DOCX memakai field native yang tidak diisi otomatis. Buka DOCX di Word, tekan
Ctrl+A lalu F9, sebelum review atau ekspor PDF. PDF diekspor manual dari Word;
lihat [pdf-export.md](pdf-export.md). Tidak ada target `pdf` atau `all`.

## Output

Untuk dokumen pengguna, output ditulis di samping `document.md`:

```text
laporan/
|-- Tugas.docx
|-- build.json
|-- Tugas.pandoc.docx   # hanya dengan --keep
`-- Tugas.build/        # hanya dengan --keep
```

`build.json` adalah manifest build berisi hash input dan output, versi Pandoc,
durasi, dan warning. Contoh di `examples/<nama>/` menulis ke
`examples/<nama>/out/`, termasuk `out/build.json`. Nama DOCX mengikuti
`report_name` yang wajib diisi. Tidak ada nama default, tidak ada
`.laporan/manifest.json`, dan tidak ada bookmark `pNNNN`.

## Batasan

- Tidak ada pemecahan bab ke berkas terpisah.
- Tidak ada perintah `new` atau `list`; salin contoh atau buat berkas sendiri.
- DOCX bukan sumber. Edit `document.md`, lalu build ulang.
- AutoOffice tidak memakai COM, `pywin32`, atau Office desktop. PDF hanya
  dibuat oleh pengguna lewat ekspor manual di Word.
