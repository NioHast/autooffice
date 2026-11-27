# Kontribusi

Panduan ini untuk perubahan kode, data format, tes, dan dokumentasi. Baca
[architecture.md](architecture.md), [docx-engine.md](docx-engine.md), dan
[indeks kontrak AutoOffice](../contracts/) sebelum mengubah pipeline.

## Setup

```bash
uv sync --project <repo> --extra dev
uv run --project <repo> autooffice --version
uv run --project <repo> pytest tests/cli tests/docx
```

`uv.lock` harus ikut berubah bila `pyproject.toml` berubah. Jalankan
`uv lock`, bukan mengedit lock manual.

## Menjalankan tes

```bash
uv run --project <repo> pytest tests/cli tests/docx
uv run --project <repo> pytest -m "not integration and not packaging and not slow"
uv run --project <repo> pytest
```

Suite AutoOffice berada di `tests/cli`, `tests/deck`, `tests/deck`,
`tests/design`, `tests/docx`, `tests/google`, `tests`,
`tests`, dan `tests/tools`. Tidak ada tes Word, PowerPoint, COM, atau
PDF. Suite berjalan di Windows, Linux, dan macOS.

Jalankan tes CLI dan DOCX lebih dulu untuk perubahan yang menyentuh kedua area
tersebut.

## Aturan kode

- Python 3.15 dan type hint modern.
- Satu tanggung jawab per modul. Filter tidak memuat logika package; package
  tidak memuat transformasi AST.
- Filter hanya menerima dan menulis dokumen JSON Pandoc; tidak membuka berkas
  dan tidak menulis stdout selain JSON.
- Package pass hanya memutasi part yang dideklarasikan dan menyimpan sekali.
- Error memakai subclass `DocxNextError`; jangan menelan error menjadi warning
  kecuali kontrak mengizinkan.
- Jangan menambah workaround, monkey patch, atau dead code.
- Jangan menambah dependensi tanpa memperbarui `pyproject.toml` dan `uv.lock`.

## Aturan engine dan data

- Urutan build didefinisikan di `autooffice/docx/engine/pipeline.py`. Mengubah
  urutan berarti memperbarui kontrak dan tes.
- Skema front matter di `autooffice/docx/config/schema.py` bersifat tertutup.
  Key baru harus memiliki konsumen nyata dan tes positif/negatif.
- Jangan menambah key yang tidak dibaca kode.
- Nilai visual ditulis di `tools/reference/build.py`, bukan di filter atau
  package. Setelah mengubah builder, regenerasi `reference.docx` dan jalankan
  `tests/tools/test_reference_build.py`.
- Data paket dibaca lewat `src/autooffice/docx/config/resolve.py`; jangan
  menambah fallback ke akar repo atau direktori kerja.

## Aturan dokumentasi

- Semua perintah `autooffice` ditulis sebagai
  `uv run --project <repo> autooffice ...`.
- Output pengguna ditulis di samping `document.md` atau `deck.yaml`; contoh
  ditulis di `examples/<name>/out/`. Jangan mendokumentasikan `build/` atau
  `review/`.
- Jangan merujuk path atau alat yang sudah dihapus.
- Jangan memakai em dash atau en dash.
- Tautan internal harus relatif dan menunjuk berkas yang ada.
- Jangan mengklaim fitur yang belum ada. TOC dan daftar DOCX memakai field
  native; isinya diperbarui Word. Daftar tabel/gambar/persamaan memakai
  `TOC \c` dengan identifier `SEQ`; daftar lampiran memakai `TC` dan `TOC \f`.
  Angka bab caption adalah teks hasil build, bukan field. AutoOffice tidak
  memakai COM dan tidak membangun PDF; ekspor dilakukan di luar pipeline.
- Dokumentasi pengguna ada di `docs/user/`; detail implementasi di
  `docs/dev/`. Jangan menduplikasi isi yang sama di dua tempat.

## Perubahan kontrak

Kontrak ada di `docs/contracts/`. Perubahan yang mengubah perilaku publik
harus:

1. memperbarui kontrak;
2. menambah atau memperbarui tes;
3. mencatat keputusan di `docs/decisions/` bila keputusan arsitektural;
4. memperbarui dokumentasi pengguna bila perilaku terlihat pengguna.

Jangan mengubah kontrak hanya agar tes lama lulus. Perbaiki implementasi atau
tes sesuai kontrak.

## Checklist sebelum selesai

- [ ] Perubahan hanya menyentuh area yang menjadi tanggung jawab.
- [ ] `uv run python tools/quality/gate.py` lulus.
- [ ] Tes integrasi terkait lulus atau dijelaskan alasannya.
- [ ] Tidak ada path atau alat lama yang diperkenalkan kembali.
- [ ] Tidak ada output build atau file sementara yang ikut dilacak.
- [ ] Dokumentasi dan tautan diperbarui.
- [ ] Tidak ada em dash atau en dash di dokumentasi.
- [ ] `git diff` diperiksa dan tidak berisi perubahan yang tidak disengaja.
