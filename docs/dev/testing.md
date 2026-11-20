# Testing

Dokumen ini menjelaskan cara menjalankan tes dan suite mana yang menjaga
perilaku engine DOCX. Untuk prinsip memilih kasus test, lihat
[test-quality.md](test-quality.md).

## Daftar Isi

- [Gerbang lokal](#gerbang-lokal)
- [Peta suite](#peta-suite)
- [Tes engine DOCX](#tes-engine-docx)
- [Harness konformasi](#harness-konformasi)
- [Korpus parity DOCX](#korpus-parity-docx)
- [Fixture dan fake](#fixture-dan-fake)
- [Marker](#marker)
- [Batas offline](#batas-offline)

## Gerbang lokal

Jalankan gate dari akar repo sebelum commit:

```bash
uv run python tools/quality/gate.py
```

Gate menjalankan Ruff format, Ruff check, mypy, lint-imports, gen-docs,
doc-refs, removed-features, pytest dengan coverage, coverage policy, lock check,
docs checker, test-quality checker, no-legacy, Python style, identifiers,
source-style, kontrak kode, simetri schema, display literals, complexity, filter
contract, dan lane contracts. Gate berhenti pada kegagalan pertama dan tidak memanggil Word,
PowerPoint, Google live, atau jaringan.

Untuk membaca temuan test quality tanpa menjalankan gate:

```bash
uv run python tools/quality/check_tests.py
```

## Peta suite

| Path | Isi |
| --- | --- |
| `tests/docx/test_filter_*.py` | Transformasi AST: caption, TOC, daftar, persamaan, istilah, heading, metadata. |
| `tests/docx/test_pipeline_*.py` | Urutan build, peran section, metadata Pandoc, section break. |
| `tests/docx/test_package_*.py` | `DocumentPackage`, section, field, numbering, roundtrip. |
| `tests/docx/test_manifest.py` | Skema `build.json`, hash, tulis atomik. |
| `tests/docx/test_validate_stage.py` | Caption tabel, alt text, marker, urutan heading. |
| `tests/docx/test_plantuml_stage.py` | Ekstraksi, render, cache, dan materialisasi PlantUML. |
| `tests/docx/test_numbering_modes.py` | Mode `bab_roman` dan `arabic_dotted`. |
| `tests/formats/` | Harness konformasi keluaran per fixture format. |
| `tests/cli/` | Parser, target, output, build Markdown/deck, doctor, filter entry point. |
| `tests/deck/`, `tests/design/` | Model, layout, chart, copy, transkrip, renderer PPTX, token. |
| `tests/google/` | Auth, Drive, Sheets, Slides, state, dan fake contract. |
| `tests/performance/` | Deck besar dengan marker `slow`. |
| `tests/property/` | Property test schema, key, layout, dan chart. |
| `tests/tools/` | Checker quality dan builder reference. |

Perintah yang sering dipakai:

```bash
uv run pytest tests/docx -q
uv run pytest tests/cli -q
uv run pytest tests/docx/test_filter_toc.py -q
uv run pytest tests/formats -q
uv run pytest -m "not slow" -q
```

## Tes engine DOCX

- `tests/docx/test_pipeline_skeleton.py` menjaga urutan
  `read -> validate -> plantuml -> pandoc -> package -> manifest`, perintah
  Pandoc, metadata, dan pembersihan workspace.
- `tests/docx/test_pipeline_roles.py` menjaga rencana peran section, jumlah
  section, dan error `PIPELINE-ROLES`.
- `tests/docx/test_pipeline_section_break.py` menjaga materialisasi
  `<!-- section-break -->` menjadi raw `w:sectPr`.
- `tests/docx/test_pipeline_metadata.py` menjaga metadata yang diteruskan ke
  Pandoc dan yang sengaja tidak diteruskan.
- `tests/docx/test_package_roundtrip.py` menjaga satu load/save, part yang tidak
  disentuh, dan simpan atomik.
- `tests/docx/test_manifest.py` menjaga schema version, hash nyata, dan
  kegagalan tulis yang tidak merusak manifest lama.
- `tests/docx/test_filter_entry.py` menjaga entry point
  `autooffice-pandoc-filter`: satu JSON masuk, satu JSON keluar, diagnostik di
  stderr.

Tes yang membutuhkan Pandoc memakai executable nyata dari `PATH` atau runner
palsu pada level unit. Tes tidak memanggil Word atau mengisi field secara
otomatis.

## Harness konformasi

`tests/formats/test_conformance.py` membangun fixture `document.md` lewat
`run_pipeline`, lalu membandingkan hasil dengan oracle yang dihitung langsung
dari Markdown dan `terms.txt`. Oracle tidak memanggil helper filter, sehingga
tidak mewarisi bug implementasi. Cakupan pemeriksaan meliputi style, caption,
TOC, daftar, persamaan, istilah, footnote, sitasi, section, geometri halaman,
dan manifest.

## Korpus parity DOCX

`tools/parity/corpus/` menyimpan dokumen Markdown kecil, contoh nyata, dan
snapshot DOCX untuk membandingkan hasil pipeline. Snapshot dibaca dari DOCX
final, bukan dari state renderer atau maksud build.

### Lokasi dan perintah

| Path | Isi |
| --- | --- |
| `tools/parity/corpus/docs/` | Delapan dokumen uji dan aset gambar. |
| `tools/parity/corpus/errors/` | Fixture negatif di luar delapan dokumen uji. |
| `tools/parity/corpus/real.json` | Daftar tiga contoh nyata beserta path `document.md`. |
| `tools/parity/corpus/snapshot.py` | Pembangun snapshot DOCX. |
| `tools/parity/corpus/snapshots/` | Snapshot JSON hasil build. |

Snapshot dibangun dengan pipeline DOCX yang sedang berjalan:

```bash
uv run python tools/parity/corpus/snapshot.py
uv run python tools/parity/corpus/snapshot.py --check
```

Mode `--check` membangun ulang snapshot di direktori sementara, lalu
membandingkannya dengan `snapshots/` tanpa menulis ke repo. Bila PlantUML
dipakai, isi `AUTOOFFICE_PLANTUML` dan `AUTOOFFICE_JAVA` dengan executable
lokal; jangan menulis path mesin di snapshot atau dokumen.

### Dokumen uji

Sebagian besar dokumen menguji satu aturan; `08-campuran.md` menggabungkan
tabel, gambar, dan blok kode. Tujuh dokumen menghasilkan DOCX. Dokumen nomor 4
menguji kegagalan urutan heading body dan tidak menghasilkan DOCX.

| Berkas | Aturan | Hasil snapshot |
| --- | --- | --- |
| `01-tabel-header-only.md` | Tabel dengan baris header saja dan caption bawah. | Satu tabel, caption `Tabel 1.1 Data header-only`. |
| `02-caption-prefix.md` | Caption ditulis sebagai judul saja tanpa label dan nomor. | Caption `Tabel 1.1 Data responden` dan `Gambar 1.1 Kotak`; prefix ditulis filter. |
| `03-dua-tabel-caption-atas.md` | Dua tabel berurutan dengan caption atas. | Dua tabel, caption `Tabel 2.1 Data pertama` dan `Tabel 2.2 Data kedua`. |
| `04-tanpa-heading-1.md` | Dokumen tanpa Heading 1. | Build berhenti dengan `CFG-BODY-ORDER`; tidak ada DOCX dan hash DOCX bernilai `null`. |
| `05-footnote-istilah-asing.md` | Footnote berisi istilah asing. | Dua footnote gaya `FootnoteText`; istilah asing `machine learning` dan `transfer learning` tetap utuh. |
| `06-persamaan-nomor-bab.md` | Persamaan tampil dan nomor per bab. | Dua persamaan tampil dengan nomor `(1.1)` dan `(2.1)`. |
| `07-lampiran.md` | Lampiran pada struktur tesis. | Tujuh section; heading `Lampiran 1 Data Dictionary` dan `Lampiran 2 Kuesioner`; caption `Tabel 5.1 Kamus data lampiran`. |
| `08-campuran.md` | Tabel, gambar, dan blok kode dalam satu dokumen. | Satu tabel data, satu gambar, dan satu blok kode paragraf `SourceCode` (`in_table: false`); caption `Tabel 2.1 Hasil pengujian` dan `Gambar 2.1 Diagram kotak`. |

Dokumen `02-caption-prefix.md` memakai caption judul-saja. Prefix label dan
nomor di caption sumber ditolak dengan `CAPTION-TEXT-PREFIX` dan diuji terpisah
di `errors/caption-prefix.md`. Label Inggris `Table` diuji di
`errors/table-prefix-english.md`.

### Contoh nyata

[`real.json`](../../tools/parity/corpus/real.json) berisi `thesis-single`,
`proposal-single`, dan `assignment-single` beserta path `document.md` relatif
terhadap akar repo. Snapshot contoh memakai nama `example-<id>.json`. Build
memakai salinan direktori di tempat sementara, sehingga artefak build tidak
ditulis ke repo.

### Isi snapshot

Setiap snapshot memakai `schema_version: 1` dan memuat:

| Kunci | Isi |
| --- | --- |
| `document` | Snapshot korpus memakai path relatif terhadap `tools/parity/corpus/`; snapshot contoh nyata memakai path relatif terhadap akar repo. |
| `source_sha256` | SHA-256 berkas Markdown. |
| `build` | `{"status": "ok"}` atau status error beserta `exit_code`, `error_code`, dan pesan tanpa path sementara. |
| `docx_sha256` | SHA-256 DOCX hasil build, atau `null` bila build gagal. |
| `docx_file` | Nama berkas DOCX, atau `null` bila build gagal. |
| `paragraph_count` | Jumlah paragraf body, termasuk paragraf di dalam tabel. |
| `table_count` | Jumlah elemen `w:tbl` pada body. Blok kode menjadi paragraf `SourceCode` dengan `in_table: false`, bukan tabel. |
| `caption_count` | Jumlah paragraf bergaya `TableCaption` atau `ImageCaption`. |
| `captions` | Teks caption sesuai urutan dokumen. |
| `paragraphs` | Daftar paragraf body. |
| `sections` | Daftar `w:sectPr` sesuai urutan dokumen. |
| `footnotes` | Daftar catatan kaki selain footnote pemisah. |

Lokasi nyatanya `tools/parity/corpus/docs/01-tabel-header-only.md` untuk
snapshot korpus dan `examples/thesis-single/document.md` untuk snapshot contoh;
nilai `document` memakai basis direktori masing-masing.

Paragraf memuat `index`, `style`, `text`, `jc`, `spacing`, `ind`, `fields`, dan
`in_table`. Nilai `text` adalah gabungan `w:t` dan `m:t` sesuai urutan dokumen,
sehingga teks persamaan OMML ikut terbaca. `w:br` dan `w:cr` menjadi newline,
sedangkan tab pada run menjadi karakter tab. Instruksi field tidak masuk ke
`text`. Nilai `spacing` dan `ind` adalah atribut OOXML apa adanya, atau `null`
bila elemen tidak ada. Nilai `fields` adalah instruksi field dari `w:instrText`
dan `w:fldSimple`, dengan spasi dirapatkan.

Section memuat `index`, `pgSz`, `pgMar`, `pgNumType`, `titlePg`, dan
`footer_references`; referensi footer memuat `type`, `id`, dan `target` part
yang sudah diselesaikan dari relationship `document.xml`. Footnotes memuat
`id`, `style`, dan `text`; footnote dengan id `0` dan `-1` dilewati karena
merupakan footnote pemisah.

Contoh: snapshot `01-tabel-header-only` memuat `paragraph_count: 13`,
`table_count: 1`, dan `captions: ["Tabel 1.1 Data header-only"]`. Snapshot error
memakai bentuk yang sama; kunci yang bergantung pada DOCX bernilai `null` atau
daftar kosong, dan `build` memuat `status`, `exit_code`, `error_code`, serta
pesan yang sudah dibersihkan dari path sementara.

### Kegagalan yang diharapkan

| Berkas | Kode | Alasan |
| --- | --- | --- |
| `tools/parity/corpus/docs/04-tanpa-heading-1.md` | `CFG-BODY-ORDER` | Dokumen tidak memiliki Heading 1, sehingga urutan `body` tidak terpenuhi. |
| `tools/parity/corpus/errors/caption-prefix.md` | `CAPTION-TEXT-PREFIX` | Caption sumber sudah memuat label dan nomor; judul wajib tanpa prefix. |
| `tools/parity/corpus/errors/table-prefix-english.md` | `CAPTION-TEXT-PREFIX` | Caption body memakai label dan nomor Inggris `Table 1.1`. |

Ketiganya dicatat di `snapshot.py` pada `EXPECTED_FAILURES`. Fixture
`errors/caption-prefix.md` dibangun agar filter `CAPTION-TEXT-PREFIX` teruji;
snapshot-nya tidak memiliki `docx_sha256`. Build yang tiba-tiba berhasil atau
gagal dengan kode lain membuat skrip berhenti dengan kode keluar 2.

### Batasan snapshot

- Tidak ada jumlah halaman: penghitungan memerlukan Word atau COM.
- Tidak ada pembacaan header; snapshot hanya menyimpan referensi footer.
- `table_count` hanya menghitung elemen `w:tbl`; blok kode adalah paragraf
  `SourceCode` dengan `in_table: false`.
- Hash DOCX terikat pada versi Pandoc, `reference.docx`, konfigurasi format,
  dan aset gambar; regenerasi harus memakai environment build yang sama.
- Snapshot tidak menyimpan run, font, border, atau lebar kolom.

### Menambah dokumen

1. Tambahkan `document.md` kecil di `tools/parity/corpus/docs/` dengan
   `report_name` yang unik.
2. Tambahkan aset di direktori yang sama dan gunakan path relatif.
3. Daftarkan kegagalan di `EXPECTED_FAILURES` bila dokumen menguji error.
4. Jalankan `uv run python tools/parity/corpus/snapshot.py`.
5. Periksa diff snapshot, lalu jalankan mode `--check`.
6. Perbarui tabel dokumen di halaman ini bila jumlah atau aturannya berubah.

## Fixture dan fake

| Lokasi | Kegunaan |
| --- | --- |
| `tests/conftest.py` | Konfigurasi pytest bersama. |
| `tests/cli/conftest.py` | Deck contoh, fake Google, dan aset CLI. |
| `tests/_helpers/paths.py` | Path repo yang tidak bergantung cwd. |
| `tests/fixtures/golden/` | Fixture DOCX untuk pemeriksaan struktur. |
| `tests/formats/fixtures/` | `document.md`, `reference.docx`, `terms.txt`, CSL, dan bibliografi per format. |
| `autooffice.google.fake` | Fake Google Services tanpa transport HTTP. |

Aturan yang ditegakkan checker dan review:

- tidak ada network atau panggilan Google live di unit test;
- setiap test punya assertion perilaku, bukan `assert True`;
- penulisan berkas hanya di `tmp_path` atau fixture turunannya;
- golden membandingkan invariant, bukan seluruh byte XML tanpa alasan.

Test renderer PlantUML PPTX di `tests/deck/media/test_plantuml.py` memakai
executable `plantuml` palsu untuk menguji `-pipe`, validasi PNG, dan cache.
Test integrasi memakai engine nyata bila PlantUML tersedia lewat
`AUTOOFFICE_PLANTUML` atau `PATH`.

## Marker

`pytest.ini` mendaftarkan `unit`, `integration`, `packaging`, dan `slow` dengan
`--strict-markers`. `addopts` default melewati marker `slow`. Tidak ada marker
Word, Windows, atau COM.

## Batas offline

- Tidak ada Word, PowerPoint, COM, `pywin32`, atau konversi PDF.
- Field DOCX tidak dihitung otomatis; pengguna memperbaruinya di Word dengan
  Ctrl+A lalu F9.
- PlantUML membutuhkan Java 21 dan executable PlantUML 1.2026.10 atau lebih
  baru. Tanpa itu, tes integrasi terkait di-skip dengan alasan, bukan dianggap
  lulus.
