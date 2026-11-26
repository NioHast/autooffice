# Arsitektur

AutoOffice memisahkan naskah, tampilan visual, dan orkestrasi menjadi dua
pipeline: DOCX dari Markdown dan PPTX/Slides dari YAML. Satu `document.md` atau
satu `deck.yaml` adalah sumber konten. Tampilan DOCX berasal dari
`reference.docx`; tampilan deck berasal dari spec template dan design token.

## Lapisan

| Lapisan | Lokasi | Tanggung jawab | Tidak boleh berisi |
| --- | --- | --- | --- |
| Konten DOCX | `document.md`, `references.bib`, `terms.txt`, `gambar/` | Teks, sitasi, glosarium, dan aset | Margin, font, field Word |
| Visual DOCX | `src/autooffice/docx/data/formats/undip-msi/reference.docx` | Style, numbering, ukuran halaman, margin, footer | Teks naskah, urutan bab |
| Engine DOCX | `src/autooffice/docx/` | Validasi, PlantUML, filter AST, package pass, manifest | Teks naskah, nilai visual duplikat |
| Konten deck | `deck.yaml`, `copy.yaml`, `transcripts.md`, `assets/`, `diagrams/` | Meta, slide, slot, aset, transkrip | Token warna, geometri, kode renderer |
| Template deck | `src/autooffice/deck/data/`, `src/autooffice/deck/template/` | Spec 16 layout, template PPTX, hash, kontrak placeholder | Teks naskah DOCX |
| Engine deck | `src/autooffice/deck/` | Schema, IR, copy checker, binder Aspose, verifier, media, Slides, transkrip | Teks naskah DOCX, aturan format Word |
| Design deck | `src/autooffice/design/`, `tools/deck_template/` | Token, theme, kontras, generator template | Isi deck, data bisnis |
| Permukaan CLI | `src/autooffice/cli/` | Target, output, check, doctor, orkestrasi domain | Logika XML atau renderer |

## Alur DOCX

```text
document.md
  |
  +-- validate             front matter, caption, alt text, urutan heading
  +-- plantuml             fence PlantUML menjadi PNG di workspace
  +-- pandoc               Markdown materialized menjadi DOCX mentah
  |     +-- autooffice-pandoc-filter
  |           caption, TOC, persamaan, daftar, istilah, heading
  |
  +-- package pass
  |     +-- apply_heading_numbering
  |     +-- apply_sections (peran section, footer, nomor halaman)
  |     +-- verify_or_raise
  |
  +-- save atomik ke <report_name>.docx
  +-- build.json
```

Tidak ada Word, COM, atau aplikasi Office pada build. Field `TOC`, `TC`, dan
`PAGE` ditulis sebagai field native beserta instruksinya, tetapi hasilnya diisi
Word saat pengguna menekan Ctrl+A lalu F9. PDF diekspor manual.

## Alur deck

```text
deck.yaml + copy.yaml + transcripts.md + assets/ + diagrams/
  |
  +-- schema v2           loader strict, slot, batas chart/tabel, math
  +-- DeckIR              IR immutable tanpa key teks
  +-- copy + transcript   error menghentikan sebelum render
  +-- template contract   16 layout, placeholder, hash, dua theme
  +-- Aspose binder       clone layout, isi slot, objek native
  +-- media + math        PlantUML PNG, OMML lewat Pandoc
  +-- verifier            struktur PPTX terhadap DeckIR
  |
  +-- PPTX + build.json
  |
  +-- Slides variant      chart placeholder + math PNG
        +-- upload, preflight, Sheets linked chart, state
```

Tidak ada layout engine runtime, `LayoutPlan`, `KeyManifest`, atau sinkronisasi
dua arah. Geometri berasal dari template; binder mempertahankan rect
placeholder. Binder menulis PPTX dengan Aspose.Slides FOSS; verifier membaca
output dengan `python-pptx` dan `lxml`.

Target `pptx` adalah jalur offline. Target `slides` memerlukan extra `google`
dan kredensial OAuth, lalu melakukan push satu arah. Tidak ada `pull`, `diff`,
atau `apply`. Google live belum diverifikasi di gate repo; test memakai fake
client.

## Invariant utama

1. **Satu sumber konten.** Hanya `document.md` atau `deck.yaml` dan asetnya
   yang menjadi sumber. DOCX, PPTX, dan Slides adalah artefak. PDF adalah
   hasil ekspor manual pengguna, bukan artefak build.
2. **Satu sumber visual DOCX.** `reference.docx` dibangun oleh
   `tools/reference/build.py`; kode tidak menyalin nilai style ke filter.
3. **Satu sumber visual deck.** Template dihasilkan dari `template-spec.yaml`
   dan token; tidak ada editing template manual.
4. **Satu load dan satu save DOCX.** `DocumentPackage` dimuat sekali setelah
   Pandoc dan disimpan sekali secara atomik.
5. **Filter murni.** Transformasi AST tidak membuka berkas, tidak menulis
   berkas, dan hanya menulis satu dokumen JSON ke stdout.
6. **Part non-target byte-identik.** Package pass hanya menulis part yang
   dimutasi; part lain dipertahankan apa adanya.
7. **Output default di samping input; `--out` menimpa direktori final.**
   Tanpa `--out`, output pengguna ditulis di samping `document.md` atau
   `deck.yaml`; contoh repo memakai `out/`. State dan cache deck tetap di
   samping input.
8. **Manifest deterministik.** `build.json` memuat hash input/output/template,
   theme, warning, dan durasi, tanpa timestamp absolut atau path checkout.
9. **Data paket mandiri.** `reference.docx`, template deck, token, dan theme
   dibaca dari package data; tidak ada fallback ke direktori kerja.

## Package DOCX

`src/autooffice/docx/package/` adalah satu-satunya pemilik ZIP dan XML Word:

- `docx.py`: model `DocumentPackage`, load, part, relationship, simpan atomik.
- `sections.py`: peran section, `w:sectPr`, footer, nomor halaman.
- `fields.py`: penulis dan pembaca field `TOC`, `TC`, `PAGE`.
- `numbering.py`: pemilihan `numId` heading dari reference.
- `footnotes.py`: part footnote dan referensinya.
- `verify.py`: verifikasi part, style, footer, field, dan footnote.

## CLI dan entry point

`pyproject.toml` mendaftarkan `autooffice = "autooffice.cli.main:main"` dan
`autooffice-pandoc-filter = "autooffice.docx.filter.__main__:main"`. Perintah
pengguna:

```bash
uv run --project <repo> autooffice check <input>
uv run --project <repo> autooffice build <input> --target <targets> [opsi]
uv run --project <repo> autooffice doctor [opsi]
```

Entry point filter dipanggil Pandoc, bukan pengguna. Kontrak CLI ada di
[contracts/cli.md](../contracts/cli.md).

## Platform

| Platform | DOCX | PPTX | Slides |
| --- | --- | --- | --- |
| Windows | ya | ya | ya dengan Google OAuth |
| Linux/macOS | ya | ya | ya dengan Google OAuth |
| Android atau viewer tanpa Arial | ya | ya, dengan substitusi font | ya dengan Google OAuth |

Tidak ada dependensi Office, COM, atau `pywin32`. Deck memerlukan
`AUTOOFFICE_PLANTUML` (jar) dan Java 21 dari `AUTOOFFICE_JAVA` tanpa fallback
`PATH` untuk diagram; DOCX punya fallback sesuai kontraknya. Tidak ada
kebutuhan Node.js, Chromium, atau Graphviz. Arial umumnya tersedia di Windows
dan macOS; lingkungan tanpa Arial dapat memakai Liberation Sans atau font
substitusi lain.
