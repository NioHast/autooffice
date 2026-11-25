# Template deck v2

Folder ini menghasilkan dua template PPTX review visual untuk deck v2:
`template-indigo.pptx` dan `template-hitam.pptx`. Generator membaca
[`template-spec.yaml`](../../src/autooffice/deck_next/data/template-spec.yaml)
di package `autooffice.deck_next`, lalu mengambil warna, tipografi, grid, dan
spacing dari [tokens.yaml](../../src/autooffice/design/data/tokens.yaml) serta
[themes.yaml](../../src/autooffice/design/data/themes.yaml). Tidak ada warna,
ukuran font, margin, atau koordinat yang ditulis di spec.

## Build

```bash
uv run python tools/deck_template/build.py
uv run python tools/deck_template/build.py --check
```

Build menulis tiga berkas ke `src/autooffice/deck_next/data/templates/`:

- `template-indigo.pptx`
- `template-hitam.pptx`
- `templates.sha256`

`--check` hanya membaca berkas dan manifest, lalu gagal bila hash tidak cocok.
Gunakan `--out-dir <path>` bila ingin menulis ke direktori lain tanpa mengubah
template yang di-commit.

Kedua PPTX memakai kanvas 16:9 dari token, satu slide per layout, layout
`Blank`, dan nama shape `ph_<slot>`. Slot metric menjadi dua shape,
`ph_<slot>_value` dan `ph_<slot>_label`. Slot `table`, `chart`, `diagram`, dan
`image` berupa persegi berlabel, bukan objek native.

## Bobot row

`weight` di `layouts.<layout>.rows` adalah tinggi relatif. Tinggi row dihitung
dari sisa area konten setelah `row_gap` token, lalu dibagi menurut bobot.
Judul dan catatan memakai bobot kecil; isi, langkah, dan media memakai bobot
besar. Tidak ada nilai absolut di spec.

## Menambah layout

1. Tambahkan ID layout ke `LAYOUT_NAMES` di [build.py](build.py). Daftar ini
   adalah kontrak 16 layout di panduan deck; menambah layout berarti mengubah
   kontrak itu.
2. Tambahkan blok `layouts.<id>.rows` di
   [`template-spec.yaml`](../../src/autooffice/deck_next/data/template-spec.yaml).
   Setiap row berisi `weight` dan urutan `slots`; jumlah span satu row maksimal
   12.
3. Pakai slot yang sudah ada, atau tambahkan slot global dengan `type`, `role`,
   `span`, dan `sample`. Untuk `type: metric`, tambahkan juga `sample_label`.
4. Jalankan build, review visual kedua theme, lalu commit kedua PPTX dan
   `templates.sha256` bersama spec.
5. Jalankan `uv run python tools/deck_template/build.py --check`.

## Jangan edit PPTX manual

Jangan membuka PowerPoint lalu menyimpan ulang template. Save ulang mengubah
ZIP, metadata, dan hash; perubahan desain akan hilang pada build berikutnya.
Ubah [`template-spec.yaml`](../../src/autooffice/deck_next/data/template-spec.yaml)
atau token, jalankan generator, lalu review hasil
baru. `--check` akan menolak template yang berbeda dari manifest.
