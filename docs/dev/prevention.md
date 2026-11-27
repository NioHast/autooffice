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

`resolve_citation_assets` meresolusi path aset; mekanisme staging dan nama tetap
dijelaskan di [aset sitasi](docx-engine.md#aset-sitasi). `_pandoc_command`
mengirim nama itu atau URL apa adanya, dan `_citation_option` menolak path
absolut. Pandoc menulis nama berkas ke `docProps/custom.xml`, bukan lokasi
checkout.

Percobaan pertama menambahkan sanitizer yang menulis ulang nilai path di
`custom.xml`; catatan repo menempatkannya di `stages/pandoc.py` (F16 di arsip
audit), bukan di `DocumentPackage.save`. Sanitizer itu membuat byte bergantung
pada path sehingga hash tidak stabil antar-lokasi checkout; pendekatan itu
dihapus.

Penggantinya: staging aset, nama tetap, dan `verify_package` yang menolak path
absolut di `docProps/custom.xml` serta `docProps/core.xml` dengan
`PACKAGE-ABSOLUTE-PATH`. `DocumentPackage.save` memanggil `verify_or_raise`
sebelum menulis; pelanggaran menggagalkan build, bukan memperbaiki nilai.

Status di `main`: sudah diperbaiki. `test_save_preserves_relative_custom_part_byte_identically`
(unit) membuktikan part custom relatif dipertahankan byte-identik;
`test_verify_rejects_absolute_custom_property` menolak path absolut.
`test_build_is_identical_from_two_different_roots` (integration, bisa skip)
menguji hash dan `custom.xml` dari dua root checkout.

### Istilah yang menandai terlalu banyak tempat

`filter/terms.py` sekarang membatasi pemrosesan ke section berperan `body` dan
`back`; `cover`, front matter, TOC, sel tabel, dan div daftar pustaka citeproc
dilewati. Dokumen [Engine DOCX](docx-engine.md#filter-pandoc) adalah acuan status ini.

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

Sisa di `main`: `test_helpers_return_defaults_for_missing_values` masih lemah
karena menguji default helper, bukan output dokumen.
`test_manifest_path_falls_back_to_absolute` masih mengunci fallback path absolut;
test itu memanggil `build_manifest` (objek), bukan menulis atau membaca
`build.json`.

## Register pola

| Pola | Contoh di repo | Status | Pencegahan |
| --- | --- | --- | --- |
| Sanitasi setelah serialisasi | `package/verify.py` dan `engine/assets.py`; `docProps/custom.xml` | Sudah diperbaiki di `main`: staging + verifier; sanitizer dihapus | Nama berkas tetap di workspace, `_citation_option` menolak path absolut, dan `verify_package` menggagalkan build. |
| Tulis berkas lalu tulis ulang untuk membuang front matter atau marker section | `engine/pipeline.py` (`_materialize_markdown`), `plantuml/materialize.py` (`render_plantuml_text`) | Sudah diperbaiki | Pipeline menghitung render PlantUML, `strip_front_matter`, dan `materialize_section_breaks` di memori lalu memanggil `write_markdown` satu kali. Dikunci oleh `tests/docx/test_pipeline_single_write.py` (spy jumlah tulis, golden teks materialized, dan nomor baris sumber asli). |
| Satu keputusan, dua sumber bukti | `engine/pipeline.py` (`build_document`) vs `engine/assets.py` (`resolve_citation_assets`) | Sudah diperbaiki | `CitationAssets.requested` menjadi satu sumber keputusan untuk `--citeproc`, flag aset, dan H1 bibliografi; dikunci oleh `test_format_only_bibliography_renders_citations` dan `test_resolve_citation_assets_requests_citeproc_for_format_bibliography`. |
| Kebijakan path dihitung ulang di dua tempat (`intermediate`) | `docx/paths.py` (`intermediate_path`), dipakai `engine/pipeline.py` dan `cli/docx_build.py` | Sudah diperbaiki | `intermediate_path` menjadi satu sumber nama `<stem>.pandoc.docx`; dikunci oleh `tests/docx/test_intermediate_path.py` dan `tests/cli/test_build_docx.py`. |
| Test lemah | `tests/docx/test_filter_meta.py::test_helpers_return_defaults_for_missing_values` | Belum | Dampak: test menguji default helper (`meta.as_text(None) == ""`), bukan output dokumen; perubahan perilaku dokumen tidak membuatnya gagal. |
| Test yang mengunci perilaku keliru | `tests/docx/test_manifest.py::test_manifest_path_falls_back_to_absolute` | Belum | Dampak: test memanggil `build_manifest` (objek) dan meng-assert path absolut; ia tidak menulis atau membaca `build.json`, sehingga fallback absolut tetap dianggap benar. |
| Alat verifikasi buta terhadap bagian yang rusak | `tools/parity/compare_docx.py` dahulu hanya membaca `word/document.xml` dan footer | Sudah diperbaiki | Comparator membandingkan nilai properti `docProps/custom.xml`, `core.xml`, dan `app.xml` per nama, bukan byte mentah; `pid`/urutan hanya dicatat dan statistik turunan `app.xml` diabaikan. Dikunci oleh `tests/tools/test_compare_docx.py::test_custom_csl_value_difference_is_detected`, `test_empty_custom_property_is_not_a_difference`, `test_empty_core_property_is_not_a_difference`, dan `test_metadata_part_without_values_is_not_a_difference`. |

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
- **Rollback manifest.** Pemulihan saat commit DOCX gagal adalah mekanisme yang
  sah; urutan dan batasnya dijelaskan di [urutan commit output](docx-engine.md#urutan-commit-output).

Batasnya jelas: normalisasi input, waktu, dan mekanisme tulis boleh; menulis
ulang isi output agar lolos verifikasi tidak boleh. Kalau verifikasi tidak bisa
dipenuhi dari sumber, build harus gagal.
