# Kontrak CLI

Status: F0 contract, version 1
Sumber: `AUTO_OFFICE_PLAN.md` bagian 10 (10.1-10.11), 13.2, dan keputusan L16.
Pemilik kontrak: integration owner.

## Tujuan

Kontrak ini membekukan satu permukaan perintah `autooffice`: nama perintah,
matriks target, penamaan output, exit code, dan aturan error. Permukaan di
bawah ini adalah permukaan final v1. Tidak ada permukaan kedua, alias, atau
shim. [ADR 0024](../decisions/0024-clean-room-docx-engine.md) menambahkan
satu entry point filter yang dipanggil Pandoc, bukan subperintah pengguna.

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

1. Perintah yang diizinkan hanya:

```text
autooffice build <input> --target <targets> [opsi]
autooffice check <input> [opsi]
autooffice doctor [opsi]
autooffice --version
autooffice --help
```

   Entry point filter yang dipanggil Pandoc, bukan subperintah pengguna:

```text
autooffice-pandoc-filter
```

2. Permukaan final v1 tidak punya perintah, alias, shim, atau entry point
   selain daftar di atas. Nama package dan entry point lama tidak
   dipertahankan. `--help` hanya menampilkan perintah yang didukung.
3. `--target` wajib untuk `build`. Target dipisah koma, spasi setelah koma
   boleh, duplikat dihapus, dan urutan kanonik dipertahankan.
4. Tidak ada target `pdf` atau `all`. Target hanya `docx` untuk `.md` serta
   `pptx` dan `slides` untuk `.yaml`.
5. Input selain `.md` dan `.yaml` ditolak. `docx` hanya untuk `.md`; `pptx`
   dan `slides` hanya untuk `.yaml`.

`tools/quality/check_no_legacy.py` memeriksa path, import, entry point, dan
nama teknologi legacy. Gate memanggilnya sebagai langkah blocking; allowlist
eksplisit mencakup arsip, ADR, fixture golden, dan guard negatif.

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

| Flag | Berlaku | Aturan |
| --- | --- | --- |
| `--out DIR` | semua | Direktori output, dibuat bila belum ada; tidak boleh menunjuk file. |
| `--engine ENGINE` | `.md` | `next` memilih engine clean room `docx_next`. Tanpa flag, engine lama dipakai selama transisi; setelah cutover `next` menjadi satu-satunya engine. |
| `--theme NAME` | `.yaml` | `indigo` atau `hitam`; menimpa `theme.name`; error untuk `.md`. |
| `--terms` | `.md` | Glosarium `glossary: terms.txt` dan style `ForeignTerm`; tanpa marker dan tanpa `istilah-baru.txt`; error untuk `.yaml`. |
| `--dry-run` | semua | Validasi penuh dan cetak rencana; tidak menulis output, state, atau remote. |
| `--keep` | `.md` | Mempertahankan intermediate engine baru (`<stem>.pandoc.docx`) di direktori output; dipakai bersama `--engine next`. |
| `--keep-intermediate` | semua | **Transisi:** nama intermediate engine lama; dipertahankan sampai cutover, lalu dihapus. |
| `--sync MODE` | `.yaml` + `slides` | `push` (default), `pull`, `diff`, `apply`. |

`--sync` hanya valid bila target berisi `slides`. `pull`, `diff`, dan `apply`
memerlukan state dengan `presentation_id`.

## Penamaan output

Input `.md` dengan engine next:

- `<report_name>.docx` dari front matter.
- Manifest `out/build.json` di direktori output; `--out DIR` menggantinya
  menjadi `<DIR>/build.json`.
- Intermediate dipertahankan dengan `--keep`; tanpa flag workspace dibersihkan.
- Intermediate engine baru (`<stem>.pandoc.docx`) selalu berada di direktori
  output; `--keep` hanya menentukan apakah berkas itu dihapus setelah build.
- Tidak ada `.laporan/manifest.json`, `.laporan/istilah-baru.txt`, atau
  bookmark `pNNNN`.
- `examples/<name>/document.md` default ke `examples/<name>/out/`.
- `--out DIR` hanya menimpa direktori output final, termasuk lokasi manifest
  dan intermediate.

Input `.md` dengan engine lama selama transisi tetap menulis
`.laporan/manifest.json`, `.laporan/istilah-baru.txt`, dan `.laporan-build/` di
samping dokumen sumber. Artefak itu dihapus saat cutover dan bukan bagian
kontrak engine baru.

Input `.yaml`:

- Output default di samping YAML, kecuali `examples/<name>/` memakai
  `examples/<name>/out/`.
- `<stem>.pptx` dan `<stem>.transcript.md` bila `transcripts.md` ada.
- Staging internal `<stem>.slides-upload.pptx`, bukan deliverable.
- State `.autooffice/state/<stem>.json`, cache `.autooffice/cache/`,
  intermediate `.autooffice-build/<stem>/`, dan review `.autooffice/review/`.
- `--out DIR` mengubah direktori artefak final saja. State, cache,
  intermediate, dan review tetap berada di samping YAML agar pembersihan
  intermediate tidak pernah menyentuh direktori output.

## Dry-run dan penulisan

`--dry-run` wajib memvalidasi input dan aset, menjalankan copy checker dan
transcript validation, menyusun compiler, layout measurement, coverage plan,
serta mencetak file, target, aksi Google, dan rencana diff. Dry-run juga
memvalidasi API lane yang diperlukan (renderer PPTX dan operasi Google) tanpa
memanggil Office atau jaringan. Dry-run tidak menulis file atau state dan
tidak menulis ke Drive, Sheets, atau Slides. Temuan overflow, key hilang, atau
kredensial Google yang tidak ada saat target Slides menghasilkan exit code
nonzero.

File final ditulis atomik. Output yang sudah selesai tidak dihapus saat target
lain gagal, tetapi exit code tetap nonzero dan ringkasan diberikan.

## Exit code

| Kode | Arti |
| --- | --- |
| 0 | Sukses; `diff` dengan perbedaan tetap 0 karena operasi diff berhasil. |
| 1 | Validasi, build, coverage, dependency, Google, atau temuan check. |
| 2 | Argumen CLI salah, target tidak valid, atau kombinasi flag salah. |

Error validasi menyebut input, slide, block, key, dan field. Error aset
menyebut path relatif dan path absolut hasil resolusi. Error Google menyebut
operasi, file, dan langkah. Tidak ada traceback panjang kecuali environment
debug eksplisit dan tidak ada fallback diam-diam.

## Contoh

```bash
autooffice build examples/demo-deck/deck.yaml --target pptx --out out
autooffice build examples/demo-deck/deck.yaml --target slides --sync diff
autooffice build examples/thesis-single/document.md --target docx --engine next --keep
autooffice check examples/thesis-single/document.md
```

Perintah pertama menulis `out/deck.pptx` tanpa memanggil Google. Perintah
kedua hanya membaca remote dan menulis laporan diff di
`.autooffice/review/`. Perintah ketiga memakai engine clean room, menulis
`out/build.json`, dan mempertahankan intermediate.

## Pemetaan acceptance

Catatan F0: test bentuk ada di `tests/contract/test_contract_shapes.py` dan `tests/contract/test_f0_scaffold.py`. Test perilaku yang disebut di tabel ini dijadwalkan di lane implementasi terkait.

| Invarian | Bukti |
| --- | --- |
| Permukaan final v1 | `autooffice --help`; `tests/cli/test_cli.py`; `tests/cli/test_targets.py`. |
| Entry point filter | `autooffice-pandoc-filter`; kontrak filter dan test Wave 1. |
| Pemeriksaan teknologi legacy dan fitur dihapus | `tools/quality/check_no_legacy.py`; `tools/quality/check_removed_features.py`; langkah gate `no-legacy` dan `removed-features`. |
| Matriks target dan normalisasi | `tests/cli/test_targets.py`; acceptance bagian 18.8. |
| Flag, penamaan output, dan `--out` | `tests/cli/test_outputs.py`; golden output; manifest `out/build.json` diuji Wave 1. |
| Exit code dan error | `tests/cli/test_cli.py`; `tests/cli/test_build_markdown.py`; contract test pesan error. |
| Dry-run tanpa efek samping | `tests/cli/test_build_deck.py`; fake Google. |

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
