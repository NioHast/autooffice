# Kontrak Design Token

Kontrak ini membekukan token desain sebagai satu-satunya sumber warna,
tipografi, jarak, radius, grid, dan chart untuk deck. Token adalah data
package `autooffice.design`, bukan berkas kerja pengguna. Nilai aktual tidak
disalin ke dokumen ini; sumbernya ada di
[`tokens.yaml`](../../src/autooffice/design/data/tokens.yaml) dan
[`themes.yaml`](../../src/autooffice/design/data/themes.yaml).

Status: aktif, schema `autooffice.design-tokens/v1` dan
`autooffice.design-themes/v1`.
Sumber: `src/autooffice/design/tokens.py`, `theme.py`, `contrast.py`,
`tools/deck_template/build.py`, dan `src/autooffice/deck/template/contract.py`.

## Daftar Isi

- [Tujuan](#tujuan)
- [Kategori token](#kategori-token)
- [Theme](#theme)
- [Pemakaian di template dan binder](#pemakaian-di-template-dan-binder)
- [Kontras](#kontras)
- [Font](#font)
- [Known gap](#known-gap)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Tujuan

Token memisahkan keputusan visual dari isi deck. Author tidak menulis warna,
ukuran font, margin, radius, atau koordinat. Generator template membaca token,
menghitung grid dan area, lalu menulis shape; binder mempertahankan format
template dan hanya memakai token yang dibutuhkan untuk tabel, code, quote, dan
math.

## Kategori token

`tokens.yaml` memuat kategori berikut. Daftar nilai per kategori sengaja tidak
diulang di sini:

- `colors`: background, surface, ink, muted, border, aksen, dan warna status.
- `typography`: family, weight, ukuran per role, line-height, dan tracking.
- `grid`: kanvas 16:9, 12 kolom, margin, gutter, dan row gap; bobot row dan
  area ditentukan spec template, bukan token.
- `spacing`: `sm`, `md`, `lg`, padding kartu, dan divider.
- `radius`: `sm`, `md`, dan `lg`.
- `card`: fill putih, border, padding horizontal/vertikal, dan rasio radius
  kartu.
- `cards`: geometri internal kartu `cards-3` (rect
  kicker/title/body/metric/metric_label/source) serta `cards.typography`
  untuk ukuran teksnya.
- `cards2`: geometri tujuh peran kartu `cards-2` (kicker/title/body/bullets/
  metric/metric_label/source).
- `split_cards`: geometri empat peran kartu `image-split-cards`
  (kicker/title/body/bullets). Kartu setinggi 2,35 in; kicker 0,08–0,22 in,
  title 0,24–0,54 in, dan body/bullets berbagi area 0,55–2,10 in dengan
  padding bawah 0,25 in. Tidak ada token metric, metric label, atau source
  untuk layout ini. Karena body dan bullets memakai rect yang sama, schema
  hanya mengizinkan salah satunya per kartu.
- `toc`: ukuran nomor/label baris TOC, lebar kolom nomor, dan divider.
- `list`: ukuran nomor/teks baris list, lebar kolom nomor, dan divider.
- `cover`: lebar bar tepi dan geometri garis aksen cover.
- `slide_number`: rect dan ukuran teks nomor slide.
- `shadow`: card, overlay, dan none.
- `chart`: empat slot warna seri, grid, axis, dan legend.
- `table`: varian `s`/`m`/`l`, fill header/body/zebra netral, padding per sisi,
  border, ukuran header, tinggi baris header/body, `first_column_bold`, dan
  `border_emu`. Warna header, border, dan emphasis diambil dari accent theme,
  bukan dari token global.
- `code`: family mono, ukuran, filename, dan line-height.
- `quote`: ukuran dan gaya italic kutipan.

`themes.yaml` memuat dua theme dan override warna aksen, cover, serta chart.
`resolve_theme(name)` menggabungkan token dasar dan override menjadi `Theme`
immutable. `Theme` membawa `colors`, `chart`, `typography`, `grid`, `spacing`,
`radius`, `card`, `cards`, `cards2`, `split_cards`, `toc`, `list`, `cover`,
`slide_number`, `shadow`, `code`, dan `quote`.

## Theme

Hanya ada dua theme produk: `indigo` (default) dan `hitam`. Keduanya mode
light; `hitam` bukan dark theme. Theme hanya mengubah warna. Geometri,
tipografi, spacing, radius, dan line-height tidak berubah.

Nama theme divalidasi terhadap `THEME_NAMES`. Theme asing ditolak. Tidak ada
theme kustom, override warna per slide, atau gradient dekoratif selain cover.
Nilai warna aktual ada di `themes.yaml`, bukan di dokumen ini.

## Pemakaian di template dan binder

- Generator template memakai token grid, typography, colors, dan chart untuk
  membuat satu slide per layout dari grid areas atau frame absolut.
  `cover_title_pt` dipakai untuk judul layout `cover` dan `closing`; layout lain
  memakai `title_pt`.
- Judul template memakai warna `ink`, bukan aksen. Checker
  `tools/quality/check_deck_template.py` memeriksanya untuk kedua theme.
- Binder mempertahankan format teks dari template.
- Binder memakai token tabel untuk header, kolom pertama bold, zebra, emphasis,
  border bawah header, padding per sisi, ukuran font, tinggi baris header/body,
  dan line-height.
- Binder memakai token `code` untuk ukuran dan line-height code. Quote memakai
  token `quote` untuk ukuran/italic dan `typography.caption_pt` untuk baris
  sumber; line-height mengikuti token tipografi. Kartu memakai token `cards`,
  `cards2`, atau `split_cards` untuk rect internal dan `cards.typography` untuk
  ukuran teks. TOC dan list
  memakai token `toc`/`list` untuk ukuran nomor/teks, lebar kolom nomor, dan
  divider. Semuanya dipakai untuk pemeriksaan kapasitas **DECK-FIT**.
- Math Slides memakai `theme.colors.ink` sebagai warna teks PNG.
- Chart warna per seri tidak ditetapkan runtime oleh binder; color scheme
  theme dipatch dari token chart oleh generator template.

## Kontras

Aturan yang dipakai:

- teks normal minimal 4.5:1;
- teks besar minimal 3:1;
- warna seri chart minimal 3:1 terhadap permukaan chart;
- status tidak boleh dibedakan hanya lewat warna; label tetap wajib.

```python
from autooffice.design import resolve_theme
from autooffice.design.contrast import contrast_ratio

theme = resolve_theme("indigo")
assert contrast_ratio(theme.colors.ink, theme.colors.background) >= 4.5
assert contrast_ratio(theme.colors.muted, theme.colors.background) >= 4.5
assert all(
    contrast_ratio(color, theme.colors.surface) >= 3.0
    for color in theme.chart.series
)
```

Kontras dihitung oleh helper dan test, bukan oleh YAML author.

## Font

- Deck memakai family `Arial` dari token typography.
- Template tidak menanam font.
- Dua berkas Liberation Sans (Regular dan Bold) dibundel untuk pengukuran
  tabel; family tampilan tetap Arial.
- Lingkungan tanpa Arial dapat melakukan substitusi font. Tampilan visual
  substitusi tidak diuji sebagai gate.

## Known gap

- Token `shadow` dan sebagian token `code` (misalnya `filename`) masih ada di
  data dan tervalidasi, tetapi tidak semua dipakai deck v2. Tidak ada block
  `divider` atau `spacer`. Kartu konten adalah shape dekoratif template, bukan
  block author. Catatan tidak punya token geometri karena `note` menjadi
  speaker notes, bukan bar di kanvas.
- Binder tidak menetapkan warna chart per seri. Color scheme theme berasal dari
  token, tetapi pemetaan warna final belum diverifikasi visual.
- Tidak ada golden visual atau pixel diff. Pemeriksaan warna dan tipografi
  bergantung pada test token dan review manual.
- `minimum_pt` dipakai generator untuk menjaga ukuran minimum, bukan autofit
  runtime.
- Kapasitas tabel, code, quote, dan body kartu diperiksa secara struktural;
  hasil visual di PowerPoint tetap perlu review manual. Line spacing kartu
  ditulis absolut agar estimasi dan render memakai basis yang sama.

## Invariant

- Nilai visual hanya hidup di data token/theme dan template turunannya.
- Renderer tidak membaca hex atau ukuran font hardcoded di luar token.
- Author tidak menulis warna, font, ukuran, margin, padding, atau koordinat.
- Dua theme hanya berbeda warna.
- Chart dibatasi empat slot warna; batas seri/kategori ditegakkan schema.
- Tinggi baris tabel, padding sel, border header, dan line-height code/quote
  berasal dari token atau theme, bukan YAML author.
- Template dihasilkan dari spec/token, bukan diedit manual.
- Hash template diverifikasi terhadap manifest.
- Perubahan nilai token yang memengaruhi template harus disertai regenerasi
  template dan review visual.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Token valid, theme hanya dua, dan nilai wajib ada. | `tests/design/test_themes.py`, `tests/design/test_design_fonts.py` |
| Kontras teks dan chart. | `tests/design/test_contrast.py` |
| Template memakai judul `ink` dan placeholder kontrak. | `tools/quality/check_deck_template.py`, `tests/deck/test_template_contract.py` |
| Hash template cocok. | `check_deck_template.py` |
| Token tabel dipakai binder. | `tests/deck/test_build.py` |
| Varian tabel, kolom pertama bold, serta line-height code/quote memakai token, bukan YAML. | `tests/deck/test_build.py` |
| Token `cards`, `cards2`, dan `split_cards` beserta `cards.typography` dipakai template dan binder untuk geometri serta kapasitas kartu. | `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py`, `tests/design/test_themes.py` |
| Token `toc`/`list` dipakai template dan binder untuk nomor, teks, dan divider baris. | `tests/deck/test_toc_list_layout.py`, `tests/design/test_themes.py` |
| Font Liberation Sans tersedia untuk pengukuran. | `tests/design/test_design_fonts.py` |
