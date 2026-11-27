# ADR 0024: Clean Room Engine DOCX

- Status: diterima
- Tanggal: 2026-11-18
- Pemilik: DOCX owner
- Rujukan: [engine DOCX](../dev/docx-engine.md),
  [kontrak DOCX](../contracts/docx.md),
  [kontrak CLI](../contracts/cli.md),
  [kontrak dokumentasi](../contracts/documentation.md),
  [ADR 0013](0013-remove-pdf-arial.md),
  [ADR 0019](0019-reference-docx-as-single-visual-source.md),
  [ADR 0020](0020-per-document-settings.md),
  [ADR 0022](0022-lane-contracts.md), dan
  [ADR 0023](0023-caption-prefix-fail-loud.md)

## Konteks

Pipeline DOCX lama memiliki tiga pemilik nilai yang sama:

- konfigurasi `format.yaml` dan `structure.yaml`;
- `reference.docx`;
- direct formatting yang ditulis stage Python ke `word/document.xml`.

ADR 0019 memindahkan sumber tampilan ke `reference.docx`, tetapi tidak
menghapus dua pemilik lainnya. Akibatnya satu nilai visual atau perilaku dapat
berasal dari tiga tempat, dan perubahan kecil menuntut pemilik mengetahui
jalur mana yang menang. Test yang mengunci XML internal, urutan stage, dan
artefak manifest Adeu menambah biaya perawatan tanpa menjaga perilaku yang
terlihat.

Clean room mengganti pipeline itu, bukan merapikannya. Kode lama tidak
diperbaiki bertahap dan tidak diimpor oleh engine baru. Kontrak kerja dan
kepemilikan berkas ada di [indeks lane](../dev/lanes/README.md).

## Keputusan

1. **Engine baru di `docx_next/`.** Pipeline baru terdiri dari Pandoc, satu
   Python JSON filter, dan satu package pass `lxml`. Pandoc menghasilkan DOCX
   mentah; filter menangani transformasi AST; package pass menangani section,
   field, verifikasi, dan penyimpanan atomik. `docx_next` tidak boleh
   mengimpor `autooffice.docx.*`; hanya `autooffice.common` yang boleh, dan
   import-linter menegakkannya. Saat cutover, `docx_next` di-rename menjadi
   `docx` dan engine lama dihapus.
2. **ADR 0019 dicabut.** `reference.docx` dibangun oleh
   `tools/reference/build.py` dari `tools/reference/base.docx` yang di-vendor.
   Perubahan visual dilakukan dengan mengubah `build.py`, menjalankan build,
   lalu meng-commit `build.py` dan `reference.docx`. Edit langsung di Word
   tidak lagi menjadi sumber dan menggagalkan langkah gate `contracts`, yang
   memuat kasus drift `reference.docx` di
   `src/autooffice/docx/contracts/reference.py`.
3. **ADR 0023 dicabut.** Caption di `document.md` wajib judul saja. Prefix
   asing, termasuk `Tabel 1.1`, `Table 1.1`, `Gambar 1.1`, dan
   `Figure 1.1`, menjadi error. Parser prefix, penulisan ulang nomor, dan
   matriks sebelas kasusnya dihapus.
4. **ADR 0020 diperluas.** Semua setelan dokumen berada di front matter
   `document.md`. Schema `src/autooffice/docx/config/schema.py` menerima
   `captions` (boolean atau map `enabled`, `separator`, `table`, `figure`, `equation`),
   `titles` (map `toc`, `tables`, `figures`, `equations`, `appendices`, dan
   `bibliography`), `toc` (boolean), `heading_numbering` (`bab_roman` atau
   `arabic_dotted`), `glossary`, serta metadata `bibliography`, `csl`,
   `format`, `report_name`, dan `structure`. ADR 0020 adalah catatan historis;
   daftar "empat key" di dalamnya tidak lagi berlaku. `format.yaml` dan
   `structure.yaml` tidak dibawa ke engine baru.
5. **Roadmap penyederhanaan historis tidak mengikat.** Urutan fase dan batas
   "hanya terms" di dalamnya tidak menjadi acuan; arah kerja ditentukan
   kontrak dan ADR ini.
6. **ADR 0013 ditegaskan.** Tidak ada COM, Word, `pywin32`, atau dependensi
   Windows-only di produk maupun gate. Jumlah halaman diverifikasi manual di
   luar repo, tidak ditulis ke manifest, dan tidak menjadi langkah gate.
   Caption DOCX memakai cache build; pengguna memperbarui caption/TOC dengan
   Ctrl+A lalu F9, sedangkan daftar tabel/gambar/persamaan memerlukan
   References > Update Table (`TablesOfFigures.Update`).
7. **Adeu, manifest lama, dan paragraph ID dihapus.** Bookmark `pNNNN`,
   `.laporan/manifest.json`, source scan, dan rekonsiliasi paragraph ID tidak
   dibawa. Manifest baru ditulis ke `out/build.json` dan berisi path serta
   sha256 input dan output, versi Pandoc, durasi, dan warnings.
8. **Terms memakai satu style dan satu glosarium.** Hanya ada style
   `ForeignTerm` untuk italic. Glosarium dibaca dari key `glossary: terms.txt`
   di front matter: satu istilah per baris, UTF-8, komentar `#`, baris kosong
   diabaikan, spasi dirapikan, dan duplikat casefold menjadi error. Tidak ada
   marker, `IstilahReview`, atau `TermReview`. Tidak ada warning kandidat;
   build hanya memvalidasi glosarium dan tidak menulis `istilah-baru.txt`.
9. **Lane fondasi/tooling Wave 0 dikecualikan dari kewajiban kontrak lane.**
   Lane yang tidak mengubah perilaku produk tidak wajib menulis kontrak lane.
   Lane Wave 1–4 yang mengubah perilaku tetap mengikuti ADR 0022.

## Alternatif yang ditolak

- **Merapikan pipeline lama di tempat.** Ditolak karena kepemilikan ganda
  konfigurasi, reference, dan direct formatting adalah akar masalahnya;
  memperbaiki satu jalur tidak menghapus dua jalur lain.
- **Mempertahankan ADR 0019 dan mengedit reference di Word.** Ditolak karena
  biner tidak dapat direview dan membuat hasil build tidak reproducible.
- **Mempertahankan parser prefix caption.** Ditolak karena aturan prefix
  menambah matriks kasus dan menulis ulang input pengguna; judul saja lebih
  kecil dan gagal keras.
- **Memakai Word COM untuk hitung halaman.** Ditolak karena melanggar ADR 0013
  dan membuat build bergantung pada Office desktop.
- **Mempertahankan dua rencana aktif.** Ditolak karena roadmap lama dan
  rencana clean room menetapkan batas filter yang berbeda.

## Konsekuensi

- **Output DOCX berubah.** Baseline lama tidak dipertahankan sebagai target
  byte-per-byte. Setelah parity korpus selesai, baseline baru dicatat dan
  menjadi acuan test serta review.
- **Test lama ditriase.** Test yang mengunci XML internal, urutan stage,
  manifest Adeu, parser prefix, atau bug lama dibuang; test perilaku ditulis
  ulang; test museum dipertahankan.
- **Manifest dan tooling Adeu hilang.** Konsumen `.laporan/manifest.json` dan
  bookmark `pNNNN` harus pindah ke `out/build.json` atau berhenti.
- **Penulisan istilah kehilangan penanda.** Istilah baru tidak dapat ditandai
  saat menulis dan tidak dilaporkan sebagai kandidat; penulis harus
  menambahkannya ke `terms.txt` lebih dulu.
- **Dokumen diperbarui.** Kontrak DOCX, CLI, dan dokumentasi diubah bersamaan
  dengan ADR ini; dokumen pengguna mengikuti perilaku baru pada lane yang sama.
- **Verifikasi halaman menjadi manual.** Tidak ada gate otomatis untuk jumlah
  halaman; parity membandingkan struktur dan isi, bukan hasil render Word.

## Amandemen: parser prefix untuk filter dan verifier

- Tanggal: 2026-11-27

[ADR 0026](0026-caption-prefix-verifier.md) mengaktifkan kembali parser prefix
caption sebagai pengenal read-only untuk filter dan verifier package. Parser
tidak menulis ulang nomor dan tidak menomori ulang caption. Keputusan ADR ini
yang mencabut penomoran/penulisan ulang parser tetap berlaku; alternatif
"mempertahankan parser prefix" pada ADR ini berlaku untuk penomoran, bukan
pengenalan prefix read-only.

## Status

Diterima, dengan amandemen parser prefix read-only melalui ADR 0026.
Mengembalikan engine lama, mengedit `reference.docx` langsung, menghidupkan
parser prefix untuk penomoran/penulisan ulang, memakai COM, atau mengaktifkan
kembali manifest Adeu memerlukan ADR baru yang menandai ADR ini sebagai
`superseded`.

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
