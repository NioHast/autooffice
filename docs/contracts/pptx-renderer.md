# Kontrak Renderer PPTX

Kontrak ini membekukan input, output, dan larangan renderer PPTX. Renderer
membuka template theme, meng-clone slide layout, dan mengisi area bernama
dengan `DeckIR`. Penulisan PPTX memakai Aspose.Slides FOSS; verifikasi output
memakai `python-pptx` dan `lxml`. Renderer tidak membaca YAML, file token, atau
`LayoutPlan`, dan tidak membuat shape area baru.

Status: aktif, schema `autooffice.deck/v2`. Kind `image` menerima PNG/JPEG;
`kind: diagram` ditolak `DECK-SCHEMA`.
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
- [Math dan gambar](#math-dan-gambar)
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
- Folder deck untuk aset gambar.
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
4. `AsposeBinder.open` membuka template dan memetakan seluruh slide layout.
5. Untuk setiap slide, binder meng-clone layout, menghapus area yang tidak
   dipakai, mengisi area, mengganti objek media, dan menambahkan notes.
   Binder juga memeriksa kapasitas area tabel, code, quote, title kartu, body,
   dan bullets; bila melebihi, build gagal dengan **DECK-FIT** sebelum output
   final ditulis. Pemeriksaan ini mencakup tabel varian `s`/`m`/`l`, tabel
   tanpa `size` (default `m`), title kartu satu baris, serta body/bullets
   kartu dengan line spacing absolut dari token.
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
  header accent bold dengan border bawah accent, kolom pertama body bold,
  zebra, padding per sisi, emphasis, dan tinggi baris header/body dari token.
  Varian `size` (`s`, `m`, `l`) memilih ukuran teks body.
- Chart: chart native Aspose pada rect area. Tipe mengikuti `kind`/`orientation`;
  data ditulis ke workbook chart tertanam. Warna per seri tidak ditetapkan oleh
  binder FOSS.
- Gambar: picture pada rect contain. Hanya PNG/JPEG yang diterima; WebP, SVG,
  dan GIF ditolak. Diagram adalah `image` dengan berkas hasil `figures/out/`.
- Code dan quote: teks pada shape area yang sudah ada di template. Binder tidak
  membuat card, shape latar, atau shape dekoratif baru; ukuran dan line-height
  berasal dari token/theme. Code memakai wrap mati dan hanya memuat `text`;
  quote memakai wrap aktif dan menambahkan baris `source` dengan ukuran
  caption. Math tidak diproses pada code atau quote, dan `$...$` tidak perlu
  di-escape di keduanya.
- Kartu: binder mengisi `cardN_kicker`, `cardN_title`, `cardN_body`,
  `cardN_bullets`, `cardN_metric`, `cardN_metric_label`, dan `cardN_source`
  dari `SlideIR.cards`; shape opsional kosong dihapus. Layout `cards-3` tidak
  memiliki `bullets`; `cards-2` dan `image-split-cards` memilikinya.
  `image-split-cards` hanya memiliki kicker, title, body, dan bullets tanpa
  shape metric, metric label, atau source, serta hanya menerima body atau
  bullets per kartu karena keduanya berbagi satu rect; schema menolak
  kombinasi keduanya. Field kartu literal tanpa math. Body dan bullets
  diperiksa terhadap tinggi shape dengan line spacing absolut dan gagal
  **DECK-FIT** di `slides[N].cards[i].body` atau
  `slides[N].cards[i].bullets` bila meluap.
- Notes: setelah PPTX disimpan, `SlideIR.notes` ditulis ke notes slide dengan
  python-pptx. Teks notes sama persis dengan payload `note`; field `note:
  false` atau yang dihilangkan tidak membuat notes slide. Binder tidak membuat
  shape note di kanvas.
- Area yang sudah diisi diganti nama menjadi nama area tanpa `ph_`. Area yang
  tidak dipakai dihapus.

## Alt text

- Chart: `chart.alt` ditulis ke `descr` shape chart.
- Gambar: `image.alt` ditulis ke `descr` picture. Diagram memakai jalur gambar
  yang sama; tidak ada alt diagram terpisah.
- Verifier membandingkan `descr` dengan alt IR dan menolak perbedaan.
- Math Slides memakai teks LaTeX tanpa delimiter sebagai alt PNG.
- Alt bukan judul slide dan bukan nama placeholder.

## Math dan gambar

- Math hanya diproses dari teks, bullet, metric, dan `point`/`step`. Math tidak
  diproses pada sel tabel, field chart, notes, transcript, code, quote, atau
  field kartu `cards`; teks code, quote, dan kartu disimpan literal.
- PPTX: Pandoc mengubah LaTeX menjadi elemen `a14:m`/`m:oMath`, lalu
  `inject_math` menyisipkannya ke shape. Pandoc harus tersedia di `PATH`;
  kegagalan menjadi `DECK-RENDER`.
- Verifier memeriksa elemen math pada paket.
- Gambar: `image` menerima PNG/JPEG yang sudah dirender; engine tidak
  memakai Java, PlantUML, atau environment authoring figures.
- Tidak ada fallback gambar kosong atau shape pengganti.

## Font dan ukuran

- Template memakai family Arial dan tidak menanam font.
- Ukuran, bobot, tracking, line-height, dan tinggi baris tabel berasal dari
  template/token. Varian tabel `s`/`m`/`l` mengikuti
  [kontrak block](block-spec.md#aturan-per-tipe).
- Binder mengukur kapasitas tabel dengan metrik Liberation Sans, lebar kolom
  proporsional, padding token, wrap sel, dan tinggi baris header/body. Detail
  kapasitas dan **DECK-FIT** mengikuti
  [kontrak layout](layout-spec.md#kapasitas-dan-deck-fit); halaman ini tidak
  menyalin rumus.
- Code memakai wrap mati; quote memakai wrap aktif dan menghitung baris
  `source`. Title kartu wajib satu baris; body dan bullets memakai line spacing
  absolut dan metrik font yang sama dengan estimasi binder. Kapasitas kelimanya
  mengikuti kontrak layout.
- Tidak ada autofit, shrink, ellipsis, atau perubahan ukuran font otomatis.
- Teks umum yang lebih panjang dari area dapat meluber; engine tidak
  memperbaikinya diam-diam. Semua overflow tabel, code, quote, title, body, dan
  bullets kartu gagal dengan **DECK-FIT** saat build, sebelum output final ditulis. `check`
  dan `--dry-run` tidak menghitung kapasitas.

## Determinisme dan manifest

- Input yang sama, template yang sama, dan theme yang sama menghasilkan layout
  dan isi yang sama.
- ZIP output memakai timestamp tetap; metadata `core.xml` dinormalisasi.
- Workbook chart tertanam dinormalisasi timestamp-nya.
- Manifest `build.json` memuat schema build, hash input/output/template, theme,
  daftar warning, dan durasi. Manifest tidak memuat timestamp absolut atau path
  checkout.
- Verifier memeriksa jumlah slide, tidak ada placeholder/teks contoh, tabel,
  picture, chart, notes, math, jumlah surface/judul kartu sesuai layout,
  konsistensi teks dan bullet char kartu dengan IR, serta jumlah part
  chart/workbook.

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
- Renderer tidak menciptakan teks, label, angka, atau caption. Bar cover,
  garis aksen, kartu, dan nomor slide berasal dari template. Tidak ada shape
  catatan di kanvas; `note` menjadi speaker notes.
- Renderer tidak membuat shape area baru; area code, quote, tabel, chart, dan
  gambar sudah ada di template.
- Semua layout berasal dari template; layout asing ditolak.
- Tidak ada placeholder `ph_*` atau teks contoh pada output final.
- Tabel dan chart tetap native; chart bukan gambar.
- Alt chart dan gambar sama dengan IR.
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
| Template layout dan placeholder. | `tests/deck/test_template_contract.py`, `tools/quality/check_deck_template.py` |
| Teks, bullet, metric, dan notes. | `tests/deck/test_build.py`, `tests/deck/test_binder_text.py` |
| Tabel native, header accent, kolom pertama bold, zebra, emphasis, varian `size`, dan DECK-FIT. | `tests/deck/test_build.py`, `tests/deck/test_components.py` |
| Code memakai wrap mati dan batas karakter; quote memakai wrap dan estimasi baris. | `tests/deck/test_components.py` |
| Token panjang tabel, karakter lebar code/quote, dan tab pada code mengikuti aturan kapasitas. | `tests/deck/test_components.py`, `tests/deck/test_schema.py` |
| Code dan quote diverifikasi lewat build dan verifier. | `tests/deck/test_build.py` |
| Chart native, data, alt, legend, unit. | `tests/deck/test_chart.py`, `tests/deck/test_verify_output_edges.py` |
| Gambar alt, termasuk PNG hasil figures. | `tests/deck/test_build.py` |
| Math OMML. | `tests/deck/test_math.py` |
| Determinisme paket dan manifest. | `tests/deck/test_packaging.py` |
| Verifier menolak sisa placeholder/teks contoh. | `tests/deck/test_verify_output_edges.py` |
| Verifier memeriksa jumlah surface/judul, teks, dan bullets kartu terhadap IR. | `tests/deck/test_cards_layout.py`, `tests/deck/test_cards2_layout.py` |
