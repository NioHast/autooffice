# Demo Deck AutoOffice

`deck.yaml` adalah satu-satunya contoh deck yang didukung. Berkas ini memakai
schema `autooffice.deck/v2`, berisi 29 slide dengan tema `indigo`, dan
menampilkan seluruh 16 layout, varian wajib, serta komponen author yang
didukung engine. Isinya menjelaskan cara kerja deck v2, bukan data bisnis.

Deck ini menggantikan demo 26 slide dan deck referensi terpisah yang lama.
Seluruh isi, aset, dan figure kini berada di satu folder `examples/demo-deck`;
tidak ada deck kedua.

## Render gambar

Sumber diagram berada di `figures/src/` dan PNG hasil render berada di
`figures/out/`; manifest `figures/figures.json` mencatat hash keduanya. Render
gambar sebelum build dari akar repo:

```bash
export AUTOOFFICE_PLANTUML=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/plantuml.jar
export AUTOOFFICE_JAVA=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/jre/bin/java.exe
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
uv run autooffice build examples/demo-deck/deck.yaml --target pptx \
  --theme hitam --out C:/Users/nioha/AppData/Local/Temp/opencode/demo-hitam
```

Output indigo ditulis ke `examples/demo-deck/out/deck.pptx` dengan manifest
`examples/demo-deck/out/build.json`. Build `--theme hitam` pada contoh di atas
memakai direktori output terpisah agar output indigo tetap utuh.

## Peta slide

| Slide | Layout | Varian | Komponen |
|---|---|---|---|
| s01 | `cover` | Lengkap: subtitle, author, role | text |
| s02 | `cover` | Minimal: title dan author | text |
| s03 | `toc` | Tiga grup | text, bullets |
| s04 | `content` | Butir dan note | text, bullets |
| s05 | `content` | Tanpa note | text, bullets |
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
| s25 | `comparison` | Dua panel dan note | text, bullets |
| s26 | `comparison` | Dua panel tanpa note | text, bullets |
| s27 | `matrix` | Empat kuadran | text |
| s28 | `toc` | Satu grup | text, bullets |
| s29 | `closing` | Contact dan note | text |

## Cakupan

- 16 layout unik: `cover`, `toc`, `content`, `background`, `flow`, `kpi`,
  `table`, `chart`, `diagram`, `closing`, `prose`, `image-full`, `image-split`,
  `chart-split`, `comparison`, dan `matrix`.
- Cover lengkap dan minimal; toc tiga grup dan satu grup.
- KPI empat metrik dan satu metrik.
- Content dengan note dan tanpa note.
- Tabel dua kolom, enam kolom dengan `emphasis_column`, dan tiga kolom; ukuran
  `s`, `m`, dan `l` masing-masing muncul.
- Chart bar vertikal, bar horizontal, line, dan donut.
- Image-full dengan credit dan tanpa credit; image-split memakai gambar dan
  teks.
- Comparison dengan note dan tanpa note.
- Prose satu paragraf; blok code dan quote memakai area `body`.

Komponen author yang dipakai:

| Komponen | Jumlah | Slide |
|---|---:|---|
| text | 79 field | Semua slide |
| bullets | 10 blok | s03, s04, s05, s25, s26, s28 |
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
`out/deck.transcript.md`. Berkas lama yang masih memuat 26 slide sudah dihapus
karena tidak lagi sesuai dengan 29 slide saat ini.

`copy.yaml` dipertahankan dan tetap dijalankan oleh `autooffice check` untuk
teks deck ini. Severity rule tidak diturunkan.

## Verifikasi

Build indigo dijalankan dua kali dengan hasil hash yang sama:

```text
output_sha256: e1de0423ab94de9e806a9aeec09037905d03ab88f2121a9b5110b3be8a87d93e
warnings: []
slide: 29
```

Build tema kedua juga berhasil:

```text
theme: hitam
output_sha256: 67c5da5da12c14bd79fbec8c68f4bb6bb3ba0f9ecfc406ab603325a062c1e21c
warnings: []
slide: 29
```
