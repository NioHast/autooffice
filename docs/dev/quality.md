# Kualitas Manual: Mutation dan Visual

Status: mutation testing dan verifikasi visual tidak dijalankan otomatis oleh
gate. Halaman ini mencatat batas keduanya agar tidak diklaim sebagai penegakan
yang tidak ada.

## Mutation testing

Mutation testing bersifat manual dan bukan langkah `tools/quality/gate.py`.
Konfigurasi `tools/mutation/cosmic-ray.toml` dan
`tools/mutation/cosmic-ray-title-case.toml` masih menunjuk modul deck lama
seperti `model/keys.py`, `model/bindings.py`, `layout/spec.py`, dan
`copy/rules/title_case.py`. Modul itu tidak ada lagi di engine deck v2.

Konsekuensinya:

- jangan menjalankan konfigurasi itu dan menganggap hasilnya mewakili engine
  sekarang;
- jangan mengutip mutation score lama sebagai bukti kualitas deck v2;
- perbarui `module-path` dan `test-command` ke modul serta test yang ada sebelum
  memulai sesi baru.

Kandidat scope yang masuk akal adalah modul pure-logic yang menjadi kontrak:
`schema.py`, `math/text.py`, `model/ir.py`, `copy/rules/*.py`,
`slides/state.py`, dan `verify/output.py` di bawah
`src/autooffice/deck/`. Renderer dan adapter Google lebih mahal dan lebih cocok
diuji lewat contract test serta verifier output.

Setelah konfigurasi diperbarui, sesi manual memakai cosmic-ray 8.9.0 dari extra
`dev`:

```bash
uv sync --extra dev
mkdir -p .autooffice-build/mutation
uv run --no-sync cosmic-ray init tools/mutation/cosmic-ray.toml \
    .autooffice-build/mutation/critical.sqlite
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync cosmic-ray exec \
    tools/mutation/cosmic-ray.toml .autooffice-build/mutation/critical.sqlite
```

Mutation score adalah diagnostik, bukan target. Klasifikasikan survivor sebagai
equivalent mutant, assertion gap, boundary gap, atau control-flow gap. Jangan
mengubah production code atau test hanya untuk menaikkan skor; catat survivor
dan serahkan keputusan ke owner modul.

## Verifikasi visual

Harness visual dihapus bersama jalur COM/PDF. Tidak ada `pywin32`, PowerPoint
desktop, atau lock COM. `pytest.ini` hanya mendaftarkan marker `unit`,
`integration`, `packaging`, dan `slow`.

Verifikasi visual dilakukan manual:

1. Build PPTX dengan `uv run autooffice build deck.yaml --target pptx`.
2. Buka PPTX di PowerPoint, Google Slides, atau LibreOffice.
3. Periksa layout, overflow, chart, tabel, dan gambar.
4. Bila perlu, ekspor PDF manual dan review hasilnya. Lihat
   [Ekspor PDF Manual](../user/pdf-export.md).

Verifikasi otomatis yang tersedia adalah invariant struktur PPTX di
`tests/deck/`, bukan golden visual, screenshot, atau pixel diff. Font PPTX
adalah Arial tanpa embedding; di lingkungan tanpa Arial, aplikasi dapat
melakukan substitusi. Karena itu pixel diff lintas mesin tidak menjadi target
gate. Warna chart per seri dan overflow teks umum juga belum diverifikasi
visual.

## Rujukan

- [Testing](testing.md)
- [Quality gates](quality-gates.md)
- [Kontrak renderer PPTX](../contracts/pptx-renderer.md)
- [Kontrak design token](../contracts/design-token.md)
