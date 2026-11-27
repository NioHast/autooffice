# Demo Deck AutoOffice

`deck.yaml` adalah satu-satunya contoh deck yang didukung. Berkas ini memakai
schema `autooffice.deck/v2`, berisi 26 slide, dan menampilkan seluruh 16 layout
serta empat tampilan chart. Deck v1 sudah dihapus; riwayatnya tersedia di Git.

```bash
uv run autooffice check examples/demo-deck/deck.yaml
uv run autooffice build examples/demo-deck/deck.yaml --target pptx
uv run autooffice build examples/demo-deck/deck.yaml --target slides
```

Output PPTX dan manifest ditulis ke `examples/demo-deck/out/`. Target `slides`
memerlukan extra Google dan kredensial OAuth; lihat
[docs/user/google-oauth.md](../../docs/user/google-oauth.md). Google live belum
diverifikasi di gate repo; test Slides memakai fake client.

## Isi

Setiap slide memakai satu layout dan mengisi slotnya langsung, tanpa `blocks`,
`rows`, `span`, koordinat, warna, atau ukuran font. Tema tetap `indigo`; nilai
visual berasal dari token dan template.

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
| s13 | `diagram` | Gambar `figures/out/01-flowchart.png` |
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

Setiap slide memiliki `notes`; total 26 catatan. `transcripts.md` juga memuat 26
bagian dengan ID yang sama.

## Varian yang ditampilkan

- Cover minimal dan cover lengkap.
- Toc satu grup dan toc tiga grup.
- KPI satu metrik dan KPI empat metrik; `status: success` muncul di dua slide.
- Content dengan lead dan note, serta content tanpa keduanya.
- Tabel dua kolom dan tabel enam kolom dengan `emphasis_column`.
- Empat tampilan chart: bar vertikal, bar horizontal, line, dan donut. Bar
  horizontal memakai `chart-split` dengan teks pendamping; donut memakai
  `legend` empat item.
- Image-full dengan credit dan tanpa credit, serta image-split.
- Comparison dengan note dan tanpa note.
- Matrix empat kuadran.
- Prose dengan lead dan tanpa lead.

## Aset

| Berkas | Subjek | Sumber |
|---|---|---|
| `assets/workspace.jpg` | Meja kerja dengan laptop dan kopi | Unsplash via Lorem Picsum, id 0 |
| `assets/nature.jpg` | Danau dan hutan hijau | Unsplash via Lorem Picsum, id 10 |
| `assets/architecture.jpg` | Istana di atas lembah hutan | Unsplash via Lorem Picsum, id 1040 |

| Gambar | Sumber | Slide |
|---|---|---|
| `figures/out/01-flowchart.png` | `figures/src/01-flowchart.puml` | s13 |

PlantUML tidak ditulis inline di YAML. Sumber diagram berada di `figures/src/`
dan dirender menjadi PNG di `figures/out/` oleh `tools/figures/build.py`
sebelum build. Deck hanya menunjuk PNG dan menyertakan alt text.

## Catatan

- Deck ini tidak memakai `section`, `code`, `quote`, `image-grid`, atau
  `custom`; layout tersebut berada di luar katalog 16 layout.
- Tidak ada target `pdf` atau `all`. PDF diekspor manual dari PowerPoint;
  lihat [docs/user/pdf-export.md](../../docs/user/pdf-export.md).
