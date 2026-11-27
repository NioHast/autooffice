# Pipeline Deck

Halaman ini menjelaskan perjalanan satu `deck.yaml` schema v2 sampai PPTX
atau Google Slides. PDF diekspor manual dari PowerPoint setelah review. Kontrak
normatifnya ada di [Deck IR](../contracts/deck-ir.md),
[skema deck](../contracts/deck-schema.md),
[layout](../contracts/layout-spec.md),
[renderer PPTX](../contracts/pptx-renderer.md), dan
[state Google](../contracts/google-state.md). Panduan menulis YAML ada di
[deck-authoring.md](../user/deck-authoring.md).

## Daftar Isi

- [Diagram](#diagram)
- [Tahap](#tahap)
- [DeckIR](#deckir)
- [Template dan binder](#template-dan-binder)
- [Copy dan transkrip](#copy-dan-transkrip)
- [Math dan diagram](#math-dan-diagram)
- [Slides](#slides)
- [Invariant](#invariant)
- [Modul](#modul)
- [Yang tidak dilakukan pipeline](#yang-tidak-dilakukan-pipeline)

## Diagram

```text
deck.yaml   copy.yaml   transcripts.md   assets/   diagrams/
    |           |             |            |          |
    +-----------+-------------+------------+----------+
                    |
                    v
          loader (safe YAML, strict)
                    |
                    v
          schema v2 -> DeckIR
                    |
                    v
          template spec v2 + contract (16 layout, 2 theme)
                    |
                    v
          copy checker
                    |
                    v
          transcript parser
                    |
                    v
          aset (require_deck_assets)
                    |
                    v
          Aspose binder: clone layout, isi slot
                    |
        +-----------+-----------+
        |                       |
        v                       v
  PlantUML -> PNG          Pandoc -> OMML
        |                       |
        +-----------+-----------+
                    |
                    v
          normalisasi paket + verify_output
                    |
          +---------+---------+
          |                   |
          v                   v
   PPTX + build.json      variant Slides
                              |
                              v
                    upload + preflight + Sheets
                              |
                              v
                    linked chart + state
```

## Tahap

| Tahap | Input | Output | Gagal bila |
| --- | --- | --- | --- |
| Loader | `deck.yaml` | mapping YAML | YAML tidak valid, duplikat key, alias melingkar, terlalu dalam, atau lebih dari 1 MiB. |
| Schema | mapping | `DeckIR` | Field asing, tipe salah, slot wajib hilang, batas chart/tabel, atau path tidak aman. |
| Template | `DeckIR`, theme | template tervalidasi | Layout/placeholder tidak cocok, hash template berubah, atau theme asing. |
| Copy | `DeckIR`, `copy.yaml`, transkrip | diagnostic | Ada diagnostic `error`. |
| Binder | `DeckIR`, template, theme | draft PPTX | Placeholder hilang, aset tidak ditemukan, atau render native gagal. |
| Math | draft, `DeckIR` | draft + OMML | Pandoc tidak tersedia atau konversi gagal. |
| Verifier | PPTX, `DeckIR` | output final | Struktur, isi, alt, chart, tabel, notes, atau math tidak cocok. |
| Slides | PPTX, state, client | presentasi + state | Upload, preflight, Sheets, atau linked chart gagal. |

Urutan ini penting: schema, copy, dan transkrip selesai sebelum render; output
diverifikasi sebelum dipindahkan ke path final.

## DeckIR

`DeckIR` adalah objek immutable yang dibaca copy checker, binder, dan
verifier. Isinya `schema`, `meta`, `theme_name`, dan tuple `SlideIR`.
`SlideIR` berisi `slide_id`, `layout`, `order`, block, dan notes. `BlockIR`
berisi nama slot, jenis renderer, payload, dan chart opsional.

Tidak ada compiler teks, `KeyManifest`, binding, atau `LayoutPlan`. Identitas
chart memakai `<slide_id>.<slot>`; identitas ini bukan key teks dan tidak
dipakai untuk pull/diff/apply.

## Template dan binder

Geometri berasal dari template. Spec v2 di `template/spec.py` adalah satu
sumber spec: 16 layout, row berbobot, dan area bernama yang dapat menempati
beberapa baris/kolom. Data spec disertakan sebagai `template-spec.yaml`;
generator menghitung koordinat dari token. Binder membuka template, meng-clone
slide layout, mengisi placeholder `ph_*`, mengganti media dengan objek native,
lalu menghapus slide template.

Binder tidak menciptakan teks, tidak membuat shape area baru, dan tidak
mengukur ulang posisi. Pemeriksaan kapasitas tabel, code, dan quote memakai
tinggi area; bila melebihi, build gagal dengan **DECK-FIT**. Tidak ada autofit
atau shrink teks.

## Copy dan transkrip

Copy checker memakai locator `slide_id`/slot, bukan key. Tiga rule aktif:
`banned_phrases`, `dash`, dan `sentence_length`. Error menghentikan build.
Transkrip opsional diparse per `slide_id`; bila build PPTX berhasil, berkas
disalin ke output.

## Math dan diagram

- Math `$...$`/`$$...$$` diproses pada teks, bullet, metric, dan
  `point`/`step`.
- PPTX: Pandoc menghasilkan OMML; verifier mencari `a14:m`/`m:oMath`.
- Slides: matplotlib menghasilkan PNG; kegagalan menjadi warning dan teks
  polos.
- Diagram `.puml` dirender PlantUML dari environment
  `AUTOOFFICE_PLANTUML`/`AUTOOFFICE_JAVA`, bukan dari `PATH`.
- Diagram tetap gambar di Slides.

## Slides

Target Slides adalah push satu arah. Variant mengganti chart native dengan
placeholder rectangle dan math dengan PNG, lalu upload. Publisher mem-preflight
semua placeholder, menulis workbook/tab/chart Sheets, membuat linked chart,
menghapus placeholder, dan menyimpan state. Tidak ada pull, diff, atau apply.

## Invariant

- Satu berkas YAML per deck; aset dan transkrip adalah pendamping.
- Input yang sama menghasilkan `DeckIR`, warning, dan output yang deterministik.
- `DeckIR` immutable; renderer tidak memutasi IR.
- Layout tidak menciptakan teks, block, atau fallback.
- Tabel dan chart native; chart tidak menjadi gambar.
- Template memakai Arial tanpa embedding font.
- Tidak ada shrink atau pemotongan teks diam-diam; kapasitas tabel, code, dan
  quote yang melebihi area menjadi **DECK-FIT**.
- Semua geometri berasal dari template/spec/token; binder tidak membuat shape
  area baru.
- Tidak ada jaringan atau LLM di `check`; Google hanya untuk target `slides`.

## Modul

| Tanggung jawab | Modul |
| --- | --- |
| Loader dan schema | `autooffice.deck.config.loader`, `autooffice.deck.config.schema` |
| IR | `autooffice.deck.model.ir` |
| Copy checker | `autooffice.deck.copy.checker`, `autooffice.deck.copy.config` |
| Transkrip | `autooffice.deck.transcript` |
| Template | `template/spec.py`, `autooffice.deck.template.contract` |
| Binder | `autooffice.deck.render.binder` |
| Build dan normalisasi | `autooffice.deck.render.build` |
| Verifier | `autooffice.deck.verify.output` |
| Media PlantUML | `autooffice.deck.media.plantuml` |
| Math | `autooffice.deck.math` |
| Slides | `autooffice.deck.slides` |

## Yang tidak dilakukan pipeline

- Tidak ada ekspresi, perhitungan angka, atau style inline di YAML.
- Tidak ada layout fallback.
- Tidak ada pull data chart atau teks dari Slides.
- Tidak ada penulisan teks oleh renderer.
- Tidak ada nama package atau entry point lama di permukaan perintah.
