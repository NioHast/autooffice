# Dokumentasi Developer

Halaman ini adalah pintu masuk dokumentasi developer. Mulai dari
[arsitektur](architecture.md), lalu pilih area yang sedang diubah. Indeks
dokumentasi pengguna dan developer ada di [docs/README.md](../README.md).

## Belajar

Materi belajar berlapis untuk programmer pemula sampai kontributor ada di
[learn/README.md](learn/README.md). Mulai dari
[00 - Mulai di Sini](learn/00-start-here.md) jika baru mengenal repo, atau
pilih jalur baca yang sesuai di indeks materi belajar.

## Orientasi

| Dokumen | Isi |
| --- | --- |
| [architecture.md](architecture.md) | Lapisan konten, struktur, format, pipeline DOCX/deck, dan invariant utama. |
| [repo-map.md](repo-map.md) | Peta direktori dan tanggung jawab berkas. |
| [glossary.md](glossary.md) | Istilah codebase: artefak, package, part, manifest, dan sejenisnya. |
| [refactor-plan.md](archive/refactor-plan.md) | Rencana refactor (arsip) dan keputusan kerja. |

## Pipeline

| Dokumen | Isi |
| --- | --- |
| [pipeline/README.md](pipeline/README.md) | Indeks dokumentasi pipeline. |
| [pipeline/overview.md](pipeline/overview.md) | Model eksekusi, satu load/save, Adeu hook, idempotensi, logging. |
| [pipeline/stages.md](pipeline/stages.md) | Urutan 16 stage dan guard. |
| [pipeline/options.md](pipeline/options.md) | Flag build dan matriks target. |
| [pipeline/outputs.md](pipeline/outputs.md) | `report_name` dan artefak pengguna. |
| [pipeline/artifacts.md](pipeline/artifacts.md) | Workspace dan artefak antara. |
| [pipeline/errors.md](pipeline/errors.md) | Error pipeline dan exit code. |
| [docx-engine.md](docx-engine.md) | Urutan commit output dan sanitasi custom properties engine DOCX baru. |

## DOCX

| Dokumen | Isi |
| --- | --- |
| [docx/README.md](docx/README.md) | Indeks dokumentasi lapisan DOCX. |
| [docx/overview.md](docx/overview.md) | Posisi lapisan dan peta modul. |
| [docx/package.md](docx/package.md) | `DocumentPackage`, part, dan idempotensi. |
| [docx/styles.md](docx/styles.md) | Style inti dan `reference.docx`. |
| [docx/paragraphs.md](docx/paragraphs.md) | Helper paragraf. |
| [docx/runs.md](docx/runs.md) | Helper run. |
| [docx/numbering.md](docx/numbering.md) | Angka Romawi, nomor bab, dan heading numbering. |
| [docx/page.md](docx/page.md) | Ukuran halaman dan `content_width`. |
| [docx/sections.md](docx/sections.md) | Section, header, dan footer. |
| [docx/fields.md](docx/fields.md) | Field TOC, SEQ, PAGE, dan sejenisnya. |
| [docx/bookmarks.md](docx/bookmarks.md) | Bookmark dan manifest. |
| [docx/captions.md](docx/captions.md) | Caption dan tabel. |
| [docx/layout.md](docx/layout.md) | Layout paragraf. |
| [docx/terms.md](docx/terms.md) | Glosarium, penanda istilah, verifikasi, dan audit. |

## Kontrak

| Dokumen | Isi |
| --- | --- |
| [../contracts/docx.md](../contracts/docx.md) | Kontrak DOCX: API `build_docx`, stage, invariant parity, dan output. |
| [../contracts/cli.md](../contracts/cli.md) | Permukaan CLI, matriks target, output, flag, dan exit code. |
| [../contracts/documentation.md](../contracts/documentation.md) | Struktur dokumentasi, TOC, tautan, dan aturan isi. |

Kontrak internal lama sudah dihapus. Acuan aktif berada di
[../contracts/](../contracts/).

## Fitur dan operasi

| Dokumen | Isi |
| --- | --- |
| [formats.md](formats.md) | Skema format dan struktur yang tersedia. |
| [adeu-integration.md](adeu-integration.md) | Adeu (MCP eksternal DOCX↔LLM): bookmark `pNNNN`, manifest, source scan, dan modul rekonsiliasi internal. |
| [security.md](security.md) | Batas keamanan resource input tidak tepercaya: ZIP DOCX/PPTX, parser XML, dan `deck.yaml`. |
| [packaging.md](packaging.md) | Entry point, package data, dan pemakaian repo-local. |

## Kerja dan verifikasi

| Dokumen | Isi |
| --- | --- |
| [contributing.md](contributing.md) | Alur kontribusi, tes, dan aturan perubahan. |
| [agent-rules.md](agent-rules.md) | Checklist aturan agent dari kesalahan historis dan mekanisme penegakannya. |
| [lanes/README.md](lanes/README.md) | Indeks kontrak kerja: lane, file kontrak, dan status. |
| [lanes/_template.md](lanes/_template.md) | Templat kontrak kerja wajib: sembilan bagian, matriks kasus, acceptance, dan kepemilikan. |
| [lanes/e05-tabel-header-only.md](lanes/e05-tabel-header-only.md) | Kontrak E-05: tabel header-only dengan caption bawah harus diterima validator. |
| [lanes/b11-mutation-gaps.md](lanes/b11-mutation-gaps.md) | Kontrak B-11: tiga mutasi tabel dan caption harus tertangkap test. |
| [lanes/gate-wiring.md](lanes/gate-wiring.md) | Kontrak F06 + F12: satu pemilik wiring gate dan metadata stage. |
| [lanes/1.1-filter-skeleton.md](lanes/1.1-filter-skeleton.md) | Kontrak 1.1: entry point filter JSON, registry, dan skeleton deterministik. |
| [lanes/1.2-package-layer.md](lanes/1.2-package-layer.md) | Kontrak 1.2: package pass DOCX, sectPr, footer, field, footnote, dan simpan atomik. |
| [lanes/1.3-cli-engine.md](lanes/1.3-cli-engine.md) | Kontrak 1.3: CLI `--engine`, `--keep`, `--out`, dan error flag/output. |
| [lanes/1.4-reference-final.md](lanes/1.4-reference-final.md) | Kontrak 1.4: reference final, rebuild identik, dan deteksi drift. |
| [lanes/1.5-manifest.md](lanes/1.5-manifest.md) | Kontrak 1.5: manifest `build.json`, skema stabil, dan hash cocok. |
| [release.md](release.md) | Prosedur rilis: gate, versi, tag, aset arsip, dan restore. |
| [testing.md](testing.md) | Golden invariant dan cara menjalankan tes. |
| [performance.md](performance.md) | Tes performa deck besar, marker `slow`, dan batas waktu. |
| [visual-testing.md](visual-testing.md) | Status harness visual PPTX setelah penghapusan COM. |
| [quality-gates.md](quality-gates.md) | Gate lokal AutoOffice, checker, dan urutan verifikasi. |
| [audit-plan.md](audit-plan.md) | Rencana audit 9 rubrik, sub-rubrik invarian, enam lane, delapan checker, baseline, dan gerbang sebelum 3c. |
| [audit-register.md](audit-register.md) | Register temuan enam lane dan audit test: dedupe, severity, keputusan per rubrik, prasyarat 3c, dan indeks bukti. |
| [f3-cleanup.md](f3-cleanup.md) | Status pembersihan legacy F3, verifikasi, dan tautan ke ADR 0011. |
| [roadmap-simplification.md](roadmap-simplification.md) | Rencana bertahap penyederhanaan DOCX: bake style, reference, front matter, dan filter JSON. |
| [clean-room-plan.md](clean-room-plan.md) | Rencana clean room DOCX: keputusan mengikat, wave 0–4, kebijakan test, parity harness, reference builder, manifest, dan gate. |
| [spikes/package.md](spikes/package.md) | Spike Wave 0.5: bukti `lxml` cukup untuk package pass DOCX tanpa `python-docx` runtime. |
| [spikes/section-roles.md](spikes/section-roles.md) | Spike desain peran section, marker peran, finalisasi heading, dan kontrak role `apply_sections`. |
| [test-migration.md](test-migration.md) | Triase test DOCX per berkas: klasifikasi keep/rewrite/drop/museum, anti-test, museum wajib, dan ringkasan angka. |
| [test-generalization-plan.md](test-generalization-plan.md) | Rencana generalisasi test format: harness conformance, sepuluh oracle, fixture alien, fase G0–G4, dan metrik. |
| [test-quality.md](test-quality.md) | Prinsip memilih kasus test dan alat pemeriksa deterministik. |
| [test-audit.md](test-audit.md) | Inventaris test yatim, basi, duplikat, lemah, dan runtime Fase 1b. |
| [mutation-testing.md](mutation-testing.md) | Mutation testing manual modul kritis: tool, scope, perintah, runtime, dan survivor. |
| [code-style.md](code-style.md) | Konfigurasi Ruff, mypy, dan tabel rule. |
| [python-315-style.md](python-315-style.md) | Anotasi lazy PEP 649/749, fitur 3.13 sampai 3.15, API deprecated, dan checker gaya. |
| [references.md](references.md) | Registry resmi label dan URL dokumentasi eksternal. |

## Keputusan dan arsip

| Dokumen | Isi |
| --- | --- |
| [decisions/](decisions/) | Delapan ADR arsitektur historis. |
| [archive/](archive/) | Rencana historis yang sudah superseded. |

ADR yang tersedia:

- [0001-single-file.md](decisions/0001-single-file.md)
- [0002-pandoc.md](decisions/0002-pandoc.md)
- [0003-python-orchestrator.md](decisions/0003-python-orchestrator.md)
- [0004-format-vs-structure.md](decisions/0004-format-vs-structure.md)
- [0005-one-docx-pass.md](decisions/0005-one-docx-pass.md)
- [0006-docx-lua-parity.md](decisions/0006-docx-lua-parity.md)
- [0007-seq-hybrid.md](decisions/0007-seq-hybrid.md)
- [0008-refactor-boundaries.md](decisions/0008-refactor-boundaries.md)
