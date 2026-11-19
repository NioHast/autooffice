# Gambaran Pipeline

Halaman ini menjelaskan model eksekusi `Pipeline.run` dan invariant yang
berlaku lintas stage. Kontrak lengkap ada di
[contracts/docx.md](../../contracts/docx.md). Urutan stage ada di
[stages.md](stages.md).

`Pipeline.run(document_path, options)` memuat `document.md`, menjalankan stage
dengan urutan kanonik, menyimpan package DOCX satu kali, lalu selesai. Tidak
ada finalisasi Word atau ekspor PDF.

## Satu load dan satu save

- `pandoc` membuat package DOCX di workspace.
- `Pipeline` memuat package itu tepat satu kali.
- Semua stage sebelum `lists` memutasi package di memori.
- Adeu hook menambahkan bookmark dan menyiapkan manifest di memori.
- `Pipeline` memanggil `save` tepat satu kali, yaitu ke berkas sementara di
  direktori output.
- Manifest ditulis ke berkas sementara di `.laporan`, dibaca ulang dan
  divalidasi, lalu di-commit ke `.laporan/manifest.json`.
- DOCX baru dipindahkan dari berkas sementara ke direktori output setelah
  manifest berhasil di-commit.

Stage tidak boleh memanggil `load` atau `save` target. `style_reference` boleh
memuat dan menyimpan `reference.docx` karena objeknya berbeda.

## Adeu hook

Adeu bukan stage kanonik, tetapi hook di dalam pass package:

1. Setelah `lists` dan sebelum save, `autooffice.docx.adeu.paragraph_ids`
   menambahkan bookmark `pNNNN`.
2. Manifest disiapkan di memori dengan `text_sha256`, `kind`, `heading_path`,
   dan status `protected`.
3. Setelah package disimpan ke berkas sementara, manifest ditulis ke berkas
   sementara di `.laporan`.
4. Isi manifest sementara dibaca ulang dengan `load_manifest`; skema dan
   `text_sha256` diverifikasi sebelum commit. Validasi ini hanya memeriksa
   manifest, bukan cross-check DOCX final terhadap manifest.
5. Manifest di-commit lebih dulu, lalu DOCX. Kegagalan manifest tidak pernah
   meninggalkan DOCX final.

Rincian ada di [adeu-integration.md](../adeu-integration.md).

## Urutan commit dan jaminan output

Engine DOCX baru (`autooffice.docx.engine.pipeline`) menulis manifest
`build.json` di direktori output. Pipeline lama menulis manifest di
`.laporan/manifest.json`. Keduanya memperlakukan DOCX dan manifest sebagai satu
pasangan output dengan **commit berurutan dan rollback**, bukan transaksi
atomik penuh. Urutan commit-nya sama:

1. DOCX disimpan ke berkas sementara di direktori output.
2. Hash dihitung dari berkas sementara; manifest dibangun dengan path final.
3. Manifest ditulis ke berkas sementara, dibaca ulang, lalu divalidasi
   terhadap hash DOCX sementara.
4. Manifest di-commit lebih dulu dengan `os.replace`, baru DOCX.
5. Bila manifest gagal ditulis atau di-commit, DOCX sementara dihapus dan
   output lama tidak disentuh.
6. Bila commit DOCX gagal setelah manifest sukses, manifest lama dipulihkan
   byte-identik. Bila sebelumnya tidak ada manifest, manifest baru dihapus.
   DOCX lama tidak disentuh.

Urutan ini menjamin:

1. Tidak ada DOCX final tanpa manifest yang cocok, kecuali proses berhenti di
   antara dua `os.replace`.
2. Kegagalan manifest tidak memunculkan DOCX final baru.
3. Kegagalan commit DOCX tidak meninggalkan manifest baru tanpa DOCX baru.
4. Build sukses meninggalkan DOCX dan manifest final dengan hash yang cocok.

Manifest dipulihkan kecuali restore gagal; kegagalan restore dilaporkan
sebagai state output tidak konsisten beserta path manifest final.

Tidak ada marker transaksi untuk pasangan berkas ini. Bila proses mati tepat
di antara dua `os.replace`, manifest final bisa lebih baru daripada DOCX final
sehingga pasangan output tidak cocok sampai build berikutnya menimpa keduanya.

Satu direktori output hanya boleh dipakai satu build pada satu waktu. Workspace
`<stem>.build`, intermediate `<stem>.pandoc.docx`, dan pasangan final
DOCX/manifest dipakai bersama tanpa lock; build paralel ke direktori yang sama
dapat saling menimpa.

## Aset sitasi

Pipeline meresolusi `csl` dan `bibliography` untuk memeriksa keberadaan, lalu
menyalin aset lokal ke workspace dengan nama tetap `citation.csl` dan
`references.bib`. Workspace berada di urutan depan `--resource-path`; direktori
asal aset tidak ikut ditambahkan. URL `http`/`https` dikirim apa adanya tanpa
disalin. Package pass tidak menulis ulang `docProps/custom.xml`;
`verify_package` menolak nilai path absolut di `docProps/custom.xml` dan
`docProps/core.xml` dengan `PACKAGE-ABSOLUTE-PATH`.

## Idempotensi

Semua stage yang memutasi package dideklarasikan idempoten. Tidak ada stage
Word atau PDF yang menulis ulang package setelah save. Definisi:

- `document.xml` setelah c14n memiliki hash yang sama pada dua run;
- part non-target byte-identik;
- stage yang tidak memutasi package tidak mengubah artefak.

Stage yang gagal idempotensi adalah bug. Matriks lengkap ada di
[contracts/docx.md](../../contracts/docx.md).

## Logging

Logger pipeline dan logger stage memakai namespace internal pipeline.
Nama logger bukan API publik. Stage tidak memakai `print`. CLI memiliki stdout
dan stderr. Log tidak memuat seluruh isi dokumen atau data pribadi.

## Referensi resmi

Label registry yang dipakai halaman ini: `Pandoc manual` dan `PlantUML command
line`. URL resminya ada di [registry referensi](../references.md).

## Halaman terkait

- [stages.md](stages.md) untuk urutan dan guard.
- [options.md](options.md) untuk flag build.
- [outputs.md](outputs.md) dan [artifacts.md](artifacts.md) untuk hasil build.
- [errors.md](errors.md) untuk kegagalan dan exit code.
