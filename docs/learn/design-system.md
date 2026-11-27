# Design System AutoOffice

Halaman ini menjelaskan cara token, theme, font, dan kontras bekerja di deck
AutoOffice. Kontrak normatifnya ada di
[kontrak design token](../contracts/design-token.md); halaman ini adalah
panduan konsep dan contoh pemakaian.

## Daftar Isi

- [Alur token](#alur-token)
- [Token dasar](#token-dasar)
- [Theme](#theme)
- [Font](#font)
- [Pemakaian di template](#pemakaian-di-template)
- [Chart](#chart)
- [Kontras](#kontras)
- [Known gap](#known-gap)
- [Aturan implementasi](#aturan-implementasi)

## Alur token

Token adalah data package, bukan berkas kerja pengguna:

```text
src/autooffice/design/data/tokens.yaml   token dasar
src/autooffice/design/data/themes.yaml   override warna per theme
        |
        v
autooffice.design.theme.resolve_theme(name)
        |
        v
Theme immutable -> generator template dan binder
```

Generator template memakai token untuk menghitung grid, ukuran teks, warna, dan
shape placeholder. Binder mempertahankan format teks dari template dan memakai
token tabel serta warna math.

```python
from autooffice.design import resolve_theme

theme = resolve_theme("hitam")
print(theme.name)  # hitam
print(theme.mode)  # light
print(theme.colors.accent)  # #111827
print(theme.colors.background)  # #FAFAFA
print(len(theme.chart.series))  # 4
```

Nama theme yang tidak dikenal melempar `DesignTokenError` dengan daftar theme
yang tersedia. Default `resolve_theme()` adalah `indigo`.

## Token dasar

`tokens.yaml` memuat kategori warna, tipografi, table, grid, spacing, radius,
card, shadow, chart, code, dan quote. Nilai aktual tidak disalin di sini;
sumbernya adalah file token. Satu piksel kanvas sama dengan 9525 EMU; kanvas
1280 x 720 px menjadi 12192000 x 6858000 EMU.

Tidak semua kategori dipakai deck v2. Block `code` memakai token `code`;
`divider` dan `spacer` tidak ada, sehingga token `card` dan `shadow` belum
menjadi objek runtime baru. Token tersebut tetap divalidasi karena merupakan
bagian kontrak design system.

## Theme

Hanya ada dua theme produk. Keduanya mode light; `hitam` bukan dark theme.
Theme hanya mengubah warna aksen, cover, dan chart. Geometri grid, spacing,
radius, tipografi, dan line-height tetap sama.

Nilai warna aktual ada di
[`themes.yaml`](../../src/autooffice/design/data/themes.yaml). Palet chart
mentah `hitam` dari baseline tidak dipakai karena ada warna yang gagal kontras
3:1 di kanvas terang; theme memakai turunan empat warna yang lolos test.

## Font

Deck memakai satu family: `Arial` dengan weight 400, 600, 700, dan 800.
Family dan weight disimpan di token typography; tidak ada embedding font ke
PPTX.

Generator template memakai ukuran per role dari token, termasuk ukuran judul
cover khusus. Binder tidak mengubah ukuran teks; ia mempertahankan run dari
template.

Pengukuran tabel memakai Liberation Sans, font metrik-kompatibel Arial. Dua
berkas TTF Liberation Sans (Regular dan Bold) dan lisensi SIL Open Font
License 1.1 dibundel di
`src/autooffice/assets/fonts/liberation-sans/` hanya untuk pengukuran. Berkas
itu tidak ditanam ke PPTX dan tidak dipakai sebagai family tampilan.

Konsekuensi platform:

- Di Windows dan macOS, Arial umumnya tersedia sehingga PPTX tampil sesuai
  template.
- Di Android, Linux, atau lingkungan tanpa Arial, aplikasi dapat mengganti
  Arial dengan Liberation Sans atau font substitusi. Tata letak umumnya tetap
  sama, tetapi bentuk glyph dapat berbeda.
- Bila PDF harus tampil identik di semua perangkat, aktifkan embedding font
  saat mengekspor dari PowerPoint. AutoOffice tidak menanam font.

DOCX tidak memakai design system deck; DOCX mempertahankan font format
baseline DOCX. Google Slides memakai Arial dan dapat melakukan substitusi font
sesuai lingkungan Google.

## Pemakaian di template

- Ukuran dan bobot teks ditulis ke template oleh generator.
- Judul memakai warna aksen theme.
- Slot metric memakai ukuran metric untuk nilai dan label.
- Tabel runtime memakai ukuran tabel, header aksen, zebra, emphasis, border,
  padding, dan line-height dari token.
- Math Slides memakai warna `ink` theme.

## Chart

Token chart mendefinisikan empat slot warna seri, grid, axis, legend, dan
title. Generator mem-patch color scheme theme dari token tersebut. Binder tidak
menetapkan warna per seri; chart native memakai color scheme theme. Pemetaan
warna final belum diverifikasi visual dan bukan bagian gate otomatis.

## Kontras

Aturan WCAG yang dipakai:

- teks normal minimal 4.5:1;
- teks besar minimal 3:1;
- warna seri chart minimal 3:1 terhadap permukaan chart;
- status tidak boleh dibedakan hanya lewat warna, selalu ada label.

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

`relative_luminance` dan `contrast_ratio` menerima warna heksadesimal enam
digit atau tuple RGB. Nilai kontras dipakai test, bukan dihitung ulang oleh
renderer.

## Known gap

- Tidak ada golden visual atau pixel diff. Geometri, warna, dan tipografi
  diverifikasi lewat struktur, test token, dan review manual.
- Token `card` dan `shadow` belum dipakai penuh karena tidak ada block terkait.
- Warna chart per seri belum diverifikasi visual.
- Overflow teks umum tidak diukur; tabel, code, dan quote diperiksa
  kapasitasnya dan gagal dengan **DECK-FIT**.

## Aturan implementasi

- Warna, ukuran font, margin, gutter, radius, shadow, dan tracking hanya hidup
  di data token/template.
- Deck authoring tidak menulis warna heksadesimal atau ukuran font.
- Tidak ada gradient dekoratif selain cover.
- Tidak ada glow, glass, blur dekoratif, blob 3D, atau pola acak.
- Theme tidak menambah zona aksen atau mengubah geometri layout.
- Template dihasilkan dari spec/token, bukan diedit manual.

Bukti kontrak ada di `tests/design/test_themes.py`, `test_contrast.py`, dan
`test_design_fonts.py`. Test font memeriksa aset Liberation Sans untuk
pengukuran, bukan font tertanam di PPTX.
