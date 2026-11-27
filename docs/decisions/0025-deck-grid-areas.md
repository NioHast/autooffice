# ADR 0025: Grid Areas pada Template Deck

- Status: diterima
- Tanggal: 2026-11-27
- Pemilik: deck owner
- Keputusan terkunci: L06
- Rujukan: [ADR 0004](0004-layouts-and-rendering.md),
  [ADR 0007](0007-slot-span.md), [ADR 0009](0009-explicit-custom-rows.md),
  [kontrak layout](../contracts/layout-spec.md), dan
  [kontrak block](../contracts/block-spec.md)

## Konteks

Deck v2 memakai model **rows-of-slots**. Setiap layout memiliki row berurutan;
setiap row punya `weight` relatif dan daftar slot. Lebar slot ditentukan `span`
global di spec dan dapat ditimpa `spans` pada row tertentu. Generator template
menghitung rect sekali dari row, bobot, span, dan token; binder hanya mengisi
shape yang sudah ada. Author tidak pernah menulis geometri.

Model itu cukup untuk 16 layout yang ada, tetapi menjadi sempit ketika satu
area perlu menempati beberapa baris sekaligus, misalnya area kode yang tinggi
atau area tabel yang lebih besar dari satu row. Menambah layout baru untuk
setiap komposisi akan menggandakan katalog dan memutus janji bahwa 16 nama
layout tetap stabil. Menaruh koordinat di YAML author juga bukan pilihan:
kontrak melarangnya dan template native tidak boleh dihitung ulang saat build.

Bersamaan dengan itu, deck membutuhkan komponen `code` dan `quote`, serta
varian ukuran tabel. Ketiganya membutuhkan tinggi area yang dapat dinyatakan
dan diperiksa, bukan sekadar slot teks dalam satu row.

## Keputusan

1. Spec template memakai **grid areas** versi 2:

   ```text
   version: 2
   grid: {columns: 12}
   layouts.<nama>:
     rows:   [{weight: <float>}]
     areas:  [{name, row, column, column_span, row_span?}]
   ```

   `grid.columns` wajib sama dengan token grid theme, yaitu 12. Spec dengan
   jumlah kolom lain ditolak `DECK-TEMPLATE`. Setiap `weight` wajib angka
   positif finite; `.nan` dan `.inf` ditolak saat spec dibaca.

2. Katalog tetap 16 layout dengan nama yang sama. Nama area memakai nama slot
   lama (`title`, `lead`, `points`, `note`, dan seterusnya), sehingga field
   YAML author tidak berubah. Area boleh menempati beberapa baris dan kolom;
   area tidak boleh bertumpuk dan seluruh area harus berada di dalam grid.
3. Geometri tetap dihitung generator template dari `rows`, `areas`, token, dan
   theme. Tidak ada koordinat di YAML. Binder tidak membuat shape baru: area
   sudah ada di template dan binder hanya mengisi shape tersebut.
4. Tipe block author menjadi sembilan: `text`, `bullets`, `metric`, `table`,
   `chart`, `image`, `diagram`, `code`, dan `quote`. `table` menerima
   `size: s | m | l` dengan ukuran teks sel 13/15/17 pt dan default `m`
   (15 pt); `code` memakai `{text}`; `quote` memakai `{text, source?}`.
   `language` bukan field payload code dan tidak dirender.
5. Kapasitas area dihitung binder saat build:
   - tabel: `tinggi minimum = Σ baris × tinggi varian + header`; tinggi aktual
     = `max(minimum, hasil ukur wrap)` dengan tiap baris `max(tinggi varian,
     hasil ukur wrap sel)`. Ukur memakai metrik Liberation Sans, padding, line
     height token, dan header; token panjang tanpa spasi dihitung
     `ceil(lebar_token / lebar_kolom)`. Semua baris termasuk header ≤ tinggi
     area.
   - code: wrap mati. Kapasitas karakter per baris =
     `floor(lebar_area / (0,6 em × size))`; setiap baris harus ≤ kapasitas,
     karakter lebar (CJK) dihitung 2, dan tab ditolak dengan `DECK-SCHEMA`
     (indentasi memakai spasi). Total tinggi baris harus ≤ tinggi area.
   - quote: wrap aktif. Kapasitas per baris =
     `floor(lebar_area / (0,5 em × size))`; jumlah baris visual per paragraf =
     `ceil(lebar_tampil / kapasitas)`, karakter lebar dihitung 2, dan baris
     `source` ikut dihitung. Total tinggi harus ≤ tinggi area.
   - **semua** overflow tabel, termasuk tabel tanpa `size` yang memakai default
     `m`, serta overflow code dan quote, gagal dengan **DECK-FIT** saat build,
     bukan warning yang tetap menulis output.
   - `check` dan `--dry-run` tidak menghitung kapasitas; keduanya hanya
     memvalidasi input (schema, template, copy, transkrip, aset). **DECK-FIT**
     baru muncul saat build.
6. Ukuran font, tinggi baris tabel per varian, dan line height code/quote
   berasal dari `tokens.yaml` serta `themes.yaml`. Author tidak menulis angka
   tersebut. Estimasi kapasitas code dan quote konservatif dan deterministik,
   bukan pengukuran font runtime; font tidak di-embed.

## Konsekuensi

- Test kontrak spec, template, schema, binder, dan kapasitas harus berubah.
  Test lama untuk row/span tetap relevan sebagai validasi area, tetapi
  ekspektasi bentuk spec dan rect template harus disesuaikan.
- Kedua template theme harus di-rebaseline: generator dijalankan ulang, hash
  template diperbarui, dan hasilnya direview. Template tidak diedit manual.
- Area yang bertumpuk, keluar grid, atau memiliki span tidak sah harus gagal
  saat validasi spec, bukan saat render.
- Author tetap tidak bisa menulis `rows`, `areas`, `span`, atau koordinat di
  `deck.yaml`. Perubahan ini tidak menambah layout `custom`.
- **DECK-FIT** menjadi kegagalan build yang nyata. Author harus memperkecil isi,
  memecah slide, atau memilih varian tabel yang lebih kecil; build tidak akan
  mengecilkan font atau memotong isi secara diam-diam.
- Rincian aturan kapasitas (varian tabel 13/15/17 pt, batas karakter code,
  estimasi wrap quote) adalah turunan kontrak layout/block dan token. Perubahan
  nilai rinci tersebut tidak memerlukan ADR baru selama prinsip "semua overflow
  gagal dengan DECK-FIT" tetap.
- Tidak ada layout engine runtime baru. Generator tetap menghitung geometri
  sekali; build tidak menghitung ulang posisi.

## Alternatif yang ditolak

- **Koordinat bebas di YAML author.** Ditolak karena mengembalikan absolute
  positioning, melanggar kontrak token, dan membuat template native tidak lagi
  menjadi sumber geometri. Author juga tidak dapat menjaga konsistensi visual
  lintas 16 layout.
- **Autofit atau shrink font.** Ditolak karena menyembunyikan isi yang tidak
  muat, mengubah ukuran di luar token, dan membuat hasil bergantung pada isi
  runtime. Deck yang dipublikasikan bisa berbeda dari yang direview.
- **Warning diam saat kapasitas terlampaui.** Ditolak karena output tetap
  dianggap berhasil meskipun tabel, code, atau quote terpotong secara visual.
  Kegagalan harus terlihat sebagai **DECK-FIT**.
- **Menambah layout baru untuk setiap komposisi.** Ditolak karena nama 16
  layout adalah kontrak author dan setiap layout baru menambah beban template,
  test, dan migrasi.
- **Mempertahankan rows-of-slots tanpa area.** Ditolak karena area yang
  menempati beberapa baris tidak dapat dinyatakan, dan kapasitas code/quote
  tidak punya tinggi area yang jelas.

## Mengapa non-goal lama "custom rows/span" dibalik

Non-goal lama berasal dari [ADR 0004](0004-layouts-and-rendering.md) dan
[ADR 0009](0009-explicit-custom-rows.md): v1 mengizinkan author menulis `rows`
dan `span` bebas, termasuk layout `custom`. V2 menghapus permukaan author itu
karena geometri harus berasal dari template, bukan dari YAML. Alasan tersebut
tetap berlaku dan **tidak** dibalik: `deck.yaml` masih menolak `rows`, `span`,
dan `layout: custom`.

Yang dibalik adalah cakupannya yang terlalu luas. Larangan itu juga membuat
spec template tidak bisa menyatakan area yang menempati beberapa baris, padahal
area adalah data template milik repo, bukan input author. Grid areas
memindahkan `rows`/span ke sisi template yang memang berwenang atas geometri,
sambil mempertahankan larangan yang sama di sisi author. Dengan begitu tujuan
lama (tidak ada authoring geometri bebas) tercapai, sementara kebutuhan
komposisi 16 layout tetap dapat dinyatakan.

## Status

Diterima. Perubahan bentuk spec grid areas, daftar 16 layout, atau himpunan tipe
block memerlukan ADR baru. Perubahan rincian aturan **DECK-FIT** — varian tabel
13/15/17 pt, default `m` 15 pt, kapasitas code/quote, dan cakupan semua tabel —
tidak memerlukan ADR baru karena aturan itu mengikuti kontrak layout/block dan
token.

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
