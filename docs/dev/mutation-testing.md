# Mutation Testing

Mutation testing manual bukan bagian gate default. Halaman ini mencatat status
tooling dan batasnya setelah cutover engine deck. Konfigurasi yang ada sekarang
masih historis dan belum menjadi scope aktif engine v2.

## Status saat ini

`tools/mutation/cosmic-ray.toml` dan
`tools/mutation/cosmic-ray-title-case.toml` masih menunjuk modul deck lama
seperti `model/keys.py`, `model/bindings.py`, `layout/spec.py`, dan
`copy/rules/title_case.py`. Modul tersebut tidak ada lagi di engine deck v2.

Karena itu:

- jangan menjalankan konfigurasi itu dan menganggap hasilnya mewakili engine
  sekarang;
- jangan mengutip mutation score lama sebagai bukti kualitas deck v2;
- mutation testing deck v2 belum memiliki sesi resmi;
- perbarui konfigurasi ke modul yang ada dan test yang relevan sebelum
  menjalankan sesi baru.

## Tool

Tool yang dipakai pada catatan historis adalah cosmic-ray 8.9.0, dipin di
`[project.optional-dependencies].dev`. Mutmut tidak dipakai karena rantai
dependensinya membutuhkan build native pada Python 3.15 Windows.

Cosmic-ray hanya berguna bila `module-path` dan `test-command` menunjuk kode
yang benar-benar ada. Konfigurasi yang menunjuk modul hilang akan gagal sebelum
mutasi dijalankan.

## Kandidat scope deck v2

Bila mutation testing diaktifkan lagi, kandidat yang masuk akal adalah modul
pure-logic yang menjadi kontrak:

- `src/autooffice/deck/config/schema.py`
- `src/autooffice/deck/math/text.py`
- `src/autooffice/deck/model/ir.py`
- `src/autooffice/deck/copy/rules/*.py`
- `src/autooffice/deck/slides/state.py`
- `src/autooffice/deck/verify/output.py`

Modul renderer dan adapter Google lebih mahal dan lebih cocok diuji lewat
contract test dan verifier output, bukan mutasi seluruh file.

## Perintah setelah konfigurasi diperbarui

```bash
uv sync --extra dev
mkdir -p .autooffice-build/mutation
uv run --no-sync cosmic-ray init tools/mutation/cosmic-ray.toml \
    .autooffice-build/mutation/critical.sqlite
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync cosmic-ray exec \
    tools/mutation/cosmic-ray.toml .autooffice-build/mutation/critical.sqlite
```

Baseline dan dump:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync cosmic-ray baseline \
    tools/mutation/cosmic-ray.toml
uv run --no-sync cosmic-ray dump \
    .autooffice-build/mutation/critical.sqlite > results.jsonl
```

## Membaca survivor

Mutation score adalah diagnostik, bukan target. Klasifikasikan survivor:

- **Equivalent mutant**: perilaku tidak berubah.
- **Assertion gap**: test tidak memeriksa nilai atau offset penting.
- **Boundary gap**: batas indeks, angka, atau durasi tidak diuji.
- **Control-flow gap**: cabang `continue`/`break` atau fallback tidak diuji.

Jangan mengubah production code atau test hanya untuk menaikkan skor. Catat
survivor dan serahkan keputusan ke owner modul.

## Kenapa bukan gate default

Satu modul kecil dapat memakan beberapa menit; scope penuh jauh lebih lama.
Gate default memakai coverage berbasis risiko dan checker deterministik; lihat
[quality-gates.md](quality-gates.md) dan [testing.md](testing.md).
