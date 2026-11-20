# Testing

Dokumen ini menjelaskan cara menjalankan tes dan suite mana yang menjaga
perilaku engine DOCX. Untuk prinsip memilih kasus test, lihat
[test-quality.md](test-quality.md).

## Daftar Isi

- [Gerbang lokal](#gerbang-lokal)
- [Peta suite](#peta-suite)
- [Tes engine DOCX](#tes-engine-docx)
- [Harness konformasi](#harness-konformasi)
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
