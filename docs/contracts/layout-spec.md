# Kontrak Spesifikasi Layout

Kontrak ini membekukan layout deck v2 sebagai data template, bukan layout
engine runtime. Author memilih satu dari 20 layout dan mengisi area bernama;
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
- [Katalog layout](#katalog-layout)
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
  areas:  [{name, row, column, column_span, row_span?, surface?, anchor?, text_box?}]

layouts.<nama>:
  frame: true                          # layout frame absolut
  areas:  [{name, x, y, width, height, surface?, anchor?, text_box?}]
```

- `rows` adalah daftar row berurutan; `weight` menentukan tinggi relatif
  terhadap sisa area konten setelah row gap. Tidak ada tinggi absolut. Setiap
  `weight` wajib angka positif finite; `.nan`, `.inf`, dan `-.inf` ditolak.
- `grid.columns` wajib sama dengan token grid theme, yaitu 12. Spec dengan
  jumlah kolom lain ditolak `DECK-TEMPLATE` sebelum template dibuka.
- `areas` menempatkan nama area pada grid. `column_span` wajib; `row_span`
  opsional dan default satu baris. Indeks baris dan kolom mengikuti spec.
- Layout `frame: true` memakai koordinat absolut `x`, `y`, `width`, dan
  `height` dalam inci. Katalog 20 layout memakai frame agar header dan konten
  mengikuti pengukuran referensi tanpa bergantung pada pembulatan bobot row.
  `rows` tidak boleh ada pada layout frame. Parser tetap menerima layout grid
  untuk data template lain.
- Nama area sama dengan nama slot author. Nama area tidak boleh duplikat.
- `surface: card` memasang kartu putih di belakang area dan menginset text box
  dengan padding kartu. `text_box: surface` hanya berlaku bersama
  `surface: card`: text box dimulai di tepi atas surface, padding atas dipasang
  sebagai margin teks, dan tinggi shape dikurangi padding bawah. Opsi ini
  dipakai `image-split` body agar gambar dan body rata atas; kapasitas
  code/quote memakai tinggi efektif setelah inset, bukan tinggi shape mentah.
- Setiap area grid harus berada di dalam `grid.columns` dan di dalam jumlah row
  yang dideklarasikan. Area tidak boleh bertumpuk.
- Area `matrix` dapat memakai frame; heading dan teks dibagi dari line-height
  label, bukan dari `row_span`. Pada grid, `row_span` minimal dua tetap wajib.
- `slots` tetap mendefinisikan tipe, role, dan sample per nama area. Tipe area
  menentukan payload YAML yang diterima; author tidak menulis tipe.
- Semua layout memakai `align: left`; cover dan closing memakai blok teks kiri
  dengan bar aksen tepi.

Daftar 20 layout, row, area, dan slot dihasilkan dari spec di bagian
[Katalog layout](#katalog-layout). Sumber kebenarannya adalah spec; checker
`tools/quality/check_deck_template.py` memastikan spec, template, dan schema
saling cocok.

## Katalog layout

Tabel di bawah dihasilkan oleh `tools/quality/gen_docs.py` dari spec template.
Jangan menyunting isinya manual.

<!-- generated: deck-catalog -->
Spec versi `2`, grid `12` kolom.

**Layout**

| Layout | Row / frame | Area (nama, koordinat) |
| --- | --- | --- |
| `cover` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 1.28, 10.90, 2.20); `subtitle` (0.90, 3.72, 10.90, 0.42); `author` (0.90, 4.72, 8.00, 1.95); `summary` (0.90, 6.67, 4.00, 0.69) |
| `toc` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `group1` (0.90, 1.95, 3.78, 4.91); `group2` (4.78, 1.95, 3.78, 4.91); `group3` (8.66, 1.95, 3.78, 4.91) |
| `content` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `points` (0.90, 1.95, 11.53, 4.23) |
| `background` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `point1` (0.90, 1.95, 3.78, 4.91); `point2` (4.78, 1.95, 3.78, 4.91); `point3` (8.66, 1.95, 3.78, 4.91) |
| `flow` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `step1` (0.90, 1.95, 2.81, 4.91); `step2` (3.81, 1.95, 2.81, 4.91); `step3` (6.72, 1.95, 2.81, 4.91); `step4` (9.62, 1.95, 2.81, 4.91) |
| `kpi` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `kpi1` (0.90, 1.95, 2.81, 4.23); `kpi2` (3.81, 1.95, 2.81, 4.23); `kpi3` (6.72, 1.95, 2.81, 4.23); `kpi4` (9.62, 1.95, 2.81, 4.23) |
| `table` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `table1` (0.90, 1.95, 11.53, 4.23) |
| `chart` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `chart1` (0.90, 1.95, 6.69, 3.90); `legend` (7.69, 1.95, 4.75, 3.90); `unit` (0.90, 5.90, 6.69, 0.20) |
| `diagram` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `diagram1` (0.90, 1.95, 11.53, 4.91) |
| `closing` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 1.28, 10.90, 2.20); `contact` (0.90, 3.72, 8.00, 2.20) |
| `prose` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `body` (0.90, 1.95, 9.50, 4.91) |
| `image-full` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `image1` (0.90, 1.95, 11.53, 4.33); `credit` (0.90, 6.38, 11.53, 0.48) |
| `image-split` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `body` (0.90, 1.95, 6.69, 4.91); `image1` (7.69, 1.95, 4.75, 4.91) |
| `chart-split` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `chart1` (0.90, 1.95, 6.69, 3.90); `text1` (7.69, 1.95, 4.75, 3.90); `unit` (0.90, 5.90, 6.69, 0.20) |
| `comparison` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `left_heading` (0.90, 1.95, 5.72, 0.30); `right_heading` (6.72, 1.95, 5.72, 0.30); `left_points` (0.90, 2.35, 5.72, 3.83); `right_points` (6.72, 2.35, 5.72, 3.83) |
| `matrix` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `q1` (0.90, 1.95, 5.72, 2.06); `q2` (6.72, 1.95, 5.72, 2.06); `q3` (0.90, 4.12, 5.72, 2.06); `q4` (6.72, 4.12, 5.72, 2.06) |
| `cards-3` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `card1` (0.90, 1.95, 3.71, 4.03); `card2` (4.81, 1.95, 3.71, 4.03); `card3` (8.72, 1.95, 3.71, 4.03) |
| `cards-2` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `card1` (0.90, 1.95, 5.60, 4.91); `card2` (6.83, 1.95, 5.60, 4.91) |
| `image-split-cards` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `image1` (0.90, 1.95, 5.20, 4.91); `card1` (6.45, 1.95, 5.98, 2.35); `card2` (6.45, 4.51, 5.98, 2.35) |
| `list` | frame | `kicker` (0.90, 0.55, 11.53, 0.24); `title` (0.90, 0.78, 11.53, 1.02); `items` (0.90, 1.95, 11.53, 4.91) |

**Slot**

| Slot | Kind diterima | Required | min_one |
| --- | --- | --- | --- |
| `author` | `text` | ya | - |
| `body` | `text`, `code`, `quote` | ya | - |
| `card1` | `card` | tidak | - |
| `card2` | `card` | tidak | - |
| `card3` | `card` | tidak | - |
| `chart1` | `chart` | ya | - |
| `contact` | `text` | ya | - |
| `credit` | `text` | tidak | - |
| `diagram1` | `image` | ya | - |
| `group1` | `toc_group` | tidak | `toc` |
| `group2` | `toc_group` | tidak | `toc` |
| `group3` | `toc_group` | tidak | `toc` |
| `image1` | `image` | ya | - |
| `items` | `list_items` | ya | - |
| `kicker` | `text` | tidak | - |
| `kpi1` | `metric` | tidak | `kpi` |
| `kpi2` | `metric` | tidak | `kpi` |
| `kpi3` | `metric` | tidak | `kpi` |
| `kpi4` | `metric` | tidak | `kpi` |
| `left_heading` | `text` | ya | - |
| `left_points` | `bullets` | ya | - |
| `legend` | `bullets` | tidak | - |
| `point1` | `point` | ya | - |
| `point2` | `point` | ya | - |
| `point3` | `point` | ya | - |
| `points` | `bullets` | ya | - |
| `q1` | `matrix` | ya | - |
| `q2` | `matrix` | ya | - |
| `q3` | `matrix` | ya | - |
| `q4` | `matrix` | ya | - |
| `right_heading` | `text` | ya | - |
| `right_points` | `bullets` | ya | - |
| `step1` | `step` | ya | - |
| `step2` | `step` | ya | - |
| `step3` | `step` | ya | - |
| `step4` | `step` | ya | - |
| `subtitle` | `text` | tidak | - |
| `summary` | `metric` | tidak | - |
| `table1` | `table` | ya | - |
| `text1` | `text` | ya | - |
| `title` | `text` | ya | - |
| `unit` | `text` | tidak | - |
<!-- /generated -->

## Grid areas dan otoritas slot

- Nama area author sama dengan ID area di spec, tanpa prefix `ph_`.
- Area dapat menempati beberapa baris dan kolom. Ini adalah data template,
  bukan fitur author: `deck.yaml` tetap tidak menerima `rows`, `areas`, `span`,
  atau koordinat.
- Area bertumpuk, keluar grid, atau memiliki span tidak sah ditolak saat
  validasi spec/template, bukan saat render.
- Slot wajib harus ada. Slot opsional yang tidak hadir tidak menggeser area
  lain; posisi shape sudah ditetapkan template.
- `toc` memakai minimal satu dari `group1` sampai `group3`; tiap grup
  menerima 1 sampai 5 label.
- `list` wajib memuat `items` 1–7; `note`/`notes` mengikuti aturan speaker
  notes seperti layout lain.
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

### Kartu cards-3, cards-2, dan image-split-cards

Ketiga layout memakai area bertipe `card`. `cards-3` memakai `card1` sampai
`card3`; `cards-2` dan `image-split-cards` memakai `card1` dan `card2`.
Setiap area menghasilkan satu surface kartu dan shape teks internal:

- `cards-3`: enam peran teks, yaitu `ph_cardN_kicker`, `ph_cardN_title`,
  `ph_cardN_body`, `ph_cardN_metric`, `ph_cardN_metric_label`, dan
  `ph_cardN_source`.
- `cards-2`: tujuh peran teks, yaitu enam peran `cards-3` ditambah
  `ph_cardN_bullets`.
- `image-split-cards`: empat peran teks, yaitu `ph_cardN_kicker`,
  `ph_cardN_title`, `ph_cardN_body`, dan `ph_cardN_bullets`. Kartu 2,35 in
  tidak menyediakan metric, metric label, atau source; ketiga field itu
  ditolak `DECK-UNKNOWN-KEY` pada layout ini.

`cards-2` menempatkan dua kartu selebar 5,60 in dan setinggi 4,91 in pada
x 0,9 dan 6,83. `image-split-cards` menempatkan gambar 5,2 x 4,91 in di kiri
serta dua kartu bertumpuk 5,98 x 2,35 in di kanan (y 1,95 dan 4,51). Tidak ada
strip dekorasi kartu pada kedua layout. `split_cards` menempatkan teks relatif
terhadap tepi atas kartu 2,35 in:

| Peran | top | height | Catatan |
| --- | --- | --- | --- |
| `kicker` | 0,08 | 0,14 | |
| `title` | 0,24 | 0,30 | wajib satu baris |
| `body` | 0,55 | 1,55 | berakhir 2,10; berbagi area dengan bullets |
| `bullets` | 0,55 | 1,55 | berakhir 2,10; berbagi area dengan body |

Sisa 0,25 in di bawah area isi menjadi padding bawah kartu.

- Surface memakai token `card`: fill putih, border `#E5E7EB`, radius 6 persen,
  dan padding 0,3 in horizontal serta 0,25 in vertikal. Rect teks kartu
  memakai padding horizontal itu; jarak vertikal ditentukan token geometri
  per layout.
- Rect internal berasal dari token `cards` untuk cards-3, `cards2` untuk
  cards-2, dan `split_cards` untuk image-split-cards; padding horizontal
  memakai token `card`. Ukuran teks berasal dari `cards.typography`; line
  spacing ditulis absolut (`spcPts`) agar sama dengan estimasi kapasitas binder.
- Body dan bullets `image-split-cards` memakai rect yang sama. Schema menolak
  kartu yang memuat keduanya dengan **DECK-SCHEMA** di
  `slides[N].cards[i].bullets`; setiap kartu wajib memilih tepat satu.
  `cards-2` tetap memakai shape body dan bullets terpisah, sehingga keduanya
  boleh ada dan body dirender lebih dulu.
- `metric`, `metric_label`, dan `source` hanya ada pada `cards-3` dan
  `cards-2`. Pada `image-split-cards` ketiganya bukan field item kartu dan
  ditolak `DECK-UNKNOWN-KEY`.
- Urutan shape adalah surface lalu seluruh text box kartu. `body` berada
  sebelum `bullets` bila keduanya ada.
- Isi kartu berasal dari field slide `cards`, bukan field area `card1` sampai
  `card3`. Shape opsional dan bullets kosong dihapus binder.
- `image-split-cards` mengganti placeholder `ph_image1` dengan picture contain
  yang rata atas; aspect ratio tetap dan tidak ada crop.

### Baris bernomor toc dan list

Area `group1` sampai `group3` bertipe `toc_group` dan area `items` pada layout
`list` bertipe `list_items`. Setiap area menghasilkan lima baris TOC atau tujuh
baris list. Satu baris terdiri dari nomor `ph_..._numN`, teks `ph_..._textN`,
dan divider `decor_..._divN`.

- Nomor TOC bersambung global antargrup pada satu slide. Bila `group1` tidak
  dipakai, nomor dimulai dari 1 pada grup pertama yang terisi.
- Binder memakai jumlah baris terpakai, membagi tinggi area secara merata,
  memindahkan nomor/teks/divider ke band barunya, lalu menghapus baris kosong.
  Divider tetap berada di tepi bawah setiap baris.
- Nomor memakai token `toc.number_pt` atau `list.number_pt` (12 pt bold accent)
  dengan kolom token `number_width_emu` (0,5 in). Teks memakai
  `toc.label_pt` (15,5 pt ink) atau `list.text_pt` (14 pt ink). Divider memakai
  `divider_emu` (1 px) dan warna `colors.border`.
- Wrap baris dibatasi tiga baris; overflow menghasilkan **DECK-FIT** pada
  `slides[N].groupX[i]` atau `slides[N].items[i]`.
- Surface kartu TOC berada di belakang seluruh baris. Divider berada sebelum
  nomor dan teks tiap baris agar tidak menutup glyph.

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
memperkecil font atau memotong teks secara diam-diam. Tabel, code, quote, dan
body kartu memiliki pemeriksaan kapasitas tersendiri.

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
- Judul kartu wajib muat satu baris pada semua layout kartu. Judul yang
  membungkus menghasilkan **DECK-FIT** di `slides[N].cards[i].title` agar tidak
  menabrak body.
- Body dan bullets kartu: wrap diaktifkan dan diukur dengan metrik font
  Liberation Sans deterministik. Tinggi tiap baris memakai line spacing absolut
  `spcPts` dari token tipografi kartu, bukan persentase relatif, sehingga
  estimasi binder dan render PowerPoint memakai basis yang sama. Total tinggi
  yang melebihi shape body menghasilkan **DECK-FIT** di
  `slides[N].cards[i].body`; bullets menghitung wrap setiap butir dan gagal di
  `slides[N].cards[i].bullets`. `image-split-cards` memakai satu area 1,55 in
  (111,6 pt, tujuh baris body 14 pt) untuk body atau bullets, jadi kartu hanya
  boleh memuat salah satunya.
- Baris bernomor: jumlah baris dibatasi kapasitas slot (5 untuk TOC, 7 untuk
  list). Wrap maksimal tiga baris dan tinggi hasil wrap harus muat di band
  baris. Pelanggaran menghasilkan **DECK-FIT** di
  `slides[N].groupX[i]` atau `slides[N].items[i]`.
- Tabel memakai metrik Liberation Sans deterministik; estimasi code, quote,
  body, dan bullets kartu konservatif dan deterministik, bukan pengukuran font
  runtime. Font tidak di-embed.
- Semua overflow tabel, termasuk tabel tanpa `size` yang memakai default `m`,
  menghasilkan **DECK-FIT**. Tidak ada autofit, shrink font, ellipsis, warning
  diam, atau output final yang tetap ditulis.
- Tabel di atas 12 kolom atau 30 baris data tetap error schema, bukan
  **DECK-FIT**.
- Gambar memakai contain; tidak ada crop atau regangan.

## Invariant

- Tepat 20 layout sesuai urutan kontrak.
- Grid wajib sama dengan token theme, yaitu 12 kolom; setiap area berada di
  dalam grid.
- Setiap `weight` row adalah angka positif finite.
- Area tidak bertumpuk dan nama area unik.
- Setiap layout punya satu slide di setiap template theme.
- Slot dan tipe di spec cocok dengan `LAYOUT_RULES` di schema.
- Placeholder wajib ada dan unik; tidak ada placeholder asing.
- Semua geometri berasal dari spec/token/template, bukan YAML author.
- Binder tidak mengubah rect area dan tidak membuat shape area baru.
- Baris bernomor memakai nomor global dan tinggi baris yang dibagi merata;
  baris kosong dihapus, bukan dibiarkan sebagai gap.
- Dua theme menghasilkan geometri yang sama kecuali warna.
- Template yang hash-nya berbeda dari manifest ditolak checker.
- Tidak ada `LayoutPlan`, `rows` author, `span`, atau `layout: custom`.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Spec memuat 20 layout dan area wajib. | `tools/quality/check_deck_template.py`, `tests/deck/test_template_contract.py` |
| Shape kartu `cards-3`, `cards-2`, dan `image-split-cards` lengkap tanpa dekorasi tambahan; surface berada di belakang teks. | `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py` |
| `cards-2` dan `image-split-cards` memakai dua kartu, bullets shape, dan gambar top-align pada image-split-cards. | `tests/deck/test_cards2_layout.py` |
| Rect `split_cards` (kicker/title/body/bullets) sama dengan token, body dan bullets berbagi area 0,55–2,10 in, dan seluruh teks berada di dalam kartu; tidak ada shape metric, metric label, atau source. | `tests/deck/test_cards2_layout.py`, `tests/design/test_themes.py` |
| Body dan bullets `image-split-cards` tidak boleh ditulis bersamaan; `cards-2` tetap menerima keduanya. | `tests/deck/test_cards2_layout.py` |
| `metric`, `metric_label`, dan `source` ditolak pada item kartu `image-split-cards`. | `tests/deck/test_cards2_layout.py` |
| Judul kartu dua baris, body overflow, dan bullets overflow gagal `DECK-FIT` pada path `cards[i].title/body/bullets`. | `tests/deck/test_cards2_layout.py` |
| TOC 2/5 label bernomor global, baris merata, divider, dan baris kosong hilang. | `tests/deck/test_toc_list_layout.py` |
| Layout list 1/7 butir, nomor, divider, speaker notes, dan overflow `items[i]`; TOC overflow `groupX[i]`. | `tests/deck/test_toc_list_layout.py` |
| Area berada di dalam grid dan tidak bertumpuk. | `tests/deck/test_template_contract.py` |
| Template kedua theme memenuhi placeholder. | `tests/deck/test_template_contract.py`, `check_deck_template.py` |
| Placeholder asing atau duplikat ditolak. | `tests/deck/test_template_contract.py` |
| Hash template cocok dengan manifest. | `check_deck_template.py` |
| Judul memakai warna `ink`. | `check_deck_template.py` |
| Rect area dipertahankan saat objek diganti. | `tests/deck/test_build.py`, `tests/deck/test_binder_edges.py` |
| Code memakai wrap mati dan batas karakter monospace; quote memakai wrap dan estimasi baris. | `tests/deck/test_components.py` |
| Token panjang tabel dan karakter lebar code/quote ikut dihitung. | `tests/deck/test_components.py` |
| Kapasitas code, quote, body, dan bullets kartu diverifikasi lewat build end-to-end; kartu memakai line spacing absolut. | `tests/deck/test_build.py`, `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py` |
| Semua varian tabel dan semua overflow menghasilkan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py` |
| Tidak ada sisa placeholder atau teks contoh. | `src/autooffice/deck/verify/output.py`, `tests/deck/test_verify_output_edges.py` |
