# Kontrak Deck IR

Kontrak ini membekukan model antara loader/schema dan renderer. `load_deck`
memvalidasi YAML lalu mengembalikan `DeckIR`; binder, copy checker, transkrip,
dan verifier menerima objek ini. Tidak ada `KeyManifest`, `LayoutPlan`, atau
binding teks.

Status: aktif, schema `autooffice.deck/v2`. `kind: diagram` ditolak
`DECK-SCHEMA`; diagram menjadi `image`.
Sumber: [`src/autooffice/deck/model/ir.py`](../../src/autooffice/deck/model/ir.py),
`config/schema.py`, dan `config/loader.py`.

## Daftar Isi

- [Bentuk data](#bentuk-data)
- [Invariant](#invariant)
- [Alur pemakaian](#alur-pemakaian)
- [Acceptance](#acceptance)

## Bentuk data

```python
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SeriesIR:
    name: str
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class ChartIR:
    kind: str
    alt: str
    categories: tuple[str, ...]
    series: tuple[SeriesIR, ...]
    unit: str | None = None
    orientation: str | None = None
    legend: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class BlockIR:
    slot: str
    kind: str
    payload: Mapping[str, object]
    chart: ChartIR | None = None


@dataclass(frozen=True, slots=True)
class CardIR:
    title: str
    body: str | None = None
    bullets: tuple[str, ...] = ()
    kicker: str | None = None
    metric: str | None = None
    metric_label: str | None = None
    source: str | None = None


@dataclass(frozen=True, slots=True)
class SlideIR:
    slide_id: str
    layout: str
    order: int
    blocks: tuple[BlockIR, ...]
    # Field YAML `note` (string atau false) dipetakan ke notes speaker.
    notes: str | None = None
    cards: tuple[CardIR, ...] = ()


@dataclass(frozen=True, slots=True)
class DeckIR:
    schema: str
    meta: Mapping[str, str]
    theme_name: str
    slides: tuple[SlideIR, ...]
```

`payload` adalah mapping immutable berisi field spesifik slot. `chart` hanya
diisi untuk block chart. `TableIR` juga tersedia sebagai bentuk tabel native
yang dipakai binder; ukuran tampil disimpan sebagai `size` (`s`, `m`, `l`;
default `m`). `CardIR` menyimpan satu kartu layout kartu beserta body opsional
dan `bullets`; `SlideIR.cards` kosong untuk layout non-kartu.

`SlideIR` tidak memiliki field `source` untuk media atau kutipan. `source` hanya
ada di dalam
`BlockIR.payload` dan maknanya bergantung pada kind: `source` pada `image`
adalah path media relatif; `source` pada `quote` adalah atribusi teks yang ikut
dirender sebagai baris caption. `code`, `text`, `bullets`, `metric`, `table`,
`chart`, dan kind `diagram` yang ditolak tidak memakai `source`.

## Invariant

- `DeckIR` dan turunannya immutable; mapping dan tuple dibekukan saat dibuat.
- `schema` selalu `autooffice.deck/v2`.
- `slides` mempertahankan urutan YAML; `order` adalah indeks 0-based.
- `slide_id` unik dan `layout` sudah divalidasi terhadap katalog layout.
- `BlockIR.slot` adalah nama area layout, bukan ID block author.
- `BlockIR.kind` hanya tipe renderer yang dikenal: text, bullets, metric,
  table, chart, image, code, quote. `kind: diagram` ditolak `DECK-SCHEMA`.
- `SlideIR.cards` berisi kartu hanya pada `cards-3` (tiga), `cards-2` (dua),
  dan `image-split-cards` (dua); layout lain memakai tuple kosong. Setiap
  `CardIR` wajib punya `title` dan minimal satu dari `body`/`bullets`.
- Tidak ada `source` pada level `SlideIR` atau `DeckIR`; `source` payload
  image adalah path media, sedangkan `source` payload quote adalah atribusi
  teks.
- `TableIR.size` hanya `s`, `m`, atau `l`; default `m`.
- `ChartIR` menyimpan data chart tanpa warna, font, atau posisi.
- `DeckIR` tidak memuat path output, ID Google, state build, atau template
  path.
- `DeckIR` tidak memuat objek remote, callable, atau data yang bergantung pada
  waktu dan locale.

## Alur pemakaian

```text
deck.yaml
  -> load_deck
  -> validate_deck
  -> DeckIR
     |-> copy checker
     |-> transcript checker
     |-> math plan
     |-> Aspose binder
     `-> Slides variant/publisher
```

- Loader membaca UTF-8, memeriksa batas ukuran/kedalaman, lalu memanggil
  `validate_deck`.
- Copy checker memakai locator `slide_id` dan slot; tidak ada key datar.
- Binder tidak membaca YAML atau nama theme; ia menerima `DeckIR` dan `Theme`
  yang sudah di-resolve.
- Verifier membandingkan output PPTX dengan IR yang sama.
- Slides publisher memakai chart key `<slide_id>.<slot>` untuk state dan tab,
  bukan untuk sinkronisasi teks.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| IR immutable dan mapping beku. | `tests/deck/test_schema.py`, `src/autooffice/deck/contracts/schema.py` |
| Field lama `keys`, `rows`, dan `span` tidak ada; `source` slide-level juga tidak ada, sedangkan `source` payload hanya untuk image/quote. | `src/autooffice/deck/contracts/schema.py`, `tests/deck/test_schema.py` |
| Loader deterministik untuk YAML yang sama. | `tests/deck/test_schema.py` |
| Chart IR memuat data tanpa warna. | `tests/deck/test_schema.py`, `tests/deck/test_chart.py` |
| Verifier membandingkan output dengan IR. | `tests/deck/test_verify_output_edges.py`, `tests/deck/test_build.py` |
