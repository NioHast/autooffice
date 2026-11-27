# Kontrak Skema Deck

Kontrak ini membekukan bentuk `deck.yaml` schema v2 sebagai satu-satunya input
authoring deck. Daftar field dan batas nilai yang mengikat adalah
[`src/autooffice/deck/config/schema.py`](../../src/autooffice/deck/config/schema.py);
daftar area per layout adalah spec v2 (`template/spec.py`, dengan data
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml)).
Dokumen ini menjelaskan invariant, bukan menyalin tabel field yang dapat basi.

Status: aktif, schema `autooffice.deck/v2`.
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

Setiap slide adalah mapping dengan field `id`, `layout`, dan `notes` opsional,
ditambah nama area layout. Field `blocks`, `rows`, `areas`, `span`, `defaults`,
dan `id` block tidak ada di v2.

- `id` wajib cocok `^s[0-9]{2,}$` dan unik.
- `layout` wajib salah satu dari 16 nama di `LAYOUT_RULES`.
- `notes` opsional, teks tidak kosong, boleh multiline.
- Key selain field slide harus nama area layout. Area asing ditolak.
- Area wajib harus ada. Area opsional boleh dihilangkan.
- `toc` wajib punya minimal satu dari `group1`, `group2`, `group3`.
- `kpi` wajib punya minimal satu dari `kpi1`, `kpi2`, `kpi3`, `kpi4`.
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

`grid.columns` pada spec wajib sama dengan token grid theme, yaitu 12. Spec
dengan jumlah kolom lain ditolak `DECK-TEMPLATE` sebelum template dibuka.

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
- `chart1`: `kind`, `title`, `alt`, `categories`, dan `series` wajib;
  `orientation`, `unit`, dan `legend` opsional.
- `image1`: `source` dan `alt` wajib.
- `diagram1`: `source` dan `alt` wajib.
- `code`: bentuk kanonik `{kind: code, text}`; `text` wajib dan tidak ada
  `language`. Tab pada `text` ditolak `DECK-SCHEMA`; indentasi memakai spasi.
- `quote`: `text` wajib; `source` opsional. `source` di sini adalah atribusi
  teks, bukan path aset.

`code` dan `quote` adalah tipe block. Area yang menerimanya mengikuti spec
layout; tidak ada key area baru di luar spec.

**Pemilihan kind.** Area yang menerima lebih dari satu kind, seperti `body`
yang menerima `text`, `code`, dan `quote`, memakai aturan deterministik:

- `kind` eksplisit menang. Nilainya harus salah satu kind yang diterima area;
  nilai di luar daftar ditolak `DECK-SCHEMA`.
- Tanpa `kind`, field `source` memilih `quote` bila area menerima kind
  pasangannya. `language` bukan diskriminator dan bukan field code; payload
  `{text, language}` menjadi text lalu ditolak `DECK-UNKNOWN-KEY` di path
  `slides[0].body.language`.
- Bila tidak ada diskriminator dan area menerima `text`, payload menjadi
  `text`. String langsung juga menjadi `text` bila area menerima `text`.
- Area multi-kind yang menerima `text` tetapi bukan text yang dimaksud wajib
  memakai `kind`; area multi-kind tanpa `text` juga wajib memakai `kind`.
  Payload tanpa `kind` dan tanpa diskriminator ditolak `DECK-SCHEMA` bila text
  tidak diterima. Area dengan satu kind non-teks langsung memakai kind itu.

Area dengan satu kind non-teks langsung memakai kind tersebut tanpa `kind`.

## Teks dan math

- Semua teks wajib string tidak kosong setelah `strip`.
- Teks tidak diurai sebagai inline Markdown oleh engine v2.
- `$...$` dan `$$...$$` adalah sintaks math. Dolar literal memakai `\$`.
- Math diproses pada teks, bullet, metric, dan `point`/`step`; tidak pada sel
  tabel, field chart, `notes`, transkrip, `code`, atau `quote`.
- Pada `code` dan `quote`, teks disimpan literal: `$...$` tidak diproses dan
  tidak perlu di-escape. `Harga $5` tetap `Harga $5`; menulis `\$` akan
  menyimpan backslash secara literal.
- Dolar yang tidak berpasangan ditolak dengan `DECK-SCHEMA` pada field yang
  memproses math.
- Diagram dan gambar wajib `alt` non-kosong.

## Path dan aset

- `source` gambar dan diagram menerima pemisah `\` maupun `/`; keduanya
  dinormalisasi ke `/`. Path absolut, UNC, drive letter, URL, dan segmen `..`
  ditolak.
- Spasi dan karakter kontrol di tepi path di-strip lebih dulu; karakter
  kontrol (kategori Unicode `Cc`) di dalam path ditolak `DECK-SCHEMA`.
- Gambar hanya `.png`, `.jpg`, `.jpeg`, atau `.webp`.
- Diagram hanya `.puml`.
- Schema memvalidasi bentuk path. Keberadaan gambar dan `.puml` diperiksa saat
  `check`, `build`, dan `--dry-run`; aset yang hilang ditolak dengan
  `[ERROR] DECK-INPUT` yang menyebut slide, slot, dan path. Pembacaan/render
  nyata tetap terjadi saat build.
- Gambar WebP dinormalisasi menjadi PNG oleh binder.

## Invariant

- Satu berkas YAML per deck; tidak ada sumber kedua.
- YAML tidak mendefinisikan warna, font, ukuran, margin, padding, koordinat,
  atau layout custom. `rows`/`areas` milik spec template, bukan YAML.
- Semua ID slide unik dan urutannya deterministik.
- Field asing ditolak; tidak ada `extra` atau `metadata` bebas.
- Slot wajib dan grup min-one yang diturunkan dari spec divalidasi sebelum
  render.
- Tepat sembilan tipe block author: `text`, `bullets`, `table`, `chart`,
  `diagram`, `metric`, `image`, `code`, dan `quote`.
- Chart `bar`/`line` menerima 1 sampai 4 seri; `donut` menerima tepat 1 seri
  dan 2 sampai 4 kategori.
- Tabel maksimum 12 kolom dan 30 baris data; setiap baris harus selebar
  `columns`; `size` hanya `s`, `m`, atau `l`. Varian teks tabel adalah `s`
  13 pt, `m` 15 pt (default), dan `l` 17 pt.
- Semua angka chart finite; panjang `values` sama dengan `categories`.
- Semua overflow tabel, code, dan quote menghasilkan `DECK-FIT`, bukan
  warning yang tetap menulis output.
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
    notes: |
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
| Semua overflow tabel, code, dan quote menghasilkan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py` |
| `grid.columns` spec tidak sama dengan token theme ditolak `DECK-TEMPLATE`. | `tests/deck/test_template_contract.py` |
| Path absolut, URL, `..`, dan ekstensi salah ditolak. | `tests/deck/test_schema.py` |
| Math tidak berpasangan ditolak; teks tetap literal. | `tests/deck/test_schema.py`, `tests/deck/test_math.py` |
