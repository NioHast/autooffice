# Format Dokumen

Sumber naskah adalah satu `document.md` berisi front matter YAML dan body
Markdown. Sampul, lembar pengesahan, pernyataan, kata pengantar, abstrak, dan
kata kunci ditulis sebagai Markdown; tidak ada template yang dirender saat
build. Aturan visual berasal dari `reference.docx` format `undip-msi`. Invarian
ada di [kontrak DOCX](../contracts/docx.md); detail engine di
[engine DOCX](../dev/docx-engine.md).

## Daftar isi

- [Front matter](#front-matter)
- [Front matter Markdown](#front-matter-markdown)
- [Peran section](#peran-section)
- [Heading dan penomoran](#heading-dan-penomoran)
- [Caption dan judul daftar](#caption-dan-judul-daftar)
- [Daftar isi dokumen](#daftar-isi-dokumen)
- [Tabel](#tabel)
- [Gambar](#gambar)
- [Istilah](#istilah)
- [Sitasi dan daftar pustaka](#sitasi-dan-daftar-pustaka)
- [Blok kode, daftar, dan persamaan](#blok-kode-daftar-dan-persamaan)
- [Lampiran](#lampiran)
- [Check dan build](#check-dan-build)

## Front matter

Front matter dibaca bila `---` di baris pertama; blok tak ditutup
`DOCUMENT-FRONT-MATTER`, isi non-mapping `CONFIG-TYPE`, duplikat/tag kustom
`CONFIG-YAML`. Alias, anchor, merge key diterima; kunci asing `CONFIG-UNKNOWN-KEY`.

```yaml
---
report_name: "Tugas"
heading_numbering: bab_roman
captions: {table: {label: "Tabel"}, figure: {label: "Gambar"}, equation: {label: "Persamaan"}}
titles: {toc: "DAFTAR ISI", bibliography: "DAFTAR PUSTAKA"}
bibliography: references.bib
---
```

<!-- generated: config-keys -->
| Kunci | Subkunci atau nilai | Default |
| --- | --- | --- |
| `captions` | `enabled`, `equation.label`, `figure.label`, `separator`, `table.label` | `enabled: true`, `separator: " "` |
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

Tanda `-` berarti tidak ada default; semua kunci di tabel diterima. Selain
`lang`, `format`, `bibliography`, `csl`, dan `report_name`, metadata hanya
diterima dan tidak memengaruhi DOCX: tulis sampul/front matter sebagai Markdown
dan selaraskan manual. `structure` diterima untuk naskah lama, tetapi tidak
menentukan urutan/penomoran bab.

`captions` wajib `table.label`/`figure.label` selama aktif; `titles` wajib untuk
daftar aktif dan daftar pustaka. `format` (default `undip-msi`) menyediakan
`reference.docx`, aset, dan CSL. `bibliography` memicu citeproc; tanpa isi,
`references.bib` di samping dokumen atau direktori format dipakai bila ada. `csl`
menimpa `citation.csl`; `glossary` menerima path relatif/absolut, default
`terms.txt` bila ada.

`report_name` wajib dan tidak punya flag CLI pengganti; `--out` hanya memilih
direktori. Nilai kosong/whitespace ditolak `CLI-REPORT-NAME` saat build. DOCX
memakai stem ini sebagai nama berkas; PDF diekspor manual. Kunci lama
(`daftar_gambar`, `daftar_tabel`, `preset`, `margin_preset`, `approval`,
`statement`, `references`, `reference-doc`, `template`, `cover`) ditolak
`CONFIG-UNKNOWN-KEY`.

## Front matter Markdown

Halaman front matter ditulis setelah YAML dan sebelum H1 bab pertama. Penomoran
heading front/back ditentukan peran section, bukan atribut Markdown. `{-}` tidak
mengubah nomor DOCX; atribut itu hanya relevan untuk validasi caption front
matter (`validate/captions.py`). Pipeline tidak merender sampul; selaraskan
teksnya dengan metadata.

```markdown
<!-- section: cover -->
::: {custom-style="CoverTitle"}
JUDUL LAPORAN
:::

<!-- section-break -->
<!-- section: front -->
# LEMBAR PENGESAHAN {-}
```

- `\` pada baris sendiri memberi jarak vertikal sampul; hindari paragraf kosong.
- `<!-- section-break -->` menutup sampul dan membuat section baru dengan
  geometri `reference.docx`; letakkan pada baris sendiri.
- Logo `![](logo.jpg){width=...cm}`: path dicari di direktori dokumen lalu format;
  alt boleh kosong.
- Abstrak Inggris memakai `AbstractBodyEn lang="en-US"`; tabel tata letak tidak
  perlu caption bila heading front bertanda `{-}`.
- Contoh kerja sampul dan abstrak ada di
  [examples/thesis-single/document.md](../../examples/thesis-single/document.md),
  memakai style `CoverTitle`, `CoverLecturer`, `CoverImage`, `CoverName`,
  `CoverInstitution`, `AbstractBody`, dan `AbstractKeywords`.
- Halaman baru dimulai dengan blok raw OpenXML berikut:

```{=openxml}
<w:p><w:r><w:br w:type="page"/></w:r></w:p>
```

## Peran section

Marker peran dan `<!-- section-break -->` hanya dikenali di luar blok kode:
`<!-- section: cover -->`, `<!-- section: front -->`, `<!-- section: body -->`,
`<!-- section: back -->`.

- `cover` membuka sampul; letakkan setelah front matter dan sebelum blok sampul.
  Tidak ada validasi yang mewajibkan `section-break` sebelum Heading 1 pertama;
  tanpa marker itu, sampul bergabung dengan Heading 1 pertama.
- `front` membuka front matter; `body` membuka bab; `back` membuka lampiran dan
  daftar pustaka (atau akhir body bila pustaka dibentuk citeproc).
- Marker berlaku sampai marker berikutnya; satu marker cukup untuk beberapa
  Heading 1. Urutan lazim `cover`-`front`-`body`-`back`; dokumen all-body tanpa marker.
- Nomor halaman mengikuti peran: `cover` tanpa nomor, `front` Romawi kecil mulai
  1, `body` Arab mulai 1 dengan `titlePg`, dan `back` Arab tanpa reset.

`<!-- section-break -->` menutup section berjalan dan membuka section baru dengan
geometri halaman `reference.docx`.

## Heading dan penomoran

- `#` Heading 1 (satu bab), `##` Heading 2, `###` Heading 3. Setiap Heading 1 di
  body menjadi bab bernomor otomatis mengikuti naskah. Tulis judul tanpa nomor;
  pipeline menambahkan nomor dan tidak menolak `# BAB I`.
- H2/H3 boleh berbeda selama bersarang. Body harus dimulai dengan Heading 1;
  H2/H3 sebelum H1 pertama ditolak (`CFG-BODY-ORDER`); lompatan level tidak
  diperiksa.
- Heading `front`/`back`, termasuk `# Lampiran`/`# Lampiran N ...`, tidak
  memerlukan atribut apa pun untuk tidak bernomor: `package/sections.py`
  mematikan numbering H1-H3 berdasarkan peran. Atribut `{.unnumbered}`/`{-}`
  pada heading body tidak menghapus nomor DOCX; efeknya hanya melewati
  kapitalisasi dan pemisah `BAB`.
- Filter meng-uppercase H1 body. `bab_roman`: label `BAB` baris 1, judul baris 2;
  `arabic_dotted`: nomor dan judul satu baris.

Format H1-H3 dipilih eksplisit lewat `heading_numbering: bab_roman`:

| Nilai | Heading 1 | Heading 2 | Heading 3 |
| --- | --- | --- | --- |
| `bab_roman` (default) | `BAB I` | `1.1.` | `1.1.1.` |
| `arabic_dotted` | `1.` | `1.1.` | `1.1.1.` |

Nilai tidak membedakan huruf besar-kecil; nilai lain ditolak `CONFIG-TYPE`
dengan daftar nilai. Hanya H1-H3 memakai numbering native Word.

## Caption dan judul daftar

Label caption dan judul daftar wajib ditulis di `document.md`; pipeline tidak
memakai label bawaan, label dari `reference.docx`, atau label dari format.

- `captions.enabled: false`/`captions: false` mematikan caption; label tidak
  wajib. `captions: true` dikenali tetapi selalu gagal `CAPTION-CONFIG` karena
  tidak ada label; gunakan map `captions` dengan `table.label`/`figure.label`.
  Caption aktif (bawaan) juga mewajibkan label; `separator` default spasi dan
  dipakai antara nomor dan judul.
- `captions.enabled: false` mematikan caption otomatis, tetapi caption manual
  yang memakai prefix label aktif (mis. `Tabel 1.1`) tanpa field `SEQ` tetap
  ditolak `PACKAGE-VERIFY`. Judul biasa yang kebetulan memuat angka, mis.
  `Siklus 2. Tahapan`, tetap sah. Tulis judul saja atau aktifkan caption
  otomatis.
- `captions.equation.label` wajib bila dokumen memuat persamaan tampilan
  top-level yang diberi nomor atau marker `<!-- daftar-persamaan -->`; label
  ini menjadi identifier `SEQ` dan `TOC \c` dan tidak tampil sebagai teks.
- Label caption wajib satu token: diawali huruf, lalu hanya huruf, angka, atau
  underscore. Label menjadi identifier field `SEQ`/`TOC \c`, sehingga spasi
  atau tanda baca ditolak `CONFIG-TYPE`. Label `table`, `figure`, dan
  `equation` harus unik tanpa membedakan huruf besar-kecil; duplikat ditolak
  `CAPTION-CONFIG`.
- Kunci asing ditolak `CONFIG-UNKNOWN-KEY`; nilai `titles.*` kosong atau bukan
  teks ditolak `CONFIG-TYPE`.
- `titles.toc` wajib saat daftar isi aktif (`TOC-TITLE`); `titles.tables`,
  `figures`, `equations`, dan `appendices` wajib bila marker daftar terkait ada
  (`LIST-TITLE`).
- `titles.bibliography` wajib bila `bibliography` atau `csl` diisi
  (`BIBLIOGRAPHY-TITLE`); nilainya menjadi `reference-section-title` citeproc.

Caption tabel dan gambar memakai bentuk `Tabel 2.1 Judul`; persamaan memakai
`(2.1)`. Angka bab ditulis Arab saat build dari urutan Heading 1, sedangkan
angka urut adalah field `SEQ <label> \s 1` yang direset Word pada setiap
Heading 1. Konsekuensinya:

- Heading Romawi tetap menampilkan `BAB II`, tetapi caption memakai `2`, bukan
  `II`. `STYLEREF` tidak dipakai karena selalu mengikuti format numbering
  heading; tidak ada switch bawaan yang memaksa angka Arab.
- Memindah atau menyisipkan bab di Word tidak mengubah angka bab pada caption
  sampai dokumen dibangun ulang. Nomor urut caption tetap diperbarui Word.
- Daftar tabel, gambar, dan persamaan memakai `TOC \c "<label>"`. Daftar
  lampiran tetap memakai field `TC` dan `TOC \f "Appendix"` karena heading
  lampiran bukan caption.
- Caption memakai field dengan cache angka hasil build; `w:updateFields` tidak
  ditulis dan Word tidak memperbarui field otomatis saat membuka. Tekan
  Ctrl+A lalu F9 bila ingin menghitung ulang caption. DAFTAR TABEL, DAFTAR
  GAMBAR, dan DAFTAR PERSAMAAN kosong sampai daftar diperbarui lewat
  References -> Update Table (atau `TablesOfFigures.Update`); `Fields.Update`
  saja tidak cukup. Viewer non-Word dapat menampilkan cache caption, tetapi
  daftar bisa kosong. Jangan menyalin angka field sebagai teks biasa.

## Daftar isi dokumen

`toc` (default `true`) menentukan status dan `<!-- daftar-isi -->` posisi;
keduanya harus konsisten dan filter tidak menyisipkan daftar isi di posisi lain.

| `toc` | Marker | Hasil |
| --- | --- | --- |
| `true` atau tidak diisi | ada | Judul `TOCHeading` dan satu field `TOC` ditulis pada marker pertama; marker berikutnya dibuang. |
| `true` atau tidak diisi | tidak ada | Build gagal dengan `TOC-MARKER-MISSING`. |
| `false` | ada | Build gagal dengan `TOC-MARKER-UNEXPECTED`. |
| `false` | tidak ada | Tidak ada daftar isi. |

Dokumen dengan satu field `TOC` tidak menerima field kedua; filter membuang
marker dan tetap idempoten. Word tidak memperbarui field otomatis saat
membuka; setelah build tekan Ctrl+A lalu F9. Jangan menulis `PAGEREF` atau
daftar paragraf manual; daftar isi dan daftar dibuat pipeline.

## Tabel

Setiap tabel data wajib caption `: Judul tabel` sebelum/sesudah tabel; pipeline
memindahkan caption ke atas. Caption boleh `|`: baris `: x | 1` yang menempel
langsung pada tabel dianggap data, jadi caption bawah ber-`|` harus dipisahkan
baris kosong. Caption hanya judul; label dan nomor yang sudah tertulis ditolak
`CAPTION-TEXT-PREFIX` saat build. Pipeline menulis label, angka bab Arab, dan
field `SEQ`. Tabel isi memakai border 1 pt hitam dari style `Table`; header dan
sel body memakai style peran `TableHeader`/`TableCell` dan varian
kanan/tengah.

Tabel tata letak dan tabel tanpa caption tidak perlu caption/nomor, tetapi
keduanya berbeda:

| Marker | Border dan style | Caption/nomor |
| --- | --- | --- |
| `<!-- tabel-transparan -->` | `TableLayout`: tanpa border, tanpa style peran sel | tanpa caption/nomor; tidak terdaftar di daftar tabel, teks pendamping tetap |
| `<!-- tabel-tanpa-caption -->` | `Table`: border 1 pt hitam, style peran sel tetap | tanpa caption dan nomor |

Marker harus menjadi blok tepat sebelum tabel. Baris kosong di antara marker
dan tabel boleh; paragraf atau blok lain di antaranya memutus marker sehingga
tabel kembali diperlakukan sebagai tabel isi.

| Marker | Fungsi |
| --- | --- |
| `<!-- daftar-isi -->` | Posisi daftar isi; wajib saat `toc` aktif dan terlarang saat `toc: false`. |
| `<!-- daftar-tabel -->` | Posisi daftar tabel. |
| `<!-- daftar-gambar -->` | Posisi daftar gambar. |
| `<!-- daftar-persamaan -->` | Posisi daftar persamaan. |
| `<!-- daftar-lampiran -->` | Posisi daftar lampiran. |
| `<!-- tabel-transparan -->` | Penanda tabel tata letak: tanpa border, tanpa style peran, tanpa caption/nomor, dan tidak terdaftar di DAFTAR TABEL; teks pendamping tetap ada. |
| `<!-- tabel-tanpa-caption -->` | Penanda tabel isi tanpa caption/nomor: border 1 pt hitam dan style peran tetap. |

Nama marker case-insensitive dan spasi tepi diabaikan. Marker asing atau
komentar HTML yang hanya memuat nama marker di dalam kalimat diabaikan seperti
komentar biasa; marker di dalam blok kode tidak diproses.

Daftar singkatan memakai tabel dua kolom bertanda `tabel-tanpa-caption`. Daftar
lampiran memakai field Word native: beri marker posisi dan heading
`# Lampiran N ...`; pipeline menambahkan `TC` tersembunyi pada setiap heading
lampiran dan field `TOC \f "Appendix"` untuk daftar.

## Gambar

DOCX hanya menerima gambar PNG atau JPEG. Alt text gambar menjadi caption dan
wajib non-kosong; caption ditempatkan di bawah gambar.

- Path gambar relatif terhadap `document.md`, memakai pemisah `/`. Jangan
  menulis path absolut, URL, atau `..`. Pandoc menyelesaikan path lewat
  `--resource-path`.
- Foto disimpan di `gambar/` atau direktori aset lain dan sebaiknya berformat
  JPEG. PNG wajib punya source di `figures/src/` dan dihasilkan alat figures;
  lihat [figures.md](figures.md).
- Untuk diagram, tulis source di `figures/src/`, render, lalu rujuk PNG hasil
  render di `figures/out/` dengan gambar Markdown biasa:

  ```markdown
  ![Alur pengajuan cuti](figures/out/alur-pengajuan.png)
  ```

- Atur lebar dengan `{width=12cm}` bila perlu. Label dan nomor pada alt text
  ditolak `CAPTION-TEXT-PREFIX` saat build.

Fence `{.plantuml ...}` adalah perilaku lama yang dicabut
[ADR 0027](../decisions/0027-images-only.md). Setelah lane kode images-only
merge, fence itu ditolak; jangan menulis diagram inline di `document.md`.
Detail kontrak gambar dan kind deck menyusul setelah lane kode merge.

## Istilah

Istilah asing dibaca dari `glossary` (default `terms.txt` di samping dokumen):
satu istilah per baris, `#` untuk komentar. Istilah yang cocok dibungkus style
`ForeignTerm` pada prosa dan footnote di section `body` dan `back`. Cover, front
matter, TOC, sel tabel, heading, caption, kode, math, link, dan div daftar pustaka
citeproc tidak diproses.

Berkas `glossary` eksplisit yang tidak ditemukan menggagalkan build dengan
`TERMS-GLOSSARY`; istilah duplikat dengan ejaan casefold sama ditolak
`TERMS-DUPLICATE`. Glosarium divalidasi saat build, bukan `check`. Format dan
aturan editorial glosarium ada di [writing-rules.md](writing-rules.md#glosarium).

## Sitasi dan daftar pustaka

Sitasi memakai kunci BibTeX dari `references.bib`, misalnya `[@pandoc2024]` atau
`[@pandoc2024; @knuth1984]`; daftar pustaka dibentuk citeproc. `bibliography`
menunjuk `.bib`; tanpa isi, `references.bib` dicari di samping `document.md` lalu
direktori format. `csl` menunjuk gaya pengganti; tanpa kunci itu, `citation.csl`
dari direktori dokumen/format dipakai bila ada. `titles.bibliography` wajib bila
`bibliography`/`csl` ditulis (`BIBLIOGRAPHY-TITLE`).

Path relatif maupun absolut untuk `bibliography` dan `csl` diterima. Aset lokal
di-stage ke workspace sebagai `citation.csl` dan `references.bib`; URL
`http`/`https` tidak disalin. Aturan sitasi editorial ada di
[writing-rules.md](writing-rules.md#klaim-dan-sitasi).

## Blok kode, daftar, dan persamaan

- Blok kode berpagar memakai style `SourceCode` dari `reference.docx`. Tag bahasa
  pada pembuka fence memakai penyorotan sintaks bawaan Pandoc; pipeline tidak
  menyediakan flag atau konfigurasi `--highlight-style`. Jangan memakai tabel
  Markdown untuk kode atau menyalin hasil sorotan sebagai teks biasa.
- Daftar berurut dan tidak berurut memakai sintaks Markdown biasa; Pandoc
  menentukan format angka. Jangan menulis nomor daftar manual.
- Persamaan display ditulis dengan LaTeX; Pandoc mengubahnya menjadi OMML, lalu
  filter `equations` menulis `(<bab Arab>.<field SEQ>)` setelah tab kanan.
  Nomor urut berasal dari field yang direset pada setiap Heading 1. Hanya
  persamaan display pada blok top-level yang dinomori; display math di dalam
  blockquote, sel tabel, figure, atau catatan tidak diberi nomor.

## Lampiran

Tulis `# Lampiran` atau beberapa Heading 1 `# Lampiran N ...` setelah bab
terakhir, di rentang peran `back`. Hanya `# Lampiran <angka> ...` yang cocok
dengan pola `filter/lists.py` dan menjadi entri DAFTAR LAMPIRAN melalui field
`TC`; `# Lampiran` tanpa nomor tidak masuk daftar. Pipeline menulis field
`TOC \f "Appendix"` untuk daftar.

## Check dan build

`autooffice check` memvalidasi front matter, caption tabel, alt text gambar, dan
urutan heading body tanpa Pandoc/filter. `build` mengulang validasi itu lalu
menjalankan filter, sehingga beberapa kesalahan baru muncul saat build.

| Pemeriksaan | `check` | `build` |
| --- | --- | --- |
| Skema front matter (`CAPTION-CONFIG`, `TOC-TITLE`, `BIBLIOGRAPHY-TITLE`) | ya | ya |
| Caption tabel, alt text gambar, urutan heading (`CFG-BODY-ORDER`) | ya | ya |
| `CAPTION-TEXT-PREFIX`, `LIST-TITLE`, `TOC-MARKER-MISSING`, `TOC-MARKER-UNEXPECTED` | tidak | ya |

Tabel tanpa caption dan gambar tanpa alt text menggagalkan `check`; tabel
bertanda `tabel-transparan`/`tabel-tanpa-caption` dikecualikan. Nomor bab, tabel,
gambar, persamaan, dan field Word dibuat pipeline. Aturan prosa di [writing-rules.md](writing-rules.md);
langkah build di [quickstart.md](quickstart.md).
