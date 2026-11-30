# Panduan Deck v2

Halaman ini merangkum prinsip visual dan authoring deck v2. Ini bukan kontrak
normatif. Kontrak ada di [indeks kontrak](../contracts/README.md), panduan
menulis ada di [deck-authoring.md](../user/deck-authoring.md), dan daftar
layout/area yang mengikat ada di
[kontrak layout](../contracts/layout-spec.md).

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
- Delapan tipe block author; daftar dan aturannya ada di
  [kontrak block](../contracts/block-spec.md).
- Target: PPTX native dan Google Slides push satu arah. Tidak ada PDF, HTML,
  DOCX dari YAML, pull, diff, apply, atau key teks.
- Author memilih layout dan mengisi area. Nilai visual berasal dari template,
  token, dan theme.

## Kanvas dan grid

Template memakai kanvas 16:9 dengan grid 12 kolom. Margin, gutter, row gap,
lebar slide, dan tinggi row berasal dari
[`tokens.yaml`](../../src/autooffice/design/data/tokens.yaml). Author tidak
menulis angka geometri.

Spec v2 mendukung row berbobot dan **area** bernama untuk layout grid, tetapi
katalog 20 layout (termasuk `cards-3`, `cards-2`, `image-split-cards`, dan
`list`) memakai frame. Semua layout
non-cover/non-closing memakai
judul `y=0,78`, tinggi `1,02`, dan konten mulai `y=1,95`; cover memakai judul
`1,28` dan closing tetap. Area grid punya `row`, `column`, `column_span`, dan
`row_span` opsional; area frame punya `x`, `y`, `width`, dan `height`. Area
tidak boleh bertumpuk dan harus berada di dalam kanvas. Nama area sama dengan
nama slot author (`kicker`, `title`, `points`, dan seterusnya).

Generator template menghitung posisi shape dari area dan token. Kicker wajib
pada setiap layout non-cover dan memakai `y=0,55`, tinggi `0,24`, 11 pt bold
accent, serta kapital; chart memakai area `unit` 10 pt muted di bawah plot. Binder mempertahankan rect shape tersebut; ia tidak menghitung
ulang posisi dan tidak membuat shape area baru. Jangan menambah field `x`, `y`,
`width`, `height`, `row`, `column`, `span`, `areas`, atau `position` di YAML
author.

## Tipografi

- Family tampilan: Arial.
- Ukuran, bobot, tracking, dan line-height berasal dari token dan template.
- `cover` dan `closing` memakai ukuran judul cover; layout lain memakai ukuran
  judul biasa.
- Author tidak menulis ukuran font, warna, atau bobot.
- Template tidak menanam font. Liberation Sans dipakai untuk mengukur tabel;
  estimasi code dan quote mengikuti
  [kontrak layout](../contracts/layout-spec.md); font tidak di-embed.

Nilai aktual ada di `tokens.yaml`; jangan menyalin daftar ukuran ke dokumen
karena akan basi.

## Layout

Schema v2 memakai katalog layout dari spec template. Daftar nama, area,
row, dan span ada di [kontrak layout](../contracts/layout-spec.md) dan spec v2.
Author hanya memilih nama layout dan mengisi area yang tersedia.

Setiap layout punya area wajib dan opsional. Nama area adalah field YAML. Area
menentukan tipe isi dan format; author tidak menulis `role` atau `type`.

Prinsip pemilihan:

- Gunakan `content` untuk satu pesan dengan daftar pendek.
- Gunakan `prose` untuk satu atau beberapa paragraf, code, atau quote. Teks
  ditulis langsung di atas background tanpa kartu; pemecahan isi menjadi
  kartu atau `list` adalah keputusan author, bukan aturan layout.
- Gunakan `background`, `flow`, `comparison`, atau `matrix` untuk struktur.
- Gunakan `cards-3` untuk tiga kartu sejajar dan `cards-2` untuk dua kartu
  lebar. Hierarki per kartu: kicker, judul, body, bullets, metrik, label
  metrik, dan sumber.
- Gunakan `image-split-cards` bila gambar perlu berdampingan dengan dua kartu
  bertumpuk; gambar contain, rata atas, dan tidak di-crop. Kartu hanya memuat
  kicker, judul, dan satu area isi: body dan bullets berbagi tempat, sehingga
  setiap kartu memilih body saja atau bullets saja. Dua-duanya ditolak
  `DECK-SCHEMA`, dan metric/label/source tidak tersedia pada layout ini.
- Gunakan `toc` untuk peta bagian bernomor; tiap kartu grup menerima 1–5 label
  dan nomor berlanjut global antargrup.
- Gunakan `list` untuk 1–7 butir bernomor penuh halaman. Nomor 12 pt accent,
  teks 14 pt ink, divider 1 px, dan baris dibagi merata dari 1,95 sampai
  6,86 inci. Layout ini menerima speaker notes seperti layout lain.
- Gunakan `chart`, `table`, `chart-split`, `image-full`, atau `image-split`
  untuk data dan media.
- Gunakan `closing` untuk penutup. Cover dan closing berlatar putih dengan bar
  accent kiri; semua layout lain berlatar `background`.
- Nomor slide muncul di semua layout kecuali cover dan tidak menggeser area
  konten; nomor slide berada di 7,14–7,36. Catatan adalah speaker notes, bukan
  bar di kanvas.
- Header dan border tabel memakai accent theme; kolom pertama body bold.
  Emphasis memakai `accent_soft` theme.

Tidak ada layout `section`, `bars`, `line`, `donut`, `image-grid`, atau
`custom` di v2. `code` dan `quote` bukan nama layout; keduanya block yang
ditempatkan pada area yang mendukung kind tersebut.

## Chart

Chart memakai area yang disediakan layout chart; daftar area ada di
[kontrak chart](../contracts/chart-contract.md).
Kind yang sah: `bar`, `line`, `donut`. `bar` punya orientasi vertikal dan
horizontal. Empat tampilan demo adalah bar vertikal, bar horizontal, line, dan
donut.

- `bar`/`line`: 1 sampai 4 seri, minimal 2 kategori.
- `donut`: batas seri dan kategori mengikuti
  [kontrak chart](../contracts/chart-contract.md).
- `alt` wajib dan harus menjelaskan isi.
- `legend` opsional; bila kosong, dihasilkan dari nama seri atau kategori.
- `unit` tampil sebagai teks 10 pt muted di bawah plot, bukan judul sumbu.

Chart PPTX native dan chart Slides linked Sheets, bukan gambar. Warna mengikuti
color scheme theme; binder tidak menetapkan warna per seri.

## Math

Math adalah isi teks, bukan block:

- `$...$` inline dan `$$...$$` display.
- Dolar literal ditulis `\$` pada field yang memproses math.
- Field yang memproses math mengikuti
  [skema deck](../contracts/deck-schema.md#teks-dan-math). Math tidak
  diproses pada `code`, `quote`, dan field kartu `cards`: semuanya literal,
  sehingga `Harga $5` tetap `Harga $5`.
- PPTX memakai Pandoc untuk OMML; Slides memakai matplotlib untuk PNG.
- Slides memberi warning dan fallback teks polos bila render math gagal.
- Tidak ada jaminan seluruh LaTeX didukung.

## Tabel dan media

- Tabel native, header dari `columns`, tanpa merged cell. Header memakai
  teks accent bold 14 pt dengan border bawah accent; kolom pertama body selalu
  bold. Tabel duduk langsung di background tanpa kartu.
- Maksimum 12 kolom dan 30 baris data.
- `size` opsional `s`, `m`, atau `l`; default `m`. Varian memilih ukuran teks
  sel dan tinggi baris dari token: `s` 11 pt, `m` 13 pt, `l` 15 pt.
- `emphasis_column` opsional dan menyorot satu kolom pada block tabel. Layout
  `comparison` tidak menyediakan area tabel; field ini tidak berlaku di sana.
- Kapasitas tabel mengikuti
  [kontrak layout](../contracts/layout-spec.md#kapasitas-dan-deck-fit); detail
  rumus ada di sana.
- Tabel tanpa `size` (default `m`) tetap diperiksa; overflow apa pun gagal
  dengan **DECK-FIT**, tanpa autofit atau warning diam.
- Gambar `.png`, `.jpg`, atau `.jpeg`; `alt` wajib.
- Diagram memakai block `image` dengan PNG/JPEG relatif dari `figures/out/`;
  `alt` wajib. `kind: diagram` dan source `.puml` ditolak `DECK-SCHEMA`.
- Gambar memakai contain tanpa crop dan tanpa regangan.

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

- Code dan quote memakai shape area dari template; binder tidak membuat card
  atau shape dekoratif baru.
- Code memakai wrap mati. Batas karakter per baris dan total tinggi mengikuti
  [kontrak layout](../contracts/layout-spec.md#kapasitas-dan-deck-fit). Baris
  yang terlalu panjang atau total tinggi yang melebihi area membuat build gagal
  dengan **DECK-FIT**.
- Quote memakai wrap aktif. Kapasitas per baris, karakter lebar, dan baris
  `source` mengikuti
  [kontrak layout](../contracts/layout-spec.md#kapasitas-dan-deck-fit). Bila
  melebihi tinggi area, build gagal dengan **DECK-FIT**.
- Estimasi kapasitas mengikuti kontrak layout; font tidak di-embed.
- Teks code dan quote literal: `$...$` tidak diproses dan tidak perlu
  di-escape, jadi `Harga $5` tetap `Harga $5`.
- Ukuran dan line-height berasal dari token/theme; author tidak menulis angka.

## Overflow dan aksesibilitas

- Tidak ada autofit, shrink, ellipsis, atau pemotongan teks otomatis.
- Semua tabel (semua varian), code, quote, title, body, dan bullets kartu
  diperiksa kapasitasnya dan gagal dengan **DECK-FIT** bila melebihi area.
  Judul kartu wajib muat satu baris. Untuk code, batas lebar per baris juga
  diperiksa; karakter lebar dihitung 2 dan tab ditolak. Body dan bullets kartu
  memakai line spacing absolut agar estimasi binder sama dengan render.
- `check` dan `--dry-run` tidak menghitung kapasitas. Keduanya memvalidasi
  schema, template, copy, transkrip, dan aset; **DECK-FIT** baru muncul saat
  build.
- Teks umum di luar tabel, code, quote, title, body, dan bullets kartu belum
  diukur; teks panjang dapat meluber.
- `alt` chart, image, dan diagram wajib.
- Status metric selalu punya label, tidak hanya warna.
- Kontras teks dan chart mengikuti token dan test kontras.

## Copy, transkrip, dan tema

- `copy.yaml` hanya mendukung `banned_phrases`, `dash`, dan
  `sentence_length`. Nama rule lain ditolak saat load; daftar dan kode error ada
  di [kontrak copy](../contracts/copy.md).
- `transcripts.md` opsional; bila ada, setiap slide punya satu bagian.
- Hanya ada theme `indigo` dan `hitam`, keduanya light.
- Theme hanya mengganti warna; geometri dan tipografi tetap.
- Template dihasilkan dari spec/token dan tidak boleh diedit manual.

## Batas verifikasi

- Google Slides live belum diverifikasi di gate repo; test memakai fake client.
- Buka PowerPoint manual dan pixel diff bukan gate otomatis.
- Warna chart dan overflow teks umum di luar tabel/code/quote/title/body/bullets
  kartu belum diverifikasi visual.
- Panduan ini tidak boleh dipakai untuk mengklaim fitur yang tidak ada di
  kode atau kontrak.
