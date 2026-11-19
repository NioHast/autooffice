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

`resolve_citation_assets` meresolusi path aset; `stage_citation_assets`
menyalin aset lokal ke workspace dengan nama tetap `citation.csl` dan
`references.bib`. `_pandoc_command` mengirim nama itu atau URL apa adanya, dan
`_citation_option` menolak path absolut. Pandoc menulis nama berkas ke
`docProps/custom.xml`, bukan lokasi checkout.

Percobaan pertama menambahkan sanitizer di `DocumentPackage.save` untuk menulis
ulang nilai path. Setiap perbaikan sanitizer mengubah byte output sehingga hash
DOCX berubah tiga kali; setiap kasus yang ditutup memunculkan byte baru.
Sanitizer itu dihapus, bukan diperbaiki.

Penggantinya: staging aset, nama tetap, dan `verify_package` yang menolak path
absolut di `docProps/custom.xml` serta `docProps/core.xml` dengan
`PACKAGE-ABSOLUTE-PATH`. `DocumentPackage.save` memanggil `verify_or_raise`
sebelum menulis; pelanggaran menggagalkan build, bukan memperbaiki nilai.

Status di `main`: sudah diperbaiki. `test_pipeline_determinism` membuktikan dua
root checkout menghasilkan byte dan `custom.xml` yang sama;
`test_package_absolute_paths` membuktikan path absolut ditolak.

### Istilah yang menandai terlalu banyak tempat

`filter/terms.py` sekarang membatasi pemrosesan ke section berperan `body` dan
`back`; `cover`, front matter, TOC, sel tabel, dan div daftar pustaka citeproc
dilewati. Dokumen [docx/terms.md](docx/terms.md) adalah acuan status ini.

Perbedaan ini tidak ditemukan oleh test lama; suite hijau karena test mengunci
perilaku baru. Yang memunculkannya adalah pertanyaan review "apakah dokumen ini
jujur?" — apakah italic di sampul dan daftar pustaka berasal dari glosarium.

Status di `main`: sudah diperbaiki. `test_terms_only_process_body_role`,
`test_terms_process_back_role_but_not_cover_or_front`, dan
`test_terms_skip_citeproc_bibliography_div_but_keep_appendix_prose` menjaga
batasnya.

### Tiga test yang bentuknya penjaga

1. `test_filter_meta.py::test_helpers_return_defaults_for_missing_values`
   masih menguji default helper lewat `meta.as_text(None) == ""`, bukan
   perilaku dokumen.
2. `test_pipeline_metadata.py::test_pandoc_command_includes_csl_and_bibliography`
   sudah diperbaiki: sekarang meng-assert `--csl=citation.csl` dan resource
   path workspace, bukan path absolut.
3. `test_filter_terms.py::test_table_caption_and_cell_are_untouched` sudah
   diperbaiki: caption dan sel tabel sama-sama tidak tersentuh.

Sisa yang masih mengunci perilaku keliru: `test_manifest.py::test_manifest_path_falls_back_to_absolute`
meng-assert path absolut di `build.json` saat `os.path.relpath` gagal; test
helper di atas juga belum menguji output dokumen. Dua sisa itu masih ada di `main`.

## Register pola

| Pola | Contoh di repo | Status | Pencegahan |
| --- | --- | --- | --- |
| Sanitasi setelah serialisasi | `package/docx.py` (`DocumentPackage.save`) dan `package/verify.py`; `docProps/custom.xml` | Sudah diperbaiki di `main`: staging + verifier; sanitizer dihapus | Nama berkas tetap di workspace, `_citation_option` menolak path absolut, dan `verify_package` menggagalkan build. |
| Tulis berkas lalu tulis ulang untuk membuang front matter atau marker section | `engine/pipeline.py` (`_materialize_markdown`), `engine/metadata.py` (`strip_front_matter_file`), `engine/section_break.py` (`materialize_section_break_file`) | Belum | Belum diputuskan. Dampak: satu berkas materialized ditulis lalu dibaca dan ditulis ulang dua kali; kegagalan di tengah meninggalkan berkas setengah jadi dan biaya I/O bertambah. |
| Keputusan dihitung ulang dari hasil, bukan dari sumber | `engine/pipeline.py` (`_citeproc_requested`) vs `engine/assets.py` (`resolve_citation_assets`) | Belum | Belum diputuskan. Dampak: `--citeproc` dan aset dapat tidak sinkron; bibliografi hilang atau aset dikirim tanpa citeproc, sementara build tetap sukses. |
| Kebijakan path dihitung ulang di dua tempat (`intermediate`) | `engine/pipeline.py` (`build_document`) dan `cli/docx_build.py` (`_intermediate_path`) | Belum | Belum diputuskan. Dampak: CLI dan pipeline menghitung path yang sama secara terpisah; perubahan di satu sisi membuat intermediate tertinggal atau salah dihapus. |
| Test yang mengunci perilaku keliru | `tests/docx/test_filter_meta.py`, `tests/docx/test_manifest.py`; `tests/docx/test_pipeline_metadata.py` dan `tests/docx/test_filter_terms.py` sudah diperbaiki | Sebagian sudah diperbaiki di `main` | Dampak: default helper dan fallback path absolut di `build.json` tetap tidak terhubung ke output nyata; test bisa hijau saat perilaku dokumen berubah. |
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
  crash safety. Di `main`, `write_manifest` atomik dan `_commit_outputs`
  memulihkan manifest lama bila `os.replace` DOCX gagal.

Batasnya jelas: normalisasi input, waktu, dan mekanisme tulis boleh; menulis
ulang isi output agar lolos verifikasi tidak boleh. Kalau verifikasi tidak bisa
dipenuhi dari sumber, build harus gagal.
