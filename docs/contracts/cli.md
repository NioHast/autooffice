# Kontrak CLI

Status: aktif, version 1
Sumber: perilaku `src/autooffice/cli/` saat ini.
Pemilik kontrak: integration owner.

## Tujuan

Kontrak ini membekukan permukaan perintah `autooffice`: nama perintah, matriks
target, penamaan output, exit code, dan aturan error. Tidak ada alias, shim,
atau subperintah kedua. Entry point filter yang dipanggil Pandoc bukan
subperintah pengguna.

## Daftar Isi

- [Invarian](#invarian)
- [Matriks target](#matriks-target)
- [Flag](#flag)
- [Keluaran JSON](#keluaran-json)
- [Penamaan output](#penamaan-output)
- [Dry-run dan penulisan](#dry-run-dan-penulisan)
- [Exit code](#exit-code)
- [Contoh](#contoh)
- [Pemetaan acceptance](#pemetaan-acceptance)

## Invarian

1. Perintah yang tersedia hanya:

```text
autooffice build <input> --target <targets> [opsi]
autooffice check <input> [opsi]
autooffice doctor [opsi]
autooffice --version
autooffice --help
```

   Entry point filter yang dipanggil Pandoc:

```text
autooffice-pandoc-filter
```

2. `--help` hanya menampilkan perintah yang didukung.
3. `--target` wajib untuk `build`. Target dipisah koma, spasi setelah koma
   boleh, duplikat dihapus, dan urutan kanonik dipertahankan.
4. Tidak ada target `pdf` atau `all`. Target hanya `docx` untuk `.md` serta
   `pptx` dan `slides` untuk `.yaml`.
5. Input selain `.md` dan `.yaml` ditolak. `docx` hanya untuk `.md`; `pptx`
   dan `slides` hanya untuk `.yaml`.
6. `--json` pada `build` dan `check` mencetak tepat satu objek JSON ke stdout.
   Tidak ada log manusia di stdout; warning dan error masuk ke field JSON.
   Exit code tidak berubah oleh `--json`.

## Matriks target

| Input | `docx` | `pptx` | `slides` |
| --- | --- | --- | --- |
| `.md` | ya | tidak | tidak |
| `.yaml` | tidak | ya | ya |

- `slides` memerlukan extra `google` dan kredensial OAuth.
- `pptx` adalah jalur offline untuk deck.
- `check`, `build`, dan `--dry-run` deck memvalidasi aset `image` dari
  `block.payload["source"]`. Aset yang hilang atau keluar dari direktori deck
  ditolak dengan `[ERROR] DECK-INPUT` yang menyebut slide, slot, path relatif,
  dan path hasil resolve.
- Target `slides` menjalankan urutan: validasi output/state (termasuk state
  yang dapat ditulis) → validasi deck dan aset → kredensial Google →
  build/publish. Deck invalid tidak memuat kredensial atau menyimpan token.
- Field DOCX diisi manual di Word sebelum review atau ekspor; lihat
  [panduan ekspor PDF](../user/pdf-export.md).
- Tidak ada target PDF; ekspor dilakukan di luar CLI.

## Flag

| Flag | Perintah | Aturan |
| --- | --- | --- |
| `--out DIR` | `build` | Direktori output, dibuat bila belum ada; tidak boleh menunjuk berkas. |
| `--theme NAME` | `build`, `check` | `indigo` atau `hitam`; hanya input `.yaml`; error untuk `.md`. |
| `--dry-run` | `build` | Didukung untuk `.md` dan `.yaml`; memvalidasi input dan mencetak rencana tanpa menulis output, state, atau remote. |
| `--keep` | `build` | Mendukung `.md` dan `.yaml`; mempertahankan intermediate atau workspace sementara. |
| `--sync MODE` | `build` | Tidak didukung untuk `.yaml`; mode valid ditolak dengan exit 2, kode `CLI-SYNC-TARGET`, dan pesan `--sync tidak didukung untuk input deck`; mode asing memakai `CLI-SYNC-MODE`. |
| `--json` | `build`, `check`, `doctor` | Satu objek JSON deterministik di stdout; warning dan error masuk ke field JSON. |

`check` dan `doctor` tidak menerima `--out` atau `--dry-run`; `check` tidak
pernah menulis output dan `doctor` hanya memeriksa environment. `check` pada
`.yaml` menerima `--target` dan `--theme`, tetapi `--target` hanya divalidasi
dan tidak mempersempit pemeriksaan.

`check` pada `.md` juga menolak kegagalan statis yang pasti terjadi saat
build: prefix caption manual pada caption tabel, alt text gambar, atau label
persamaan memakai kode `CAPTION-TEXT-PREFIX` saat caption aktif dan
`PACKAGE-VERIFY` saat caption nonaktif; fence PlantUML atau `{.plantuml}`
memakai kode `DOCX-ASSET`. Validasi ini tidak memanggil Pandoc dan tidak
memeriksa keberadaan berkas gambar.

Tidak ada mode sync deck. Target `slides` selalu push satu arah; `pull`,
`diff`, dan `apply` tidak tersedia.

## Keluaran JSON

`--json` tersedia pada `build` dan `check`. `doctor` memakai flag yang sama
dengan bentuk laporan doctor sendiri.

Invarian:

- Stdout memuat tepat satu objek JSON, tanpa log manusia. Warning dan error
  tidak dicetak sebagai baris `[OK]`/`[ERROR]` di stdout; keduanya masuk ke
  field JSON.
- Argparse yang menolak argumen tetap menulis pesan pemakaian ke stderr,
  sedangkan stdout tetap berisi satu objek JSON dengan issue `CLI-ARGS` dan
  exit code 2.
- Kunci diurutkan secara deterministik dan string tidak di-escape ke ASCII.
  Konsumen harus membaca nama field, bukan urutan kunci.
- Exit code tetap 0/1/2. `--json` tidak menambah kode keluar baru.

Bentuk `check --json`:

```json
{"issues": [], "kind": "docx", "ok": true, "warnings": []}
```

Bentuk `build --json`:

```json
{"dry_run": false, "issues": [], "kind": "deck", "manifest": "out/build.json", "ok": true, "output": "out/deck.pptx", "pages": null, "presentation_url": null, "slides": 2, "warnings": []}
```

Field:

| Field | Tipe | Aturan |
| --- | --- | --- |
| `ok` | boolean | `true` bila exit code 0 dan tidak ada issue `error`. Warning tidak menggagalkan. |
| `kind` | string atau null | `docx`, `deck`, atau `null` bila input tidak dapat dikenali. |
| `issues` | array | Setiap item `{code, path, severity, message}`; `severity` hanya `error` atau `warning`. |
| `warnings` | array string | Warning manusia yang tidak menjadi issue. |
| `output` | string atau null | Path artefak final berbentuk berkas; `null` bila belum ada artefak, termasuk dry-run, target `slides` tanpa berkas lokal, atau build yang gagal sebelum menulis. Pada build parsial, berisi path artefak yang sudah selesai. Hanya pada `build`. |
| `presentation_url` | string atau null | URL Google Slides untuk target `slides`; `null` untuk target lain, dry-run, atau bila publish gagal. Hanya pada `build`. |
| `manifest` | string atau null | Path manifest build; `null` bila tidak ada atau pada dry-run. Hanya pada `build`. |
| `slides` | integer atau null | Jumlah slide deck; `null` untuk DOCX. Hanya pada `build`. |
| `pages` | integer atau null | Jumlah halaman bila diukur; `null` bila tidak diukur. Hanya pada `build`. |
| `dry_run` | boolean | `true` bila perintah dijalankan dengan `--dry-run`; `false` untuk build biasa. Hanya pada `build`. |

`check` tidak memuat `output`, `presentation_url`, `manifest`, `slides`,
`pages`, atau `dry_run`. `build` selalu memuat seluruh field di atas.

## Penamaan output

Input `.md`:

- `<report_name>.docx` dari front matter.
- Manifest `build.json` di direktori output; `--out DIR` menggantinya menjadi
  `<DIR>/build.json`.
- Intermediate `<report_name>.pandoc.docx` ditulis pipeline di direktori output;
  CLI menghapusnya setelah build kecuali `--keep`.
- Workspace `<report_name>.build` di direktori output; pipeline menghapusnya di
  blok `finally` kecuali `--keep`.
- `examples/<name>/document.md` default ke `examples/<name>/out/`.
- `--out DIR` hanya menimpa direktori output final, termasuk lokasi manifest,
  intermediate, dan workspace.

Input `.yaml`:

- Output default di samping YAML, kecuali `examples/<name>/` memakai
  `examples/<name>/out/`.
- Target `pptx` menulis `<stem>.pptx`, `build.json`, dan `<stem>.transcript.md`
  bila `transcripts.md` ada.
- Target `slides` membangun PPTX di workspace sementara, meng-upload, dan
  menulis state `.autooffice/state/<stem>.json` di samping YAML. Tanpa
  `--keep`, PPTX sementara tidak ditinggalkan. Keberhasilan `slides`
  melaporkan URL presentasi di `presentation_url`; `output` tetap `null`
  karena tidak ada artefak berkas final di mesin lokal.
- Workspace target `pptx` memakai pola `.<stem>-*`; target `slides` memakai
  `.<stem>-slides-*`. Untuk `deck.yaml`, contohnya `.deck-*` dan
  `.deck-slides-*`. `--keep` mempertahankannya dan mencetak
  `[INFO] intermediate dipertahankan: <path>`.
- Cache OMML berada di `.autooffice/cache/`. Tidak ada cache render diagram
  karena gambar sudah dirender di luar engine.
- `--out DIR` mengubah direktori artefak final. State dan cache tetap berada
  di samping YAML.

Tidak ada `.autooffice-build/` atau `.autooffice/review/` pada alur deck v2.

## Dry-run dan penulisan

`--dry-run` tersedia untuk `.md` dan `.yaml`. Untuk `.md`, dry-run membaca
`document.md`, memvalidasi skema front matter, lalu memeriksa `report_name`;
caption, heading body, dan aset tidak divalidasi pada tahap ini. Untuk
`.yaml`, dry-run memvalidasi schema v2, kontrak template, copy, transkrip, dan
keberadaan aset, tetapi tidak merender gambar atau math.

Dry-run tidak menulis output, state, atau workspace dan tidak memanggil
Google. Untuk deck, keluaran sukses memuat `[OK] dry-run <input>: valid`,
`[INFO] slide: N`, dan `[INFO] target: <targets>`; peringatan copy dicetak
tanpa mengubah exit code, sedangkan error copy atau aset mengembalikan 1.
Dengan `--json`, dry-run memuat `"dry_run": true`, sedangkan `output` dan
`manifest` bernilai `null` karena belum ada artefak yang dibuat.

File final ditulis atomik. Output yang sudah selesai tidak dihapus saat target
lain gagal, tetapi exit code tetap nonzero, warning tetap dilaporkan, dan
`output` memuat path artefak yang sudah selesai (misalnya PPTX saat target
Slides gagal).

## Exit code

| Kode | Arti |
| --- | --- |
| 0 | Sukses. |
| 1 | Validasi, build, coverage, dependency, Google, atau temuan check. |
| 2 | Argumen CLI salah (termasuk argparse), target tidak valid, kombinasi flag salah, input/output tidak sah, atau `report_name` kosong (`CLI-REPORT-NAME`). |
| 130 | Dibatalkan oleh pengguna (Ctrl+C). |

### Semantik exit code

- `0` — sukses. Perintah selesai tanpa error dan `main` mengembalikan 0.
- `1` — perintah gagal dijalankan: error domain (`DocxNextError`,
  `AutoOfficeError`) atau IO (`OSError`). `CliError` juga memakai `exit_code=1`
  untuk kegagalan validasi dan build.
- `2` — cara pakai salah. argparse menolak argumen dengan `SystemExit(2)`, dan
  `CliError` memakai `exit_code=2` untuk target atau kombinasi flag yang salah,
  termasuk `CLI-REPORT-NAME` saat `report_name` kosong.
- `130` — `KeyboardInterrupt` ditangkap `main` dan dikembalikan sebagai 130.

### Kode exit 2 khusus deck

- `CLI-INPUT-NAME` — stem input tidak sah: kosong, berakhir titik/spasi,
  reserved Windows, atau terlalu panjang.
- `CLI-STATE-PATH` — `.autooffice`, `state`, `cache`, atau subdirektorinya bukan
  direktori, ada symlink/junction di `.autooffice` (termasuk yang menunjuk ke
  dalam deck), atau direktori state tidak dapat ditulis untuk target `slides`.
- `CLI-OUT-NOT-DIR` — `--out` menunjuk berkas, atau leluhur direktori output
  bukan direktori.
- `CLI-OUT-CREATE` — direktori output tidak dapat dibuat/diakses karena izin.

`check` menjalankan validasi baca-saja untuk nama input dan identitas
`.autooffice`; ia tidak membuat direktori atau state. Karena itu `check
foo..yaml` dan `build foo..yaml` sama-sama gagal dengan `CLI-INPUT-NAME`.
`build` dan `--dry-run` memakai validasi output/state yang sama sebelum menulis
atau membuat workspace.

Issue validasi deck dicetak dengan format:

```text
[ERROR] <KODE>: <path>: <pesan>
```

Format itu berlaku pada mode manusia. Dengan `--json`, issue yang sama masuk
ke array `issues` sebagai `{code, path, severity, message}` dan tidak dicetak
sebagai baris teks di stdout.

Ini berlaku untuk `DECK-INPUT` (termasuk aset), `DECK-SCHEMA`,
`DECK-TEMPLATE`, error copy, dan error transkrip. Error aset menyebut slide,
slot, path relatif, dan path absolut hasil resolusi. Error Google menyebut
operasi dan langkah. Tidak ada traceback panjang kecuali environment debug
eksplisit dan tidak ada fallback diam-diam.

`src/autooffice/cli/main.py` memetakan `DocxNextError`, `AutoOfficeError`, dan
`OSError` ke 1, lalu meneruskan `exit_code` milik `CliError`. `--help` dan
`--version` diselesaikan argparse dengan status 0; argumen yang tidak valid
keluar dengan status 2 sebelum perintah dijalankan.

## Contoh

```bash
autooffice build examples/demo-deck/deck.yaml --target pptx --dry-run
autooffice build examples/demo-deck/deck.yaml --target pptx --out out
autooffice build examples/demo-deck/deck.yaml --target slides
autooffice build examples/thesis-single/document.md --target docx --keep
autooffice check examples/thesis-single/document.md
autooffice check examples/thesis-single/document.md --json
autooffice build examples/thesis-single/document.md --target docx --json
```

Perintah pertama hanya memvalidasi dan mencetak slide/target. Perintah kedua
menulis `out/deck.pptx` dan `out/build.json` tanpa memanggil Google.
Perintah ketiga membangun dan mem-push presentasi baru, lalu menulis state di
samping YAML. Perintah keempat menulis DOCX dan `build.json` serta
mempertahankan intermediate dan workspace.

## Pemetaan acceptance

| Invarian | Bukti |
| --- | --- |
| Permukaan perintah | `autooffice --help`; `tests/cli/test_cli.py`; `tests/cli/test_targets.py`. |
| Entry point filter | `autooffice-pandoc-filter`; `tests/cli/test_cli_filter_entry.py`; `tests/docx/test_filter_entry.py`. |
| Matriks target dan normalisasi | `tests/cli/test_targets.py`. |
| Flag, penamaan output, dan `--out` | `tests/cli/test_outputs.py`; `tests/cli/test_build_docx.py`. |
| Exit code dan error | `tests/cli/test_cli.py`; `tests/cli/test_build_docx.py`; `tests/cli/test_deck_build.py`. |
| Keluaran JSON `check`/`build` | `tests/cli/test_cli_json.py`. |
| Dry-run DOCX/deck dan penolakan sync deck | `tests/cli/test_build_docx.py`, `tests/cli/test_deck_build.py`, `tests/cli/test_cli.py`. |
