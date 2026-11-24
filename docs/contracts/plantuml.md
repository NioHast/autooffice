# Kontrak PlantUML

Status: F0 contract, version 1
Sumber: `AUTO_OFFICE_PLAN.md` bagian 4.8, 8.6, dan 18.7; penggantian mesin
diagram dicatat di [ADR 0014](../decisions/0014-plantuml.md).

Kontrak ini membekukan render PlantUML untuk fence DOCX dan block `diagram`
deck. Tidak ada implementasi PlantUML di Python: AutoOffice hanya membangun
argumen, menjalankan engine eksternal, memvalidasi PNG, dan menyimpan hasilnya.
Panduan pemakaian ada di [user/plantuml.md](../user/plantuml.md).

## Daftar Isi

- [Ruang lingkup](#ruang-lingkup)
- [API](#api)
- [Sumber dan path](#sumber-dan-path)
- [Tool, environment, dan output](#tool-environment-dan-output)
- [Error code](#error-code)
- [Cache](#cache)
- [Keamanan proses](#keamanan-proses)
- [Integrasi DOCX](#integrasi-docx)
- [Integrasi deck](#integrasi-deck)
- [Acceptance](#acceptance)

## Ruang lingkup

- Satu renderer PlantUML dipakai pipeline DOCX dan renderer deck; sumber deck
  satu `.puml`, satu fence DOCX satu diagram.
- Output selalu PNG; SVG, PDF, teks, dan gambar error bukan output sah.
- PlantUML dijalankan lokal: tanpa server, jaringan, browser, Node.js,
  Chromium, atau Graphviz saat build.
- Tidak ada fallback ke teks, shape, screenshot, atau gambar lama saat gagal.

## API

- `render_plantuml(source: Path, out: Path, *, theme: Theme, cache_dir: Path) -> Path`; `resolve_plantuml_source(deck_root: Path, relative_path: str) -> Path`
- `find_plantuml()`, `find_java()`, `plantuml_version(executable)`

`render_plantuml` merender satu `.puml`, mewajibkan `out` berakhiran `.png`,
memakai background dan fingerprint theme di cache, serta membuat `cache_dir`.
`resolve_plantuml_source` memvalidasi `source` relatif terhadap root deck.

`find_plantuml` mencari `AUTOOFFICE_PLANTUML` lalu `plantuml` di `PATH`;
`find_java` mencari `AUTOOFFICE_JAVA`, `JAVA_HOME/bin/java`, lalu `java` di
`PATH`. `plantuml_version` menolak versi di bawah 1.2026.10; untuk jar, versi
dibaca dari manifest tanpa JVM dan probe `--version` menjadi fallback. Semua
kegagalan memakai `PlantUmlError` dengan `code` `PLANTUML-*`; DOCX membungkus
kegagalan build dengan kode yang sama.

## Sumber dan path

- Satu block `diagram` deck merujuk tepat satu `.puml`; ekstensi lain ditolak
  sebelum engine dijalankan. Path wajib relatif, memakai `/`, tanpa segmen
  kosong, `.`, atau `..`; URL remote, UNC, path absolut, drive letter, dan
  backslash ditolak.
- Path hasil resolve wajib di bawah root deck. File tidak ada dan symlink yang
  keluar root ditolak sebagai error, bukan diagram kosong. Sumber `.puml` deck
  dibatasi 1.000.000 byte.
- Fence DOCX wajib memiliki caption tidak kosong, isi tidak kosong, dan fence penutup; fence biasa tidak disentuh.
- Direktif baca berkas/URL, termasuk `!include`, ditolak oleh `-secure`.

## Tool, environment, dan output

| Variabel | Arti |
| --- | --- |
| `AUTOOFFICE_PLANTUML` | Untuk diagram: path ke `plantuml.jar` atau executable; bila kosong, `plantuml` dicari di `PATH`. |
| `AUTOOFFICE_JAVA` | Path ke executable `java` untuk menjalankan jar. |
| `JAVA_HOME` | Fallback lokasi Java bila `AUTOOFFICE_JAVA` kosong. |

- Engine jar dijalankan sebagai `java -Djava.awt.headless=true -jar <jar>`.
- Versi acuan PlantUML 1.2026.10 dengan Java 21; renderer deck menolak versi lebih lama (`PLANTUML-VERSION`). `doctor` melaporkan path dan versi bila terbaca, tanpa menggagalkan `doctor`; build yang gagal tetap keras.
- Untuk jar, versi dibaca dari `META-INF/MANIFEST.MF` field
  `Implementation-Version` (tidak peka huruf besar-kecil, baris lanjutan
  disambung) tanpa JVM. Manifest yang hilang, lebih besar dari 64 KiB, rusak,
  atau memuat versi lama tidak dipakai; `--version` menjadi fallback. Versi yang
  terbaca di-cache per fingerprint executable.
- Perintah memakai PNG UTF-8 tanpa metadata, satu thread, berhenti pada error
  tanpa gambar error, layout Smetana (Graphviz via Java, bukan Graphviz eksternal), dpi 192, background
  theme, `-secure`, dan `-pipe`; sumber lewat stdin, PNG lewat stdout, tanpa
  `-o`/URL/path output. Background deck dari `theme.colors.background`; DOCX `white`.

### Validasi PNG

PNG valid hanya bila signature benar, `IHDR` pertama panjang 13 dan parameter
masuk akal, ada `IDAT`, `IEND` terakhir panjang nol tanpa data setelahnya,
semua CRC cocok, dan tidak ada chunk terpotong.

Cache hit memakai validasi yang sama. Entri tidak lengkap atau rusak dihapus
lalu dirender ulang; file rusak tidak pernah disalin ke output.

## Error code

Semua kode berprefix `PLANTUML-` kecuali `PLANTUML`; kegagalan menghentikan build tanpa PNG final.

| Target | Kode dan arti |
| --- | --- |
| bersama | `PLANTUML`: kegagalan umum; `PLANTUML-JAVA`: Java tidak ditemukan atau gagal dijalankan untuk jar; `PLANTUML-TIMEOUT`: render atau probe versi melewati batas waktu; `PLANTUML-OUTPUT`: PNG tidak dihasilkan, tidak lengkap, atau tidak valid; `PLANTUML-CACHE`: cache gagal dibaca, ditulis, atau disalin, atau path cache tidak sah. |
| deck | `PLANTUML-SOURCE`: path, ekstensi, ukuran, atau keberadaan sumber tidak sah; `PLANTUML-TOOL`: PlantUML tidak ditemukan; `PLANTUML-VERSION`: versi tidak terbaca atau di bawah 1.2026.10; `PLANTUML-RENDER`: proses gagal atau output melewati batas. |
| DOCX | `PLANTUML-INPUT`: caption, isi fence, atau susunan blok tidak sah; `PLANTUML-EXEC`: proses PlantUML tidak dapat dijalankan; `PLANTUML-FAILED`: PlantUML keluar dengan kode error lain; `PLANTUML-SYNTAX`: syntax error (exit code 200); `PLANTUML-NO-DIAGRAM`: sumber tidak memuat diagram (exit code 50); `PLANTUML-MISSING`: PlantUML dibutuhkan tetapi executable dan cache tidak tersedia. |

Pipeline DOCX melempar `PLANTUML-MISSING` bila diagram masih perlu dirender dan PlantUML tidak ditemukan setelah cache diperiksa; pesannya menyebut `AUTOOFFICE_PLANTUML`.

## Cache

Cache deck berada di `cache/plantuml/` workspace dan disalin dari dan ke
`.autooffice/cache/plantuml/` agar bertahan. Nama `plantuml-<sha256>.png`;
SHA-256 dari payload kanonik: hash isi `.puml`, fingerprint theme, versi PlantUML, dan opsi
(`format=png`, `dpi=192`, `layout=smetana`, `background`, `secure=true`).

Sidecar `plantuml-<sha256>.json` berisi `format`, `digest`, `source_sha256`,
`theme`, `plantuml_version`, `options`. Cache diperiksa sebelum PlantUML
diwajibkan; engine tersedia berarti digest penuh (versi ikut), engine tidak
tersedia atau versi tak terbaca berarti sidecar dengan sumber dan theme cocok,
PNG divalidasi lalu disalin tanpa PlantUML. Perubahan sumber, theme, versi, atau
opsi mengganti key; entri rusak atau bukan PNG lengkap dihapus dan dirender ulang.

Lapis pertama DOCX: `<stem>.build/gambar/plantuml-<hash>.png`; hash 12 karakter
dari isi diagram ternormalisasi dan `RenderOptions` (`dpi`, `background`), tanpa
versi engine. PNG valid dipakai ulang tanpa PlantUML.

Lapis kedua: `.laporan/cache/plantuml/` di samping dokumen, bertahan setelah
workspace dibersihkan. Kunci penuh = hash render + `RenderOptions` + fingerprint
executable (`path`, `mtime_ns`, `size`) + `SOURCE_DATE_EPOCH`; sidecar memuat
`format`, `digest`, `render_hash`, `options`, `fingerprint`,
`source_date_epoch`. Engine tersedia berarti digest penuh; bila tidak, pipeline
mencocokkan `render_hash`, opsi, dan `SOURCE_DATE_EPOCH`, memvalidasi PNG, lalu menyalinnya. Tanpa
kecocokan hasilnya `PLANTUML-MISSING`; entri rusak dihapus, kunci lain dibiarkan.

Direktori `.laporan`, `.laporan/cache`, dan `.laporan/cache/plantuml` ditolak
bila symlink/junction, bukan direktori, atau resolve keluar direktori dokumen;
entri symlink dihapus tanpa diikuti. PNG dan sidecar ditulis via temp, `flush`,
`fsync`, lalu `os.replace`; kegagalan cache menjadi `PLANTUML-CACHE`.

## Keamanan proses

- Sumber tidak tepercaya diperlakukan sebagai data, bukan argumen shell.
- Perintah dibangun dari daftar argumen tetap; tidak ada `shell=True`.
- Sumber dikirim lewat stdin dan PNG diterima lewat stdout (`-pipe`).
- `-secure` membatasi `!include` dan akses berkas atau URL dari diagram.
- Path deck dibatasi di bawah root deck dan diverifikasi setelah resolve.

| Resource | Deck | DOCX |
| --- | --- | --- |
| Ukuran sumber | 1.000.000 byte | divalidasi dari isi fence (tanpa batas byte terpisah) |
| Output PNG | 64 MiB | 32 MiB |
| Output teks proses | 64 KiB per stream | stderr di atas 64 KiB ditolak; pesan memuat 2.000 karakter terakhir |
| Render | 180 detik | 180 detik |
| Probe versi | 30 detik | Tidak dipanggil pipeline |

- Renderer deck memakai process group baru dan menghentikan seluruh pohon saat timeout; Windows Job Object dengan fallback `%SystemRoot%\System32\taskkill.exe /T`, POSIX `killpg`.
- Penyalinan PNG cache dan output deck memakai `tempfile.mkstemp`, `flush`, `fsync`, `os.replace`.
- Pipeline DOCX menulis PNG hanya setelah batas ukuran dan validasi PNG lolos.
- Timeout, exit code bukan nol, output kosong/terlalu besar, atau PNG tidak valid adalah error keras tanpa PNG final.

## Integrasi DOCX

- Render berjalan sebelum Pandoc, setelah validasi Markdown.
- Pipeline menyerahkan sumber lengkap `document.md` ke `render_plantuml_text`,
  mengekstrak fence `{.plantuml ...}`, dan merender PNG ke
  `<stem>.build/gambar/`. Front matter dibuang dari hasil teks setelah render
  agar nomor baris error PlantUML tetap menunjuk sumber asli.
- Fence diganti `![caption](gambar/plantuml-<hash>.png)`. Caption wajib dan
  menjadi alt text, bukan nomor manual; nomor `Gambar bab.n` diberikan filter
  caption.
- Pipeline mematerialisasi marker section di memori lalu menulis
  `<stem>.build/<stem>.materialized.md` satu kali, termasuk untuk dokumen tanpa
  blok, sehingga Pandoc menerima satu sumber body.
- Diagram identik dalam satu build hanya dirender sekali.
- `check` tidak merender PlantUML dan tidak memvalidasi isi fence; caption dan isi divalidasi saat build.

## Integrasi deck

- Block `diagram` memiliki field wajib `source` dan `alt`; field `caption`
  dihapus oleh ADR 0017.
- `source` menunjuk satu `.puml`; PlantUML tidak ditulis inline di YAML.
- Engine deck v2 merender lewat `autooffice.deck_next.media.plantuml` dengan
  `AUTOOFFICE_PLANTUML` (jar) dan `AUTOOFFICE_JAVA` tanpa fallback `PATH`;
  cache berada di `.autooffice/cache/plantuml/` di samping `deck.yaml`.
  Kegagalan memakai `DECK-INPUT`, `DECK-TOOL`, atau `DECK-RENDER`, bukan
  `PLANTUML-*`.
- `check` memvalidasi schema, path, ekstensi, dan alt tanpa merender.
- Renderer memanggil PlantUML hanya saat block `diagram` belum memiliki cache valid.
- PNG menjadi picture native pada kotak `PlacedBlock` dengan mode contain dan
  rasio aspek dipertahankan.
- Alt manusia ditulis ke `descr`; marker `autooffice:diagram:<slide>.<block>`
  ditulis ke `name` dan namespace `<slide>.<block>` ke `title`.
- Coverage memeriksa alt manusia. Keterangan diagram ditulis sebagai block
  `text` terpisah dengan `role: caption`; kegagalan render atau coverage membatalkan artefak final.
- Diagram di Google Slides tetap gambar, bukan node native.

## Acceptance

| Aturan | Test |
| --- | --- |
| Fake engine menulis PNG dengan argumen Smetana, dpi 192, dan `-secure`. | `tests/deck/media/test_plantuml.py` |
| Hanya `.puml` yang diterima; path keluar root, batas resource, PNG `IHDR`/`IDAT`/`IEND`, symlink, dan timeout ditolak. | `tests/deck/media/test_plantuml.py`, `tests/deck/media/test_plantuml_security.py` |
| Cache hit tidak merender ulang; cache valid dipakai tanpa engine; perubahan sumber, theme, versi, dan opsi mengganti key. | `tests/deck/media/test_plantuml.py` |
| Versi jar dibaca dari manifest; fallback `--version`; engine hilang atau versi lama gagal keras. | `tests/deck/media/test_plantuml.py` |
| `doctor` melaporkan pemeriksaan `plantuml`. | `tests/cli/test_doctor.py` |
| Fence DOCX wajib caption, diganti gambar, materialized ditulis sekali, cache persisten dipakai tanpa engine, dan syntax error tidak menulis PNG. | `tests/docx/test_plantuml_stage.py`, `tests/docx/test_pipeline_single_write.py` |
| Diagram masuk PPTX sebagai picture dengan alt; tidak ada fallback teks atau shape. | `tests/deck/render/pptx/test_diagram.py` |

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
