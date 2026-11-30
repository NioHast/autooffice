# Baseline keluaran contoh

Halaman ini mencatat baseline byte dan jumlah halaman DOCX untuk tiga contoh,
serta baseline byte PPTX untuk satu deck v2 dengan dua artefak tema `indigo`
dan `hitam`. Baseline dipakai sebagai pembanding saat mengubah engine, filter,
`reference.docx`, template deck, atau isi contoh; angka di sini bukan jaminan
kualitas visual.

Baseline deck v2 terakhir diukur pada rebaseline layout `cards-2` dan
`image-split-cards`, setelah konsolidasi demo 30 slide. Baseline DOCX
terakhir diukur pada rebaseline 28 November
2026 setelah figures dirender ulang dengan `-secure -nometadata`. Sebelumnya,
rebaseline di branch `chore/rebaseline` mengukur deck setelah contoh memakai
gambar statis dan subtitle deck 29 slide `s17` berubah, serta DOCX setelah
caption native, gambar contoh menjadi PNG statis, dan pipeline PlantUML DOCX
dihapus.

Hash DOCX dicatat di tabel baseline di bawah karena halaman ini adalah sumber
baseline DOCX. Hash template dan artefak deck tidak disalin di halaman ini;
sumbernya `templates.sha256` dan [`deck-baseline.json`](deck-baseline.json).

## Daftar Isi

- [Apa yang diukur](#apa-yang-diukur)
- [Baseline](#baseline)
- [Kondisi pengukuran](#kondisi-pengukuran)
- [Cara memverifikasi](#cara-memverifikasi)
- [Aturan perubahan baseline](#aturan-perubahan-baseline)
- [Yang tidak dicakup](#yang-tidak-dicakup)
- [Baseline deck v2](#baseline-deck-v2)
- [Template](#template)
- [Baseline](#baseline-1)
- [Re-baseline `bc14f4e`](#re-baseline-bc14f4e)
- [Re-baseline grid areas dan varian tabel](#re-baseline-grid-areas-dan-varian-tabel)
- [Re-baseline images-only](#re-baseline-images-only)
- [Re-baseline figures pasca-hardening](#re-baseline-figures-pasca-hardening)
- [Re-baseline desain deck v2](#re-baseline-desain-deck-v2)
- [Re-baseline deck cleanup dan header seragam](#re-baseline-deck-cleanup-dan-header-seragam)
- [Re-baseline konsolidasi demo](#re-baseline-konsolidasi-demo)
- [Re-baseline kartu tanpa garis aksen dan prose tanpa kartu](#re-baseline-kartu-tanpa-garis-aksen-dan-prose-tanpa-kartu)
- [Re-baseline layout cards-2 dan image-split-cards](#re-baseline-layout-cards-2-dan-image-split-cards)
- [Kondisi pengukuran deck](#kondisi-pengukuran-1)
- [Determinisme](#determinisme)
- [Baseline DOCX tetap berlaku](#baseline-docx-tetap-berlaku)
- [Cara menghasilkan ulang](#cara-menghasilkan-ulang)
- [Aturan perubahan baseline deck](#aturan-perubahan-baseline-deck)
- [Yang tidak dicakup (deck)](#yang-tidak-dicakup-deck)

## Apa yang diukur

Tiga dokumen di `examples/*-single/document.md` dibangun dengan target DOCX:

```bash
uv run autooffice build examples/thesis-single/document.md --target docx
uv run autooffice build examples/proposal-single/document.md --target docx
uv run autooffice build examples/assignment-single/document.md --target docx
```

Yang dicatat adalah SHA-256 berkas DOCX hasil build dan jumlah halaman hasil
baca Word. Build memakai `reference.docx` dan filter dari commit yang sama.

## Baseline

| Contoh | sha256 | Halaman |
| --- | --- | ---: |
| thesis-single | `67a3fd10d8c7db309203ae10aaca9a29531193a22b319bc3a4e5c54693f59d35` | 20 |
| proposal-single | `9393d302dfbfe65b29b8703abad3a5b9cb6fdc354f176b15e78dbbeda6699bd9` | 9 |
| assignment-single | `5c5fd22e6edaa3b90086ed9fd48e0fcf3148c9ebd25c01f5bfea02d1ba356449` | 7 |

Gaya tabel dan judul daftar yang berlaku sejak commit `4e36908`
(`feat/docx-int`) mencakup tabel, gambar, serta judul daftar. Judul
`DAFTAR TABEL`, `DAFTAR GAMBAR`, `DAFTAR PERSAMAAN`, dan
`DAFTAR LAMPIRAN` memakai `ListHeading` (center+bold), sedangkan entri daftar
tetap `TableofFigures`. Sel header tabel memakai `TableHeader` (center+bold)
untuk semua perataan kolom; sel body memakai `TableCell` (left),
`TableCellRight` (right), atau `TableCellCenter` (center) sesuai perataan
kolom Markdown. Perataan sel dari Markdown dinormalkan agar tidak menimpa
style peran. Sel body kosong juga memakai style peran: filter menambahkan
`Para` dengan `Span` kosong karena Pandoc membuang `Para` kosong tanpa inline.
Border tabel isi 1 pt hitam (`sz=8`, `color=000000`), `FigureTable` tanpa
border, dan `Compact` tetap hanya `spacing` tanpa `jc`/`ind`. Tabel tata letak
yang didahului marker `<!-- tabel-transparan -->` (case-insensitive, komentar
HTML penuh) memakai `tblStyle` `TableLayout` dengan seluruh border `nil` dan
tanpa style peran sel; marker tidak muncul sebagai teks. `tabel-tanpa-caption`
tetap memakai tabel isi. Preflight reference memeriksa id dan tipe style wajib.
Persamaan dan lampiran ikut terdampak karena judul daftarnya memakai
`ListHeading`.

Rebaseline caption native mengganti nomor caption literal dengan field `SEQ`
dan daftar `TOC \c`; `w:updateFields` dihapus karena Word 16 tidak
menghormatinya. Caption menyimpan cache angka hasil build, sedangkan daftar
tabel/gambar/persamaan kosong sampai References -> Update Table
(`TablesOfFigures.Update`). Angka bab tetap literal Arab sehingga pindah bab
memerlukan rebuild.

Rebaseline 28 November 2026 di branch `chore/rebaseline` mencatat hash setelah
caption native, gambar contoh menjadi PNG statis, dan pipeline PlantUML DOCX
dihapus. Thesis berubah menjadi 20 halaman dan assignment menjadi 7 halaman
karena gambar isi kini memakai PNG statis dengan ukuran berbeda dari hasil
render PlantUML; proposal tetap 9 halaman karena hanya memuat logo. Hash thesis
dan assignment berubah, sedangkan hash proposal tetap.

Rebaseline figures pasca-hardening pada 28 November 2026 merender ulang kelima
PNG contoh dengan flag `-secure -nometadata` dari `tools/figures/build.py`.
Dimensi piksel kelima PNG identik dengan sebelumnya, sehingga tata letak dan
jumlah halaman tidak berubah: thesis tetap 20, proposal tetap 9, dan assignment
tetap 7 halaman. Byte PNG berubah karena metadata PlantUML dihapus; hash DOCX
thesis dan assignment ikut berubah, sedangkan hash proposal tetap karena hanya
memuat logo.

Ketiga contoh dibangun dua kali ke direktori berbeda dan byte-identik. Jumlah
halaman diukur pada 28 November 2026 dengan Word 16.0 build 16.0.20326 lewat
`uv run --with pywin32 python tools/quality/measure_table_style.py <docx>
--pages`; skrip membuka DOCX dengan `ReadOnly=True`, melakukan `Repaginate`,
tidak menjalankan `Fields.Update`, dan tidak menyimpan DOCX.

## Kondisi pengukuran

- Commit rebaseline figures terakhir `0f9cdc8` pada branch
  `chore/figures-refresh`, di-merge ke `main` di `b7f3e0d`; baseline DOCX
  berasal dari commit itu, sedangkan baseline deck mengikuti rebaseline
  konsolidasi di bawah.
- Word 16.0 build 16.0.20326 untuk pengukuran halaman dan border.
- Tanggal pengukuran: 28 November 2026.
- Pengukuran halaman memakai `measure_table_style.py --pages` dengan Word 16,
  `ReadOnly=True`, `Repaginate`, tanpa `Fields.Update`, dan tanpa Save.
- Pandoc 3.13.
- Gambar PNG/JPEG sudah dirender di `figures/out/`; build tidak memerlukan
  Java atau PlantUML.
- `SOURCE_DATE_EPOCH` dipin oleh pipeline; timestamp DOCX tidak mengikuti jam
  mesin.

## Cara memverifikasi

```text
build 2× ke dua direktori berbeda → cmp byte-identik
sha256 sama dengan tabel
build.json → output.sha256 == hash file
uv run python tools/parity/corpus/snapshot.py --check  → exit 0
uv run --with pywin32 python tools/quality/measure_table_style.py <docx> --pages --check  → exit 0
```

`snapshot.py --check` membangun ulang snapshot di direktori sementara dan tidak
menulis berkas. Jumlah halaman tidak termasuk snapshot; angka halaman berasal
dari pengukuran Word tersebut. `measure_table_style.py` bersifat opt-in:
`--pages` mengukur halaman setelah repaginasi tanpa update field, sedangkan
`--check` mengiterasi semua tabel: tabel isi harus center+bold pada header,
body kiri/kanan/tengah sesuai style peran, dan border 1 pt hitam; tabel
`TableLayout` maupun `FigureTable` harus tanpa border. Hasilnya juga mencetak
perataan setiap kolom body agar kolom angka rata kanan dan kolom tengah dapat
diverifikasi.

## Aturan perubahan baseline

Hash atau halaman yang berubah wajib disertai alasan yang bisa ditunjuk:
perubahan isi contoh, `reference.docx`, filter, atau metadata. Perubahan tanpa
penjelasan diperlakukan sebagai regresi, bukan baseline baru.

## Yang tidak dicakup

- Pemeriksaan visual penuh (tata letak, pagination, dan kualitas tipografi).
- Versi Word lain.
- Printer lain.
- Isi field TOC setelah F9; baseline halaman diukur tanpa update field.

## Baseline deck v2

Deck v2 dibangun dari YAML dengan target PPTX. Angka di sini bukan jaminan
kualitas visual.

### Template

Hash kedua template adalah isi
`src/autooffice/deck/data/templates/templates.sha256`. Nilainya tidak disalin di
sini; `sha256sum -c templates.sha256` dari direktori template memverifikasi
keduanya. Bila template berubah, perbarui berkas hash itu, bukan tabel manual.

### Baseline

Sumber kebenaran baseline artefak adalah [`deck-baseline.json`](deck-baseline.json),
yang memuat `artifacts` dengan `source`, `sha256`, `slides`, dan `theme` per
artefak. Gate `deck-corpus` membangun setiap artefak dua kali dan membandingkan
hash kedua build dengan baseline; hash yang sama menunjukkan output
byte-identik. Tabel ringkasan di bawah dihasilkan dari berkas itu oleh
`tools/quality/gen_docs.py`; jangan menyalin hash secara manual.

<!-- generated: baseline-hashes -->
| Artefak | sha256 | Keterangan |
| --- | --- | --- |
| `examples/demo-deck/deck.yaml` | `7623611e6e475e4dedf8a6bd1c752033902d71b29b726353dee8adedc78ddb75` | Baseline `demo`: output PPTX dari `examples/demo-deck/deck.yaml`, 30 slide, tema `indigo` |
| `examples/demo-deck/deck.yaml` | `356abbfee2a2cc2526367c36110f9a9dfaafbd06101349952a24f1d82ff691d5` | Baseline `demo-hitam`: output PPTX dari `examples/demo-deck/deck.yaml`, 30 slide, tema `hitam` |
| `src/autooffice/docx/data/formats/undip-msi/reference.docx` | `2940daabad23b746e26fdec33538ef852dff2f9b2801ae1e2aec2cebf4bad503` | Pin `REFERENCE_SHA256` kontrak package DOCX |
| `template-hitam.pptx` | `b7eb74ffe0d293ff72d0761fef9f2c698f21f65e27bd6adfd6a0a2ad75720d7e` | Template deck tema `hitam` |
| `template-indigo.pptx` | `bbb297e62bbdbbedff4a185ee981ad88b0150f092b40d7dea34384f389a38157` | Template deck tema `indigo` |
<!-- /generated -->

Metpen diukur manual pada 2026-11-27 dari
`C:/dev/apps/metpen/deck/deck.v2.yaml` (indigo): 15 slide dan 0 warning. Deck
itu berada di repo lain sehingga tidak dapat diverifikasi gate `deck-corpus`;
hash tidak disalin di sini, tetapi diukur dari dua build terpisah yang `cmp`
byte-identik.

Demo v2 kini memakai isi contoh 30 slide: 4 chart, 3 tabel, 4 picture, dan
17 speaker notes. Metpen v2 memakai 0 chart, 3 tabel, 3 picture, dan 15 notes. Warning
dibaca dari array `warnings` di `build.json`; keduanya kosong. Rename berkas
demo tidak mengubah hash karena nama berkas input tidak masuk byte output.

`deck-corpus` membangun artefak dari source YAML dan gambar PNG/JPEG yang
sudah ada di `figures/out/`; tidak ada render diagram saat gate. Bila baseline
atau build tidak cocok, checker gagal. Mode ketat untuk verifikasi rilis
mengikuti [quality-gates](quality-gates.md#langkah-gate).

### Re-baseline TOC bernomor dan layout list

Kedua template diregenerasi karena layout `toc` dan `list` sekarang memakai
shape baris bernomor: nomor, teks, dan divider per baris. Hash baru dicatat di
`templates.sha256`, bukan disalin ke dokumen ini.

Demo berubah karena `s03` dan `s28` kini menampilkan baris TOC bernomor dan
satu slide `list` baru (`s29`) menambah cakupan layout; `closing` bergeser ke
`s30`. Jumlah slide menjadi 30, dengan jumlah chart, tabel, picture, dan notes
tetap. Hash artefak baru dicatat di
[`deck-baseline.json`](deck-baseline.json) dan dirujuk README demo; checker
corpus membuktikan dua build byte-identik.

### Re-baseline koreksi copy layout list

Butir `s29` demo masih menyatakan layout `list` tidak menerima speaker notes,
padahal sejak ADR 0029 diamandemen layout itu menerima `note` sebagai speaker
notes. Copy diperbaiki tanpa perubahan template maupun perilaku engine. Byte
demo indigo dan hitam berubah karena isi YAML berubah; jumlah slide, chart,
tabel, picture, notes, dan warning tetap. Kedua artefak dibangun dua kali ke
direktori berbeda dan byte-identik; hash dicatat di
[`deck-baseline.json`](deck-baseline.json).

### Re-baseline kartu tanpa garis aksen dan prose tanpa kartu

Kedua template diregenerasi karena layout `cards-3` tidak lagi memakai shape
`decor_cardN_rule` dan layout `prose` tidak lagi memakai surface kartu. Body
prose kini memakai kolom teks 9,5 inci dari x 0,9 inci dengan tinggi 1,95
sampai 6,86 inci, langsung di atas background. Hash template baru dicatat di
`templates.sha256`; hash demo indigo dan hitam dicatat di
[`deck-baseline.json`](deck-baseline.json).

Jumlah slide tetap 30, dengan jumlah chart, tabel, picture, notes, dan warning
sama. Kedua artefak demo dibangun dua kali ke direktori berbeda dan
byte-identik.

Section re-baseline di bawah adalah catatan historis. Nama branch dan deck lama
yang disebut di dalamnya bukan path aktif; satu-satunya sumber deck contoh
adalah `examples/demo-deck/deck.yaml`.

### Re-baseline `bc14f4e`

Byte kedua deck berubah dari baseline `b2450dc` tanpa perubahan jumlah slide,
chart, tabel, picture, notes, maupun warning. Penyebabnya dua perubahan yang
sudah masuk setelah baseline lama:

- Notes kini ditulis lewat `_replace_paragraphs` sehingga format paragraf
  placeholder dipertahankan, bukan lewat `text_frame.text` yang me-reset format
  (commit `cd7565a`). Jalur ini mengubah byte notes pada kedua deck.
- Teks demo berubah pada slide `s19` "Bukti Penerimaan": dua poin pertama
  menjadi "Schema v2 lolos loader dan validasi slot." dan "Template memakai
  seluruh 16 layout." (commit `246ea3d`).

Demo berubah karena kedua sebab di atas; metpen berubah karena jalur notes yang
sama. Template tidak berubah.

Hash demo dan metpen diverifikasi ulang pada commit final `8cae8d8` (bukan hanya
diukur sekali di `bc14f4e`); hasilnya sama dan template tidak berubah.

### Re-baseline grid areas dan varian tabel

Pengukuran dijalankan pada kode `2727234` setelah migrasi spec v2 ke grid
areas dan penyesuaian varian tabel `s`/`m`/`l`. Commit `e8c2bc6` adalah commit
rebaseline yang mencatat hash hasil pengukuran itu ke `docs/dev/baseline.md`,
`docs/dev/deck-baseline.json`, dan test corpus; commit tersebut tidak mengubah
engine atau output deck. Jumlah slide tidak berubah: demo 26 slide, metpen 15
slide; warning kedua deck tetap kosong. Template tidak berubah sejak `5f60606`,
jadi kedua hash template tetap sama.

Hash template baru tetap sama dengan `templates.sha256`; nilainya tidak disalin
di sini. Hash artefak baru dicatat di [`deck-baseline.json`](deck-baseline.json),
bukan disalin ke dokumen ini.

Penyebab perubahan:

- Spec grid areas mengubah geometri internal template. Hasil akhir geometri 16
  layout tetap sama dengan kontrak, tetapi urutan shape matrix berubah sehingga
  byte PPTX dan hash template berubah.
- Varian tabel `s`/`m`/`l` menggantikan ukuran tabel tunggal dan ukuran teksnya
  disesuaikan menjadi 13 pt / 15 pt / 17 pt. Demo dan metpen tidak menulis
  `size`, sehingga keduanya memakai varian default `m` 15 pt. Perubahan hash
  deck bukan hanya akibat urutan shape: ukuran teks tabel pada kedua deck ikut
  berubah dari baseline `5f60606` yang masih memakai `m` 13 pt.
- Komponen `code`/`quote` belum dipakai di demo, jadi tidak memberi kontribusi
  langsung pada hash demo.

Demo dibangun dua kali ke direktori berbeda dan `cmp` byte-identik; metpen
diukur manual dengan dua build terpisah dan juga `cmp` byte-identik. Chart,
tabel, picture, dan notes tidak berubah jumlahnya: demo 4 chart, 2 tabel,
4 picture, 26 notes; metpen 0 chart, 3 tabel, 3 picture, 15 notes.

### Re-baseline images-only

Baseline deck diukur ulang pada 28 November 2026 di branch `chore/rebaseline`
setelah contoh deck memakai gambar PNG statis di `figures/out/`. Commit
`22d7d74` (`refactor: contoh deck memakai figures`) mengubah slide `s17`
deck 29 slide: diagram tidak lagi merujuk `.puml`, melainkan PNG statis, dan
subtitle-nya menjadi "Gambar PNG dari sumber PlantUML di figures/src."
Perubahan subtitle dan gambar itu mengubah byte PPTX deck itu, sehingga
hash-nya berubah; demo 26 slide saat itu tidak berubah. Jumlah slide tetap:
demo 26 slide, deck kedua 29 slide; warning kedua deck tetap kosong. Template
tidak berubah.

Demo dan deck 29 slide dibangun dua kali ke direktori berbeda dan `cmp`
byte-identik. Build tema `hitam` deck 29 slide juga dibangun dua kali dan `cmp`
byte-identik; hash-nya tidak berubah dan dicatat di
[`deck-baseline.json`](deck-baseline.json). Hash baru tema indigo deck itu
dicatat di [`deck-baseline.json`](deck-baseline.json), bukan disalin ke
dokumen ini.

### Re-baseline figures pasca-hardening

Kelima PNG di `figures/out/` dirender ulang dengan flag `-secure -nometadata`.
Dimensi piksel kelima PNG identik dengan sebelumnya, sehingga geometri slide
tidak berubah. Byte PNG yang berubah mengubah byte PPTX demo dan deck 29
slide; jumlah slide tetap demo 26 dan deck kedua 29, warning keduanya tetap
kosong, dan template tidak berubah. Demo, deck 29 slide tema indigo, dan deck
29 slide tema `hitam` masing-masing dibangun dua kali ke direktori berbeda dan
`cmp` byte-identik. Hash baru dicatat di
[`deck-baseline.json`](deck-baseline.json), bukan disalin ke dokumen ini.

### Re-baseline desain deck v2

Desain deck v2 diterapkan ke seluruh 16 layout: judul `ink`, subtitle cover muted,
kartu putih pada layout yang memakai surface, bar catatan, nomor slide di semua
layout kecuali cover, closing putih mengikuti cover, serta tabel dengan header
accent dan kolom pertama body bold. Template kedua theme diregenerasi dari
token/spec yang sama, sehingga hash template dan artefak deck berubah.

Cover demo dan deck 29 slide tidak lagi memakai `summary` metrik atau kicker;
role penulis tetap didukung sebagai field cover. Revisi review berikutnya
menurunkan bar note ke 6,18–6,86 dan memindahkan nomor slide keluar dari bar,
serta membuat warna header/border/emphasis tabel mengikuti accent theme. Isi
slide lain, jumlah slide, jumlah chart/tabel/picture/notes, dan warning tidak
berubah: demo 26 slide dan deck kedua 29 slide; warning keduanya kosong. Demo
dan deck 29 slide tema indigo serta tema `hitam` masing-masing dibangun dua
kali ke direktori berbeda dan `cmp` byte-identik. Hash baru dicatat di
[`deck-baseline.json`](deck-baseline.json), bukan disalin ke dokumen ini.

### Re-baseline deck cleanup dan header seragam

Area `lead` dihapus dari seluruh layout kecuali subtitle cover. Seluruh layout
non-cover/non-closing memakai header frame yang sama: judul `y=0,78`, tinggi
`1,02`, dan konten mulai `y=1,95`. Layout tanpa note memakai konten sampai
`y=6,86`; layout dengan note berhenti di `y=6,18`. Chart memakai area `unit`
terpisah di bawah plot, dan judul/legend/axis title native dimatikan.

Subtitle media pada `diagram` dan `image-full` juga dihapus; cover tetap
memakai subtitle. Legend native Slides dimatikan dan corpus tidak lagi
memerlukan PlantUML/Java. Jumlah slide tidak berubah: demo 26 slide dan deck
kedua 29 slide; warning keduanya tetap kosong. Template kedua theme
diregenerasi sehingga hash template dan artefak deck berubah.

Hash saat itu tidak disalin di sini; ketiganya dibangun dua kali ke direktori
berbeda dan `cmp` byte-identik.

### Re-baseline konsolidasi demo

Contoh 29 slide dan deck demo 26 slide digabung menjadi satu `examples/demo-deck`
dengan 29 slide. Isi, aset, figure, dan README diambil dari contoh 29 slide;
folder deck kedua dihapus. `copy.yaml` demo dipertahankan dan tetap lulus untuk
teks hasil gabungan tanpa menurunkan severity. Transkrip statis 26 slide
dihapus karena tidak lagi sesuai; bila `transcripts.md` ditambahkan lagi,
build menyalinnya ke `out/deck.transcript.md`.

Jumlah slide berubah dari 26 menjadi 29 pada artefak `demo`. Artefak lama
tema indigo dan hitam dari deck terpisah dihapus, lalu diganti `demo-hitam`
dengan sumber yang sama seperti `demo` dan tema `hitam`. Corpus kini hanya
memeriksa dua artefak dari satu sumber:

```text
demo        indigo, 29 slide
demo-hitam  hitam, 29 slide
```

Hash baru tidak disalin di sini; `deck-baseline.json` memuat hash demo indigo
dan demo hitam. Keduanya dibangun dua kali ke direktori berbeda dan `cmp`
byte-identik; warning kedua build kosong. Penyebab perubahan adalah penggantian
isi demo dengan contoh 29 slide dan penggantian judul metadata deck; template
tidak berubah.

### Re-baseline layout cards-3

Template deck mendapat layout `cards-3`, sehingga jumlah slide template per
tema bertambah dari 16 menjadi 17. Perubahan template mengubah byte keluaran
semua deck meski `examples/demo-deck/deck.yaml` tidak memakai layout baru.
Kedua artefak demo dibangun dua kali ke direktori berbeda, `cmp` byte-identik,
dan warning kosong. Perubahan line spacing kartu setelah itu hanya mengubah
hash template; hash keluaran demo tetap karena demo tidak memakai `cards-3`.
Baseline DOCX tidak berubah.

### Re-baseline layout fixes

Rebaseline 30 November 2026 pada branch `fix/layout-fixes` mencakup empat
perubahan tampilan yang mengubah byte template dan kedua artefak demo:

- Run tabel dinormalisasi ke urutan DrawingML yang valid: `a:solidFill`
  ditulis sebelum `a:latin`. Sebelumnya Aspose menulis urutan terbalik
  sehingga PowerPoint mengabaikan warna header. Warna run header tetap accent
  theme (`4F46E5` untuk indigo, `111827` untuk hitam); latar header tetap
  putih.
- Field slide `note` tidak lagi dirender sebagai bar. Nilainya menjadi speaker
  notes; `note: false` atau field yang dihilangkan tidak membuat notes slide.
  Seluruh surface dan shape note dihapus dari template, termasuk token tinggi
  bar note.
- Kicker wajib pada semua layout non-cover dan ditambahkan ke seluruh 29 slide
  demo. Cover tetap menerima kicker opsional.
- `image-split` memakai surface card untuk body dan gambar rata atas; gambar
  `image-full` juga rata atas. Aspect ratio tetap dan gambar tidak melewati
  areanya.

Kedua template diregenerasi sehingga hash `templates.sha256` berubah. Demo
indigo dan hitam dibangun dua kali ke direktori berbeda dan byte-identik;
warning keduanya kosong. Jumlah slide tetap 29. Baseline DOCX tidak berubah.

### Re-baseline penutup review layout

Penutupan temuan review mengubah copy demo yang masih menyebut note sebagai
elemen penutup slide menjadi speaker notes. Template tidak berubah, tetapi
byte demo indigo dan hitam berubah karena teks YAML berubah. Kedua artefak
dibangun dua kali ke direktori berbeda dan byte-identik; warning kosong dan
jumlah slide tetap 29. Baseline DOCX tidak berubah.

### Re-baseline layout cards-2 dan image-split-cards

Template deck mendapat dua layout baru, `cards-2` dan `image-split-cards`,
sehingga jumlah slide template per tema bertambah dari 18 menjadi 20.
`cards-2` memakai dua kartu selebar 5,60 in dan setinggi 4,91 in;
`image-split-cards` menempatkan gambar 5,2 x 4,91 in di kiri serta dua kartu
bertumpuk 5,98 x 2,35 in di kanan. Kedua layout memakai shape `bullets`
per kartu dan tidak memakai strip dekorasi.

Demo tidak memakai layout baru, tetapi byte keluaran kedua artefak berubah
karena template berubah. Jumlah slide tetap 30, dengan jumlah chart, tabel,
picture, notes, dan warning sama. Demo indigo dan hitam dibangun dua kali ke
direktori berbeda dan byte-identik; hash baru dicatat di
[`deck-baseline.json`](deck-baseline.json). Baseline DOCX tidak berubah.

### Re-baseline geometri teks image-split-cards

Token `split_cards` diperbaiki karena body dan bullets sebelumnya hanya
mendapat 0,42 in pada kartu 2,35 in, sehingga isi harus dipadatkan ekstrem.
Kini kicker 0,08–0,22 in, title 0,24–0,54 in, body dan bullets berbagi area
0,55–1,60 in, metric 1,65–1,97 in, metric label 1,68–1,82 in, dan source
1,92–2,06 in. Karena body dan bullets memakai satu area, schema hanya
mengizinkan salah satunya per kartu.

Kedua template diregenerasi sehingga hash `templates.sha256` berubah. Demo
tidak memakai `image-split-cards` dan layout yang tidak dipakai tidak ikut ke
dalam paket keluaran, sehingga kedua artefak demo tetap byte-identik dengan
baseline sebelumnya; [`deck-baseline.json`](deck-baseline.json) tidak berubah.
Kedua demo dibangun dua kali ke direktori berbeda dan `cmp` byte-identik;
warning kosong. Baseline DOCX tidak berubah.

### Re-baseline kartu bertumpuk tanpa metric

Review menemukan metric 28 pt pada kartu 2,35 in bertumpuk dengan source.
Layout `image-split-cards` kini hanya mendukung kicker, title, dan body atau
bullets; token `split_cards` tidak lagi menyimpan metric, metric label, atau
source. Area isi memanjang dari 0,55 sampai 2,10 in (1,55 in), menyisakan
padding bawah 0,25 in.

Kedua template diregenerasi sehingga hash `templates.sha256` berubah; layout
`image-split-cards` kehilangan tiga shape teks per kartu. Demo tidak memakai
layout ini sehingga kedua artefak demo tetap byte-identik dengan baseline;
`deck-baseline.json` tidak berubah. Kedua demo dibangun dua kali ke direktori
berbeda dan `cmp` byte-identik; warning kosong. Baseline DOCX tidak berubah.

### Kondisi pengukuran

- Tanggal 2026-12-01 untuk rebaseline kartu bertumpuk tanpa metric, lalu
  rebaseline geometri teks `image-split-cards` di hari yang sama;
  2026-11-30 untuk rebaseline layout `cards-2` dan
  `image-split-cards`, serta rebaseline kartu `cards-3` tanpa strip dan `prose`
  tanpa kartu; 2026-11-29 untuk rebaseline konsolidasi demo di branch
  `feat/consolidate-demo`; rebaseline desain deck v2 diukur 2026-11-28 di
  branch `feat/design-probe` (nama branch historis, bukan path contoh),
  rebaseline figures terakhir di branch `chore/figures-refresh` (`0f9cdc8`,
  di-merge di `b7f3e0d`), dan pengukuran grid areas `2727234`/`e8c2bc6` tetap
  tercatat di atas.
- AutoOffice 4.0.0; gambar PNG/JPEG sudah dirender di `figures/out/`.
- Tidak ada environment PlantUML/Java yang diperlukan build.
- Entri ZIP PPTX memakai timestamp tetap `2000-01-01`; tidak ada jam mesin.

### Determinisme

Demo indigo dan demo hitam masing-masing dibangun dua kali ke direktori temp
berbeda. `cmp` kedua PPTX lolos (byte-identik), bukan sekadar hash kebetulan
sama. `build.json` hanya berbeda pada `duration_ms`; `output_sha256` sama
dengan hash berkas dan `warnings` tetap kosong.

### Baseline DOCX tetap berlaku

Baseline DOCX terbaru adalah hasil rebaseline 28 November 2026 setelah figures
dirender ulang dengan `-secure -nometadata`: thesis 20 halaman, proposal 9
halaman, dan assignment 7 halaman.
Perubahan mencakup field `SEQ` caption/persamaan, `TOC \c`, penghapusan
`w:updateFields`, cache angka build caption, gambar contoh PNG statis, dan
penghapusan pipeline PlantUML DOCX; style tabel, border, `ListHeading`,
`TableofFigures`, dan `TableLayout` dari integrasi sebelumnya tetap berlaku.
Daftar tabel, gambar, dan persamaan kosong sampai Update Table dijalankan. Isi
naskah tidak diubah.

### Cara menghasilkan ulang

```bash
a=$(mktemp -d); b=$(mktemp -d); c=$(mktemp -d); d=$(mktemp -d)
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --out "$a"
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --out "$b"
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --theme hitam --out "$c"
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --theme hitam --out "$d"
sha256sum "$a/deck.pptx" "$b/deck.pptx" "$c/deck.pptx" "$d/deck.pptx"
cmp "$a/deck.pptx" "$b/deck.pptx"
cmp "$c/deck.pptx" "$d/deck.pptx"
```

Untuk metpen, ulangi pola dua build dengan
`C:/dev/apps/metpen/deck/deck.v2.yaml`. Hitung chart, tabel, picture, dan notes
dari PPTX: `ppt/charts/*.xml`, `<a:tbl>` dan `<p:pic>` di
`ppt/slides/*.xml`, serta `ppt/notesSlides/*.xml`. `build.json` memuat
`output_sha256`, `template_sha256`, dan `warnings`.

### Aturan perubahan baseline deck

Hash hanya boleh berubah bila penyebabnya bisa ditunjuk: isi YAML, template,
tema/token, renderer, atau isi PNG/JPEG di `figures/out/`. Setiap perubahan
wajib mencantumkan artefak, penyebab, dan bukti dua build byte-identik pada
commit baru. Perubahan template wajib memperbarui `templates.sha256`; jangan
menyalin hash ke dokumen.
Warning baru di atas 0 dianggap regresi sampai dijelaskan. Baseline tidak
boleh diperbarui hanya agar gate lulus. Tanggal dan commit diperbarui saat
re-baseline.

### Yang tidak dicakup (deck)

Pemeriksaan visual penuh, PowerPoint versi lain, Google Slides, kualitas isi
notes/transkrip, dan kesetiaan visual chart atau gambar.
