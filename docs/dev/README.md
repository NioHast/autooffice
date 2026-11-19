# Dokumentasi Developer

Halaman ini adalah pintu masuk dokumentasi developer. Mulai dari
[arsitektur](architecture.md) dan [engine DOCX](docx-engine.md), lalu pilih
area yang sedang diubah. Indeks dokumentasi pengguna dan developer ada di
[docs/README.md](../README.md).

## Orientasi

| Dokumen | Isi |
| --- | --- |
| [architecture.md](architecture.md) | Lapisan konten, pipeline DOCX/deck, dan invariant utama. |
| [repo-map.md](repo-map.md) | Peta direktori dan tanggung jawab berkas. |
| [glossary.md](glossary.md) | Istilah codebase: build, filter, package, manifest, dan sejenisnya. |

## Engine DOCX

| Dokumen | Isi |
| --- | --- |
| [docx-engine.md](docx-engine.md) | Dokumentasi utama engine: pipeline, filter, package pass, urutan commit output, staging aset sitasi, verifikasi path, dan manifest. |
| [docx/terms.md](docx/terms.md) | Glosarium istilah asing dan style `ForeignTerm`. |

## Kontrak

| Dokumen | Isi |
| --- | --- |
| [../contracts/docx.md](../contracts/docx.md) | Kontrak engine DOCX: pipeline, API, reference, numbering, dan manifest. |
| [../contracts/cli.md](../contracts/cli.md) | Permukaan CLI, target, output, flag, dan exit code. |
| [../contracts/documentation.md](../contracts/documentation.md) | Struktur dokumentasi, TOC, tautan, dan aturan isi. |

## Kerja dan verifikasi

| Dokumen | Isi |
| --- | --- |
| [contributing.md](contributing.md) | Alur kontribusi, tes, dan aturan perubahan. |
| [agent-rules.md](agent-rules.md) | Checklist aturan agent dan mekanisme penegakannya. |
| [prevention.md](prevention.md) | Prinsip mencegah, register pola, dan pertanyaan review. |
| [baseline.md](baseline.md) | Baseline sha256 dan halaman tiga contoh DOCX, kondisi, dan cara verifikasi. |
| [code-style.md](code-style.md) | Konfigurasi Ruff, mypy, dan tabel rule. |
| [python-315-style.md](python-315-style.md) | Anotasi lazy PEP 649/749 dan fitur Python 3.13 sampai 3.15. |
| [testing.md](testing.md) | Suite tes, harness konformasi, dan perintah verifikasi. |
| [test-quality.md](test-quality.md) | Prinsip memilih kasus test dan alat pemeriksa. |
| [quality-gates.md](quality-gates.md) | Gate lokal, checker, dan urutan verifikasi. |
| [performance.md](performance.md) | Tes performa deck dan cache PlantUML DOCX. |
| [mutation-testing.md](mutation-testing.md) | Mutation testing manual modul kritis. |
| [visual-testing.md](visual-testing.md) | Verifikasi visual PPTX manual dan batas harness. |
| [lanes/README.md](lanes/README.md) | Indeks kontrak kerja beserta status. |
| [lanes/_template.md](lanes/_template.md) | Templat kontrak kerja. |
| [archive/audit-register.md](archive/audit-register.md) | Arsip register ID yang dirujuk kontrak kerja lama. |

## Operasi

| Dokumen | Isi |
| --- | --- |
| [packaging.md](packaging.md) | Entry point, package data, dan pemakaian repo-local. |
| [release.md](release.md) | Prosedur rilis: gate, versi, tag, dan arsip. |
| [security.md](security.md) | Batas keamanan resource input tidak tepercaya. |
| [references.md](references.md) | Registry resmi label dan URL dokumentasi eksternal. |

## Riwayat

| Dokumen | Isi |
| --- | --- |
| [archive/test-generalization-plan.md](archive/test-generalization-plan.md) | Arsip catatan historis generalisasi test; bukan acuan perilaku aktif. |

## Kontrak kerja

Tidak ada lane aktif. Lane baru memakai [templat](lanes/_template.md) dan
mendaftar di [indeks kontrak](lanes/README.md). Sepuluh kontrak yang sudah
selesai diarsipkan di [archive/lanes/](archive/lanes/).
