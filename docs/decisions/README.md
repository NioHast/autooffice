# Indeks Architecture Decision Record

Status: F0 index, version 1
Sumber: `AUTO_OFFICE_PLAN.md` bagian 19.2 dan 13.2.

ADR mencatat keputusan yang mengikat kontrak. ADR yang sudah diterima tidak
diedit diam-diam; perubahan dilakukan dengan ADR baru yang menandai ADR lama
sebagai `superseded`. Perubahan schema, layout, block, atau perilaku renderer
setelah F0 wajib memiliki ADR.

## Daftar ADR

| ADR | Keputusan | Status |
| --- | --- | --- |
| [0001-assumption-closure.md](0001-assumption-closure.md) | Penutupan asumsi A1-A25 untuk kelulusan F0. | diterima; sebagian superseded oleh 0013 |
| [0002-scope-and-package.md](0002-scope-and-package.md) | Satu proyek, satu package Python, satu CLI, dan penghapusan repo lama. | diterima; target superseded oleh 0013 |
| [0003-deck-model-and-keys.md](0003-deck-model-and-keys.md) | Satu YAML per deck, ID stabil, flat key, dan 11 block type. | diterima |
| [0004-layouts-and-rendering.md](0004-layouts-and-rendering.md) | Katalog layout, grid, design token, PPTX native, dan font. | diterima; font/PDF superseded oleh 0013; Mermaid/`mmdc` digantikan 0014 |
| [0005-google-sheets-and-pdf.md](0005-google-sheets-and-pdf.md) | Linked Sheets chart, state Google, preflight table, dan PDF COM. | diterima; PDF/COM superseded oleh 0013 |
| [0006-quality-migration-and-humanizer.md](0006-quality-migration-and-humanizer.md) | Gate lokal, copy checker deterministik, transkrip, dan migrasi. | diterima; COM superseded oleh 0013; coverage 100% diamendemen 0010 |
| [0007-slot-span.md](0007-slot-span.md) | Span per slot preset untuk layout asimetris, terpisah dari span custom. | diterima |
| [0008-min-one-of.md](0008-min-one-of.md) | Grup slot minimal satu untuk alternatif seperti toc group1-3 dan kpi kpi1-4. | diterima |
| [0009-explicit-custom-rows.md](0009-explicit-custom-rows.md) | Rows custom eksplisit di `SlideIR`; compiler mengisi, planner memakai. | diterima |
| [0010-risk-based-coverage.md](0010-risk-based-coverage.md) | Coverage global 90%, modul kritis 100%, adapter 85%; checker dan gate. | diterima; adapter PDF superseded oleh 0013 |
| [0011-f3-cleanup.md](0011-f3-cleanup.md) | Keputusan F3: legacy dihapus setelah parity, satu package tanpa shim, dan rename terpisah; rencana rinci di [arsip](../dev/archive/0011-f3-cleanup-plan.md). | diterima; sebagian superseded oleh 0013 |
| [0012-chart-kind-preset.md](0012-chart-kind-preset.md) | `SlotSpec.chart_kind` mengikat kind chart pada slot preset `bars`, `line`, dan `donut`. | diterima |
| [0013-remove-pdf-arial.md](0013-remove-pdf-arial.md) | Hapus PDF/COM/`pywin32`, field DOCX manual, Arial tanpa embedding, layout Liberation Sans. | diterima |
| [0014-plantuml.md](0014-plantuml.md) | PlantUML 1.2026.10, Java 21, Smetana, PNG, `-secure`, cache, dan sumber `.puml` menggantikan Mermaid. | superseded oleh 0027 |
| [0015-native-heading-numbering.md](0015-native-heading-numbering.md) | Numbering heading native Word: `w:numPr` style + `numbering.xml`, override `numId=0`, caption tetap `SEQ`. Header `STYLEREF` dihapus lewat amandemen. | diterima |
| [0016-visual-system-alignment.md](0016-visual-system-alignment.md) | Satu grid kiri, skala tipografi ber-tier, caption 12,5 pt, tabel proporsional, data label chart, dan `vertical_align` center; klaim code card digantikan ADR 0025 untuk deck v2. | diterima; code card superseded oleh 0025 |
| [0017-remove-caption-and-source.md](0017-remove-caption-and-source.md) | Hapus field block `caption` dan field slide `source` beserta jalur ukur, render, key, dan coverage-nya; `role: caption` pada block teks dipertahankan. | diterima |
| [0018-retire-styles-and-disable-highlighting.md](0018-retire-styles-and-disable-highlighting.md) | Pensiunkan 12 style reference, hapus palet syntax highlighting, pertahankan `Footnote*`, dan perkuat gate parity style. | diterima |
| [0019-reference-docx-as-single-visual-source.md](0019-reference-docx-as-single-visual-source.md) | `reference.docx` sebagai satu-satunya sumber kebenaran visual; edit reference langsung, backup biner pemilik, dan verifikasi minimal. | superseded oleh 0024 (reference dibangun `tools/reference/build.py`) |
| [0020-per-document-settings.md](0020-per-document-settings.md) | Pengaturan per dokumen di front matter `document.md`; kunci yang berlaku mengikuti schema `src/autooffice/docx/config/schema.py`. | superseded oleh 0024 (kunci dokumen digantikan schema clean room) |
| [0021-table-heading-structure.md](0021-table-heading-structure.md) | Heading di dalam tabel bukan struktur dokumen (`numId=0` hanya bila belum ada `numPr`, selalu `outlineLvl=9`); wrapper `w:ins`/`w:sdt`/`w:moveTo`/`w:customXml` transparan dan section break serta `iter_sections` memakai host. | diterima |
| [0022-lane-contracts.md](0022-lane-contracts.md) | Kontrak produk di `docs/contracts/` dan kontrak lane di `docs/dev/lanes/`; perubahan kontrak lane tidak butuh ADR, perubahan kontrak produk tetap butuh. | diterima |
| [0023-caption-prefix-fail-loud.md](0023-caption-prefix-fail-loud.md) | Satu parser prefix caption; tanda baca setelah nomor adalah separator; label Inggris `Table`/`Figure` termasuk bersufiks gagal keras; front matter dan gambar sel tabel dikecualikan. | superseded oleh 0024 (caption judul saja); pengenal prefix read-only dihidupkan 0026 |
| [0024-clean-room-docx-engine.md](0024-clean-room-docx-engine.md) | Engine clean room dengan Pandoc, satu filter JSON Python, dan package pass `lxml`; mencabut ADR 0019 dan 0023; menggantikan kunci dokumen ADR 0020; menegaskan ADR 0013; manifest `out/build.json`; terms tanpa marker. | diterima; sebagian diamandemen 0026 (parser prefix read-only) |
| [0025-deck-grid-areas.md](0025-deck-grid-areas.md) | Spec template v2 memakai grid areas: row berbobot dan area bernama yang dapat menempati beberapa baris/kolom, ditambah block `code`/`quote`, varian tabel, dan kegagalan **DECK-FIT**. | diterima |
| [0026-caption-prefix-verifier.md](0026-caption-prefix-verifier.md) | Parser prefix caption read-only dihidupkan kembali untuk filter dan verifier; label aktif dari config, tanpa penomoran ulang. | diterima; sebagian mengamandemen 0024 |
| [0027-images-only.md](0027-images-only.md) | DOCX/PPTX hanya menerima PNG/JPEG; render PlantUML di engine dihapus, kind `diagram` menjadi `image`, dan figures dirender di luar engine dengan manifest serta figures-check. | diterima; menggantikan 0014 |
| [0028-deck-speaker-notes-and-kicker.md](0028-deck-speaker-notes-and-kicker.md) | Kicker wajib satu baris di semua layout non-cover; `note` menjadi speaker notes dengan `false` sebagai kosong eksplisit; area/surface/token note dihapus; locator copy `notes` dipertahankan dengan alias `note`. | diterima |
| [0029-deck-toc-list.md](0029-deck-toc-list.md) | Katalog 18 layout; TOC tiga kartu dengan nomor global dan divider; layout `list` 1..7 butir dengan speaker notes; batas schema, distribusi baris, dan invariant kontrak ikut diperketat. | diterima |
| [0030-deck-quality.md](0030-deck-quality.md) | `DECK-FLAT` untuk prosa/layout monoton, urutan prosa, dan deck tanpa visual; `diagram` visual; saran hanya layout yang tersedia; cakupan check/build/Slides/dry-run. | diterima |

## Aturan ADR

1. ADR wajib memuat konteks, keputusan, konsekuensi, alternatif, dan status.
2. ADR menyebut keputusan terkunci L01-L25 yang relevan.
3. ADR tidak menggantikan plan; plan tetap sumber keputusan produk.
4. Kontrak yang berubah wajib menautkan ADR yang mengubahnya.
5. ADR yang tidak lagi berlaku ditandai `superseded` dan menautkan pengganti.
6. ADR disimpan di `docs/decisions` dan terdaftar di halaman ini.

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
