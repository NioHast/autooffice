# Demo Deck AutoOffice

Folder ini memuat dua deck dengan peran berbeda:

| Berkas | Schema | Isi | Status |
|---|---|---|---|
| `deck.yaml` | `autooffice.deck/v1` | 24 slide, 20 layout lama, 11 block type | **Arsip**. Dipertahankan untuk perbandingan dan parity. |
| `deck.v2.yaml` | `autooffice.deck/v2` | 26 slide, seluruh 16 layout, tanpa `rows` dan tanpa block custom | **Showcase**. Sumber demo untuk engine v2. |

`deck.yaml` tidak dihapus. Keduanya memakai aset dan diagram yang sama di
folder ini.

## Deck v2

`deck.v2.yaml` adalah demo authoring untuk schema v2. Setiap slide memakai
satu layout dan mengisi slotnya langsung, tanpa `blocks`, `rows`, `span`,
koordinat, warna, atau ukuran font. Tema tetap `indigo`; nilai visual berasal
dari token dan template.

### Peta 26 slide

| Slide | Layout | Varian |
|---|---|---|
| s01 | `cover` | Lengkap: kicker, subtitle, role, summary |
| s02 | `cover` | Minimal: title dan author |
| s03 | `toc` | Tiga grup dan lead |
| s04 | `content` | Lead dan note |
| s05 | `background` | Kicker, lead, tiga poin ber-heading |
| s06 | `flow` | Empat langkah ber-heading |
| s07 | `kpi` | Empat metrik, satu `status: success` |
| s08 | `table` | Dua kolom |
| s09 | `chart` | Bar vertikal |
| s10 | `chart-split` | Bar horizontal dan `text1` |
| s11 | `chart` | Line, 2 seri, 6 kategori, `unit` |
| s12 | `chart` | Donut, 1 seri, 4 kategori, `legend` 4 item |
| s13 | `diagram` | PlantUML `01-flowchart.puml` |
| s14 | `prose` | Lead dan note |
| s15 | `image-full` | Subtitle dan credit |
| s16 | `image-split` | Body dan gambar |
| s17 | `comparison` | Dua panel dan note |
| s18 | `matrix` | Empat kuadran |
| s19 | `content` | Tanpa lead dan tanpa note |
| s20 | `table` | Enam kolom dan `emphasis_column` |
| s21 | `kpi` | Satu metrik `status: success` |
| s22 | `image-full` | Subtitle tanpa credit |
| s23 | `comparison` | Dua panel tanpa note |
| s24 | `prose` | Tanpa lead |
| s25 | `toc` | Satu grup, tanpa lead |
| s26 | `closing` | Lead, contact, dan note |

Seluruh layout muncul minimal satu kali: `cover`, `toc`, `content`,
`background`, `flow`, `kpi`, `table`, `chart`, `diagram`, `closing`, `prose`,
`image-full`, `image-split`, `chart-split`, `comparison`, dan `matrix`.

Setiap slide memiliki `notes`; total 26 catatan.

### Status validasi

Schema v2 di branch ini sudah mengenal 10 dari 16 layout. Enam layout baru
(`prose`, `image-full`, `image-split`, `chart-split`, `comparison`, `matrix`)
sedang dikerjakan di lane engine. Karena itu:

- `deck.v2.yaml` sudah lolos parse YAML dan pemeriksaan struktur manual;
- `deck.v2.yaml` belum bisa dibangun dengan schema v2 di branch ini;
- build penuh dilakukan setelah enam layout dan template baru masuk.

Jangan menambal `src/autooffice/deck_next/config/schema.py` untuk menerima
layout baru di branch demo ini. Perubahan schema adalah milik lane engine.

### Build setelah integrasi

Dari akar repo, setelah schema 16 layout tersedia:

```bash
uv run autooffice check examples/demo-deck/deck.v2.yaml
uv run autooffice build examples/demo-deck/deck.v2.yaml --target pptx
```

Output ditulis ke `examples/demo-deck/out/`. Target `slides` memerlukan
dependency Google dan state OAuth; lihat
[docs/user/google-oauth.md](../../docs/user/google-oauth.md).

### Varian yang ditampilkan

- Cover minimal dan cover lengkap.
- Toc satu grup dan toc tiga grup.
- KPI satu metrik dan KPI empat metrik; `status: success` muncul di dua slide.
- Content dengan lead dan note, serta content tanpa keduanya.
- Tabel dua kolom dan tabel enam kolom dengan `emphasis_column`.
- Chart bar vertikal, bar horizontal, line, dan donut; varian horizontal
  memakai `chart-split` dengan teks pendamping, donut memakai `legend` empat
  item.
- Image-full dengan credit dan tanpa credit, serta image-split.
- Comparison dengan note dan tanpa note.
- Matrix empat kuadran.
- Prose dengan lead dan tanpa lead.

## Deck v1 (arsip)

`deck.yaml` adalah deck lama yang menjadi bukti penerimaan engine v1. Isinya
24 slide dengan 20 layout (`section`, `code`, `quote`, `image-grid`, dan
`custom` termasuk di dalamnya), 11 block type, chart native, tabel, gambar,
diagram PlantUML, kutipan, divider, dan spacer.

Deck v1 memakai `theme.name: indigo` dan juga dibangun dengan `--theme
hitam`. Tidak ada token, warna, atau font yang ditulis di YAML.

### Cakupan v1

| Layout | Slide |
|---|---|
| `cover` | s01 |
| `toc` | s02 |
| `content` | s03, s23 |
| `section` | s04 |
| `kpi` | s05 |
| `bars` | s06 |
| `line` | s07 |
| `donut` | s08 |
| `table` | s09 |
| `comparison` | s10 |
| `matrix` | s11 |
| `background` | s12 |
| `flow` | s13 |
| `code` | s14 |
| `diagram` | s15, s21 |
| `image-split` | s16, s22 |
| `image-full` | s17 |
| `image-grid` | s18 |
| `custom` | s19, s20 |
| `closing` | s24 |

Build v1 memakai engine lama:

```bash
uv run autooffice check examples/demo-deck/deck.yaml
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --dry-run
uv run autooffice build examples/demo-deck/deck.yaml --target pptx
```

Berkas pendamping v1:

- `copy.yaml` memakai default copy checker.
- `transcripts.md` memetakan 24 slide v1 dengan heading `## sNN. Judul`.
- `assets/` dan `diagrams/` dipakai bersama oleh v1 dan v2.

## Aset

| Berkas | Subjek | Sumber |
|---|---|---|
| `assets/workspace.jpg` | Meja kerja dengan laptop dan kopi | Unsplash via Lorem Picsum, id 0 |
| `assets/nature.jpg` | Danau dan hutan hijau | Unsplash via Lorem Picsum, id 10 |
| `assets/city.jpg` | Rumah putih di lereng bukit | Unsplash via Lorem Picsum, id 49 |
| `assets/architecture.jpg` | Istana di atas lembah hutan | Unsplash via Lorem Picsum, id 1040 |

| Diagram | Slide v1 | Slide v2 |
|---|---|---|
| `diagrams/01-flowchart.puml` | s15 | s13 |
| `diagrams/05-sequence.puml` | s21 | belum dipakai |

PlantUML tidak ditulis inline di YAML. Setiap diagram hanya menunjuk berkas
`.puml` dan menyertakan alt text.

## Catatan

- Deck v2 tidak memakai `section`, `code`, `quote`, `image-grid`, atau
  `custom`; layout tersebut berada di luar katalog 16 layout.
- Diagram sequence v1 belum masuk deck v2. Berkasnya tetap tersedia untuk
  fixture engine.
- Tidak ada target `pdf` atau `all`. PDF diekspor manual dari PowerPoint;
  lihat [docs/user/pdf-export.md](../../docs/user/pdf-export.md).
