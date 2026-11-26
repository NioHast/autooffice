# Kontrak Renderer PPTX

Kontrak ini membekukan input, output, dan larangan renderer PPTX. Renderer
membuka template theme, meng-clone slide layout, dan mengisi placeholder
dengan `DeckIR`. Penulisan PPTX memakai Aspose.Slides FOSS; verifikasi output
memakai `python-pptx` dan `lxml`. Renderer tidak membaca YAML, file token, atau
`LayoutPlan`.

Status: aktif, schema `autooffice.deck/v2`.
Sumber: `src/autooffice/deck/render/build.py`,
`src/autooffice/deck/render/binder.py`,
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
- Warning untuk tabel yang melebihi placeholder dan math Slides yang gagal
  dirender.

## Alur render

1. `load_deck` memvalidasi YAML dan membentuk `DeckIR`.
2. `require_valid_deck` menjalankan validasi input dengan urutan tetap:
   kontrak template, copy checker, transcript, lalu aset. Aset yang hilang
   menggagalkan build sebelum direktori output/workspace dibuat.
3. Setelah validasi lolos, `build_deck` membuat direktori output dan workspace
   `.<stem>-*`.
4. `AsposeBinder.open` membuka template dan memetakan 16 slide layout.
5. Untuk setiap slide, binder meng-clone layout, menghapus placeholder yang
   tidak dipakai, mengisi slot, mengganti objek media, dan menambahkan notes.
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
- Tabel: `add_table` Aspose pada rect placeholder; header `columns`,
  `firstRow=True`, zebra, border, padding, dan emphasis dari token.
- Chart: chart native Aspose pada rect placeholder. Tipe mengikuti
  `kind`/`orientation`; data ditulis ke workbook chart tertanam. Warna per
  seri tidak ditetapkan oleh binder FOSS.
- Gambar: picture pada rect contain, WebP dinormalisasi ke PNG.
- Diagram: PNG dari PlantUML sebagai picture.
- Notes: notes slide berisi teks persis dari `SlideIR.notes`.
- Placeholder yang sudah diisi diganti nama menjadi nama slot tanpa `ph_`.
  Placeholder yang tidak dipakai dihapus.

## Alt text

- Chart: `chart.alt` ditulis ke `descr` shape chart.
- Gambar: `image.alt` ditulis ke `descr` picture.
- Diagram: `diagram.alt` ditulis ke `descr` picture.
- Verifier membandingkan `descr` dengan alt IR dan menolak perbedaan.
- Math Slides memakai teks LaTeX tanpa delimiter sebagai alt PNG.
- Alt bukan judul slide dan bukan nama placeholder.

## Math dan diagram

- Math hanya diproses dari teks, bullet, metric, dan `point`/`step`.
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
- Ukuran, bobot, tracking, dan line-height berasal dari template/token.
- Binder hanya mengukur tabel dengan Liberation Sans; pengukuran memakai
  metrik kompatibel Arial.
- Tidak ada autofit, shrink, ellipsis, atau perubahan ukuran font otomatis.
- Teks yang lebih panjang dari rect dapat meluber; engine tidak memperbaikinya
  diam-diam.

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
- Semua 16 layout berasal dari template; layout asing ditolak.
- Tidak ada placeholder `ph_*` atau teks contoh pada output final.
- Tabel dan chart tetap native; chart bukan gambar.
- Alt chart, gambar, dan diagram sama dengan IR.
- Notes sama dengan IR.
- Tidak ada `p:timing` atau `p:transition`.
- Operasi pasca-render terbatas pada injeksi OMML, penyembunyian legend chart,
  normalisasi paket/workbook, dan verifikasi. Tidak ada klaim bahwa output
  ditulis satu kali tanpa patch.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Template 16 layout dan placeholder. | `tests/deck/test_template_contract.py`, `tools/quality/check_deck_template.py` |
| Teks, bullet, metric, dan notes. | `tests/deck/test_build.py`, `tests/deck/test_binder_text.py` |
| Tabel native, header, zebra, emphasis, overflow warning. | `tests/deck/test_build.py` |
| Chart native, data, alt, legend, unit. | `tests/deck/test_chart.py`, `tests/deck/test_verify_output_edges.py` |
| Gambar dan diagram alt. | `tests/deck/test_build.py`, `tests/deck/test_plantuml.py` |
| Math OMML. | `tests/deck/test_math.py` |
| Determinisme paket dan manifest. | `tests/deck/test_packaging.py` |
| Verifier menolak sisa placeholder/teks contoh. | `tests/deck/test_verify_output_edges.py` |
