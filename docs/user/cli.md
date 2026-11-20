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
  Jalur offline untuk deck adalah `pptx`.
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

- `<stem>.pptx` dan `<stem>.transcript.md` bila `transcripts.md` ada.
- Staging internal `<stem>.slides-upload.pptx`.
- State `.autooffice/state/<stem>.json`, cache `.autooffice/cache/`, review
  `.autooffice/review/`, dan intermediate `.autooffice-build/<stem>/`.
- `--out DIR` hanya memindahkan artefak final. State, cache, intermediate,
  dan review tetap di samping YAML agar pembersihan workspace aman.
- Mode `--sync diff|pull|apply` tidak merender dan tidak membuat workspace;
  mode tersebut juga tidak menghapus `.autooffice-build/<stem>/` yang sudah
  ada.

## Flag

<!-- generated: cli-flags -->
| Perintah | Flag | Arti |
| --- | --- | --- |
| `build` | `--target TARGET` | Target dipisah koma: docx (md) atau pptx,slides (yaml). |
| `build` | `--out OUT` | Direktori output final. |
| `build` | `--theme THEME` | Theme deck: indigo atau hitam (hanya .yaml). |
| `build` | `--dry-run` | Validasi dan cetak rencana tanpa menulis output atau memanggil Google. |
| `build` | `--keep` | Pertahankan intermediate DOCX (hanya .md). |
| `build` | `--sync SYNC` | Mode Google Slides: push (default), pull, diff, atau apply (hanya target slides). |
| `check` | `--target TARGET` | Target opsional; bawaannya semua target valid untuk input. |
| `check` | `--theme THEME` | Theme deck: indigo atau hitam (hanya .yaml). |
| `doctor` | `--target TARGET` | Target opsional: docx,pptx,slides. |
| `doctor` | `--json` | Cetak hasil sebagai JSON deterministik. |
<!-- /generated -->

`--out` harus menunjuk direktori, bukan berkas. `--theme` menimpa
`theme.name`. `--theme` untuk `.md`, `--keep` untuk `.yaml`, dan `--sync`
tanpa target `slides` ditolak dengan kode keluar 2.

## Dry-run

`--dry-run` hanya tersedia pada `build`. Untuk `.md`, dry-run membaca dokumen,
memvalidasi skema front matter, lalu memeriksa `report_name`; caption, heading,
dan aset tidak diperiksa pada tahap ini. Untuk `.yaml`, dry-run memvalidasi
schema deck, aset deck, copy checker, transkrip, compiler, layout, dan coverage
plan. Dry-run mencetak target yang dijalankan serta file yang akan ditulis,
tetapi tidak menulis file atau state dan tidak menulis ke Drive, Sheets, atau
Slides. Overflow, key hilang, atau dependency wajib yang tidak tersedia
menghasilkan kode keluar nonzero.

## Check dan doctor

`autooffice check <input>` tidak memanggil Pandoc atau Google.

- `.md`: skema front matter, caption tabel dan alt text gambar, serta urutan
  heading body. `check` tidak memeriksa keberadaan gambar atau bibliografi.
- `.yaml`: schema, compiler, coverage plan, layout/overflow, copy checker, dan
  transcript validation bila modul dan berkasnya tersedia.

`autooffice doctor` memeriksa Python, Pandoc, PlantUML, integritas aset font
pengukuran Liberation Sans, extra Google, kredensial OAuth lokal, dan izin
tulis workspace tanpa jaringan. Tambahkan `--json` untuk keluaran mesin yang
deterministik. `doctor` tetap berjalan tanpa extra `google`; pemeriksaan
Google dilaporkan belum terpasang dan pemeriksaan lain tetap dijalankan.
Target `slides` mewajibkan token Google. Tidak ada pemeriksaan Word,
PowerPoint, COM, atau `pywin32`.

Pemeriksaan `plantuml` melaporkan path dan versi engine. Diagram memerlukan
Java 21 dan PlantUML 1.2026.10 atau lebih baru; rinciannya ada di
[plantuml.md](plantuml.md).

## Glosarium

Istilah asing dibaca dari `terms.txt` di samping `document.md`, satu istilah
per baris. Baris kosong dan baris berawalan `#` diabaikan. Kunci `glossary` di
front matter menunjuk berkas lain; bila kunci itu diisi tetapi berkasnya tidak
ada, build gagal dengan `TERMS-GLOSSARY`. Istilah duplikat ditolak dengan
`TERMS-DUPLICATE`. Tidak ada flag glosarium tambahan.

## Font PPTX

Target `pptx` memakai family `Arial`. AutoOffice tidak menanam font ke PPTX
dan tidak memerlukan font terpasang di mesin build. Layout diukur dengan
Liberation Sans, font metrik-kompatibel Arial, sehingga ukuran dan posisi
konsisten dengan Arial.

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
| 2 | Argumen CLI salah (termasuk argparse), target tidak valid, kombinasi flag salah, atau `report_name` kosong (`CLI-REPORT-NAME`). |
| 130 | Dibatalkan oleh pengguna (Ctrl+C). |

## Contoh

```bash
autooffice build document.md --target docx
autooffice build document.md --target docx --keep
autooffice build document.md --target docx --out out
autooffice build deck.yaml --target pptx
autooffice build deck.yaml --target pptx --dry-run
autooffice build deck.yaml --target slides --sync diff
autooffice check document.md
autooffice check deck.yaml --target pptx
autooffice doctor --json
```
