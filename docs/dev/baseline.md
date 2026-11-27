# Baseline keluaran contoh

Halaman ini mencatat baseline byte dan jumlah halaman DOCX untuk tiga contoh,
serta baseline byte PPTX untuk dua deck v2. Baseline dipakai sebagai pembanding
saat mengubah engine, filter, `reference.docx`, template deck, atau isi contoh;
angka di sini bukan jaminan kualitas visual.

Baseline deck v2 terakhir diukur dari kode pada commit `2727234` setelah
migrasi grid areas dan penyesuaian varian tabel; hasilnya dicatat sebagai
rebaseline pada commit `e8c2bc6`. Baseline DOCX diperbarui pada rebaseline
caption native.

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
| thesis-single | `1c77c90cf984b14bc730f3c488efad4020eda38f08a9e78ab5aff26749abb4b1` | 21 |
| proposal-single | `9393d302dfbfe65b29b8703abad3a5b9cb6fdc354f176b15e78dbbeda6699bd9` | 9 |
| assignment-single | `0ba36b7033666341a59cb06b1f461853da6ff810ec46fe8cf7d9f871f775fc1c` | 8 |

Baseline ini diperbarui pada commit `4e36908` (`feat/docx-int`) setelah
integrasi gaya tabel dan judul daftar. Cakupannya bukan hanya tabel dan
gambar: judul `DAFTAR TABEL`, `DAFTAR GAMBAR`, `DAFTAR PERSAMAAN`, dan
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
memerlukan rebuild. Hash berubah; halaman tetap 21, 9, dan 8.

Ketiga contoh dibangun dua kali ke direktori berbeda dan byte-identik. Jumlah
halaman diukur pada 27 November 2026 dengan Word 16.0 build 16.0.20326 lewat
`uv run --with pywin32 python tools/quality/measure_table_style.py <docx>
--pages --check`; skrip membuka DOCX read-only, melakukan repaginasi, dan
tidak memperbarui field (tanpa F9). Merge `main` `06e17ed` (pangkas docs)
tidak mengubah hash atau halaman DOCX.

## Kondisi pengukuran

- Commit rebaseline caption native pada branch `feat/docx-native-captions`.
- Word 16.0 build 16.0.20326 untuk pengukuran halaman dan border.
- Tanggal pengukuran: 27 November 2026.
- Pandoc 3.13.
- Java 21 (Temurin).
- PlantUML jar lokal; build tidak memakai server atau unduhan saat berjalan.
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

Baseline artefak tidak disalin di sini. Sumber kebenarannya adalah
[`deck-baseline.json`](deck-baseline.json), yang memuat `artifacts` dengan
`source`, `sha256`, `slides`, dan `theme` per artefak. Gate `deck-corpus`
membangun setiap artefak dua kali dan membandingkan hash kedua build dengan
baseline; hash yang sama menunjukkan output byte-identik. Jangan menyalin hash
artefak ke dokumen ini.

Metpen diukur manual pada 2026-11-27:
`C:/dev/apps/metpen/deck/deck.v2.yaml` (indigo) memiliki hash
`c17cd412a6da2a6115933b2bab77d66c9b385fb1195994c67e2ca537d3f448bf`,
15 slide, dan 0 warning. Deck itu berada di repo lain sehingga tidak dapat
diverifikasi gate `deck-corpus`; hash diukur dari dua build terpisah yang
`cmp` byte-identik.

Demo v2 memakai 4 chart, 2 tabel, 4 picture, dan 26 notes. Metpen v2 memakai
0 chart, 3 tabel, 3 picture, dan 15 notes. Warning dibaca dari array
`warnings` di `build.json`; keduanya kosong. Rename berkas demo tidak mengubah
hash karena nama berkas input tidak masuk byte output.

`deck-corpus` membutuhkan `AUTOOFFICE_PLANTUML` dan `AUTOOFFICE_JAVA` yang
valid. Bila keduanya tidak tersedia, checker mencetak
`[LEWATI] deck-corpus: ...` dan keluar 0, sehingga gate tidak memeriksa output
artefak pada kondisi itu. Mode ketat untuk verifikasi rilis mengikuti
[quality-gates](quality-gates.md#langkah-gate).

### Re-baseline `bc14f4e`

Kedua hash deck berubah dari baseline `b2450dc` tanpa perubahan jumlah slide,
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

### Kondisi pengukuran

- Tanggal 2026-11-27 untuk pengukuran grid areas dan varian tabel pada kode
  `2727234`, dicatat sebagai rebaseline pada `e8c2bc6`; pengukuran sebelumnya
  `5f60606`, `bc14f4e`, dan verifikasi `8cae8d8` tetap tercatat di atas.
- AutoOffice 4.0.0, PlantUML 1.2026.10 (jar lokal), Java 21.0.13 Temurin.
- `AUTOOFFICE_PLANTUML` dan `AUTOOFFICE_JAVA` menunjuk instalasi lokal.
- Entri ZIP PPTX memakai timestamp tetap `2000-01-01`; tidak ada jam mesin.

### Determinisme

Demo dan metpen masing-masing dibangun dua kali ke direktori temp berbeda.
`cmp` kedua PPTX lolos (byte-identik), bukan sekadar hash kebetulan sama.
Transkrip demo juga identik. `build.json` hanya berbeda pada `duration_ms`;
`output_sha256` sama dengan hash berkas dan `warnings` tetap kosong.

### Baseline DOCX tetap berlaku

Baseline DOCX terbaru mencakup rebaseline caption native dan hash tabel di
atas: `1c77c90c` (thesis), `9393d302` (proposal), dan `0ba36b70`
(assignment). Jumlah halaman tetap 21, 9, dan 8. Perubahan mencakup field
`SEQ` caption/persamaan, `TOC \c`, penghapusan `w:updateFields`, serta cache
angka build caption; style tabel, border, `ListHeading`, `TableofFigures`, dan
`TableLayout` dari integrasi sebelumnya tetap berlaku. Daftar tabel, gambar,
dan persamaan kosong sampai Update Table dijalankan. Isi naskah tidak diubah.

### Cara menghasilkan ulang

```bash
export AUTOOFFICE_PLANTUML=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/plantuml.jar
export AUTOOFFICE_JAVA=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/jre/bin/java.exe
a=$(mktemp -d); b=$(mktemp -d)
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --out "$a"
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --out "$b"
sha256sum "$a/deck.pptx" "$b/deck.pptx"
cmp "$a/deck.pptx" "$b/deck.pptx"
```

Ulangi dua build terakhir dengan `C:/dev/apps/metpen/deck/deck.v2.yaml` untuk
metpen. Hitung chart, tabel, picture, dan notes dari PPTX: `ppt/charts/*.xml`,
`<a:tbl>` dan `<p:pic>` di `ppt/slides/*.xml`, serta `ppt/notesSlides/*.xml`.
`build.json` memuat `output_sha256`, `template_sha256`, dan `warnings`.

### Aturan perubahan baseline deck

Hash hanya boleh berubah bila penyebabnya bisa ditunjuk: isi YAML, template,
tema/token, renderer, atau versi PlantUML. Setiap perubahan wajib mencantumkan
artefak, penyebab, dan bukti dua build byte-identik pada commit baru. Perubahan
template wajib memperbarui `templates.sha256`; jangan menyalin hash ke dokumen.
Warning baru di atas 0 dianggap regresi sampai dijelaskan. Baseline tidak
boleh diperbarui hanya agar gate lulus. Tanggal dan commit diperbarui saat
re-baseline.

### Yang tidak dicakup (deck)

Pemeriksaan visual penuh, PowerPoint versi lain, Google Slides, kualitas isi
notes/transkrip, dan kesetiaan visual chart atau gambar.
