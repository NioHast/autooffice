# Arsitektur

AutoOffice memisahkan naskah, tampilan visual, dan orkestrasi menjadi dua
pipeline: DOCX dari Markdown dan PPTX/Slides dari YAML. Satu `document.md` atau
satu `deck.yaml` adalah sumber konten. Tampilan DOCX berasal dari
`reference.docx`; tampilan deck berasal dari spec template dan design token.

## Daftar Isi

- [Lapisan](#lapisan)
- [Alur DOCX](#alur-docx)
- [Alur deck](#alur-deck)
- [Konsep deck](#konsep-deck)
- [Layout dan desain](#layout-dan-desain)
- [Batas verifikasi](#batas-verifikasi)
- [Invariant utama](#invariant-utama)
- [Package DOCX](#package-docx)
- [CLI dan entry point](#cli-dan-entry-point)
- [Platform](#platform)

## Lapisan

| Lapisan | Lokasi | Tanggung jawab | Tidak boleh berisi |
| --- | --- | --- | --- |
| Konten DOCX | `document.md`, `references.bib`, `terms.txt`, `figures/src/`, `figures/out/`, `gambar/` | Teks, sitasi, glosarium, dan aset gambar | Margin, font, field Word |
| Visual DOCX | `src/autooffice/docx/data/formats/undip-msi/reference.docx` | Style, numbering, ukuran halaman, margin, footer | Teks naskah, urutan bab |
| Engine DOCX | `src/autooffice/docx/` | Validasi aset, filter AST, package pass, manifest | Teks naskah, nilai visual duplikat |
| Konten deck | `deck.yaml`, `copy.yaml`, `transcripts.md`, `assets/`, `figures/src/`, `figures/out/` | Meta, slide, slot, aset, transkrip | Token warna, geometri, kode renderer |
| Template deck | `src/autooffice/deck/data/`, `src/autooffice/deck/template/` | Spec layout, template PPTX, hash, kontrak placeholder | Teks naskah DOCX |
| Engine deck | `src/autooffice/deck/` | Schema, IR, copy checker, binder Aspose, verifier, media, Slides, transkrip | Teks naskah DOCX, aturan format Word |
| Design deck | `src/autooffice/design/`, `tools/deck_template/` | Token, theme, kontras, generator template | Isi deck, data bisnis |
| Permukaan CLI | `src/autooffice/cli/` | Target, output, check, doctor, orkestrasi domain | Logika XML atau renderer |

## Alur DOCX

```text
document.md
  |
  +-- validate             front matter, caption, alt text, urutan heading
  +-- validate_image_assets PNG/JPEG, path aset, fence plantuml ditolak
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

Tidak ada Word, COM, atau aplikasi Office pada build. Field `TOC`, `SEQ`,
`TC`, dan `PAGE` ditulis sebagai field native beserta instruksinya, tetapi
hasilnya diisi Word saat update manual; tidak ada `w:updateFields`. Nilai yang
tampil sebelum update adalah cache build. Daftar `TOC \c` kosong sampai
`TableOfFigures.Update` (References -> Update Table) dijalankan; `Fields.Update`
saja tidak cukup. Angka bab caption ditulis Arab saat build, bukan field. PDF
diekspor manual.

## Alur deck

```text
deck.yaml + copy.yaml + transcripts.md + assets/ + figures/out/
  |
  +-- schema v2           loader strict, slot, batas chart/tabel, math
  +-- DeckIR              IR immutable tanpa key teks
  +-- copy + transcript   error menghentikan sebelum render
  +-- template contract   layout, placeholder, hash, dua theme
  +-- Aspose binder       clone layout, isi slot, objek native
  +-- media + math        gambar PNG/JPEG, OMML lewat Pandoc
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

## Konsep deck

`DeckIR` adalah objek immutable yang dibaca copy checker, binder, dan verifier.
Isinya schema, meta, theme, dan tuple `SlideIR`; setiap `SlideIR` membawa
`slide_id`, layout, urutan, block, dan notes. `BlockIR` membawa nama area,
jenis renderer, payload, dan chart opsional. Identitas chart memakai
`<slide_id>.<slot>`; tidak ada compiler teks, `KeyManifest`, binding, atau
`LayoutPlan`.

Geometri berasal dari template. Spec v2 menyimpan row berbobot dan area bernama;
generator menghitung koordinat dari token, lalu binder meng-clone slide layout,
mengisi placeholder, mengganti media dengan objek native, dan menghapus slide
template. Binder tidak membuat shape area baru dan tidak menghitung ulang posisi.
Kapasitas tabel, code, dan quote diperiksa terhadap tinggi area; detail rumus dan
`DECK-FIT` adalah milik [kontrak layout](../contracts/layout-spec.md) dan
[kontrak block](../contracts/block-spec.md).

Copy checker dan transkrip berjalan sebelum render. Tiga rule copy aktif adalah
`banned_phrases`, `dash`, dan `sentence_length`; error menghentikan build.
Transkrip opsional diparse per `slide_id` dan disalin ke output bila build PPTX
berhasil. Aturan editorial yang tidak bisa diperiksa mesin ada di
[aturan menulis](../user/writing-rules.md).

Math mengikuti aturan field di
[skema deck](../contracts/deck-schema.md#teks-dan-math); hanya field teks yang
memproses LaTeX. PPTX mengubah LaTeX
menjadi OMML lewat Pandoc; Slides merender PNG lewat matplotlib dan memakai teks
polos bila render gagal. Gambar dan diagram disimpan sebagai PNG/JPEG di
`figures/out/`, divalidasi sebelum render, dan tetap gambar di Slides. PlantUML
dan matplotlib adalah alat authoring di luar engine; lihat
[panduan figures](../user/figures.md). Target Slides
adalah push satu arah: chart native menjadi linked chart Sheets, math menjadi
PNG, lalu state disimpan. Tidak ada pull, diff, atau apply.

## Layout dan desain

Template memakai kanvas 16:9 dengan grid 12 kolom. Margin, gutter, row gap,
lebar slide, dan tinggi row berasal dari token design, bukan angka author.
Spec v2 menurunkan grup min-one (`toc`, `kpi`) dari penanda area; author hanya
menulis nama area. Tidak ada absolute positioning, `rows`/`areas` author,
`span`, atau layout `custom`. Daftar layout, area, placeholder, dan aturan
kapasitas ada di [kontrak layout](../contracts/layout-spec.md) dan spec
template.

Token dan theme dibaca lewat `resolve_theme(name)` menjadi `Theme` immutable.
Generator template memakai token untuk grid, tipografi, warna, dan placeholder;
binder mempertahankan format dari template. Hanya ada theme `indigo` dan
`hitam`, keduanya mode light. Deck memakai Arial tanpa embedding; Liberation
Sans dibundel hanya untuk mengukur tabel. Kontras teks minimal 4.5:1, teks besar
dan seri chart minimal 3:1. Detail token, known gap, dan bukti test ada di
[kontrak design token](../contracts/design-token.md).

## Batas verifikasi

- Google Slides live belum diverifikasi di gate repo; test memakai fake client.
- Buka PowerPoint manual dan pixel diff bukan gate otomatis. Verifikasi visual
  dan mutation testing bersifat manual; lihat [kualitas manual](quality.md).
- Warna chart per seri, overflow teks umum, dan substitusi font di lingkungan
  tanpa Arial belum diverifikasi visual.
- Verifier memeriksa struktur PPTX, placeholder, tabel, picture alt, chart,
  notes, math, dan jumlah part chart/workbook; path absolut di seluruh part PPTX
  belum diperiksa.
- Operasi pasca-render terbatas pada injeksi OMML, penyembunyian legend chart,
  normalisasi paket, dan verifikasi.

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
- `fields.py`: penulis dan pembaca field `TOC`, `SEQ`, `TC`, `PAGE`.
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

Tidak ada dependensi Office, COM, atau `pywin32`. Build DOCX dan deck tidak
memerlukan Java atau PlantUML; PlantUML/matplotlib hanya dipakai saat authoring
figures di luar engine. Tidak ada kebutuhan Node.js, Chromium, atau Graphviz.
Arial umumnya tersedia di Windows dan macOS; lingkungan tanpa Arial dapat
memakai Liberation Sans atau font substitusi lain.
