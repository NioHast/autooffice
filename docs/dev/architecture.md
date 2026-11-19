# Arsitektur

AutoOffice memisahkan naskah, tampilan visual, dan orkestrasi menjadi dua
pipeline: DOCX dari Markdown dan PPTX/Slides dari YAML. Satu `document.md` atau
satu `deck.yaml` adalah sumber konten. Tampilan DOCX berasal dari
`reference.docx`; layout dan theme deck berasal dari data paket.

## Lapisan

| Lapisan | Lokasi | Tanggung jawab | Tidak boleh berisi |
| --- | --- | --- | --- |
| Konten DOCX | `document.md`, `references.bib`, `terms.txt`, `gambar/` | Teks, sitasi, glosarium, dan aset | Margin, font, field Word |
| Visual DOCX | `src/autooffice/docx/data/formats/undip-msi/reference.docx` | Style, numbering, ukuran halaman, margin, footer | Teks naskah, urutan bab |
| Engine DOCX | `src/autooffice/docx/` | Validasi, PlantUML, filter AST, package pass, manifest | Teks naskah, nilai visual duplikat |
| Konten deck | `deck.yaml`, `transcripts.md`, `assets/`, `diagrams/` | Meta, slide, block, aset, transkrip | Token warna, preset layout, kode renderer |
| Pipeline deck | `src/autooffice/deck/`, `src/autooffice/design/` | Compiler DeckIR, layout, copy checker, renderer, chart, media PlantUML, transkrip | Teks naskah DOCX, aturan format Word |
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
Rincian pipeline ada di [docx-engine.md](docx-engine.md).

## Alur deck

```text
deck.yaml + transcripts.md
  |
  +-- compile              schema, key, DeckIR, coverage plan
  +-- design               theme, token Arial, kontras
  +-- layout               preset atau custom rows, overflow, grid 12 kolom
  +-- copy checker         aturan prosa dan diagnosis
  +-- media                berkas .puml menjadi PNG PlantUML
  +-- render PPTX          native shape, table, chart, image, notes
  +-- slides               sinkronisasi Google Slides
```

Renderer menulis family `Arial` tanpa embedding font. Layout diukur dengan
Liberation Sans yang metrik-kompatibel Arial. Target `pptx` adalah jalur
offline yang berjalan di semua platform. Target `slides` memerlukan extra
`google` dan kredensial OAuth; mode sync `pull`, `diff`, dan `apply` juga
memerlukan state yang valid. Kontrak renderer dan Google ada di
[contracts/README.md](../contracts/README.md).

## Invariant utama

1. **Satu sumber konten.** Hanya `document.md` atau `deck.yaml` dan asetnya
   yang menjadi sumber. DOCX, PPTX, dan Slides adalah artefak. PDF adalah
   hasil ekspor manual pengguna, bukan artefak build.
2. **Satu sumber visual DOCX.** `reference.docx` dibangun oleh
   `tools/reference/build.py`; kode tidak menyalin nilai style ke filter.
3. **Satu load dan satu save DOCX.** `DocumentPackage` dimuat sekali setelah
   Pandoc dan disimpan sekali secara atomik.
4. **Filter murni.** Transformasi AST tidak membuka berkas, tidak menulis
   berkas, dan hanya menulis satu dokumen JSON ke stdout.
5. **Part non-target byte-identik.** Package pass hanya menulis part yang
   dimutasi; part lain dipertahankan apa adanya.
6. **Output default di samping input; `--out` menimpa direktori final.**
   Tanpa `--out`, output pengguna ditulis di samping `document.md` atau
   `deck.yaml`; contoh repo memakai `out/`. `--out DIR` mengganti direktori
   output final lewat `resolve_output_directory` di
   `src/autooffice/cli/outputs.py`, sedangkan state, cache, dan workspace build
   deck tetap di samping input.
7. **Manifest deterministik.** `build.json` memuat path relatif, sha256 nyata,
   versi Pandoc, durasi, dan warnings, tanpa timestamp atau jumlah halaman.
8. **Data paket mandiri.** `reference.docx` dan aset format dibaca dari
   `src/autooffice/docx/data/`; tidak ada fallback ke direktori kerja.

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

Tidak ada dependensi Office, COM, `pywin32`, atau Windows-only. PlantUML
1.2026.10 atau lebih baru dari `AUTOOFFICE_PLANTUML` (jar atau executable)
memerlukan Java 21; `AUTOOFFICE_JAVA` opsional. Tidak ada kebutuhan Node.js,
Chromium, atau Graphviz. Arial umumnya tersedia di Windows dan macOS;
lingkungan tanpa Arial dapat memakai Liberation Sans atau font substitusi lain.
