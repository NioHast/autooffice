# Panduan Deck v2

Status: draf oracle engine deck v2, belum kontrak aktif. Angka dari [tokens.yaml](../../src/autooffice/design/data/tokens.yaml) dan [themes.yaml](../../src/autooffice/design/data/themes.yaml); aturan isi merujuk
[block-spec.md](../contracts/block-spec.md), [layout-spec.md](../contracts/layout-spec.md), [chart-contract.md](../contracts/chart-contract.md), dan [google-state.md](../contracts/google-state.md).

Penegak `(rencana)` belum ada di repo; keputusan tanpa sumber ada di [Keputusan yang menunggu review](#keputusan-yang-menunggu-review). Setiap aturan "wajib" atau "ditolak" memiliki penegak di [bagian 14](#14-aturan-yang-ditegakkan-vs-anjuran); aturan yang tidak tercantum di sana adalah anjuran.

## Daftar Isi

- [1. Ruang lingkup dan non-goals v1](#1-ruang-lingkup-dan-non-goals-v1)
- [2. Kanvas dan grid](#2-kanvas-dan-grid)
- [3. Tipografi](#3-tipografi)
- [4. Layout](#4-layout)
- [5. Placeholder](#5-placeholder)
- [6. Block dan aturan isi](#6-block-dan-aturan-isi)
- [7. Chart](#7-chart)
- [8. Math](#8-math)
- [9. Diagram](#9-diagram)
- [10. Aksesibilitas](#10-aksesibilitas)
- [11. Overflow](#11-overflow)
- [12. Copy dan transcript](#12-copy-dan-transcript)
- [13. Tema](#13-tema)
- [14. Aturan yang ditegakkan vs anjuran](#14-aturan-yang-ditegakkan-vs-anjuran)
- [Keputusan yang menunggu review](#keputusan-yang-menunggu-review)

## 1. Ruang lingkup dan non-goals v1

- Satu deck adalah satu `deck.yaml` schema v2; tanpa include, partial, atau slide terpisah. Aset, diagram, dan transkrip ada di folder yang sama. Kunci top-level hanya `schema` (`autooffice.deck/v2`), `meta`, `theme`, dan `slides`; field block dan chart hanya yang tercantum di [bagian 6](#6-block-dan-aturan-isi) dan [bagian 7](#7-chart).
- 16 layout: `cover`, `toc`, `content`, `background`, `flow`, `kpi`, `table`, `chart`, `diagram`, `closing`, `prose`, `image-full`, `image-split`, `chart-split`, `comparison`, `matrix`.
- 7 block: `text`, `bullets`, `table`, `chart`, `diagram`, `metric`, `image`; `code`, `quote`, `divider`, `spacer`, `callout` tidak ada.
- Target v1: PPTX native dan Google Slides push satu arah; tanpa pull, diff, apply, atau key sinkronisasi.
- Non-goals: PDF, HTML, DOCX dari YAML, layout `custom`, `rows`, absolute positioning, animasi, transisi, SmartArt, video, audio, merged cell, chart gambar, editor tema, dan dukungan penuh LaTeX di luar subset.
- YAML tanpa warna, font, ukuran, margin, padding, koordinat, atau path absolut; semua nilai visual dari token dan theme.

## 2. Kanvas dan grid

Kanvas 16:9 berasal dari token `grid`; `1 px = 9525 EMU` dan `1 pt = 12700 EMU`.

| Properti | Token | EMU | px |
| --- | --- | ---: | ---: |
| Ukuran slide | `grid.slide_width_emu`, `grid.slide_height_emu` | 12192000 x 6858000 | 1280 x 720 |
| Margin kiri dan kanan | `grid.margin_left_emu`, `grid.margin_right_emu` | 914400 | 96 |
| Margin atas dan bawah | `grid.margin_top_emu`, `grid.margin_bottom_emu` | 609600 | 64 |
| Gutter kolom | `grid.gutter_emu` | 91440 | 9,6 |
| Jarak row | `grid.row_gap_emu` | 182880 | 19,2 |
| Kolom | `grid.columns` | 12 kolom | - |

Area konten 10363200 x 5638800 EMU (1088 x 592 px). Rumus:
`content_width = slide_width - margin_left - margin_right`;
`column_width = (content_width - 11 * gutter) / 12`;
`span_width = span * column_width + (span - 1) * gutter`. Dengan token di atas
`column_width` = 779780 EMU. Posisi horizontal dari urutan block dan `span`;
tanpa offset, `start`, `col_start`, atau `align`. Field `x`, `y`, `left`,
`top`, `width`, `height`, `position`, `z` ditolak `schema-v2` (rencana).

## 3. Tipografi

Family, ukuran, bobot, tracking, dan line-height dari token `typography`.
Family `Arial` tanpa embedding; pengukuran memakai metrik Liberation Sans.

| Role | Token ukuran | pt | Bobot | Tracking |
| --- | --- | ---: | ---: | ---: |
| `display` | `display_pt` | 44 | 800 | -0,01 em |
| `title` pada cover | `cover_title_pt` | 43,5 | 700 | -0,01 em |
| `title` non-cover | `title_pt` | 30 | 700 | -0,01 em |
| `lead` | `lead_pt` | 18 | 600 | -0,01 em |
| `body` | `body_pt` | 16,5 | 400 | -0,01 em |
| Tabel (header dan sel) | `table_pt` | 15 | 700 header, 400 sel | -0,01 em |
| `caption` | `caption_pt` | 12,5 | 400 | -0,01 em |
| `label` | `label_pt` | 14 | 600 | -0,01 em |
| `kicker` | `caption_pt` | 12,5 | 700 | 0,08 em |
| Value metric | `metric_pt` | 42 | 800 | -0,01 em |
| Minimum semua teks | `minimum_pt` | 10 | - | - |

Line-height teks non-code 1,2. Tabel memakai `table_pt` 15 pt untuk header (bold) dan sel data, bukan `body_pt` 16,5 pt; ukuran ini juga dipakai estimator overflow. Ukuran di bawah `minimum_pt` ditolak `layout-v2` (rencana); author tidak menulis `font_size`, `weight`, `color`, `line_height`, atau `tracking`.

Warna role `title` berasal dari `colors.accent` theme untuk semua layout, termasuk `cover` dan `closing`. Teks isi non-title tetap memakai `colors.ink` atau token perannya; judul tidak memakai `colors.ink`. Template yang menyimpang dari aturan ini ditolak test template `tests/tools/test_deck_template.py`.

## 4. Layout

Block di YAML memakai `id` slot tanpa prefix `ph_`; `span` ditentukan layout.
Katalog slot, placeholder, status, dan jumlah block per slot:

| Layout | Slot, placeholder, tipe/role, span, status | Jumlah |
| --- | --- | --- |
| `cover` | `ph_kicker` text/kicker 12 opsional; `ph_title` text/title 12 wajib; `ph_subtitle` text/lead 12 opsional; `ph_author` text/label 6 wajib; `ph_role` text/caption 6 opsional; `ph_summary` metric 4 opsional | 6 slot; 1 per slot |
| `toc` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_group1`, `ph_group2`, `ph_group3` bullets 4 opsional | 5 slot; min 1 dari 3 grup |
| `content` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_points` bullets 12 wajib; `ph_note` text/caption 12 opsional | 4 slot; 1 per slot |
| `background` | `ph_kicker` text/kicker 12 opsional; `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_point1`, `ph_point2`, `ph_point3` text/body 4 wajib | 6 slot; 1 per slot |
| `flow` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_step1`, `ph_step2`, `ph_step3`, `ph_step4` text/body 3 wajib | 6 slot; 1 per slot |
| `kpi` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_kpi1`, `ph_kpi2`, `ph_kpi3`, `ph_kpi4` metric 3 opsional; `ph_note` text/caption 12 opsional | 7 slot; min 1 dari 4 KPI |
| `table` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_table1` table 12 wajib; `ph_note` text/caption 12 opsional | 4 slot; 1 per slot |
| `chart` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_chart1` chart 7 wajib; `ph_legend` bullets 5 opsional untuk semua kind; `ph_note` text/caption 12 opsional | 5 slot; 1 per slot |
| `diagram` | `ph_title` text/title 12 wajib; `ph_subtitle` text/lead 12 opsional; `ph_diagram1` diagram 12 wajib | 3 slot; 1 per slot |
| `closing` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_contact` text/body 12 wajib; `ph_note` text/caption 12 opsional | 4 slot; 1 per slot |
| `prose` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_body` text/body 12 wajib; `ph_note` text/caption 12 opsional | 4 slot; 1 per slot |
| `image-full` | `ph_title` text/title 12 wajib; `ph_image1` image 12 wajib; `ph_subtitle` text/lead 12 opsional; `ph_credit` text/caption 12 opsional | 4 slot; 1 per slot |
| `image-split` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_body` text/body 7 wajib; `ph_image1` image 5 wajib | 4 slot; 1 per slot |
| `chart-split` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_chart1` chart 7 wajib; `ph_text1` text/body 5 wajib; `ph_note` text/caption 12 opsional | 5 slot; 1 per slot |
| `comparison` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_left_heading` text/label 6 wajib; `ph_right_heading` text/label 6 wajib; `ph_left_points` bullets 6 wajib; `ph_right_points` bullets 6 wajib; `ph_note` text/caption 12 opsional | 7 slot; 1 per slot |
| `matrix` | `ph_title` text/title 12 wajib; `ph_lead` text/lead 12 opsional; `ph_q1_heading` sampai `ph_q4_heading` text/label 6 wajib; `ph_q1_text` sampai `ph_q4_text` text/body 6 wajib; `ph_note` text/caption 12 opsional | 11 slot; 1 per slot |

Row mengikuti urutan slot: `cover` `kicker/title/subtitle/author+role/summary`; `toc` `title/lead/group1+group2+group3`; `content` `title/lead/points/note`; `background` `kicker/title/lead/point1+point2+point3`; `flow` `title/lead/step1+step2+step3+step4`; `kpi` `title/lead/kpi1+kpi2+kpi3+kpi4/note`; `table` dan `diagram` satu slot per row; `chart` `title/lead/chart1+legend/note`; `closing` `title/lead/contact/note`; `prose` `title/lead/body/note`; `image-full` `title/image1/subtitle/credit`; `image-split` `title/lead/body+image1`; `chart-split` `title/lead/chart1+text1/note`; `comparison` `title/lead/left_heading+right_heading/left_points+right_points/note`; `matrix` `title/lead/q1_heading+q2_heading/q1_text+q2_text/q3_heading+q4_heading/q3_text+q4_text/note`. Satu blok bullets minimal 1 item; tabel minimal 1 kolom dan 1 baris.

Teks pada layout `cover` dan `closing` rata tengah; layout lain rata kiri. Aturan ini berasal dari `align` tingkat layout di spec template, bukan field YAML author, dan ditegakkan checker template `tests/tools/test_deck_template.py`.

## 5. Placeholder

- Setiap slot punya tepat satu placeholder `ph_<slot>` pola `^ph_[a-z][a-z0-9_]*$`; unik per slide, nama sama boleh muncul di slide lain.
- Duplikat `ph_*`, placeholder asing, dan placeholder tanpa slot ditolak `layout-v2` (rencana) lalu diverifikasi `pptx-verify` (rencana).
- Author memakai ID slot seperti `title`, `points`, atau `chart1`, bukan nama placeholder. Placeholder bukan teks tampil; `chrome_*` dan `notes` tidak boleh bertabrakan dengan `ph_*`.

## 6. Block dan aturan isi

| Block | Wajib | Opsional | Batas |
| --- | --- | --- | --- |
| `text` | `text` | `heading`, `role` | Non-kosong; role `display`, `title`, `lead`, `body`, `caption`, `label`, atau `kicker`. |
| `bullets` | `items` | `ordered` | Minimal 1 item; setiap item satu paragraf inline Markdown. |
| `table` | `columns`, `rows` | `emphasis_column` | Minimal 1 kolom dan 1 baris; maksimum 12 kolom x 30 baris; jumlah sel per baris sama; tanpa merged cell, nested table, rowspan, atau colspan. |
| `chart` | `kind`, `title`, `alt`, `categories`, `series` | `orientation`, `unit` | Batas kind dan seri di [bagian 7](#7-chart). |
| `diagram` | `source`, `alt` | - | Satu `.puml` relatif; `alt` non-kosong. |
| `image` | `source`, `alt` | - | Satu `.png`, `.jpg`, `.jpeg`, atau `.webp` relatif; `alt` non-kosong. |
| `metric` | `label`, `value` | `status` | Non-kosong; status `neutral`, `success`, `warning`, atau `danger`. |

- Inline Markdown hanya `**bold**`, `` `inline code` ``, link `https`, `http`, `mailto`, dan escape `\*`, `\_`, `` \` ``, `\[`, `\]`. Italic, heading, list, gambar, tabel Markdown, HTML, em dash, dan en dash ditolak `schema-v2` (rencana). `caption` dan field slide `source` tidak ada; keterangan media ditulis sebagai block `text` role `caption`.
- Tabel wajib native di PPTX/Slides dengan header baris pertama dan tanpa merged cell. Header dan sel data memakai `typography.table_pt` 15 pt; header bold dari bobot tipografi. `emphasis_column` opsional dan menyorot tepat satu kolom; warna serta bobotnya berasal dari token aksen dan bobot tipografi, bukan dari YAML. Chart wajib native di PPTX dan linked Sheets chart di Slides; chart tidak boleh gambar. Block tanpa geometri, style inline, atau teks ciptaan renderer.

## 7. Chart

| Kind | Seri | Kategori | Orientation | Label nilai |
| --- | --- | --- | --- | --- |
| `bar` | 1 sampai 4 | minimal 2 | `vertical` atau `horizontal` | Di luar ujung batang, warna `chart.axis`. |
| `line` | 1 sampai 4 | minimal 2 | tidak ada | Hanya titik terakhir tiap seri, bergantian atas dan bawah. |
| `donut` | tepat 1 | 2 sampai 4 | tidak ada | Di dalam slice, warna `accent_ink`, tanpa `c:dLblPos`. |

- Semua kind: `values` sama panjang dengan `categories`; nilai finite; `title` dan `alt` wajib; maksimal 4 slot warna; lima seri atau lima kategori donut ditolak, bukan dipotong.
- `unit` pada `bar` dan `line` menjadi judul sumbu nilai; `donut` tidak memakai axis.
- `ph_legend` tersedia untuk semua kind (`bar`, `line`, dan `donut`) dengan span 5; `ph_note` tetap caption, bukan legend. Batas seri dan kategori tidak berubah: `bar`/`line` 1 sampai 4 seri dengan minimal 2 kategori; `donut` tepat 1 seri dengan 2 sampai 4 kategori.
- Warna dari `chartSeries`: `indigo` `#4F46E5`, `#0F766E`, `#B45309`, `#BE123C`; `hitam` `#111827`, `#374151`, `#4B5563`, `#6B7280`. Warna tidak boleh ditulis di YAML. Legend donut selalu tampil; legend `bar`/`line` tampil bila seri lebih dari satu. Gridline, axis, legend, dan title memakai token `chart`; title native dan alt di `descr`.
- Satu workbook per deck, satu tab per chart, satu chart object per tab. Baris 1 header; kolom A kategori; kolom B dan seterusnya seri. Tanpa formula atau data dua arah; chart object tidak menutupi data.
- Slides memakai `createSheetsChart` `linkingMode: LINKED`; posisi dan ukuran dari placeholder. Preflight memeriksa semua placeholder sebelum satu pun dihapus; rerun tidak membuat linked chart duplikat.

## 8. Math

- Math adalah isi `text`, bukan block. Sintaks `$...$` untuk inline dan
  `$$...$$` untuk display di dalam teks YAML; tanda dolar literal di-escape,
  misalnya `\$`. LaTeX mentah tidak tampil sebagai teks biasa, kecuali sebagai
  teks alternatif saat render PNG gagal.
- Subset yang dijamin: pecahan, pangkat dan subscript, akar, sigma dan
  integral, huruf Yunani, operator dasar, delimiter, dan aksen. Konstruksi di
  luar subset, misalnya `align`, `cases`, matriks kompleks, atau `\text`,
  menghasilkan warning `math-v2` (rencana), bukan kegagalan build.
- PPTX: LaTeX dikonversi ke OMML lewat Pandoc sebagai subprocess. Verifikasi
  output wajib menemukan `a14:m` atau `m:oMath`; math tetap dapat disunting di
  PowerPoint.
- Slides: LaTeX dirender menjadi PNG lewat matplotlib mathtext pada resolusi
  2x. Bila render PNG gagal, build memberi warning dan memakai teks alternatif
  berupa LaTeX mentah yang dinormalisasi, bukan menggagalkan build.
- Alt text gambar math wajib, misalnya `Persamaan: <ringkas>`. Alt bukan judul
  slide, bukan nama placeholder, dan bukan pengulangan judul.
- Tidak ada browser, MathJax, jaringan, atau layanan eksternal saat check atau
  render.

## 9. Diagram

- Satu block `diagram` menunjuk tepat satu `.puml` relatif; PlantUML tidak
  ditulis inline. Render PNG memakai PlantUML 1.2026.10 atau lebih baru dengan
  Java 21, tanpa Node.js, Chromium, atau Graphviz eksternal.
- `alt` wajib non-kosong dan bukan nama placeholder. Diagram di Slides tetap
  gambar, bukan node native.
- Path absolut, `..`, URL remote, `!include`, dan akses berkas ditolak. Batas:
  sumber 1.000.000 byte, PNG 32 MiB, render 180 detik. Render gagal tidak
  menghasilkan diagram kosong atau fallback shape; engine deck v2 memakai
  `AUTOOFFICE_PLANTUML` dan `AUTOOFFICE_JAVA` tanpa fallback `PATH` dan gagal
  dengan `DECK-INPUT`, `DECK-TOOL`, atau `DECK-RENDER` sesuai
  [plantuml.md](../contracts/plantuml.md).

## 10. Aksesibilitas

- `chart.alt`, `diagram.alt`, dan `image.alt` wajib non-kosong, menjelaskan
  isi, bukan mengulang judul atau menulis nama placeholder.
- Tabel memakai baris pertama sebagai header. Kontras teks normal minimal
  4,5:1 dan teks besar minimal 3:1; status tidak boleh menjadi satu-satunya
  pembeda, selalu ada label tertulis.
- `notes` opsional, bukan pengganti alt dan bukan transkrip. Gambar math di
  Slides wajib punya alt dari LaTeX sumber, misalnya `Persamaan: <ringkas>`.

## 11. Overflow

- Overflow adalah peringatan, bukan kegagalan build. `layout-v2` (rencana)
  mencatat slide, block, placeholder, dan perkiraan kelebihan; build tetap
  menghasilkan slide.
- Tanpa autofit, shrink, ellipsis, pemotongan diam-diam, atau perubahan ukuran
  font. Media memakai contain dan mempertahankan rasio aspek.
- Tabel di atas 12 kolom x 30 baris adalah schema error, bukan warning. Tabel
  yang masih di dalam batas tetapi estimasi tingginya melebihi kotak
  menghasilkan warning; `check` tetap exit 0 bila hanya warning. Estimasi
  memakai ukuran tabel `table_pt` 15 pt.
- Peringatan masuk laporan build dan wajib terlihat di ringkasan. Author
  memperbaiki isi atau memecah slide; renderer tidak memperbaikinya.

## 12. Copy dan transcript

- Copy checker berjalan sebelum layout. `error` menghentikan build; `warning`
  dicetak dan build tetap jalan. Tidak ada flag bypass; pengecualian hanya
  `copy.yaml` dengan `allow` dan `reason`.
- Rule `error`: `banned_phrases`, `title_case`, `dash`,
  `negative_parallelism`, `contrast_pattern`. Rule `warning`:
  `sentence_length` (default 25 kata), `forced_triad`, `one_line_closer`,
  `paired_clause_label`.
- Target default `slides`, `notes`, `transcript` aktif. Diagnostic memakai
  locator slide/block, bukan key sinkronisasi.
- `transcripts.md` opsional. Bila ada, setiap slide punya tepat satu bagian
  `## <slide_id>. <judul slide>`; `### Indonesia` wajib, `### English`
  opsional, dan durasi opsional berupa bilangan bulat positif. Transkrip bukan
  `notes`, tidak masuk PPTX notes, dan disalin sebagai `<stem>.transcript.md`.
- Demo deck dimigrasikan ke v2 menjadi 22 slide. `s04` berlayout `section`
  dihapus; slide bergambar memakai `image-full` atau `image-split`;
  `transcripts.md` diperbarui mengikuti slide yang tersisa. Deck metpen
  dimigrasikan 1:1 dengan 15 slide.

## 13. Tema

| Tema | Accent | Cover | Chart series |
| --- | --- | --- | --- |
| `indigo` (default) | `#4F46E5` | `#4F46E5` -> `#4338CA` -> `#312E81` | `#4F46E5`, `#0F766E`, `#B45309`, `#BE123C` |
| `hitam` | `#111827` | `#111827` -> `#0B1220` -> `#000000` | `#111827`, `#374151`, `#4B5563`, `#6B7280` |

- Hanya dua theme produk, keduanya light. `hitam` bukan dark theme: kanvas
  `#FAFAFA` dan teks `#0B0B0F`.
- Satu template per theme. Theme hanya mengganti warna aksen, cover, dan
  chart; tipografi, grid, spacing, radius, dan line-height tidak berubah.
  Tidak ada theme kustom, override warna per slide, atau gradient selain
  cover.
- Template digenerate oleh `tools/deck_template/build.py` dari
  `src/autooffice/deck_next/data/template-spec.yaml`. Hasil
  `template-indigo.pptx` dan `template-hitam.pptx` di-commit; hash keduanya
  diverifikasi `theme-verify` (rencana). Tidak ada editing manual template;
  perubahan desain lewat spec lalu generate ulang.
- `theme-verify` (rencana) menolak theme asing, slot chart selain empat, warna
  chart yang gagal kontras 3:1, dan template yang hash-nya tidak cocok.

## 14. Aturan yang ditegakkan vs anjuran

| Aturan | Penegak |
| --- | --- |
| Schema strict, field asing, tipe block asing, `caption`, `source` ditolak. | `schema-v2` (rencana) |
| ID slide `^s[0-9]{2,}$`, ID block unik, block hanya di slot sah. | `schema-v2` dan `layout-v2` (rencana) |
| Path aset relatif, tanpa absolut/URL; berkas aset wajib ada. | `schema-v2` dan `media-v2` (rencana) |
| Geometri, style inline, `span` author, `rows`, layout `custom` ditolak. | `schema-v2` (rencana) |
| Slot wajib, `min_one_of`, urutan row, batas span per row. | `layout-v2` (rencana) |
| Placeholder `ph_*` unik per slide dan cocok dengan slot. | `layout-v2` dan `pptx-verify` (rencana) |
| Tabel persegi, native, tanpa merged cell; maksimum 12 kolom x 30 baris; `emphasis_column` menyorot satu kolom. | `schema-v2`, `pptx-verify`, `slides-verify` (rencana) |
| Batas chart, `alt`, native di PPTX, linked chart di Slides. | `chart-v2`, `coverage-v2`, `pptx-verify`, `slides-verify` (rencana) |
| `ph_legend` tersedia untuk semua kind span 5; `ph_note` caption. | `layout-v2` dan `chart-v2` (rencana) |
| Diagram hanya `.puml`, `alt` wajib, output PNG. | `media-v2` dan `pptx-verify` (rencana) |
| Gambar hanya `.png`, `.jpg`, `.jpeg`, atau `.webp`, `alt` wajib, contain. | `schema-v2` dan `pptx-verify` |
| Overflow hanya warning, tanpa shrink; tabel melebihi kotak warning dan `check` exit 0 bila hanya warning. | `layout-v2` dan test overflow (rencana) |
| Teks layout `cover` dan `closing` rata tengah; layout lain rata kiri. | checker template (`tests/tools/test_deck_template.py`) |
| Judul `ph_title` memakai warna aksen theme; teks isi tetap `ink`. | checker template (`tests/tools/test_deck_template.py`) |
| Math `$...$` dan `$$...$$`, dolar literal di-escape, subset dijamin, di luar subset warning. | `math-v2` (rencana) |
| Math PPTX OMML dengan `a14:m`/`m:oMath`; Slides PNG matplotlib 2x; gagal PNG warning + teks alternatif; alt wajib. | `math-v2`, `pptx-verify`, `slides-verify`, `coverage-v2` (rencana) |
| Copy error menghentikan build; transcript lengkap bila ada. | `copy` dan `transcript` (checker saat ini) |
| Dua theme; template digenerate dari spec, hash diverifikasi, kontras chart 3:1. | `theme-verify` (rencana) |
| Tanpa key teks, pull, diff, apply, atau sinkronisasi dua arah. | `schema-v2` dan test target (rencana) |

Anjuran tanpa penegak: satu pesan utama per slide, 3 sampai 5 butir untuk
`content`, 1 sampai 3 kelompok untuk `toc`, heading langkah `flow` berupa
nomor, legend donut disertakan, dan caption media sebagai block `text`. Semua
anjuran boleh dilanggar tanpa menggagalkan build dan tidak boleh ditulis
sebagai "wajib" sampai ada checker.

## Keputusan yang menunggu review

1. **Detail format transkrip v2:** rincian final `transcripts.md` di luar
   kerangka heading, bagian bahasa, dan durasi di
   [bagian 12](#12-copy-dan-transcript) belum dikunci.
