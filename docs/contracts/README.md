# Indeks Kontrak AutoOffice

Direktori ini memuat kontrak normatif. Setiap perubahan bentuk data atau
perilaku publik harus memperbarui kontrak dan, bila keputusannya arsitektural,
menambah ADR di `docs/decisions/`. Kontrak mengatur bentuk data dan invariant;
detail implementasi tetap milik kode.

Status: aktif. Kontrak deck mengikuti schema `autooffice.deck/v2`; kontrak
DOCX mengikuti engine DOCX saat ini. Pipeline images-only dan kind `image`
dicatat di [ADR 0027](../decisions/0027-images-only.md); `kind: diagram`
ditolak.

## Daftar kontrak

| Berkas | Cakupan |
| --- | --- |
| [deck-schema.md](deck-schema.md) | Bentuk `deck.yaml` v2, meta, theme, slide, slot, math, path. |
| [deck-quality.md](deck-quality.md) | Aturan `DECK-FLAT`, rasio prosa/layout, urutan prosa, layout visual. |
| [deck-ir.md](deck-ir.md) | `DeckIR`, `SlideIR`, `BlockIR`, `ChartIR`, immutability. |
| [layout-spec.md](layout-spec.md) | Spec v2 grid/frame areas, katalog layout, placeholder, geometri, kapasitas, DECK-FIT. |
| [block-spec.md](block-spec.md) | Delapan block author (`diagram` ditolak), payload slot khusus, tabel `size`, code, quote, media. |
| [pptx-renderer.md](pptx-renderer.md) | Aspose binder, verifier `python-pptx`, math, alt, determinisme, DECK-FIT. |
| [chart-contract.md](chart-contract.md) | Chart native PPTX dan linked chart Slides. |
| [copy.md](copy.md) | Copy checker, tiga rule aktif, severity, allowlist. |
| [transcript.md](transcript.md) | Transcript parser, output, dan validasi. |
| [google-state.md](google-state.md) | State remote Slides, workbook, linked chart, kegagalan. |
| [cli.md](cli.md) | Perintah, target, output, flag, dan kode keluar. |
| [coverage.md](coverage.md) | Coverage, exclusion, dan report. |
| [design-token.md](design-token.md) | Token, theme, font, kontras, dan known gap. |
| [docx.md](docx.md) | Pipeline DOCX, filter, package, reference, numbering, dan manifest. |
| [documentation.md](documentation.md) | Gate dokumentasi dan TOC. |
| [ownership.md](ownership.md) | Kepemilikan area repo saat ini. |
| [test-quality.md](test-quality.md) | Test quality, golden, dan visual. |

## Kontrak yang dihapus

- `key-grammar.md` dihapus karena key teks, `KeyBinding`, `KeyManifest`, pull,
  diff, dan apply tidak ada di engine deck v2.

## Invariant

- Kontrak bersifat normatif untuk perilaku saat ini.
- Perubahan schema atau perilaku publik wajib memperbarui kontrak; keputusan
  arsitektural wajib ADR.
- Prosa memakai bahasa Indonesia; identifier dan nama field memakai bahasa
  Inggris.
- Satu berkas kontrak maksimal 150 baris, atau wajib punya `## Daftar Isi` yang
  valid.
- Setiap kontrak memuat status, sumber, bentuk data/berkas/state, invariant,
  dan acceptance.
- Tautan relatif harus resolve dan diperiksa dengan
  `uv run python tools/quality/check_docs.py`.
- Tidak ada kode produksi di direktori ini.
- Kontrak tidak menggantikan ADR.

## Acceptance

| Gate | Bukti |
| --- | --- |
| Docs | `uv run python tools/quality/check_docs.py` keluar 0 untuk `docs/contracts/**`. |
| Sumber | Setiap kontrak menyebut modul, data, atau test yang menjadi sumber perilaku. |
| Contoh | Setiap kontrak punya minimal satu contoh yang sesuai bentuknya. |
| Invariant | Setiap kontrak punya daftar invariant eksplisit. |
| Tautan | Tautan antar kontrak dan tautan ke acuan aktif resolve. |
| Referensi | `uv run python tools/quality/check_doc_refs.py` tidak menemukan path atau kode error mati. |
