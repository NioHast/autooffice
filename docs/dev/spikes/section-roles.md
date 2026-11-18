# Peran Section dan Finalisasi Heading Engine Baru

Status: spike desain, bukan kontrak implementasi. Tanggal: 2026-11-18.
Basis: `main` `4755d7c`, branch `wave3/roles`. Tidak ada perubahan `src/`,
`tests/`, `examples/`, atau korpus pada commit ini.

Halaman ini menjawab satu pertanyaan: bagaimana engine DOCX baru mengenali
peran section (`cover`, `front`, `body`, `back`) dan memindahkan finalisasi
heading dari stage lama tanpa membuat dua sumber kebenaran. Semua angka dan
potongan XML di bawah berasal dari pembacaan kode dan eksperimen Pandoc 3.13
di direktori sementara.

## Daftar Isi

- [1. Ringkasan](#1-ringkasan)
- [2. Temuan](#2-temuan)
  - [2.1 Yang sebenarnya dikerjakan stage lama](#21-yang-sebenarnya-dikerjakan-stage-lama)
  - [2.2 Kondisi engine baru](#22-kondisi-engine-baru)
  - [2.3 Bukti Pandoc 3.13](#23-bukti-pandoc-313)
- [3. Keputusan: penanda peran eksplisit](#3-keputusan-penanda-peran-eksplisit)
  - [3.1 Semantik marker](#31-semantik-marker)
  - [3.2 Konsekuensi](#32-konsekuensi)
  - [3.3 Alternatif yang ditolak](#33-alternatif-yang-ditolak)
- [4. Finalisasi heading](#4-finalisasi-heading)
  - [4.1 Uppercase H1](#41-uppercase-h1)
  - [4.2 Kapan `w:br` dipakai](#42-kapan-wbr-dipakai)
  - [4.3 Lampiran sebagai unnumbered](#43-lampiran-sebagai-unnumbered)
  - [4.4 Filter AST atau pra-proses Markdown](#44-filter-ast-atau-pra-proses-markdown)
- [5. Cover](#5-cover)
- [6. Section break](#6-section-break)
- [7. Role untuk `apply_sections`](#7-role-untuk-apply_sections)
- [8. Contoh `document.md`](#8-contoh-documentmd)
  - [8.1 `examples/assignment-single`](#81-examplesassignment-single)
  - [8.2 `examples/proposal-single`](#82-examplesproposal-single)
  - [8.3 `examples/thesis-single`](#83-examplesthesis-single)
- [9. Kontrak draf lane implementasi](#9-kontrak-draf-lane-implementasi)
- [10. File yang akan berubah saat implementasi](#10-file-yang-akan-berubah-saat-implementasi)
- [11. Reproduksi](#11-reproduksi)
- [12. Yang tidak terverifikasi](#12-yang-tidak-terverifikasi)

## 1. Ringkasan

1. Stage lama `front_matter` tidak membangun sampul. Sampul dan halaman front
   matter sudah ditulis di `document.md`; stage itu hanya mengganti
   `<!-- section-break -->` menjadi raw OpenXML, menandai Lampiran sebagai
   unnumbered, lalu meng-uppercase H1 bernomor dan menyisipkan `w:br` untuk
   penomoran `BAB_ROMAN`.
2. Engine baru belum memiliki filter section-break maupun finalisasi heading.
   Perintah Pandoc-nya juga belum memakai `--top-level-division=chapter`.
   Build nyata dua H1 menghasilkan satu section, bukan dua.
3. `apply_sections` mewajibkan jumlah role sama dengan jumlah `w:sectPr`.
   Default `PipelineOptions.roles=("body",)` hanya benar untuk dokumen satu
   section. Untuk role berulang, `apply_sections` saat ini merestart nomor
   halaman pada setiap section body/front, bukan hanya section pertama role.
4. Rekomendasi penanda peran: marker eksplisit `<!-- section: ... -->` dengan
   semantik rentang. `<!-- section-break -->` tetap menjadi marker fisik dan
   hanya dipakai di tempat yang tidak dimulai oleh H1, terutama penutup
   sampul.
5. Rekomendasi finalisasi heading: uppercase hanya H1 body bernomor;
   `LineBreak` hanya untuk `BAB_ROMAN`; Lampiran menjadi unnumbered karena
   section-nya berperan `back`, bukan karena teks judulnya.
6. Sampul cukup diteruskan sebagai div `custom-style`. Namun `reference.docx`
   engine baru belum mendefinisikan delapan style `Cover*`; Pandoc membuat
   style kosong turunan `BodyText`, sehingga paritas visual hilang.
7. Rencana peran dihitung filter (satu-satunya pihak yang melihat AST),
   dititipkan sebagai properti `autooffice-roles`, lalu pipeline mengubahnya
   menjadi tuple dan menyerahkannya ke `apply_sections`. Jumlah tidak cocok
   adalah error keras, bukan alasan untuk padding atau truncation.

## 2. Temuan

### 2.1 Yang sebenarnya dikerjakan stage lama

`src/autooffice/docx/stages/front_matter.py` memuat tiga pekerjaan yang sering
tercampur:

| Pekerjaan | Bukti | Catatan |
| --- | --- | --- |
| Ganti `<!-- section-break -->` menjadi raw `w:sectPr` | `SECTION_BREAK_MARKER`, `_SECTION_BREAK_RE`, `section_break()` (baris 42-82), `_prepare_markdown()` (baris 123-125) | Ukuran halaman, margin, `header`, `footer`, dan `gutter` dibaca dari `format.yaml`. |
| Tandai Lampiran dan subbabnya sebagai unnumbered | `_APPENDIX_HEADING_RE` (baris 44), cabang H1/H2/H3 di `_prepare_markdown()` (baris 131-138) | Hanya menambahkan `{-}`/`.unnumbered` ke Markdown. |
| Uppercase H1 bernomor dan sisipkan `w:br` | `render_front_matter()` (baris 158-159) memanggil `finalize_markdown_headings()`; `markdown/headings.py` baris 147-187 | `LINE_BREAK = "`<w:br/>`{=openxml}"`; hanya `BAB_ROMAN` yang mendapat break. |

Sampul **tidak** dibangun ulang. `document.md` sudah memuat div
`custom-style="CoverTitle"`, `CoverImage`, `CoverLine`, dan seterusnya
(`examples/thesis-single/document.md` baris 25-66). Stage lama hanya
menambahkan section break setelahnya.

Sesudah Pandoc, stage `sections` mengklasifikasi H1 berdasarkan judul
`structure.body` dan `structure.back_matter`
(`src/autooffice/docx/stages/sections.py` baris 97-118), lalu
`apply_heading_numbering()` mematikan numbering untuk H1 non-body dan H2/H3 di
bawahnya (`package/heading_numbering.py` baris 373-435). Stage
`page_numbers` memakai `section.kind` untuk memilih Romawi/Arab dan hanya
memasang `start=1` pada section pertama tiap kelompok
(`stages/page_numbers.py` baris 405-450).

Jadi stage lama punya dua klasifikasi yang berbeda: teks judul Lampiran di
Markdown, dan pencocokan judul H1 terhadap `structure.body` di DOCX. Desain
baru harus menyatukannya.

### 2.2 Kondisi engine baru

| Temuan | Bukti | Dampak |
| --- | --- | --- |
| Perintah Pandoc belum memakai `--top-level-division=chapter` | `src/autooffice/docx_next/engine/pipeline.py` baris 121-135; tidak ada string `top-level-division` di modul itu | Pandoc hanya menulis satu `w:sectPr` di akhir body. Role per bab tidak mungkin diterapkan. |
| Belum ada filter section-break atau heading | `src/autooffice/docx_next/filter/__init__.py` baris 50-57 hanya mendaftarkan caption, toc, equations, lists, terms, frontmatter | `<!-- section-break -->` dan `<!-- section: ... -->` akan jatuh sebagai `RawBlock` HTML dan dibuang writer DOCX. |
| `PipelineOptions.roles` diteruskan apa adanya | `pipeline.py` baris 46, 72, 321 | Default `("body",)` hanya cocok untuk satu section. |
| `apply_sections` menuntut jumlah sama | `docx_next/package/sections.py` baris 317-329 | Jumlah tidak cocok melempar `SectionError` (`PACKAGE-SECTPR`). |
| `apply_sections` merestart nomor pada setiap role | `ROLE_RULES` baris 102-131; `_set_numbering()` baris 189-201 | Tiga section body mendapat `start=1` tiga kali. Melanggar HLM-04 dan perilaku stage lama. |
| Error package tidak dibungkus | `cli/next_engine.py` baris 104-107 hanya menangkap `DocxNextError`; `PackageError` bukan turunannya | Bila jumlah role tidak cocok, CLI bisa berhenti dengan traceback, bukan error domain. |
| Engine baru belum membaca `structure.yaml` | `config/schema.py` hanya menerima `structure` sebagai teks; tidak ada loader struktur di `docx_next/config/` | Nomor `BAB_ROMAN`/`ARABIC_DOTTED` dan judul body belum tersedia untuk filter. |
| `reference.docx` baru tidak punya style `Cover*` | Perbandingan `w:styleId`: reference lama punya 8 style `Cover*`; reference baru tidak punya satu pun | Pandoc membuat style kosong; verifikasi lolos, tetapi tampilan sampul tidak sama. |

### 2.3 Bukti Pandoc 3.13

Percobaan memakai `pandoc 3.13` di direktori sementara. Tidak ada berkas repo
yang ditulis.

| Bahan | Flag | H1 | `w:sectPr` | Temuan |
| --- | --- | ---: | ---: | --- |
| Dua H1 biasa | `--top-level-division=chapter` | 2 | 2 | Satu section per H1. |
| Dua H1 biasa | tanpa flag | 2 | 1 | Default hanya satu section. |
| Sampul + 4 H1 + `<!-- section-break -->` | `chapter` | 4 | 4 | Komentar HTML dibuang; sampul bergabung dengan H1 pertama. |
| Sampul + raw `w:sectPr` + 2 H1 | `chapter` | 2 | 3 | Raw section break menutup sampul; Pandoc tidak menambah break kedua di H1 pertama. |
| Raw `w:sectPr` sebelum **setiap** H1 | `chapter` | 3 | 6 | Muncul dua `w:sectPr` berurutan; jangan menaruh `section-break` sebelum H1 kedua dan seterusnya. |
| Build `autooffice build --engine next`, dua H1 | tanpa flag | 2 | 1 | Gap engine baru terkonfirmasi pada output nyata. |

Percobaan AST dan heading:

| Bahan | Hasil |
| --- | --- |
| `<!-- section: cover -->` | `{"t":"RawBlock","c":["html","<!-- section: cover -->"]}`; filter dapat mengenalinya tanpa regex baris. |
| `# Lampiran {-}` | DOCX hanya berisi `pStyle=Heading1`; `{-}` hilang. Package pass tidak bisa lagi membedakan heading ini dari heading bernomor. |
| `# Lampiran 1 {custom-style="Heading1Unnumbered"}` | `custom-style` pada `Header` justru diterapkan ke paragraf **berikutnya**, bukan ke heading. Jalur ini ditolak. |
| Inline `LineBreak` di awal heading | Writer menghasilkan `<w:br/>` sebelum teks. Cocok untuk HDG-02. |
| Metadata yang ditambahkan filter | Pandoc menulisnya ke `docProps/custom.xml`; sudah diuji dengan `MetaString`. |

## 3. Keputusan: penanda peran eksplisit

Mekanisme yang dipilih: **A. marker eksplisit** dengan sintaks

```markdown
<!-- section: cover -->
<!-- section: front -->
<!-- section: body -->
<!-- section: back -->
```

### 3.1 Semantik marker

Marker adalah **awal rentang peran**, bukan label satu section.

- Marker berlaku untuk section yang dimulai sesudahnya dan semua section
  berikutnya sampai marker peran berikutnya.
- Satu role boleh menutup beberapa section. Contoh: lima H1 front matter
  cukup diberi satu `<!-- section: front -->` sebelum H1 pertama.
- Urutan yang sah adalah `cover? front* body* back*`. Setiap role muncul
  paling banyak satu kali sebagai marker.
- `cover` hanya boleh menjadi marker pertama dan hanya bila ada blok sebelum
  H1 pertama.
- Marker selain `cover` harus diikuti H1 yang membuka section berikutnya,
  kecuali `back` di akhir dokumen untuk menangkap judul bibliografi yang
  dihasilkan citeproc.
- `cover` wajib diikuti `<!-- section-break -->` sebelum H1 pertama. Tanpa
  break fisik itu, Pandoc menggabungkan sampul dan H1 pertama menjadi satu
  section.
- Marker di dalam fenced code block atau di dalam blockquote bukan marker
  peran; AST membuat perbedaan itu otomatis.
- Bila dokumen tidak punya marker sama sekali:
  - satu section dan dimulai dengan H1: role default `body`;
  - lebih dari satu section, atau ada blok sebelum H1 pertama: error. Tidak
    ada inferensi diam-diam.

Rentang peran ini yang membuat tuple role bisa panjang dan berulang:

```text
cover, front, front, front, front, front,
body, body, body, body, body,
back, back
```

### 3.2 Konsekuensi

Kelebihan:

- Tidak ada pencocokan judul. H1 boleh ditulis ulang tanpa mengubah
  `structure.yaml` atau daftar judul di front matter.
- `# Lampiran`, `# LAMPIRAN`, atau `# Lampiran 1. Kuesioner` sama-sama
  dikenali sebagai `back` karena posisinya, bukan ejaannya.
- Marker terlihat di diff dan dekat dengan konten yang diberi peran.
- Filter AST tidak perlu aturan fence/indentasi seperti `masked_lines` lama.
- Validasi bisa dilakukan sebelum Pandoc menulis DOCX: urutan, duplikat, dan
  marker tanpa section langsung ditolak.

Biaya:

- Tiga contoh repo perlu 3-4 baris marker baru.
- Penulis harus tahu bahwa `cover` butuh `section-break`; ini didokumentasikan
  dan divalidasi.
- Bibliografi yang dihasilkan citeproc tidak punya baris sendiri di
  `document.md`; marker `back` diletakkan di akhir body dan rentangnya
  menangkap H1 bibliografi yang muncul setelah filter.
- Marker adalah komentar HTML; ia tidak terlihat di DOCX/PDF, tetapi juga
  tidak bisa dijadikan bukti visual oleh pembaca non-teknis.

### 3.3 Alternatif yang ditolak

| Alternatif | Alasan ditolak |
| --- | --- |
| **B. posisi `section-break` + inferensi urutan** | `section-break` hanya menandai batas sampul. Untuk memisahkan front/body/back tetap perlu pencocokan judul H1 dengan `structure.body`/`back_matter`. Judul yang berubah, halaman front tanpa H1, atau dua H1 dengan judul sama membuat hasil ambigu. Engine baru juga belum punya loader `structure.yaml`. |
| **C. daftar judul peran di front matter** | Menduplikasi `structure.body`; judul bibliografi yang dihasilkan Pandoc tidak ada di daftar; mengganti judul H1 berarti mengedit dua tempat; skema front matter bertambah dan validasi judul menjadi rapuh. |
| **B sebagai fallback A** | Dua sumber kebenaran. Dokumen yang lupa marker akan diam-diam memakai inferensi yang berbeda dari dokumen yang memakai marker. Lebih baik gagal dengan pesan yang jelas. |

## 4. Finalisasi heading

### 4.1 Uppercase H1

Keputusan: **uppercase hanya H1 body yang bernomor**.

- Panduan HDG-05: semua huruf pada judul bab berupa huruf kapital
  (`docs/format/panduan.md` baris 127).
- Corpus membuktikan engine lama meng-uppercase H1 body untuk ketiga struktur:
  `PENDAHULUAN`, `PEMBAHASAN`, `PENUTUP` pada assignment; `PENDAHULUAN` dan
  seterusnya pada proposal dan tesis
  (`tools/parity/corpus/snapshots/example-*.json`).
- Front matter dan back matter tidak di-uppercase. `# LEMBAR PENGESAHAN`
  memang sudah kapital di sumber, sedangkan `# Lampiran` harus tetap
  `Lampiran` mengikuti contoh LMP-07 (`Lampiran N. Judul`).
- H1 body yang memakai `{-}`/`.unnumbered` tidak di-uppercase. Filter AST
  masih bisa membaca class itu; package pass tidak perlu meneruskannya.

### 4.2 Kapan `w:br` dipakai

Keputusan: **hanya saat `structure.numbering.body == "BAB_ROMAN"`**.

- HDG-01 dan HDG-02: judul bab memakai awalan `BAB` + Romawi kapital, dan
  label bab beserta judul diletakkan pada baris terpisah
  (`docs/format/panduan.md` baris 123-124).
- Snapshot tesis menunjukkan teks H1 diawali newline hasil `w:br`
  (`'\nPENDAHULUAN'`), sedangkan assignment dan proposal yang memakai
  `ARABIC_DOTTED` tidak diawali newline.
- Implementasi filter: sisipkan `LineBreak` sebagai inline pertama pada
  `Header` level 1, bukan raw inline `` `<w:br/>`{=openxml} ``. Writer
  menghasilkan `<w:br/>` yang sama, tetapi AST tetap bersih.
- Idempotensi: jangan menambah `LineBreak` bila inline pertama sudah
  `LineBreak` atau `RawInline` berisi `<w:br`.

### 4.3 Lampiran sebagai unnumbered

Keputusan: **role `back` yang membuat heading unnumbered, bukan teks judul
dan bukan `{-}`**.

- Panduan LMP-02: penomoran halaman lampiran melanjutkan penomoran isi tesis
  (`docs/format/panduan.md` baris 272). Artinya section Lampiran tetap
  `decimal` tanpa `start`, tetapi heading-nya tidak boleh mendapat label
  `BAB`.
- Panduan LMP-07 mencontohkan label `Lampiran N. Judul`, bukan `BAB ...`.
- `# Lampiran {-}` kehilangan `{-}` di DOCX (percobaan 2.3), jadi filter
  tidak bisa menitipkan status unnumbered lewat atribut Markdown.
- Solusi: package pass menulis `w:numPr` dengan `numId=0` pada H1-H3 di
  section berperan `front` atau `back`. H1-H3 di section `body` dibiarkan
  memakai numbering dari style `Heading1`-`Heading3`.
- Ini juga mematikan numbering H2/H3 di bawah Lampiran agar tidak mewarisi
  counter bab terakhir, sama seperti perilaku
  `apply_heading_numbering()` lama.

### 4.4 Filter AST atau pra-proses Markdown

Keputusan: **filter AST**.

Alasan:

- Pandoc sudah mem-parse heading, fenced code, inline code, atribut, dan
  inline formatting. Filter tidak perlu mengulang `masked_lines`, regex fence,
  atau aturan indented code yang menjadi sumber divergensi E-03..E-05.
- Marker peran muncul sebagai `RawBlock` HTML hanya di luar code block. Di
  dalam code block, marker tetap `CodeBlock` dan tidak tersentuh.
- Uppercase dapat dilakukan pada node `Str` saja; `Code`, `Math`, `RawInline`,
  dan target `Link` tidak ikut berubah. Pra-proses teks harus melindungi
  semua kasus itu dengan regex.
- Filter berjalan setelah `--citeproc`, sehingga H1 bibliografi yang
  dihasilkan citeproc sudah terlihat saat rencana peran dihitung.
- Tidak ada berkas Markdown antara tambahan; artefak `front_matter.md` yang
  selama ini menjadi salinan kedua body (F18) tidak perlu dibuat.

Yang tetap bukan pekerjaan filter: menulis `w:numPr`. Itu pekerjaan package
pass karena hanya package pass yang memegang `word/document.xml`.

## 5. Cover

Keputusan: **teruskan apa adanya; jangan transformasi ulang**.

Bukti:

- Pandoc memetakan div `custom-style="CoverTitle"` menjadi paragraf dengan
  `pStyle=CoverTitle`. Div `CoverImage`, `CoverLine`, `CoverName`, dan
  `CoverInstitution` mengikuti aturan yang sama.
- Baris `\` menjadi paragraf berisi `<w:br/>`; ini sudah diuji dengan
  reference engine baru.
- Stage lama tidak pernah menulis ulang isi sampul. Ia hanya menaruh section
  break setelah blok sampul.

Satu syarat yang harus dipenuhi di lane implementasi: **reference.docx baru
wajib mendefinisikan delapan style `Cover*`**:

```text
CoverTitle  CoverSubtitle  CoverCourse  CoverLecturer
CoverName   CoverLine      CoverInstitution  CoverImage
```

Reference lama memilikinya; reference baru tidak. Tanpa definisi itu Pandoc
membuat style baru `CoverTitle` dengan `basedOn=BodyText` dan tanpa ukuran,
perataan, atau spasi. Verifikasi package tetap lolos karena style hasil
sintesis Pandoc terdefinisi, tetapi tampilan sampul kehilangan paritas.
Karena itu perubahan style adalah pekerjaan reference builder, bukan
transformasi filter.

## 6. Section break

Keputusan: **tetap perlu, tetapi hanya untuk section yang tidak dimulai H1**.

`--top-level-division=chapter` membuat satu `w:sectPr` per H1, kecuali H1
pertama. Konsekuensinya:

- `<!-- section-break -->` **tidak** diperlukan sebelum H1 kedua dan
  seterusnya. Menambahkannya di sana menghasilkan dua `w:sectPr` berurutan
  dan section kosong (percobaan 2.3).
- Marker tetap diperlukan setelah sampul karena sampul tidak punya H1.
  Tanpa marker itu, sampul dan H1 pertama berada di section yang sama.
- Marker juga tetap diperlukan untuk section yang bukan batas bab, misalnya
  halaman landscape untuk tabel lebar atau halaman khusus dengan header/
  footer berbeda.
- Engine baru harus menambahkan `--top-level-division=chapter` ke
  `build_pandoc_command`. Tanpa flag itu, premis "satu section per H1" tidak
  berlaku sama sekali.

Filter mengganti `section-break` dengan raw OpenXML minimal:

```xml
<w:p><w:pPr><w:sectPr><w:type w:val="nextPage"/></w:sectPr></w:pPr></w:p>
```

Filter tidak menulis `pgSz`/`pgMar` karena filter tidak membaca format.
Package pass menyalin properti section yang hilang (`pgSz`, `pgMar`, dan
reference header/footer) dari section terakhir hasil reference sebelum
menerapkan role. Dengan begitu section sampul tetap A4 dan tetap bisa memakai
footer kosong.

## 7. Role untuk `apply_sections`

### 7.1 Dari marker ke tuple

Filter adalah satu-satunya pihak yang melihat AST, jadi filter yang
menghitung rencana. Alurnya:

1. Filter `sections` memindai blok top-level:
   - `RawBlock` HTML `<!-- section: X -->` menjadi batas rentang;
   - `RawBlock` HTML `<!-- section-break -->` menjadi section fisik;
   - `Header` level 1 menambah ordinal H1.
2. Filter menghitung jumlah section dengan simulasi batas: setiap H1 dan setiap
   `section-break` yang sudah menjadi raw `sectPr` menambah satu section. Untuk
   dokumen dengan minimal satu H1, `section_count = jumlah H1 + jumlah
   section-break`. Section-break di dalam rentang role menambah section yang
   tetap mewarisi role berjalan.
3. Filter memvalidasi urutan, duplikat, posisi marker, dan keberadaan
   `section-break` sampul.
4. Filter menulis rencana sebagai `MetaString`:

   ```text
   autooffice-roles = "cover,front,front,front,front,front,body,body,body,body,body,back,back"
   ```

5. Pandoc menulis metadata itu ke `docProps/custom.xml`.
6. Pipeline membuka package, membaca `section_count()` dan properti
   `autooffice-roles`, lalu menyusun tuple:

   ```python
   roles = tuple(plan.split(",")) if plan else ("body",)
   if len(roles) != package.section_count():
       raise PipelineError("PIPELINE-ROLES", ...)
   ```

7. `apply_sections(roles)` menerapkan aturan per section.

`PipelineOptions.roles` berubah dari default `("body",)` menjadi `None`.
Nilainya tetap boleh diisi sebagai override eksplisit untuk test atau CLI;
bila diisi, nilainya menang dan tetap harus cocok dengan jumlah section.
Bila `None` dan tidak ada rencana dari filter, hanya dokumen satu section
yang memakai `("body",)`; dokumen multi-section ditolak.

Alternatif transport rencana yang ditolak:

- **Sidecar file dari filter.** Filter harus menulis path yang diberikan
  pipeline. Ini melanggar invarian filter murni (stdin/stdout, tanpa
  filesystem) dan menambah artefak antara.
- **Pipeline memindai ulang Markdown.** Pipeline harus mengulang parser
  heading/fence yang sudah dimiliki Pandoc; hasilnya bisa berbeda dari AST
  yang benar-benar dikonversi.
- **Menyimpulkan role dari judul H1 di DOCX.** Ini kembali ke mekanisme B
  yang sudah ditolak dan tidak bisa membedakan `# Lampiran` dari bab body
  yang kebetulan bernama sama.

### 7.2 Jumlah section yang diharapkan

Tabel ini membandingkan rencana marker dengan snapshot engine lama. Snapshot
lama sudah memuat `DAFTAR PUSTAKA` sebagai H1 hasil citeproc, sehingga
jumlahnya bisa dipakai sebagai target paritas.

| Contoh | Rencana role | Jumlah | Section snapshot lama |
| --- | --- | ---: | ---: |
| `assignment-single` | `cover`, `body` x3, `back` | 5 | 5 |
| `proposal-single` | `cover`, `front` x1, `body` x4, `back` | 7 | 7 |
| `thesis-single` | `cover`, `front` x5, `body` x5, `back` x2 | 13 | 13 |

`back` terakhir pada assignment dan proposal berasal dari marker di akhir
body yang menangkap H1 `DAFTAR PUSTAKA` hasil citeproc. Bila judul
bibliografi tidak dihasilkan, marker itu tidak menambah section dan tidak
masuk rencana.

### 7.3 Bila jumlah tidak cocok

Jumlah yang tidak cocok adalah **error keras**:

- Tidak ada padding `body`.
- Tidak ada truncation role.
- Tidak ada retry tanpa role.
- Pesan memuat jumlah role, jumlah section, dan rencana yang dipakai.
- DOCX final tidak ditulis; intermediate `*.pandoc.docx` dipertahankan agar
  bisa diperiksa.

Saat ini `SectionError` dari `apply_sections` adalah `PackageError`, bukan
`DocxNextError`. `build_next_document()` hanya menangkap `DocxNextError`,
jadi error ini bisa lolos sebagai traceback. Pipeline harus menangkap
`SectionError` dan membungkusnya menjadi
`PipelineError("PIPELINE-ROLES", ...)`.

### 7.4 Bug `start=1` pada role berulang

`apply_sections` sekarang menerapkan `SectionRule.number_start` pada setiap
section. Percobaan dengan empat section dan role
`("cover", "body", "body", "body")` menghasilkan:

| Section | Role | `pgNumType` |
| ---: | --- | --- |
| 0 | cover | tidak ada |
| 1 | body | `decimal`, `start=1` |
| 2 | body | `decimal`, `start=1` |
| 3 | body | `decimal`, `start=1` |

Yang benar: hanya section body pertama yang mendapat `start=1`; section body
berikutnya tidak menulis `start`. Aturan yang sama berlaku untuk `front`
(`lowerRoman`, `start=1` hanya pada section front pertama). Tanpa perbaikan
ini, setiap bab akan mulai dari halaman 1.

## 8. Contoh `document.md`

Marker `cover` diletakkan tepat setelah blok YAML. Marker `front`, `body`,
dan `back` diletakkan tepat sebelum H1 yang membuka rentangnya.

### 8.1 `examples/assignment-single`

Sebelum (baris 67-69):

```markdown
<!-- section-break -->

# Pendahuluan
```

Sesudah:

```diff
 ---
 ...
 ---
 
+<!-- section: cover -->
+
 ::: {custom-style="CoverTitle"}
 ANALISIS PIPELINE MARKDOWN UNTUK LAPORAN TUGAS
 :::
@@
 <!-- section-break -->
 
+<!-- section: body -->
+
 # Pendahuluan
@@
 # Penutup
 
 ## Saran
 
 Langkah berikutnya adalah menambah format institusi lain dan memperluas
 pemeriksaan paritas keluaran DOCX. Contoh juga dapat diperluas dengan studi
 kasus yang memakai tabel dan gambar dalam jumlah lebih banyak.
+
+<!-- section: back -->
```

Marker `back` di akhir body tidak membuat section bila citeproc tidak
menghasilkan H1 bibliografi. Bila `DAFTAR PUSTAKA` dihasilkan, H1 itu menjadi
section back pertama.

### 8.2 `examples/proposal-single`

Sebelum (baris 64-66):

```markdown
<!-- section-break -->

# HALAMAN PERSETUJUAN {-}
```

Sesudah:

```diff
+<!-- section: cover -->
+
 ::: {custom-style="CoverTitle"}
 RANCANGAN PIPELINE VALIDASI\
 DOKUMEN AKADEMIK BERBASIS MARKDOWN
 :::
@@
 <!-- section-break -->
 
+<!-- section: front -->
+
 # HALAMAN PERSETUJUAN {-}
@@
-# Pendahuluan
+<!-- section: body -->
+
+# Pendahuluan
@@
 # Jadwal Penelitian
 
 Jadwal penelitian disusun dalam bentuk matriks kegiatan dan waktu
 pelaksanaan selama enam bulan.
@@
 | 4 | Build DOCX dan pemeriksaan caption |  |  |  | X | X |  |
 | 5 | Evaluasi dan penyusunan laporan |  |  |  |  | X | X |
+
+<!-- section: back -->
```

Marker `<!-- section: body -->` berada tepat sebelum `# Pendahuluan`, setelah
blok page break front matter dan sebelum H1 pertama body.

### 8.3 `examples/thesis-single`

Sebelum (baris 68-70):

```markdown
<!-- section-break -->

# LEMBAR PENGESAHAN {-}
```

Sesudah:

```diff
+<!-- section: cover -->
+
 ::: {custom-style="CoverTitle"}
 ANALISIS PIPELINE DOKUMEN AKADEMIK\
 BERBASIS MARKDOWN DAN PANDOC
 :::
@@
 <!-- section-break -->
 
+<!-- section: front -->
+
 # LEMBAR PENGESAHAN {-}
@@
 # ABSTRACT {-}
 
 ::: {custom-style="AbstractBodyEn" lang="en-US"}
 Academic reports require consistent structure, numbering, and citations.
@@
 ::: {custom-style="AbstractKeywords" lang="en-US"}
 **Keywords:** [Markdown, Pandoc, DOCX, document pipeline]{custom-style="AbstractKeywordText"}
 :::
 
+<!-- section: body -->
+
 # Pendahuluan
@@
 # Penutup
 
 ## Kesimpulan
@@
 ## Saran
 
 Pengembangan berikutnya dapat menambah pemeriksaan paritas visual terhadap
 pedoman kampus dan memperluas contoh ke format institusi lain. Dokumentasi
 juga perlu menjelaskan secara eksplisit kapan suatu fitur divalidasi oleh
 `autooffice check` dan kapan fitur tersebut baru diuji saat build DOCX.
 
+<!-- section: back -->
+
 # Lampiran
 
 ## Berkas Contoh
```

Rentang `back` menangkap `# Lampiran` dan H1 `DAFTAR PUSTAKA` yang muncul
sesudahnya. `# Lampiran` tidak perlu diberi `{-}`; role `back` yang membuatnya
unnumbered.

## 9. Kontrak draf lane implementasi

### Tujuan

Memindahkan pengenalan peran section dan finalisasi heading dari stage lama
ke filter AST dan package pass engine baru, tanpa mengubah arti
`document.md` di luar marker peran.

ID register: belum ada entri khusus. Terkait F18 (salinan Markdown ganda)
dan A-05 (kepemilikan style reference).

### Input

- `document.md` dengan front matter YAML dan body Markdown.
- Marker `<!-- section: cover|front|body|back -->` dan
  `<!-- section-break -->` di body.
- `structure.yaml` untuk `numbering.body` dan urutan body/back matter.
- `reference.docx` yang mendefinisikan style `Cover*`, `Heading1`-`Heading3`,
  dan footer.

### Output

- DOCX dengan satu section per H1, section sampul terpisah, `pgNumType`
  per role, footer per role, dan heading front/back tanpa numbering.
- Properti kustom `autooffice-roles` berisi rencana peran.
- Tidak ada artefak Markdown antara baru.

### Jaminan

1. Setiap `Header` level 1 memulai satu section. H1 pertama hanya butuh
   section terpisah bila ada blok sebelumnya, dan pemisah itu berasal dari
   `section-break`.
2. Section sampul hanya ada bila ada blok sebelum H1 pertama; section itu
   wajib dipisahkan oleh `section-break`.
3. Rentang role mengikuti urutan `cover? front* body* back*`; role boleh
   berulang hanya sebagai section berurutan dalam rentang yang sama.
4. `autooffice-roles` dan jumlah `w:sectPr` selalu sama panjang.
5. Jumlah tidak cocok tidak pernah di-pad, dipotong, atau diabaikan.
6. Uppercase hanya diterapkan pada H1 body yang bernomor dan tidak memakai
   `{-}`/`.unnumbered`.
7. `LineBreak` hanya ditambahkan pada H1 body saat
   `numbering.body == "BAB_ROMAN"`, dan hanya bila belum ada.
8. H1-H3 di section `front`/`back` memakai `w:numPr` dengan `numId=0`;
   H1-H3 di section `body` memakai numbering style.
9. `pgNumType@start=1` hanya ditulis pada section pertama role `front` dan
   section pertama role `body`.
10. Section `back` memakai `decimal` tanpa `start`, melanjutkan body.
11. Section tanpa `pgSz`/`pgMar`/reference footer mewarisi nilai dari section
    terakhir hasil reference sebelum role diterapkan.
12. Isi sampul tidak diubah: `custom-style`, `\`, dan lebar gambar
    diteruskan ke Pandoc.
13. `section-break` tidak boleh berada tepat sebelum H1 kedua atau
    seterusnya.
14. Filter berjalan setelah `--citeproc` dan sebelum transformasi caption,
    TOC, equation, list, dan terms.

### Nilai yang dikonfigurasi

| Path | Owner | Required when | Kasus negatif |
| --- | --- | --- | --- |
| `structure` | `document.md` | selalu | `structure` tidak dikenal |
| `structure.numbering.body` | `structure.yaml` | selalu | nilai selain `BAB_ROMAN`/`ARABIC_DOTTED` |
| `<!-- section: ... -->` | `document.md` | dokumen multi-section | role tidak dikenal, duplikat, atau urutan terbalik |
| `autooffice-roles` | filter (internal) | dokumen dengan marker | nilai bukan role yang dikenal |

### Error mode

| Kondisi | Error/pesan | Path/exit code |
| --- | --- | --- |
| Role tidak dikenal, duplikat, atau urutan terbalik | `FILTER-SECTION-ROLE` | stderr Pandoc; pipeline `PIPELINE-PANDOC`; CLI exit 1 |
| Blok sebelum H1 pertama tanpa `cover`/`section-break` | `FILTER-SECTION-COVER` | stderr Pandoc; CLI exit 1 |
| `cover` tanpa `section-break` sebelum H1 pertama | `FILTER-SECTION-COVER` | stderr Pandoc; CLI exit 1 |
| `section-break` tepat sebelum H1 kedua dan seterusnya | `FILTER-SECTION-BREAK` | stderr Pandoc; CLI exit 1 |
| Dokumen multi-section tanpa marker | `FILTER-SECTION-ROLE` | stderr Pandoc; CLI exit 1 |
| `numbering.body` tidak dikenal | `PIPELINE-HEADING` | sebelum Pandoc; CLI exit 1 |
| Panjang rencana role tidak sama dengan jumlah section | `PIPELINE-ROLES` | pipeline; tidak menulis DOCX final; CLI exit 1 |
| Role yang diteruskan ke package tidak dikenal | `PACKAGE-SECTPR` dibungkus `PIPELINE-ROLES` | pipeline; CLI exit 1 |
| Dokumen tidak punya `w:sectPr` | `PACKAGE-SECTPR` dibungkus `PIPELINE-ROLES` | pipeline; CLI exit 1 |
| Style `Cover*` tidak ada di reference | `STYLE-CONTRACT` (gate reference) | gate build; bukan error runtime filter |

### Matriks kasus

| Kasus | Harapan |
| --- | --- |
| `thesis-single` dengan marker lengkap | Rencana 13 role; 13 section; front/back `numId=0`; body `decimal` hanya section pertama `start=1` |
| `proposal-single` dengan marker lengkap | Rencana 7 role; satu front section; empat body section; `back` menangkap bibliografi |
| `assignment-single` dengan marker lengkap | Rencana 5 role; tiga body section; `back` menangkap bibliografi atau menjadi no-op |
| Dokumen satu H1 tanpa marker | Satu section; role `("body",)`; H1 di-uppercase dan bernomor |
| Dokumen dua H1 tanpa marker | **Gagal** `FILTER-SECTION-ROLE`; tidak ada DOCX |
| Marker di dalam fenced code block | Tidak dikenali; code block tetap literal; rencana tidak berubah |
| Dua marker `body` | **Gagal** `FILTER-SECTION-ROLE` |
| Marker `back` lalu `body` | **Gagal** `FILTER-SECTION-ROLE` |
| `cover` tanpa `section-break` | **Gagal** `FILTER-SECTION-COVER` |
| `section-break` sebelum H1 kedua | **Gagal** `FILTER-SECTION-BREAK` |
| Rencana 13 role tetapi DOCX punya 14 section | **Gagal** `PIPELINE-ROLES`; DOCX final tidak ditulis |
| H1 body berisi inline code dan link | Code, Math, dan URL tidak berubah; hanya `Str` yang di-uppercase |
| `BAB_ROMAN` vs `ARABIC_DOTTED` | `BAB_ROMAN` mendapat `<w:br/>`; `ARABIC_DOTTED` tidak |
| `# Lampiran` tanpa `{-}` | Tidak di-uppercase; H1-H3 di section back memakai `numId=0` |
| Section sampul hasil `section-break` | Mendapat `pgSz`/`pgMar` A4 dan footer kosong; tidak punya `pgNumType` |
| `apply_sections(("cover", "body", "body"))` | Hanya body pertama `start=1`; body kedua tanpa `start` |

### Acceptance

- Test filter dan package baru gagal sebelum perbaikan dan lulus sesudahnya.
- Rencana role untuk tiga contoh sama dengan tabel 7.2.
- `apply_sections` dengan role berulang tidak menulis `start=1` berulang.
- `uv run pytest tests/docx_next -q` lulus.
- `uv run python tools/quality/check_docs.py` lulus.
- Perbandingan XML section/footer/heading terhadap snapshot lama dicatat di
  laporan lane.

### Kepemilikan

- `src/autooffice/docx_next/filter/sections.py` (baru)
- `src/autooffice/docx_next/filter/headings.py` (baru)
- `src/autooffice/docx_next/package/headings.py` (baru)
- `src/autooffice/docx_next/package/sections.py`
- `src/autooffice/docx_next/package/docx.py`
- `src/autooffice/docx_next/engine/pipeline.py`
- `src/autooffice/docx_next/ports.py`
- `src/autooffice/docx_next/config/structure.py` (baru)
- `tools/reference/build.py`
- `src/autooffice/docx_next/data/formats/undip-msi/reference.docx`
- `examples/assignment-single/document.md`
- `examples/proposal-single/document.md`
- `examples/thesis-single/document.md`

### Di luar scope

- Membangun ulang isi sampul dari metadata front matter.
- Menulis ulang bibliografi atau judul `DAFTAR PUSTAKA`; lane ini hanya
  memastikan H1 yang dihasilkan citeproc masuk rentang `back`.
- TOC, daftar tabel/gambar, caption, equation, dan terms.
- Visual paritas Word/LibreOffice; lane ini memverifikasi XML, bukan
  rendering.

## 10. File yang akan berubah saat implementasi

| Berkas | Perubahan |
| --- | --- |
| `src/autooffice/docx_next/filter/sections.py` (baru) | Baca marker role, validasi urutan, ganti `section-break` dengan raw `w:sectPr`, tulis `autooffice-roles`. |
| `src/autooffice/docx_next/filter/headings.py` (baru) | Uppercase H1 body, sisipkan `LineBreak` untuk `BAB_ROMAN`, hormati `.unnumbered`. |
| `src/autooffice/docx_next/filter/__init__.py` | Daftarkan `sections` dan `headings` di awal `TRANSFORMS`. |
| `src/autooffice/docx_next/engine/pipeline.py` | Tambah `--top-level-division=chapter`, injeksi `numbering.body`, baca rencana role, bungkus error role. |
| `src/autooffice/docx_next/ports.py` | Tambah `section_count()` dan `custom_property(name)` pada `PackagePort`. |
| `src/autooffice/docx_next/package/docx.py` | Implementasi `section_count()` dan pembacaan `docProps/custom.xml`. |
| `src/autooffice/docx_next/package/sections.py` | Perbaiki `start=1` per role run, isi properti section yang hilang dari template, validasi urutan role. |
| `src/autooffice/docx_next/package/headings.py` (baru) | Tulis `w:numPr`/`numId=0` untuk H1-H3 berdasarkan role section. |
| `src/autooffice/docx_next/package/verify.py` | Verifikasi `pgSz`/`pgMar`, `pgNumType`, dan heading front/back tanpa numbering. |
| `src/autooffice/docx_next/config/structure.py` (baru) | Loader minimal `structure.yaml`: `body`, `back_matter`, `numbering.body`. |
| `tools/reference/build.py` | Tambah delapan style `Cover*` ke `REQUIRED_STYLE_IDS` dan spec-nya. |
| `src/autooffice/docx_next/data/formats/undip-msi/reference.docx` | Regenerasi dari `tools/reference/build.py`. |
| `examples/*/document.md` | Tambah marker `cover`, `front`, `body`, `back` sesuai tabel 7.2. |
| `tests/docx_next/test_filter_sections.py` (baru) | Marker, urutan, code fence, section-break, rencana role. |
| `tests/docx_next/test_filter_headings.py` (baru) | Uppercase, `w:br`, inline code/link, `.unnumbered`. |
| `tests/docx_next/test_package_headings.py` (baru) | `numId=0` per role. |
| `tests/docx_next/test_pipeline_roles.py` (baru) | Panjang tuple, error mismatch, pembungkusan `PipelineError`. |
| `tests/docx_next/test_package_sections.py` | Kasus role berulang dan `start=1` hanya sekali. |
| `docs/user/document-format.md`, `docs/dev/formats.md`, `docs/dev/docx/sections.md`, `docs/dev/docx/numbering.md` | Dokumentasikan marker, semantik rentang, dan aturan numbering. |

## 11. Reproduksi

Eksperimen dijalankan di
`C:\Users\nioha\AppData\Local\Temp\opencode\roles-spike`. Perintah inti:

```bash
pandoc plain.md --to=docx --top-level-division=chapter -o plain.docx
pandoc cover.md --to=docx --top-level-division=chapter -o cover.docx
pandoc raw.md --to=docx --top-level-division=chapter -o raw.docx
pandoc attrs.md --to=docx --top-level-division=chapter -o attrs.docx
pandoc markers.md --to=json
```

Pemeriksaan XML memakai `zipfile` dan `lxml`, misalnya:

```python
import zipfile

xml = zipfile.ZipFile("cover.docx").read("word/document.xml").decode()
print(xml.count("<w:sectPr>"), "section-break" in xml)
```

Percobaan package memakai Python 3.15.2 dari `uv run`:

```bash
uv run python - <<'PY'
from autooffice.docx_next.package import DocumentPackage, apply_sections, iter_sections
from autooffice.docx_next.package.docx import W

package = DocumentPackage.load("multi.docx")
apply_sections(package, ("cover", "body", "body", "body"))
for section in iter_sections(package):
    pg = section.sect_pr.find(W + "pgNumType")
    print(section.index, pg.get(W + "fmt") if pg is not None else None,
          pg.get(W + "start") if pg is not None else None)
PY
```

Build engine baru pada dokumen dua H1 juga dilakukan di direktori sementara
dengan `uv run autooffice build ... --engine next --target docx`; hasilnya
satu `w:sectPr`.

## 12. Yang tidak terverifikasi

- Rendering visual di Microsoft Word atau LibreOffice. Semua bukti adalah
  XML dan AST, bukan halaman tercetak.
- Paritas visual style `Cover*` setelah style itu ditambahkan ke reference
  baru. Nilai pastinya harus dibandingkan dengan reference lama dan snapshot
  build.
- Perilaku Pandoc selain 3.13. Minimum versi yang didukung belum diuji di
  sini.
- Kemunculan H1 `DAFTAR PUSTAKA` pada engine baru. Engine baru belum
  menginjeksi `reference-section-title`; snapshot lama memakainya. Lane
  implementasi harus memastikan H1 itu ada agar rencana `back` dan paritas
  section tetap 13/7/5.
- Penanganan `{-}` pada H1 body di tengah dokumen. Filter dapat menghormati
  class itu untuk uppercase, tetapi package pass belum punya jalur untuk
  meneruskan status unnumbered selain role section.
