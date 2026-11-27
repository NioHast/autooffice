# Kontrak DOCX

Status: aktif, version 1
Sumber: perilaku `src/autooffice/docx/` saat ini.
Pemilik kontrak: DOCX owner.

## Tujuan

Kontrak ini membekukan perilaku publik pipeline DOCX: input, output, API,
invariant, batas import, dan bukti acceptance. Perilaku visual yang terlihat
dipertahankan oleh `reference.docx`; mekanisme internal boleh berubah selama
kontrak dan ADR diperbarui.

## Daftar Isi

- [Invarian](#invarian)
- [Pipeline](#pipeline)
- [API publik](#api-publik)
- [Reference dan numbering](#reference-dan-numbering)
- [Manifest](#manifest)
- [Istilah](#istilah)
- [Batas import](#batas-import)
- [Contoh](#contoh)
- [Pemetaan acceptance](#pemetaan-acceptance)

## Invarian

1. Satu `document.md` adalah satu-satunya sumber konten, metadata, dan setelan
   perilaku dokumen.
2. Semua setelan dokumen berada di front matter. Tidak ada berkas konfigurasi
   tampilan terpisah.
3. Pandoc dipakai dengan `--to=docx`, `--top-level-division=chapter`, satu
   `--reference-doc`, dan satu filter Python `autooffice-pandoc-filter`.
   `--citeproc` ditambahkan saat aset sitasi yang sudah diresolusi meminta
   pemrosesan sitasi: front matter memuat `bibliography` atau `csl`, atau
   `references.bib` ditemukan di direktori dokumen maupun direktori
   format/reference. Keputusan itu diturunkan dari satu objek `CitationAssets`,
   bukan dihitung ulang dari front matter dan filesystem.
4. Hanya ada satu `DocumentPackage.load()` dan satu `save()` untuk dokumen
   target. Part di luar cakupan pass dipertahankan byte-identik.
5. Filter menghasilkan TOC, daftar, caption, persamaan, istilah, dan
   finalisasi heading. Nomor heading memakai numbering native Word
   (`w:numPr` + `word/numbering.xml`), bukan teks.
6. Field caption ditulis dengan cache angka build. TOC dan daftar turunan
   tidak diisi otomatis; pengguna menekan Ctrl+A lalu F9 untuk caption/TOC,
   sedangkan DAFTAR TABEL/GAMBAR/PERSAMAAN memerlukan References > Update
   Table (`TablesOfFigures.Update`).
7. Tidak ada manifest paragraf, bookmark paragraf, source scan, atau
   rekonsiliasi. Manifest build ditulis ke `build.json` di direktori output.
   DOCX dan manifest di-commit berurutan dengan rollback, bukan sebagai satu
   transaksi atomik; crash di antara dua `os.replace` dapat meninggalkan
   pasangan yang tidak cocok sampai build berikutnya.
8. `report_name` wajib untuk CLI dan aman sebagai nama berkas. Output default
   `<report_name>.docx`; contoh di `examples/<name>/document.md` memakai
   `examples/<name>/out/`.
9. Glosarium dibaca dari `glossary` di front matter dan `terms.txt` di samping
   dokumen. Filter hanya memproses section berperan `body` dan `back`; di dalamnya,
   prosa dan footnote diproses, sedangkan sel tabel dilewati. Div daftar
   pustaka citeproc (`id="refs"`, class `csl-bib-body`) dilewati. Cover, front
   matter, dan TOC tidak disentuh. Satu style `ForeignTerm`; tidak ada marker, review
   file, atau warning kandidat.
10. DOCX tidak memakai design system deck, font theme deck, copy checker, atau
    humanizer. DOCX juga tidak memakai COM, Word, `pywin32`, atau dependensi
    Windows-only.
11. Tidak ada target PDF. Jumlah halaman diverifikasi manual di luar repo dan
    tidak menjadi langkah gate.
12. `csl` dan `bibliography` lokal di-stage ke workspace sebagai
    `citation.csl` dan `references.bib`; URL tidak disalin. Nilai path absolut
    di `docProps/custom.xml` atau `docProps/core.xml` menggagalkan build dengan
    `PACKAGE-ABSOLUTE-PATH`, bukan diperbaiki diam-diam.

## Pipeline

Urutan tetap:

```text
read_document
-> validate_front_matter
-> validate_markdown
-> validate_image_assets (PNG/JPEG, fence plantuml ditolak)
-> strip front matter + materialize section-break
-> tulis Markdown materialized sekali
-> tulis metadata Pandoc terkurasi
-> pandoc + autooffice-pandoc-filter
-> apply_heading_numbering
-> apply_sections
-> verify_or_raise
-> save DOCX ke berkas sementara
-> bangun build.json dari DOCX sementara dengan path final
-> os.replace manifest
-> os.replace DOCX
-> rollback manifest bila commit DOCX gagal
```

Workspace default `<stem>.build`; intermediate `<stem>.pandoc.docx`. Pipeline
menghapus workspace di blok `finally` kecuali `keep=True`; CLI menghapus
intermediate setelah build kecuali `--keep`. `<stem>` adalah stem nama DOCX
output, yaitu `report_name` untuk build CLI. Materialized Markdown hanya ditulis
setelah seluruh transformasi berhasil, sehingga kegagalan tidak meninggalkan
berkas setengah jadi, termasuk saat `--keep` aktif.
Kegagalan jumlah section peran dilempar sebagai `PIPELINE-ROLES`.

`validate_image_assets` berjalan sebelum Pandoc dan memeriksa setiap referensi
gambar lokal: path harus di dalam salah satu direktori resource dengan urutan
yang sama persis seperti `--resource-path` Pandoc (workspace materialized,
folder `document.md`, lalu direktori aset format), berkas harus PNG atau JPEG
yang valid, dan fence `{.plantuml ...}` ditolak. Path absolut, path dengan
segmen `..`, symlink yang keluar dari root tempat ia ditemukan, gambar
reference-style, URL, dan `data:` ditolak `DOCX-ASSET`. Kegagalan memakai kode
`DOCX-ASSET`; build tidak merender diagram dan tidak membutuhkan Java,
PlantUML, atau Graphviz.

## API publik

Entry point filter:

```python
# pyproject.toml
[project.scripts]
autooffice-pandoc-filter = "autooffice.docx.filter.__main__:main"
```

Pipeline dan package:

```python
from autooffice.cli.docx_build import DocumentPackageAdapter
from autooffice.docx.engine.pipeline import PipelineOptions, run_pipeline

result = run_pipeline(
    "examples/thesis-single/document.md",
    "examples/thesis-single/out/Tugas.docx",
    DocumentPackageAdapter(),
    PipelineOptions(keep=False),
)
print(result.output)
print(result.manifest)
```

`PipelineResult` memuat `document`, `config`, `reference`, `intermediate`,
`output`, `command`, `manifest`, `warnings`, `materialized`, dan `workspace`.
`PackagePort` adalah protokol yang diimplementasikan `DocumentPackageAdapter`:
`open`, `apply_sections`, `apply_heading_numbering`, `verify`, dan `save`.
Pemanggil yang memakai pipeline langsung menyediakan adapter yang sama atau
implementasi protokol sendiri.

Kontrak granular untuk filter, package, reference, manifest, dan CLI ada di
`src/autooffice/docx/contracts/` dan diperiksa
`tools/quality/check_contracts.py`.

## Reference dan numbering

`reference.docx` dibangun oleh `tools/reference/build.py` dari
`tools/reference/base.docx`. Berkas yang dipakai build berada di
`src/autooffice/docx/data/formats/undip-msi/reference.docx`.
`tools/reference/check_ref.py` mendeteksi drift dan
`tests/tools/test_reference_build.py` memastikan kedua salinan identik dengan
hasil builder. Edit langsung di Word bukan sumber.

`heading_numbering` memilih satu dari dua definisi yang dipaketkan:

| Nilai | `numId` | Heading 1 | Heading 2 | Heading 3 |
| --- | --- | --- | --- | --- |
| `bab_roman` | 1 | `BAB I` | `1.1.` | `1.1.1.` |
| `arabic_dotted` | 2 | `1.` | `1.1.` | `1.1.1.` |

Package pass hanya memindahkan `w:numPr` pada style `Heading1` sampai
`Heading3`; definisi numbering di `word/numbering.xml` tidak diubah.

## Manifest

`build.json` memiliki skema stabil:

| Kunci | Isi |
| --- | --- |
| `schema_version` | `1`. |
| `input` | `path` relatif dan `sha256` berkas `document.md`. |
| `output` | `path` relatif dan `sha256` DOCX final. |
| `tools` | Versi alat, wajib memuat `pandoc`. |
| `duration_ms` | Durasi `pandoc` dan `package` dalam milidetik. |
| `warnings` | Daftar warning build. |

DOCX disimpan ke berkas sementara; manifest dibangun dari byte sementara itu
dengan path final, ditulis ke berkas sementara, lalu dibaca ulang. Manifest
di-commit dengan `os.replace` lebih dulu, baru DOCX. Kegagalan manifest tidak
menyentuh output lama; kegagalan commit DOCX memulihkan manifest lama atau
menghapus manifest baru. Ini commit berurutan dengan rollback, bukan satu
transaksi atomik.

Hash dihitung dari byte nyata; tidak ada timestamp atau jumlah halaman.
Kegagalan tulis melempar `MANIFEST-WRITE` dan menggagalkan build.

## Istilah

Berkas glosarium: satu istilah per baris, UTF-8, komentar `#`, baris kosong
diabaikan, spasi tepi dipangkas, dan duplikat casefold ditolak dengan
`TERMS-DUPLICATE`. Filter hanya membungkus istilah di section berperan `body` dan `back`; di
dalamnya, prosa dan footnote diproses, sedangkan sel tabel dilewati. Div
daftar pustaka citeproc (`id="refs"`, class `csl-bib-body`) dilewati. Cover,
front matter, dan TOC dilewati. Code, math, link, heading, caption, dan span
yang sudah ada juga dilewati.

## Batas import

| Modul | Boleh mengimpor | Tidak boleh mengimpor |
| --- | --- | --- |
| `autooffice.docx.**` | `common`, `lxml`, `ruamel.yaml`, stdlib | `deck`, `google`, `cli` |
| `autooffice.docx.filter.**` | `autooffice.docx.errors`, modul filter | proses, jaringan, filesystem, `cli` |
| `autooffice.cli` | semua modul publik | tidak ada modul domain yang mengimpor `cli` |

Import-linter menegakkan aturan ini; kontrak harness CLI di
`src/autooffice/docx/contracts/cli.py` dikecualikan secara eksplisit.

## Contoh

```bash
uv run autooffice build examples/thesis-single/document.md --target docx --keep
```

Output: `examples/thesis-single/out/Tugas.docx`,
`examples/thesis-single/out/build.json`, dan intermediate yang dipertahankan.
Caption sudah membawa cache build; TOC dan daftar turunan diperbarui manual
di Word (Ctrl+A F9, lalu References > Update Table untuk daftar).

## Pemetaan acceptance

| Invarian | Bukti |
| --- | --- |
| Urutan pipeline dan peran section | `tests/docx/test_pipeline_skeleton.py`; `tests/docx/test_pipeline_roles.py`; `tests/docx/test_pipeline_sections.py`. |
| Satu load/save dan part utuh | `tests/docx/test_package_roundtrip.py`; `tests/docx/test_package_sections.py`. |
| Filter dan output konformasi | `tests/docx/test_filter_*.py`; `tests/formats/test_conformance.py`. |
| Reference dan numbering | `tests/tools/test_reference_build.py`; `tests/docx/test_numbering_modes.py`. |
| Manifest `build.json` | `tests/docx/test_manifest.py`; `tests/docx/test_pipeline_determinism.py`. |
| Path absolut dan aset sitasi | `tests/docx/test_package_absolute_paths.py`. |
| Istilah | `tests/docx/test_filter_terms.py`. |
| Validasi Markdown | `tests/docx/test_validate_stage.py`. |
| Materialized Markdown ditulis sekali setelah seluruh transformasi | `tests/docx/test_pipeline_single_write.py`. |
| Batas import | `uv run lint-imports`; kontrak `autooffice.docx` di `pyproject.toml`. |
