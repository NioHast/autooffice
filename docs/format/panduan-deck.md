# Panduan Deck v2

Halaman ini merangkum prinsip visual dan authoring deck v2. Ini bukan kontrak
normatif. Kontrak ada di [indeks kontrak](../contracts/README.md), panduan
menulis ada di [deck-authoring.md](../user/deck-authoring.md), dan daftar
layout/area yang mengikat ada di spec v2 (`template/spec.py`, dengan data
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml)).

Status: acuan desain aktif untuk schema `autooffice.deck/v2`.

## Daftar Isi

- [Ruang lingkup](#ruang-lingkup)
- [Kanvas dan grid](#kanvas-dan-grid)
- [Tipografi](#tipografi)
- [Layout](#layout)
- [Chart](#chart)
- [Math](#math)
- [Tabel dan media](#tabel-dan-media)
- [Code dan quote](#code-dan-quote)
- [Overflow dan aksesibilitas](#overflow-dan-aksesibilitas)
- [Copy, transkrip, dan tema](#copy-transkrip-dan-tema)
- [Batas verifikasi](#batas-verifikasi)

## Ruang lingkup

- Satu deck adalah satu `deck.yaml` schema v2. Tidak ada include, partial,
  `rows` author, `areas` author, layout `custom`, atau koordinat.
- Sembilan block author: `text`, `bullets`, `table`, `chart`, `diagram`,
  `metric`, `image`, `code`, dan `quote`.
- Target: PPTX native dan Google Slides push satu arah. Tidak ada PDF, HTML,
  DOCX dari YAML, pull, diff, apply, atau key teks.
- Author memilih layout dan mengisi area. Nilai visual berasal dari template,
  token, dan theme.

## Kanvas dan grid

Template memakai kanvas 16:9 dengan grid 12 kolom. Margin, gutter, row gap,
lebar slide, dan tinggi row berasal dari
[`tokens.yaml`](../../src/autooffice/design/data/tokens.yaml). Author tidak
menulis angka geometri.

Spec v2 mendefinisikan row berbobot dan **area** bernama. Setiap area punya
`row`, `column`, `column_span`, dan `row_span` opsional; area boleh menempati
beberapa baris atau kolom, tidak boleh bertumpuk, dan harus berada di dalam
grid. Nama area sama dengan nama slot author (`title`, `lead`, `points`,
`note`, dan seterusnya).

Generator template menghitung posisi shape dari row, area, bobot relatif, dan
token. Binder mempertahankan rect shape tersebut; ia tidak menghitung ulang
posisi dan tidak membuat shape area baru. Jangan menambah field `x`, `y`,
`width`, `height`, `row`, `column`, `span`, `areas`, atau `position` di YAML
author.

## Tipografi

- Family tampilan: Arial.
- Ukuran, bobot, tracking, dan line-height berasal dari token dan template.
- `cover` memakai ukuran judul cover; layout lain memakai ukuran judul biasa.
- Author tidak menulis ukuran font, warna, atau bobot.
- Template tidak menanam font. Liberation Sans dipakai untuk mengukur tabel;
  code memakai estimasi monospace 0,6 em per sel dan quote memakai estimasi
  0,5 em per karakter. Keduanya estimasi konservatif, bukan pengukuran font
  runtime; font tidak di-embed.

Nilai aktual ada di `tokens.yaml`; jangan menyalin daftar ukuran ke dokumen
karena akan basi.

## Layout

Schema v2 mengenal 16 layout: `cover`, `toc`, `content`, `background`, `flow`,
`kpi`, `table`, `chart`, `diagram`, `closing`, `prose`, `image-full`,
`image-split`, `chart-split`, `comparison`, dan `matrix`.

Setiap layout punya area wajib dan opsional. Nama area adalah field YAML. Area
menentukan tipe isi dan format; author tidak menulis `role` atau `type`. Daftar
lengkap area, row, span, dan sample ada di spec v2. Jangan menduplikasi tabel
itu di panduan manual.

Prinsip pemilihan:

- Gunakan `content` untuk satu pesan dengan daftar pendek.
- Gunakan `prose` untuk satu paragraf, code, atau quote, bukan daftar.
- Gunakan `background`, `flow`, `comparison`, atau `matrix` untuk struktur.
- Gunakan `chart`, `table`, `chart-split`, `image-full`, atau `image-split`
  untuk data dan media.
- Gunakan `toc` untuk peta bagian dan `closing` untuk penutup.

Tidak ada layout `section`, `bars`, `line`, `donut`, `image-grid`, atau
`custom` di v2. `code` dan `quote` bukan nama layout; keduanya block yang
ditempatkan pada area yang mendukung kind tersebut.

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
- Dolar literal ditulis `\$` pada field yang memproses math.
- Math diproses pada teks, bullet, metric, dan `point`/`step`. Math tidak
  diproses pada `code` dan `quote`: keduanya literal, sehingga `Harga $5`
  tetap `Harga $5`.
- PPTX memakai Pandoc untuk OMML; Slides memakai matplotlib untuk PNG.
- Slides memberi warning dan fallback teks polos bila render math gagal.
- Tidak ada jaminan seluruh LaTeX didukung.

## Tabel dan media

- Tabel native, header dari `columns`, tanpa merged cell.
- Maksimum 12 kolom dan 30 baris data.
- `size` opsional `s`, `m`, atau `l`; default `m`. Varian memilih ukuran teks
  sel dan tinggi baris dari token: `s` 13 pt, `m` 15 pt, `l` 17 pt.
- `emphasis_column` opsional dan menyorot satu kolom pada block tabel. Layout
  `comparison` tidak punya area tabel, jadi field ini tidak dipakai di sana.
- Kapasitas tabel: `tinggi minimum = Σ baris × tinggi varian + header`; tinggi
  aktual = `max(minimum, hasil ukur wrap)`. Token panjang tanpa spasi dihitung
  `ceil(lebar_token / lebar_kolom)`. Semua baris, termasuk header, harus muat
  di tinggi area.
- Semua overflow tabel, termasuk tabel tanpa `size` yang memakai default `m`,
  membuat build gagal dengan **DECK-FIT**; tidak ada autofit atau warning diam.
- Gambar `.png`, `.jpg`, `.jpeg`, atau `.webp`; `alt` wajib.
- Diagram `.puml` relatif dan dirender PlantUML menjadi PNG; `alt` wajib.
- Gambar dan diagram memakai contain tanpa crop dan tanpa regangan.

## Code dan quote

- `code` memakai `{kind: code, text}`. `text` wajib; tidak ada `language`
  karena label bahasa tidak dirender. Tab ditolak; indentasi memakai spasi.
- `quote` memakai `{text, source?}`. `text` wajib; `source` opsional adalah
  atribusi teks, bukan path aset.

```yaml
- id: s20
  layout: prose
  title: "Query Proyek Aktif"
  body:
    kind: code
    text: |
      SELECT nama, status
      FROM proyek;
```

- Code dan quote dirender pada shape area yang sudah ada di template. Binder
  tidak membuat card atau shape dekoratif baru.
- Code memakai wrap mati. Batas karakter per baris =
  `floor(lebar_shape / (0,6 em × size))`; karakter lebar (CJK) dihitung 2.
  Baris yang terlalu panjang atau total tinggi yang melebihi area membuat build
  gagal dengan **DECK-FIT**.
- Quote memakai wrap aktif. Kapasitas per baris =
  `floor(lebar_shape / (0,5 em × size))`; jumlah baris visual =
  `ceil(lebar_tampil / kapasitas)`, karakter lebar dihitung 2, dan baris
  `source` ikut dihitung. Bila melebihi tinggi area, build gagal dengan
  **DECK-FIT**.
- Estimasi code dan quote konservatif, bukan pengukuran font runtime; font
  tidak di-embed.
- Teks code dan quote literal: `$...$` tidak diproses dan tidak perlu
  di-escape, jadi `Harga $5` tetap `Harga $5`.
- Ukuran dan line-height berasal dari token/theme; author tidak menulis angka.

## Overflow dan aksesibilitas

- Tidak ada autofit, shrink, ellipsis, atau pemotongan teks otomatis.
- Semua tabel (semua varian), code, dan quote diperiksa kapasitasnya dan gagal
  dengan **DECK-FIT** bila melebihi area. Untuk code, batas lebar per baris
  juga diperiksa; karakter lebar dihitung 2 dan tab ditolak.
- `check` dan `--dry-run` tidak menghitung kapasitas. Keduanya memvalidasi
  schema, template, copy, transkrip, dan aset; **DECK-FIT** baru muncul saat
  build.
- Teks umum di luar ketiga block itu belum diukur; teks panjang dapat meluber.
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
- Warna chart dan overflow teks umum di luar tabel/code/quote belum
  diverifikasi visual.
- Panduan ini tidak boleh dipakai untuk mengklaim fitur yang tidak ada di
  kode atau kontrak.
