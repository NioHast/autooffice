# ADR 0026: Parser Prefix Caption untuk Filter dan Verifier

- Status: diterima
- Tanggal: 2026-11-27
- Pemilik: DOCX owner
- Rujukan: [ADR 0023](0023-caption-prefix-fail-loud.md),
  [ADR 0024](0024-clean-room-docx-engine.md),
  [ADR 0015](0015-native-heading-numbering.md)

## Daftar isi

- [Konteks](#konteks)
- [Keputusan](#keputusan)
- [Konsekuensi](#konsekuensi)
- [Alternatif yang ditolak](#alternatif-yang-ditolak)
- [Status](#status)

## Konteks

ADR 0024 mencabut parser prefix caption dan mewajibkan caption sumber hanya
berisi judul. Caption DOCX sekarang memakai field `SEQ` dengan cache ordinal
build dan daftar `TOC \c`. Verifier package perlu membedakan judul biasa dari
prefix manual yang tidak memiliki field `SEQ`, misalnya `Tabel 2.1 Data` atau
`Gambar:2.1 Data`.

Tanpa parser yang sama dengan filter, verifier memakai heuristik "kata + angka
+ titik" yang menolak judul sah seperti `Siklus 2. Tahapan`, atau meloloskan
prefix manual seperti `Gambar:2.1`. Filter juga tetap perlu mengenali prefix
sumber agar input pengguna ditolak dengan `CAPTION-TEXT-PREFIX`, bukan
dinormalisasi diam-diam.

## Keputusan

1. **Parser prefix dihidupkan kembali sebagai pengenal read-only.** Modul
   `src/autooffice/docx/caption_prefix.py` dipakai filter dan verifier package.
   Parser tidak menulis ulang nomor, tidak menormalkan input, dan tidak
   menomori ulang caption.
2. **Filter memakai label aktif dari `document.md`** dan tetap menambahkan
   label Inggris `Table`/`Figure` agar input berbahasa Inggris dengan prefix
   manual ditolak. Prefix yang terdeteksi selalu error
   `CAPTION-TEXT-PREFIX`.
3. **Verifier memakai himpunan label yang sama** dengan filter: label aktif
   `captions.table.label`, `captions.figure.label`, dan
   `captions.equation.label`, ditambah label Inggris untuk kompatibilitas.
   Verifier menolak caption berprefix label aktif yang tidak memiliki field
   `SEQ`; judul biasa tanpa prefix tetap sah.
4. **Tidak ada label tampilan baru di kode.** Label utama berasal dari konfigurasi
   dokumen. Daftar label Inggris adalah kompatibilitas input, bukan label
   tampilan yang ditulis ke DOCX.
5. **Caption layout tetap dikecualikan.** Caption tabel layout tidak dianggap
   caption bernomor dan tidak wajib memiliki `SEQ`.

## Konsekuensi

- `Tabel 2.1 Data`, `Tabel 2 Data`, `Gambar:2.1 Data`, dan `Table 2 Data`
  ditolak bila tidak berada di dalam field `SEQ`.
- `Siklus 2. Tahapan` bukan prefix label aktif dan tetap sah, termasuk saat
  `captions.enabled: false`.
- Label kustom seperti `Tab`/`Gbr`/`Pers` hanya mengaktifkan prefix yang sesuai;
  `Tabel` tidak otomatis dianggap prefix bila bukan label aktif, kecuali label
  Inggris `Table`/`Figure` untuk kompatibilitas.
- Parser dan verifier tidak menghidupkan kembali penomoran literal atau
  penulisan ulang caption. Mekanisme nomor tetap field `SEQ` native.
- Verifier melewati caption dan persamaan di dalam sel tabel (`w:tbl`) karena
  filter tidak menomori blok tersebut; test
  `test_numbered_caption_inside_table_cell_is_ignored` mengunci perilaku ini.

## Alternatif yang ditolak

- **Heuristik "kata + angka + titik" di verifier.** Ditolak karena menolak
  judul sah dan meloloskan prefix dengan tanda baca.
- **Verifier tanpa label config.** Ditolak karena tidak dapat membedakan label
  aktif dari kata biasa.
- **Menormalisasi prefix sumber.** Ditolak karena input pengguna harus gagal
  keras; caption sumber tetap judul saja.

## Status

Diterima. ADR 0023 tetap superseded oleh ADR 0024 untuk penomoran dan
penulisan ulang; ADR 0026 hanya mengaktifkan kembali pengenalan prefix
read-only untuk filter dan verifier. ADR 0024 diamandemen eksplisit untuk
mencatat perubahan ini.

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
