# Tes (`tests`)

## Tujuan

Folder ini memverifikasi perilaku `autooffice` pada beberapa tingkat: domain,
contract, CLI, Google, packaging, dan render deck. Tes menjadi bukti kontrak
dan invariant output; fixture golden membekukan perilaku DOCX. Jalankan pytest
dari akar repo dengan `uv run --project . pytest`.

## Ownership

- [Testing](../docs/dev/testing.md) adalah acuan golden baseline dan cara
  menjalankan tes; [kontrak DOCX](../docs/contracts/docx.md) dan
  [kontrak test quality](../docs/contracts/test-quality.md) adalah acuan
  perilaku.
- `tests/_helpers/`, `tests/conftest.py`, dan fixture bersama dimiliki oleh
  pemilik infrastruktur tes. Tes domain dimiliki pemilik modul yang diuji.
- Perubahan `tests/fixtures/golden/` harus disertai alasan, pembaruan invariant
  JSON/hash, dan review; jangan mengubah baseline agar tes lulus.
- `pytest.ini` adalah sumber marker; jangan menambah marker tanpa
  mendaftarkannya.

## Pembagian folder

| Path | Isi dan kapan dipakai |
| --- | --- |
| `cli/` | Parser, target, output, doctor, build Markdown/deck, dan entry point. |
| `deck/` | Schema, IR, template, binder, verifier, chart, copy, transkrip, math, media, dan PlantUML. |
| `deck/slides/` | Variant, Sheets, linked chart, publish, state, dan fake Google client. |
| `design/` | Token, theme, Arial, Liberation Sans, dan kontras. |
| `docx/` | Pipeline DOCX, package, filter, terms, dan golden part. |
| `google/` | Auth dan helper Drive. |
| `packaging/` | Metadata package, entry point `autooffice`, dan package data. |
| `tools/` | Checker quality dan mutation tooling. |
| `formats/` | Harness konformasi per format DOCX. |
| `fixtures/` | Baseline golden, fixture DOCX, chart, copy, deck, dan reconcile. |
| `_helpers/` | Helper path dan utilitas bersama yang tidak bergantung cwd. |

## Prasyarat PlantUML

Tes integrasi PlantUML deck memakai engine nyata bila `AUTOOFFICE_PLANTUML`
menunjuk `plantuml.jar` dan `AUTOOFFICE_JAVA` menunjuk executable Java. Deck
tidak memakai fallback `PATH`; tanpa kedua environment itu tes integrasi
di-skip, bukan dianggap lulus. Versi 1.2026.10 adalah acuan dokumentasi, bukan
pemeriksaan runtime.

## Tanpa Word, PowerPoint, dan COM

- DOCX dan PPTX dibangun sepenuhnya oleh pipeline Python. Tidak ada Word COM,
  PowerPoint COM, `pywin32`, atau konversi PDF.
- Field dan TOC Word tidak diperbarui otomatis; pengguna memperbaruinya manual
  di Microsoft Word setelah DOCX dibuka (Ctrl+A lalu F9).
- Word, PowerPoint, LibreOffice, dan aplikasi Office lain tidak boleh dipanggil
  dari tes. Jangan menambah marker atau skip yang bergantung pada aplikasi
  Office.
- Font PPTX ditulis sebagai family Arial dan tidak ditanam. Geometri berasal
  dari template; Liberation Sans dipakai untuk mengukur tabel.

## Larangan

- Jangan menulis ke repo dari tes; gunakan `tmp_path` dan salin fixture.
- Jangan mengakses jaringan atau layanan eksternal.
- Jangan menghapus tes atau melemahkan assertion untuk membuat suite lulus.
- Jangan menambah skip karena fixture hilang; perbaiki fixture atau tes.
- Jangan memakai `python-docx` di kode runtime; di tes dan factory tetap boleh.
- Jangan menyimpan artefak build atau PDF hasil ekspor manual di
  `tests/fixtures/`.

## Tautan

- [Testing](../docs/dev/testing.md)
- [Kontrak DOCX](../docs/contracts/docx.md)
- [Kontrak test quality](../docs/contracts/test-quality.md)
- [Rencana refactor](../docs/dev/archive/refactor-plan.md)
- [Marker pytest](../pytest.ini)
- [README fixture reconcile](fixtures/reconcile/README.md)
