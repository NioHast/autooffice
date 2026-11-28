# Glosarium Codebase

Glosarium ini menjelaskan istilah internal yang dipakai di kode, tes, dan
dokumentasi developer. Untuk perilaku istilah asing dalam naskah, lihat
[Engine DOCX](docx-engine.md#filter-pandoc).

| Istilah | Arti | Rujukan |
| --- | --- | --- |
| ADR | Architecture Decision Record; catatan keputusan arsitektur yang mengikat. | [decisions/](../decisions/) |
| Artefak | Hasil antara atau hasil akhir build, misalnya Markdown materialized, PNG, DOCX, atau `build.json`. | [docx-engine.md](docx-engine.md) |
| `build.json` | Manifest build. DOCX memuat hash input/output, versi Pandoc, durasi, dan warning; deck memuat hash input/output/template, theme, durasi, dan warning. | [docx-engine.md](docx-engine.md#manifest), [contracts/pptx-renderer.md](../contracts/pptx-renderer.md) |
| c14n | Canonical XML; bentuk ternormalisasi untuk membandingkan part XML. | [contracts/docx.md](../contracts/docx.md) |
| Binder | `AsposeBinder` yang meng-clone slide template dan mengisi placeholder deck. | [contracts/pptx-renderer.md](../contracts/pptx-renderer.md) |
| `DeckIR` | IR deck immutable berisi meta, theme, slide, slot, dan chart. | [contracts/deck-ir.md](../contracts/deck-ir.md) |
| `DocumentPackage` | Representasi paket DOCX di memori: byte part, pohon XML, relationship, dan simpan atomik. | [docx-engine.md](docx-engine.md) |
| Filter | Transformasi AST Pandoc murni yang dijalankan lewat `autooffice-pandoc-filter`. | [docx-engine.md](docx-engine.md#filter-pandoc) |
| Front matter | Blok YAML metadata di awal `document.md`; sumber konfigurasi perilaku dan metadata dokumen. | [docx-engine.md](docx-engine.md#front-matter) |
| Golden invariant | Baseline atau fingerprint output yang dipakai untuk mendeteksi regresi. | [testing.md](testing.md) |
| Kontrak | Spesifikasi API atau perilaku yang mengikat implementasi dan tes. | [contracts/](../contracts/) |
| Marker | Label pytest yang memilih kelompok tes, misalnya `unit`, `integration`, atau `slow`. | [testing.md](testing.md) |
| Output dir | Direktori tujuan artefak pengguna: samping `document.md` atau `examples/<name>/out/`. | [contracts/cli.md](../contracts/cli.md) |
| Part | Anggota paket OOXML/ZIP, misalnya `word/document.xml` atau `word/styles.xml`. | [docx-engine.md](docx-engine.md) |
| Pipeline | Orkestrasi `document.md` atau `deck.yaml` sampai artefak dan `build.json`. | [docx-engine.md](docx-engine.md#alur-build), [contracts/pptx-renderer.md](../contracts/pptx-renderer.md) |
| `reference.docx` | Template Word yang dibangun `tools/reference/build.py` dan dipakai Pandoc. | [docx-engine.md](docx-engine.md#reference-dan-numbering) |
| Relationship | Relasi OPC antarpart, misalnya `document.xml` ke footer. | [contracts/docx.md](../contracts/docx.md) |
| `report_name` | Kunci front matter wajib yang menentukan stem nama DOCX. | [contracts/cli.md](../contracts/cli.md) |
| State Slides | JSON lokal berisi ID presentasi/spreadsheet, chart key, sheet/chart ID, dan hash data. | [contracts/google-state.md](../contracts/google-state.md) |
| Template spec | Spec v2 grid/frame areas (`template/spec.py` dengan data `template-spec.yaml`) yang mendefinisikan katalog layout, row atau rect absolut, area, surface, dan sample. | [contracts/layout-spec.md](../contracts/layout-spec.md) |
| Workspace | Direktori `<stem>.build` untuk Markdown materialized dan PNG selama build; pipeline menghapusnya kecuali `--keep`. | [docx-engine.md](docx-engine.md#alur-build) |
