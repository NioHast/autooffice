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
- [Manifest](#manifest)
- [Determinisme](#determinisme)
- [Batas dan error](#batas-dan-error)

## Alur build

```text
document.md
  -> read_document + validate_front_matter
  -> validate_markdown (caption, alt text, urutan heading body)
  -> render PlantUML ke workspace (Markdown materialized + PNG)
  -> buang front matter dan materialisasi <!-- section-break -->
  -> tulis metadata Pandoc terkurasi
  -> pandoc --to=docx --top-level-division=chapter
            --reference-doc=reference.docx
            --filter autooffice-pandoc-filter
            --metadata-file=<sementara>
  -> DocumentPackage.load(<stem>.pandoc.docx)
  -> apply_heading_numbering
  -> apply_sections(roles)
  -> verify_or_raise
  -> save(<report_name>.docx)
  -> build.json
```

Pipeline ada di `src/autooffice/docx/engine/pipeline.py`. Workspace
`<stem>.build` menyimpan Markdown materialized dan PNG PlantUML. Pipeline
menghapus workspace di blok `finally` kecuali `keep=True`. Intermediate
`<stem>.pandoc.docx` selalu ditulis pipeline di direktori output; CLI yang
menghapusnya setelah build kecuali `--keep`. `<stem>` adalah stem nama DOCX
output, yaitu `report_name` untuk build CLI.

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
| `engine/manifest.py` | Manifest `build.json`, hash sha256, validasi, dan tulis atomik. |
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

1. `captions` menulis label dan nomor `bab.urut` pada caption tabel/gambar.
2. `toc` mengganti marker `<!-- daftar-isi -->` dengan judul `TOCHeading` dan
   satu field `TOC`.
3. `equations` memberi nomor `(bab.n)` pada persamaan display.
4. `lists` mengganti marker daftar dan menulis field `TC` serta `TOC \f`.
5. `terms` membungkus istilah glosarium dengan style `ForeignTerm` hanya pada
   section berperan `body` dan `back`; di dalamnya, prosa dan footnote
   diproses, sedangkan sel tabel dilewati. Div daftar pustaka citeproc
   (`id="refs"`, class `csl-bib-body`) dilewati. Cover, front matter, dan TOC
   dilewati.
6. `frontmatter` meng-uppercase Heading 1 body dan menambah `w:br` pada mode
   `bab_roman`.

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
reference:

| Nilai | Heading 1 | Heading 2 | Heading 3 | `numId` |
| --- | --- | --- | --- | --- |
| `bab_roman` (default) | `BAB I` | `1.1.` | `1.1.1.` | 1 |
| `arabic_dotted` | `1.` | `1.1.` | `1.1.1.` | 2 |

Package pass hanya menulis `w:numPr` pada style `Heading1` sampai `Heading3`.
Teks nomor tidak ditulis ke naskah; Word menghitungnya dari `numbering.xml`.

## Manifest

Manifest ditulis ke `<direktori output>/build.json` setelah DOCX tersimpan.
Skemanya stabil:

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

Hash dihitung dari byte nyata. Manifest tidak memuat timestamp atau jumlah
halaman. Penulisan atomik; kegagalan tulis melempar `MANIFEST-WRITE` dan
menggagalkan build, sedangkan DOCX yang sudah tersimpan tidak dihapus.

## Determinisme

Pipeline memanggil Pandoc dengan environment yang memuat
`SOURCE_DATE_EPOCH=1577836800` (2020-01-01T00:00:00Z). Nilai ini dipasang
terakhir sehingga override pemanggil tidak dapat mengembalikan ketergantungan
pada jam dinding. Pandoc memakai nilai itu untuk `dcterms:created`,
`dcterms:modified`, dan timestamp entri ZIP. Render PlantUML memakai nilai yang
sama, dan cache key-nya ikut memuat nilai itu.

Dengan input, reference, opsi, dan versi alat yang sama, byte DOCX dan hash
`build.json` dapat dibandingkan antar mesin dan antar waktu. Perubahan versi
Pandoc atau PlantUML tetap dapat mengubah output dan tercatat di `tools` atau
warnings manifest.

## Batas dan error

- Tidak ada Word, COM, `pywin32`, atau target PDF. Field native diisi pengguna
  dengan Ctrl+A lalu F9.
- Filter tidak membuka berkas dan tidak menulis stdout selain JSON.
- Part DOCX di luar yang dimutasi tetap byte-identik.
- Kode error yang sering muncul: `CONFIG-UNKNOWN-KEY`, `CONFIG-TYPE`,
  `CAPTION-CONFIG`, `CAPTION-TEXT-PREFIX`, `TOC-MARKER-MISSING`,
  `TOC-MARKER-UNEXPECTED`, `TERMS-DUPLICATE`, `PIPELINE-PANDOC`,
  `PIPELINE-ROLES`, `PACKAGE-VERIFY`, dan `MANIFEST-WRITE`.

Kontrak perilaku ada di [contracts/docx.md](../contracts/docx.md). Cara
menjalankan tes ada di [testing.md](testing.md).
