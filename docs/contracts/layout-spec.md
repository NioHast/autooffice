# Kontrak Spesifikasi Layout

Kontrak ini membekukan layout deck v2 sebagai data template, bukan layout
engine runtime. Author memilih satu dari 16 layout dan mengisi area bernama;
binder meng-clone slide layout dari template dan mengisi shape yang sudah ada.
Tidak ada `LayoutPlan`, `rows` author, `span` author, atau perhitungan posisi
saat build.

Status: aktif, schema `autooffice.deck/v2`. `kind: diagram` ditolak
`DECK-SCHEMA`; slot `diagram` menerima block `image`.
Sumber: `template/spec.py` sebagai satu sumber spec v2,
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml)
sebagai data spec, `src/autooffice/deck/template/contract.py`,
`src/autooffice/deck/render/binder.py`,
`src/autooffice/deck/render/capacity.py`, dan `tools/deck_template/build.py`.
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
  area saat mengganti tabel, chart, gambar, code, atau quote.

## Bentuk spec

Spec v2 memuat `version`, `grid`, `layouts`, dan `slots`.

```text
version: 2
grid: {columns: 12}
layouts.<nama>:
  rows:   [{weight: <float>}]          # layout grid
  areas:  [{name, row, column, column_span, row_span?, surface?, anchor?}]

layouts.<nama>:
  frame: true                          # layout frame absolut
  areas:  [{name, x, y, width, height, surface?, anchor?}]
```

- `rows` adalah daftar row berurutan; `weight` menentukan tinggi relatif
  terhadap sisa area konten setelah row gap. Tidak ada tinggi absolut. Setiap
  `weight` wajib angka positif finite; `.nan`, `.inf`, dan `-.inf` ditolak.
- `grid.columns` wajib sama dengan token grid theme, yaitu 12. Spec dengan
  jumlah kolom lain ditolak `DECK-TEMPLATE` sebelum template dibuka.
- `areas` menempatkan nama area pada grid. `column_span` wajib; `row_span`
  opsional dan default satu baris. Indeks baris dan kolom mengikuti spec.
- Layout `frame: true` memakai koordinat absolut `x`, `y`, `width`, dan
  `height` dalam inci. Katalog 16 layout memakai frame agar header dan konten
  mengikuti pengukuran referensi tanpa bergantung pada pembulatan bobot row.
  `rows` tidak boleh ada pada layout frame. Parser tetap menerima layout grid
  untuk data template lain.
- Nama area sama dengan nama slot author. Nama area tidak boleh duplikat.
- Setiap area grid harus berada di dalam `grid.columns` dan di dalam jumlah row
  yang dideklarasikan. Area tidak boleh bertumpuk.
- Area `matrix` dapat memakai frame; heading dan teks dibagi dari line-height
  label, bukan dari `row_span`. Pada grid, `row_span` minimal dua tetap wajib.
- `slots` tetap mendefinisikan tipe, role, dan sample per nama area. Tipe area
  menentukan payload YAML yang diterima; author tidak menulis tipe.
- Semua layout memakai `align: left`; cover dan closing memakai blok teks kiri
  dengan bar aksen tepi.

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

- Setiap area teks, bullet, tabel, chart, gambar, code, atau quote
  menjadi satu shape `ph_<area>`.
- Slot metric menjadi dua shape: `ph_<slot>_value` dan `ph_<slot>_label`.
- Nama placeholder harus unik per slide dan sama persis dengan kontrak spec.
- Setelah diisi, binder mengganti nama shape menjadi nama area tanpa prefix
  `ph_`; verifier menolak sisa shape `ph_*`.
- Shape `ph_legend` disediakan layout `chart` dan diisi dengan `legend` YAML
  atau legend otomatis dari seri/kategori.
- Shape `ph_unit` disediakan layout `chart` dan `chart-split`; shape dihapus
  bila payload chart tidak punya `unit`.
- Placeholder asing, placeholder duplikat, atau placeholder wajib yang hilang
  ditolak oleh `assert_template` dengan `DECK-TEMPLATE`.

## Geometri dan token

- Kanvas, margin, gutter, row gap, radius, padding, ukuran font, tinggi baris
  tabel per varian, dan line height code/quote berasal dari
  `src/autooffice/design/data/tokens.yaml` serta `themes.yaml`.
- Generator template menghitung koordinat dari `grid.columns`, `rows`, dan
  `areas`, atau memakai rect absolut pada layout `frame`. Build tidak
  menghitung ulang koordinat.
- Dua theme hanya mengganti warna; geometri dan tipografi tidak berubah.
- Template di-commit bersama `templates.sha256`; perubahan desain dilakukan
  dengan mengubah spec/token lalu menjalankan generator, bukan mengedit PPTX
  manual.
- Binder memakai format teks dari template. Binder hanya menetapkan format
  tabel dari token (header, kolom pertama bold, zebra, emphasis, border bawah
  header, padding per sisi, ukuran, tinggi baris).
- Binder tidak membuat shape baru untuk area. Semua area sudah ada di
  template.
- Code memakai family monospace, ukuran, dan line height token. Wrap
  dimatikan agar indentasi dan kolom kode tidak berubah. Code tidak punya
  field `language`; indentasi memakai spasi karena tab ditolak `DECK-SCHEMA`.
- Quote memakai family body, italic, dan line height token; `source` memakai
  ukuran caption. Wrap diaktifkan.
- Code dan quote adalah teks pada shape area yang sudah ada. Binder tidak
  membuat card, shape latar, atau shape dekoratif baru.

## Komposisi vertikal dan alignment

Alignment teks dan posisi area sudah ditetapkan saat template dibuat. Semua
layout memakai teks rata kiri. Tidak ada field YAML untuk alignment,
`vertical_align`, atau offset.

Binder tidak menggeser area untuk menengahkan konten. Bila isi teks umum lebih
panjang dari rect, PowerPoint dapat menampilkan teks yang meluber; engine tidak
memperkecil font atau memotong teks secara diam-diam. Tabel, code, dan quote
memiliki pemeriksaan kapasitas tersendiri.

## Kapasitas dan DECK-FIT

Kapasitas tidak dihitung oleh `check` atau `--dry-run`; keduanya berhenti pada
schema, kontrak template, copy, transkrip, dan aset. **DECK-FIT** baru muncul
saat build.

- Tabel: tinggi baris header dan body berasal dari token
  (`header_row_height_pt`, `body_row_height_pt`). Tinggi aktual per baris =
  `max(tinggi token, hasil ukur wrap sel)`; total aktual adalah jumlah seluruh
  baris. Kolom pertama body memakai bold dan ikut diukur saat menghitung lebar. Pengukuran memakai teks sel, padding, wrap,
  line height token, dan header. Token panjang tanpa spasi dihitung
  `ceil(lebar_token / lebar_kolom)`. Jumlah seluruh baris, termasuk header,
  harus kurang dari atau sama dengan tinggi area. Varian `size` mengikuti
  [kontrak block](block-spec.md#aturan-per-tipe).
- Code: wrap dimatikan. Kapasitas karakter satu baris =
  `floor(lebar_area / (0,6 em × size))`; setiap baris harus ≤ kapasitas,
  karakter lebar (CJK) dihitung 2, dan tab ditolak `DECK-SCHEMA`. Total tinggi
  baris juga harus ≤ tinggi area.
- Quote: wrap diaktifkan. Kapasitas per baris =
  `floor(lebar_area / (0,5 em × size))`; jumlah baris visual per paragraf =
  `ceil(lebar_tampil / kapasitas)`, karakter lebar dihitung 2, dan baris
  `source` ikut dihitung. Total tinggi yang melebihi area menghasilkan
  **DECK-FIT**.
- Tabel memakai metrik Liberation Sans deterministik; estimasi code dan quote
  konservatif dan deterministik, bukan pengukuran font runtime. Font tidak
  di-embed.
- Semua overflow tabel, termasuk tabel tanpa `size` yang memakai default `m`,
  menghasilkan **DECK-FIT**. Tidak ada autofit, shrink font, ellipsis, warning
  diam, atau output final yang tetap ditulis.
- Tabel di atas 12 kolom atau 30 baris data tetap error schema, bukan
  **DECK-FIT**.
- Gambar memakai contain; tidak ada crop atau regangan.

## Invariant

- Tepat 16 layout sesuai urutan kontrak.
- Grid wajib sama dengan token theme, yaitu 12 kolom; setiap area berada di
  dalam grid.
- Setiap `weight` row adalah angka positif finite.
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
| Judul memakai warna `ink`. | `check_deck_template.py` |
| Rect area dipertahankan saat objek diganti. | `tests/deck/test_build.py`, `tests/deck/test_binder_edges.py` |
| Code memakai wrap mati dan batas karakter monospace; quote memakai wrap dan estimasi baris. | `tests/deck/test_components.py` |
| Token panjang tabel dan karakter lebar code/quote ikut dihitung. | `tests/deck/test_components.py` |
| Kapasitas code dan quote diverifikasi lewat build end-to-end. | `tests/deck/test_build.py` |
| Semua varian tabel dan semua overflow menghasilkan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py` |
| Tidak ada sisa placeholder atau teks contoh. | `src/autooffice/deck/verify/output.py`, `tests/deck/test_verify_output_edges.py` |
