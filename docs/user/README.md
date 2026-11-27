# Panduan Pengguna dan Penulis

Folder ini berisi panduan untuk pengguna dan penulis `document.md` serta
`deck.yaml`: memilih format atau layout, menulis naskah, memeriksa, dan
membangun DOCX atau PPTX/Slides. PDF bukan target build; ekspor dilakukan
manual. Dokumentasi ini ditujukan untuk manusia.

## Daftar panduan

| Dokumen | Isi |
| --- | --- |
| [quickstart.md](quickstart.md) | Langkah awal DOCX satu berkas dan deck: front matter, check, build, dan output. |
| [cli.md](cli.md) | Perintah `autooffice`, target, output, flag, dan kode keluar. |
| [deck-authoring.md](deck-authoring.md) | Authoring `deck.yaml` v2: meta, slot layout, chart, tabel, math, aset, transkrip, copy, dan build. |
| [document-format.md](document-format.md) | Front matter, marker, heading, caption, daftar, glosarium, dan sitasi. |
| [figures.md](figures.md) | Alur figures images-only: source di `figures/src/`, render, manifest, dan rujukan PNG/JPEG. |
| [workflows.md](workflows.md) | Tabel tugas ke perintah: figures-check, check, build, dan batas update field/PDF. |
| [pdf-export.md](pdf-export.md) | Ekspor PDF manual dari Word/PowerPoint, field DOCX, dan catatan font. |
| [google-oauth.md](google-oauth.md) | Tutorial OAuth Google untuk target Slides. |
| [plantuml.md](plantuml.md) | PlantUML sebagai alat authoring di luar engine; render lewat figures. |
| [writing-rules.md](writing-rules.md) | Aturan prosa, istilah, sitasi, dan perintah pemeriksa. |
| [troubleshooting.md](troubleshooting.md) | Masalah umum caption, gambar/figures, Pandoc, Word, dan path. |

Instruksi untuk AI agent ada di [AGENTS.md](../../AGENTS.md) di akar repo.
Dokumentasi teknis yang mencakup arsitektur, kontrak, pipeline, dan detail
implementasi ada di [docs/dev/](../dev/README.md). Indeks seluruh
dokumentasi ada di [docs/README.md](../README.md).
