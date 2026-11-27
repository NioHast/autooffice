# Kontrak Renderer PPTX

Kontrak ini membekukan input, output, dan larangan renderer PPTX. Renderer
membuka template theme, meng-clone slide layout, dan mengisi area bernama
dengan `DeckIR`. Penulisan PPTX memakai Aspose.Slides FOSS; verifikasi output
memakai `python-pptx` dan `lxml`. Renderer tidak membaca YAML, file token, atau
`LayoutPlan`, dan tidak membuat shape area baru.

Status: aktif, schema `autooffice.deck/v2`.
Sumber: `src/autooffice/deck/render/build.py`,
`src/autooffice/deck/render/binder.py`,
`src/autooffice/deck/render/capacity.py`,
`src/autooffice/deck/verify/output.py`, dan
`src/autooffice/deck/template/contract.py`.

## Daftar Isi

- [Input dan output](#input-dan-output)
- [Alur render](#alur-render)
- [Objek native](#objek-native)
- [Alt text](#alt-text)
- [Math dan diagram](#math-dan-diagram)
- [Font dan ukuran](#font-dan-ukuran)
- [Determinisme dan manifest](#determinisme-dan-manifest)
- [Staging Slides](#staging-slides)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Input dan output

Input satu build:

```python
from pathlib import Path

from autooffice.deck.model.ir import DeckIR
from autooffice.design.theme import Theme


def build(deck: DeckIR, theme: Theme, source_dir: Path, output: Path) -> None:
    """Ilustrasi batas input; implementasi ada di build_deck."""
```

- `DeckIR` tervalidasi.
- `Theme` hasil `resolve_theme` (`indigo` atau `hitam`).
- Template PPTX package data untuk theme tersebut.
- Folder deck untuk aset gambar dan diagram.
- Path output PPTX.

Output:

- PPTX native tanpa slide template asli.
- Manifest `build.json` di direktori output.
- Salinan `<stem>.transcript.md` bila transkrip ada dan build PPTX berhasil.
- Kegagalan **DECK-FIT** bila kapasitas tabel, code, atau quote melebihi
  tinggi area; tidak ada warning diam untuk kasus ini. Semua overflow tabel,
  termasuk varian default `m`, harus gagal sebelum output final ditulis.
  `check` dan `--dry-run` tidak menghitung kapasitas; **DECK-FIT** baru muncul
  saat build.
- Warning untuk math Slides yang gagal dirender.

## Alur render

1. `load_deck` memvalidasi YAML dan membentuk `DeckIR`; error schema memakai
   `DECK-SCHEMA`/`DECK-YAML`.
2. `require_valid_deck` menjalankan validasi input dengan urutan tetap:
   kontrak template (termasuk `grid.columns` sama dengan token theme dan
   placeholder), copy checker, transcript, lalu aset. Aset yang hilang
   menggagalkan build sebelum direktori output/workspace dibuat.
3. Setelah validasi lolos, `build_deck` membuat direktori output dan workspace
   `.<stem>-*`.
4. `AsposeBinder.open` membuka template dan memetakan 16 slide layout.
5. Untuk setiap slide, binder meng-clone layout, menghapus area yang tidak
   dipakai, mengisi area, mengganti objek media, dan menambahkan notes.
   Binder juga memeriksa kapasitas area tabel, code, dan quote; bila melebihi,
   build gagal dengan **DECK-FIT** sebelum output final ditulis. Pemeriksaan
   ini mencakup tabel varian `s`/`m`/`l` dan tabel tanpa `size` (default `m`).
6. Binder menyimpan draft PPTX. Slide template asli dihapus dari presentasi.
7. Bila ada math, `inject_math` mengonversi LaTeX ke OMML lewat Pandoc.
8. `normalize_package` menulis ulang ZIP dengan timestamp tetap dan metadata
   inti yang deterministik.
9. `verify_output` memeriksa output terhadap `DeckIR`.
10. Output dipindahkan secara atomik, lalu manifest ditulis.

## Objek native

- Teks dan bullet: paragraf pada placeholder template, mempertahankan format
  run dari template.
- Metric: dua placeholder, nilai dan label.
- Tabel: `add_table` Aspose pada rect area; header `columns`, `firstRow=True`,
  zebra, border, padding, emphasis, dan ukuran/tinggi baris dari varian
  `size` (`s`, `m`, `l`) serta token.
- Chart: chart native Aspose pada rect area. Tipe mengikuti `kind`/`orientation`;
  data ditulis ke workbook chart tertanam. Warna per seri tidak ditetapkan oleh
  binder FOSS.
- Gambar: picture pada rect contain, WebP dinormalisasi ke PNG.
- Diagram: PNG dari PlantUML sebagai picture.
- Code dan quote: teks pada shape area yang sudah ada di template. Binder tidak
  membuat card, shape latar, atau shape dekoratif baru; ukuran dan line-height
  berasal dari token/theme. Code memakai wrap mati dan hanya memuat `text`;
  quote memakai wrap aktif dan menambahkan baris `source` dengan ukuran
  caption. Math tidak diproses pada code atau quote, dan `$...$` tidak perlu
  di-escape di keduanya.
- Notes: notes slide berisi teks persis dari `SlideIR.notes`.
- Area yang sudah diisi diganti nama menjadi nama area tanpa `ph_`. Area yang
  tidak dipakai dihapus.

## Alt text

- Chart: `chart.alt` ditulis ke `descr` shape chart.
- Gambar: `image.alt` ditulis ke `descr` picture.
- Diagram: `diagram.alt` ditulis ke `descr` picture.
- Verifier membandingkan `descr` dengan alt IR dan menolak perbedaan.
- Math Slides memakai teks LaTeX tanpa delimiter sebagai alt PNG.
- Alt bukan judul slide dan bukan nama placeholder.

## Math dan diagram

- Math hanya diproses dari teks, bullet, metric, dan `point`/`step`. Math tidak
  diproses pada sel tabel, field chart, notes, transcript, code, atau quote;
  teks code dan quote disimpan literal.
- PPTX: Pandoc mengubah LaTeX menjadi elemen `a14:m`/`m:oMath`, lalu
  `inject_math` menyisipkannya ke shape. Pandoc harus tersedia di `PATH`;
  kegagalan menjadi `DECK-RENDER`.
- Verifier memeriksa elemen math pada paket.
- Diagram: PlantUML dan Java 21, `-pipe`, `-secure`, serta environment
  `AUTOOFFICE_PLANTUML`/`AUTOOFFICE_JAVA`. Versi 1.2026.10 adalah acuan
  dokumentasi, bukan pemeriksaan runtime. Output divalidasi sebagai PNG sebelum
  disematkan.
- Tidak ada fallback diagram kosong atau shape pengganti.

## Font dan ukuran

- Template memakai family Arial dan tidak menanam font.
- Ukuran, bobot, tracking, line-height, dan tinggi baris tabel per varian
  berasal dari template/token. Varian tabel `s`/`m`/`l` memakai teks 13/15/17 pt
  dan default `m` 15 pt.
- Binder mengukur kapasitas tabel dengan metrik Liberation Sans, lebar kolom
  proporsional, padding token, wrap sel, dan tinggi baris varian.
  `tinggi minimum = Σ baris × tinggi varian + header`; tinggi aktual per baris
  = `max(tinggi varian, hasil ukur wrap sel)`. Token panjang tanpa spasi dihitung
  `ceil(lebar_token / lebar_kolom)`. Header ikut dihitung dan semua varian
  memakai pemeriksaan yang sama.
- Code diukur dengan metrik monospace 0,6 em: wrap dimatikan dan setiap baris
  wajib ≤ `floor(lebar_shape / (0,6 em × size))`. Karakter lebar (CJK)
  dihitung 2; tab ditolak `DECK-SCHEMA` dan indentasi memakai spasi. Quote
  diukur dengan estimasi 0,5 em dan wrap aktif; kapasitas per baris =
  `floor(lebar_shape / (0,5 em × size))`, karakter lebar dihitung 2, dan baris
  `source` ikut dihitung. Keduanya estimasi konservatif, bukan pengukuran font
  runtime; font tidak di-embed.
- Tidak ada autofit, shrink, ellipsis, atau perubahan ukuran font otomatis.
- Teks umum yang lebih panjang dari rect dapat meluber; engine tidak
  memperbaikinya diam-diam. Semua overflow tabel, code, dan quote gagal dengan
  **DECK-FIT** saat build, sebelum output final ditulis. `check` dan
  `--dry-run` tidak menghitung kapasitas.

## Determinisme dan manifest

- Input yang sama, template yang sama, dan theme yang sama menghasilkan layout
  dan isi yang sama.
- ZIP output memakai timestamp tetap; metadata `core.xml` dinormalisasi.
- Workbook chart tertanam dinormalisasi timestamp-nya.
- Manifest `build.json` memuat schema build, hash input/output/template, theme,
  daftar warning, dan durasi. Manifest tidak memuat timestamp absolut atau path
  checkout.
- Verifier memeriksa jumlah slide, tidak ada placeholder/teks contoh, tabel,
  picture, chart, notes, math, dan jumlah part chart/workbook.

## Staging Slides

Variant Slides dibentuk dari PPTX native, bukan dari binder kedua:

- Chart native diganti rectangle `autooffice-chart:<slide_id>.<slot>` pada rect
  yang sama; alt tetap.
- Shape yang memuat math diganti PNG math pada rect contain; alt memakai teks
  tanpa delimiter.
- Part chart dan workbook tertanam dilepas.
- Publisher meng-upload staging, preflight placeholder, membuat linked chart,
  lalu menghapus placeholder.

## Invariant

- Renderer tidak membaca YAML atau menghitung ulang geometri.
- Renderer tidak menciptakan teks, label, angka, atau caption.
- Renderer tidak membuat shape area baru; area code, quote, tabel, chart,
  gambar, dan diagram sudah ada di template.
- Semua 16 layout berasal dari template; layout asing ditolak.
- Tidak ada placeholder `ph_*` atau teks contoh pada output final.
- Tabel dan chart tetap native; chart bukan gambar.
- Alt chart, gambar, dan diagram sama dengan IR.
- Notes sama dengan IR.
- Kapasitas tabel, code, dan quote yang melebihi area menghasilkan
  **DECK-FIT**, termasuk tabel default `m`; tidak ada warning yang tetap
  menulis output final. `TableFit.overflows` tidak ada dan tidak ada jalur
  warning kapasitas terpisah.
- Tidak ada `p:timing` atau `p:transition`.
- Operasi pasca-render terbatas pada injeksi OMML, penyembunyian legend chart,
  normalisasi paket/workbook, dan verifikasi. Tidak ada klaim bahwa output
  ditulis satu kali tanpa patch.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Template 16 layout dan placeholder. | `tests/deck/test_template_contract.py`, `tools/quality/check_deck_template.py` |
| Teks, bullet, metric, dan notes. | `tests/deck/test_build.py`, `tests/deck/test_binder_text.py` |
| Tabel native, header, zebra, emphasis, varian `size`, dan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py` |
| Code memakai wrap mati dan batas karakter; quote memakai wrap dan estimasi baris. | `tests/deck/test_components.py` |
| Token panjang tabel, karakter lebar code/quote, dan tab pada code mengikuti aturan kapasitas. | `tests/deck/test_components.py`, `tests/deck/test_schema.py` |
| Code dan quote lolos build dan verifier lewat YAML end-to-end. | `tests/deck/test_build.py` |
| Chart native, data, alt, legend, unit. | `tests/deck/test_chart.py`, `tests/deck/test_verify_output_edges.py` |
| Gambar dan diagram alt. | `tests/deck/test_build.py`, `tests/deck/test_plantuml.py` |
| Math OMML. | `tests/deck/test_math.py` |
| Determinisme paket dan manifest. | `tests/deck/test_packaging.py` |
| Verifier menolak sisa placeholder/teks contoh. | `tests/deck/test_verify_output_edges.py` |
