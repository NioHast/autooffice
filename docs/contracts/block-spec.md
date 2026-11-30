# Kontrak Spesifikasi Block

Kontrak ini membekukan konten yang boleh muncul pada area `deck.yaml` schema
v2. Ada delapan tipe block author: `text`, `bullets`, `table`, `chart`,
`metric`, `image`, `code`, dan `quote`; `diagram` dicabut
[ADR 0027](../decisions/0027-images-only.md). Slot `point`, `step`, dan
kuadran `matrix` adalah payload khusus yang dipetakan ke block teks, bukan tipe
block tambahan. Block tidak memiliki geometri, style inline, atau teks yang
diciptakan renderer.

Status: aktif, schema `autooffice.deck/v2`; `kind: diagram` ditolak
`DECK-SCHEMA` dan diganti `image`.
Sumber: `BLOCK_KINDS`, `LAYOUT_RULES`, dan validator payload di
[`src/autooffice/deck/config/schema.py`](../../src/autooffice/deck/config/schema.py);
renderer di `src/autooffice/deck/render/binder.py` dan estimator kapasitas di
`src/autooffice/deck/render/capacity.py`. Lihat juga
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

- `text`: field `text` wajib. Dipakai area teks seperti `kicker`, `title`,
  `subtitle` (khusus cover), `body`, `credit`, dan `contact`.
- `bullets`: field `items` wajib, berisi minimal satu string. Tidak ada field
  `ordered`.
- `table`: `columns` dan `rows` wajib; `size` opsional dengan nilai `s`, `m`,
  atau `l` dan default `m`; `emphasis_column` opsional. Kolom pertama body
  selalu bold dari token; header memakai teks accent bold dan border bawah.
- `chart`: `kind`, `alt`, `categories`, dan `series` wajib;
  `orientation`, `unit`, dan `legend` opsional. Tidak ada `title` chart.
- `metric`: `value` dan `label` wajib; `status` hanya diterima pada slot KPI.
- `image`: `source` dan `alt` wajib. `source` menerima PNG atau JPEG. Diagram
  memakai `image` dengan berkas hasil `figures/out/`; `kind: diagram` ditolak
  `DECK-SCHEMA` dan `source` `.puml` juga ditolak.
- `code`: bentuk kanonik `{kind: code, text}`; `text` wajib. Tidak ada
  `language`; label bahasa tidak dirender.
- `quote`: `text` wajib; `source` opsional.

Tidak ada block `divider`, `spacer`, atau `callout`. Field `caption`, `path`,
`fit`, `role`, dan `id` block juga tidak ada. `code` dan `quote` bukan payload
slot khusus; keduanya tipe block yang diterima pada area yang dideklarasikan
spec.

**Pemilihan kind.** Area yang menerima lebih dari satu kind, seperti `body`
yang menerima `text`, `code`, dan `quote`, memakai urutan tetap:

1. `kind` eksplisit menang. Nilainya harus kind yang diterima area; nilai lain
   ditolak `DECK-SCHEMA`.
2. Tanpa `kind`, `source` memilih `quote` bila area menerima `quote`. `language`
   bukan diskriminator dan bukan field payload code; payload
   `{text, language}` di area yang menerima `text` diproses sebagai `text`
   lalu ditolak `DECK-UNKNOWN-KEY` di path field `language` (misalnya
   `slides[0].body.language`).
3. Bila tidak ada diskriminator dan area menerima `text`, payload menjadi
   `text`. String langsung juga menjadi `text` bila area menerima `text`.
4. Area multi-kind yang menerima `text` dan kind lain (misalnya `body` untuk
   code) memerlukan `kind` eksplisit bila payload bukan text; tanpa `kind`,
   mapping menjadi `text`. Area multi-kind tanpa `text` wajib memakai `kind`;
   area dengan satu kind non-teks langsung memakai kind itu.

## Payload slot khusus

- `point1` sampai `point3`: mapping `heading` opsional dan `text` wajib.
- `step1` sampai `step4`: mapping `heading` opsional dan `text` wajib.
- `q1` sampai `q4`: mapping `heading` dan `text`, keduanya wajib.
- `summary`: metric `value` dan `label`; `status` tidak diterima.
- `kpi1` sampai `kpi4`: metric `value`, `label`, dan `status` opsional.
- `cards`: khusus layout `cards-3`, `cards-2`, dan `image-split-cards`.
  `cards-3` menerima tepat tiga item; `cards-2` dan `image-split-cards`
  menerima tepat dua item. Setiap item memiliki `title` wajib dan `kicker`
  opsional. `cards-3` mewajibkan `body` dan menolak `bullets`; `cards-2` dan
  `image-split-cards` menerima minimal satu dari `body` atau `bullets`.
  `metric`, `metric_label`, dan `source` opsional hanya pada `cards-3` dan
  `cards-2`; pada `image-split-cards` ketiganya ditolak `DECK-UNKNOWN-KEY`.
  `bullets` berisi 1 sampai 6 teks satu baris, hanya diterima pada `cards-2`
  dan `image-split-cards`, dan dirender sebagai paragraf berbutir; newline
  internal ditolak `DECK-SCHEMA`. Pada `cards-2`, body dan bullets memakai
  shape terpisah sehingga keduanya boleh ada; body tampil lebih dulu. Pada
  `image-split-cards` keduanya berbagi satu area, sehingga kartu wajib memuat
  tepat satu dari body atau bullets dan kombinasi keduanya ditolak
  `DECK-SCHEMA` di `slides[N].cards[i].bullets`. Ini payload komposisi layout,
  bukan tipe block baru; `cards` pada layout lain ditolak `DECK-UNKNOWN-KEY`.
- `group1` sampai `group3`: array 1 sampai 5 teks untuk baris TOC bernomor.
  Nomor dihitung global oleh binder dan bukan bagian payload.
- `items`: array 1 sampai 7 teks untuk layout `list`. Nomor dihitung binder;
  `note` adalah field slide speaker notes dan tidak memengaruhi payload ini.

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
  rowspan, atau colspan. Header memakai 14 pt bold accent dengan border bawah
  accent; kolom pertama body selalu bold. `size` memilih ukuran teks body dari
  token; `s` 11 pt, `m` 13 pt (default), dan `l` 15 pt. Tinggi baris header dan
  body berasal dari token yang sama untuk semua varian. Semua varian memakai
  pemeriksaan kapasitas yang sama.
- `chart`: `bar`, `line`, atau `donut`; batas seri dan kategori ada di
  [chart-contract.md](chart-contract.md). Chart native di PPTX dan linked
  chart di Slides, bukan gambar.
- `diagram`: bukan tipe block author. `kind: diagram` ditolak `DECK-SCHEMA`
  dengan arahan memakai `image`; `source` `.puml` juga ditolak.
- `metric`: `value` dan `label` teks tidak kosong; `status` hanya `neutral`,
  `success`, `warning`, atau `danger`. Status tidak boleh menjadi satu-satunya
  pembeda; label tetap wajib.
- `image`: path relatif `.png`, `.jpg`, atau `.jpeg`; `alt` wajib non-kosong.
  Gambar selalu contain tanpa crop dan tanpa regangan. PNG wajib punya source
  di `figures/src/`. `kind: diagram` dan source `.puml` ditolak `DECK-SCHEMA`.
- `code`: `text` adalah isi kode dan wajib tidak kosong. Tidak ada field
  `language`, `filename`, `line_numbers`, atau geometry. Indentasi dan baris
  dipertahankan; indentasi memakai spasi karena karakter tab ditolak
  `DECK-SCHEMA`. Teks code literal: math tidak diproses dan `$...$` tidak
  perlu di-escape.
- `quote`: `text` wajib tidak kosong. `source` opsional adalah atribusi teks,
  bukan path aset atau catatan sumber slide. Teks quote literal: `$...$` tidak
  diproses, tidak perlu di-escape, dan `Harga $5` tetap `Harga $5`.

## Kapasitas

Kapasitas dihitung binder saat build, bukan saat `check` atau `--dry-run`.
Rumus, batas karakter, aturan wrap, dan varian tabel adalah milik
[kontrak layout](layout-spec.md#kapasitas-dan-deck-fit); dokumen ini tidak
mengulang rumus itu. Yang menjadi aturan block:

- Semua varian tabel memakai pemeriksaan kapasitas yang sama.
- Code memakai wrap mati, indentasi spasi, dan menolak tab.
- Quote memakai wrap aktif dan menghitung baris `source`.
- Body dan bullets kartu memakai metrik font, wrap, dan tinggi shape dari
  token; overflow menghasilkan **DECK-FIT** di `slides[N].cards[i].body` atau
  `slides[N].cards[i].bullets`.
- Baris TOC/list memakai wrap maksimal tiga baris dan tinggi band yang dibagi
  merata; overflow menghasilkan **DECK-FIT** di `slides[N].groupX[i]` atau
  `slides[N].items[i]`.
- Kapasitas yang terlampaui menghasilkan **DECK-FIT**, bukan autofit, shrink,
  atau warning yang tetap menulis output.
- Tinggi baris tabel, padding, border header, serta ukuran dan line height code/quote berasal
  dari token dan theme, bukan YAML author.

## Statistik dan isi turunan

- Tabel memakai `columns` sebagai header native dan `firstRow="1"`.
- `emphasis_column` adalah indeks 1-based; nilainya harus di dalam jumlah
  kolom. Field ini hanya bermakna pada block `table` di area yang memang
  menerima tabel; layout `comparison` tidak menyediakan area tabel, sehingga
  field ini tidak berlaku di sana. Tabel pada layout `table` dan area tabel lain
  memakai aturan yang sama.
- Chart `legend` adalah daftar teks opsional. Bila kosong, binder menghasilkan
  legend dari nama seri (`bar`/`line`) atau nama kategori (`donut`).
- `unit` dirender sebagai teks 10 pt muted di area `unit` di bawah plot; tidak
  ada judul sumbu native.
- `alt` chart dan image disimpan sebagai alt/deskripsi pada objek native dan
  diverifikasi terhadap IR.

## Invariant

- Delapan tipe block author; `kind: diagram` ditolak `DECK-SCHEMA`.
- Slot hanya boleh memakai tipe yang ditetapkan layout.
- Pemilihan kind payload deterministik: `kind` eksplisit menang, lalu `source`
  untuk quote, lalu `text` bila area menerimanya.
- `code` hanya memuat `text`; `language` ditolak sebagai field asing dengan
  `DECK-UNKNOWN-KEY`.
- Karakter tab pada `code` ditolak `DECK-SCHEMA`.
- Block tidak memiliki `x`, `y`, `left`, `top`, `width`, `height`, `z`,
  `position`, `span`, `role`, atau style inline.
- Field wajib tidak boleh kosong atau hanya spasi.
- `image.alt` wajib non-kosong; `chart.alt` wajib non-kosong.
- `table.size` hanya `s`, `m`, atau `l`; default `m` dengan teks 13 pt.
- Tabel wajib native di PPTX dan Google Slides, bukan gambar atau kumpulan
  shape.
- Chart wajib native di PPTX dan linked Sheets chart di Google Slides.
- Renderer tidak menciptakan teks, label, angka, atau caption untuk block.
- `note` adalah field slide untuk speaker notes, bukan block dan bukan shape
  di kanvas. `source` pada image adalah path media; `source` pada quote adalah
  atribusi teks.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Tipe block asing dan field lama ditolak. | `tests/deck/test_schema.py` |
| Field wajib hilang atau kosong ditolak per tipe. | `tests/deck/test_schema.py` |
| Field geometri, style, `role`, dan `caption` ditolak. | `tests/deck/test_schema.py` |
| Pemilihan kind payload deterministik dan area tanpa `text` mewajibkan `kind`. | `tests/deck/test_schema.py` |
| `image.alt` kosong dan format SVG ditolak. | `tests/deck/test_schema.py` |
| Tabel tidak persegi, melewati batas, atau `size` tidak sah ditolak. | `tests/deck/test_schema.py` |
| Varian tabel memilih ukuran teks 11/13/15 pt dan tinggi baris token. | `tests/deck/test_components.py` |
| Chart dengan nilai tidak sama panjang ditolak. | `tests/deck/test_schema.py` |
| Code dan quote memvalidasi field wajib serta field asing; `language` dan tab hanya ditolak pada code. | `tests/deck/test_schema.py` |
| Code menolak baris melebihi kapasitas monospace, termasuk karakter lebar; quote menolak wrap yang melebihi area. | `tests/deck/test_components.py` |
| Tabel menghitung token panjang tanpa spasi dan code/quote menghitung karakter lebar. | `tests/deck/test_components.py` |
| Semua overflow tabel, code, quote, title/body/bullets kartu, TOC, dan list menghasilkan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py`, `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py`, `tests/deck/test_toc_list_layout.py` |
| TOC 1..5 label per grup dan list 1..7 butir membentuk baris bernomor dengan divider. | `tests/deck/test_toc_list_layout.py` |
| Kapasitas code dan quote diuji lewat build serta verifier end-to-end. | `tests/deck/test_build.py` |
| Tabel native dan chart native terdeteksi pada output. | `tests/deck/test_build.py`, `tests/deck/test_chart.py`, `tests/deck/test_verify_output_edges.py` |
