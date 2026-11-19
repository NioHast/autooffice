# Peta Repo

Repo ini berisi paket Python AutoOffice, data format DOCX, data design deck,
contoh, tes, dan dokumentasi. Semua path relatif terhadap akar repo.

## Daftar Isi

- [Pohon ringkas](#pohon-ringkas)
- [Berkas dan tanggung jawab](#berkas-dan-tanggung-jawab)
- [Data paket DOCX](#data-paket-docx)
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
|       |-- common/              # helper ZIP lintas domain
|       |-- deck/                # model, layout, render, chart, copy, media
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
|       |-- google/              # Drive, Sheets, Slides, state, OAuth
|       |-- assets/fonts/        # Liberation Sans untuk pengukuran layout
|       `-- design/              # token, theme Arial, pengukuran
|-- examples/
|-- docs/
|-- tools/
`-- tests/
```

## Berkas dan tanggung jawab

| Path | Tanggung jawab |
| --- | --- |
| `src/autooffice/cli/main.py` | Parser `autooffice` dan handler `check`, `build`, `doctor`. |
| `src/autooffice/cli/build.py` | Orkestrasi build Markdown dan deck, preflight renderer dan Google. |
| `src/autooffice/cli/docx_build.py` | Jembatan CLI ke pipeline DOCX dan `DocumentPackageAdapter`. |
| `src/autooffice/cli/targets.py` | Matriks target, parsing target, deteksi input. |
| `src/autooffice/cli/outputs.py` | Path output, intermediate, state, cache, dan tulis atomik. |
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
| `src/autooffice/deck/` | Compiler DeckIR, layout, copy checker, renderer, chart, media. |
| `src/autooffice/design/` | Token, theme, warna, dan kontras. |
| `src/autooffice/google/` | Autentikasi, Drive, Sheets, Slides, state, dan diff. |
| `examples/<name>/` | `document.md` atau `deck.yaml` beserta aset dan `out/`. |
| `docs/user/` | Panduan pengguna dan penulis. |
| `docs/dev/` | Arsitektur engine, tes, gate, dan panduan kontribusi. |
| `tools/quality/` | Gate dan checker deterministik. |
| `tools/reference/` | Builder, checker, dan katalog `reference.docx`. |
| `tests/` | Suite CLI, DOCX, deck, design, Google, performa, dan properti. |

## Data paket DOCX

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

## Artefak yang tidak dilacak

Artefak berikut ditulis di samping input atau di `examples/<name>/`:

- DOCX: `<report_name>.docx`;
- manifest: `build.json` di direktori output;
- intermediate DOCX: `<report_name>.pandoc.docx` saat `--keep`;
- workspace DOCX: `<report_name>.build` saat `--keep`;
- cache PlantUML DOCX: `.laporan/cache/plantuml/`;
- deck: `<stem>.pptx`, `<stem>.transcript.md`, `<stem>.slides-upload.pptx`;
- state deck: `.autooffice/state/`, `.autooffice/cache/`,
  `.autooffice/review/`;
- workspace deck: `.autooffice-build/<stem>/`;
- output contoh: `examples/<name>/out/`.

Semua di-ignore Git. Jangan menyunting artefak ini sebagai sumber.

Folder `tests/fixtures/golden/` menyimpan fixture tes, bukan contoh penggunaan.
Kontrak adalah acuan implementasi, bukan panduan pengguna. Arsip historis
berada di riwayat Git dan `archive/autooffice-history/`.
