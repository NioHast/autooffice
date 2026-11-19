# Glosarium Codebase

Glosarium ini menjelaskan istilah internal yang dipakai di kode, tes, dan
dokumentasi developer. Untuk perilaku istilah asing dalam naskah, lihat
[docx/terms.md](docx/terms.md).

| Istilah | Arti | Rujukan |
| --- | --- | --- |
| ADR | Architecture Decision Record; catatan keputusan arsitektur yang mengikat. | [decisions/](../decisions/) |
| Artefak | Hasil antara atau hasil akhir build, misalnya Markdown materialized, PNG, DOCX, atau `build.json`. | [docx-engine.md](docx-engine.md) |
| `build.json` | Manifest build: path dan sha256 input/output, versi Pandoc, durasi, dan warnings. | [docx-engine.md](docx-engine.md#manifest) |
| c14n | Canonical XML; bentuk ternormalisasi untuk membandingkan part XML. | [contracts/docx.md](../contracts/docx.md) |
| `DocumentPackage` | Representasi paket DOCX di memori: byte part, pohon XML, relationship, dan simpan atomik. | [docx-engine.md](docx-engine.md) |
| Filter | Transformasi AST Pandoc murni yang dijalankan lewat `autooffice-pandoc-filter`. | [docx-engine.md](docx-engine.md#filter-pandoc) |
| Front matter | Blok YAML metadata di awal `document.md`; sumber konfigurasi perilaku dan metadata dokumen. | [docx-engine.md](docx-engine.md#front-matter) |
| Golden invariant | Baseline atau fingerprint output yang dipakai untuk mendeteksi regresi. | [testing.md](testing.md) |
| Kontrak | Spesifikasi API atau perilaku yang mengikat implementasi dan tes. | [contracts/](../contracts/) |
| Marker | Label pytest yang memilih kelompok tes, misalnya `unit`, `integration`, atau `slow`. | [testing.md](testing.md) |
| Output dir | Direktori tujuan artefak pengguna: samping `document.md` atau `examples/<name>/out/`. | [contracts/cli.md](../contracts/cli.md) |
| Part | Anggota paket OOXML/ZIP, misalnya `word/document.xml` atau `word/styles.xml`. | [docx-engine.md](docx-engine.md) |
| Pipeline | Orkestrasi `document.md` sampai DOCX dan `build.json`. | [docx-engine.md](docx-engine.md#alur-build) |
| `reference.docx` | Template Word yang dibangun `tools/reference/build.py` dan dipakai Pandoc. | [docx-engine.md](docx-engine.md#reference-dan-numbering) |
| Relationship | Relasi OPC antarpart, misalnya `document.xml` ke footer. | [contracts/docx.md](../contracts/docx.md) |
| `report_name` | Kunci front matter wajib yang menentukan stem nama DOCX. | [contracts/cli.md](../contracts/cli.md) |
| Workspace | Direktori `<stem>.build` untuk Markdown materialized dan PNG selama build; pipeline menghapusnya kecuali `--keep`. | [docx-engine.md](docx-engine.md#alur-build) |
