# Menulis Deck YAML

Halaman ini adalah panduan authoring `deck.yaml` schema v2. Contoh utamanya
adalah [demo deck v2](../../examples/demo-deck/README.md): 26 slide, seluruh
16 layout, dan empat tampilan chart. Kontrak normatifnya ada di
[skema deck](../contracts/deck-schema.md),
[spesifikasi block](../contracts/block-spec.md),
[spesifikasi layout](../contracts/layout-spec.md),
[kontrak chart](../contracts/chart-contract.md),
[kontrak PlantUML](../contracts/plantuml.md),
[kontrak copy](../contracts/copy.md), dan
[kontrak transcript](../contracts/transcript.md).

Sumber kebenaran daftar layout dan slot adalah
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml);
sumber kebenaran field dan batas nilai adalah
[`schema.py`](../../src/autooffice/deck/config/schema.py). Dokumen ini tidak
menyalin seluruh tabelnya agar tidak basi.

## Daftar Isi

- [Berkas dan struktur](#berkas-dan-struktur)
- [meta dan theme](#meta-dan-theme)
- [Slide dan slot](#slide-dan-slot)
- [Katalog layout](#katalog-layout)
- [Bentuk slot khusus](#bentuk-slot-khusus)
- [Teks, bullet, dan math](#teks-bullet-dan-math)
- [Chart](#chart)
- [Tabel](#tabel)
- [Gambar dan diagram](#gambar-dan-diagram)
- [notes](#notes)
- [Aset](#aset)
- [Transkrip pembicara](#transkrip-pembicara)
- [Konfigurasi copy checker](#konfigurasi-copy-checker)
- [Check dan build](#check-dan-build)
- [Troubleshooting](#troubleshooting)

## Berkas dan struktur

Satu deck adalah satu berkas YAML. Tidak ada include, partial, atau berkas slide
terpisah. Berkas pendamping berada di folder yang sama:

```text
contoh-deck/
|-- deck.yaml          # wajib
|-- copy.yaml          # opsional
|-- transcripts.md     # opsional
|-- assets/            # gambar
`-- diagrams/          # berkas .puml
```

Bentuk minimal:

```yaml
schema: autooffice.deck/v2

meta:
  title: "Demo Design System AutoOffice"
  author: "Tim AutoOffice"

theme:
  name: indigo

slides:
  - id: s01
    layout: content
    title: "Kanvas Terang"
    points:
      - "Latar netral dan kartu putih."
```

Aturan umum:

- YAML harus UTF-8 dan dibaca dengan safe loader. Tag kustom, lebih dari satu
  dokumen YAML, alias melingkar, kedalaman lebih dari 20, dan key mapping
  duplikat ditolak.
- Hanya `schema`, `meta`, `theme`, dan `slides` yang boleh ada di top level.
  Key asing ditolak di semua level; tidak ada `extra` atau `metadata` bebas.
- `schema` wajib `autooffice.deck/v2`. `meta`, `theme`, dan minimal satu slide
  wajib ada.
- Tidak ada `defaults`, `blocks`, `rows`, `span`, `id` block, atau `layout:
  custom`. Semua field visual dan geometri adalah milik template dan design
  token.
- Semua path aset relatif terhadap direktori `deck.yaml`.
- Urutan array `slides` adalah urutan presentasi.

## meta dan theme

`meta.title` dan `meta.author` wajib berupa teks tidak kosong. `meta.subtitle`,
`meta.organization`, `meta.date`, `meta.language`, dan `meta.description`
opsional. `meta.language` tidak divalidasi sebagai kode bahasa; copy checker
memakai bahasa Inggris bila nilainya diawali `en` (tidak peka huruf besar),
selain itu Indonesia. `meta.description` tidak dirender.

`theme` wajib berisi `name`; nilainya `indigo` atau `hitam`. Theme hanya
mengganti warna. Tidak ada default theme di schema, jadi `theme.name` harus
ditulis. Tidak ada token, path output, ID Google, atau state build di `meta`.

## Slide dan slot

Setiap slide wajib punya `id` berpola `^s[0-9]{2,}$` dan unik. Field `layout`
wajib dan harus salah satu dari 16 nama layout. Field `notes` opsional. Setelah
field slide, key mapping adalah nama slot layout tersebut.

Author tidak menulis `blocks`, `id` block, `type` block, `role`, `span`, atau
koordinat. Nama slot sudah menentukan tipe isi dan format teksnya. Contohnya
`title` selalu teks, `points` selalu bullet, `chart1` selalu chart, dan
`table1` selalu tabel pada layout yang menyediakannya.

Slot wajib harus ada. Slot opsional boleh dihilangkan. `toc` wajib punya
minimal satu dari `group1` sampai `group3`; `kpi` wajib punya minimal satu dari
`kpi1` sampai `kpi4`. Daftar lengkap slot wajib dan opsional per layout ada di
[`template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml) dan
divalidasi oleh `LAYOUT_RULES` di
[`schema.py`](../../src/autooffice/deck/config/schema.py).

## Katalog layout

Schema v2 mengenal 16 layout:

`cover`, `toc`, `content`, `background`, `flow`, `kpi`, `table`, `chart`,
`diagram`, `closing`, `prose`, `image-full`, `image-split`, `chart-split`,
`comparison`, dan `matrix`.

Ringkasan pemakaian:

- `cover` membuka deck; `title` dan `author` wajib.
- `toc`, `content`, `background`, `flow`, `kpi`, `table`, `chart`, `diagram`,
  `closing`, `prose`, `image-full`, `image-split`, `chart-split`, `comparison`,
  dan `matrix` adalah layout isi, penutup, atau media.
- `background` memakai tiga objek `point`; `flow` memakai empat objek `step`;
  `matrix` memakai empat objek kuadran.
- Tidak ada layout `section`, `bars`, `line`, `donut`, `image-grid`, `code`,
  `quote`, atau `custom` di v2.

Nama layout dan slot adalah kontrak. Layout asing atau slot di luar layout
ditolak dengan `DECK-SCHEMA`/`DECK-UNKNOWN-KEY` yang menyebut path field.

## Bentuk slot khusus

Beberapa slot menerima objek, bukan skalar:

```yaml
point1:
  heading: "Fokus"
  text: "Satu slide membawa satu pesan utama."

step1:
  heading: "01"
  text: "Ajukan formulir dan lampiran."

q1:
  heading: "Prioritas"
  text: "Dampak tinggi, upaya rendah. Kerjakan sekarang."
```

`point` dan `step` menerima `heading` opsional dan `text` wajib. `q1` sampai
`q4` menerima `heading` dan `text`, keduanya wajib. Semua nilai teks tersebut
boleh memakai math seperti field teks lain.

## Teks, bullet, dan math

Field `title`, `lead`, `subtitle`, `body`, `note`, `credit`, `contact`, dan teks
pada `point`/`step` menerima satu string. Field `items` pada `bullets` menerima
daftar string minimal satu item.

Teks disimpan dan dirender literal oleh binder; tidak ada parser inline
Markdown di engine v2. Jangan menulis `**bold**`, link Markdown, HTML, atau
sintaks Markdown lain dan berharap format khusus. Karakter `$...$` dan
`$$...$$` adalah penanda math, bukan teks biasa; dolar literal ditulis `\$`.

Math adalah isi teks, bukan block:

- `$...$` untuk inline dan `$$...$$` untuk display.
- Sintaks hanya diproses pada teks, bullet, metric, dan `point`/`step`, bukan
  pada sel tabel, judul chart, kategori, atau legend.
- PPTX mengonversi LaTeX ke OMML lewat Pandoc. Pandoc harus tersedia saat
  build dan hanya dipanggil bila ada math.
- Slides merender math menjadi PNG lewat matplotlib. Bila render gagal, build
  Slides memberi warning dan memakai teks polos sebagai fallback.
- Engine tidak menjamin seluruh LaTeX didukung. Ekspresi yang tidak dipahami
  Pandoc atau matplotlib dapat menggagalkan build PPTX atau memicu fallback
  PNG di Slides.

## Chart

Chart adalah slot `chart1` pada layout `chart` atau `chart-split`. Field wajib:
`kind`, `title`, `alt`, `categories`, dan `series`. Field opsional:
`orientation` dan `unit`, serta `legend` berupa daftar string.

```yaml
chart1:
  kind: bar
  orientation: horizontal
  title: "Waktu proses per tahap"
  alt: "Diagram batang horizontal waktu proses: Formulir 12 jam, Verifikasi 18 jam, Tinjauan 24 jam, Keputusan 8 jam"
  categories: ["Formulir", "Verifikasi", "Tinjauan", "Keputusan"]
  series:
    - name: "Jam"
      values: [12, 18, 24, 8]
  unit: "jam"
  legend:
    - "Formulir 12 jam"
    - "Verifikasi 18 jam"
```

- `kind` hanya `bar`, `line`, atau `donut`.
- `orientation` hanya `vertical` atau `horizontal`; hanya `bar` yang
  membedakan kedua orientasi. `line` dan `donut` mengabaikannya.
- `bar` dan `line` menerima 1 sampai 4 seri. `donut` menerima tepat satu seri
  dan 2 sampai 4 kategori berwarna.
- Setiap seri harus punya jumlah `values` yang sama dengan `categories`; semua
  nilai harus angka finite.
- `categories` minimal dua untuk semua kind.
- `title`, `categories`, `series[].name`, `unit`, dan `legend` adalah plain
  text. Markdown dan math tidak diproses di field chart.
- `unit` pada `bar` dan `line` menjadi judul sumbu nilai; `donut` tidak memakai
  axis.
- `legend` mengisi placeholder legend bila layout chart menyediakannya. Isi
  `legend` tidak dihitung otomatis dari seri atau kategori.
- Chart wajib native di PPTX dan linked Sheets chart di Slides; chart tidak
  pernah menjadi gambar.
- Chart PPTX memakai tipe native yang dipilih dari `kind` dan `orientation`.
  Binder tidak menetapkan warna per seri; warna mengikuti color scheme theme
  yang dihasilkan dari token. Pemetaan warna final belum diverifikasi visual.

Empat tampilan chart yang dicakup demo deck adalah bar vertikal, bar
horizontal, line, dan donut. Contohnya ada di `s09` sampai `s12` pada
[`deck.v2.yaml`](../../examples/demo-deck/deck.v2.yaml).

## Tabel

```yaml
table1:
  columns: ["Modul", "Status", "Progres"]
  rows:
    - ["Onboarding", "Selesai", "100%"]
    - ["Dashboard", "Berjalan", "72%"]
```

Jumlah sel setiap baris harus sama dengan jumlah kolom. Tidak ada merged cell,
nested table, rowspan, atau colspan. Batas schema adalah 12 kolom dan 30 baris
data; tabel di atas batas ditolak. Baris pertama `columns` selalu menjadi header
native dan `first_row` pada tabel PPTX.

`emphasis_column` opsional, berupa indeks 1-based, dan menyorot satu kolom.
Field ini diterima di layout tabel mana pun, bukan hanya `comparison`. Tabel
wajib menjadi table native yang editable, bukan gambar. Bila estimasi tinggi
tabel melebihi placeholder, build memberi warning dan tetap menghasilkan
output; isi tabel tidak diperkecil otomatis.

## Gambar dan diagram

```yaml
image1:
  source: "assets/workspace.jpg"
  alt: "Meja kerja dengan laptop dan kopi"
```

`image` wajib punya `source` dan `alt`; tidak ada field `path`, `fit`, atau
`caption`. Format yang diterima hanya `.png`, `.jpg`, `.jpeg`, dan `.webp`. WebP
dikonversi ke PNG saat dipasang. Gambar selalu memakai contain tanpa crop dan
tanpa regangan.

```yaml
diagram1:
  source: "diagrams/01-flowchart.puml"
  alt: "Diagram alur pengajuan cuti"
```

`diagram` wajib punya `source` dan `alt`, dan `source` harus satu berkas
`.puml`. Diagram dirender PlantUML menjadi PNG; tidak ada node atau edge native
di PPTX maupun Google Slides. `check` dan `--dry-run` memvalidasi bentuk path,
ekstensi, `alt`, serta keberadaan berkas; aset yang hilang menghasilkan
`[ERROR] DECK-INPUT`. Render tetap baru terjadi saat `build`.

PlantUML memerlukan `AUTOOFFICE_PLANTUML` yang menunjuk `plantuml.jar` dan
`AUTOOFFICE_JAVA` yang menunjuk executable Java. Keduanya wajib dan tidak
memakai fallback `PATH`. Lihat juga [Panduan PlantUML](plantuml.md).

## notes

```yaml
- id: s03
  layout: content
  notes: |
    Tekankan bahwa satu model isi dipakai untuk semua target.
  title: "Kanvas Terang"
  points:
    - "Latar netral dan kartu putih."
```

`notes` adalah plain text, boleh multiline, dan menjadi speaker notes di PPTX.
Notes tidak tampil di kanvas slide dan bukan transkrip. Saat build, notes
ditulis ke notes slide dan diverifikasi terhadap IR.

## Aset

- Path relatif terhadap direktori YAML; pemisah `\` dan `/` diterima dan
  dinormalisasi ke `/`. Untuk path ber-backslash di YAML, gunakan single quote
  seperti `'assets\foto.png'` agar `\f` tidak dibaca sebagai escape YAML.
- Path absolut, UNC, drive letter, `..`, dan URL remote ditolak oleh schema.
- `check` memastikan gambar dan `.puml` yang dirujuk ada dan berada di dalam
  direktori deck. `build` meresolusi serta membacanya saat render.
- Gambar dan diagram wajib punya `alt` non-kosong.
- Berkas yang tidak dipakai bukan error; tidak ada pemeriksaan aset yatim.
- Font tidak diambil dari path pengguna. Template memakai Arial dan tidak
  menanam font; Liberation Sans hanya dipakai untuk pengukuran tabel.

## Transkrip pembicara

`transcripts.md` opsional. Bila ada, setiap slide wajib punya tepat satu
bagian, urutan bebas, dan mapping memakai ID slide. Contoh lengkap:
[transcripts.md demo deck](../../examples/demo-deck/transcripts.md).

```markdown
# Transkrip Demo Design System AutoOffice

## s01. Komponen Presentasi AutoOffice
**Perkiraan durasi:** 45 detik

### Indonesia
Cover ini membuka deck dengan judul Komponen Presentasi AutoOffice.

### English
This cover opens the deck with the title Komponen Presentasi AutoOffice.
```

- Heading bagian wajib `## <slide_id>. <judul>`, memakai titik setelah ID.
  Judul tidak dicocokkan dengan `meta.title` atau judul slide.
- `### Indonesia` wajib dan tidak boleh kosong. `### English` opsional dan
  harus muncul setelah Indonesia.
- `**Perkiraan durasi:** <detik> detik` opsional dan harus bilangan bulat
  positif.
- Transkrip bukan notes, tidak masuk PPTX notes, dan tidak disinkronkan ke
  Google Slides.
- Bila build PPTX berhasil dan transkrip ada, berkas disalin byte demi byte ke
  `<stem>.transcript.md` di direktori output.

## Konfigurasi copy checker

`copy.yaml` opsional dan harus berada di folder deck yang sama. Tanpa berkas
ini, semua rule default aktif. Schema-nya tetap `schema: 1`. Contoh:
[copy.yaml demo deck](../../examples/demo-deck/copy.yaml).

```yaml
schema: 1

targets:
  slides: true
  notes: true
  transcript: true

rules:
  sentence_length:
    severity: warning
    max_words: 25
  dash:
    severity: error
  banned_phrases:
    severity: error
    extra:
      id:
        - "frasa yang dilarang"

allow:
  - key: "s06.chart1.title"
    rules: [sentence_length]
    reason: "Label chart pendek"
```

Rule yang didukung hanya `banned_phrases`, `dash`, dan `sentence_length`.
Nama rule lama `title_case`, `negative_parallelism`, `contrast_pattern`,
`forced_triad`, `one_line_closer`, dan `paired_clause_label` tidak tersedia.
Menulisnya di `rules` atau `allow.rules` membuat `copy.yaml` gagal dimuat
dengan kode `DECK-COPY-UNSUPPORTED-RULE`.

Merge dilakukan per rule. `enabled: false` atau `severity: off` mematikan
rule. `allow` wajib punya `reason`; `rules` harus nama rule yang dikenal dan
bila tidak diisi berlaku untuk semua rule aktif. `allow.key` adalah locator
diagnostik, misalnya `s06.chart1.title`; nilainya tidak dicocokkan dengan daftar
key yang ada. `extra` berisi frasa literal per bahasa, bukan regex. Error
menghentikan build sebelum render; warning dicetak dan build tetap jalan.
Tidak ada flag untuk melewati checker. Latar belakang aturan ada di
[Humanizer AutoOffice](../learn/humanizer.md).

## Check dan build

Jalankan dari akar repo:

```bash
uv run autooffice check examples/demo-deck/deck.v2.yaml
uv run autooffice build examples/demo-deck/deck.v2.yaml --target pptx --dry-run
uv run autooffice build examples/demo-deck/deck.v2.yaml --target pptx
uv run autooffice build examples/demo-deck/deck.v2.yaml --target slides
uv run autooffice build examples/demo-deck/deck.v2.yaml --target pptx --theme hitam
```

- `check` memvalidasi schema, kontrak template, copy checker, transkrip, serta
  keberadaan gambar dan `.puml` yang dirujuk. Aset yang hilang dilaporkan
  sebagai `[ERROR] DECK-INPUT` dengan slide, slot, dan path. `check` tidak
  merender diagram atau math.
- `build` dan `--dry-run` memakai validasi aset yang sama; error `DECK-INPUT`
  muncul sebelum render atau sebelum dry-run dinyatakan valid.
- `--target` wajib untuk build. Target deck hanya `pptx` dan `slides`, dan
  keduanya boleh digabung dengan koma.
- `pptx` adalah jalur offline. `slides` memerlukan extra `google` serta
  kredensial OAuth; lihat [google-oauth.md](google-oauth.md). Urutan `slides`:
  validasi output/state → validasi deck dan aset → kredensial Google →
  build/publish. Deck invalid tidak memuat kredensial atau menyimpan token.
- `--theme indigo|hitam` menimpa `theme.name`. `--out DIR` memindahkan artefak
  final dan manifest. `--keep` didukung untuk deck dan mempertahankan workspace
  `.<stem>-*` (target `pptx`) atau `.<stem>-slides-*` (target `slides`) sambil
  mencetak `[INFO] intermediate dipertahankan: <path>`.
- `--dry-run` memvalidasi input deck dan aset tanpa menulis output, lalu
  mencetak `[OK] dry-run ...: valid`, `[INFO] slide: N`, dan `[INFO] target:`.
  `--sync` tidak didukung untuk deck dan ditolak dengan kode keluar 2. Tidak
  ada `pull`, `diff`, atau `apply`.
- Untuk `examples/<nama>/`, output final ditulis ke `examples/<nama>/out/`.
  Target `pptx` menghasilkan `<stem>.pptx`, `build.json`, dan
  `<stem>.transcript.md` bila transkrip ada.
- Target `slides` membangun PPTX di workspace `.<stem>-slides-*` sementara,
  membentuk variant Slides, lalu publish satu arah. Hasil yang selalu ditulis
  adalah state `.autooffice/state/<stem>.json` di samping YAML. Tanpa
  `--keep`, PPTX sementara dihapus.
- Cache PlantUML dan OMML berada di `.autooffice/cache/` di samping YAML.
- PDF tidak dibangun. Setelah review, ekspor PDF manual dari PowerPoint; lihat
  [pdf-export.md](pdf-export.md).

Rincian target, flag, dan kode keluar ada di [CLI AutoOffice](cli.md).

## Troubleshooting

| Gejala | Sebab | Tindakan |
| --- | --- | --- |
| Field `defaults`, `blocks`, `rows`, atau `span` ditolak | Sisa schema v1 | Hapus field; tulis isi langsung pada nama slot. |
| Layout atau slot tidak dikenal | Nama layout/slot di luar schema v2 | Pakai nama dari 16 layout dan spec template. |
| Slot wajib hilang | Layout mewajibkan slot yang belum diisi | Isi slot wajib; cek pesan path field. |
| Chart ditolak | Seri atau kategori melewati batas | `bar`/`line` maksimal 4 seri; `donut` 1 seri dan 2 sampai 4 kategori. |
| Baris tabel ditolak | Jumlah sel tidak sama dengan kolom | Samakan panjang setiap baris; maksimal 12 kolom dan 30 baris data. |
| Gambar atau diagram gagal saat build | Berkas hilang, path keluar folder, atau format salah | Pakai path relatif dengan `/`; gambar `.png/.jpg/.jpeg/.webp`, diagram `.puml`. |
| Math gagal di PPTX | Pandoc tidak tersedia atau LaTeX tidak didukung | Pasang Pandoc; sederhanakan ekspresi. |
| PlantUML gagal | Environment atau render error | Set `AUTOOFFICE_PLANTUML` dan `AUTOOFFICE_JAVA`; lihat [troubleshooting](troubleshooting.md). |
| Transkrip gagal | Slide hilang, duplikat, atau asing | Tulis tepat satu bagian per slide dengan ID yang cocok. |
| Copy checker error | Rule error atau frasa terlarang | Perbaiki naskah atau tambahkan `allow` dengan alasan. |

Bila `check` dan `build` berbeda hasilnya, ingat bahwa `check` memvalidasi aset
tetapi tidak merender PlantUML atau math. Perbaiki input, jangan mengakali gate
dengan menghapus `alt`, memakai gambar chart, atau menambah field visual.
