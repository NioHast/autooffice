# Format Dokumen

Sumber naskah adalah satu `document.md` berisi blok YAML metadata dan body
Markdown. Sampul, lembar pengesahan, pernyataan, kata pengantar, abstrak, dan
kata kunci ditulis langsung sebagai Markdown; tidak ada template Python yang
dirender saat build. Aturan visual tetap dibaca dari
`src/autooffice/docx/data/`.

## Daftar isi

- [Front matter](#front-matter)
- [Front matter Markdown](#front-matter-markdown)
- [Peran section](#peran-section)
- [Konfigurasi caption](#konfigurasi-caption)
- [Konfigurasi judul daftar](#konfigurasi-judul-daftar)
- [Heading](#heading)
- [Penomoran heading](#penomoran-heading)
- [Caption tabel](#caption-tabel)
- [Tabel transparan dan tabel tanpa caption](#tabel-transparan-dan-tabel-tanpa-caption)
- [Caption gambar](#caption-gambar)
- [PlantUML](#plantuml)
- [Blok kode](#blok-kode)
- [Daftar](#daftar)
- [Persamaan](#persamaan)
- [Sitasi dan daftar pustaka](#sitasi-dan-daftar-pustaka)
- [Lampiran](#lampiran)
- [Aturan singkat](#aturan-singkat)

## Front matter

Front matter wajib berada di baris pertama, dibuka dan ditutup `---`. Isinya
harus pemetaan YAML. Duplikat kunci, alias, anchor, dan tag kustom ditolak.

```yaml
---
title: "Analisis Pipeline Markdown untuk Laporan Tugas"
subtitle: "Laporan Dokumentasi Pipeline"
author:
  - name: "Nama Mahasiswa 1"
    nim: "30000000000001"
  - name: "Nama Mahasiswa 2"
    nim: "30000000000002"
lecturer: "Dr. Nama Dosen Pengampu, M.Kom."
lecturer_label: "Dosen Pengampu:"
course: "Penulisan Laporan Akademik"
institution: "Universitas Diponegoro"
faculty: "Program Studi Magister Sistem Informasi"
year: "2026"
date: "Agustus 2026"
lang: "id-ID"
structure: assignment
format: undip-msi
heading_numbering: bab_roman
bibliography: references.bib
report_name: "Tugas"
captions:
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
---
```

### Kunci wajib

| Kunci | Tipe | Keterangan |
| --- | --- | --- |
| `title` | teks | Tidak kosong. |
| `author` | teks, mapping, atau daftar | Minimal satu; setiap entri punya `name`. |
| `report_name` | teks | Tidak kosong; nama berkas output tanpa ekstensi. |
| `structure` | ID | `assignment`, `proposal`, `proposal-bab`, atau `thesis`. |
| `format` | ID | Saat ini hanya `undip-msi`. |

### Kunci opsional

| Kunci | Tipe | Default | Keterangan |
| --- | --- | --- | --- |
| `nim` | teks | - | Hanya untuk satu author dan tidak boleh bertentangan dengan `author[].nim`. |
| `subtitle` | teks | - | Metadata opsional; tulis subjudul sampul di Markdown. |
| `lecturer` | teks | - | Metadata opsional; tulis dosen di Markdown. |
| `lecturer_label` | teks | `Dosen Pengampu:` | Metadata opsional. |
| `course` | teks | - | Metadata opsional; tulis mata kuliah di Markdown. |
| `institution` | teks | - | Metadata opsional; tulis institusi di Markdown. |
| `faculty` | teks | - | Metadata opsional; tulis program studi di Markdown. |
| `year` | teks | - | Metadata opsional; tulis tahun di Markdown. |
| `date` | teks | - | Metadata opsional; tulis bulan/tanggal di Markdown. |
| `lang` | BCP-47 | `id-ID` | Locale sitasi. |
| `bibliography` | path relatif | `references.bib` | Harus berekstensi `.bib` dan ada. |
| `captions` | boolean atau mapping | - | Label caption wajib diisi; lihat [Konfigurasi caption](#konfigurasi-caption). |
| `toc` | boolean | `true` | `true` mewajibkan marker `<!-- daftar-isi -->`; `false` melarang marker itu. |
| `heading_numbering` | enum | `bab_roman` | `bab_roman` atau `arabic_dotted`; lihat [Penomoran heading](#penomoran-heading). |
| `titles` | mapping | - | Judul daftar wajib diisi; lihat [Konfigurasi judul daftar](#konfigurasi-judul-daftar). |
| `preface` | Markdown | - | Metadata opsional; tidak lagi dirender. Tulis kata pengantar di Markdown. |
| `abstract_id` | Markdown | - | Metadata opsional; tidak lagi dirender. |
| `abstract_en` | Markdown | - | Metadata opsional; tidak lagi dirender. |
| `keywords` | daftar atau teks | - | Hanya boleh jika `abstract_id` ada. |
| `keywords_en` | daftar atau teks | - | Hanya boleh jika `abstract_en` ada. |

`report_name` wajib dan tidak memiliki nilai default. Nilai kosong atau hanya
whitespace ditolak dengan `CFG-REQUIRED`. DOCX memakai stem ini sebagai nama
berkas; PDF manual memakai nama yang dipilih pengguna saat ekspor. Tidak ada
flag CLI `--report-name`, jadi ubah nilainya di front matter.

`author` menerima tiga bentuk:

```yaml
author: "Nama Tunggal"
```

```yaml
author:
  name: "Nama Tunggal"
  nim: "30000000000001"
```

```yaml
author:
  - name: "Nama 1"
    nim: "30000000000001"
  - name: "Nama 2"
    nim: "30000000000002"
```

Jangan menambahkan `daftar_gambar`, `daftar_tabel`, `preset`, `margin_preset`,
`approval`, `statement`, `references`, `csl`, `reference-doc`, `template`, atau
`cover` ke front matter. Kunci itu sudah dihapus dan menghasilkan error
migrasi. Kunci `toc` di front matter dibaca oleh pipeline DOCX dengan default
`true`; nilai itu harus konsisten dengan marker `<!-- daftar-isi -->` di body.

## Front matter Markdown

Tulis seluruh tampilan front matter setelah blok YAML dan sebelum Heading 1
bab pertama. Heading front matter wajib memakai `{-}` agar tidak mendapat
nomor bab. Stage `front_matter` hanya mengganti marker dan menyiapkan heading
body; tidak ada render sampul dari metadata. Karena sampul kini berupa teks
Markdown, judul dan identitas di sampul harus diselaraskan manual dengan blok
YAML.

````markdown
::: {custom-style="CoverTitle"}
JUDUL LAPORAN\
SUBJUDUL LAPORAN
:::

::: {custom-style="CoverLecturer"}
Dosen Pembimbing: **Dr. Nama Dosen, M.Kom.**
:::

\

::: {custom-style="CoverImage"}
![](logo.jpg){width=4.88cm}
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

# LEMBAR PENGESAHAN {-}

**Judul:** Judul Laporan

**Penulis:** Nama Mahasiswa
**NIM:** 30000000000000
**Institusi:** Universitas Diponegoro

November 2026

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# KATA PENGANTAR {-}

Ucapan terima kasih.

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

# ABSTRAK {-}

::: {custom-style="AbstractBody"}
Isi abstrak Indonesia.
:::

::: {custom-style="AbstractKeywords"}
**Kata Kunci:** [Markdown, Pandoc]{custom-style="AbstractKeywordText"}
:::
````

Aturan penting:

- Baris `\` memberi jarak vertikal sampul; jangan memakai paragraf kosong.
- `<!-- section-break -->` menutup sampul dan membuat section baru dengan
  geometri dari `format.yaml`. Letakkan pada baris sendiri.
- Blok raw OpenXML berisi `<w:br w:type="page"/>` memulai halaman baru.
- Logo sampul ditulis `![](logo.jpg){width=...cm}`. Path dicari di direktori
  dokumen lalu di direktori format; alt text boleh kosong.
- Abstrak Inggris memakai `::: {custom-style="AbstractBodyEn" lang="en-US"}`.
- Tabel tata letak pada lembar pengesahan tidak memerlukan caption karena
  validasi caption hanya berlaku pada body.

## Peran section

Marker peran menandai awal rentang section. Marker berupa komentar HTML, tidak
terlihat di DOCX, dan hanya dikenali di luar blok kode, di antara blok
Markdown.

```markdown
<!-- section: cover -->
<!-- section: front -->
<!-- section: body -->
<!-- section: back -->
```

- `cover` membuka sampul. Letakkan setelah front matter dan sebelum blok
  sampul pertama. Sampul tetap memerlukan `<!-- section-break -->` sebelum
  Heading 1 pertama.
- `front` membuka front matter (lembar pengesahan, pernyataan, kata pengantar,
  abstrak, daftar). Letakkan sebelum Heading 1 front matter pertama.
- `body` membuka bab isi. Letakkan sebelum Heading 1 bab pertama.
- `back` membuka lampiran dan daftar pustaka. Letakkan sebelum `# Lampiran`,
  atau di akhir body bila daftar pustaka dibentuk `--citeproc`.

Marker berlaku sampai marker peran berikutnya, sehingga satu marker cukup
untuk beberapa Heading 1. Urutan yang sah adalah `cover`, `front`, `body`,
`back`; setiap peran muncul paling banyak sekali sebagai marker. Dokumen yang
seluruhnya berperan `body` tidak perlu marker.

Contoh penempatan:

```markdown
<!-- section: cover -->

::: {custom-style="CoverTitle"}
JUDUL LAPORAN
:::

<!-- section-break -->

<!-- section: front -->

# ABSTRAK {-}

<!-- section: body -->

# Pendahuluan

<!-- section: back -->

# Lampiran
```

## Heading

- `#` adalah Heading 1 dan menandai satu bab.
- `##` adalah Heading 2 dan `###` adalah Heading 3.
- Heading 1 harus sama dengan urutan `body` pada struktur, tanpa nomor.
- Jangan menulis `# BAB I` atau `# 1. Pendahuluan`; pipeline menambahkan nomor.
- Heading 2 dan Heading 3 tidak boleh melompati level.
- Atribut `{.unnumbered}` atau `{-}` wajib dipakai pada heading front matter
  (`# LEMBAR PENGESAHAN {-}`) dan `# Lampiran`/`# Lampiran N ...`. Pada body
  bernomor, atribut itu tidak boleh dipakai karena heading harus mengikuti
  `structure.body`.

```markdown
# Pendahuluan

## Latar Belakang

## Rumusan Masalah
```

## Penomoran heading

Format nomor Heading 1 sampai Heading 3 dipilih eksplisit di front matter.
Kunci ini tidak lagi diturunkan dari `structure`.

```yaml
heading_numbering: bab_roman
```

| Nilai | Heading 1 | Heading 2 | Heading 3 |
| --- | --- | --- | --- |
| `bab_roman` (default) | `BAB I` | `1.1.` | `1.1.1.` |
| `arabic_dotted` | `1.` | `1.1.` | `1.1.1.` |

- Nilai tidak membedakan huruf besar-kecil, sehingga `BAB_ROMAN` juga diterima.
- Nilai lain ditolak dengan `CONFIG-TYPE` beserta daftar nilai yang didukung.
- Tesis memakai `bab_roman`; proposal dan tugas memakai `arabic_dotted`.
- Label `BAB` pada `bab_roman` berada di baris pertama dan judul bab di baris
  kedua. Pada `arabic_dotted`, nomor dan judul berada pada baris yang sama.

## Konfigurasi caption

Label caption wajib ditulis di front matter `document.md`. Pipeline tidak
memakai label bawaan, label dari `reference.docx`, atau label dari format.

```yaml
captions:
  enabled: true
  table:
    label: "Tabel"
  figure:
    label: "Gambar"
  separator: " "
```

- `enabled: false` mematikan caption otomatis; `table.label` dan `figure.label`
  tidak wajib.
- `enabled: true` atau map tanpa `enabled` mewajibkan `table.label` dan
  `figure.label`. Kunci yang hilang menggagalkan build dengan `CAPTION-CONFIG`
  beserta daftar kunci yang hilang.
- `separator` opsional dan default satu spasi.
- Bentuk lama `captions: true` atau `captions: false` tetap diterima. `true`
  tetap mewajibkan label, sedangkan `false` mematikan caption.
- Kunci asing ditolak dengan `CONFIG-UNKNOWN-KEY`; tipe nilai yang salah
  ditolak dengan `CONFIG-TYPE`.

## Konfigurasi judul daftar

Judul daftar yang tampil di dokumen juga wajib berasal dari `document.md`.

```yaml
titles:
  toc: "DAFTAR ISI"
  tables: "DAFTAR TABEL"
  figures: "DAFTAR GAMBAR"
  equations: "DAFTAR PERSAMAAN"
  appendices: "DAFTAR LAMPIRAN"
  bibliography: "DAFTAR PUSTAKA"
```

- `titles.toc` wajib selama daftar isi aktif (`toc` tidak diisi `false`).
- `titles.tables`, `titles.figures`, `titles.equations`, dan
  `titles.appendices` wajib bila marker daftar terkait ada di body.
- `titles.bibliography` wajib bila front matter memuat `bibliography` atau
  `csl`. Nilainya dikirim ke Pandoc sebagai `reference-section-title`, jadi
  judul daftar pustaka selalu berasal dari `document.md`.
- Nilai kosong atau bukan teks ditolak; kunci asing ditolak dengan
  `CONFIG-UNKNOWN-KEY`.
- Tidak ada judul cadangan di kode.

## Daftar isi dokumen

Status daftar isi ditentukan kunci `toc` dan posisinya ditentukan marker
`<!-- daftar-isi -->`. Keduanya harus konsisten; filter tidak menyisipkan
daftar isi di posisi lain.

| `toc` | Marker | Hasil |
| --- | --- | --- |
| `true` atau tidak diisi | ada | Judul `TOCHeading` dan satu field `TOC` ditulis pada marker pertama; marker berikutnya dibuang. |
| `true` atau tidak diisi | tidak ada | Build gagal dengan `TOC-MARKER-MISSING`. |
| `false` | ada | Build gagal dengan `TOC-MARKER-UNEXPECTED`. |
| `false` | tidak ada | Tidak ada daftar isi. |

- Tulis satu marker pada posisi daftar isi, biasanya di akhir front matter
  sebelum bab body pertama.
- `titles.toc` wajib saat `toc` aktif; judul tidak punya nilai cadangan.
- Dokumen yang sudah memuat field `TOC` tidak menerima field kedua; perilaku
  ini menjaga transformasi tetap idempoten.
- Word memperbarui field `TOC` saat dokumen dibuka atau dicetak; engine tidak
  menulis cache hasil.

## Caption tabel

Setiap tabel data wajib memiliki caption berupa baris `: Judul tabel` sebelum
atau sesudah tabel. Pipeline memindahkan caption tabel ke atas tabel. Caption
boleh mengandung `|`; baris `: x | 1` yang menempel langsung pada tabel
dianggap baris data, sehingga caption bawah yang mengandung `|` harus
dipisahkan baris kosong dari tabel. Pengecualian: tabel transparan dan tabel
tanpa caption memakai marker pada bagian berikut.

```markdown
: Peran berkas dalam struktur assignment

| Urutan | Berkas | Peran |
| --- | --- | --- |
| 1 | `document.md` | Naskah |
| 2 | `references.bib` | Bibliografi |
```

Jangan menulis nomor tabel manual. Nomor `Tabel bab.n` dibuat dari Heading 1
dan urutan tabel. Border tabel data mengikuti `tables.style` format; format
`undip-msi` memakai kotak penuh (`grid`).

## Tabel transparan dan tabel tanpa caption

Tabel transparan dipakai untuk tata letak, bukan data, sehingga tidak perlu
caption dan selalu tanpa border. Tabel tanpa caption tetap memakai border gaya
data (`grid` pada format `undip-msi`) dan dipakai untuk DAFTAR SINGKATAN.
Tulis marker pada baris sendiri tepat di atas tabel; baris kosong di antaranya
boleh.

```markdown
<!-- tabel-transparan -->

| Kiri | Kanan |
| --- | --- |
| Nama | Nama Mahasiswa |
```

```markdown
<!-- tabel-tanpa-caption -->

| Singkatan | Kepanjangan |
| --- | --- |
| API | Application Programming Interface |
```

Hanya marker Indonesia berikut yang dikenali:

| Marker | Fungsi |
| --- | --- |
| `<!-- daftar-isi -->` | Posisi daftar isi; wajib saat `toc` aktif dan terlarang saat `toc: false`. |
| `<!-- daftar-tabel -->` | Posisi daftar tabel. |
| `<!-- daftar-gambar -->` | Posisi daftar gambar. |
| `<!-- daftar-persamaan -->` | Posisi daftar persamaan. |
| `<!-- daftar-lampiran -->` | Posisi daftar lampiran. |
| `<!-- tabel-transparan -->` | Tabel tata letak tanpa caption dan tanpa border. |
| `<!-- tabel-tanpa-caption -->` | Tabel tanpa caption dengan border gaya data. |

Nama marker case-insensitive dan spasi di tepi diabaikan. Marker di luar daftar
resmi diabaikan seperti komentar HTML biasa; marker di dalam blok kode tidak
diproses.

Daftar singkatan ditulis sebagai tabel dua kolom bertanda
`tabel-tanpa-caption`; border tetap mengikuti gaya data. Daftar lampiran
memakai field Word native. Cukup beri marker posisi dan heading
`# Lampiran N ...`; pipeline menambahkan field `TC` tersembunyi pada setiap
heading dan field `TOC \f "Lampiran"` untuk daftar. Jangan menulis `PAGEREF`
atau daftar paragraf manual.

```markdown
<!-- daftar-lampiran -->

# Lampiran 1 Data Dictionary
```

## Caption gambar

Alt text gambar menjadi caption. Alt text wajib non-kosong dan caption
ditempatkan di bawah gambar.

```markdown
![Diagram alur build](gambar/diagram.png)
```

Aturan gambar:

- letakkan gambar di `gambar/` relatif terhadap `document.md`;
- gunakan pemisah `/`, bukan `\`;
- path absolut, `..`, URL, dan data URI ditolak;
- berkas harus ada saat `check`;
- lebar gambar dibatasi 14 cm secara otomatis;
- jangan menulis nomor gambar manual.

## PlantUML

Diagram PlantUML ditulis sebagai code fence dengan `caption` wajib. Stage
`plantuml` menggantinya menjadi PNG sebelum Pandoc berjalan.

````markdown
```{.plantuml caption="Diagram pipeline"}
@startuml
start
:document.md;
:DOCX;
stop
@enduml
```
````

Gambar hasil render ditulis ke `gambar/plantuml-<hash>.png`. Rincian ada di
[plantuml.md](plantuml.md).

## Blok kode

Blok kode berpagar menjadi tabel 1x1 dengan border penuh dan selalu tampil
monokrom; tag bahasa tidak mengaktifkan warna. Gunakan bahasa pemrograman pada
pembuka fence bila perlu.

````markdown
```python
print("contoh")
```
````

Jangan memakai tabel Markdown untuk kode. Stage `code` mengenali blok kode dari
style Pandoc.

## Daftar

Daftar berurut dan tidak berurut memakai sintaks Markdown biasa. Pipeline
menyeragamkan indentasi dan tab stop, tetapi tidak mengubah format angka yang
dipilih Pandoc. Jangan menulis nomor daftar manual di dalam teks paragraf.

```markdown
1. Langkah pertama.
2. Langkah kedua.

- Butir pertama.
- Butir kedua.
```

## Persamaan

Persamaan display ditulis dengan LaTeX. Pandoc mengubahnya menjadi OMML, lalu
stage `equations` memberi nomor `(bab.n)`.

```markdown
$$
P = \frac{N_{\text{sama}}}{N_{\text{total}}} \times 100\%
$$
```

Jangan menulis nomor persamaan manual.

## Sitasi dan daftar pustaka

Sitasi memakai kunci BibTeX dari `references.bib`:

```markdown
Satu sumber [@pandoc2024]. Beberapa sumber [@pandoc2024; @knuth1984].
```

- Daftar pustaka dibentuk otomatis oleh `--citeproc`.
- Jangan menulis daftar pustaka manual.
- Jangan mengarang penulis, tahun, jurnal, atau DOI.
- Bila sumber belum tersedia, tulis `TODO-SITASI: <klaim>` lalu lengkapi
  `references.bib`.
- Gaya sitasi mengikuti `citation.csl` pada format `undip-msi`.

## Lampiran

Struktur `thesis` memiliki lampiran. Tulis `# Lampiran` atau beberapa Heading 1
`# Lampiran N ...` setelah bab terakhir. Setiap heading bernomor menjadi entri
DAFTAR LAMPIRAN melalui field `TC`; pipeline menulis field
`TOC \f "Lampiran"`. Struktur `assignment` dan `proposal` tidak memiliki
lampiran; Heading 1 `# Lampiran` ditolak.

```markdown
# Lampiran 1 Data Dictionary

Isi lampiran pertama.

# Lampiran 2 Kuesioner

Isi lampiran kedua.
```

## Aturan singkat

- Tabel data tanpa caption dan gambar tanpa alt text menggagalkan `check`;
  tabel transparan dan tabel tanpa caption yang ber-marker dikecualikan.
- Jangan menulis nomor bab, tabel, gambar, atau persamaan.
- Jangan menyisipkan field Word manual.
- Jangan memakai em dash.
- Gunakan path relatif dan nama berkas yang stabil.
