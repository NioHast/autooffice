# Menulis Deck YAML

Halaman ini adalah panduan authoring `deck.yaml` schema v2. Contoh utamanya
adalah [demo deck v2](../../examples/demo-deck/README.md). Kontrak normatifnya
ada di [skema deck](../contracts/deck-schema.md),
[spesifikasi block](../contracts/block-spec.md),
[spesifikasi layout](../contracts/layout-spec.md),
[kontrak chart](../contracts/chart-contract.md),
[panduan figures](figures.md),
[kontrak copy](../contracts/copy.md), dan
[kontrak transcript](../contracts/transcript.md).

Sumber kebenaran daftar layout dan area adalah
[spesifikasi layout](../contracts/layout-spec.md) dan spec v2. Sumber kebenaran
field dan batas nilai adalah
[`schema.py`](../../src/autooffice/deck/config/schema.py). Dokumen ini tidak
menyalin seluruh tabelnya agar tidak basi.

## Daftar Isi

- [Berkas dan struktur](#berkas-dan-struktur)
- [meta dan theme](#meta-dan-theme)
- [Slide dan area](#slide-dan-area)
- [Area dan grid](#area-dan-grid)
- [Katalog layout](#katalog-layout)
- [Kartu cards-3, cards-2, dan image-split-cards](#kartu-cards-3-cards-2-dan-image-split-cards)
- [Bentuk slot khusus](#bentuk-slot-khusus)
- [Teks, bullet, dan math](#teks-bullet-dan-math)
- [Chart](#chart)
- [Tabel](#tabel)
- [Code dan quote](#code-dan-quote)
- [Kapasitas dan DECK-FIT](#kapasitas-dan-deck-fit)
- [Variasi visual dan DECK-FLAT](#variasi-visual-dan-deck-flat)
- [Gambar](#gambar)
- [note](#note)
- [Aset](#aset)
- [Transkrip pembicara](#transkrip-pembicara)
- [Konfigurasi copy checker](#konfigurasi-copy-checker)
- [Check dan build](#check-dan-build)
- [Troubleshooting](#troubleshooting)

## Berkas dan struktur

Satu deck adalah satu berkas YAML. Tidak ada include, partial, atau berkas slide
terpisah. Berkas pendamping berada di folder yang sama:

```text
contoh-deck/
|-- deck.yaml          # wajib
|-- copy.yaml          # opsional
|-- transcripts.md     # opsional
|-- assets/            # foto
|-- figures/src/       # source gambar dan diagram
`-- figures/out/       # PNG/JPEG hasil render
```

Bentuk minimal:

```yaml
schema: autooffice.deck/v2

meta:
  title: "Demo Design System AutoOffice"
  author: "Tim AutoOffice"

theme:
  name: indigo

slides:
  - id: s01
    layout: content
    title: "Kanvas Terang"
    points:
      - "Latar netral dan kartu putih."
```

Aturan umum:

- YAML harus UTF-8 dan dibaca dengan safe loader. Tag kustom, lebih dari satu
  dokumen YAML, alias melingkar, kedalaman lebih dari 20, dan key mapping
  duplikat ditolak.
- Hanya `schema`, `meta`, `theme`, dan `slides` yang boleh ada di top level.
  Key asing ditolak di semua level; tidak ada `extra` atau `metadata` bebas.
- `schema` wajib `autooffice.deck/v2`. `meta`, `theme`, dan minimal satu slide
  wajib ada.
- Tidak ada `defaults`, `blocks`, `rows`, `areas`, `span`, `id` block, atau
  `layout: custom`. Semua field visual dan geometri adalah milik template dan
  design token. `rows` dan `areas` hanya ada di spec template, bukan di
  `deck.yaml`.
- Semua path aset relatif terhadap direktori `deck.yaml`.
- Urutan array `slides` adalah urutan presentasi.

## meta dan theme

`meta.title` dan `meta.author` wajib berupa teks tidak kosong. `meta.subtitle`,
`meta.organization`, `meta.date`, `meta.language`, dan `meta.description`
opsional. `meta.language` tidak divalidasi sebagai kode bahasa; copy checker
memakai bahasa Inggris bila nilainya diawali `en` (tidak peka huruf besar),
selain itu Indonesia. `meta.description` tidak dirender.

`theme` wajib berisi `name`; nilainya `indigo` atau `hitam`. Theme hanya
mengganti warna. Tidak ada default theme di schema, jadi `theme.name` harus
ditulis. Tidak ada token, path output, ID Google, atau state build di `meta`.

## Slide dan area

Setiap slide wajib punya `id` berpola `^s[0-9]{2,}$` dan unik. Field `layout`
wajib dan harus salah satu dari 20 nama layout. Field `note` opsional; isinya
menjadi speaker notes, bukan teks di kanvas. Semua layout non-cover wajib
menulis `kicker`; cover menerima kicker opsional. Kicker wajib muat satu baris;
build gagal **DECK-FIT** di `slides[N].kicker` bila kicker membungkus ke judul.
Setelah field slide, key mapping adalah nama area layout tersebut.

Author tidak menulis `blocks`, `id` block, `type` block, `role`, `span`, atau
koordinat. Nama area sudah menentukan tipe isi dan format teksnya. Contohnya
`title` selalu teks, `points` selalu bullet, `chart1` selalu chart, dan
`table1` selalu tabel pada layout yang menyediakannya.

Slot wajib harus ada. Slot opsional boleh dihilangkan. `toc` wajib punya
minimal satu dari `group1` sampai `group3` dan tiap grup berisi 1 sampai 5
label; `kpi` wajib punya minimal satu dari `kpi1` sampai `kpi4`. Layout `list`
wajib memuat `items` berisi 1 sampai 7 butir; `note` menjadi speaker notes
seperti layout lain. Daftar lengkap area wajib dan opsional per layout ada di
spec v2 dan divalidasi oleh `LAYOUT_RULES` di
[`schema.py`](../../src/autooffice/deck/config/schema.py).

## Area dan grid

Spec v2 mendukung **grid areas** dan **frame absolut**. Katalog 20 layout
memakai frame untuk header yang konsisten: judul `0,78–1,80 in` dan konten
mulai `1,95 in`. Layout grid tetap tersedia untuk data template lain:

```yaml
# Ini data template, bukan deck.yaml author.
version: 2
grid: {columns: 12}
layouts:
  prose:
    frame: true
    areas:
      - {name: kicker, x: 0.9, y: 0.55, width: 11.53, height: 0.24}
      - {name: title, x: 0.9, y: 0.78, width: 11.53, height: 1.02}
      - {name: body,  x: 0.9, y: 1.95, width: 9.5, height: 4.91}
  content:
    frame: true
    areas:
      - {name: kicker, x: 0.9, y: 0.55, width: 11.53, height: 0.24}
      - {name: title,  x: 0.9, y: 0.78, width: 11.53, height: 1.02}
      - {name: points, x: 0.9, y: 1.95, width: 11.53, height: 4.23, surface: card}
```

- Layout grid memakai `row`/`column` 0-based; `column_span` wajib dan
  `row_span` opsional. `weight` row wajib angka positif finite.
- Layout `frame: true` memakai `x`, `y`, `width`, dan `height` dalam inci.
  `rows` tidak boleh ada pada layout frame.
- `surface: card` menaruh kartu putih. Text box diinset dari surface oleh
  token. Tidak ada lagi `surface: note`; catatan tidak dirender di kanvas.
- `text_box: surface` hanya sah bersama `surface: card`. Text box dimulai di
  tepi atas kartu, sedangkan padding atas dipasang sebagai margin teks; opsi
  ini dipakai body `image-split` agar gambar dan body rata atas. Kapasitas
  code/quote memakai tinggi efektif setelah padding, sehingga teks yang
  meluap ke padding bawah tetap gagal `DECK-FIT`.
- Jumlah kolom grid mengikuti token theme; spec dengan nilai lain ditolak
  `DECK-TEMPLATE`. Aturan lengkap ada di
  [kontrak layout](../contracts/layout-spec.md).
- Area tidak boleh bertumpuk dan seluruh area harus berada di dalam kanvas.
- Nama area sama dengan nama slot author, sehingga YAML slide tidak berubah
  saat spec diubah.
- Katalog layout tetap dengan nama yang sama. Tidak ada layout `custom`.
- Author tidak menulis contoh di atas. Perubahan area adalah pekerjaan template:
  ubah spec, jalankan generator, rebaseline template, lalu review visual.

## Katalog layout

Schema v2 memakai katalog layout yang sama dengan spec template. Daftar nama
layout dan area ada di [spesifikasi layout](../contracts/layout-spec.md) dan
spec v2. Panduan visual ada di [panduan deck](../format/panduan-deck.md).

- `cover` membuka deck; `title` dan `author` wajib. `subtitle` dan `role`
  opsional; `kicker`/`summary` tetap diterima tetapi tidak dipakai pada model
  cover baru. Tidak ada metrik wajib di cover. Area `subtitle` hanya ada di
  cover; `diagram` dan `image-full` memakai `alt` gambar dan `credit`.
- `closing` memakai latar putih, bar accent kiri, kicker, judul 38 pt,
  kontak, dan nomor slide.
- `prose` menaruh teks langsung di atas background, tanpa kartu. Area `body`
  memakai lebar 9,5 inci dari x 0,9 inci dan tinggi 1,95 sampai 6,86 inci;
  beberapa paragraf diperbolehkan, sedangkan pemecahan ke kartu atau `list`
  adalah keputusan author.
- Judul layout `content` dan `table` wajib muat satu baris; build gagal
  **DECK-FIT** bila judul membungkus, tanpa memotong atau mengecilkan font.
- Layout isi, penutup, dan media mengikuti area yang dideklarasikan spec.
- `background` memakai tiga objek `point`; `flow` memakai empat objek `step`;
  `matrix` memakai empat objek kuadran.
- `cards-3` menampilkan tiga kartu sejajar; `cards-2` menampilkan dua kartu
  lebar. Keduanya wajib memakai `kicker`, `title`, dan field `cards` dengan
  jumlah item tetap. `image-split-cards` menampilkan gambar di kiri serta dua
  kartu bertumpuk di kanan, sehingga wajib memuat `image1` dengan `source`
  dan `alt`. `note` menjadi speaker notes pada ketiganya.
- `toc` menampilkan tiga kartu grup berisi baris bernomor; `list` menampilkan
  satu kolom 1 sampai 7 butir bernomor. Speaker notes mengikuti aturan umum
  seperti layout lain.
- Tidak ada layout `section`, `bars`, `line`, `donut`, `image-grid`, atau
  `custom` di v2. `code` dan `quote` bukan layout; keduanya block yang
  ditempatkan pada area yang mendukung kind tersebut.

Nama layout dan area adalah kontrak. Layout asing atau area di luar layout
ditolak dengan `DECK-SCHEMA`/`DECK-UNKNOWN-KEY` yang menyebut path field.

## Kartu cards-3, cards-2, dan image-split-cards

`cards-3`, `cards-2`, dan `image-split-cards` memakai payload komposisi
`cards`, bukan block. Setiap item kartu memiliki hierarki sendiri:

```yaml
- id: s03
  layout: cards-2
  kicker: "EVALUASI"
  title: "Kelebihan dan Kekurangan"
  cards:
    - kicker: "KELEBIHAN"
      title: "Data lapangan"
      body: "Data sebelum-sesudah, angka operasional jelas."
      metric: "265"
      metric_label: "Temuan"
      source: "Laporan internal"
    - kicker: "KEKURANGAN"
      title: "Satu perusahaan"
      bullets:
        - "Tanpa pembanding dan tanpa uji statistik."
        - "Angka tidak konsisten: 265 vs 269."
  note: "Status: paper konferensi Scopus Q3."
```

`image-split-cards` memakai payload yang sama, ditambah gambar wajib:

```yaml
- id: s04
  layout: image-split-cards
  kicker: "MODEL DATA"
  title: "Struktur Data"
  image1:
    source: "assets/erd.png"
    alt: "Diagram relasi sembilan entitas"
  cards:
    - kicker: "ENTITAS INTI"
      title: "Klaim dan temuan"
      body: "Sembilan entitas menyimpan klaim dan temuan."
    - kicker: "RETENSI DATA"
      title: "Agregat non-identitas"
      bullets: ["Data agregat tanpa identitas.", "Retensi mengikuti arsip."]
  note: "Speaker notes untuk model data."
```

Kedua kartu pada contoh itu sengaja memakai satu jenis isi: `image-split-cards`
hanya menerima body **atau** bullets per kartu karena keduanya berbagi satu
area. Layout ini juga tidak punya metric, metric label, atau source.

- `cards-3` wajib berisi tepat tiga item; `cards-2` dan `image-split-cards`
  wajib berisi tepat dua item. Jumlah lain ditolak `DECK-SCHEMA`.
- Setiap item wajib memuat `title` dan minimal satu dari `body` atau
  `bullets`. `bullets` menerima 1 sampai 6 butir satu baris dan hanya tersedia
  pada `cards-2` serta `image-split-cards`; newline internal ditolak
  `DECK-SCHEMA`.
- `cards-2` memakai shape body dan bullets terpisah, sehingga keduanya boleh
  ada dalam satu kartu dan body tampil lebih dulu. `image-split-cards` memakai
  satu area untuk body dan bullets, sehingga setiap kartu wajib memilih tepat
  satu: body saja atau bullets saja. Kombinasi keduanya ditolak `DECK-SCHEMA`
  di `slides[N].cards[i].bullets`.
- `kicker` opsional pada semua kartu. `metric`, `metric_label`, dan `source`
  hanya tersedia pada `cards-3` dan `cards-2`; pada `image-split-cards`
  ketiganya ditolak `DECK-UNKNOWN-KEY`. Shape opsional yang kosong tidak
  ditampilkan.
- `image-split-cards` wajib memuat `image1` dengan `source` dan `alt`.
  Gambar memakai contain, rata atas, dan tidak di-crop.
- Kunci asing pada item ditolak `DECK-UNKNOWN-KEY`. Field `cards` pada layout
  lain juga ditolak `DECK-UNKNOWN-KEY`.
- Body atau bullets kartu yang tidak muat setelah wrap ditolak **DECK-FIT**
  dengan path `slides[N].cards[i].body` atau
  `slides[N].cards[i].bullets`; tidak ada pengecilan font atau pemotongan teks.
- Semua field kartu adalah teks biasa, bukan math. `$5` dan `$x$` diterima
  dan dirender literal; jangan menulis `\$` karena backslash ikut tersimpan.

## TOC bernomor dan layout list

`toc` dan `list` sama-sama memakai baris bernomor. Author hanya menulis array
teks; nomor, posisi, dan divider dihasilkan binder.

```yaml
- id: s03
  layout: toc
  kicker: "PETA DECK"
  title: "Peta Tiga Bagian"
  group1: ["Dasar tampilan", "Struktur"]
  group2: ["Data", "Chart", "Tabel"]

- id: s29
  layout: list
  kicker: "DAFTAR BERNOMOR"
  title: "Tujuh Butir"
  items:
    - "Butir pertama"
    - "Butir kedua"
```

- `group1` sampai `group3` masing-masing menerima 1 sampai 5 label. Nomor
  bersambung global antargrup; grup yang tidak ditulis tidak memakai nomor.
- `list` wajib memuat `items` berisi 1 sampai 7 butir; `note` dan alias
  `notes` mengikuti aturan speaker notes seperti layout lain.
- Baris yang dipakai dibagi merata pada tinggi area; baris kosong dihapus.
- Teks baris dibatasi tiga baris visual. Overflow menghasilkan **DECK-FIT**
  pada `slides[N].groupX[i]` atau `slides[N].items[i]`.
- Nomor memakai 12 pt bold accent pada kolom 0,5 inci; label TOC 15,5 pt ink,
  teks list 14 pt ink, dan divider 1 px warna border theme.

## Bentuk slot khusus

Beberapa slot menerima objek, bukan skalar:

```yaml
point1:
  heading: "Fokus"
  text: "Satu slide membawa satu pesan utama."

step1:
  heading: "01"
  text: "Ajukan formulir dan lampiran."

q1:
  heading: "Prioritas"
  text: "Dampak tinggi, upaya rendah. Kerjakan sekarang."
```

`point` dan `step` menerima `heading` opsional dan `text` wajib. `q1` sampai
`q4` menerima `heading` dan `text`, keduanya wajib. Semua nilai teks tersebut
boleh memakai math seperti field teks lain.

## Teks, bullet, dan math

Field `title`, `subtitle`, `credit`, `contact`, `kicker`, dan teks pada
`point`/`step` menerima satu string. Field `items` pada `bullets` menerima
daftar string minimal satu item. Field `note` bukan teks kanvas; lihat bagian
[note](#note).

Area `body` pada layout `prose` dan `image-split` menerima string **atau**
mapping. String dan mapping `{text: ...}` menjadi block `text`; mapping dengan
`kind: code` atau `kind: quote` menjadi block code/quote. Karena `body`
menerima tiga kind,
code wajib memakai `kind: code`; quote dapat dipilih dari `source`, tetapi
`kind: quote` eksplisit lebih jelas. Tanpa `kind` dan tanpa `source`, mapping
`{text: ...}` menjadi text. Di area yang hanya menerima satu kind non-teks,
`kind` tidak perlu diulang.

Teks disimpan dan dirender literal oleh binder; tidak ada parser inline
Markdown di engine v2. Jangan menulis `**bold**`, link Markdown, HTML, atau
sintaks Markdown lain dan berharap format khusus. Karakter `$...$` dan
`$$...$$` adalah penanda math, bukan teks biasa; dolar literal ditulis `\$`.

Math adalah isi teks, bukan block:

- `$...$` untuk inline dan `$$...$$` untuk display.
- Sintaks hanya diproses pada field teks yang diizinkan
  [skema deck](../contracts/deck-schema.md#teks-dan-math), bukan
  pada sel tabel, kategori atau legend chart, code, quote, atau field kartu
  `cards`.
- Code, quote, dan field kartu literal: `$...$` tidak diproses dan `Harga $5`
  tetap `Harga $5`. Jangan menulis `\$` di code, quote, atau kartu karena
  backslash akan tersimpan.
- PPTX mengonversi LaTeX ke OMML lewat Pandoc. Pandoc harus tersedia saat
  build dan hanya dipanggil bila ada math.
- Slides merender math menjadi PNG lewat matplotlib. Bila render gagal, build
  Slides memberi warning dan memakai teks polos sebagai fallback.
- Engine tidak menjamin seluruh LaTeX didukung. Ekspresi yang tidak dipahami
  Pandoc atau matplotlib dapat menggagalkan build PPTX atau memicu fallback
  PNG di Slides.

## Chart

Chart memakai area chart pada layout yang menyediakannya; daftar area ada di
[kontrak chart](../contracts/chart-contract.md). Field wajib:
`kind`, `alt`, `categories`, dan `series`. Field opsional:
`orientation` dan `unit`, serta `legend` berupa daftar string. Chart tidak
punya field `title`; judul slide sudah representatif.

```yaml
chart1:
  kind: bar
  orientation: horizontal
  alt: "Diagram batang horizontal waktu proses: Formulir 12 jam, Verifikasi 18 jam, Tinjauan 24 jam, Keputusan 8 jam"
  categories: ["Formulir", "Verifikasi", "Tinjauan", "Keputusan"]
  series:
    - name: "Jam"
      values: [12, 18, 24, 8]
  unit: "jam"
  legend:
    - "Formulir 12 jam"
    - "Verifikasi 18 jam"
```

- `kind` hanya `bar`, `line`, atau `donut`.
- `orientation` hanya `vertical` atau `horizontal`; hanya `bar` yang
  membedakan kedua orientasi. `line` dan `donut` mengabaikannya.
- `bar` dan `line` menerima 1 sampai 4 seri. `donut` menerima tepat satu seri
  dan 2 sampai 4 kategori berwarna.
- Setiap seri harus punya jumlah `values` yang sama dengan `categories`; semua
  nilai harus angka finite.
- `categories` minimal dua untuk semua kind.
- `categories`, `series[].name`, `unit`, dan `legend` adalah plain text.
  Markdown dan math tidak diproses di field chart.
- `unit` dirender sebagai teks 10 pt muted di area `unit` di bawah plot; tidak
  ada judul sumbu native.
- `legend` mengisi placeholder legend bila layout chart menyediakannya. Bila
  kosong, legend dihasilkan dari nama seri untuk `bar`/`line` atau nama kategori
  untuk `donut`. Layout `chart-split` tidak menampilkan legend.
- Judul chart native dan legend native selalu dimatikan.
- Chart wajib native di PPTX dan linked Sheets chart di Slides; chart tidak
  pernah menjadi gambar.
- Chart PPTX memakai tipe native yang dipilih dari `kind` dan `orientation`.
  Binder tidak menetapkan warna per seri; warna mengikuti color scheme theme
  yang dihasilkan dari token. Pemetaan warna final belum diverifikasi visual.

Empat tampilan chart yang dicakup demo deck adalah bar vertikal, bar
horizontal, line, dan donut. Contohnya ada di `s09` sampai `s12` pada
[`deck.yaml`](../../examples/demo-deck/deck.yaml).

## Tabel

```yaml
table1:
  size: m
  columns: ["Modul", "Status", "Progres"]
  rows:
    - ["Onboarding", "Selesai", "100%"]
    - ["Dashboard", "Berjalan", "72%"]
```

Jumlah sel setiap baris harus sama dengan jumlah kolom. Tidak ada merged cell,
nested table, rowspan, atau colspan. Batas jumlah kolom dan baris, serta arti
`columns`, ada di [kontrak block](../contracts/block-spec.md); tabel di atas
batas ditolak. `columns` selalu menjadi header native dan `first_row` pada tabel
PPTX.

`size` opsional dengan nilai `s`, `m`, atau `l`; default `m`. Ukuran teks body
mengikuti varian (11/13/15 pt); header selalu 14 pt bold accent dengan border
bawah accent. Kolom pertama body selalu bold. Tinggi baris header/body berasal
dari token dan sama untuk semua varian. `emphasis_column` opsional, berupa indeks
1-based, dan menyorot satu kolom pada block tabel. Layout `comparison` tidak
menyediakan area tabel; field ini tidak berlaku di sana. Tabel wajib menjadi
table native yang editable, bukan gambar.

Kapasitas tabel mengikuti
[kontrak layout](../contracts/layout-spec.md#kapasitas-dan-deck-fit); detailnya
tidak disalin di sini. Tabel tanpa `size` (default `m`) juga diperiksa; overflow
gagal dengan **DECK-FIT**; isi tidak diperkecil atau dipotong otomatis.

## Code dan quote

`code` dan `quote` adalah block, bukan layout. Keduanya ditempatkan pada area
yang dideklarasikan menerima kind tersebut di spec. Pada layout `prose` dan
`image-split`, area `body` menerima `text`, `code`, dan `quote`. Contoh berikut
memakai `kind` eksplisit agar jenis payload tidak bergantung pada tebakan:

```yaml
- id: s20
  layout: prose
  title: "Query Proyek Aktif"
  body:
    kind: code
    text: |
      SELECT nama, status, tanggal
      FROM proyek
      WHERE status = 'aktif'
      ORDER BY tanggal DESC;
```

- `code` memakai `{kind: code, text}` dan wajib punya `text`; tidak ada
  `language` karena label bahasa tidak dirender.
- Tidak ada field `filename`, `line_numbers`, `caption`, atau `fit`.
- Indentasi memakai spasi; karakter tab ditolak `DECK-SCHEMA`.
- Code memakai wrap mati. Batas karakter per baris dan total tinggi mengikuti
  [kontrak layout](../contracts/layout-spec.md#kapasitas-dan-deck-fit). Baris
  yang terlalu panjang atau total tinggi yang melebihi area membuat build gagal
  dengan **DECK-FIT**.

```yaml
- id: s21
  layout: prose
  title: "Kutipan"
  body:
    kind: quote
    text: "Rapat yang baik berakhir dengan keputusan. Harga $5 bukan math."
    source: "Catatan tim AutoOffice"
```

- `quote` wajib punya `text`; `source` opsional adalah atribusi teks.
- `source` pada quote bukan path aset dan bukan catatan sumber slide.
- Quote memakai wrap aktif. Kapasitas per baris, karakter lebar, dan baris
  `source` mengikuti
  [kontrak layout](../contracts/layout-spec.md#kapasitas-dan-deck-fit). Bila
  melebihi tinggi area, build gagal dengan **DECK-FIT**.
- Quote literal: `$...$` tidak diproses, jadi `Harga $5` tetap `Harga $5`.
  Jangan menulis `\$` di quote karena backslash ikut tersimpan.

Aturan pemilihan kind untuk area multi-kind ada di
[kontrak block](../contracts/block-spec.md#pemilihan-kind). Untuk area `body`,
code wajib memakai `kind: code`; tanpa `kind`, mapping `{text: ...}` menjadi
text. `language` bukan diskriminator dan bukan field code. Payload
`{text, language}` di area yang menerima `text` diproses sebagai text lalu
ditolak `DECK-UNKNOWN-KEY` di path `slides[0].body.language`. Kesalahan ini
umum saat migrasi dari contoh code lama: hapus `language` dan pakai
`{kind: code, text}`.

Code dan quote memakai shape area dari template; binder tidak membuat card atau
shape dekoratif baru.

## Kapasitas dan DECK-FIT

Tabel, code, dan quote diperiksa kapasitasnya terhadap tinggi area. Rumus,
batas karakter, aturan wrap, dan varian tabel adalah milik
[kontrak layout](../contracts/layout-spec.md#kapasitas-dan-deck-fit) dan
[kontrak block](../contracts/block-spec.md#kapasitas); jangan menyalinnya ke
dokumen ini. Ringkasnya: semua overflow tabel, code, dan quote gagal dengan
**DECK-FIT**.

Kapasitas hanya dihitung saat build. `check` dan `--dry-run` tidak menghitung
kapasitas; keduanya memvalidasi schema, kontrak template, copy, transkrip, aset,
dan kualitas struktural. Karena itu **DECK-FIT** baru muncul saat build, bukan
saat `check` atau `--dry-run`.

Bila kapasitas terlampaui, build gagal dengan **DECK-FIT**. Ini bukan autofit,
bukan shrink font, dan bukan warning yang tetap menghasilkan output. Perbaiki
dengan salah satu cara berikut:

- perkecil isi: kurangi baris tabel, baris kode, panjang baris kode, atau
  panjang kutipan;
- pecah baris kode secara manual bila sintaks mengizinkan, atau pindahkan
  komentar panjang ke luar blok code;
- pecah slide menjadi dua atau lebih;
- pilih `size` tabel yang lebih kecil (`l` ke `m`, atau `m` ke `s`). Tabel
  tanpa `size` memakai default `m` 13 pt dan tetap diperiksa.

## Variasi visual dan DECK-FLAT

Deck yang terlalu monoton secara struktural ditolak **DECK-FLAT** oleh `check`,
`build --target pptx`, `build --target slides`, dan `--dry-run`. Kontrak
lengkapnya ada di [kontrak kualitas deck](../contracts/deck-quality.md).
Ringkasan aturannya:

| Aturan | Ambang |
| --- | --- |
| Prosa terlalu banyak | Lebih dari 30 persen slide isi, deck minimal 4 slide. |
| Satu layout terlalu dominan | Lebih dari 50 persen slide isi, deck minimal 6 slide. |
| Tanpa layout visual | Tidak ada `table`, `chart`, `diagram`, `cards-2`, `cards-3`, `image-split-cards`, `flow`, `matrix`, `comparison`, layout gambar, atau varian split-nya. |
| Prosa berurutan | Tiga slide prosa atau lebih berturut-turut. |

Slide isi adalah semua slide kecuali `cover` dan `closing`. Rasio memakai slide
isi sebagai penyebut, sedangkan ambang minimal memakai total slide. Slide
`prose` yang body-nya `code` atau `quote` bukan prosa naratif: slide itu tidak
dihitung dalam rasio prosa dan memutus rangkaian prosa.

Contoh pesan:

```text
[DECK-FLAT] slides[1,2,3]: 3 slide prose berurutan pada slides[1,2,3]
(urutan: s02, s03, s04). Gunakan cards-2, cards-3, image-split,
image-split-cards, table, chart, atau list untuk bagian ini.
```

Perbaiki dengan menyisipkan layout visual atau memecah rangkaian. Pilihan yang
tersedia: `cards-2`, `cards-3`, `image-split`, `image-split-cards`, `table`,
`chart`, `diagram`, `comparison`, `matrix`, `flow`, `image-full`, atau
`chart-split`. Layout `list` bukan visual untuk aturan ini, tetapi tetap
berguna sebagai pemutus rangkaian prosa.

Untuk deck tanpa layout visual, saran yang dipakai adalah `image-split`,
`image-split-cards`, `cards-2`, `cards-3`, `diagram`, `table`, atau `chart`.
Build dan Slides gagal sebelum output atau state ditulis; tidak ada PPTX atau
workspace parsial yang ditinggalkan.

## Gambar

```yaml
image1:
  source: "assets/workspace.jpg"
  alt: "Meja kerja dengan laptop dan kopi"
```

`image` wajib punya `source` dan `alt`; tidak ada field `path`, `fit`, atau
`caption`. Format yang diterima hanya `.png`, `.jpg`, dan `.jpeg`. Gambar selalu
memakai contain tanpa crop dan tanpa regangan.

Foto boleh diletakkan di `assets/` dan berformat JPEG. PNG wajib punya source di
`figures/src/` dan dirender oleh alat figures ke `figures/out/`; lihat
[figures.md](figures.md).

```yaml
image1:
  source: "figures/out/alur-pengajuan.png"
  alt: "Diagram alur pengajuan cuti dari formulir sampai keputusan"
```

Layout yang memakai slot `diagram1` juga menerima block `image` yang sama:

```yaml
diagram1:
  source: "figures/out/01-authoring-flow.png"
  alt: "Diagram alur authoring deck dari tulis YAML, check, build, sampai verifikasi output"
```

`source` menerima PNG atau JPEG. `kind: diagram` dan source `.puml` ditolak
`DECK-SCHEMA` dengan arahan memakai `image`. Engine tidak merender PlantUML;
`check` dan `--dry-run` memvalidasi keberadaan, path, dan isi PNG/JPEG serta
`alt`. Aset yang hilang atau bukan PNG/JPEG valid menghasilkan
`[ERROR] DECK-INPUT`.

## note

```yaml
- id: s03
  layout: content
  kicker: "KANVAS"
  note: |
    Tekankan bahwa satu model isi dipakai untuk semua target.
  title: "Kanvas Terang"
  points:
    - "Latar netral dan kartu putih."
```

`note` adalah plain text, boleh multiline, dan menjadi speaker notes di PPTX.
Field ini tidak tampil di kanvas dan bukan transkrip. `note: false` menandai
catatan kosong secara eksplisit; field yang dihilangkan juga menghasilkan tanpa
notes slide. `note: null` dan `note: ""` ditolak, demikian juga tipe selain
string atau `false`. Saat build, notes
ditulis setelah PPTX disimpan dan diverifikasi terhadap payload. `notes` lama
masih diterima sebagai alias, tetapi jangan menulis keduanya bersamaan.

## Aset

- Path relatif terhadap direktori YAML; pemisah `\` dan `/` diterima dan
  dinormalisasi ke `/`. Untuk path ber-backslash di YAML, gunakan single quote
  seperti `'assets\foto.png'` agar `\f` tidak dibaca sebagai escape YAML.
- Path absolut, UNC, drive letter, `..`, dan URL remote ditolak oleh schema.
- `check` memastikan gambar yang dirujuk ada, berada di dalam direktori deck,
  dan berisi PNG/JPEG valid. `build` memakai validasi aset yang sama.
- Gambar wajib punya `alt` non-kosong. Diagram memakai block `image` dan wajib
  punya source di `figures/src/`.
- Berkas yang tidak dipakai bukan error; tidak ada pemeriksaan aset yatim.
- Font tidak diambil dari path pengguna. Template memakai Arial dan tidak
  menanam font; Liberation Sans hanya dipakai untuk pengukuran tabel, bukan
  font runtime yang di-embed.

## Transkrip pembicara

`transcripts.md` opsional. Bila ada, setiap slide wajib punya tepat satu
bagian, urutan bebas, dan mapping memakai ID slide. Kontrak lengkapnya ada di
[kontrak transcript](../contracts/transcript.md). Contoh deck 30 slide tidak
menyertakan berkas transkrip statis; berkas itu hanya ditambahkan bila deck
memang memerlukan naskah pembicara.

```markdown
# Transkrip Demo Design System AutoOffice

## s01. Komponen Presentasi AutoOffice
**Perkiraan durasi:** 45 detik

### Indonesia
Cover ini membuka deck dengan judul Komponen Presentasi AutoOffice.

### English
This cover opens the deck with the title Komponen Presentasi AutoOffice.
```

- Heading bagian wajib `## <slide_id>. <judul>`, memakai titik setelah ID.
  Judul tidak dicocokkan dengan `meta.title` atau judul slide.
- `### Indonesia` wajib dan tidak boleh kosong. `### English` opsional dan
  harus muncul setelah Indonesia.
- `**Perkiraan durasi:** <detik> detik` opsional dan harus bilangan bulat
  positif.
- Transkrip bukan notes, tidak masuk PPTX notes, dan tidak disinkronkan ke
  Google Slides.
- Bila build PPTX berhasil dan transkrip ada, berkas disalin byte demi byte ke
  `<stem>.transcript.md` di direktori output.

## Konfigurasi copy checker

`copy.yaml` opsional dan harus berada di folder deck yang sama. Tanpa berkas
ini, semua rule default aktif. Schema-nya tetap `schema: 1`. Contoh:
[copy.yaml demo deck](../../examples/demo-deck/copy.yaml).

```yaml
schema: 1

targets:
  slides: true
  notes: true
  transcript: true

rules:
  sentence_length:
    severity: warning
    max_words: 25
  dash:
    severity: error
  banned_phrases:
    severity: error
    extra:
      id:
        - "frasa yang dilarang"

allow:
  - key: "s06.chart1.unit"
    rules: [sentence_length]
    reason: "Satuan chart pendek"
```

Rule yang didukung hanya `banned_phrases`, `dash`, dan `sentence_length`.
Nama rule di luar tiga rule itu ditolak saat load; daftar dan kode error ada di
[kontrak copy](../contracts/copy.md).

Merge dilakukan per rule. `enabled: false` atau `severity: off` mematikan
rule. `allow` wajib punya `reason`; `rules` harus nama rule yang dikenal dan
bila tidak diisi berlaku untuk semua rule aktif. `allow.key` adalah locator
diagnostik, misalnya `s06.chart1.unit`; nilainya tidak dicocokkan dengan daftar
key yang ada. `extra` berisi frasa literal per bahasa, bukan regex. Error
menghentikan build sebelum render; warning dicetak dan build tetap jalan.
Tidak ada flag untuk melewati checker. Latar belakang aturan ada di
[Aturan menulis](writing-rules.md#copy-checker-deck).

## Check dan build

Jalankan dari akar repo:

```bash
uv run autooffice check examples/demo-deck/deck.yaml
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --dry-run
uv run autooffice build examples/demo-deck/deck.yaml --target pptx
uv run autooffice build examples/demo-deck/deck.yaml --target slides
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --theme hitam
```

- Mencari gambar yang dirujuk, termasuk output `figures/out/`. Aset yang hilang
  dilaporkan sebagai `[ERROR] DECK-INPUT` dengan slide, area, dan path. `check`
  tidak merender gambar atau math, dan tidak menghitung kapasitas
  tabel/code/quote/body kartu.
- `build` dan `--dry-run` memakai validasi aset yang sama; error `DECK-INPUT`
  muncul sebelum render atau sebelum dry-run dinyatakan valid. Dry-run juga
  tidak menghitung kapasitas; **DECK-FIT** baru muncul saat `build` benar-benar
  merender.
- `--target` wajib untuk build. Target deck hanya `pptx` dan `slides`, dan
  keduanya boleh digabung dengan koma.
- `pptx` adalah jalur offline. `slides` memerlukan extra `google` serta
  kredensial OAuth; lihat [google-oauth.md](google-oauth.md). Urutan `slides`:
  validasi output dan state, validasi isi deck serta aset, kredensial Google,
  lalu build dan publish. Deck invalid tidak memuat kredensial atau menyimpan
  token.
- `--theme indigo|hitam` menimpa `theme.name`. `--out DIR` memindahkan artefak
  final dan manifest. `--keep` didukung untuk deck dan mempertahankan workspace
  `.<stem>-*` (target `pptx`) atau `.<stem>-slides-*` (target `slides`) sambil
  mencetak `[INFO] intermediate dipertahankan: <path>`.
- `--dry-run` memvalidasi input deck dan aset tanpa menulis output, lalu
  mencetak `[OK] dry-run ...: valid`, `[INFO] slide: N`, dan `[INFO] target:`.
  `--sync` tidak didukung untuk deck dan ditolak dengan kode keluar 2. Tidak
  ada `pull`, `diff`, atau `apply`.
- Untuk `examples/<nama>/`, output final ditulis ke `examples/<nama>/out/`.
  Target `pptx` menulis PPTX, manifest `build.json`, dan salinan transkrip bila
  ada.
- Target `slides` membangun PPTX di workspace `.<stem>-slides-*` sementara,
  membentuk variant Slides, lalu publish satu arah. Hasil yang selalu ditulis
  adalah state di `.autooffice/state/` di samping YAML. Tanpa `--keep`, PPTX
  sementara dihapus.
- Cache OMML mengikuti [kontrak CLI](../contracts/cli.md). Tidak ada cache
  render gambar karena PNG/JPEG sudah dirender di luar engine.
- PDF tidak dibangun. Setelah review, ekspor PDF manual dari PowerPoint; lihat
  [pdf-export.md](pdf-export.md).

Rincian target, flag, dan kode keluar ada di [CLI AutoOffice](cli.md).

## Troubleshooting

| Gejala | Sebab | Tindakan |
| --- | --- | --- |
| Field `defaults`, `blocks`, `rows`, `areas`, atau `span` ditolak | Sisa schema v1 atau data template ditulis di `deck.yaml` | Hapus field; tulis isi langsung pada nama area. `rows`/`areas` hanya untuk spec template. |
| Layout atau slot tidak dikenal | Nama layout/area di luar schema v2 | Pakai nama dari katalog layout dan spec template. |
| Slot wajib hilang | Layout mewajibkan area yang belum diisi | Isi area wajib; cek pesan path field. |
| Chart ditolak | Seri atau kategori melewati batas | `bar`/`line` maksimal 4 seri; `donut` 1 seri dan 2 sampai 4 kategori. |
| Baris tabel ditolak | Jumlah sel tidak sama dengan kolom | Samakan panjang setiap baris; maksimal 12 kolom dan 30 baris data. |
| Build gagal DECK-FIT | Tabel tidak muat (termasuk default `m`), baris code terlalu panjang, atau quote meluap setelah wrap | Kurangi baris/teks, pecah baris code, pecah slide, atau pilih `size` tabel lebih kecil. |
| Code atau quote ditolak | Field asing, tab pada code, `language`, atau payload bukan mapping yang benar | Pakai `{kind: code, text}` untuk code dan `{kind: quote, text, source?}` untuk quote; hapus `language` (`DECK-UNKNOWN-KEY` di `slides[0].body.language`) dan ganti tab dengan spasi. |
| Gambar gagal saat check/build | Berkas hilang, path keluar folder, format selain PNG/JPEG, atau PNG/JPEG rusak | Pakai path relatif dengan `/` dan format `.png`, `.jpg`, atau `.jpeg`; perbaiki `DECK-INPUT`. Render dulu source figures bila gambar berasal dari `figures/src/`. |
| `kind: diagram` atau `.puml` ditolak | Sisa pipeline PlantUML lama | Ganti dengan block `image` dan PNG/JPEG hasil `figures/out/`; `DECK-SCHEMA` menunjuk field yang salah. |
| Math gagal di PPTX | Pandoc tidak tersedia atau LaTeX tidak didukung | Pasang Pandoc; sederhanakan ekspresi. |
| Transkrip gagal | Slide hilang, duplikat, atau asing | Tulis tepat satu bagian per slide dengan ID yang cocok. |
| Copy checker error | Rule error atau frasa terlarang | Perbaiki naskah atau tambahkan `allow` dengan alasan. |

Bila `check` dan `build` berbeda hasilnya, ingat bahwa `check` memvalidasi aset
tetapi tidak merender math. Perbaiki input, jangan mengakali gate dengan
menghapus `alt`, memakai gambar chart, atau menambah field visual. Bila gambar
berasal dari figures, perbaiki source di `figures/src/` lalu render ulang;
jangan mengedit PNG di `figures/out/`.
