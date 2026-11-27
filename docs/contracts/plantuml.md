# Kontrak PlantUML

> **Status: dicabut oleh [ADR 0027](../decisions/0027-images-only.md).**
> Pipeline images-only tidak merender PlantUML di engine. Isi halaman ini
> dipertahankan sebagai catatan kontrak lama sampai lane kode images-only
> menghapus implementasi. Jangan menulis fence `{.plantuml ...}` atau block
> `diagram` baru; gunakan [panduan figures](../user/figures.md).

Kontrak ini membekukan render PlantUML untuk fence DOCX dan block `diagram`
deck. AutoOffice tidak mengimplementasikan PlantUML di Python; ia membangun
argumen, menjalankan engine eksternal, memvalidasi PNG, dan menyimpan hasilnya.

Status: dicabut oleh ADR 0027; perilaku lama masih ada sampai lane kode merge.
Sumber: `src/autooffice/deck/media/plantuml.py`,
`src/autooffice/docx/plantuml/`, dan
`tests/deck/test_plantuml.py`.

## Daftar Isi

- [Ruang lingkup](#ruang-lingkup)
- [Deck](#deck)
- [DOCX](#docx)
- [Batas resource](#batas-resource)
- [Keamanan proses](#keamanan-proses)
- [Acceptance](#acceptance)

## Ruang lingkup

- Output selalu PNG; SVG, PDF, teks, dan gambar error bukan output sah.
- PlantUML dijalankan lokal: tanpa server, jaringan, browser, Node.js,
  Chromium, atau Graphviz eksternal.
- Tidak ada fallback ke teks, shape, screenshot, atau gambar lama saat gagal.
- Diagram tetap gambar di Google Slides, bukan node native.

## Deck

- Block `diagram1` wajib `source` dan `alt`; `source` menunjuk satu `.puml`.
- `check` memvalidasi schema, path, ekstensi, dan alt tanpa merender.
- `build` merender lewat `autooffice.deck.media.plantuml.PlantUmlRenderer`.
- `AUTOOFFICE_PLANTUML` wajib menunjuk `plantuml.jar`; tidak ada fallback
  `PATH`.
- `AUTOOFFICE_JAVA` wajib menunjuk executable Java; tidak ada fallback
  `JAVA_HOME` atau `PATH` untuk deck.
- Engine tidak memeriksa versi PlantUML. Versi acuan dokumentasi adalah
  PlantUML 1.2026.10, tetapi kecocokan versi tidak ditegakkan runtime.
- Perintah: `java -Djava.awt.headless=true -jar <jar> -pipe -tpng -charset
  UTF-8 -secure`. Sumber lewat stdin, PNG lewat stdout.
- PNG divalidasi signature, chunk, IHDR, IDAT, dan IEND sebelum dipakai.
- Binder memasang PNG sebagai picture contain pada rect placeholder, dengan
  `alt` di `descr` dan nama shape sama dengan slot tanpa `ph_`.
- Cache berada di `.autooffice/cache/plantuml/` di samping `deck.yaml`. Nama
  entri adalah SHA-256 dari isi sumber dan opsi render; tidak ada sidecar.
- Kegagalan deck memakai `DECK-INPUT`, `DECK-TOOL`, `DECK-RENDER`, atau
  `DECK-OUTPUT`.

## DOCX

- Fence `{.plantuml ...}` wajib caption tidak kosong dan isi tidak kosong.
- `check` tidak merender PlantUML dan tidak memvalidasi isi fence.
- Pipeline merender sebelum Pandoc, menulis PNG ke `<stem>.build/gambar/`,
  mengganti fence dengan gambar Markdown, lalu mematerialisasi dokumen sekali.
- `AUTOOFFICE_PLANTUML` boleh menunjuk `plantuml.jar`, executable, atau skrip
  Python; bila kosong, `plantuml` dicari di `PATH`.
- Java dicari dari `AUTOOFFICE_JAVA`, lalu `JAVA_HOME/bin/java`, lalu `PATH`.
- Perintah DOCX memakai `--png --charset UTF-8 --disable-metadata --threads 1
  --stop-on-error --no-error-image --pragma layout=smetana`, opsi render,
  `-secure`, dan `-pipe`.
- Engine tidak memeriksa versi PlantUML.
- Cache DOCX memakai workspace `<stem>.build/gambar/plantuml-<hash>.png` dan
  cache persisten `.laporan/cache/plantuml/` dengan sidecar metadata. Detail
  kunci cache mengikuti `src/autooffice/docx/plantuml/cache.py`.
- Kegagalan DOCX memakai kode `PLANTUML-*` dari
  `src/autooffice/docx/plantuml/errors.py`.

## Batas resource

| Resource | Deck | DOCX |
| --- | --- | --- |
| Ukuran sumber | 1.000.000 byte | divalidasi dari isi fence; tanpa batas byte terpisah |
| Output PNG | 32 MiB | 32 MiB |
| Output teks proses | tidak ada batas eksplisit; pesan memuat 2.000 karakter terakhir stderr | stderr maksimum 64 KiB; pesan memuat 2.000 karakter terakhir |
| Timeout | 180 detik | 180 detik |
| Pemeriksaan versi | tidak ada | tidak ada |

## Keamanan proses

- Sumber diperlakukan sebagai data, bukan argumen shell.
- Perintah dibangun dari daftar argumen; tidak ada `shell=True`.
- Sumber dikirim lewat stdin dan PNG diterima lewat stdout (`-pipe`).
- `-secure` membatasi akses berkas dan URL dari diagram.
- Path deck dibatasi di bawah root deck dan diverifikasi setelah resolve.
- Error, timeout, output kosong, atau PNG tidak valid adalah error keras tanpa
  PNG final.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Deck menerima stdin, memakai `-pipe -tpng -secure`, dan menulis cache PNG. | `tests/deck/test_plantuml.py` |
| Batas sumber/PNG, path, symlink, timeout, dan PNG rusak ditolak. | `tests/deck/test_plantuml.py` |
| Cache hit tidak menjalankan engine; perubahan sumber/opsi mengganti key. | `tests/deck/test_plantuml.py` |
| Environment deck hilang gagal dengan `DECK-TOOL`. | `tests/deck/test_plantuml.py` |
| Diagram masuk PPTX sebagai picture dengan alt. | `tests/deck/test_build.py` |
| Fence DOCX, cache, dan materialization. | `tests/docx/test_plantuml_stage.py`, `tests/docx/test_pipeline_single_write.py` |
| `doctor` melaporkan PlantUML. | `tests/cli/test_doctor.py` |
