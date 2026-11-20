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

## Matriks target

| Input | `docx` | `pptx` | `slides` |
| --- | --- | --- | --- |
| `.md` | ya | tidak | tidak |
| `.yaml` | tidak | ya | ya |

- `slides` memerlukan extra `google` dan kredensial OAuth.
- `pptx` adalah jalur offline untuk deck.
- DOCX memakai field native yang tidak diisi otomatis. Pengguna membuka DOCX
  di Word, menekan Ctrl+A lalu F9, sebelum review atau ekspor PDF.
- PDF diekspor manual dari Word atau PowerPoint; tidak ada target PDF.

## Flag

| Flag | Perintah | Aturan |
| --- | --- | --- |
| `--out DIR` | `build` | Direktori output, dibuat bila belum ada; tidak boleh menunjuk berkas. |
| `--theme NAME` | `build`, `check` | `indigo` atau `hitam`; hanya input `.yaml`; error untuk `.md`. |
| `--dry-run` | `build` | Validasi dan cetak rencana; untuk `.md` hanya baca dokumen, front matter, dan `report_name`; untuk `.yaml` validasi deck penuh. Tidak menulis output, state, atau remote. |
| `--keep` | `build` | Mempertahankan intermediate `<stem>.pandoc.docx` dan workspace `<stem>.build`; hanya input `.md`; error untuk `.yaml`. |
| `--sync MODE` | `build` | Hanya input `.yaml` dengan target `slides`: `push` (default), `pull`, `diff`, `apply`. |

`check` dan `doctor` tidak menerima `--out` atau `--dry-run`; `check` tidak
pernah menulis output dan `doctor` hanya memeriksa environment.

`--sync` hanya valid bila target berisi `slides`. `pull`, `diff`, dan `apply`
memerlukan state dengan `presentation_id`.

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
- `<stem>.pptx` dan `<stem>.transcript.md` bila `transcripts.md` ada.
- Staging internal `<stem>.slides-upload.pptx`, bukan deliverable.
- State `.autooffice/state/<stem>.json`, cache `.autooffice/cache/`,
  intermediate `.autooffice-build/<stem>/`, dan review `.autooffice/review/`.
- `--out DIR` mengubah direktori artefak final saja. State, cache,
  intermediate, dan review tetap berada di samping YAML.

## Dry-run dan penulisan

`--dry-run` hanya tersedia pada `build`. Untuk input `.md`, dry-run membaca
`document.md`, memvalidasi skema front matter, lalu memeriksa `report_name`;
caption, heading body, dan aset tidak divalidasi pada tahap ini. Untuk input
`.yaml`, dry-run memvalidasi schema deck dan aset, menjalankan copy checker dan
transcript validation, menyusun compiler, layout measurement, dan coverage
plan, serta memvalidasi API lane yang diperlukan tanpa memanggil Office atau
jaringan. Dry-run mencetak file, target, aksi Google, dan rencana diff. Dry-run
tidak menulis file atau state dan tidak menulis ke Drive, Sheets, atau Slides.

File final ditulis atomik. Output yang sudah selesai tidak dihapus saat target
lain gagal, tetapi exit code tetap nonzero dan ringkasan diberikan.

## Exit code

| Kode | Arti |
| --- | --- |
| 0 | Sukses; `diff` dengan perbedaan tetap 0 karena operasi diff berhasil. |
| 1 | Validasi, build, coverage, dependency, Google, atau temuan check. |
| 2 | Argumen CLI salah (termasuk argparse), target tidak valid, kombinasi flag salah, atau `report_name` kosong (`CLI-REPORT-NAME`). |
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

`src/autooffice/cli/main.py` memetakan `DocxNextError`, `AutoOfficeError`, dan
`OSError` ke 1, lalu meneruskan `exit_code` milik `CliError`. `--help` dan
`--version` diselesaikan argparse dengan status 0; argumen yang tidak valid
keluar dengan status 2 sebelum perintah dijalankan.

Error validasi menyebut input, slide, block, key, dan field. Error aset
menyebut path relatif dan path absolut hasil resolusi. Error Google menyebut
operasi, file, dan langkah. Tidak ada traceback panjang kecuali environment
debug eksplisit dan tidak ada fallback diam-diam.

## Contoh

```bash
autooffice build examples/demo-deck/deck.yaml --target pptx --out out
autooffice build examples/demo-deck/deck.yaml --target slides --sync diff
autooffice build examples/thesis-single/document.md --target docx --keep
autooffice check examples/thesis-single/document.md
```

Perintah pertama menulis `out/deck.pptx` tanpa memanggil Google. Perintah kedua
hanya membaca remote dan menulis laporan diff di `.autooffice/review/`.
Perintah ketiga menulis DOCX dan `build.json` di direktori output serta
mempertahankan intermediate dan workspace.

## Pemetaan acceptance

| Invarian | Bukti |
| --- | --- |
| Permukaan perintah | `autooffice --help`; `tests/cli/test_cli.py`; `tests/cli/test_targets.py`. |
| Entry point filter | `autooffice-pandoc-filter`; `tests/cli/test_cli_filter_entry.py`; `tests/docx/test_filter_entry.py`. |
| Matriks target dan normalisasi | `tests/cli/test_targets.py`. |
| Flag, penamaan output, dan `--out` | `tests/cli/test_outputs.py`; `tests/cli/test_build_docx.py`. |
| Exit code dan error | `tests/cli/test_cli.py`; `tests/cli/test_build_docx.py`; `tests/cli/test_deck_build_errors.py`. |
| Dry-run tanpa efek samping | `tests/cli/test_build_deck.py`; fake Google. |
