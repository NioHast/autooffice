# Sistem Layout Deck

Halaman ini menjelaskan cara AutoOffice menempatkan isi tanpa koordinat
authoring. Kontrak normatifnya ada di
[spesifikasi layout](../contracts/layout-spec.md); daftar slot dan row yang
mengikat ada di
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml).
Cara memilih layout saat menulis YAML ada di
[deck-authoring.md](../user/deck-authoring.md).

## Kanvas dan grid

Template memakai kanvas 16:9 dengan grid 12 kolom. Nilai margin, gutter, row
gap, lebar slide, dan tinggi baris adalah token design system, bukan angka
author. Generator template menghitung posisi shape dari:

```text
content_width = slide_width - margin_left - margin_right
column_width  = (content_width - 11 * gutter) / 12
span_width(n) = n * column_width + (n - 1) * gutter
```

Rumus itu hidup di generator dan spec, bukan di YAML. Build tidak menghitung
ulang posisi.

## Template sebagai sumber geometri

Ada satu slide template per layout dan theme. Setiap slot menjadi shape
`ph_<slot>`; slot metric menjadi `ph_<slot>_value` dan `ph_<slot>_label`.
Binder meng-clone slide layout lalu mengisi shape tersebut.

- Posisi dan ukuran berasal dari template.
- Binder mempertahankan rect placeholder saat mengganti tabel, chart, gambar,
  atau diagram.
- Placeholder yang tidak dipakai dihapus.
- Nama shape final tidak memakai prefix `ph_`.
- Tidak ada layout engine runtime atau `LayoutPlan`.

## Slot, row, dan span

Spec layout menyimpan row berurutan. Setiap row punya `weight` relatif dan
daftar slot. `spans` dapat menimpa span global untuk layout tertentu,
misalnya 7+5 pada `image-split`.

Author hanya menulis nama slot. Author tidak menulis `span`, `row`, `type`,
`role`, atau koordinat. Slot opsional yang tidak hadir tidak menggeser slot
lain karena posisi sudah tetap di template.

## min_one_of

Sebagian layout membutuhkan minimal satu slot dari grup:

- `toc`: `group1`, `group2`, atau `group3`;
- `kpi`: `kpi1`, `kpi2`, `kpi3`, atau `kpi4`.

Slot lain ditandai wajib atau opsional di `LAYOUT_RULES`. Schema menolak
slide yang kehilangan slot wajib atau grup minimal satu.

## Alignment dan komposisi

Alignment teks dan tinggi row ditetapkan saat template dibuat. `cover` dan
`closing` memakai teks rata tengah; layout lain rata kiri. Tidak ada
`vertical_align`, offset, atau centering runtime.

Bila isi lebih panjang dari rect, teks dapat meluber. Engine tidak menggeser
row, memperkecil font, atau memotong teks.

## Overflow

- Tidak ada pengukuran teks runtime untuk shape umum.
- Hanya tinggi tabel yang diukur memakai metrik Liberation Sans.
- Tabel yang melebihi tinggi rect menghasilkan warning dan build tetap jalan.
- Tabel di atas 12 kolom atau 30 baris data adalah error schema.
- Tidak ada autofit, shrink, ellipsis, atau crop teks otomatis.
- Gambar dan diagram memakai contain; tidak ada regangan.

## Tanpa absolute positioning

Schema menolak field geometri dan style di authoring, termasuk `x`, `y`,
`left`, `top`, `width`, `height`, `span`, `position`, `font_size`, `color`,
`margin`, dan `padding`. Larangan ini berlaku pada YAML, bukan pada XML output.
Binder boleh menulis koordinat ke PPTX karena ia memakai rect template.

## Invariant

- Satu template per theme; 16 layout per template.
- Geometri hanya berasal dari spec/token/template.
- Slot wajib dan `min_one_of` ditegakkan schema.
- Placeholder unik dan cocok dengan spec.
- Dua theme hanya berbeda warna.
- Tidak ada `rows` author atau layout custom.
- Semua spacing, ukuran font, dan line-height berasal dari token/template.
- Hasil layout deterministik untuk input yang sama.
