# Panduan Deck v2

Halaman ini merangkum prinsip visual dan authoring deck v2. Ini bukan kontrak
normatif. Kontrak ada di [indeks kontrak](../contracts/README.md), panduan
menulis ada di [deck-authoring.md](../user/deck-authoring.md), dan daftar
layout/slot yang mengikat ada di
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml).

Status: acuan desain aktif untuk schema `autooffice.deck/v2`.

## Ruang lingkup

- Satu deck adalah satu `deck.yaml` schema v2. Tidak ada include, partial,
  `rows` author, layout `custom`, atau koordinat.
- Tujuh block author: `text`, `bullets`, `table`, `chart`, `diagram`,
  `metric`, dan `image`.
- Target: PPTX native dan Google Slides push satu arah. Tidak ada PDF, HTML,
  DOCX dari YAML, pull, diff, apply, atau key teks.
- Author memilih layout dan mengisi slot. Nilai visual berasal dari template,
  token, dan theme.

## Kanvas dan grid

Template memakai kanvas 16:9 dengan grid 12 kolom. Margin, gutter, row gap,
lebar slide, dan tinggi row berasal dari
[`tokens.yaml`](../../src/autooffice/design/data/tokens.yaml). Author tidak
menulis angka geometri.

Generator template menghitung posisi shape dari urutan row, bobot relatif, dan
span slot. Binder mempertahankan rect shape tersebut; ia tidak menghitung ulang
posisi. Jangan menambah field `x`, `y`, `width`, `height`, `span`, atau
`position` di YAML.

## Tipografi

- Family tampilan: Arial.
- Ukuran, bobot, tracking, dan line-height berasal dari token dan template.
- `cover` memakai ukuran judul cover; layout lain memakai ukuran judul biasa.
- Author tidak menulis ukuran font, warna, atau bobot.
- Template tidak menanam font. Liberation Sans hanya dipakai untuk mengukur
  tabel.

Nilai aktual ada di `tokens.yaml`; jangan menyalin daftar ukuran ke dokumen
karena akan basi.

## Layout

Schema v2 mengenal 16 layout: `cover`, `toc`, `content`, `background`, `flow`,
`kpi`, `table`, `chart`, `diagram`, `closing`, `prose`, `image-full`,
`image-split`, `chart-split`, `comparison`, dan `matrix`.

Setiap layout punya slot wajib dan opsional. Nama slot adalah field YAML. Slot
menentukan tipe isi dan format; author tidak menulis `role` atau `type`. Daftar
lengkap slot, row, span, dan sample ada di `template-spec.yaml`. Jangan
menduplikasi tabel itu di panduan manual.

Prinsip pemilihan:

- Gunakan `content` untuk satu pesan dengan daftar pendek.
- Gunakan `prose` untuk satu paragraf, bukan daftar.
- Gunakan `background`, `flow`, `comparison`, atau `matrix` untuk struktur.
- Gunakan `chart`, `table`, `chart-split`, `image-full`, atau `image-split`
  untuk data dan media.
- Gunakan `toc` untuk peta bagian dan `closing` untuk penutup.

Tidak ada layout `section`, `bars`, `line`, `donut`, `image-grid`, `code`,
`quote`, atau `custom` di v2.

## Chart

Chart hanya ada di slot `chart1` pada layout `chart` atau `chart-split`.
Kind yang sah: `bar`, `line`, `donut`. `bar` punya orientasi vertikal dan
horizontal. Empat tampilan demo adalah bar vertikal, bar horizontal, line, dan
donut.

- `bar`/`line`: 1 sampai 4 seri, minimal 2 kategori.
- `donut`: tepat 1 seri dan 2 sampai 4 kategori.
- `alt` wajib dan harus menjelaskan isi.
- `legend` opsional berupa teks manual; tidak dihitung otomatis.
- `unit` menjadi judul sumbu nilai untuk `bar`/`line`.

Chart PPTX native dan chart Slides linked Sheets, bukan gambar. Warna mengikuti
color scheme theme; binder tidak menetapkan warna per seri.

## Math

Math adalah isi teks, bukan block:

- `$...$` inline dan `$$...$$` display.
- Dolar literal ditulis `\$`.
- Math diproses pada teks, bullet, metric, dan `point`/`step`.
- PPTX memakai Pandoc untuk OMML; Slides memakai matplotlib untuk PNG.
- Slides memberi warning dan fallback teks polos bila render math gagal.
- Tidak ada jaminan seluruh LaTeX didukung.

## Tabel dan media

- Tabel native, header dari `columns`, tanpa merged cell.
- Maksimum 12 kolom dan 30 baris data.
- `emphasis_column` opsional dan menyorot satu kolom.
- Tabel yang melebihi tinggi placeholder menghasilkan warning, bukan
  pemotongan otomatis.
- Gambar `.png`, `.jpg`, `.jpeg`, atau `.webp`; `alt` wajib.
- Diagram `.puml` relatif dan dirender PlantUML menjadi PNG; `alt` wajib.
- Gambar dan diagram memakai contain tanpa crop dan tanpa regangan.

## Overflow dan aksesibilitas

- Tidak ada autofit, shrink, ellipsis, atau pemotongan teks otomatis.
- Hanya tinggi tabel yang diukur; teks panjang dapat meluber.
- `alt` chart, image, dan diagram wajib.
- Status metric selalu punya label, tidak hanya warna.
- Kontras teks dan chart mengikuti token dan test kontras.

## Copy, transkrip, dan tema

- `copy.yaml` hanya mendukung `banned_phrases`, `dash`, dan
  `sentence_length`. Nama rule lama lain ditolak saat load dengan
  `DECK-COPY-UNSUPPORTED-RULE`.
- `transcripts.md` opsional; bila ada, setiap slide punya satu bagian.
- Hanya ada theme `indigo` dan `hitam`, keduanya light.
- Theme hanya mengganti warna; geometri dan tipografi tetap.
- Template dihasilkan dari spec/token dan tidak boleh diedit manual.

## Batas verifikasi

- Google Slides live belum diverifikasi di gate repo; test memakai fake client.
- Buka PowerPoint manual dan pixel diff bukan gate otomatis.
- Warna chart dan overflow teks belum diverifikasi visual.
- Panduan ini tidak boleh dipakai untuk mengklaim fitur yang tidak ada di
  kode atau kontrak.
