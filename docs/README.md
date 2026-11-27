# Indeks Dokumentasi

Dokumentasi dipisahkan menurut pembaca. Mulai dari [README utama](../README.md)
bila baru mengenal repo, lalu pilih salah satu pintu berikut:

- **Pengguna dan penulis**: menulis `document.md` atau `deck.yaml` dan
  membangun DOCX atau PPTX/Slides.
- **Developer**: memahami arsitektur, engine DOCX, tes, dan gate.
- **Referensi**: kontrak, glosarium, registry resmi, dan ADR.

## Untuk pengguna dan penulis

| Dokumen | Isi |
| --- | --- |
| [user/README.md](user/README.md) | Indeks panduan pengguna dan penulis. |
| [user/quickstart.md](user/quickstart.md) | Langkah awal DOCX satu berkas dan deck: front matter, check, build, dan output. |
| [user/cli.md](user/cli.md) | Perintah `autooffice`, target, output, flag, dan kode keluar. |
| [user/deck-authoring.md](user/deck-authoring.md) | Authoring `deck.yaml`: meta, layout preset, block, aset, transkrip, dan copy. |
| [user/document-format.md](user/document-format.md) | Front matter, heading, caption, gambar, tabel, kode, persamaan, dan sitasi. |
| [user/pdf-export.md](user/pdf-export.md) | Ekspor PDF manual dari Word atau PowerPoint dan catatan font. |
| [user/google-oauth.md](user/google-oauth.md) | Tutorial OAuth Google untuk target Slides. |
| [user/plantuml.md](user/plantuml.md) | Diagram PlantUML, caption wajib, Java 21, dan engine lokal. |
| [user/writing-rules.md](user/writing-rules.md) | Aturan prosa, istilah, sitasi, dan perintah pemeriksa. |
| [user/troubleshooting.md](user/troubleshooting.md) | Masalah umum caption, PlantUML, Pandoc, Word, dan path. |

## Untuk developer

| Dokumen | Isi |
| --- | --- |
| [dev/README.md](dev/README.md) | Indeks lengkap dokumentasi developer. |
| [dev/architecture.md](dev/architecture.md) | Lapisan konten, pipeline DOCX dan deck, serta invariant. |
| [dev/deck-v2-plan.md](dev/deck-v2-plan.md) | Status akhir engine deck v2: arsitektur, fase yang selesai, dan verifikasi yang belum tertutup. |
| [dev/docx-engine.md](dev/docx-engine.md) | Alur build DOCX, filter, peran section, reference, numbering, dan manifest. |
| [dev/testing.md](dev/testing.md) | Suite tes, prinsip test, harness konformasi, korpus parity, dan perintah verifikasi. |
| [dev/quality-gates.md](dev/quality-gates.md) | Gate lokal dan checker deterministik. |
| [dev/repo-map.md](dev/repo-map.md) | Peta direktori dan tanggung jawab berkas. |
| [dev/contributing.md](dev/contributing.md) | Alur kontribusi dan aturan perubahan. |
| [dev/packaging.md](dev/packaging.md) | Entry point, package data, dan pemakaian repo-local. |
| [dev/release.md](dev/release.md) | Prosedur rilis: gate, versi, tag, dan arsip. |
| [dev/security.md](dev/security.md) | Batas keamanan resource input tidak tepercaya. |
| [dev/coding.md](dev/coding.md) | Aturan menulis kode: tipe, docstring, error, kompleksitas, dan Python 3.15. |
| [dev/agent-rules.md](dev/agent-rules.md) | Checklist aturan agent dan mekanisme penegakannya. |

## Format panduan

Bahan acuan tata tulis Program Studi Magister Sistem Informasi UNDIP dan draf
aturan deck v2. Isinya bukan kontrak.

| Dokumen | Isi |
| --- | --- |
| [format/README.md](format/README.md) | Indeks bahan format: teks panduan, ringkasan aturan, dan katalog reference. |
| [format/panduan-teks.md](format/panduan-teks.md) | Ekstraksi mentah teks panduan tahun 2022 edisi 9. |
| [format/panduan.md](format/panduan.md) | Ringkasan aturan per topik dengan ID aturan dan rujukan halaman. |
| [format/panduan-deck.md](format/panduan-deck.md) | Prinsip visual deck v2: layout, chart, math, overflow, dan tema. |
| [format/reference-catalog.md](format/reference-catalog.md) | Katalog style, numbering, halaman, dan footer `reference.docx`. |

## Konsep deck

| Dokumen | Isi |
| --- | --- |
| [learn/README.md](learn/README.md) | Indeks materi belajar AutoOffice untuk deck. |
| [learn/deck-pipeline.md](learn/deck-pipeline.md) | Alur YAML sampai PPTX/Slides, DeckIR, template, dan invariant. |
| [learn/layout-system.md](learn/layout-system.md) | Grid 12 kolom, grid areas, template placeholder, dan kapasitas/DECK-FIT. |
| [learn/design-system.md](learn/design-system.md) | Token, theme, font, dan kontras. |
| [learn/humanizer.md](learn/humanizer.md) | Copy checker dan batas editorial. |

## Kontrak dan keputusan

Kontrak normatif ada di [contracts/README.md](contracts/README.md) dan
keputusan ada di [decisions/README.md](decisions/README.md).

| Dokumen | Isi |
| --- | --- |
| [contracts/docx.md](contracts/docx.md) | Kontrak engine DOCX: pipeline, API, reference, numbering, dan manifest. |
| [contracts/cli.md](contracts/cli.md) | Permukaan CLI, target, output, flag, dan exit code. |
| [contracts/plantuml.md](contracts/plantuml.md) | Render PlantUML, PNG, cache, dan error `PLANTUML-*`. |
| [decisions/0024-clean-room-docx-engine.md](decisions/0024-clean-room-docx-engine.md) | Keputusan engine DOCX saat ini. |

## Referensi

| Dokumen | Isi |
| --- | --- |
| [dev/glossary.md](dev/glossary.md) | Istilah codebase: build, filter, package, manifest, dan sejenisnya. |
| [dev/references.md](dev/references.md) | Registry resmi label dan URL dokumentasi eksternal. |
| [dev/lanes/README.md](dev/lanes/README.md) | Indeks kontrak kerja aktif. |
| [dev/archive/audit-register.md](dev/archive/audit-register.md) | Arsip register ID yang dirujuk kontrak kerja lama. |
| [archive/autooffice-history/README.md](../archive/autooffice-history/README.md) | Arsip sejarah rilis. |
