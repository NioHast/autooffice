# Kontrak Spesifikasi Block

Kontrak ini membekukan konten yang boleh muncul pada area `deck.yaml` schema
v2. Ada sembilan tipe block author: `text`, `bullets`, `table`, `chart`,
`diagram`, `metric`, `image`, `code`, dan `quote`. Slot `point`, `step`, dan
kuadran `matrix` adalah payload khusus yang dipetakan ke block teks, bukan tipe
block tambahan. Block tidak memiliki geometri, style inline, atau teks yang
diciptakan renderer.

Status: aktif, schema `autooffice.deck/v2`.
Sumber: `BLOCK_KINDS`, `LAYOUT_RULES`, dan validator payload di
[`src/autooffice/deck/config/schema.py`](../../src/autooffice/deck/config/schema.py);
renderer di `src/autooffice/deck/render/binder.py`. Lihat juga
[ADR 0025](../decisions/0025-deck-grid-areas.md).

## Daftar Isi

- [Bentuk data](#bentuk-data)
- [Tipe block author](#tipe-block-author)
- [Payload slot khusus](#payload-slot-khusus)
- [Aturan per tipe](#aturan-per-tipe)
- [Kapasitas](#kapasitas)
- [Statistik dan isi turunan](#statistik-dan-isi-turunan)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Bentuk data

```python
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BlockIR:
    slot: str
    kind: str
    payload: Mapping[str, object]
    chart: ChartIR | None = None
```

`BlockIR.slot` adalah nama area layout, bukan ID block author. `kind` adalah
tipe renderer. Payload dibekukan menjadi mapping immutable. `chart` hanya diisi
untuk block chart.

## Tipe block author

- `text`: field `text` wajib. Dipakai area teks seperti `title`, `lead`,
  `subtitle`, `body`, `note`, `credit`, dan `contact`.
- `bullets`: field `items` wajib, berisi minimal satu string. Tidak ada field
  `ordered`.
- `table`: `columns` dan `rows` wajib; `size` opsional dengan nilai `s`, `m`,
  atau `l` dan default `m`; `emphasis_column` opsional.
- `chart`: `kind`, `title`, `alt`, `categories`, dan `series` wajib;
  `orientation`, `unit`, dan `legend` opsional.
- `diagram`: `source` dan `alt` wajib.
- `metric`: `value` dan `label` wajib; `status` hanya diterima pada slot KPI.
- `image`: `source` dan `alt` wajib.
- `code`: `text` wajib; `language` opsional.
- `quote`: `text` wajib; `source` opsional.

Tidak ada block `divider`, `spacer`, atau `callout`. Field `caption`, `path`,
`fit`, `role`, dan `id` block juga tidak ada. `code` dan `quote` bukan payload
slot khusus; keduanya tipe block yang diterima pada area yang dideklarasikan
spec.

**Pemilihan kind.** Area yang menerima lebih dari satu kind, seperti `body`
yang menerima `text`, `code`, dan `quote`, memakai urutan tetap:

1. `kind` eksplisit menang. Nilainya harus kind yang diterima area; nilai lain
   ditolak `DECK-SCHEMA`.
2. Tanpa `kind`, `language` memilih `code`, lalu `source` memilih `quote`,
   bila area menerima kind pasangannya. Bila tidak, payload ditolak
   `DECK-SCHEMA`.
3. Bila tidak ada diskriminator dan area menerima `text`, payload menjadi
   `text`. String langsung juga menjadi `text` bila area menerima `text`.
4. Area multi-kind yang tidak menerima `text` wajib memakai `kind`; payload
   tanpa `kind` ditolak `DECK-SCHEMA`.

## Payload slot khusus

- `point1` sampai `point3`: mapping `heading` opsional dan `text` wajib.
- `step1` sampai `step4`: mapping `heading` opsional dan `text` wajib.
- `q1` sampai `q4`: mapping `heading` dan `text`, keduanya wajib.
- `summary`: metric `value` dan `label`; `status` tidak diterima.
- `kpi1` sampai `kpi4`: metric `value`, `label`, dan `status` opsional.

Payload ini tidak boleh memuat key lain. Schema menolak key asing dengan
`DECK-UNKNOWN-KEY`.

## Aturan per tipe

- `text`: string tidak kosong. Tidak ada parsing inline Markdown. Math
  `$...$`/`$$...$$` diproses oleh renderer.
- `bullets`: minimal satu item; setiap item string tidak kosong. Item
  dirender sebagai paragraf terpisah pada placeholder bullet.
- `table`: jumlah sel setiap baris sama dengan jumlah kolom; minimal satu
  kolom dan satu baris data; maksimum 12 kolom dan 30 baris data. Header adalah
  `columns`, bukan baris pertama `rows`. Tanpa merged cell, nested table,
  rowspan, atau colspan. `size` memilih tinggi baris dan ukuran teks tabel dari
  token; `s` 13 pt, `m` 15 pt (default), dan `l` 17 pt. Semua varian memakai
  pemeriksaan kapasitas yang sama.
- `chart`: `bar`, `line`, atau `donut`; batas seri dan kategori ada di
  [chart-contract.md](chart-contract.md). Chart native di PPTX dan linked
  chart di Slides, bukan gambar.
- `diagram`: `source` menunjuk satu berkas `.puml` relatif; dirender PlantUML
  menjadi PNG. Diagram tetap gambar di Slides.
- `metric`: `value` dan `label` teks tidak kosong; `status` hanya `neutral`,
  `success`, `warning`, atau `danger`. Status tidak boleh menjadi satu-satunya
  pembeda; label tetap wajib.
- `image`: path relatif `.png`, `.jpg`, `.jpeg`, atau `.webp`; `alt` wajib
  non-kosong. Gambar selalu contain tanpa crop dan tanpa regangan.
- `code`: `text` adalah isi kode dan wajib tidak kosong. `language` opsional
  berupa label bahasa; tidak ada field `filename`, `line_numbers`, atau
  geometry. Indentasi dan baris dipertahankan. Teks code literal: math tidak
  diproses.
- `quote`: `text` wajib tidak kosong. `source` opsional adalah atribusi teks,
  bukan path aset atau catatan sumber slide. Teks quote literal: `$...$` tidak
  diproses dan `Harga $5` tetap `Harga $5`.

## Kapasitas

- Tabel: setiap baris diukur dari teks sel, padding, wrap, dan line height
  token; tinggi baris varian menjadi tinggi minimum. Jumlah seluruh baris,
  termasuk header, harus kurang dari atau sama dengan tinggi area. Varian `s`,
  `m`, dan `l` memakai pemeriksaan yang sama.
- Code: wrap dimatikan. Batas karakter satu baris dihitung dari lebar shape dan
  metrik monospace 0,6 em. Baris yang lebih panjang dari batas, atau total
  tinggi baris yang melebihi area, menghasilkan **DECK-FIT**.
- Quote: wrap diaktifkan. Jumlah baris visual diestimasi dari lebar shape dan
  metrik 0,5 em; baris `source` ikut dihitung. Total tinggi yang melebihi area
  menghasilkan **DECK-FIT**.
- Estimasi code dan quote bersifat konservatif dan deterministik, bukan
  pengukuran font runtime. Hasil build tidak bergantung pada font yang
  terpasang di mesin.
- Bila kapasitas terlampaui, build gagal dengan **DECK-FIT**. Bukan autofit,
  bukan shrink, dan bukan warning yang tetap menulis output.
- Tinggi baris tabel per varian serta ukuran dan line height code/quote berasal
  dari token dan theme, bukan dari YAML author.

## Statistik dan isi turunan

- Tabel memakai `columns` sebagai header native dan `firstRow="1"`.
- `emphasis_column` adalah indeks 1-based; nilainya harus di dalam jumlah
  kolom. Field ini menyorot satu kolom dan diterima di tabel mana pun.
- Chart `legend` adalah daftar teks manual. Bila ada, binder mengisi shape
  `ph_legend` pada layout chart. Legend tidak dihitung otomatis.
- `unit` menjadi judul sumbu nilai untuk `bar` dan `line`; `donut` tidak
  memakai axis.
- `alt` chart, diagram, dan image disimpan sebagai alt/deskripsi pada objek
  native dan diverifikasi terhadap IR.

## Invariant

- Tepat sembilan tipe block author.
- Slot hanya boleh memakai tipe yang ditetapkan layout.
- Pemilihan kind payload deterministik: `kind` eksplisit menang, lalu
  `language`/`source`, lalu `text` bila area menerimanya.
- Block tidak memiliki `x`, `y`, `left`, `top`, `width`, `height`, `z`,
  `position`, `span`, `role`, atau style inline.
- Field wajib tidak boleh kosong atau hanya spasi.
- `image.alt` dan `diagram.alt` wajib non-kosong; `chart.alt` wajib non-kosong.
- `table.size` hanya `s`, `m`, atau `l`; default `m` dengan teks 15 pt.
- Tabel wajib native di PPTX dan Google Slides, bukan gambar atau kumpulan
  shape.
- Chart wajib native di PPTX dan linked Sheets chart di Google Slides.
- Renderer tidak menciptakan teks, label, angka, atau caption untuk block.
- `notes` adalah field slide, bukan block. `source` pada image/diagram adalah
  path media; `source` pada quote adalah atribusi teks.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Tipe block asing dan field lama ditolak. | `tests/deck/test_schema.py` |
| Field wajib hilang atau kosong ditolak per tipe. | `tests/deck/test_schema.py` |
| Field geometri, style, `role`, dan `caption` ditolak. | `tests/deck/test_schema.py` |
| Pemilihan kind payload deterministik dan area tanpa `text` mewajibkan `kind`. | `tests/deck/test_schema.py` |
| `image.alt` kosong dan format SVG ditolak. | `tests/deck/test_schema.py` |
| Tabel tidak persegi, melewati batas, atau `size` tidak sah ditolak. | `tests/deck/test_schema.py` |
| Varian tabel memilih ukuran teks 13/15/17 pt dan tinggi minimum token. | `tests/deck/test_components.py` |
| Chart dengan nilai tidak sama panjang ditolak. | `tests/deck/test_schema.py` |
| Code dan quote memvalidasi field wajib serta field asing. | `tests/deck/test_schema.py` |
| Code menolak baris melebihi kapasitas monospace; quote menolak wrap yang melebihi area. | `tests/deck/test_components.py` |
| Semua overflow tabel, code, dan quote menghasilkan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py` |
| Tabel native dan chart native terdeteksi pada output. | `tests/deck/test_build.py`, `tests/deck/test_chart.py`, `tests/deck/test_verify_output_edges.py` |
