# Demo Deck AutoOffice

`deck.yaml` adalah satu-satunya contoh deck yang didukung. Berkas ini memakai
schema `autooffice.deck/v2`, berisi 30 slide dengan tema `indigo`, dan
menampilkan 17 dari 20 layout, varian wajib, serta komponen author yang
didukung engine. Layout `cards-3`, `cards-2`, dan `image-split-cards` tidak
dipakai demo ini. Semua slide memakai
kicker; field `note` menjadi speaker notes, bukan bar di kanvas. Isinya
menjelaskan cara kerja deck v2, bukan data bisnis.

Seluruh isi, aset, dan figure berada di satu folder `examples/demo-deck`; tidak
ada deck kedua.

## Render gambar

Sumber diagram berada di `figures/src/` dan PNG hasil render berada di
`figures/out/`; manifest `figures/figures.json` mencatat hash keduanya. Render
gambar sebelum build dari akar repo:

Sesuaikan `PLANTUML_JAR`/`JAVA_BIN` dengan lokasi instalasi masing-masing.

```bash
export AUTOOFFICE_PLANTUML="$PLANTUML_JAR"
export AUTOOFFICE_JAVA="$JAVA_BIN"
uv run python tools/figures/build.py --root examples/demo-deck --render
uv run python tools/figures/build.py --root examples/demo-deck --check
```

Perintah `--check` memeriksa manifest dan hash tanpa merender; `--strict` juga
membandingkan byte PNG dengan hasil render baru.

## Perintah build

Jalankan dari akar repo:

```bash
uv run autooffice check examples/demo-deck/deck.yaml
uv run autooffice build examples/demo-deck/deck.yaml --target pptx
uv run autooffice build examples/demo-deck/deck.yaml --theme hitam --target pptx --out out-hitam
```

Output indigo ditulis ke `examples/demo-deck/out/deck.pptx` dengan manifest
`examples/demo-deck/out/build.json`. Build `--theme hitam` pada contoh di atas
memakai direktori output terpisah agar output indigo tetap utuh.

## Peta slide

| Slide | Layout | Varian | Komponen |
|---|---|---|---|
| s01 | `cover` | Lengkap: subtitle, author, role | text |
| s02 | `cover` | Minimal: title dan author | text |
| s03 | `toc` | Tiga grup bernomor | text, toc_group |
| s04 | `content` | Butir dan speaker notes | text, bullets, notes |
| s05 | `content` | Tanpa speaker notes | text, bullets |
| s06 | `background` | Kicker dan tiga point ber-heading | text |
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
| s18 | `prose` | Math inline | text, math |
| s19 | `prose` | Satu paragraf | text |
| s20 | `prose` | Blok `{kind: code}` | code, text |
| s21 | `prose` | Blok `{kind: quote}` dengan `source` | quote, text |
| s22 | `image-full` | Gambar dan credit | image, text |
| s23 | `image-full` | Gambar tanpa credit | image, text |
| s24 | `image-split` | Gambar di kanan, body di kiri | image, text |
| s25 | `comparison` | Dua panel dan speaker notes | text, bullets, notes |
| s26 | `comparison` | Dua panel tanpa speaker notes | text, bullets |
| s27 | `matrix` | Empat kuadran | text |
| s28 | `toc` | Satu grup bernomor | text, toc_group |
| s29 | `list` | Tujuh butir bernomor | text, list_items |
| s30 | `closing` | Contact dan speaker notes | text, notes |

## Cakupan

- 17 layout unik: `cover`, `toc`, `content`, `background`, `flow`, `kpi`,
  `table`, `chart`, `diagram`, `closing`, `prose`, `image-full`, `image-split`,
  `chart-split`, `comparison`, `matrix`, dan `list`. Layout `cards-3`,
  `cards-2`, dan `image-split-cards` dicakup test layout, bukan demo.
- Cover lengkap dan minimal; toc tiga grup dan satu grup bernomor; list
  dengan tujuh butir.
- KPI empat metrik dan satu metrik.
- Content dengan speaker notes dan tanpa speaker notes; semua slide memakai
  kicker.
- Tabel dua kolom, enam kolom dengan `emphasis_column`, dan tiga kolom; ukuran
  `s`, `m`, dan `l` masing-masing muncul.
- Chart bar vertikal, bar horizontal, line, dan donut.
- Image-full dengan credit dan tanpa credit; image-split memakai gambar dan
  teks.
- Comparison dengan speaker notes dan tanpa speaker notes.
- Prose satu paragraf; blok code dan quote memakai area `body`.

Komponen author yang dipakai:

| Komponen | Jumlah | Slide |
|---|---:|---|
| text | 89 field | Semua slide |
| notes | 17 field | s04, s08–s16, s18–s21, s25, s27, s30 |
| bullets | 6 blok | s04, s05, s25, s26 |
| toc_group | 4 grup | s03, s28 |
| list_items | 1 slide | s29 |
| metric | 5 | s08, s09 |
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

## Transkrip dan copy

Deck ini tidak menyertakan `transcripts.md` statis. Transkrip bersifat opsional;
bila berkas itu ada di folder deck, build menyalinnya ke
`out/deck.transcript.md`. Berkas lama tidak disertakan karena tidak sesuai
dengan isi deck saat ini.

`copy.yaml` dipertahankan dan tetap dijalankan oleh `autooffice check` untuk
teks deck ini. Severity rule tidak diturunkan.

## Verifikasi

Build indigo dijalankan dua kali dengan hasil hash yang sama:

```text
output_sha256: 7623611e6e475e4dedf8a6bd1c752033902d71b29b726353dee8adedc78ddb75
warnings: []
slide: 30
```

Build tema kedua juga berhasil:

```text
theme: hitam
output_sha256: 356abbfee2a2cc2526367c36110f9a9dfaafbd06101349952a24f1d82ff691d5
warnings: []
slide: 30
```
