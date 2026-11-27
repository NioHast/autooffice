# Troubleshooting

Jalankan perintah `doctor` lebih dulu untuk memisahkan masalah perkakas dari
masalah naskah:

```bash
uv run --project <repo> autooffice doctor
```

Perintah itu memeriksa Python, Pandoc, integritas aset font pengukuran
Liberation Sans, extra Google, kredensial OAuth, dan izin tulis workspace.
Exit code 1 berarti dependensi wajib belum lengkap. AutoOffice tidak memeriksa
Word, PowerPoint, COM, atau `pywin32`. Java dan PlantUML hanya dipakai saat
authoring figures, bukan saat build; lihat [figures.md](figures.md).

## Daftar isi

- [Caption tabel atau gambar](#caption-tabel-atau-gambar)
- [Front matter dan kunci konfigurasi](#front-matter-dan-kunci-konfigurasi)
- [Daftar isi dan daftar turunan](#daftar-isi-dan-daftar-turunan)
- [Gambar, figures, dan PNG tanpa source](#gambar-figures-dan-png-tanpa-source)
- [Pandoc tidak dapat dijalankan](#pandoc-tidak-dapat-dijalankan)
- [Python terlalu lama](#python-terlalu-lama)
- [`ruamel.yaml` atau YAML tidak valid](#ruamelyaml-atau-yaml-tidak-valid)
- [Word atau PDF](#word-atau-pdf)
- [Linux dan macOS](#linux-dan-macos)
- [Path dan aset](#path-dan-aset)
- [Output terkunci atau gagal ditulis](#output-terkunci-atau-gagal-ditulis)
- [Istilah dan glosarium](#istilah-dan-glosarium)
- [Bantuan lanjutan](#bantuan-lanjutan)

## Caption tabel atau gambar

Gejala:

```text
[ERROR] document.md:15: error: tabel tanpa caption; tambahkan baris ': Judul tabel' sebelum atau sesudah tabel, atau marker '<!-- tabel-transparan -->' / '<!-- tabel-tanpa-caption -->' bila tabel memang tanpa caption. [VAL-CAPTION]
[ERROR] document.md:19: error: gambar tanpa alt text; tulis ![deskripsi gambar](path) agar caption gambar terisi. [VAL-CAPTION]
```

Tindakan:

1. Tambahkan baris `: Judul tabel` sebelum atau sesudah tabel.
2. Ganti `![](gambar/x.png)` menjadi `![Deskripsi gambar](gambar/x.png)`.
3. Jalankan ulang `check`.
4. Build ulang.

Jangan menambahkan caption kosong atau nomor manual. Nomor caption dibuat dari
Heading 1 dan urutan tabel/gambar. Caption sumber hanya boleh berisi judul;
label dan nomor yang sudah tertulis ditolak dengan `CAPTION-TEXT-PREFIX`.

## Front matter dan kunci konfigurasi

Gejala:

```text
[ERROR] ...: label caption wajib diisi: table.label, figure.label [CAPTION-CONFIG]
[ERROR] ...: judul daftar isi wajib diisi di 'titles.toc' [TOC-TITLE]
[ERROR] ...: judul daftar pustaka wajib diisi di 'titles.bibliography' [BIBLIOGRAPHY-TITLE]
[ERROR] ...: kunci front matter tidak dikenal: daftar_gambar [CONFIG-UNKNOWN-KEY]
[ERROR] ...: report_name kosong; isi front matter sebelum build (CLI-REPORT-NAME)
```

Tindakan:

1. Isi `captions.table.label` dan `captions.figure.label`, atau set
   `captions.enabled: false` bila dokumen tidak memakai caption otomatis.
2. Isi `titles.toc` bila `toc` aktif. Tambahkan marker
   `<!-- daftar-isi -->` pada posisi daftar isi.
3. Isi `titles.bibliography` bila front matter memuat `bibliography` atau
   `csl`.
4. Isi `report_name`; kunci ini tidak punya default.
5. Hapus kunci yang tidak dikenal. Daftar kunci yang diterima ada di
   [document-format.md](document-format.md#front-matter).

`check` memvalidasi skema front matter, tetapi `report_name` kosong baru
ditolak saat `build`.

## Daftar isi dan daftar turunan

Gejala:

- daftar isi kosong setelah DOCX dibuka;
- daftar tabel, gambar, persamaan, atau lampiran kosong;
- build gagal dengan `TOC-MARKER-MISSING` atau `TOC-MARKER-UNEXPECTED`;
- build gagal dengan `LIST-TITLE`.

Tindakan:

1. Bila `toc` aktif, tulis `<!-- daftar-isi -->` pada posisi daftar isi.
2. Bila `toc: false`, hapus marker `<!-- daftar-isi -->`.
3. Untuk daftar turunan, tulis marker `<!-- daftar-tabel -->`,
   `<!-- daftar-gambar -->`, `<!-- daftar-persamaan -->`, atau
   `<!-- daftar-lampiran -->` pada posisi yang diinginkan.
4. Isi `titles.tables`, `titles.figures`, `titles.equations`, atau
   `titles.appendices` sesuai marker yang dipakai.
5. Build ulang, buka DOCX di Word, lalu tekan Ctrl+A dan F9 untuk caption
   serta daftar isi. DAFTAR TABEL/GAMBAR/PERSAMAAN memerlukan References >
   Update Table (`TablesOfFigures.Update`).

`check` tidak memeriksa keberadaan marker daftar. Marker baru diproses saat
build.

## Gambar, figures, dan PNG tanpa source

Gejala:

- build DOCX gagal dengan `DOCX-ASSET` karena gambar tidak ada, path keluar
  direktori, atau berkas bukan PNG/JPEG valid;
- build deck gagal dengan `DECK-INPUT` karena gambar tidak ada, path keluar
  direktori, atau berkas bukan PNG/JPEG valid;
- `kind: diagram` atau source `.puml` ditolak `DECK-SCHEMA`;
- PNG tidak berubah setelah source diubah;
- DOCX/PPTX menampilkan gambar lama.

Tindakan:

1. Pastikan source diagram ada di `figures/src/`.
2. Render ulang: `uv run python tools/figures/build.py --root . --render`.
3. Periksa konsistensi: `uv run python tools/figures/build.py --root . --strict`.
4. Rujuk PNG hasil render di `figures/out/` dari `document.md` atau
   `deck.yaml`.
5. Jangan mengedit PNG atau menyalin berkas output. Perbaiki source lalu
   render ulang.
6. Bila PNG tidak punya source, buat source yang menghasilkannya atau hapus
   PNG itu. Jangan menambah pengecualian manual.

Fence `{.plantuml ...}` ditolak `DOCX-ASSET`, dan block `diagram` ditolak
`DECK-SCHEMA`. Pindahkan diagram ke `figures/src/`, render, lalu rujuk PNG.
Java dan PlantUML hanya dipakai saat authoring; lihat
[plantuml.md](plantuml.md) dan [figures.md](figures.md).

Build DOCX/PPTX tidak membutuhkan Node.js, `npm`, Chromium, atau Graphviz.
Jangan memasang salah satu dari itu untuk memperbaiki gambar.

## Pandoc tidak dapat dijalankan

Gejala:

```text
[ERROR] PIPELINE-PANDOC: pandoc tidak dapat dijalankan: <detail sistem>
[ERROR] PIPELINE-PANDOC: pandoc gagal dengan status <kode>: <stderr Pandoc>
```

`doctor` juga menampilkan baris `pandoc` dengan detail `tidak ditemukan; install
Pandoc ...` bila executable tidak ada. Bila prasyarat test tidak terpenuhi,
pytest berhenti sebelum koleksi dengan pesan `Pandoc tidak ditemukan ...`.

Tindakan:

1. Pasang Pandoc; lihat label `Pandoc installation` di
   [registry referensi](../dev/references.md).
2. Pastikan `pandoc --version` berhasil dari shell yang sama.
3. Jalankan `doctor` lagi.

Pipeline mencari `pandoc` di `PATH`. Tidak ada variabel lingkungan pengganti
untuk executable Pandoc. Suite test juga mewajibkan Pandoc: `tests/conftest.py`
memeriksa `pandoc` di awal sesi dan pytest berhenti dengan kode keluar 1 bila
tidak ditemukan. Pasang Pandoc seperti langkah di atas, lalu jalankan ulang
`uv run pytest`. Tidak ada skip karena Pandoc atau filter.

## Python terlalu lama

Gejala:

```text
Python 3.14.x (butuh >=3.15)
```

Tindakan:

```bash
uv python install 3.15
uv sync --extra dev
```

`pyproject.toml` mensyaratkan Python 3.15. `uv run --project <repo>` memakai
environment proyek dan tidak memakai Python global secara diam-diam.

## `ruamel.yaml` atau YAML tidak valid

Gejala:

- `ModuleNotFoundError: No module named 'ruamel'`
- `front matter YAML tidak valid`
- `front matter belum ditutup`
- `kunci YAML duplikat`

Tindakan:

```bash
uv sync --project <repo> --extra dev
```

Periksa juga:

- berkas harus UTF-8;
- front matter dimulai `---` di baris pertama dan ditutup `---`;
- gunakan spasi, bukan tab;
- hindari anchor, alias, dan merge key agar front matter mudah dipindah
  antar-tool; engine menerimanya, sedangkan tag kustom ditolak dengan
  `CONFIG-YAML`;
- jangan menulis kunci duplikat.

## Word atau PDF

DOCX hasil build memakai field native. Caption tabel, gambar, dan persamaan
membawa cache angka build, tetapi daftar turunan tidak diisi otomatis dan PDF
tidak diekspor.

Gejala:

- daftar tabel, gambar, atau persamaan kosong;
- daftar isi kosong atau nomor halaman masih `0`/cache lama;
- PDF belum ada setelah build.

Tindakan:

1. Buka DOCX hasil build di Microsoft Word.
2. Pilih seluruh dokumen dengan Ctrl+A, lalu tekan F9 untuk caption dan daftar
   isi.
3. Untuk DAFTAR TABEL, DAFTAR GAMBAR, dan DAFTAR PERSAMAAN, gunakan
   References > Update Table (atau `TablesOfFigures.Update`). `Fields.Update`
   saja tidak memperbarui entri daftar turunan.
4. Periksa nomor halaman, caption, dan page break.
5. Ekspor PDF manual dari Word: File > Save As atau File > Export > Create
   PDF/XPS.

Tidak ada target `pdf` atau `all`. Build tidak memanggil Word, PowerPoint,
COM, atau `pywin32`. Alur ekspor lengkap ada di [pdf-export.md](pdf-export.md).

## Linux dan macOS

Di Linux dan macOS, DOCX dan PPTX dapat dibangun tanpa Word, PowerPoint, COM,
atau `pywin32`. Caption DOCX memakai cache build; daftar isi diperbarui dengan
Ctrl+A lalu F9 dan daftar tabel/gambar/persamaan dengan References > Update
Table di Word. PDF bukan target build; ekspor dilakukan manual.

Build tidak membutuhkan Office desktop dan tidak memiliki jalur PDF tersembunyi.

## Path dan aset

- Gunakan pemisah `/`, termasuk di Windows.
- `csl` dan `bibliography` boleh berupa path absolut; aset lokal disalin ke
  workspace dengan nama tetap `citation.csl` dan `references.bib`. Di DOCX,
  `custom.xml` membawa nama `csl`; properti `bibliography` di sana tercatat
  kosong.
- Path aset gambar pada `document.md` tidak divalidasi oleh engine. Penulis
  bertanggung jawab memakai path relatif yang benar dan memastikan berkasnya
  ada, biasanya foto di `gambar/` dan hasil figures di `figures/out/`.
- PNG wajib punya source di `figures/src/`; format gambar yang diterima hanya
  PNG dan JPEG.
- `check` deck memeriksa keberadaan gambar yang dirujuk, tanpa merender.
  `build` kemudian membaca aset tersebut.
- Bibliografi mengikuti path di front matter; nilai relatif dicari di direktori
  dokumen lalu direktori format, sedangkan nilai absolut dipakai langsung.
- Bungkus path berspasi dengan tanda kutip di shell.
- Untuk DOCX, `check` memeriksa front matter dan caption; keberadaan berkas
  gambar baru diuji saat build.

Untuk DOCX, pipeline tidak memeriksa path gambar. Bila berkas tidak ditemukan,
Pandoc menulis peringatan `Could not fetch resource ...` dan mengganti gambar
dengan alt text; build tetap berjalan. Untuk deck, schema menolak path absolut,
URL, dan `..`. `check`, `build`, dan `--dry-run` menolak gambar yang keluar
dari direktori deck dan berkas yang tidak ditemukan dengan
`[ERROR] DECK-INPUT`; pesan menyebut slide, slot, path relatif, serta lokasi
hasil resolusi.

## Output terkunci atau gagal ditulis

Gejala:

```text
Permission denied
file is being used by another process
```

Tindakan:

1. Tutup Word, LibreOffice, atau PDF viewer yang membuka berkas output. DOCX
   mengikuti `report_name`, misalnya `Tugas.docx`. PDF manual dapat terkunci
   bila sedang dibuka saat pengguna mengekspor ulang.
2. Pastikan direktori output dapat ditulis.
3. Build ulang.

Pipeline menulis output DOCX secara atomic. Kegagalan tidak boleh meninggalkan
DOCX setengah jadi di direktori tujuan. PDF adalah hasil ekspor manual dan
tidak ditulis oleh pipeline.

## Istilah dan glosarium

Gejala:

```text
istilah duplikat 'Machine Learning' pada baris 7; sudah ada pada baris 3 (TERMS-DUPLICATE)
glosarium tidak ditemukan: ... (TERMS-GLOSSARY)
glosarium harus UTF-8: ... (TERMS-GLOSSARY)
```

Tindakan:

1. Pastikan `terms.txt` berada di samping `document.md`, atau path pada kunci
   `glossary` benar.
2. Tulis satu istilah per baris. Baris kosong dan baris berawalan `#`
   diabaikan.
3. Hapus istilah duplikat; pencocokan duplikat tidak membedakan huruf
   besar-kecil.
4. Simpan berkas sebagai UTF-8, lalu build ulang.

Istilah dari `terms.txt` diterapkan otomatis saat build. Tidak ada file review
istilah dan tidak ada flag build tambahan. Istilah yang tidak ada di glosarium
tidak diubah.

## Bantuan lanjutan

- Periksa pesan `[ERROR]` lengkap; pesan menyebut path dan kode.
- Gunakan `--keep` untuk mempertahankan `<nama>.pandoc.docx` dan workspace
  `<nama>.build/`.
- Baca [document-format.md](document-format.md) untuk aturan sumber.
- Baca [cli.md](cli.md) untuk flag dan penamaan output.
