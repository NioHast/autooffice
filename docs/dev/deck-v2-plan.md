# Rencana Teknis Deck v2

Status: **selesai untuk implementasi engine**. Dokumen ini bukan lagi rencana
kerja. Isinya merangkum arsitektur final, fase yang benar-benar selesai, dan
batas verifikasi yang masih terbuka. Panduan authoring ada di
[deck-authoring.md](../user/deck-authoring.md); kontrak normatif ada di
[kontrak deck](../contracts/README.md).

Catatan 2026-11-27: [ADR 0025](../decisions/0025-deck-grid-areas.md) mengubah
representasi spec template menjadi grid areas dan menambah block `code` serta
`quote`. Larangan author menulis `rows`/`areas`/`span` tetap berlaku.

## Daftar Isi

- [Hasil akhir](#hasil-akhir)
- [Arsitektur final](#arsitektur-final)
- [Alur build](#alur-build)
- [Fase yang selesai](#fase-yang-selesai)
- [Penyimpangan dari rencana awal](#penyimpangan-dari-rencana-awal)
- [Yang belum terverifikasi](#yang-belum-terverifikasi)
- [Non-goals](#non-goals)

## Hasil akhir

- Satu `deck.yaml` schema `autooffice.deck/v2` adalah sumber konten.
- Ada 16 layout dan sembilan tipe block author: `text`, `bullets`, `table`,
  `chart`, `diagram`, `metric`, `image`, `code`, dan `quote`. Slot `point`,
  `step`, dan kuadran `matrix` adalah bentuk payload khusus, bukan tipe block
  tambahan.
- Template PPTX dihasilkan dari spec dan token; binder mengisi placeholder
  pada template. Tidak ada layout engine runtime, `LayoutPlan`, `rows` author,
  atau `layout: custom`.
- PPTX memakai Aspose.Slides FOSS untuk menulis teks, tabel, chart, gambar,
  diagram, dan notes. Verifier membaca output dengan `python-pptx` dan `lxml`.
- Google Slides adalah push satu arah. Chart native PPTX diganti linked chart
  Sheets; math menjadi PNG. Tidak ada key teks, pull, diff, apply, atau
  sinkronisasi dua arah.
- Demo deck v2 berisi 26 slide dan memakai seluruh 16 layout serta empat
  tampilan chart. Deck v1 sudah dihapus dari working tree; riwayatnya tetap
  tersedia di Git.

## Arsitektur final

| Lapisan | Modul atau data | Tanggung jawab |
| --- | --- | --- |
| Schema | `src/autooffice/deck/config/schema.py`, `config/loader.py` | YAML strict, field slot, batas chart/tabel, path, math, dan `DeckIR`. |
| IR | `src/autooffice/deck/model/ir.py` | `DeckIR`, `SlideIR`, `BlockIR`, `ChartIR`, `SeriesIR`, `TableIR` immutable. |
| Template | `template/spec.py`, `src/autooffice/deck/data/template-spec.yaml`, `template/contract.py` | Spec v2 grid areas, 16 layout, row/weight, area, placeholder `ph_*`, dua theme, dan pemeriksaan template. |
| Desain | `src/autooffice/design/` , `tools/deck_template/build.py` | Token, theme, kontras, generator template, dan hash template. |
| Binder | `src/autooffice/deck/render/binder.py` | Clone layout, isi placeholder, tabel native, chart native, gambar, diagram, notes. |
| Build | `src/autooffice/deck/render/build.py` | Copy checker, transkrip, PlantUML, math OMML, normalisasi paket, manifest. |
| Verifier | `src/autooffice/deck/verify/output.py` | Struktur slide, tabel, chart, picture alt, notes, math, dan part chart/workbook. |
| Slides | `src/autooffice/deck/slides/` | Variant staging, preflight, workbook Sheets, linked chart, state, publish. |

Template adalah sumber geometri. Spec v2 menyimpan row berbobot dan area
bernama; nilai warna, font, margin, gutter, dan radius berasal dari
`tokens.yaml` serta `themes.yaml`. Generator menulis satu slide per layout
dengan shape `ph_<area>`; slot metric memakai `ph_<slot>_value` dan
`ph_<slot>_label`.

Binder tidak menghitung ulang posisi. Ia membuka template, meng-clone slide
layout, mengisi shape yang sudah ada, mengganti placeholder tabel/chart/gambar
dengan objek native pada rect yang sama, lalu menghapus slide template.
Setelah render, `verify_output` memastikan tidak ada placeholder `ph_*` atau
teks contoh yang tersisa.

## Alur build

```text
deck.yaml + copy.yaml + transcripts.md + assets/ + diagrams/
  -> loader dan schema strict
  -> DeckIR
  -> cek kontrak template theme
  -> copy checker dan parser transkrip
  -> Aspose binder: clone layout dan isi slot
  -> PlantUML untuk diagram, Pandoc untuk OMML
  -> normalisasi paket dan verify_output
  -> PPTX + build.json + salinan transkrip
```

Untuk target `slides`, langkahnya berlanjut:

```text
PPTX native
  -> variant: chart native menjadi placeholder, math menjadi PNG
  -> upload/conversi ke Google Slides
  -> preflight semua placeholder
  -> workbook Sheets + linked chart
  -> hapus placeholder
  -> tulis state
```

`check` dan `--dry-run` berhenti sebelum render. Keduanya memvalidasi schema,
kontrak template, copy checker, transkrip, serta keberadaan gambar dan `.puml`;
`build` memakai validasi aset yang sama. Aset yang hilang menjadi
`DECK-INPUT`. Tidak ada PlantUML atau Pandoc yang dijalankan.

## Fase yang selesai

| Fase | Hasil |
| --- | --- |
| 0. Kontrak dan oracle | Spec template, generator dua theme, hash template, kontrak schema/chart/state/template, dan fixture valid/invalid. |
| 1. Schema, loader, IR | Schema v2 strict, 16 layout, sembilan block author, path relatif, math parser, IR immutable, dan pesan error ber-path. |
| 2. Desain dan template | Dua theme light, token, kontras, generator template deterministik, dan checker `deck-template`. |
| 3. Penempatan | Template placeholder menggantikan layout engine runtime; span, row, dan alignment hidup di spec template. |
| 4. Render PPTX | Teks, bullet, metric, tabel native, chart native, gambar, diagram PNG, OMML, alt, notes, dan verifier output. |
| 5. Slides | Variant staging, preflight, workbook/tab/chart Sheets, linked chart, state atomik, dan adapter Google. Diuji dengan fake API. |
| 6. Hardening | Test skema, binder, build, verifier, math, PlantUML, state, publish, docs checker, dan template checker. Google live belum dijalankan. |

## Penyimpangan dari rencana awal

- Rencana awal memakai compiler, cover key, `KeyManifest`, `LayoutPlan`, dan
  layout engine runtime. Implementasi final tidak memakai semuanya. Geometri
  berasal dari template; identitas chart cukup `<slide_id>.<slot>`.
- Rencana awal menyebut `ph_legend` untuk semua kind. Di schema final, legend
  adalah field opsional pada block chart, bukan slot YAML. Binder mengisi
  shape `ph_legend` bila layout chart menyediakannya.
- Rencana awal menyebut overflow teks sebagai warning. Implementasi grid areas
  memeriksa kapasitas tabel, code, dan quote terhadap tinggi area dan gagal
  dengan **DECK-FIT**; teks umum tidak diukur. Tidak ada autofit, shrink, atau
  ellipsis.
- Rencana awal menyebut `check` memeriksa aset. Semantik final juga memeriksa
  keberadaan dan bentuk path aset saat check; render tetap hanya saat build.
- `--dry-run` dan `--keep` didukung untuk deck. Mode sync pull/diff/apply tidak
  didukung; `--sync` ditolak dan target `slides` selalu push.
- Rencana awal menyebut warna chart dari `chartSeries`. Generator template
  mem-patch color scheme theme dari token, tetapi binder tidak menetapkan
  warna per seri dan hasil akhirnya belum diverifikasi visual.
- Rencana awal menyebut 22 slide demo. Demo final berisi 26 slide.

## Yang belum terverifikasi

- **Google Slides live.** Semua test Slides memakai fake client. Upload Drive,
  konversi, linked chart, dan preflight belum dijalankan terhadap akun Google
  nyata di gate ini. Dokumen tidak boleh menyebut Google Slides sudah teruji
  live.
- **Buka PowerPoint manual.** Verifier membuka PPTX dengan `python-pptx` dan
  memeriksa XML, tetapi pemeriksaan mata dan uji repair di PowerPoint bukan
  bagian gate otomatis.
- **Visual raster.** Tidak ada golden visual atau pixel diff. Posisi dan
  ukuran diverifikasi secara struktural, bukan secara visual.
- **Warna chart.** Binder tidak menetapkan warna per seri; color scheme theme
  berasal dari token, tetapi pemetaan warna final belum diverifikasi visual.
- **Overflow teks.** Tidak ada pengukuran teks pada shape umum; tabel, code,
  dan quote diukur terhadap tinggi area dan gagal dengan **DECK-FIT** bila
  melebihi.
- **Font di lingkungan tanpa Arial.** Template memakai Arial tanpa embedding;
  substitusi font di aplikasi lain tidak diuji visual.
- **Path absolut di paket.** `verify_output` tidak memeriksa path absolut di
  seluruh part PPTX. Yang diperiksa adalah struktur slide, placeholder/teks
  contoh, tabel, picture alt, chart, notes, timing/transition, math, serta
  jumlah part chart/workbook.
- **Patch pasca-render.** Build memang melakukan beberapa operasi setelah
  draft: `inject_math`, penyembunyian legend chart, normalisasi paket, lalu
  verifikasi. Tidak ada klaim bahwa output ditulis sekali tanpa patch; yang
  dijaga adalah patch tersebut terbatas dan output akhir diverifikasi.

## Non-goals

- Tidak ada PDF, HTML, atau DOCX dari `deck.yaml`.
- Tidak ada layout `custom`, `rows`/`areas` author, koordinat, atau styling
  inline. `rows` dan `areas` adalah data spec template.
- Tidak ada block `divider`, `spacer`, atau `callout`. `code` dan `quote`
  didukung sebagai block author.
- Tidak ada key teks, `KeyManifest`, pull, diff, apply, atau sinkronisasi dua
  arah.
- Tidak ada animasi, transisi, SmartArt, video, atau audio.
- Tidak ada merged cell, nested table, atau chart gambar.
- Tidak ada theme kustom, warna per slide, atau font di luar theme.
- Tidak ada editing manual template; template hanya hasil generator dari spec.
