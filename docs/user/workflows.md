# Alur Kerja

Halaman ini merangkum urutan perintah yang dipakai agent dan penulis. Alur
images-only menempatkan render gambar di authoring, bukan di build; lihat
[ADR 0027](../decisions/0027-images-only.md) dan
[panduan figures](figures.md). Perintah figures dan flag `--json` sudah
tersedia.

## Tugas dan perintah

| Tugas | Perintah | Catatan |
| --- | --- | --- |
| Diagram terbaru | `figures-check` | Langkah gate `tools/quality/check_figures.py`; manual: `uv run python tools/figures/build.py --root . --check` setelah `--render`. |
| Caption, tabel, atau alt | `uv run autooffice check <input> --json` | Validasi cepat tanpa menulis output; stdout hanya JSON. |
| Build final | `uv run autooffice build <input> --target <target> --json` | Target `docx` untuk `.md`, `pptx` atau `slides` untuk `.yaml`. |
| Update field atau PDF | Pengguna, bukan agent | Buka Word/PowerPoint, update field, lalu ekspor PDF manual. |

`figures-check` memastikan source di `figures/src/`, output di `figures/out/`,
dan manifest `figures/figures.json` konsisten. Gate menjalankan langkah ini
sebelum deck-corpus; jalankan `--check` manual bila perlu diagnosis.

`check --json` dan `build --json` mengeluarkan satu objek JSON di stdout, tanpa
log manusia. Untuk DOCX, `check` memvalidasi front matter, caption tabel, alt
text gambar, dan urutan heading tanpa menjalankan Pandoc. Untuk deck, `check`
memvalidasi schema, copy, transkrip, serta keberadaan gambar yang dirujuk.

## Larangan

- Jangan menyinkronkan aset dengan copy, `md5sum`, atau skrip manual. Output
  figures hanya ditulis oleh alat figures.
- Jangan mengedit DOCX, PPTX, PDF, atau PNG/JPEG hasil build/render.
- Jangan menambahkan PNG tanpa source di `figures/src/`.
- Jangan memakai Word COM, update field otomatis, atau ekspor PDF otomatis.
- Jangan mengedit manifest `figures/figures.json` dengan tangan.

## Urutan yang disarankan

1. Ubah `document.md`, `deck.yaml`, atau source di `figures/src/`.
2. Render figures bila source berubah:
   `uv run python tools/figures/build.py --root . --render`.
3. Jalankan `uv run python tools/figures/build.py --root . --check` atau
   `figures-check`.
4. Jalankan `check` untuk caption, tabel, dan alt.
5. Jalankan build final. Setelah build, pengguna membuka hasil di Word atau
   PowerPoint untuk update field dan ekspor PDF.

Build tidak merender diagram. Bila output figures basi atau tidak ada,
`figures-check` gagal sebelum build; perbaiki source lalu render, jangan
menyalin berkas lama.

## Kapan agent berhenti

Setelah `build --json` mengembalikan `ok: true` tanpa issue, agent berhenti.
Jangan membuka DOCX/PPTX dan jangan menulis skrip `python-docx`/`python-pptx`
untuk memeriksa ulang hal yang sudah diperiksa build.

Verifier build mencakup:

| Target | Diperiksa |
| --- | --- |
| DOCX | caption (prefix dan field), tabel, alt gambar, field, path absolut di paket |
| PPTX | jumlah dan isi slide, tabel, gambar, chart, alt |

Yang **tidak** diverifikasi dan tetap menjadi tanggung jawab pengguna:

- tampilan visual dan estetika;
- pagination Word dan posisi akhir halaman;
- update field/TOC di Word atau PowerPoint;
- ekspor PDF;
- substitusi font di mesin lain.

Inspeksi manual hanya dilakukan bila:

1. `build --json` mengembalikan `ok: false` atau issue;
2. pengguna memintanya;
3. tugasnya memang QA visual, bukan verifikasi struktural.

Agent tidak boleh mengklaim "tampilan sudah benar" berdasarkan `ok: true`.
