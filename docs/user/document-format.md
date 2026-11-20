# Format Dokumen

Sumber naskah adalah satu `document.md` berisi blok YAML front matter dan body
Markdown. Sampul, lembar pengesahan, pernyataan, kata pengantar, abstrak, dan
kata kunci ditulis langsung sebagai Markdown; tidak ada template yang dirender
saat build. Aturan visual berasal dari `reference.docx` format `undip-msi`.

## Daftar isi

- [Front matter](#front-matter)
- [Front matter Markdown](#front-matter-markdown)
- [Peran section](#peran-section)
- [Heading](#heading)
- [Penomoran heading](#penomoran-heading)
- [Konfigurasi caption](#konfigurasi-caption)
- [Konfigurasi judul daftar](#konfigurasi-judul-daftar)
- [Daftar isi dokumen](#daftar-isi-dokumen)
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
harus pemetaan YAML. Duplikat kunci ditolak, begitu pula tag kustom yang tidak
dikenal (`CONFIG-YAML`). Alias, anchor, dan merge key diterima. Kunci yang
tidak dikenal juga ditolak dengan `CONFIG-UNKNOWN-KEY`.

```yaml
---
title: "Analisis Pipeline Markdown untuk Laporan Tugas"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "Tugas"
format: undip-msi
heading_numbering: arabic_dotted
toc: true
captions:
  enabled: true
  table:
    label: "Tabel"
  figure:
    label: "Gambar"
  separator: " "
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
```

### Kunci wajib dan opsional

<!-- generated: config-keys -->
| Kunci | Subkunci atau nilai | Default |
| --- | --- | --- |
| `captions` | `enabled`, `figure.label`, `separator`, `table.label` | `enabled: true`, `separator: " "` |
| `glossary` | teks | `terms.txt` |
| `heading_numbering` | `bab_roman`, `arabic_dotted` | `bab_roman` |
| `titles` | `appendices`, `bibliography`, `equations`, `figures`, `tables`, `toc` | - |
| `toc` | boolean | `true` |
| `abstract_en` | teks | - |
| `abstract_id` | teks | - |
| `author` | teks | - |
| `bibliography` | teks | `references.bib` |
| `course` | teks | - |
| `csl` | teks | `citation.csl` |
| `date` | teks | - |
| `faculty` | teks | - |
| `format` | teks | `undip-msi` |
| `institution` | teks | - |
| `keywords` | teks | - |
| `keywords_en` | teks | - |
| `lang` | teks | - |
| `lecturer` | teks | - |
| `lecturer_label` | teks | - |
| `nim` | teks | - |
| `preface` | teks | - |
| `report_name` | teks | - |
| `structure` | teks | - |
| `subtitle` | teks | - |
| `title` | teks | - |
| `year` | teks | - |
<!-- /generated -->

Tanda `-` berarti kunci tidak memiliki nilai default dan hanya dipakai bila
diisi eksplisit.

`captions` wajib memuat `table.label` dan `figure.label` selama caption aktif;
`titles` wajib untuk daftar yang aktif dan untuk daftar pustaka. Kunci perilaku
lain bersifat opsional. `format` memilih ID format (bawaan `undip-msi`) yang
menyediakan `reference.docx`, aset, dan CSL. `bibliography` menunjuk berkas
`.bib` dan memicu `--citeproc`; bila tidak diisi, pipeline memakai
`references.bib` bila berkas itu ada. `csl` menimpa `citation.csl` dari format.
`glossary` menerima path relatif terhadap `document.md`; bila tidak diisi,
pipeline memakai `terms.txt` di samping dokumen bila berkas itu ada.

`report_name` wajib dan tidak memiliki nilai default; tidak ada flag CLI
pengganti. Nilai kosong atau hanya whitespace ditolak dengan `CLI-REPORT-NAME`.
DOCX memakai stem ini sebagai nama berkas; PDF manual memakai nama yang dipilih
pengguna saat ekspor.

Metadata seperti `title`, `author`, `nim`, `course`, dan `institution` tidak
mengisi sampul. Seluruh teks sampul ditulis di Markdown. Samakan isinya dengan
metadata secara manual.

Kunci `structure` dari naskah lama masih diterima agar naskah tidak langsung
gagal, tetapi tidak lagi menentukan urutan atau penomoran bab. Urutan bab
mengikuti Heading 1 di naskah.

Jangan menambahkan `daftar_gambar`, `daftar_tabel`, `preset`, `margin_preset`,
`approval`, `statement`, `references`, `reference-doc`, `template`, atau `cover`
ke front matter. Kunci itu sudah dihapus dan ditolak sebagai kunci tidak dikenal
dengan `CONFIG-UNKNOWN-KEY`.

## Front matter Markdown

Tulis seluruh tampilan front matter setelah blok YAML dan sebelum Heading 1
bab pertama. Heading front matter tidak memerlukan `{-}` untuk penomoran:
penomoran H1-H3 ditentukan peran section `front`/`back` (lihat [Peran
section](#peran-section)), bukan atribut Markdown. `{-}` tidak mengubah nomor
DOCX; validator caption memakainya untuk melewati halaman front matter.
Pipeline hanya mengganti marker dan menyiapkan heading body; tidak ada render
sampul dari metadata. Karena sampul berupa teks Markdown, judul dan
identitas di sampul harus diselaraskan manual dengan blok YAML.

````markdown
<!-- section: cover -->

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

<!-- section: front -->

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

<!-- daftar-isi -->
````

Aturan penting:

- Baris `\` memberi jarak vertikal sampul; jangan memakai paragraf kosong.
- `<!-- section-break -->` menutup sampul dan membuat section baru dengan
  geometri dari `reference.docx` format. Letakkan pada baris sendiri.
- Blok raw OpenXML berisi `<w:br w:type="page"/>` memulai halaman baru.
- Logo sampul ditulis `![](logo.jpg){width=...cm}`. Path dicari di direktori
  dokumen lalu di direktori format; alt text boleh kosong.
- Abstrak Inggris memakai `::: {custom-style="AbstractBodyEn" lang="en-US"}`.
- Tabel tata letak pada lembar pengesahan tidak memerlukan caption bila heading
  front matter bertanda `{-}`; validasi caption dimulai dari heading pertama
  tanpa tanda itu.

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
  sampul pertama. Tidak ada validasi yang mewajibkan `<!-- section-break -->`
  sebelum Heading 1 pertama; bila marker itu dihilangkan, sampul dan Heading 1
  pertama bergabung dalam satu section.
- `front` membuka front matter (lembar pengesahan, pernyataan, kata pengantar,
  abstrak, daftar). Letakkan sebelum Heading 1 front matter pertama.
- `body` membuka bab isi. Letakkan sebelum Heading 1 bab pertama.
- `back` membuka lampiran dan daftar pustaka. Letakkan sebelum `# Lampiran`,
  atau di akhir body bila daftar pustaka dibentuk citeproc.

Marker berlaku sampai marker peran berikutnya, sehingga satu marker cukup
untuk beberapa Heading 1. Urutan yang lazim adalah `cover`, `front`, `body`,
`back`. Dokumen yang seluruhnya berperan `body` tidak perlu marker.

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
- Setiap Heading 1 di body menjadi satu bab dengan nomor otomatis. Urutan bab
  mengikuti urutan Heading 1 di naskah.
- Jangan menulis `# BAB I` atau `# 1. Pendahuluan`; pipeline menambahkan nomor.
- Jangan melompati level heading. Heading 2 dan Heading 3 boleh berbeda antar
  dokumen selama tetap bersarang.
- Heading di section `front` dan `back`, termasuk `# Lampiran`/`# Lampiran N
  ...`, tidak diberi nomor oleh pipeline tanpa memerlukan `{.unnumbered}` atau
  `{-}`. Jangan memakai atribut itu pada heading body: atribut tidak menghapus
  nomor DOCX, tetapi filter melewati kapitalisasi judul dan pemisah `BAB`
  untuk heading bertanda itu.

```markdown
# Pendahuluan

## Latar Belakang

## Rumusan Masalah
```

## Penomoran heading

Format nomor Heading 1 sampai Heading 3 dipilih eksplisit di front matter.
Kunci ini tidak diturunkan dari kunci lain.

```yaml
heading_numbering: bab_roman
```

| Nilai | Heading 1 | Heading 2 | Heading 3 |
| --- | --- | --- | --- |
| `bab_roman` (default) | `BAB I` | `1.1.` | `1.1.1.` |
| `arabic_dotted` | `1.` | `1.1.` | `1.1.1.` |

- Nilai tidak membedakan huruf besar-kecil, sehingga `BAB_ROMAN` juga diterima.
- Nilai lain ditolak dengan `CONFIG-TYPE` beserta daftar nilai yang didukung.
- Contoh tesis memakai `bab_roman`; contoh tugas dan proposal memakai
  `arabic_dotted`.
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
  `csl`. Nilainya menjadi judul daftar pustaka yang dibentuk citeproc.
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
- Word memperbarui field `TOC` saat dokumen dibuka atau dicetak; AutoOffice
  tidak menulis cache hasil. Setelah build, buka DOCX di Word, tekan Ctrl+A
  lalu F9.

## Caption tabel

Setiap tabel data wajib memiliki caption berupa baris `: Judul tabel` sebelum
atau sesudah tabel. Pipeline memindahkan caption tabel ke atas tabel. Caption
boleh mengandung `|`; baris `: x | 1` yang menempel langsung pada tabel
dianggap baris data, sehingga caption bawah yang mengandung `|` harus
dipisahkan baris kosong dari tabel. Pengecualian: tabel transparan dan tabel
tanpa caption memakai marker pada bagian berikut.

```markdown
: Peran berkas dalam satu dokumen

| Urutan | Berkas | Peran |
| --- | --- | --- |
| 1 | `document.md` | Naskah |
| 2 | `references.bib` | Bibliografi |
```

Jangan menulis nomor tabel manual. Nomor `Tabel bab.n` dibuat dari Heading 1
dan urutan tabel. Caption sumber hanya boleh berisi judul; label dan nomor yang
sudah tertulis di `document.md` ditolak dengan `CAPTION-TEXT-PREFIX` saat build.
Border tabel mengikuti style tabel pada `reference.docx` format.

## Tabel transparan dan tabel tanpa caption

Tabel transparan dipakai untuk tata letak, bukan data, sehingga tidak perlu
caption dan tidak diberi nomor. Tabel tanpa caption tetap dipakai untuk daftar
singkatan. Kedua marker hanya mengecualikan tabel dari validasi caption; border
tetap mengikuti style tabel format. Tulis marker pada baris sendiri tepat di
atas tabel; baris kosong di antaranya boleh.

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
| `<!-- tabel-transparan -->` | Tabel tata letak tanpa caption dan tanpa nomor. |
| `<!-- tabel-tanpa-caption -->` | Tabel tanpa caption dan tanpa nomor. |

Nama marker case-insensitive dan spasi di tepi diabaikan. Marker di luar daftar
resmi diabaikan seperti komentar HTML biasa; marker di dalam blok kode tidak
diproses.

Daftar singkatan ditulis sebagai tabel dua kolom bertanda
`tabel-tanpa-caption`. Daftar lampiran memakai field Word native. Cukup beri
marker posisi dan heading `# Lampiran N ...`; pipeline menambahkan field `TC`
tersembunyi pada setiap heading dan field `TOC \f "Lampiran"` untuk daftar.
Jangan menulis `PAGEREF` atau daftar paragraf manual.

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

- path gambar tidak divalidasi engine; penulis bertanggung jawab memakai path
  relatif yang benar dan memastikan berkasnya ada, biasanya di `gambar/`
  (lihat [troubleshooting.md](troubleshooting.md#path-dan-aset));
- gunakan pemisah `/` agar path portabel, termasuk di Windows;
- tidak ada validator yang menolak path absolut, `..`, URL, atau data URI;
  Pandoc menyelesaikan path relatif lewat `--resource-path` dan menangani
  nilai lain sendiri;
- atur lebar dengan atribut seperti `{width=12cm}` bila gambar terlalu lebar;
- jangan menulis nomor gambar manual.

## PlantUML

Diagram PlantUML ditulis sebagai code fence dengan `caption` wajib. Pipeline
menggantinya menjadi PNG sebelum Pandoc berjalan.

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

Gambar hasil render ditulis ke `gambar/plantuml-<hash>.png` di workspace build
`<nama>.build/`. Rincian ada di [plantuml.md](plantuml.md).

## Blok kode

Blok kode berpagar memakai style `SourceCode` dari `reference.docx`. Tag bahasa
pada pembuka fence membuat Pandoc memakai penyorotan sintaks bawaannya;
pipeline tidak menyediakan flag atau konfigurasi `--highlight-style`.

````markdown
```python
print("contoh")
```
````

Jangan memakai tabel Markdown untuk kode dan jangan menyalin hasil sorotan
sebagai teks biasa.

## Daftar

Daftar berurut dan tidak berurut memakai sintaks Markdown biasa. Pandoc
menentukan format angka; jangan menulis nomor daftar manual di dalam teks
paragraf.

```markdown
1. Langkah pertama.
2. Langkah kedua.

- Butir pertama.
- Butir kedua.
```

## Persamaan

Persamaan display ditulis dengan LaTeX. Pandoc mengubahnya menjadi OMML, lalu
filter `equations` memberi nomor `(bab.n)`.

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

- Daftar pustaka dibentuk otomatis oleh citeproc.
- `bibliography` menunjuk berkas `.bib`. Bila `references.bib` tidak ditulis di
  front matter, berkas itu dicari di samping `document.md` lalu di direktori
  format/reference dan dipakai otomatis.
- `csl` menunjuk gaya sitasi pengganti. Tanpa kunci itu, format `undip-msi`
  memakai `citation.csl`.
- `titles.bibliography` wajib diisi bila `bibliography` atau `csl` ditulis di
  front matter.
- Jangan menulis daftar pustaka manual.
- Jangan mengarang penulis, tahun, jurnal, atau DOI.
- Bila sumber belum tersedia, tulis `TODO-SITASI: <klaim>` lalu lengkapi
  `references.bib`.

## Lampiran

Tulis `# Lampiran` atau beberapa Heading 1 `# Lampiran N ...` setelah bab
terakhir, di rentang peran `back`. Setiap heading bernomor menjadi entri
DAFTAR LAMPIRAN melalui field `TC`; pipeline menulis field
`TOC \f "Lampiran"`.

```markdown
<!-- section: back -->

# Lampiran 1 Data Dictionary

Isi lampiran pertama.

# Lampiran 2 Kuesioner

Isi lampiran kedua.
```

## Aturan singkat

- Tabel data tanpa caption dan gambar tanpa alt text menggagalkan `check`;
  tabel bertanda `tabel-transparan` atau `tabel-tanpa-caption` dikecualikan.
- `check` juga memastikan body dimulai dengan Heading 1 sebelum Heading 2/3.
- `check` memvalidasi front matter, caption, dan urutan heading dari Markdown.
  `CAPTION-TEXT-PREFIX` dan `LIST-TITLE` hanya diperiksa saat build karena
  berasal dari filter Pandoc; `check` tidak menjalankan filter.
- Jangan menulis nomor bab, tabel, gambar, atau persamaan.
- Jangan menyisipkan field Word manual.
- Jangan memakai em dash.
- Gunakan path relatif dan nama berkas yang stabil.
