# Packaging

AutoOffice dipakai sebagai project `uv` repo-local. Entry point tidak perlu
dipasang global. Perintah dari direktori mana pun:

```bash
uv run --project <repo> autooffice --version
uv run --project <repo> autooffice check document.md
```

`uv` membaca `pyproject.toml` dan `uv.lock`, lalu menjalankan perintah di
environment proyek.

## Metadata paket

`pyproject.toml` menetapkan:

| Bagian | Nilai |
| --- | --- |
| Versi | `4.0.0` |
| Python | `>=3.15` |
| Build backend | `setuptools.build_meta` |
| Entry point | `autooffice = "autooffice.cli.main:main"` |
| Package discovery | `src` |
| Package data | `assets/**/*`, `deck/data/**/*`, `design/data/**/*`, `docx/data/**/*` |

Nama distribusi dan entry point resmi adalah `autooffice`.

## Dependensi

| Jenis | Paket | Alasan |
| --- | --- | --- |
| Runtime | `aspose-slides-foss`, `lxml`, `markdown-it-py`, `matplotlib`, `pillow`, `python-pptx`, `ruamel.yaml` | Binder PPTX, parser DOCX/XML, tokenizer Markdown, render math PNG, pengukuran font tabel, verifier/template PPTX, dan parser YAML. |
| Dev | `pytest`, `python-docx`, `mypy`, `ruff`, `pytest-cov`, `hypothesis`, `import-linter`, `cosmic-ray`, `openpyxl` | Tes dan tooling pengembangan. |
| Google | `google-api-python-client`, `google-auth-oauthlib` | Target `slides` push satu arah. |

`python-docx` hanya dependensi dev. Paket itu dipakai tes untuk membuat
fixture DOCX dan memeriksa hasil build, bukan oleh pipeline produksi. Tidak ada
extra `windows`, `pywin32`, atau dependensi PDF.

`src/autooffice/docx/data/` wajib ikut sebagai package data karena berisi
`reference.docx`, logo, dan CSL format. Data dibaca lewat
`src/autooffice/docx/config/resolve.py`; tidak ada fallback ke direktori kerja.
Data design berada di `src/autooffice/design/data/`. Data deck berada di
`src/autooffice/deck/data/`: `template-spec.yaml`, dua template PPTX, dan
`templates.sha256`. Aset font yang dibawa hanya Liberation Sans (Regular dan
Bold) untuk pengukuran tabel; font itu tidak ditanam ke PPTX dan bukan family
tampilan.

## Environment pengembangan

```bash
uv sync --extra dev
uv run --extra dev pytest tests/cli tests/docx
```

Dari luar repo, tambahkan `--project <repo>`:

```bash
uv sync --project <repo> --extra dev
uv run --project <repo> --extra dev pytest tests/cli tests/docx
```

`uv.lock` menyimpan resolusi dependensi. Jangan mengedit lock secara manual.
Setelah mengubah `pyproject.toml`, jalankan `uv lock`.

## Pemakaian dari luar repo

Tes CLI menjalankan entry point dari repo dan dari subprocess:

```bash
uv run --project <repo> autooffice check /tmp/proyek/document.md
```

`tests/cli/test_cli_lazy.py` memastikan:

- `autooffice --version` tersedia lewat `python -m autooffice` dan subprocess;
- modul entry point tidak menjalankan CLI saat diimpor;
- working directory tes tidak mengubah state build pengguna.

Tes ini tidak membangun DOCX atau PPTX nyata.

## Distribusi

Jalur rilis yang diuji adalah repo-local. Wheel standalone belum menjadi jalur
distribusi resmi. Bila wheel diperlukan nanti, package data dan entry point
sudah dideklarasikan, tetapi validasi wheel harus ditambahkan lebih dulu.

Jangan mengandalkan `pip install -e .` global untuk dokumentasi pengguna.
Perintah resmi selalu memakai `uv run --project <repo> autooffice`.

## Menjalankan tes

```bash
uv run --project <repo> --extra dev pytest tests/cli tests/docx
uv run --project <repo> --extra dev pytest -m "not integration and not packaging and not slow"
uv run --project <repo> --extra dev pytest
```

Suite berjalan di Windows, Linux, dan macOS. Tidak ada tes Word, PowerPoint,
COM, atau PDF. Lihat [testing.md](testing.md).
