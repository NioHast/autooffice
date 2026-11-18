# Kontrak DOCX

Status: F0 contract, version 1; target clean room ditetapkan ADR 0024
Sumber: `AUTO_OFFICE_PLAN.md` bagian 8.2, 16.1, 18.2, dan F1-DOCX.
Pemilik kontrak: DOCX owner; pembekuan F0 oleh integration owner.

## Daftar Isi

- [Tujuan](#tujuan)
- [Invarian parity baseline DOCX](#invarian-parity-baseline-docx)
- [Style reference yang dipensiunkan](#style-reference-yang-dipensiunkan)
- [API `build_docx`](#api-build_docx)
- [Batas import](#batas-import)
- [Contoh](#contoh)
- [Pemetaan acceptance](#pemetaan-acceptance)

## Tujuan

Kontrak ini membekukan perilaku publik pipeline DOCX. Baseline awal adalah
`autooffice.docx`; [ADR 0024](../decisions/0024-clean-room-docx-engine.md)
menetapkan penggantian clean room di `docx_next`, dengan rename saat cutover.
Selama transisi engine lama masih memenuhi kontrak ini; setelah cutover engine
baru menggantikannya tanpa mengubah janji publik di bawah. Perilaku dokumen
yang terlihat dipertahankan; mekanisme internal dapat berubah bila dicatat ADR,
termasuk numbering heading native Word pada ADR 0015.

## Invarian parity baseline DOCX

1. Satu `document.md` tetap menjadi satu-satunya sumber dokumen.
2. `document.md` adalah satu-satunya sumber metadata, isi, dan setelan
   dokumen. `format.yaml` dan `structure.yaml` tidak dibawa ke engine baru dan
   dihapus saat cutover; [ADR 0020](../decisions/0020-per-document-settings.md)
   diperluas oleh ADR 0024.
3. Pandoc dipakai dengan `--citeproc` saat front matter memuat `bibliography`
   atau `csl`, atau saat `references.bib` ada di samping `document.md`. Engine
   baru menjalankan satu filter JSON Python (`autooffice-pandoc-filter`)
   sebelum package pass; urutan stage lama tidak dipertahankan.
4. Hanya ada satu `DocumentPackage.load()` dan satu `DocumentPackage.save()`
   untuk dokumen target. Part non-target harus byte-identik setelah
   normalisasi timestamp dan metadata.
5. Filter dan package pass menghasilkan TOC, daftar, caption, tabel, code,
   equation, numbering, dan page number seperti baseline DOCX. Nomor heading
   memakai list label native Word (`w:numPr` + `word/numbering.xml`), bukan
   teks; tampilan baseline dipertahankan. Field native ditulis beserta
   instruksinya, tetapi hasil field tidak diisi otomatis. Keputusan ini
   dicatat di [ADR 0015](../decisions/0015-native-heading-numbering.md).
6. Tidak ada manifest Adeu, bookmark `pNNNN`, source scan, atau rekonsiliasi
   paragraph ID. Manifest build baru ditulis ke `out/build.json` dan berisi
   path serta sha256 input/output, versi Pandoc, durasi, dan warnings. Selama
   transisi engine lama masih menulis `.laporan/manifest.json`; manifest lama
   dan bookmark itu dihapus saat cutover.
7. `report_name` wajib dan aman sebagai nama berkas. Output default:
   `<report_name>.docx`; contoh di `examples/<name>/document.md` memakai
   `examples/<name>/out/`.
8. `--terms` memakai glosarium `glossary: terms.txt` dan satu style
   `ForeignTerm`. Tidak ada marker istilah, `IstilahReview`, atau `TermReview`;
   tidak ada warning kandidat dan tidak ada output `istilah-baru.txt`. Build
   hanya memvalidasi glosarium (komentar, baris kosong, spasi, duplikat
   casefold). `--terms` hanya berlaku untuk `.md`, bukan `.yaml`.
9. DOCX tidak memakai design system deck, tidak memakai font theme deck, dan
   tidak menjalankan copy checker atau humanizer. Pengecualian humanizer tetap
   berlaku untuk engine baru.
10. Flag lama DOCX tidak dipertahankan. Engine baru memakai `--keep`; opsi
    `--keep-intermediate` adalah nama transisi engine lama dan dipertahankan
    sampai cutover.
11. DOCX tidak memakai COM, Word, `pywin32`, atau dependensi Windows-only.
    Field dan TOC tidak diperbarui otomatis; pengguna membuka DOCX di Word,
    menekan Ctrl+A lalu F9, sebelum review atau ekspor PDF. Jumlah halaman
    diverifikasi manual di luar repo dan tidak menjadi langkah gate.

## Style reference yang dipensiunkan

`reference.docx` sumber bukan lagi salinan stok Pandoc: 12 style dihapus
secara sengaja dari `word/styles.xml` (63 menjadi 51 style dasar), yaitu
`Heading6`-`Heading9` beserta `Heading6Char`-`Heading9Char`,
`DefinitionTerm`/`Definition`, dan `HTMLPreformatted`/`HTMLCode`.
`FootnoteText`, `FootnoteBlockText`, dan `FootnoteReference` tetap
dipertahankan.

Sejak ADR 0024, `reference.docx` dibangun oleh `tools/reference/build.py`.
Edit langsung di Word bukan sumber dan akan menggagalkan gate
`reference-check`.

Dokumen yang memakai heading level 6+, definition list, atau blok HTML mentah
akan **gagal** di gate parity (`tests/docx/test_style_parity.py`) karena
output memakai atau mengimpor style yang tidak ada di reference. Tambahkan
style itu kembali ke `reference.docx` melalui `build.py` bila konstruksinya
memang perlu didukung.

## API `build_docx`

API publik berada di `autooffice.docx.command` dan memiliki urutan argumen
yang stabil:

```python
def build_docx(
    input: Path,
    out: Path | None,
    terms: bool,
    keep_intermediate: bool,
) -> DocxResult: ...
```

- `input`: path `document.md`.
- `out`: direktori output final; `None` memakai aturan output baseline DOCX.
- `terms`: mengaktifkan validasi glosarium dan penerapan style `ForeignTerm`;
  tidak menulis `istilah-baru.txt`.
- `keep_intermediate`: mempertahankan `.laporan-build/` dan intermediate DOCX
  engine lama; engine baru memakai `--keep`.
- Return `DocxResult` memuat path DOCX, manifest build, warnings, dan workspace
  yang dipertahankan; field final dibekukan di F1-DOCX.

Output yang berada di dalam `.laporan-build/` hanya diizinkan bila
`keep_intermediate=True`. Tanpa keep, pipeline menolak dengan
`OutputError("OUTPUT-WORKSPACE")` karena workspace dibersihkan di blok
`finally`. Tidak ada jalur PDF-only atau intermediate DOCX untuk konversi PDF.

Pemanggil CLI tidak boleh mengimpor modul internal DOCX. `cli` boleh
memanggil `build_docx`; `docx` tidak boleh mengimpor `deck`, `google`, atau
`cli`. Import-linter menegakkan aturan ini.

## Batas import

| Modul | Boleh mengimpor | Tidak boleh mengimpor |
| --- | --- | --- |
| `autooffice.docx.**` | `common`, `errors`, library DOCX | `deck`, `google`, `cli` |
| `autooffice.docx_next.**` | `common`, `lxml` | `autooffice.docx`, `deck`, `google`, `cli` |
| `autooffice.docx.command` | pipeline DOCX, `errors` | `deck`, `google` |
| `autooffice.cli` | semua modul publik, termasuk `build_docx` | tidak ada modul domain yang mengimpor `cli` |

## Contoh

```python
from pathlib import Path

from autooffice.docx.command import build_docx

result = build_docx(
    input=Path("examples/thesis-single/document.md"),
    out=None,
    terms=True,
    keep_intermediate=False,
)
print(result.docx)
print(result.manifest)
```

Hasil yang diharapkan setara dengan perilaku pipeline DOCX lama dengan
`--terms` sebelum penghapusan: DOCX dan manifest berada di lokasi yang sama
dengan perilaku lama. Setelah cutover manifest berada di `out/build.json` dan
tidak ada `istilah-baru.txt`.

## Pemetaan acceptance

Catatan F0: test bentuk ada di `tests/contract/test_contract_shapes.py` dan `tests/contract/test_f0_scaffold.py`. Test perilaku yang disebut di tabel ini dijadwalkan di lane implementasi terkait.

| Invarian | Bukti |
| --- | --- |
| Parity visual dan part | Golden DOCX dari baseline DOCX; `tests/docx/test_command.py`; fixture `tests/fixtures/golden/docx/minimal/`; bagian 18.2. |
| Satu load/save package | `tests/docx/test_pipeline.py`; `tests/docx/test_pipeline_edges.py`; test engine baru menyusul Wave 1. |
| Manifest build dan tanpa paragraph ID | `tests/docx/test_adeu_manifest.py`; `tests/docx/test_adeu_paragraph_ids.py`; `tests/docx/test_adeu_reconcile.py` dihapus saat cutover; test `out/build.json` menyusul Wave 1. |
| `--terms` | `tests/docx/test_terms.py`; `tests/docx/test_stages_terms.py` legacy sampai cutover; tidak ada output `istilah-baru.txt`. |
| Batas import | `lint-imports`; kontrak import bagian 12.5; aturan isolasi `docx_next` di ADR 0024. |
| API `build_docx` | `tests/docx/test_command.py`; F1-DOCX acceptance. |

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
