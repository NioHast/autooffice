# Indeks Kontrak AutoOffice

Direktori ini memuat kontrak normatif. Setiap lane fitur membaca kontrak ini
sebelum menulis kode, dan tidak boleh menambah field, tipe block, layout, atau
perilaku renderer tanpa ADR. Kontrak di sini mengatur bentuk data dan invariant;
detail implementasi tetap milik kode.

Status: aktif, version 1
Sumber: perilaku saat ini di `src/autooffice/`; kontrak yang belum ditulis ulang
mempertahankan status historisnya.

## Daftar kontrak

| Berkas | Cakupan | Bagian plan |
| --- | --- | --- |
| [deck-schema.md](deck-schema.md) | Bentuk `deck.yaml`, meta, slide, block, path, teks. | 4 |
| [key-grammar.md](key-grammar.md) | Key datar, ID stabil, indeks 1-based, KeyBinding. | 5 |
| [deck-ir.md](deck-ir.md) | DeckIR, SlideIR, BlockIR, KeyManifest, immutability. | 3.4, 5.1, 8.1 |
| [layout-spec.md](layout-spec.md) | Grid 12 kolom, rows, span, overflow, LayoutPlan. | 6, 7 |
| [block-spec.md](block-spec.md) | 11 block type, field wajib, table dan chart native. | 4.7, 4.8, 4.14 |
| [pptx-renderer.md](pptx-renderer.md) | Renderer python-pptx, font, alt, key, larangan. | 8.1, 8.3 |
| [chart-contract.md](chart-contract.md) | Chart native, linked Sheets, placeholder, preflight. | 8.3, 8.4, 9.1 sampai 9.5 |
| [plantuml.md](plantuml.md) | Render PlantUML ke PNG, Smetana, cache, path, dan integrasi DOCX/PPTX. | 4.8, 8.6, 18.7 |
| [copy.md](copy.md) | Copy checker, rule, severity, allowlist. | 4.16, 8.7, 12.13 |
| [transcript.md](transcript.md) | Transcript parser, output, dan validasi. | 4.15, 8.7, 12.13 |
| [google-state.md](google-state.md) | State Google, ownership, dan kegagalan. | 9 |
| [cli.md](cli.md) | Permukaan CLI, target matrix, output, exit code. | 10 |
| [coverage.md](coverage.md) | Coverage, exclusion, dan report. | 12.3, 12.11 |
| [design-token.md](design-token.md) | Token, theme, font, dan kontras. | 11 |
| [docx.md](docx.md) | Pipeline DOCX, filter, package, reference, numbering, dan manifest. | 8.2 |
| [documentation.md](documentation.md) | Gate dokumentasi dan TOC. | 12.9 |
| [ownership.md](ownership.md) | File ownership dan lane map. | 14, 15.6 |
| [test-quality.md](test-quality.md) | Test quality, golden, dan visual. | 12.1, 12.2, 12.10 |

## Invariant

- Kontrak bersifat normatif; status historis pada kontrak lama tidak
  membatalkan kontrak aktif.
- Perubahan schema wajib ADR di `docs/decisions/`.
- Prosa memakai bahasa Indonesia; identifier dan nama field memakai bahasa Inggris.
- Satu berkas kontrak maksimal 150 baris, atau wajib punya `## Daftar Isi` yang valid.
- Setiap kontrak memuat status, sumber, bentuk data/berkas/state, invariant, contoh, dan acceptance.
- Tautan relatif harus resolve dan diperiksa dengan `python tools/quality/check_docs.py`.
- Tidak ada kode produksi di direktori ini.
- Kontrak tidak menggantikan ADR; keputusan arsitektural tetap dicatat di ADR.

## Bentuk data

```text
deck-schema.md
key-grammar.md
deck-ir.md
layout-spec.md
block-spec.md
pptx-renderer.md
chart-contract.md
plantuml.md
copy.md
transcript.md
google-state.md
cli.md
coverage.md
design-token.md
docx.md
documentation.md
ownership.md
test-quality.md
```

## Acceptance

| Gate | Bukti |
| --- | --- |
| Docs | `python tools/quality/check_docs.py` keluar 0 untuk `docs/contracts/**`. |
| Versi | Setiap kontrak memuat `version 1`; kontrak aktif memakai `Status: aktif, version 1`, kontrak lama mempertahankan status historisnya. |
| Sumber | Setiap kontrak menyebut sumber perilaku; kontrak lama boleh merujuk plan historis. |
| Contoh | Setiap kontrak punya minimal satu contoh yang sesuai bentuknya: YAML, JSON, dataclass, perintah, tree, report, atau state. |
| Invariant | Setiap kontrak punya daftar invariant eksplisit. |
| Tautan | Tautan antar kontrak dan tautan ke acuan aktif resolve. |

[Kontrak DOCX](docx.md)
