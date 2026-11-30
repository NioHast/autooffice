# AutoOffice

AutoOffice adalah pipeline dokumen dan presentasi dari satu sumber teks:
**DOCX dari Markdown** dan **PPTX/Slides dari YAML**. Pipeline DOCX memakai
Pandoc lalu merapikan package Word; pipeline deck memakai schema v2, template
PPTX, binder Aspose, dan verifier output, dengan tabel serta chart native di
PowerPoint dan linked chart di Google Slides. Deck dapat di-push satu arah ke
Google Slides. AutoOffice tidak membangun PDF; ekspor dilakukan manual dari
aplikasi Office setelah review.

## Daftar Isi

- [Status proyek](#status-proyek)
- [Prasyarat](#prasyarat)
- [Quickstart](#quickstart)
- [Peta repo](#peta-repo)
- [Kualitas](#kualitas)
- [Dokumentasi](#dokumentasi)
- [Lisensi](#lisensi)

## Status proyek

Ini adalah proyek pribadi. Tidak ada distribusi resmi, tidak ada dukungan, dan
tidak ada jaminan kompatibilitas API maupun versi.

AutoOffice adalah CLI deterministik yang dapat dioperasikan oleh AI agent. Tool
ini tidak memanggil model bahasa, tidak membutuhkan agent untuk berjalan, dan
tidak bergantung pada layanan eksternal selain Google Slides yang bersifat
opsional.

Fitur sengaja spesifik untuk kebutuhan penulisan tertentu, termasuk format
UNDIP MSI dan deck internal. Silakan fork dan sesuaikan dengan kebutuhan
masing-masing. Karena proyek tidak memiliki jalur rilis resmi, perubahan besar
dari luar tidak dijamin akan diterima atau dipertahankan.

- Tidak dipublikasikan ke PyPI; instalasi dari source.
- Prasyarat build: Python 3.15, `uv`, dan Pandoc. Java 21/PlantUML hanya
  dipakai untuk authoring figures, bukan build.
- Lisensi kode MIT; aset Liberation Sans memakai SIL OFL 1.1.
- Tag `vX.Y.Z` adalah penanda milestone internal, bukan janji SemVer.

## Prasyarat

Daftar ini hanya memuat kebutuhan langsung. Seluruh paket Python, baik langsung
maupun transitif, dipasang otomatis dari `uv.lock`; jangan memasang
`aspose-slides-foss`, `lxml`, `matplotlib`, `pillow`, `python-pptx`, atau
`ruamel.yaml` secara manual.

### Runtime

| Kebutuhan | Wajib untuk | Catatan |
| --- | --- | --- |
| Python 3.15 | semua perintah | Dikelola `uv`; versi ada di `.python-version`. |
| `uv` | semua perintah | Menyinkronkan `.venv` dan menjalankan `uv run`. |
| Pandoc dengan `--citeproc` | DOCX dan math PPTX | Versi minimum 3.13; `doctor` memeriksa ketersediaannya. Math deck memanggil Pandoc saat build. |
| Java 21 dan PlantUML | opsional, authoring figures | Hanya untuk merender source `.puml` lewat `tools/figures/build.py`; build DOCX/PPTX tidak memerlukannya. |
| Kredensial Google OAuth | hanya target `slides` | `GOOGLE_CLIENT_ID` dan `GOOGLE_CLIENT_SECRET`; lihat [docs/user/google-oauth.md](docs/user/google-oauth.md). |
| Microsoft Word atau PowerPoint | opsional, manual | Memperbarui field DOCX (Ctrl+A, F9) dan mengekspor PDF. |

- Build DOCX dan PPTX tidak memerlukan Office, COM, `pywin32`, PowerShell, Java,
  PlantUML, Graphviz, atau matplotlib.
- Jaringan hanya diperlukan untuk target `slides`.
- `uv run autooffice doctor` memeriksa Python, workspace, Pandoc, aset font
  bundled, dan modul Google untuk target `slides`.

### Development

| Kebutuhan | Catatan |
| --- | --- |
| Semua prasyarat runtime | Test integrasi DOCX memakai Pandoc. Authoring figures memakai Java/PlantUML secara terpisah. |
| `uv sync --extra dev --extra google` | Memasang paket dev dan Google ke `.venv` untuk menjalankan tes/CLI Slides. |
| Python 3.15 dan `uv` | Sama seperti runtime. |

Alat pengembangan langsung: `pytest`, `pytest-cov`, `mypy`, `ruff`,
`hypothesis`, `import-linter`, `cosmic-ray`, dan `python-docx` (hanya untuk
test). Tidak ada alat dev yang masuk wheel runtime.

### Yang tidak perlu dipasang manual

- Paket Python runtime: `aspose-slides-foss`, `lxml`, `matplotlib`, `pillow`,
  `python-pptx`, `ruamel.yaml`.
- Paket Python dev: seluruh isi extra `dev`.
- Dependency transitif, misalnya `typing-extensions`, `google-api-core`, atau `aiohttp`.

Semua dipasang otomatis dari `uv.lock`. Daftar lengkap dapat diperiksa dengan
`uv tree`.

## Quickstart

DOCX dari Markdown. Siapkan `document.md` dengan front matter:

```bash
uv run autooffice build document.md --target docx
```

DOCX memakai field native Word. Caption membawa cache angka build; perbarui
field di Word (Ctrl+A, F9) sebelum review atau ekspor PDF. DAFTAR
TABEL/GAMBAR/PERSAMAAN juga memerlukan References > Update Table
(`TablesOfFigures.Update`). Rincian front matter ada di
[docs/user/document-format.md](docs/user/document-format.md), dan alur ekspor
PDF ada di [docs/user/pdf-export.md](docs/user/pdf-export.md).

Diagram dan gambar ditulis sebagai source di `figures/src/`, dirender menjadi
PNG di `figures/out/` lewat `tools/figures/build.py`, lalu dirujuk sebagai
gambar Markdown biasa. Build tidak merender diagram dan tidak memerlukan Java
atau PlantUML. Rincian ada di [docs/user/figures.md](docs/user/figures.md).

Deck dari YAML. Contoh demo v2 berisi 30 slide; katalog layout lengkap dan
komponen deck ada di [kontrak layout](docs/contracts/layout-spec.md). Target
`pptx` memakai family Arial tanpa embedding font. Geometri berasal dari
template; Liberation Sans dipakai untuk mengukur
tabel. Slot `diagram1` menunjuk PNG di `figures/out/`, misalnya
`figures/out/01-authoring-flow.png`; tidak ada `kind: diagram` atau sumber
`.puml` di `deck.yaml`.

```bash
uv run autooffice check examples/demo-deck/deck.yaml
uv run autooffice build examples/demo-deck/deck.yaml --target pptx
```

Hasil ditulis ke `examples/demo-deck/out/`. Target `slides` memerlukan extra
`google` dan kredensial OAuth; push selalu satu arah. Langkah lengkap ada di
[docs/user/quickstart.md](docs/user/quickstart.md).

## Peta repo

| Path | Isi |
| --- | --- |
| `src/autooffice/docx/` | Pipeline DOCX: loader, stage, validasi aset, API package, dan terms. |
| `src/autooffice/deck/` | Schema v2, IR, template, binder Aspose, verifier, math, media, Slides, copy, dan transkrip. |
| `src/autooffice/design/` | Token, theme, font Arial, pengukuran tabel, dan kontras. |
| `src/autooffice/google/` | OAuth dan helper Drive. |
| `src/autooffice/cli/` | Entry point `autooffice`, target, check, doctor, dan output. |
| `examples/` | Contoh DOCX, `demo-deck`, dan figures. |
| `docs/` | Panduan pengguna, developer, learn, kontrak, dan ADR. |
| `tools/` | Quality gate, checker, figures, dan builder template. |

## Kualitas

```bash
uv run python tools/quality/gate.py
uv run python tools/quality/check_docs.py
uv run python tools/quality/check_doc_refs.py
uv run python tools/quality/check_python.py
```

`gate.py` menjalankan format, lint, type check, import contracts, gen-docs,
doc-refs, removed-features, deck-template, test, coverage, lock, docs, test
quality, no-legacy, Python style, identifiers, source-style, contracts,
schema-symmetry, display-literals, complexity, filter-contract, dan
lane-contracts. Perintah di atas tidak memanggil Office, COM, atau Google.

## Dokumentasi

- [docs/user/quickstart.md](docs/user/quickstart.md): alur DOCX dan deck.
- [docs/user/figures.md](docs/user/figures.md): authoring figures, manifest, dan rujukan PNG/JPEG.
- [docs/user/deck-authoring.md](docs/user/deck-authoring.md): authoring `deck.yaml`.
- [docs/user/plantuml.md](docs/user/plantuml.md): PlantUML sebagai alat authoring di luar engine.
- [docs/user/pdf-export.md](docs/user/pdf-export.md): ekspor PDF manual dari Word/PowerPoint.
- [docs/user/google-oauth.md](docs/user/google-oauth.md): tutorial OAuth Google.
- [docs/dev/README.md](docs/dev/README.md): arsitektur, pipeline, testing, gate.
- [docs/learn/README.md](docs/learn/README.md): konsep DeckIR, template, design system.
- [docs/contracts/README.md](docs/contracts/README.md): kontrak normatif.
- [docs/decisions/README.md](docs/decisions/README.md): ADR keputusan.
- [docs/README.md](docs/README.md): indeks seluruh dokumentasi.

## Lisensi

MIT. Sebagian kaidah prosa dalam panduan berasal dari proyek naskah-id (MIT,
Copyright (c) 2026 nothinx). Teks lisensi lengkap ada di [`LICENSE`](LICENSE).
