# Kontrak Spesifikasi Layout

Kontrak ini membekukan layout deck v2 sebagai data template, bukan layout
engine runtime. Author memilih satu dari 16 layout dan mengisi area bernama;
binder meng-clone slide layout dari template dan mengisi shape yang sudah ada.
Tidak ada `LayoutPlan`, `rows` author, `span` author, atau perhitungan posisi
saat build.

Status: aktif, schema `autooffice.deck/v2`.
Sumber: `template/spec.py` sebagai satu sumber spec v2,
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml)
sebagai data spec, `src/autooffice/deck/template/contract.py`,
`src/autooffice/deck/render/binder.py`, dan `tools/deck_template/build.py`.
Lihat juga [ADR 0025](../decisions/0025-deck-grid-areas.md).

## Daftar Isi

- [Input dan output](#input-dan-output)
- [Bentuk spec](#bentuk-spec)
- [Grid areas dan otoritas slot](#grid-areas-dan-otoritas-slot)
- [Placeholder](#placeholder)
- [Geometri dan token](#geometri-dan-token)
- [Komposisi vertikal dan alignment](#komposisi-vertikal-dan-alignment)
- [Kapasitas dan DECK-FIT](#kapasitas-dan-deck-fit)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Input dan output

- Input: spec v2, token design, dan dua theme.
- Output: dua template PPTX dengan satu slide per layout dan placeholder
  `ph_*`.
- Binder menerima `DeckIR`, template theme, dan `Theme`; ia tidak menerima
  `LayoutPlan`.
- Posisi shape berasal dari slide template. Binder hanya mempertahankan rect
  area saat mengganti tabel, chart, gambar, diagram, code, atau quote.

## Bentuk spec

Spec v2 memuat `version`, `grid`, `layouts`, dan `slots`.

```text
version: 2
grid: {columns: 12}
layouts.<nama>:
  rows:   [{weight: <float>}]
  areas:  [{name, row, column, column_span, row_span?}]
```

- `rows` adalah daftar row berurutan; `weight` menentukan tinggi relatif
  terhadap sisa area konten setelah row gap. Tidak ada tinggi absolut.
- `areas` menempatkan nama area pada grid. `column_span` wajib; `row_span`
  opsional dan default satu baris. Indeks baris dan kolom mengikuti spec.
- Nama area sama dengan nama slot author. Nama area tidak boleh duplikat.
- Setiap area harus berada di dalam `grid.columns` dan di dalam jumlah row yang
  dideklarasikan. Area tidak boleh bertumpuk.
- `slots` tetap mendefinisikan tipe, role, dan sample per nama area. Tipe area
  menentukan payload YAML yang diterima; author tidak menulis tipe.
- Layout `cover` dan `closing` memakai `align: center`; layout lain default
  `left`.

Daftar 16 layout, row, area, dan slot tidak diulang di dokumen ini. Sumber
kebenarannya adalah spec; checker `tools/quality/check_deck_template.py`
memastikan spec, template, dan schema saling cocok.

## Grid areas dan otoritas slot

- Nama area author sama dengan ID area di spec, tanpa prefix `ph_`.
- Area dapat menempati beberapa baris dan kolom. Ini adalah data template,
  bukan fitur author: `deck.yaml` tetap tidak menerima `rows`, `areas`, `span`,
  atau koordinat.
- Area bertumpuk, keluar grid, atau memiliki span tidak sah ditolak saat
  validasi spec/template, bukan saat render.
- Slot wajib harus ada. Slot opsional yang tidak hadir tidak menggeser area
  lain; posisi shape sudah ditetapkan template.
- `toc` memakai minimal satu dari `group1` sampai `group3`.
- `kpi` memakai minimal satu dari `kpi1` sampai `kpi4`.
- Role teks adalah properti slot/template, bukan field YAML.
- Tidak ada layout custom, block ID bebas, atau `span` author.

## Placeholder

- Setiap area teks, bullet, tabel, chart, diagram, gambar, code, atau quote
  menjadi satu shape `ph_<area>`.
- Slot metric menjadi dua shape: `ph_<slot>_value` dan `ph_<slot>_label`.
- Nama placeholder harus unik per slide dan sama persis dengan kontrak spec.
- Setelah diisi, binder mengganti nama shape menjadi nama area tanpa prefix
  `ph_`; verifier menolak sisa shape `ph_*`.
- Shape `ph_legend` disediakan layout `chart` dan diisi hanya bila block chart
  punya `legend`; bila tidak, shape dihapus.
- Placeholder asing, placeholder duplikat, atau placeholder wajib yang hilang
  ditolak oleh `assert_template` dengan `DECK-TEMPLATE`.

## Geometri dan token

- Kanvas, margin, gutter, row gap, radius, padding, ukuran font, tinggi baris
  tabel per varian, dan line height code/quote berasal dari
  `src/autooffice/design/data/tokens.yaml` serta `themes.yaml`.
- Generator template menghitung koordinat dari `grid.columns`, `rows`, dan
  `areas`. Build tidak menghitung ulang koordinat.
- Dua theme hanya mengganti warna; geometri dan tipografi tidak berubah.
- Template di-commit bersama `templates.sha256`; perubahan desain dilakukan
  dengan mengubah spec/token lalu menjalankan generator, bukan mengedit PPTX
  manual.
- Binder memakai format teks dari template. Binder hanya menetapkan format
  tabel dari token (header, zebra, emphasis, border, padding, ukuran).
- Binder tidak membuat shape baru untuk area. Semua area sudah ada di
  template.

## Komposisi vertikal dan alignment

Alignment teks dan posisi area sudah ditetapkan saat template dibuat. `cover`
dan `closing` memakai teks rata tengah; layout lain rata kiri. Tidak ada field
YAML untuk alignment, `vertical_align`, atau offset.

Binder tidak menggeser area untuk menengahkan konten. Bila isi teks umum lebih
panjang dari rect, PowerPoint dapat menampilkan teks yang meluber; engine tidak
memperkecil font atau memotong teks secara diam-diam. Tabel, code, dan quote
memiliki pemeriksaan kapasitas tersendiri.

## Kapasitas dan DECK-FIT

- Tabel: jumlah baris data × tinggi baris varian + tinggi header harus kurang
  dari atau sama dengan tinggi area. Varian `size` adalah `s`, `m`, atau `l`;
  default `m`.
- Code dan quote: jumlah baris × line height efektif (ukuran teks × faktor
  line height) harus kurang dari atau sama dengan tinggi area. Baris `source`
  quote ikut dihitung.
- Bila kapasitas terlampaui, build gagal dengan **DECK-FIT**. Tidak ada
  autofit, shrink font, ellipsis, atau pemotongan otomatis.
- Tabel di atas 12 kolom atau 30 baris data tetap error schema, bukan
  **DECK-FIT**.
- Gambar dan diagram memakai contain; tidak ada crop atau regangan.

## Invariant

- Tepat 16 layout sesuai urutan kontrak.
- Grid memakai 12 kolom; setiap area berada di dalam grid.
- Area tidak bertumpuk dan nama area unik.
- Setiap layout punya satu slide di setiap template theme.
- Slot dan tipe di spec cocok dengan `LAYOUT_RULES` di schema.
- Placeholder wajib ada dan unik; tidak ada placeholder asing.
- Semua geometri berasal dari spec/token/template, bukan YAML author.
- Binder tidak mengubah rect area dan tidak membuat shape area baru.
- Dua theme menghasilkan geometri yang sama kecuali warna.
- Template yang hash-nya berbeda dari manifest ditolak checker.
- Tidak ada `LayoutPlan`, `rows` author, `span`, atau `layout: custom`.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Spec memuat 16 layout dan area wajib. | `tools/quality/check_deck_template.py`, `tests/deck/test_template_contract.py` |
| Area berada di dalam grid dan tidak bertumpuk. | `tests/deck/test_template_contract.py` |
| Template kedua theme memenuhi placeholder. | `tests/deck/test_template_contract.py`, `check_deck_template.py` |
| Placeholder asing atau duplikat ditolak. | `tests/deck/test_template_contract.py` |
| Hash template cocok dengan manifest. | `check_deck_template.py` |
| Judul memakai warna aksen theme. | `check_deck_template.py` |
| Rect area dipertahankan saat objek diganti. | `tests/deck/test_build.py`, `tests/deck/test_binder_edges.py` |
| Kapasitas tabel, code, dan quote menghasilkan DECK-FIT. | `tests/deck/test_build.py` |
| Tidak ada sisa placeholder atau teks contoh. | `src/autooffice/deck/verify/output.py`, `tests/deck/test_verify_output_edges.py` |
