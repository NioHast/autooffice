# Baseline keluaran contoh

Halaman ini mencatat baseline byte dan jumlah halaman DOCX untuk tiga contoh,
serta baseline byte PPTX untuk dua deck v2. Baseline dipakai sebagai pembanding
saat mengubah engine, filter, `reference.docx`, template deck, atau isi contoh;
angka di sini bukan jaminan kualitas visual.

Baseline deck v2 terakhir diukur dari kode pada commit `2727234` setelah
migrasi grid areas dan penyesuaian varian tabel; hasilnya dicatat sebagai
rebaseline pada commit `e8c2bc6`. Baseline DOCX tidak berubah.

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
| thesis-single | `e1dc4cb0dbe38777be44e014fefc34653f852ca801bf8fe064543bb6b18fc517` | 21 |
| proposal-single | `c36990265080096a28fa4e7440c3df4b52a94608858d8c4194894f456ddf2bb0` | 9 |
| assignment-single | `f235255d20b2ed1604d8c7d30f779b97fa810bc336afc75a36749d25a42e0f8e` | 8 |

Baseline ini diperbarui pada commit `d9e4efb` (`feat/docx-int`) setelah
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
tanpa style peran sel; marker tidak muncul sebagai teks. `tabel-tanpa-caption` tetap memakai tabel isi. Preflight
reference memeriksa id dan tipe style wajib. Persamaan dan lampiran ikut
terdampak karena judul daftarnya memakai `ListHeading`.

Ketiga contoh dibangun dua kali ke direktori berbeda dan byte-identik. Jumlah
halaman diukur pada 27 November 2026 dengan Word 16.0 build 16.0.20326 lewat
`uv run --with pywin32 python tools/quality/measure_table_style.py <docx>
--pages --check`; skrip membuka DOCX read-only, melakukan repaginasi, dan
tidak memperbarui field (tanpa F9).

## Kondisi pengukuran

- Commit `d9e4efb` (`feat/docx-int`).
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

| Template | sha256 |
| --- | --- |
| `template-indigo.pptx` | `ff90c26dde46d7feb92c110597e8af105e4cc891e4dfe811e93b08f7f4c6f819` |
| `template-hitam.pptx` | `aa96f669c02216b74059ef1452a1481a647f4c69c3317dc1195580106813ca6b` |

Kedua nilai sama dengan `src/autooffice/deck/data/templates/templates.sha256`
dan lolos `sha256sum -c templates.sha256` dari direktori template.

### Baseline

Baseline demo tidak disalin di sini. Sumber kebenarannya adalah
[`deck-baseline.json`](deck-baseline.json), yang memuat `source`, `sha256`,
`slides`, dan `theme`. Gate `deck-corpus` membangun demo dua kali dan
membandingkan hash kedua build dengan baseline; hash yang sama menunjukkan
output byte-identik. Jangan menyalin hash demo ke dokumen ini.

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
demo pada kondisi itu. Untuk verifikasi rilis, set
`AUTOOFFICE_REQUIRE_CORPUS=1` agar kondisi itu menjadi kegagalan.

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

| Artefak | Hash baru |
| --- | --- |
| Metpen | `c17cd412a6da2a6115933b2bab77d66c9b385fb1195994c67e2ca537d3f448bf` |
| `template-indigo.pptx` | `ff90c26dde46d7feb92c110597e8af105e4cc891e4dfe811e93b08f7f4c6f819` |
| `template-hitam.pptx` | `aa96f669c02216b74059ef1452a1481a647f4c69c3317dc1195580106813ca6b` |

Hash demo baru dicatat di [`deck-baseline.json`](deck-baseline.json), bukan
disalin ke dokumen ini.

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

Ketiga contoh DOCX dibangun ulang pada `d9e4efb` dan hash-nya sama dengan
tabel di atas: `e1dc4cb0` (thesis), `c3699026` (proposal), `f235255d`
(assignment). Jumlah halaman tetap 21, 9, dan 8. Perubahan mencakup tabel,
gambar, persamaan, dan lampiran melalui style peran sel, border, judul daftar,
kolom kanan/tengah, sel kosong, serta style `TableLayout` untuk tabel tata
letak; isi naskah tidak diubah.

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
template wajib memperbarui `templates.sha256`, tabel template, dan hash kedua
deck. Warning baru di atas 0 dianggap regresi sampai dijelaskan. Baseline tidak
boleh diperbarui hanya agar gate lulus. Tanggal dan commit diperbarui saat
re-baseline.

### Yang tidak dicakup (deck)

Pemeriksaan visual penuh, PowerPoint versi lain, Google Slides, kualitas isi
notes/transkrip, dan kesetiaan visual chart atau gambar.
