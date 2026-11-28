# Showcase Deck AutoOffice

`deck.yaml` adalah contoh referensi schema `autooffice.deck/v2`. Deck ini
memakai tema `indigo`, berisi 29 slide, dan menampilkan seluruh 16 layout,
varian wajib, serta komponen author yang didukung engine. Isinya menjelaskan
cara kerja deck v2, bukan data bisnis.

## Render gambar

Sumber diagram berada di `figures/src/` dan PNG hasil render berada di
`figures/out/`; manifest `figures/figures.json` mencatat hash keduanya. Render
gambar sebelum build dari akar repo:

```bash
export AUTOOFFICE_PLANTUML=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/plantuml.jar
export AUTOOFFICE_JAVA=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/jre/bin/java.exe
uv run python tools/figures/build.py --root examples/showcase-deck --render
uv run python tools/figures/build.py --root examples/showcase-deck --check
```

Perintah `--check` memeriksa manifest dan hash tanpa merender; `--strict` juga
membandingkan byte PNG dengan hasil render baru.

## Perintah build

Jalankan dari akar repo:

```bash
uv run autooffice check examples/showcase-deck/deck.yaml
uv run autooffice build examples/showcase-deck/deck.yaml --target pptx
uv run autooffice build examples/showcase-deck/deck.yaml --target pptx \
  --theme hitam --out C:/Users/nioha/AppData/Local/Temp/opencode/showcase-hitam
```

Output indigo ditulis ke `examples/showcase-deck/out/deck.pptx` dengan manifest
`examples/showcase-deck/out/build.json`. Build `--theme hitam` pada contoh di
atas memakai direktori output terpisah agar output indigo tetap utuh.

## Peta slide

| Slide | Layout | Varian | Komponen |
|---|---|---|---|
| s01 | `cover` | Lengkap: kicker, subtitle, author, role, summary | text, metric |
| s02 | `cover` | Minimal: title dan author | text |
| s03 | `toc` | Tiga grup dan lead | text, bullets |
| s04 | `content` | Lead dan note | text, bullets |
| s05 | `content` | Tanpa lead dan tanpa note | text, bullets |
| s06 | `background` | Kicker, lead, tiga point ber-heading | text |
| s07 | `flow` | Empat step ber-heading | text |
| s08 | `kpi` | Empat metrik, satu `status: success` | metric, text |
| s09 | `kpi` | Satu metrik, `status: neutral` | metric, text |
| s10 | `table` | Dua kolom, `size: l` | table, text |
| s11 | `table` | Enam kolom, `size: s`, `emphasis_column: 5` | table, text |
| s12 | `table` | Tiga kolom, `size: m` | table, text |
| s13 | `chart` | Bar vertikal, satu seri | chart, text |
| s14 | `chart` | Line, dua seri, lima kategori | chart, text |
| s15 | `chart` | Donut, satu seri, legend empat item | chart, text |
| s16 | `chart-split` | Bar horizontal dan `text1` | chart, text |
| s17 | `diagram` | Gambar PNG `figures/out/01-authoring-flow.png` dari sumber PlantUML | image, text |
| s18 | `prose` | Lead dan math inline | text, math |
| s19 | `prose` | Tanpa lead | text |
| s20 | `prose` | Blok `{kind: code}` | code, text |
| s21 | `prose` | Blok `{kind: quote}` dengan `source` | quote, text |
| s22 | `image-full` | Subtitle dan credit | image, text |
| s23 | `image-full` | Subtitle tanpa credit | image, text |
| s24 | `image-split` | Gambar di kanan, body di kiri | image, text |
| s25 | `comparison` | Dua panel dan note | text, bullets |
| s26 | `comparison` | Dua panel tanpa note | text, bullets |
| s27 | `matrix` | Empat kuadran | text |
| s28 | `toc` | Satu grup, tanpa lead | text, bullets |
| s29 | `closing` | Lead, contact, dan note | text |

## Cakupan

- 16 layout unik: `cover`, `toc`, `content`, `background`, `flow`, `kpi`,
  `table`, `chart`, `diagram`, `closing`, `prose`, `image-full`, `image-split`,
  `chart-split`, `comparison`, dan `matrix`.
- Cover lengkap dan minimal; toc tiga grup dan satu grup.
- KPI empat metrik dan satu metrik.
- Content dengan lead dan note, serta tanpa keduanya.
- Tabel dua kolom, enam kolom dengan `emphasis_column`, dan tiga kolom; ukuran
  `s`, `m`, dan `l` masing-masing muncul.
- Chart bar vertikal, bar horizontal, line, dan donut.
- Image-full dengan credit dan tanpa credit; image-split memakai gambar dan
  teks.
- Comparison dengan note dan tanpa note.
- Prose dengan lead dan tanpa lead; blok code dan quote memakai area `body`.

Komponen author yang dipakai:

| Komponen | Jumlah | Slide |
|---|---:|---|
| text | 96 field | Semua slide |
| bullets | 10 blok | s03, s04, s05, s25, s26, s28 |
| metric | 6 | s01, s08, s09 |
| table | 3 | s10, s11, s12 |
| chart | 4 | s13, s14, s15, s16 |
| image | 4 | s17, s22, s23, s24 |
| code | 1 | s20 |
| quote | 1 | s21 |
| math inline | 1 ekspresi | s18 |

Contoh code berisi 9 baris YAML, memakai spasi, dan tidak memakai field
`language`. Contoh quote memakai satu kalimat dan `source`. Math pada s18
memakai ekspresi sederhana `$a^2 + b^2 = c^2$`.

## Aset

| Berkas | Alt | Slide | Sumber |
|---|---|---|---|
| `assets/nature.jpg` | Danau dan hutan hijau di bawah langit cerah | s22 | Unsplash via Lorem Picsum |
| `assets/architecture.jpg` | Istana di atas lembah hutan dengan langit biru | s23 | Unsplash via Lorem Picsum |
| `assets/workspace.jpg` | Meja kerja dengan laptop, ponsel, buku catatan, dan kopi | s24 | Unsplash via Lorem Picsum |

| Diagram | Slide | Alt | Sumber |
|---|---|---|---|
| `figures/out/01-authoring-flow.png` | s17 | Diagram alur authoring deck dari tulis YAML, check, build, sampai verifikasi output | `figures/src/01-authoring-flow.puml` |

Semua gambar dan diagram wajib memiliki alt deskriptif. Sumber diagram PlantUML
berada di `figures/src/` dan dirender menjadi PNG di `figures/out/` oleh
`tools/figures/build.py`; build deck hanya memasang PNG tersebut.

## Verifikasi

Build indigo dijalankan dua kali dengan hasil hash yang sama:

```text
output_sha256: 164b731ca12bfee28132730aa036fc8e17581c1bda7aa2aed51e787fd2f9bdb5
warnings: []
slide: 29
```

Build tema kedua juga berhasil:

```text
theme: hitam
output_sha256: 3da6e52608a448e92ad56a5f8e133169e4e9122cb92c502557f08426c299e3c1
warnings: []
slide: 29
```
