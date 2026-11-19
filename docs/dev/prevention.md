# Mencegah, bukan membersihkan

## Prinsip

> Jangan hasilkan keadaan yang harus dibersihkan. Perbaiki di sumber. Kalau tidak bisa, gagalkan build — jangan perbaiki diam-diam.

Prinsip ini menentukan di lapisan mana perbaikan boleh dilakukan dan bagaimana
kegagalan harus terlihat. Tiga konsekuensi praktisnya:

1. **Output tidak ditambal setelah serialisasi.** Kalau byte DOCX harus
   ditulis ulang agar benar, sumbernya masih salah. Tambalan setelah
   serialisasi menambah byte baru, mengubah hash, dan membuat perbaikan
   berikutnya bekerja pada hasil berbeda.
2. **Kegagalan harus berisik.** Kontrak yang dilanggar harus menjadi error
   domain dengan exit code bukan nol, bukan warning yang bisa diabaikan.
3. **Lapisan yang tidak bisa gagal bukan penjaga.** Test atau verifier yang
   tetap lulus saat perilaku rusak hanya memberi rasa aman. Penjaga harus
   dibuktikan dengan menggagalkannya secara sengaja.

## Studi kasus

### Path absolut di custom properties

`resolve_citation_assets` mengembalikan path aset yang sudah diresolusi.
`_pandoc_command` meneruskannya ke `build_pandoc_command`, lalu Pandoc
menuliskannya ke `docProps/custom.xml`; nilainya bisa menjadi path absolut.

Percobaan pertama menambahkan sanitizer di `DocumentPackage.save`: nilai path
di `custom.xml` ditulis ulang sebelum arsip disimpan. Setiap perbaikan
sanitizer mengubah byte output sehingga hash DOCX berubah tiga kali; setiap
kasus yang ditutup memunculkan byte baru di kasus lain.

Penggantinya bukan penulisan ulang output. Pipeline mengirim nama berkas
(`citation.csl`, `references.bib`), menyalin aset ke workspace, dan
`verify_package` menolak path absolut di `docProps/custom.xml` serta
`docProps/core.xml` dengan kode `PACKAGE-ABSOLUTE-PATH`. Status di `main`:
pengganti itu belum ada. `DocumentPackage.save` masih
memanggil `verify_package` yang memeriksa struktur package, bukan path absolut;
`resolve_citation_assets` masih mengembalikan path absolut; dan
`test_pipeline_metadata` justru meng-assert `--csl` absolut.

### Istilah yang menandai terlalu banyak tempat

`filter/terms.py` menelusuri seluruh blok dokumen. `_visit_table` memproses
sel tabel, dan tidak ada pembatas peran section, sehingga paragraf sampul,
front matter, dan daftar pustaka ikut diproses. Dokumen
[docx/terms.md](docx/terms.md) mencatat perilaku engine lama: istilah hanya
diterapkan ke prosa body dan catatan kaki; sampul, front matter, daftar
pustaka, sel tabel, dan TOC dilewati.

Perbedaan ini tidak ditemukan oleh test. Suite hijau karena test yang ada
mengunci perilaku baru. Yang memunculkannya adalah pertanyaan review: "apakah
dokumen ini jujur?" — apakah italic di sampul dan daftar pustaka berasal dari
glosarium, atau hanya karena filter menjangkau bagian itu. Status di `main`:
cakupan masih terlalu luas. Perbaikan yang sedang berjalan membatasi filter ke
section berperan `body` dan `back`, melewati sel tabel dan div daftar pustaka
citeproc.

### Tiga test yang bentuknya penjaga

1. `test_filter_meta.py::test_helpers_return_defaults_for_missing_values`
   menguji default helper lewat `meta.as_text(None) == ""`, bukan perilaku
   dokumen yang memakai default itu.
2. `test_pipeline_metadata.py::test_pandoc_command_includes_csl_and_bibliography`
   membangun `csl` dari `tmp_path` dan meng-assert `--csl` absolut; test ini
   melindungi kebocoran path, bukan mencegahnya.
3. `test_filter_terms.py::test_table_caption_is_untouched_but_cell_is_styled`
   mengunci caption yang tidak tersentuh bersama sel tabel yang diberi style,
   sehingga divergensi menjadi perilaku yang benar.

Ketiganya mengunci hasil yang seharusnya ditolak; sebagian sudah diperbaiki di
branch, `main` masih memuat ketiganya.

## Register pola

| Pola | Contoh di repo | Status | Pencegahan |
| --- | --- | --- | --- |
| Sanitasi setelah serialisasi | `package/docx.py` (`DocumentPackage.save`) dan `package/verify.py`; `docProps/custom.xml` | Sedang diperbaiki: staging + verifier; belum di `main` | Kirim nama berkas, staging aset ke workspace, dan verifier yang menolak path absolut serta menggagalkan build. |
| Tulis berkas lalu tulis ulang untuk membuang front matter atau marker section | `engine/pipeline.py` (`_materialize_markdown`), `engine/metadata.py` (`strip_front_matter_file`), `engine/section_break.py` (`materialize_section_break_file`) | Belum | Belum diputuskan. Dampak: satu berkas materialized ditulis lalu dibaca dan ditulis ulang dua kali; kegagalan di tengah meninggalkan berkas setengah jadi dan biaya I/O bertambah. |
| Keputusan dihitung ulang dari hasil, bukan dari sumber | `engine/pipeline.py` (`_citeproc_requested`) vs `engine/assets.py` (`resolve_citation_assets`) | Belum | Belum diputuskan. Dampak: `--citeproc` dan aset dapat tidak sinkron; bibliografi hilang atau aset dikirim tanpa citeproc, sementara build tetap sukses. |
| Kebijakan path dihitung ulang di dua tempat (`intermediate`) | `engine/pipeline.py` (`build_document`) dan `cli/docx_build.py` (`_intermediate_path`) | Belum | Belum diputuskan. Dampak: CLI dan pipeline menghitung path yang sama secara terpisah; perubahan di satu sisi membuat intermediate tertinggal atau salah dihapus. |
| Test yang mengunci perilaku keliru | `tests/docx/test_filter_meta.py`, `tests/docx/test_pipeline_metadata.py`, `tests/docx/test_filter_terms.py` | Sebagian diperbaiki di branch; `main` masih memuat ketiganya | Dampak: suite tetap hijau saat cakupan istilah, path CSL, atau default helper rusak; test justru menolak perilaku yang benar. |
| Alat verifikasi buta terhadap bagian yang rusak | `tools/parity/compare_docx.py` hanya membaca `word/document.xml` dan footer, bukan `docProps` | Belum | Belum diputuskan. Dampak: DOCX dengan body identik tetapi `docProps` rusak dinyatakan parity; kelas bug `custom.xml` tidak tertangkap. |

## Cara memakai daftar ini saat review

Tiga pertanyaan yang harus diajukan reviewer pada setiap perubahan:

1. **Apakah perubahan ini memperbaiki sumber atau hasil?** Jika ia menulis
   ulang byte setelah serialisasi, memperbaiki `custom.xml` setelah Pandoc,
   atau menambal output akhir, perubahan itu belum menyentuh sumber.
2. **Kalau lapisan ini dihapus, apakah ada test yang gagal?** Jika tidak, itu
   bukan penjaga. Minta test yang gagal pada implementasi lama dan lulus pada
   implementasi baru.
3. **Apakah kegagalannya berisik?** Jika kontrak dilanggar tetapi build tetap
   sukses, atau masalah hanya menjadi warning, lapisan itu belum menjaga.

Reviewer tidak perlu menerima klaim "sudah diperbaiki" tanpa bukti: test yang
bisa gagal, verifier yang menolak input rusak, atau output berbeda saat
perilaku lama dikembalikan.

## Batas

Halaman ini bukan larangan menulis normalisasi. Beberapa normalisasi justru
berada di sumber yang benar:

- **Timestamp deterministik.** `SOURCE_DATE_EPOCH` disetel di
  `build_pandoc_environment` dan dipakai render PlantUML; waktu dibekukan
  sebelum output ditulis, bukan ditambal setelahnya.
- **Atomic write lewat `mkstemp` + `os.replace`.** `DocumentPackage.save`,
  `write_manifest`, dan cache PlantUML memakai berkas sementara di direktori
  tujuan; temp adalah mekanisme, bukan kotoran.
- **Rollback manifest.** Menulis DOCX dan manifest sebagai satu pasangan lalu
  memulihkan manifest lama bila commit DOCX gagal adalah normalisasi untuk
  crash safety. Di `main`, `write_manifest` sudah atomik per berkas, tetapi
  rollback pasangan DOCX/manifest belum ada; bagian itu sedang diperbaiki.

Batasnya jelas: normalisasi input, waktu, dan mekanisme tulis boleh; menulis
ulang isi output agar lolos verifikasi tidak boleh. Kalau verifikasi tidak bisa
dipenuhi dari sumber, build harus gagal.
