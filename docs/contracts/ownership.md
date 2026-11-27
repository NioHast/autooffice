# Kontrak Ownership

Kontrak ini membekukan batas area kerja di repo. Satu file atau glob hanya
boleh punya satu pemilik aktif pada satu waktu. Perubahan lintas area harus
diserialkan atau dipecah, bukan digabung diam-diam.

Status: aktif untuk struktur repo saat ini.
Sumber: `src/autooffice/`, `tests/`, `docs/`, `tools/`, dan `AGENTS.md`.

## Tujuan

- Mencegah dua perubahan menyentuh file yang sama tanpa integration step.
- Menjaga agar perubahan kode, kontrak, dan dokumentasi bergerak bersama.
- Menjaga file shared seperti `pyproject.toml`, token, template, dan gate tetap
  eksklusif.

## Area dan pemilik

| Area | Path utama | Tanggung jawab |
| --- | --- | --- |
| Integration | `pyproject.toml`, `uv.lock`, `src/autooffice/__init__.py`, `src/autooffice/__main__.py`, `src/autooffice/errors.py`, `src/autooffice/cli/**`, `AGENTS.md`, `README.md` | Dependency, entry point, orkestrasi CLI, dan kebijakan repo. |
| Design | `src/autooffice/design/**`, `tools/deck_template/**`, `tests/design/**` | Token, theme, kontras, generator template, dan data visual. |
| Template deck | `src/autooffice/deck/data/template-spec.yaml`, `src/autooffice/deck/data/templates/**`, `src/autooffice/deck/template/**` | Spec layout, dua template, hash, dan pemeriksaan placeholder. |
| Schema dan IR | `src/autooffice/deck/config/**`, `src/autooffice/deck/model/**`, `src/autooffice/deck/contracts/**` | Loader, validator, `DeckIR`, dan kontrak executable. |
| Render PPTX | `src/autooffice/deck/render/**`, `src/autooffice/deck/verify/**`, `src/autooffice/deck/math/**`, `src/autooffice/deck/media/**` | Binder Aspose, gambar PNG/JPEG, OMML, normalisasi paket, dan verifier. |
| Slides | `src/autooffice/deck/slides/**`, `src/autooffice/google/**`, `tests/deck/slides/**`, `tests/google/**` | Variant, Sheets, linked chart, publish, state, Drive, dan OAuth. |
| Copy dan transkrip | `src/autooffice/deck/copy/**`, `src/autooffice/deck/transcript/**`, `tests/deck/test_copy_*`, `tests/deck/test_transcript_*` | Rule copy, config, parser, dan writer transkrip. |
| DOCX | `src/autooffice/docx/**`, `tests/docx/**` | Pipeline DOCX, filter, package, reference, dan manifest. |
| Contoh | `examples/**`, `tests/fixtures/**` | Contoh DOCX, demo deck, aset, dan fixture. |
| Tooling | `tools/quality/**`, `tools/history/**`, `tools/reference/**`, `tools/deck_template/**` bersama Design | Gate, checker, generator, dan utilitas. |
| Dokumentasi | `docs/**` | Panduan pengguna, konsep, kontrak, keputusan, dan arsip. |

## Area eksklusif

- `pyproject.toml` dan `uv.lock` hanya diedit oleh integration.
- Token dan theme hanya diedit oleh Design; perubahan yang memengaruhi
  template harus disertai regenerasi dan hash baru.
- `template-spec.yaml` dan kedua template adalah satu kesatuan. Jangan mengedit
  salah satunya tanpa menjalankan generator.
- `src/autooffice/deck/contracts/**` adalah harness kontrak; perubahan di sana
  harus disertai test dan dokumen kontrak.
- `docs/dev/baseline.md` memiliki pemilik terpisah; jangan mencampur perubahan
  baseline DOCX dengan perubahan dokumentasi deck.

## Aturan konflik

1. Satu file hanya satu pemilik aktif.
2. Shared file diselesaikan oleh integration, bukan oleh dua branch paralel.
3. Migration, perubahan template, dan regenerasi aset adalah operasi
   eksklusif; jangan dijalankan bersamaan dengan build lain yang menulis
   output yang sama.
4. Branch yang menyentuh area sama harus di-rebase atau diserialkan sebelum
   merge.
5. Konflik merge bukan diselesaikan dengan menyalin ulang seluruh file tanpa
   review; petakan ulang kepemilikan lalu jadwalkan serial.
6. Perubahan kontrak memerlukan pembaruan dokumen dan test; perubahan
   arsitektural memerlukan ADR.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Satu pemilik per file | Review diff dan peta area. |
| Template dan spec konsisten | `uv run python tools/quality/check_deck_template.py`. |
| Kontrak executable | `uv run python tools/quality/check_contracts.py`. |
| Dokumentasi resolve | `uv run python tools/quality/check_docs.py`, `check_doc_refs.py`. |
| Gate penuh | `uv run python tools/quality/gate.py`. |
