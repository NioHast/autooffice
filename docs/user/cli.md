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
- [Keluaran JSON](#keluaran-json)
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
  Jalur offline untuk deck adalah `pptx`. Urutannya: validasi output dan state,
  validasi isi deck serta aset, kredensial Google, lalu build dan publish.
- Input selain `.md` dan `.yaml` ditolak.
- DOCX memakai field native dengan cache caption dari build. Pengguna membuka
  DOCX di Word dan menekan Ctrl+A lalu F9 untuk caption/TOC; DAFTAR
  TABEL/GAMBAR/PERSAMAAN memerlukan References > Update Table
  (`TablesOfFigures.Update`) sebelum review atau ekspor PDF.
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
  URL presentasi dilaporkan di `presentation_url`; `output` tetap `null`
  karena tidak ada berkas final lokal untuk target ini.
- State harus berupa berkas regular di dalam direktori deck; semua
  symlink/junction di `.autooffice`, termasuk yang menunjuk ke dalam deck,
  ditolak `CLI-STATE-PATH`. Berkas state read-only membuat dry-run atau build
  target `slides` menolak sebelum publish, sehingga tidak ada panggilan Google
  yang terlanjur berjalan.
- Workspace intermediate deck memakai `.<stem>-*` untuk target `pptx` dan
  `.<stem>-slides-*` untuk target `slides`. Contoh untuk `deck.yaml`:
  `.deck-*` dan `.deck-slides-*`. `--keep` mempertahankannya dan
  mencetak `[INFO] intermediate dipertahankan: <path>`.
- Cache OMML berada di `.autooffice/cache/` di samping YAML.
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
| `build` | `--json` | Cetak hasil sebagai JSON deterministik; log manusia ditekan. |
| `check` | `--target TARGET` | Target opsional; bawaannya semua target valid untuk input. |
| `check` | `--theme THEME` | Theme deck: indigo atau hitam (hanya .yaml). |
| `check` | `--json` | Cetak hasil sebagai JSON deterministik; log manusia ditekan. |
| `doctor` | `--target TARGET` | Target opsional: docx,pptx,slides. |
| `doctor` | `--json` | Cetak hasil sebagai JSON deterministik. |
<!-- /generated -->

`--out` harus menunjuk direktori, bukan berkas. `--theme` menimpa
`theme.name`. `--theme` untuk `.md` ditolak. `--keep` didukung untuk `.md` dan
`.yaml`; pada deck flag ini mempertahankan workspace `.<stem>-*` untuk `pptx`
atau `.<stem>-slides-*` untuk `slides` (mis. `laporan.yaml` menjadi
`.laporan-*`). `--sync` untuk deck selalu ditolak dengan kode keluar 2 dan
pesan `--sync tidak didukung untuk input deck`. `--json` berlaku untuk
`build`, `check`, dan `doctor`; bentuknya dijelaskan di
[Keluaran JSON](#keluaran-json).

## Dry-run

`--dry-run` didukung untuk input `.md` dan `.yaml`. Untuk `.md`, dry-run
membaca dokumen, memvalidasi skema front matter, lalu memeriksa `report_name`;
caption, heading, dan aset tidak diperiksa pada tahap ini. Dry-run mencetak
target yang dijalankan serta file yang akan ditulis, tetapi tidak menulis file
atau state.

Untuk `.yaml`, dry-run memvalidasi schema v2, kontrak template, copy,
transkrip, serta keberadaan aset tanpa merender gambar/math dan tanpa
menulis output. Keluaran sukses memuat:

```text
[OK] dry-run deck.yaml: valid
[INFO] slide: 26
[INFO] target: pptx
```

Dry-run tidak membuat direktori output, state, atau workspace. Dengan
`--json`, hasil dry-run memuat `"dry_run": true`, `output` `null`, dan
`manifest` `null` karena belum ada artefak yang ditulis.

## Keluaran JSON

`build` dan `check` menerima `--json` (selain `doctor --json`). Untuk `build`
dan `check`, stdout hanya berisi satu objek JSON; log manusia ditekan dan
warning/error dipindahkan ke field JSON. Argparse yang menolak argumen tetap
menulis pesan pemakaian ke stderr, tetapi stdout tetap satu objek JSON.

`check --json`:

```json
{"issues": [], "kind": "docx", "ok": true, "warnings": []}
```

`build --json`:

```json
{"dry_run": false, "issues": [], "kind": "docx", "manifest": "out/build.json", "ok": true, "output": "out/Tugas.docx", "pages": null, "presentation_url": null, "slides": null, "warnings": []}
```

Field yang selalu ada:

| Field | Isi |
| --- | --- |
| `ok` | `true` bila exit code 0 dan tidak ada issue `error`. Warning tidak menggagalkan. |
| `kind` | `docx`, `deck`, atau `null` bila input tidak dapat dikenali. |
| `issues` | Daftar issue `{code, path, severity, message}`; `severity` hanya `error` atau `warning`. |
| `warnings` | Daftar string warning manusia. |
| `output` | Path artefak final berbentuk berkas, atau `null` bila belum ada artefak. Pada build parsial, berisi path artefak yang sudah selesai. Hanya pada `build`. |
| `presentation_url` | URL Google Slides untuk target `slides`, atau `null` untuk target lain, dry-run, atau publish gagal. Hanya pada `build`. |
| `manifest` | Path `build.json`, atau `null` bila tidak ada atau pada dry-run. Hanya pada `build`. |
| `slides` | Jumlah slide deck, atau `null` untuk DOCX. Hanya pada `build`. |
| `pages` | Jumlah halaman bila diukur; saat ini DOCX dan deck memakai `null`. Hanya pada `build`. |
| `dry_run` | `true` bila perintah memakai `--dry-run`, selain itu `false`. Hanya pada `build`. |

Dry-run dengan `--json` memakai `"dry_run": true`, `output` `null`, dan
`manifest` `null` karena belum ada artefak. Jika PPTX selesai lalu target
Slides gagal, `ok` bernilai `false`, tetapi `output` tetap berisi path PPTX
dan warning tetap dilaporkan.

`--json` tidak mengubah exit code: 0 sukses, 1 kegagalan validasi/build, 2
pemakaian salah. Jangan mengandalkan urutan key JSON; pakai nama field.
`doctor --json` memakai bentuk laporan doctor sendiri, bukan bentuk `build`
atau `check` di atas.

## Check dan doctor

`autooffice check <input>` tidak memanggil Pandoc atau Google.

- `.md`: skema front matter, caption tabel dan alt text gambar, urutan heading
  body, prefix caption manual, serta fence PlantUML. Prefix caption manual
  dilaporkan sebagai `CAPTION-TEXT-PREFIX` saat caption aktif atau
  `PACKAGE-VERIFY` saat caption nonaktif; fence PlantUML dilaporkan sebagai
  `DOCX-ASSET`. `check` tidak memeriksa keberadaan gambar atau bibliografi dan
  tidak memanggil Pandoc.
- `.yaml`: schema v2, kontrak template, copy checker, transkrip, serta
  keberadaan gambar. Aset yang hilang atau keluar dari direktori deck
  dilaporkan sebagai `DECK-INPUT` dengan slide, slot, path relatif, dan path
  hasil resolve. `check` tidak merender gambar atau math.

`build` dan `--dry-run` menjalankan validasi aset yang sama; aset yang hilang
dilaporkan sebagai `[ERROR] DECK-INPUT` sebelum render atau sebelum dry-run
dinyatakan valid.

`check` juga menjalankan validasi baca-saja untuk nama input dan identitas
`.autooffice`. `check foo..yaml` dan `build foo..yaml` sama-sama gagal dengan
`CLI-INPUT-NAME`. Issue validasi deck dicetak dengan format
`[ERROR] <KODE>: <path>: <pesan>` pada mode manusia; dengan `--json`, issue
masuk ke field `issues`.

`autooffice doctor` memeriksa Python, Pandoc, integritas aset font pengukuran
Liberation Sans, extra Google, kredensial OAuth lokal, dan izin tulis
workspace tanpa jaringan. Tidak ada pemeriksaan PlantUML atau Java. Tambahkan
`--json` untuk keluaran mesin yang deterministik. `doctor` tetap berjalan tanpa extra `google`;
pemeriksaan Google dilaporkan belum terpasang dan pemeriksaan lain tetap
dijalankan. Target `slides` mewajibkan token Google. Tidak ada pemeriksaan
Word, PowerPoint, COM, atau `pywin32`.

Java dan PlantUML hanya dibutuhkan saat authoring figures, bukan saat build.
Rinciannya ada di [figures.md](figures.md).

## Glosarium

Istilah asing dibaca dari `terms.txt` di samping `document.md`. Format berkas,
kunci `glossary`, dan kode error `TERMS-*` ada di
[document-format.md](document-format.md#istilah). Tidak ada flag glosarium
tambahan.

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
autooffice build document.md --target docx --json
autooffice build document.md --target docx --keep
autooffice build document.md --target docx --out out
autooffice build deck.yaml --target pptx --dry-run
autooffice build deck.yaml --target pptx
autooffice build deck.yaml --target pptx --json
autooffice build deck.yaml --target slides
autooffice check document.md
autooffice check document.md --json
autooffice check deck.yaml --target pptx
autooffice doctor --json
```
