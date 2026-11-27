# Peta Repo

Repo ini berisi paket Python AutoOffice, data format DOCX, data design deck,
contoh, tes, dan dokumentasi. Semua path relatif terhadap akar repo.

## Daftar Isi

- [Pohon ringkas](#pohon-ringkas)
- [Berkas dan tanggung jawab](#berkas-dan-tanggung-jawab)
- [Data paket](#data-paket)
- [Artefak yang tidak dilacak](#artefak-yang-tidak-dilacak)

## Pohon ringkas

```text
.
|-- README.md
|-- AGENTS.md
|-- pyproject.toml
|-- uv.lock
|-- src/
|   `-- autooffice/
|       |-- cli/                 # entry point, target, output, check, doctor
|       |-- common/              # utilitas umum lintas domain
|       |-- deck/                # schema, IR, template, render, verify, slides
|       |   |-- template/        # kontrak, spec.py (satu sumber spec v2), template
|       |   `-- data/            # template-spec.yaml dan dua template PPTX
|       |-- docx/
|       |   |-- config/          # schema front matter dan resolusi reference
|       |   |-- contracts/       # kontrak kode dan kasus
|       |   |-- data/formats/    # reference.docx, logo, CSL
|       |   |-- engine/          # pipeline, metadata, manifest, section break
|       |   |-- filter/          # transformasi AST Pandoc
|       |   |-- package/         # DocumentPackage dan mutasi XML
|       |   |-- plantuml/        # render, cache, materialisasi
|       |   |-- validate/        # caption, alt text, urutan heading
|       |   |-- document.py      # pembaca document.md
|       |   |-- numbering.py     # mode heading_numbering dan numId
|       |   `-- errors.py
|       |-- google/              # OAuth dan helper Drive
|       |-- assets/fonts/        # Liberation Sans untuk pengukuran tabel
|       `-- design/              # token, theme Arial, kontras
|-- examples/
|-- docs/
|-- tools/
`-- tests/
```

## Berkas dan tanggung jawab

| Path | Tanggung jawab |
| --- | --- |
| `src/autooffice/cli/main.py` | Parser `autooffice` dan handler `check`, `build`, `doctor`. |
| `src/autooffice/cli/build.py` | Orkestrasi build Markdown. |
| `src/autooffice/cli/deck_build.py` | Jembatan CLI ke build PPTX, check deck, dan publish Slides. |
| `src/autooffice/cli/docx_build.py` | Jembatan CLI ke pipeline DOCX dan `DocumentPackageAdapter`. |
| `src/autooffice/cli/targets.py` | Matriks target, parsing target, deteksi input. |
| `src/autooffice/cli/outputs.py` | Path output, state, dan validasi/penyiapan direktori. |
| `src/autooffice/docx/paths.py` | Nama path intermediate Pandoc yang dipakai engine dan CLI. |
| `src/autooffice/docx/engine/pipeline.py` | Urutan build DOCX, peran section, Pandoc, manifest. |
| `src/autooffice/docx/engine/metadata.py` | Kurasi metadata Pandoc. |
| `src/autooffice/docx/engine/manifest.py` | Skema `build.json`, hash, dan tulis atomik. |
| `src/autooffice/docx/config/schema.py` | Skema front matter dan `DocumentConfig`. |
| `src/autooffice/docx/config/resolve.py` | Resolusi `reference.docx` dari id format. |
| `src/autooffice/docx/document.py` | Baca UTF-8 dan pisahkan front matter. |
| `src/autooffice/docx/filter/` | Caption, TOC, persamaan, daftar, istilah, heading. |
| `src/autooffice/docx/package/` | Model package, section, footer, field, footnote, verifikasi. |
| `src/autooffice/docx/plantuml/` | Render PNG, cache persisten, materialisasi Markdown. |
| `src/autooffice/docx/validate/` | Validasi caption, alt text, marker, urutan heading. |
| `src/autooffice/docx/contracts/` | Kontrak kode dan kasus yang diperiksa gate. |
| `src/autooffice/deck/config/` | Loader dan schema v2. |
| `src/autooffice/deck/model/` | `DeckIR`, `SlideIR`, `BlockIR`, `ChartIR`. |
| `src/autooffice/deck/assets.py` | Deteksi/penyelesaian aset: `AssetReference`, `MissingAsset`, `missing_deck_assets`, `require_deck_assets`, `resolve_deck_asset`. |
| `src/autooffice/deck/validation.py` | Validasi input terpadu: `validate_deck_inputs`, `require_valid_deck`; urutan template → copy → transcript → aset. |
| `src/autooffice/deck/template/` | Kontrak, `spec.py` sebagai satu sumber spec grid areas v2, dan template PPTX. |
| `src/autooffice/deck/render/` | Aspose binder dan build PPTX. |
| `src/autooffice/deck/verify/` | Verifier output PPTX. |
| `src/autooffice/deck/slides/` | Variant, Sheets, linked chart, publish, state. |
| `src/autooffice/deck/copy/` | Copy checker dan config. |
| `src/autooffice/deck/transcript/` | Parser dan writer transkrip. |
| `src/autooffice/deck/math/` | Parser math, OMML, dan PNG Slides. |
| `src/autooffice/deck/data/` | `template-spec.yaml`, template PPTX, dan hash. |
| `src/autooffice/design/` | Token, theme, warna, dan kontras. |
| `src/autooffice/google/` | Autentikasi OAuth dan helper Drive. |
| `examples/<name>/` | `document.md` atau `deck.yaml` beserta aset dan `out/`. |
| `docs/user/` | Panduan pengguna dan penulis. |
| `docs/dev/` | Arsitektur engine, tes, gate, dan panduan kontribusi. |
| `tools/quality/` | Gate dan checker deterministik. |
| `tools/reference/` | Builder, checker, dan katalog `reference.docx`. |
| `tests/` | Suite CLI, DOCX, deck, design, Google, dan packaging. |

## Data paket

`src/autooffice/docx/data/` adalah bagian paket, bukan direktori kerja pengguna.
Jangan menaruh output build di sana.

```text
docx/data/
`-- formats/
    `-- undip-msi/
        |-- citation.csl
        |-- logo.jpg
        `-- reference.docx
```

Format dipilih dari kunci `format` di front matter. Default `undip-msi`.

Data template deck berada di `src/autooffice/deck/data/`:
`template-spec.yaml`, `templates/template-indigo.pptx`,
`templates/template-hitam.pptx`, dan `templates/templates.sha256`. Spec v2
didefinisikan di `template/spec.py`; data YAML dibaca generator dan tidak
diedit manual. Semuanya dibaca dari package data, bukan dari working directory
pengguna.

## Artefak yang tidak dilacak

Artefak berikut ditulis di samping input atau di `examples/<name>/`:

- DOCX: `<report_name>.docx`;
- manifest: `build.json` di direktori output;
- intermediate DOCX: `<report_name>.pandoc.docx` saat `--keep`;
- workspace DOCX: `<report_name>.build` saat `--keep`;
- cache PlantUML DOCX: `.laporan/cache/plantuml/`;
- deck: `<stem>.pptx`, `<stem>.transcript.md`, dan workspace `.<stem>-*`
  (target `pptx`) atau `.<stem>-slides-*` (target `slides`) saat `--keep`;
- state deck: `.autooffice/state/<stem>.json`;
- cache deck: `.autooffice/cache/plantuml/`, `.autooffice/cache/omml/`;
- output contoh: `examples/<name>/out/`.

Semua di-ignore Git. Jangan menyunting artefak ini sebagai sumber.

Folder `tests/fixtures/golden/` menyimpan fixture tes, bukan contoh penggunaan.
Kontrak adalah acuan implementasi, bukan panduan pengguna. Arsip historis
berada di riwayat Git dan `archive/autooffice-history/`.
