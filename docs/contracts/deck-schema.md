# Kontrak Skema Deck

Kontrak ini membekukan bentuk `deck.yaml` schema v2 sebagai satu-satunya input
authoring deck. Daftar field dan batas nilai yang mengikat adalah
[`src/autooffice/deck/config/schema.py`](../../src/autooffice/deck/config/schema.py);
daftar area per layout adalah spec v2 (`template/spec.py`, dengan data
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml)).
Dokumen ini menjelaskan invariant, bukan menyalin tabel field yang dapat basi.

Status: aktif, schema `autooffice.deck/v2`; `kind: diagram` ditolak
`DECK-SCHEMA` dan diganti `image` dengan PNG/JPEG hasil figures.
Sumber: `SCHEMA_ID`, `LAYOUT_RULES`, grup min-one yang diturunkan dari spec,
dan validator di `config/schema.py`; loader di `config/loader.py`.

## Daftar Isi

- [Input dan output](#input-dan-output)
- [Bentuk top-level](#bentuk-top-level)
- [Slide dan slot](#slide-dan-slot)
- [Bentuk payload khusus](#bentuk-payload-khusus)
- [Teks dan math](#teks-dan-math)
- [Path dan aset](#path-dan-aset)
- [Invariant](#invariant)
- [Contoh minimal](#contoh-minimal)
- [Acceptance](#acceptance)

## Input dan output

- Input: satu berkas `.yaml`, UTF-8, dan dibaca dengan `ruamel.yaml` safe mode.
- Output: `DeckIR` immutable dari `validate_deck`, bukan mapping YAML mentah.
- Tidak ada include, partial, atau file slide terpisah.
- Error domain memakai kode `DECK-SCHEMA`, `DECK-UNKNOWN-KEY`, `DECK-YAML`, atau
  `DECK-INPUT` dan menyertakan path field.
- Loader menolak key duplikat, tag/perangkat YAML yang tidak aman, alias
  melingkar, kedalaman lebih dari 20, dan berkas lebih dari 1 MiB.

## Bentuk top-level

Top level hanya boleh memuat `schema`, `meta`, `theme`, dan `slides`.
`defaults` dan field top-level lain ditolak.

- `schema` wajib `autooffice.deck/v2`.
- `meta` wajib; `title` dan `author` wajib teks tidak kosong. Field opsional:
  `subtitle`, `organization`, `date`, `language`, dan `description`.
- `theme` wajib dan hanya boleh memuat `name`; nilainya `indigo` atau `hitam`.
  Tidak ada default theme di schema.
- `slides` wajib berisi minimal satu slide; urutan array adalah urutan
  presentasi.

`meta` tidak memuat token, path output, ID Google, atau state build. `language`
tidak dinormalisasi atau divalidasi sebagai kode bahasa; copy checker memakai
bahasa Inggris bila nilai diawali `en`, selain itu Indonesia.

## Slide dan slot

Setiap slide adalah mapping dengan field `id`, `layout`, dan `note` opsional,
ditambah nama area layout. Field `blocks`, `rows`, `areas`, `span`, `defaults`,
dan `id` block tidak ada di v2.

- `id` wajib cocok `^s[0-9]{2,}$` dan unik.
- `layout` wajib salah satu dari 20 nama di `LAYOUT_RULES`.
- `note` opsional, berupa teks tidak kosong atau `false`. Teks menjadi speaker
  notes PowerPoint. Hanya `false` atau field yang dihilangkan yang berarti
  tanpa notes; `null` dan string kosong (`""`) ditolak, demikian juga tipe
  lain.
- `notes` lama masih diterima sebagai alias `note`, tetapi tidak boleh ditulis
  bersamaan.
- Semua layout non-cover wajib punya `kicker`; cover menerima kicker opsional.
- Key selain field slide harus nama area layout. Area asing ditolak.
- Area wajib harus ada. Area opsional boleh dihilangkan. Tidak ada lagi area
  `note` di layout mana pun.
- `toc` wajib punya minimal satu dari `group1`, `group2`, `group3`; tiap
  grup berisi 1 sampai 5 label dan nomor ditampilkan global antargrup.
- `list` wajib punya `items` berisi 1 sampai 7 teks. `note` dan `notes`
  mengikuti aturan speaker notes yang sama dengan layout lain.
- `kpi` wajib punya minimal satu dari `kpi1`, `kpi2`, `kpi3`, `kpi4`.
- `cards-3` wajib punya field `cards` berisi tepat tiga item, `cards-2`
  dan `image-split-cards` tepat dua item. Field `card1` sampai `card3`
  bukan field author; area kartu diisi dari `cards`. `image-split-cards`
  juga wajib punya `image1` dengan `source` dan `alt`.
- `summary` pada `cover` menerima metric tanpa `status`; `kpi1` sampai `kpi4`
  menerima metric dengan `status` opsional.
- Tidak ada field `role`, `type`, `id` block, `span`, atau geometri. Format
  ditentukan area dan template.

`rows` dan `areas` yang dimaksud sebagai data template adalah milik spec v2;
keduanya bukan field `deck.yaml`. Author tetap hanya menulis nama area.

Daftar area dan tipenya tidak diulang di sini. Sumbernya adalah
`LAYOUT_RULES` di schema dan spec v2 (`template/spec.py` serta
`template-spec.yaml`). Keduanya diperiksa konsisten oleh
`tools/quality/check_deck_template.py`.

`grid.columns` pada spec wajib mengikuti token grid theme; jumlah lain ditolak
`DECK-TEMPLATE` sebelum template dibuka.

## Bentuk payload khusus

Sebagian slot menerima mapping, bukan string:

- `point1` sampai `point3` pada `background`: `text` wajib, `heading` opsional.
- `step1` sampai `step4` pada `flow`: `text` wajib, `heading` opsional.
- `q1` sampai `q4` pada `matrix`: `heading` dan `text` wajib.
- `summary` dan `kpi1` sampai `kpi4`: `value` dan `label` wajib; `status`
  opsional hanya pada KPI. Nilai status: `neutral`, `success`, `warning`,
  `danger`.
- `table1`: `columns` dan `rows` wajib; `size` opsional (`s`, `m`, `l`;
  default `m`); `emphasis_column` opsional.
- `chart1`: `kind`, `alt`, `categories`, dan `series` wajib;
  `orientation`, `unit`, dan `legend` opsional. Field `title` chart tidak ada;
  judul slide sudah representatif.
- `image1`: `source` dan `alt` wajib. `source` menerima `.png`, `.jpg`, atau
  `.jpeg`.
- `diagram1`: slot layout `diagram` menerima block `image` dengan `source` dan
  `alt`. `kind: diagram` dan `source` berisi `.puml` ditolak `DECK-SCHEMA`
  dengan arahan memakai `image`.
- `code`: bentuk kanonik `{kind: code, text}`; `text` wajib dan tidak ada
  `language`. Tab pada `text` ditolak `DECK-SCHEMA`; indentasi memakai spasi.
- `quote`: `text` wajib; `source` opsional. `source` di sini adalah atribusi
  teks, bukan path aset.
- `cards`: khusus layout `cards-3`, `cards-2`, dan `image-split-cards`.
  `cards-3` menerima tepat tiga item; `cards-2` dan `image-split-cards`
  menerima tepat dua item.
- Field item `cards-3`: `title` dan `body` wajib; `kicker`, `metric`,
  `metric_label`, dan `source` opsional. `cards-3` tidak memiliki shape
  bullets, sehingga kunci `bullets` ditolak sebagai kunci asing.
- Field item `cards-2`: `title` wajib; `kicker`, `body`, `bullets`, `metric`,
  `metric_label`, dan `source` opsional. Minimal salah satu dari `body` atau
  `bullets` wajib ada. `bullets` berisi 1 sampai 6 teks satu baris; newline
  internal ditolak.
- Field item `image-split-cards`: hanya `kicker`, `title`, `body`, dan
  `bullets`. `title` wajib dan kartu wajib memuat tepat satu dari `body` atau
  `bullets`, karena keduanya berbagi satu area. `metric`, `metric_label`, dan
  `source` bukan field layout ini dan ditolak `DECK-UNKNOWN-KEY`. `bullets`
  berisi 1 sampai 6 teks satu baris.
- `cards-2` memakai shape terpisah untuk body dan bullets, sehingga keduanya
  boleh ada dan body dirender lebih dulu. Pada `image-split-cards` kombinasi
  body dan bullets ditolak `DECK-SCHEMA` di
  `slides[N].cards[i].bullets` dengan pesan area bersama. Kunci asing pada item
  ditolak `DECK-UNKNOWN-KEY` dengan path `slides[N].cards[i].<kunci>`. Field
  `cards` pada layout lain ditolak `DECK-UNKNOWN-KEY`. Semua field kartu adalah
  teks biasa: math tidak diproses, sehingga `$5` dan `$x$` diterima dan
  dirender literal.
- `group1` sampai `group3`: array 1 sampai 5 teks label. Nomor baris dihitung
  binder secara global dari grup pertama yang terisi. Array kosong, lebih dari
  lima item, atau key selain nama grup ditolak.
- `items`: array 1 sampai 7 teks butir pada layout `list`. Nomor 1 sampai 7
  dihitung binder. Array kosong atau lebih dari tujuh item ditolak
  `DECK-SCHEMA`.

`code` dan `quote` adalah tipe block. `cards` bukan block: ia payload layout
kartu yang membentuk dua atau tiga kartu. Area yang menerima block mengikuti
spec layout; tidak ada key area baru di luar spec.

**Pemilihan kind.** Aturan deterministik untuk area multi-kind ada di
[kontrak block](block-spec.md#pemilihan-kind); dokumen ini tidak mengulang
urutannya. Ringkasnya: `kind` eksplisit menang, `source` memilih `quote`, lalu
`text` bila area menerimanya. `language` bukan diskriminator dan bukan field
code.

## Teks dan math

- Semua teks wajib string tidak kosong setelah `strip`.
- Teks tidak diurai sebagai inline Markdown oleh engine v2.
- `$...$` dan `$$...$$` adalah sintaks math. Dolar literal memakai `\$`.
- Math diproses pada teks, bullet, metric, `point`/`step`, `group1` sampai
  `group3`, dan `items`; tidak pada sel tabel, field chart, `note`, transkrip,
  `code`, `quote`, atau field `cards`.
- Pada `code`, `quote`, dan seluruh field kartu `cards`, teks disimpan
  literal: `$...$` tidak diproses dan tidak perlu di-escape. `Harga $5` tetap
  `Harga $5`; menulis `\$` akan menyimpan backslash secara literal.
- Dolar yang tidak berpasangan ditolak dengan `DECK-SCHEMA` pada field yang
  memproses math.
- Gambar wajib `alt` non-kosong.

## Path dan aset

- `source` gambar menerima pemisah `\` maupun `/`; keduanya dinormalisasi ke
  `/`. Path absolut, UNC, drive letter, URL, dan segmen `..` ditolak.
- Spasi dan karakter kontrol di tepi path di-strip lebih dulu; karakter
  kontrol (kategori Unicode `Cc`) di dalam path ditolak `DECK-SCHEMA`.
- Gambar hanya `.png`, `.jpg`, atau `.jpeg`.
- Schema memvalidasi bentuk path. Keberadaan dan isi gambar diperiksa saat
  `check`, `build`, dan `--dry-run`; aset yang hilang, keluar dari direktori
  deck, atau bukan PNG/JPEG valid ditolak `DECK-INPUT` yang menyebut slide,
  slot, dan path.
- WebP, SVG, dan GIF ditolak.

## Invariant

- Satu berkas YAML per deck; tidak ada sumber kedua.
- YAML author tidak mendefinisikan warna, font, ukuran, margin, padding,
  koordinat, atau layout custom. Larangan koordinat berlaku pada `deck.yaml`,
  bukan template-spec: spec template boleh memakai `rows`/`areas` grid atau
  `frame: true` dengan `x`/`y`/`width`/`height`.
- Semua ID slide unik dan urutannya deterministik.
- Field asing ditolak; tidak ada `extra` atau `metadata` bebas.
- Slot wajib dan grup min-one yang diturunkan dari spec divalidasi sebelum
  render.
- Delapan tipe block author; daftar dan aturannya ada di
  [kontrak block](block-spec.md). `kind: diagram` ditolak `DECK-SCHEMA`.
- Chart `bar`/`line` menerima 1 sampai 4 seri; batas `donut` ada di
  [kontrak chart](chart-contract.md).
- Tabel maksimum 12 kolom dan 30 baris data; setiap baris harus selebar
  `columns`; `size` hanya `s`, `m`, atau `l`. Varian teks tabel adalah `s`
  11 pt, `m` 13 pt (default), dan `l` 15 pt.
- Semua angka chart finite; panjang `values` sama dengan `categories`.
- Semua overflow tabel, code, quote, title/body/bullets kartu, TOC, dan list
  menghasilkan `DECK-FIT`, bukan warning yang tetap menulis output.
- `DeckIR` tidak memuat path output, state Google, atau objek remote.

## Contoh minimal

```yaml
schema: autooffice.deck/v2

meta:
  title: "Kontrak Deck"
  author: "Tim AutoOffice"
  language: "id-ID"

theme:
  name: indigo

slides:
  - id: s01
    layout: content
    kicker: "KONTEKS"
    note: |
      Catatan pembicara untuk slide pertama.
    title: "Satu skema untuk semua target"
    points:
      - "Satu berkas YAML per deck."
      - "Isi ditulis pada slot layout."
```

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Schema salah, field top-level asing, dan `defaults` ditolak. | `tests/deck/test_schema.py` |
| ID slide duplikat atau pola salah ditolak. | `tests/deck/test_schema.py` |
| Layout asing dan slot asing ditolak. | `tests/deck/test_schema.py` |
| Slot wajib hilang dan grup min-one dari spec kosong ditolak. | `tests/deck/test_schema.py` |
| Payload multi-kind memilih kind secara deterministik; area tanpa `text` mewajibkan `kind`. | `tests/deck/test_schema.py` |
| Batas chart dan panjang nilai divalidasi. | `tests/deck/test_schema.py`, `src/autooffice/deck/contracts/chart.py` |
| Batas tabel, bentuk persegi, `size`, dan `emphasis_column` divalidasi. | `tests/deck/test_schema.py` |
| Code dan quote memvalidasi field wajib serta field asing; `language` dan tab hanya ditolak pada code. | `tests/deck/test_schema.py` |
| Quote menyimpan `$...$` sebagai teks literal. | `tests/deck/test_schema.py` |
| `cards-3` menerima tepat tiga kartu; `cards-2` dan `image-split-cards` tepat dua kartu; item wajib `title` dan minimal satu dari `body`/`bullets`; `image-split-cards` hanya menerima salah satu dari body/bullets dan menolak metric/metric_label/source; bullets maksimal enam; kunci asing dan `cards` pada layout lain ditolak. | `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py` |
| Field kartu adalah teks literal; `$5` dan `$x$` diterima tanpa math. | `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py` |
| Semua overflow tabel, code, quote, title/body/bullets kartu, TOC, dan list menghasilkan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py`, `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py`, `tests/deck/test_toc_list_layout.py` |
| TOC 1..5 label per grup dan list 1..7 butir membentuk baris bernomor global. | `tests/deck/test_toc_list_layout.py` |
| Batas TOC/list dan kunci asing area ditolak dengan kode/path tetap. | `src/autooffice/deck/contracts/schema.py`, `tests/tools/test_check_contracts.py` |
| `grid.columns` spec tidak sama dengan token theme ditolak `DECK-TEMPLATE`. | `tests/deck/test_template_contract.py` |
| Path absolut, URL, `..`, dan ekstensi salah ditolak. | `tests/deck/test_schema.py` |
| Math tidak berpasangan ditolak; teks tetap literal. | `tests/deck/test_schema.py`, `tests/deck/test_math.py` |
