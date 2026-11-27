# Engine DOCX

Engine DOCX membangun satu berkas `.docx` dari satu `document.md`. Sumber
tunggalnya adalah Markdown dan front matter; tidak ada berkas konfigurasi
tampilan terpisah. Pandoc mengubah Markdown menjadi DOCX mentah, satu filter
Python mengubah AST, lalu satu package pass berbasis `lxml` menyelesaikan
section, numbering, verifikasi, dan penyimpanan.

## Daftar Isi

- [Alur build](#alur-build)
- [Tanggung jawab modul](#tanggung-jawab-modul)
- [Peran section](#peran-section)
- [Filter Pandoc](#filter-pandoc)
- [Metadata terkurasi](#metadata-terkurasi)
- [Front matter](#front-matter)
- [Reference dan numbering](#reference-dan-numbering)
- [Package dan idempotensi](#package-dan-idempotensi)
- [Urutan commit output](#urutan-commit-output)
- [Aset sitasi](#aset-sitasi)
- [Manifest](#manifest)
- [Determinisme](#determinisme)
- [Batas dan error](#batas-dan-error)

## Alur build

```text
document.md
  -> read_document + validate_front_matter
  -> validate_markdown (caption, alt text, urutan heading body)
  -> render PlantUML ke workspace (PNG) dan hitung teks materialized
  -> buang front matter dan materialisasi <!-- section-break -->
  -> tulis Markdown materialized sekali
  -> tulis metadata Pandoc terkurasi
  -> stage citation.csl dan references.bib ke workspace
  -> pandoc --to=docx --top-level-division=chapter
            --reference-doc=reference.docx
            --filter autooffice-pandoc-filter
            --metadata-file=<sementara>
  -> DocumentPackage.load(<stem>.pandoc.docx)
  -> apply_heading_numbering
  -> apply_sections(roles)
  -> verify_or_raise
  -> save DOCX ke berkas sementara di direktori output
  -> bangun build.json dari DOCX sementara dengan path final
  -> os.replace manifest, lalu os.replace DOCX
  -> rollback manifest bila commit DOCX gagal
```

Pipeline ada di `src/autooffice/docx/engine/pipeline.py`. Workspace
`<stem>.build` menyimpan Markdown materialized, PNG PlantUML, dan aset sitasi
bertanda nama tetap. Pipeline menghapus workspace di blok `finally` kecuali
`keep=True`. Intermediate `<stem>.pandoc.docx` selalu ditulis pipeline di
direktori output; CLI yang menghapusnya setelah build kecuali `--keep`. `<stem>`
adalah stem nama DOCX output, yaitu `report_name` untuk build CLI.

## Tanggung jawab modul

| Modul | Tanggung jawab |
| --- | --- |
| `config/schema.py` | Validasi front matter, label caption, judul daftar, `toc`, `heading_numbering`, dan `glossary`. |
| `config/resolve.py` | Resolusi `reference.docx` dari id `format`; default `undip-msi`. |
| `document.py` | Baca UTF-8, pisahkan front matter YAML, dan sediakan body Markdown. |
| `validate/` | Caption tabel, alt text gambar, marker tabel, dan urutan heading body. |
| `plantuml/` | Ekstraksi fence PlantUML, render PNG, cache, dan materialisasi Markdown. |
| `engine/metadata.py` | Kurasi metadata Pandoc dan pemisahan front matter dari body. |
| `engine/section_break.py` | Ganti `<!-- section-break -->` dengan raw OpenXML `w:sectPr`. |
| `engine/assets.py` | Resolusi dan staging `citation.csl` serta `references.bib`. |
| `engine/manifest.py` | Manifest `build.json`, hash sha256, validasi, dan tulis atomik. |
| `paths.py` | Satu sumber nama intermediate `<stem>.pandoc.docx` untuk pipeline dan CLI. |
| `filter/` | Transformasi AST murni lewat entry point `autooffice-pandoc-filter`. |
| `package/` | Satu package pass: `DocumentPackage`, section, footer, field, footnote, verifikasi, simpan atomik. |
| `numbering.py` | Satu sumber mode `heading_numbering`, metadata filter, dan `numId`. |

## Peran section

Marker `<!-- section: cover|front|body|back -->` membuka rentang peran. Marker
berlaku sampai marker berikutnya. Setiap Heading 1 dan setiap
`<!-- section-break -->` di luar code fence menambah satu section. Tanpa marker,
semua section berperan `body`.

Peran menentukan nomor halaman, footer, dan nomor bab:

- `cover` tanpa nomor halaman;
- `front` memakai angka Romawi kecil mulai dari 1;
- `body` memakai angka Arab mulai dari 1, dengan `titlePg`;
- `back` memakai angka Arab tanpa reset.

`apply_sections` mencocokkan jumlah section DOCX dengan rencana peran. Jumlah
yang tidak cocok melempar `PIPELINE-ROLES` dan menggagalkan build.

## Filter Pandoc

Entry point `autooffice-pandoc-filter` membaca satu dokumen JSON Pandoc dari
stdin dan menulis satu dokumen JSON ke stdout tanpa menyentuh filesystem.
Registry menjalankan transformasi dengan urutan tetap:

1. `captions` menulis label, angka bab Arab literal, dan field `SEQ` pada
   caption tabel isi/gambar; tabel layout tidak dinomori dan teks pendampingnya
   dibiarkan. Ordinal direset pada setiap Heading 1, sedangkan nomor bab hanya
   naik pada Heading 1 body.
2. `tables` membungkus paragraf sel header dengan style `TableHeader` dan sel
   body dengan `TableCell`, `TableCellRight`, atau `TableCellCenter` mengikuti
   perataan kolom; sel non-paragraf dibiarkan. Tabel yang didahului marker
   `<!-- tabel-transparan -->` memakai `tblStyle` `TableLayout` tanpa border
   dan tanpa style peran sel. Batasan: sel yang berisi list, code block, atau
   figure tidak mendapat style peran dan perataan kolom karena `w:pStyle` hanya
   berlaku pada paragraf; memperbaikinya butuh package pass setelah render yang
   dilarang. Display math berbentuk `Para [Math]` sehingga tetap mendapat style
   peran.
3. `toc` mengganti marker `<!-- daftar-isi -->` dengan judul `TOCHeading` dan
   satu field `TOC`.
4. `equations` menulis angka bab Arab literal dan field `SEQ` pada persamaan
   display dengan reset ordinal pada setiap Heading 1; nomor bab hanya naik
   pada Heading 1 body. Transformasi hanya menyentuh `Para`/`Plain` top-level
   dengan satu `DisplayMath` dan `Div` bergaya `Equation`; display math di
   dalam blockquote, sel tabel, figure, atau catatan tidak diberi nomor.
5. `lists` mengganti marker daftar dengan `TOC \c` untuk tabel isi/gambar/
   persamaan, serta `TC` dan `TOC \f` untuk lampiran. Caption tabel layout tidak
   mendapat `SEQ` sehingga tidak masuk daftar.
6. `terms` membungkus istilah glosarium dengan style `ForeignTerm` hanya pada
   section berperan `body` dan `back`; di dalamnya, prosa dan footnote
   diproses, sedangkan sel tabel dilewati. Div daftar pustaka citeproc
   (`id="refs"`, class `csl-bib-body`) dilewati. Cover, front matter, dan TOC
   dilewati.
7. `frontmatter` meng-uppercase Heading 1 body dan menambah `w:br` pada mode
   `bab_roman`.

Pengujian Word 16 pada bab kedua mode `bab_roman` (`BAB II`): `STYLEREF 1 \s`
menghasilkan `II`, `\n`, `\r`, dan `\w` menghasilkan `BAB II`, sedangkan
`\s \* Arabic`, `\s \* ARABIC`, dan `\s \* MERGEFORMAT` tetap `II`. Tidak ada
switch yang menghasilkan `2`, sehingga angka bab caption ditulis literal Arab
oleh engine dan hanya nomor urutnya yang menjadi field `SEQ`.

Glosarium dibaca dari `terms.txt` di samping `document.md`; kunci front matter
`glossary` dapat menunjuk berkas lain. Formatnya satu istilah per baris, UTF-8,
komentar `#`, baris kosong diabaikan, spasi tepi dipangkas, dan duplikat casefold
ditolak dengan `TERMS-DUPLICATE`. Filter membungkus istilah dengan style
`ForeignTerm` hanya pada section berperan `body` dan `back`; prosa dan footnote
diproses, sedangkan sel tabel, cover, front matter, TOC, code span, blok kode,
math, link, heading, caption, dan span `ForeignTerm` yang sudah ada dilewati
sehingga transformasi idempoten. Tidak ada marker istilah, review file, atau flag
CLI khusus.

Filter tidak menghitung bab dari front matter atau back matter. Nomor bab hanya
naik pada Heading 1 berperan `body`. Caption dan persamaan memakai rencana peran
yang sama. TOC dan daftar diposisikan oleh marker masing-masing.

## Metadata terkurasi

Pipeline tidak menyerahkan seluruh front matter ke Pandoc. Metadata yang
diteruskan hanya `captions`, `titles`, `lang`, dan `foreign_terms`. Status TOC,
rencana peran, dan mode numbering dikirim sebagai metadata internal
`autooffice-toc`, `autooffice-roles`, dan `autooffice-numbering-body`.

Kunci identitas dan konfigurasi engine seperti `title`, `author`, `date`,
`format`, `structure`, `report_name`, `bibliography`, dan `csl` tidak menjadi
metadata Pandoc. `--csl`, `--bibliography`, dan `--citeproc` dikirim sebagai
argumen eksplisit. `titles.bibliography` menjadi `reference-section-title`.

## Front matter

Kunci yang dikenal skema:

| Kelompok | Kunci |
| --- | --- |
| Metadata dokumen | `title`, `subtitle`, `author`, `nim`, `lecturer`, `lecturer_label`, `course`, `institution`, `faculty`, `year`, `date`, `lang`, `structure`, `format`, `bibliography`, `csl`, `report_name`, `preface`, `abstract_id`, `abstract_en`, `keywords`, `keywords_en` |
| Perilaku | `glossary`, `captions`, `titles`, `toc`, `heading_numbering` |

`report_name` wajib untuk CLI dan menjadi nama berkas output. `title` dan
`author` hanya divalidasi sebagai metadata yang dikenal; keduanya tidak
memengaruhi tata letak dan tidak ditulis ke `docProps/core.xml`. `structure`
diterima sebagai metadata, tetapi engine tidak membacanya. Kunci asing ditolak
dengan `CONFIG-UNKNOWN-KEY`.

## Reference dan numbering

`reference.docx` adalah satu-satunya sumber tampilan. Berkas yang dipakai build
berada di `src/autooffice/docx/data/formats/undip-msi/reference.docx` dan
dibangun oleh `tools/reference/build.py` dari `tools/reference/base.docx`.
Edit langsung di Word bukan sumber; `tools/reference/check_ref.py` dan
`tests/tools/test_reference_build.py` mendeteksi drift. Katalog yang dapat
dibaca dihasilkan oleh `tools/reference/catalog.py` ke
`docs/format/reference-catalog.md`.

`heading_numbering` memilih definisi numbering yang sudah dipaketkan di
reference. Nilai, format, dan `numId` tiap mode ada di
[kontrak DOCX](../contracts/docx.md#reference-dan-numbering); panduan penulis
ada di [document-format](../user/document-format.md#heading-dan-penomoran).

Package pass hanya menulis `w:numPr` pada style `Heading1` sampai `Heading3`.
Teks nomor tidak ditulis ke naskah; Word menghitungnya dari `numbering.xml`.

## Package dan idempotensi

`DocumentPackage` menyimpan byte asli setiap part, pohon XML yang sudah
di-parse untuk part yang dimutasi, dan relationship per part. Operasi publiknya
`load`, `save`, `xml`, `set_xml`, `touch`, `part_bytes`, `has_part`, dan
`relationships`.

- `xml(name)` mem-parse part dan menyimpan pohonnya.
- `touch(name)` menandai part berubah dengan flag `dirty`.
- `set_xml(name, root)` mengganti isi part dan langsung menandainya dirty.
- `part_bytes(name)` mengembalikan byte hasil serialisasi untuk part dirty,
  atau byte asli untuk part yang tidak dirty.
- `save` menulis ZIP secara deterministik: `[Content_Types].xml` lebih dulu,
  entri lain diurutkan, timestamp tetap 1980-01-01, lalu berkas tujuan diganti
  dengan `os.replace`.

Pipeline memanggil `load` sekali setelah Pandoc dan `save` sekali ke berkas
sementara di direktori output. Semua mutasi section, footer, field, footnote,
dan numbering terjadi di memori sebelum save. `verify_package` memeriksa
`docProps/custom.xml` dan `docProps/core.xml`, style dan section yang dirujuk,
keseimbangan field, field `SEQ` caption/persamaan, switch `TOC`, serta
konsistensi footnote. Verifikasi ini read-only; pelanggaran menggagalkan build
dan tidak memperbaiki nilai.

### Part yang lazim berubah

| Part | Yang mengubah |
| --- | --- |
| `word/document.xml` | Pandoc dan filter (isi, caption, TOC, field `SEQ`/`TC`), lalu `apply_sections` untuk `w:sectPr` dan referensi footer. |
| `word/styles.xml` | `apply_heading_numbering` menulis `w:numPr` pada `Heading1`-`Heading3`. |
| `word/numbering.xml` | Dibaca dari `reference.docx`; definisi numbering tidak ditulis ulang. |
| `word/footnotes.xml` | Pandoc dan filter `terms`; package memverifikasi referensi footnote. |
| `word/footer*.xml` | `apply_sections` membuat atau menulis footer sesuai peran section. |
| `word/_rels/document.xml.rels` | `apply_sections` saat menambahkan relationship footer. |
| `[Content_Types].xml` | `apply_sections` saat menambahkan content type footer. |

## Urutan commit output

DOCX dan `build.json` diperlakukan sebagai satu pasangan output:

1. Package menyimpan DOCX ke berkas sementara di direktori output.
2. Manifest dibangun dari byte DOCX sementara, tetapi mencatat path final.
3. Manifest ditulis ke berkas sementara, dibaca ulang, lalu divalidasi
   terhadap hash DOCX sementara.
4. Manifest di-commit dengan `os.replace` lebih dulu, baru DOCX.
5. Kegagalan manifest menghapus DOCX sementara dan tidak menyentuh output
   lama.
6. Kegagalan commit DOCX memulihkan manifest lama byte-identik atau menghapus
   manifest baru. DOCX lama tidak disentuh.

Ini adalah **commit berurutan dengan rollback, bukan satu transaksi atomik**.
Tidak ada marker transaksi; proses yang berhenti tepat di antara dua
`os.replace` dapat meninggalkan manifest baru dengan DOCX lama sampai build
berikutnya menimpanya. Kegagalan rollback dilaporkan sebagai state output
tidak konsisten.

Satu direktori output hanya boleh dipakai satu build pada satu waktu. Workspace
`<stem>.build`, intermediate `<stem>.pandoc.docx`, dan pasangan final
DOCX/manifest dipakai bersama tanpa lock; build paralel ke direktori yang sama
dapat saling menimpa.

## Aset sitasi

Pipeline meresolusi `csl` dan `bibliography` untuk memeriksa keberadaan, lalu
menyalin aset lokal ke workspace dengan nama tetap `citation.csl` dan
`references.bib`. Workspace berada di urutan paling depan `--resource-path`,
diikuti direktori dokumen dan direktori format reference; direktori asal aset
sitasi tidak ditambahkan sebagai entri terpisah. URL `http`/`https` tidak
disalin dan dikirim apa adanya.

Pandoc menulis nama berkas `csl` ke `docProps/custom.xml`. Properti
`bibliography` di part itu tercatat kosong, bukan path aset. Dengan nama yang
dikendalikan pipeline, `custom.xml` tidak memuat lokasi checkout dan package
pass tidak menulis ulang part itu. `verify_package` tetap memeriksa
`docProps/custom.xml` dan `docProps/core.xml`; nilai yang tampak seperti path
absolut menggagalkan build dengan `PACKAGE-ABSOLUTE-PATH` beserta nama properti
dan nilainya, bukan diperbaiki diam-diam.

## Manifest

Manifest ditulis ke `<direktori output>/build.json`. Skemanya stabil:

```json
{
  "schema_version": 1,
  "input": {"path": "../document.md", "sha256": "<64 hex>"},
  "output": {"path": "Tugas.docx", "sha256": "<64 hex>"},
  "tools": {"pandoc": "3.13"},
  "duration_ms": {"pandoc": 1200, "package": 80},
  "warnings": []
}
```

Hash dihitung dari byte nyata; `output.path` menunjuk lokasi final sedangkan
hash boleh dihitung dari DOCX sementara. Manifest tidak memuat timestamp atau
jumlah halaman. Manifest di-commit lebih dulu, lalu DOCX; kegagalan commit DOCX
memicu rollback manifest sesuai urutan di atas.

## Determinisme

Pipeline memanggil Pandoc dengan environment yang memuat
`SOURCE_DATE_EPOCH=1577836800` (2020-01-01T00:00:00Z). Nilai ini dipasang
terakhir sehingga override pemanggil tidak dapat mengembalikan ketergantungan
pada jam dinding. Pandoc memakai nilai itu untuk `dcterms:created`,
`dcterms:modified`, dan timestamp entri ZIP. Render PlantUML memakai nilai yang
sama, dan cache key-nya ikut memuat nilai itu.

Dengan input, reference, opsi, dan versi alat yang sama, byte DOCX dan hash
`build.json` dapat dibandingkan antar mesin dan antar waktu. Manifest mencatat
versi Pandoc di `tools.pandoc`; versi PlantUML tidak dicatat di manifest.
Perubahan versi PlantUML dapat mengubah PNG dan DOCX, tetapi tidak muncul di
`tools` atau warnings manifest.

## Batas dan error

`PipelineError` adalah turunan `DocxNextError`, bukan `AutoOfficeError`.
Pemanggil API engine harus menangkap `DocxNextError`, termasuk `PipelineError`,
`ConfigError`, dan `FilterError`. Kegagalan `PackageError` dibungkus menjadi
`PipelineError` dengan kode aslinya di batas pipeline, misalnya `PACKAGE-OPEN`,
`PACKAGE-NUMBERING`, `PACKAGE-VERIFY`, dan `PACKAGE-SAVE`. Kegagalan staging
aset sitasi memakai `PIPELINE-ASSET`.

- Tidak ada Word, COM, `pywin32`, atau target PDF. Field native diisi pengguna
  dengan Ctrl+A lalu F9; daftar `TOC \c` perlu References -> Update Table.
- Filter tidak membuka berkas dan tidak menulis stdout selain JSON.
- Part DOCX di luar yang dimutasi tetap byte-identik.
- Kode error yang sering muncul: `CONFIG-UNKNOWN-KEY`, `CONFIG-TYPE`,
  `CAPTION-CONFIG`, `CAPTION-TEXT-PREFIX`, `TOC-MARKER-MISSING`,
  `TOC-MARKER-UNEXPECTED`, `TERMS-DUPLICATE`, `PIPELINE-PANDOC`,
  `PIPELINE-ROLES`, `PIPELINE-ASSET`, `PACKAGE-ABSOLUTE-PATH`,
  `PACKAGE-VERIFY`, `PIPELINE-COMMIT`, dan `MANIFEST-WRITE`.

Kontrak perilaku ada di [contracts/docx.md](../contracts/docx.md). Cara
menjalankan tes ada di [testing.md](testing.md).
