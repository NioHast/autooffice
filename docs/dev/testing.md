# Testing

Untuk kriteria memilih kasus test, batas mocking, dan review test, lihat
[test-quality.md](test-quality.md). Dokumen ini fokus pada cara menjalankan tes
dan invariant golden baseline.

Baseline diambil dari output pipeline DOCX legacy commit `06bda0b` tanpa build
ulang. Tujuannya membekukan perilaku output sebelum refactor, bukan
menggantikan tes domain yang sudah ada.

## Daftar Isi

- [Gerbang check lokal](#gerbang-check-lokal)
- [Golden invariant baseline](#golden-invariant-baseline)
- [Menjalankan tes golden](#menjalankan-tes-golden)
- [Fixture dan fake](#fixture-dan-fake)
- [Verifikasi](#verifikasi)

## Gerbang check lokal

Jalankan gate dari root repo sebelum commit:

```bash
uv run python tools/quality/gate.py
```

`gate.py` menjalankan ruff format, ruff check, mypy, lint-imports, pytest,
lock check (`uv lock --check`), docs checker, test-quality checker,
no-legacy checker, removed-features checker, Python style checker, identifier
checker, source-style checker, dan lane-contracts checker. Gate berhenti pada
kegagalan pertama, menulis `[gate] GAGAL: <nama>`, dan keluar dengan kode
perintah tersebut. Gate tidak memakai Microsoft Word dan tidak mengubah berkas.

Langkah `lint-imports` memeriksa kontrak import di `[tool.importlinter]` pada
`pyproject.toml`. Untuk membaca temuan test-quality secara manual, jalankan
`uv run python tools/quality/check_tests.py`.

## Golden invariant baseline

### Fixture

| Artefak | Path | Status |
|---|---|---|
| DOCX baseline | `tests/fixtures/golden/laporan-baseline.docx` | disimpan di repo |
| Golden part DOCX minimal | `tests/fixtures/golden/docx/minimal/baseline.json` | disimpan di repo |

`laporan-baseline.docx` adalah salinan `Laporan.docx` baseline. Metadata
pribadi di `docProps/core.xml` sudah diganti placeholder:

- `dc:title` = `Laporan Baseline`
- `dc:creator` = `docgen-golden` (nilai metadata fixture historis, tidak diubah)
- `cp:lastModifiedBy` = `docgen-golden` (nilai metadata fixture historis, tidak diubah)

`Laporan.docx` asli sudah tidak ada di root repo. Fixture DOCX berukuran
88.020 byte dengan SHA-256
`f0d96979ea43a6a7d5c9f7ea8e69a18e667209c1e3cc7d1cfb19db9b9e5049f0`.

Baseline DOCX berasal dari output yang sudah difinalkan Word pada pipeline
lama. Pipeline AutoOffice sekarang tidak memakai Word, sehingga DOCX hasil
build baru dapat memiliki field yang belum terisi. Invariant di bawah menguji
struktur field dan part, bukan hasil field yang sudah dihitung.

### Invariant DOCX

- Tepat **1 field TOC** dengan instruksi `TOC \o "1-3" \h \z \u`.
- Tepat **3 `w:sdt`** dengan gallery `Table of Contents`: satu TOC utama dan
  dua daftar tabel/gambar.
- TOC berisi 44 entri; style `TOC1`, `TOC2`, dan `TOC3` tersedia sebagai
  paragraph style.
- Entri `2.6.1` memiliki tab leader titik, field `PAGEREF`, dan nomor halaman
  **9**. Entri `3.2.3` memiliki tab leader titik, field `PAGEREF`, dan nomor
  halaman **13**.
- Caption tabel baseline:
  - `Tabel 2.1 Pemetaan Sintaks Markdown dalam Pipeline Laporan Akademik`
  - `Tabel 3.1 Skema Parameter Preset Kampus Deklaratif`
  - `Tabel 4.1 Perbandingan Kinerja Pipeline Laporan Generator, LaTeX, dan Microsoft Word`
- Caption gambar baseline: **0** (tidak ada caption `Gambar x.y` pada dokumen
  ini; satu-satunya drawing adalah logo sampul).
- Ada 5 tabel kode. Semuanya **1 baris x 1 kolom**, memakai style `SourceCode`,
  dan memiliki border penuh di sisi atas, kiri, bawah, dan kanan (bukan
  `nil`/`none`).
- Tidak ada placeholder `{{` atau `}}` di part XML/RELS mana pun.

## Menjalankan tes golden

Dari root repo:

```bash
uv run --extra dev pytest tests/docx/test_command.py -v
uv run --extra dev pytest tests/docx/test_toc.py tests/docx/test_sections.py tests/docx/test_page_numbers.py -v
```

Perilaku tes:

- `test_command.py` membandingkan part DOCX ternormalisasi dengan
  `tests/fixtures/golden/docx/minimal/baseline.json`. Fixture ini wajib ada.
- `test_toc.py`, `test_sections.py`, dan `test_page_numbers.py` membaca
  `tests/fixtures/golden/laporan-baseline.docx` dan memeriksa invariant field,
  section, serta penomoran halaman.
- `pytest.ini` mendaftarkan marker `unit`, `integration`, `packaging`, dan
  `slow` dengan `--strict-markers`. Tidak ada marker Word atau Windows.

## Fixture dan fake

Fixture dibagi menurut suite dan tetap deterministik serta offline:

| Lokasi | Kegunaan |
| --- | --- |
| `tests/conftest.py` | Konfigurasi pytest bersama. |
| `tests/cli/conftest.py` | Deck contoh, fake Google, dan aset CLI. |
| `tests/_helpers/paths.py` | Path repo yang tidak bergantung cwd. |
| `autooffice.google.fake` | Fake Google Services tanpa transport HTTP. |

Aturan yang ditegakkan checker dan review:

- tidak ada network atau panggilan Google live di unit test;
- setiap test punya assertion perilaku, bukan `assert True`;
- penulisan berkas hanya di `tmp_path` atau fixture turunannya;
- golden membandingkan part yang sudah dinormalisasi, bukan binary mentah.

Test renderer PlantUML di `tests/deck/media/test_plantuml.py` memakai
executable `plantuml` palsu untuk menguji kontrak `-pipe`, validasi PNG, dan
cache. Test integrasi memakai engine nyata bila PlantUML tersedia lewat
`AUTOOFFICE_PLANTUML` atau `PATH`; tidak ada kebutuhan Node.js, Chromium, atau
Graphviz.

## Verifikasi

Jalankan checker kualitas test dan gate lokal:

```bash
uv run python tools/quality/check_tests.py
uv run python tools/quality/gate.py --list
uv run python tools/quality/gate.py --dry-run
```

Detail urutan gate ada di [quality-gates.md](quality-gates.md).
