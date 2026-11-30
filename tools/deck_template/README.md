# Template deck v2

Folder ini menghasilkan dua template PPTX review visual untuk deck v2:
`template-indigo.pptx` dan `template-hitam.pptx`. Generator membaca
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml)
di package `autooffice.deck`, lalu mengambil warna, tipografi, grid, dan
spacing dari [tokens.yaml](../../src/autooffice/design/data/tokens.yaml) serta
[themes.yaml](../../src/autooffice/design/data/themes.yaml). Tidak ada warna,
ukuran font, margin, atau koordinat yang ditulis di spec.

## Build

```bash
uv run python tools/deck_template/build.py
uv run python tools/deck_template/build.py --check
```

Build menulis tiga berkas ke `src/autooffice/deck/data/templates/`:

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

## Slot baris bernomor

Slot `type: toc_group` memakai lima baris shape dan slot `type: list_items`
memakai tujuh baris shape. Setiap baris menghasilkan nomor, teks, dan divider
dengan nama `ph_<area>_numN`, `ph_<area>_textN`, dan `decor_<area>_divN`; layout
`list` memakai `ph_itemN_num`, `ph_itemN_text`, dan `decor_itemN_div`.

`sample` pada kedua slot wajib memuat minimal sebanyak baris shape tersebut:
lima baris untuk `toc_group` dan tujuh baris untuk `list_items`. Generator
memakai baris sample sebagai teks/nomor contoh template dan mengangkat
`TemplateError` bila jumlahnya kurang. Binder nanti hanya mempertahankan baris
yang dipakai deck dan menghapus sisanya; jadi sample tidak boleh dipendekkan.

## Geometri layout

Katalog layout memakai `frame: true` dengan rect absolut `x`, `y`, `width`,
dan `height` dalam inci. Parser tetap menerima layout grid dengan bobot row
`weight`; tinggi row dihitung dari sisa area konten setelah `row_gap` token,
lalu dibagi menurut bobot. Tidak ada koordinat EMU di spec.

## Menambah layout

1. Tambahkan ID layout ke `LAYOUT_NAMES` di
   [`src/autooffice/deck/template/spec.py`](../../src/autooffice/deck/template/spec.py).
   Daftar itu adalah kontrak layout; menambah layout berarti mengubah kontrak
   tersebut. Katalog generated di `docs/contracts/layout-spec.md` adalah
   cermin daftar ini.
2. Tambahkan blok `layouts.<id>` di
   [`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml).
   Layout frame memakai `areas: [{name, x, y, width, height, surface?}]`;
   layout grid memakai `rows` berbobot dan area dengan `row`, `column`,
   `column_span`, serta `row_span` opsional.
3. Pakai slot yang sudah ada, atau tambahkan slot global dengan `type`, `role`,
   dan `sample`. Untuk `type: metric`, tambahkan juga `sample_label`; untuk
   `type: card`, tambahkan teks contoh internal kartu.
4. Jalankan build, review visual kedua theme, lalu commit kedua PPTX dan
   `templates.sha256` bersama spec.
5. Jalankan `uv run python tools/deck_template/build.py --check`.

## Jangan edit PPTX manual

Jangan membuka PowerPoint lalu menyimpan ulang template. Save ulang mengubah
ZIP, metadata, dan hash; perubahan desain akan hilang pada build berikutnya.
Ubah [`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml)
atau token, jalankan generator, lalu review hasil
baru. `--check` akan menolak template yang berbeda dari manifest.
