# CLI AutoOffice

`autooffice` adalah satu-satunya permukaan perintah AutoOffice. Tidak ada alias,
shim, atau entry point kedua. Kontrak normatifnya ada di
[kontrak CLI](../contracts/cli.md).

## Daftar isi

- [Perintah](#perintah)
- [Target](#target)
- [Penamaan output](#penamaan-output)
- [Flag](#flag)
- [Dry-run](#dry-run)
- [Check dan doctor](#check-dan-doctor)
- [Glosarium](#glosarium)
- [Font PPTX](#font-pptx)
- [Kode keluar](#kode-keluar)
- [Contoh](#contoh)

## Perintah

```text
autooffice build <input> --target <targets> [opsi]
autooffice check <input> [opsi]
autooffice doctor [opsi]
autooffice --version
autooffice --help
```

`autooffice` tanpa perintah menampilkan bantuan dan keluar dengan kode 0.

## Target

| Input | `docx` | `pptx` | `slides` |
| --- | --- | --- | --- |
| `.md` | ya | tidak | tidak |
| `.yaml` | tidak | ya | ya |

- Target dipisah koma dan spasi setelah koma boleh.
- Duplikat dihapus dan urutan kanonik dipakai: `docx` untuk `.md`, lalu
  `pptx,slides` untuk `.yaml`.
- `--target` wajib untuk `build`.
- Tidak ada target `pdf` atau `all`.
- `slides` untuk `.yaml` memerlukan extra `google` serta kredensial OAuth.
  Jalur offline untuk deck adalah `pptx`. Urutannya: validasi output/state →
  validasi deck dan aset → kredensial Google → build/publish.
- Input selain `.md` dan `.yaml` ditolak.
- DOCX memakai field native yang tidak diisi otomatis. Pengguna membuka DOCX
  di Word, menekan Ctrl+A lalu F9, sebelum review atau ekspor PDF.
- PDF diekspor manual dari Word atau PowerPoint; lihat
  [pdf-export.md](pdf-export.md).

## Penamaan output

### Input `.md`

- `<report_name>.docx` dari front matter. `report_name` wajib diisi.
- Manifest `build.json` di direktori output. Contoh di `examples/<nama>/`
  memakai `examples/<nama>/out/build.json`; `--out DIR` menghasilkan
  `<DIR>/build.json`.
- Intermediate `<report_name>.pandoc.docx` dan workspace
  `<report_name>.build/` hanya dipertahankan dengan `--keep`.
- `examples/<nama>/document.md` menulis final ke `examples/<nama>/out/`;
  dokumen pengguna menulis di direktori dokumen.
- `--out DIR` hanya memindahkan artefak final, termasuk manifest dan
  intermediate.
- Tidak ada manifest `.laporan/manifest.json`, review istilah, atau bookmark
  `pNNNN`.

### Input `.yaml`

- Target `pptx` menulis `<stem>.pptx`, `build.json`, dan
  `<stem>.transcript.md` bila `transcripts.md` ada.
- Target `slides` menulis state `.autooffice/state/<stem>.json` di samping YAML.
  PPTX dibangun di workspace sementara; tanpa `--keep`, workspace dihapus.
- State harus berupa berkas regular di dalam direktori deck; semua
  symlink/junction di `.autooffice`, termasuk yang menunjuk ke dalam deck,
  ditolak `CLI-STATE-PATH`. Berkas state read-only membuat dry-run atau build
  target `slides` menolak sebelum publish, sehingga tidak ada panggilan Google
  yang terlanjur berjalan.
- Workspace intermediate deck memakai `.<stem>-*` untuk target `pptx` dan
  `.<stem>-slides-*` untuk target `slides`. Contoh untuk `deck.yaml`:
  `.deck-*` dan `.deck-slides-*`. `--keep` mempertahankannya dan
  mencetak `[INFO] intermediate dipertahankan: <path>`.
- Cache PlantUML dan OMML berada di `.autooffice/cache/` di samping YAML.
- `--out DIR` hanya memindahkan artefak final dan workspace sementara. State
  dan cache tetap di samping YAML.
- Tidak ada `.autooffice-build/` atau `.autooffice/review/` pada alur deck v2.
- Tidak ada mode `--sync diff|pull|apply`.

## Flag

<!-- generated: cli-flags -->
| Perintah | Flag | Arti |
| --- | --- | --- |
| `build` | `--target TARGET` | Target dipisah koma: docx (md) atau pptx,slides (yaml). |
| `build` | `--out OUT` | Direktori output final. |
| `build` | `--theme THEME` | Theme deck: indigo atau hitam (hanya .yaml). |
| `build` | `--dry-run` | Validasi dan cetak rencana tanpa menulis output atau memanggil Google. |
| `build` | `--keep` | Pertahankan intermediate: DOCX/workspace .md atau workspace deck .yaml. |
| `build` | `--sync SYNC` | Mode sinkronisasi lama; tidak didukung deck v2 dan selalu ditolak. |
| `check` | `--target TARGET` | Target opsional; bawaannya semua target valid untuk input. |
| `check` | `--theme THEME` | Theme deck: indigo atau hitam (hanya .yaml). |
| `doctor` | `--target TARGET` | Target opsional: docx,pptx,slides. |
| `doctor` | `--json` | Cetak hasil sebagai JSON deterministik. |
<!-- /generated -->

`--out` harus menunjuk direktori, bukan berkas. `--theme` menimpa
`theme.name`. `--theme` untuk `.md` ditolak. `--keep` didukung untuk `.md` dan
`.yaml`; pada deck flag ini mempertahankan workspace `.<stem>-*` untuk `pptx`
atau `.<stem>-slides-*` untuk `slides` (mis. `laporan.yaml` menjadi
`.laporan-*`). `--sync` untuk deck selalu ditolak dengan kode keluar 2 dan
pesan `--sync tidak didukung untuk input deck`.

## Dry-run

`--dry-run` didukung untuk input `.md` dan `.yaml`. Untuk `.md`, dry-run
membaca dokumen, memvalidasi skema front matter, lalu memeriksa `report_name`;
caption, heading, dan aset tidak diperiksa pada tahap ini. Dry-run mencetak
target yang dijalankan serta file yang akan ditulis, tetapi tidak menulis file
atau state.

Untuk `.yaml`, dry-run memvalidasi schema v2, kontrak template, copy,
transkrip, serta keberadaan aset tanpa merender PlantUML/math dan tanpa
menulis output. Keluaran sukses memuat:

```text
[OK] dry-run deck.yaml: valid
[INFO] slide: 26
[INFO] target: pptx
```

Dry-run tidak membuat direktori output, state, atau workspace.

## Check dan doctor

`autooffice check <input>` tidak memanggil Pandoc atau Google.

- `.md`: skema front matter, caption tabel dan alt text gambar, serta urutan
  heading body. `check` tidak memeriksa keberadaan gambar atau bibliografi.
- `.yaml`: schema v2, kontrak template, copy checker, transkrip, serta
  keberadaan gambar dan `.puml`. Aset yang hilang atau keluar dari direktori
  deck dilaporkan sebagai `DECK-INPUT` dengan slide, slot, path relatif, dan
  path hasil resolve. `check` tidak merender PlantUML atau math.

`build` dan `--dry-run` menjalankan validasi aset yang sama; aset yang hilang
dilaporkan sebagai `[ERROR] DECK-INPUT` sebelum render atau sebelum dry-run
dinyatakan valid.

`check` juga menjalankan validasi baca-saja untuk nama input dan identitas
`.autooffice`. `check foo..yaml` dan `build foo..yaml` sama-sama gagal dengan
`CLI-INPUT-NAME`. Issue validasi deck dicetak dengan format
`[ERROR] <KODE>: <path>: <pesan>`.

`autooffice doctor` memeriksa Python, Pandoc, PlantUML, integritas aset font
pengukuran Liberation Sans, extra Google, kredensial OAuth lokal, dan izin
tulis workspace tanpa jaringan. Tambahkan `--json` untuk keluaran mesin yang
deterministik. `doctor` tetap berjalan tanpa extra `google`; pemeriksaan
Google dilaporkan belum terpasang dan pemeriksaan lain tetap dijalankan.
Target `slides` mewajibkan token Google. Tidak ada pemeriksaan Word,
PowerPoint, COM, atau `pywin32`.

Pemeriksaan `plantuml` melaporkan path jar dan Java dari environment, tanpa
memanggil engine atau memeriksa versi. Diagram memerlukan Java 21 dan
PlantUML; versi 1.2026.10 adalah acuan dokumentasi, bukan pemeriksaan runtime.
Deck memakai `AUTOOFFICE_PLANTUML` dan
`AUTOOFFICE_JAVA`. Rinciannya ada di [plantuml.md](plantuml.md).

## Glosarium

Istilah asing dibaca dari `terms.txt` di samping `document.md`, satu istilah
per baris. Baris kosong dan baris berawalan `#` diabaikan. Kunci `glossary` di
front matter menunjuk berkas lain; bila kunci itu diisi tetapi berkasnya tidak
ada, build gagal dengan `TERMS-GLOSSARY`. Istilah duplikat ditolak dengan
`TERMS-DUPLICATE`. Tidak ada flag glosarium tambahan.

## Font PPTX

Target `pptx` memakai family `Arial`. AutoOffice tidak menanam font ke PPTX
dan tidak memerlukan font terpasang di mesin build. Geometri teks berasal dari
template; Liberation Sans, font metrik-kompatibel Arial, dipakai untuk
mengukur tinggi tabel.

Di Android, Linux, atau lingkungan tanpa Arial, aplikasi dapat mengganti
Arial dengan Liberation Sans atau font substitusi lain. Tata letak umumnya
tetap sama, tetapi bentuk glyph dan rendering dapat berbeda. Bila PDF harus
tampil identik di semua perangkat, aktifkan embedding font saat mengekspor
dari Word atau PowerPoint. AutoOffice tidak menyediakan installer font.

## Kode keluar

| Kode | Arti |
| --- | --- |
| 0 | Sukses atau `check` tanpa temuan. |
| 1 | Validasi, build, coverage, dependency, Google, atau temuan check. |
| 2 | Argumen CLI salah (termasuk argparse), target tidak valid, kombinasi flag salah, input/output tidak sah, atau `report_name` kosong (`CLI-REPORT-NAME`). |
| 130 | Dibatalkan oleh pengguna (Ctrl+C). |

Kode exit 2 khusus deck:

- `CLI-INPUT-NAME` — stem input kosong, berakhir titik/spasi, reserved Windows,
  atau terlalu panjang.
- `CLI-STATE-PATH` — `.autooffice`/`state`/`cache` bukan direktori, ada
  symlink/junction di `.autooffice` (termasuk yang menunjuk ke dalam deck),
  atau state tidak dapat ditulis untuk target `slides`.
- `CLI-OUT-NOT-DIR` — `--out` menunjuk berkas atau leluhur output bukan
  direktori.
- `CLI-OUT-CREATE` — direktori output tidak dapat dibuat/diakses karena izin.

## Contoh

```bash
autooffice build document.md --target docx
autooffice build document.md --target docx --keep
autooffice build document.md --target docx --out out
autooffice build deck.yaml --target pptx --dry-run
autooffice build deck.yaml --target pptx
autooffice build deck.yaml --target slides
autooffice check document.md
autooffice check deck.yaml --target pptx
autooffice doctor --json
```
