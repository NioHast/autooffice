# Sistem Layout Deck

Halaman ini menjelaskan cara AutoOffice menempatkan isi tanpa koordinat
authoring. Kontrak normatifnya ada di
[spesifikasi layout](../contracts/layout-spec.md); satu sumber spec adalah
`template/spec.py`, dengan data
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

Ada satu slide template per layout dan theme. Setiap area menjadi shape
`ph_<area>`; slot metric menjadi `ph_<slot>_value` dan `ph_<slot>_label`.
Binder meng-clone slide layout lalu mengisi shape tersebut.

- Posisi dan ukuran berasal dari template.
- Binder mempertahankan rect area saat mengganti tabel, chart, gambar,
  diagram, code, atau quote.
- Binder tidak membuat shape area baru.
- Placeholder yang tidak dipakai dihapus.
- Nama shape final tidak memakai prefix `ph_`.
- Tidak ada layout engine runtime atau `LayoutPlan`.

## Rows dan area

Spec v2 menyimpan daftar row berbobot dan daftar area bernama:

```text
rows:   [{weight: <float>}]
areas:  [{name, row, column, column_span, row_span?}]
```

Area boleh menempati beberapa baris dan kolom, tidak boleh bertumpuk, dan
harus berada di dalam grid. Nama area sama dengan nama slot author. Author
hanya menulis nama area; author tidak menulis `rows`, `areas`, `span`, `type`,
`role`, atau koordinat. Area opsional yang tidak hadir tidak menggeser area
lain karena posisi sudah tetap di template.

- `weight` row wajib angka positif finite; `.nan` dan `.inf` ditolak.
- `grid.columns` wajib sama dengan token grid theme, yaitu 12; spec lain
  ditolak `DECK-TEMPLATE`.

## Aturan min-one dari spec

Sebagian layout membutuhkan minimal satu area dari grup:

- `toc`: `group1`, `group2`, atau `group3`;
- `kpi`: `kpi1`, `kpi2`, `kpi3`, atau `kpi4`.

Grup itu dibentuk dari penanda `min_one` pada spec slot. Tidak ada konstanta
`MIN_ONE_OF` atau field `min_one_of` terpisah; schema menurunkan grup langsung
dari spec. Slot lain ditandai wajib atau opsional di `LAYOUT_RULES`. Schema
menolak slide yang kehilangan slot wajib atau seluruh anggota grup min-one.

## Alignment dan komposisi

Alignment teks dan tinggi area ditetapkan saat template dibuat. `cover` dan
`closing` memakai teks rata tengah; layout lain rata kiri. Tidak ada
`vertical_align`, offset, atau centering runtime.

Bila isi teks umum lebih panjang dari rect, teks dapat meluber. Engine tidak
menggeser area, memperkecil font, atau memotong teks.

## Kapasitas dan DECK-FIT

- Tabel: tinggi minimum tiap baris diukur dari teks sel, padding, wrap, dan line
  height; tinggi baris varian menjadi batas bawah. Semua baris termasuk header
  harus kurang dari atau sama dengan tinggi area. `size` adalah `s` 13 pt, `m`
  15 pt (default), atau `l` 17 pt.
- Code: wrap dimatikan. Batas karakter per baris berasal dari lebar shape dan
  metrik monospace 0,6 em; baris terlalu panjang atau total tinggi melebihi
  area menjadi **DECK-FIT**.
- Quote: wrap aktif. Baris visual diestimasi dari lebar shape dan metrik 0,5
  em; baris `source` ikut dihitung. Bila melebihi tinggi area, build gagal
  dengan **DECK-FIT**.
- Estimasi code dan quote konservatif, bukan pengukuran font runtime.
- Semua overflow tabel, code, dan quote gagal dengan **DECK-FIT**. Tidak ada
  autofit, shrink, ellipsis, warning diam, atau output final yang tetap ditulis.
- Tabel di atas 12 kolom atau 30 baris data adalah error schema.
- Gambar dan diagram memakai contain; tidak ada regangan.

## Tanpa absolute positioning

Schema menolak field geometri dan style di authoring, termasuk `x`, `y`,
`left`, `top`, `width`, `height`, `row`, `column`, `areas`, `span`,
`position`, `font_size`, `color`, `margin`, dan `padding`. Larangan ini
berlaku pada YAML author, bukan pada spec template atau XML output. Binder
boleh menulis koordinat ke PPTX karena ia memakai rect template.

## Invariant

- Satu template per theme; 16 layout per template.
- Geometri hanya berasal dari spec/token/template.
- Area berada di dalam grid dan tidak bertumpuk.
- `grid.columns` sama dengan token theme (12); setiap `weight` finite.
- Slot wajib dan grup min-one turunan spec ditegakkan schema.
- Placeholder unik dan cocok dengan spec.
- Dua theme hanya berbeda warna.
- Tidak ada `rows`/`areas` author atau layout custom.
- Semua spacing, ukuran font, tinggi baris, dan line-height berasal dari
  token/template.
- Hasil layout deterministik untuk input yang sama.
