# Triase Test DOCX untuk Clean Room

- Status: hasil triase, tidak mengubah test atau kode produksi.
- Basis: branch `wave0/triage`, `main` `5d622ce`.
- Lingkup: seluruh `tests/docx/*.py` (49 berkas).
- Rujukan: [audit-register.md](audit-register.md), [clean-room-plan.md](clean-room-plan.md), dan [test-audit.md](test-audit.md).
- Keputusan clean room yang dipakai sebagai acuan: Adeu dan manifest lama tidak dibawa, marker istilah dihapus, `format.yaml` dihapus, reference menjadi pemilik nilai visual, dan kode hanya menulis struktur. Semua ini asumsi triase dari draf rencana; bila blocker keputusan berubah, klasifikasi ikut berubah (lihat §8).

## Daftar Isi

- [1. Metode](#1-metode)
- [2. Tabel triase per file](#2-tabel-triase-per-file)
- [3. Klasifikasi per file](#3-klasifikasi-per-file)
- [4. Anti-test yang harus dihapus](#4-anti-test-yang-harus-dihapus)
- [5. Museum yang wajib dibawa](#5-museum-yang-wajib-dibawa)
- [6. Ringkasan angka](#6-ringkasan-angka)
- [7. Perubahan klasifikasi terbesar](#7-perubahan-klasifikasi-terbesar)
- [8. Batas dan hal yang belum diverifikasi](#8-batas-dan-hal-yang-belum-diverifikasi)

## 1. Metode

1. Jumlah test diambil dari koleksi nyata, bukan hitungan nama fungsi:

   ```text
   python -m pytest tests/docx --collect-only -q
   1459 tests collected
   ```

   Ada 1.080 fungsi `test_`; selisih 379 berasal dari `pytest.mark.parametrize`.
   Angka ini belum menjalankan test dan tidak terpengaruh `-m "not slow"` di
   `pytest.ini`.
2. Klasifikasi ditentukan dari isi berkas: assertion, fixture, dan helper yang
   dipakai, bukan dari nama berkas. Setiap berkas dibaca; untuk berkas besar,
   tiap blok test dipetakan dari nama, docstring, dan assertion yang diekstrak.
3. Klasifikasi berlaku per berkas (dominan). Satu berkas boleh memuat test
   museum atau aturan yang harus diselamatkan; hal itu ditulis di kolom catatan
   dan di [§5](#5-museum-yang-wajib-dibawa).
4. Kolom "perkiraan dibuang" menghitung test yang hilang, bukan test yang
   ditulis ulang. Test yang ditulis ulang tetap dihitung sebagai dibawa karena
   perilakunya diuji kembali.

## 2. Tabel triase per file

| File | Test | Dominan | Catatan | Perkiraan dibuang |
| --- | ---: | --- | --- | ---: |
| `test_adeu_manifest.py` | 13 | drop | Schema, hash, dan roundtrip manifest Adeu. Adeu tidak dibawa. | 13 |
| `test_adeu_paragraph_ids.py` | 15 | drop | Bookmark `pNNNN` dan manifest Adeu. Tidak dibawa. | 15 |
| `test_adeu_reconcile.py` | 25 | drop | Rekonsiliasi DOCX→Markdown, CLI dan exit code Adeu. Tidak dibawa. | 25 |
| `test_api_removed.py` | 7 | drop | `assert not hasattr` untuk API mati dan alias stage; seluruh permukaan hilang bersama modul lama. | 7 |
| `test_captions.py` | 11 | rewrite | Aturan marker tabel layout/tanpa-caption tetap: marker harus baris non-kosong terdekat, tidak boleh di dalam fence, dan memilih tabel menurut ordinal. API `layout_table_indexes` pindah ke filter. | 3 |
| `test_command.py` | 3 | drop | Golden seluruh part, hash byte-identik, dan manifest Adeu; mengunci XML internal. | 3 |
| `test_command_paths.py` | 3 | rewrite | Kontrak path `build_docx` tetap: `expanduser`, `OUTPUT-DOCX`, dan output tidak boleh di dalam workspace. Fake `Pipeline` diganti. | 0 |
| `test_document.py` | 37 | keep | Kontrak `document.md`: front matter, urutan body per struktur, path escape, aset gambar, dan kode fence. Tiga test bergantung marker `{{?…?}}` atau `glossary_is_override` (F07). | 3 |
| `test_docx_body_errors.py` | 5 | rewrite | Pemetaan error domain saat `word/document.xml` hilang. Kode error dipertahankan, target package baru. | 0 |
| `test_docx_config.py` | 71 | drop | Seluruh schema `format.yaml`/`structure.yaml` yang dihapus. Sekitar 8 aturan skema (label satu token, separator, enum tabel, flag struktur) ditulis ulang di config baru. | 63 |
| `test_docx_numbering.py` | 19 | drop | `to_roman`/`roman_to_int` tidak lagi dipakai produksi karena numbering pindah ke Word. Satu test hanya memeriksa API lama yang dihapus. | 19 |
| `test_docx_package.py` | 17 | rewrite | Kontrak OPC inti: save atomik, part lain byte-identik, validasi content-type dan relationship. API `DocumentPackage` berubah. | 3 |
| `test_docx_page.py` | 33 | rewrite | A4 11906×16838, landscape, dan `content_width = width − margin − gutter`. Helper `package.page` diganti; belasan test error-path helper dibuang. | 4 |
| `test_docx_paragraphs.py` | 12 | rewrite | Semantik `paragraph_text` yang dipakai caption/terms: `instrText` diabaikan, tab/br, hyperlink, nested paragraph. | 2 |
| `test_docx_runs.py` | 25 | drop | Urutan child `rPr`/`t`, `xml:space` per segmen, dan `strip_bold_from_rpr`. Mengunci XML internal dan direct formatting. | 25 |
| `test_docx_xml.py` | 11 | drop | `PPR_ORDER`/`RPR_ORDER`, canonicalize, `qn`, dan orde elemen. Satu test klasifikasi style (heading/caption/code/cover) layak ditulis ulang. | 10 |
| `test_equations.py` | 5 | drop | TC field dan SEQ internal untuk daftar persamaan. Mekanisme field berubah. | 5 |
| `test_fences.py` | 36 | drop | `masked_lines`/`inline_code_text` marker-aware. Marker istilah dihapus; aturan fence masuk korpus parity. | 36 |
| `test_fields_edges.py` | 40 | drop | Builder/parser field: `fldChar`, simple field, anchor `insert_toc`, `dirty`. Seluruhnya internal package. | 40 |
| `test_front_matter.py` | 42 | drop | Menyuntik raw OpenXML `sectPr` dari Markdown dan mengunci margin config (`top=2268`) — anti-test A-01. Sekitar 12 aturan marker/fence/appendix layak ditulis ulang. | 30 |
| `test_lists.py` | 84 | drop | Field `TOC \c`/`\f`, SDT, metrik, dan anchor. Museum C-01/C-17 (sekitar 8 test) dibawa; sisanya internal. | 76 |
| `test_markdown_blocks.py` | 3 | rewrite | Jenis blok, nomor baris, dan footnote tetap; golden `thesis.json` dibuat ulang dari korpus. | 1 |
| `test_markdown_headings.py` | 12 | keep | H1 uppercase, `LINE_BREAK` untuk `BAB_ROMAN`, `{-}`/`unnumbered`, dan H2–H6 tidak berubah. Tiga test `balance_title` (E-11, dead API) dibuang. | 3 |
| `test_metadata.py` | 14 | keep | `report_name` wajib, di-strip, dan menolak path/nama tidak aman. Satu test API lama dibuang. | 1 |
| `test_native_numbering.py` | 12 | drop | Numbering `BAB_ROMAN` di derived reference. Kepemilikan numbering masih keputusan terbuka, test mengunci satu jawaban. | 12 |
| `test_package_edges.py` | 64 | drop | Edge case OPC internal: nama part, rels, content type, save non-atomik. Sekitar 6 aturan validasi layak dicakup ulang. | 58 |
| `test_package_security.py` | 13 | keep | Batas ZIP: 100 MB bomb, rasio kompresi, jumlah entry, EOCD palsu, dan zip64. Wajib dibawa ke package baru. | 0 |
| `test_page_numbers.py` | 21 | rewrite | Romawi/Arab per section, footer kosong di cover, posisi kanan/tengah, dan first-page variant. Assertion stage/metrik dibuang. | 2 |
| `test_pandoc_determinism.py` | 1 | keep | Custom properties deterministik lintas root checkout (F16). Aturan reproducible build. | 0 |
| `test_pandoc_stage.py` | 30 | rewrite | Command Pandoc (tanpa lua filter, `resource-path`, `SOURCE_DATE_EPOCH`), metadata file deterministik, dan `find_pandoc`. Assertion metadata stage dibuang. | 4 |
| `test_pipeline.py` | 15 | drop | Registry dan urutan stage; `requires` dihitung sebagai prefix sehingga tautologis (F23). Museum F02 ada di `test_pipeline_edges.py`. | 15 |
| `test_pipeline_edges.py` | 50 | drop | Workspace, guard, rollback, cleanup, dan metrics. Museum F01 (sekitar 7) dan F02 (2) dibawa. | 43 |
| `test_plantuml_docx.py` | 139 | keep | PlantUML dipindah, bukan ditulis ulang: ekstraksi fence, caption, cache, batas output, dan keamanan symlink. | 3 |
| `test_sections.py` | 49 | drop | `sectPr` internal, golden 13 section, wrapper/SDT, dan metrics. Sekitar 6 aturan (landscape swap, cover/front matter/body, heading numbering) ditulis ulang. | 43 |
| `test_stages_captions.py` | 133 | drop | 38 dari 68 fungsi adalah parser prefix/label/separator yang dihapus; `assert_caption_style` mengunci direct formatting (10 pt, spacing 0/0, keepNext). Museum B-01/B-02/B-03 dibawa; penomoran per bab ditulis ulang. | 90 |
| `test_stages_code.py` | 21 | drop | Border, margin, dan font tabel kode ditulis langsung; plus idempotensi stage. Sekitar 6 aturan deteksi blok kode/1×1 ditulis ulang. | 15 |
| `test_stages_equations.py` | 10 | rewrite | Nomor per bab, `ChapterTitle`, dan nomor di luar OMML tetap. Tiga test `w:ind`/`w:tabs` (C-14) dibuang. | 3 |
| `test_stages_layout.py` | 29 | drop | Normalize menulis `spacing`/`jc`/`ind`/tab dan strip bold langsung (A-07, D-11). Seluruh berkas mengunci direct formatting. | 29 |
| `test_stages_numbering.py` | 4 | drop | Indent, tab, dan bold numbering ditulis langsung; stage numbering tidak ada di target. | 4 |
| `test_stages_terms.py` | 82 | drop | Marker `{{?…?}}`, review, dan metrics; marker dihapus. Museum E-01/E-02/E-03 (sekitar 12) dibawa; loader glosarium dan verifikasi (sekitar 10) ditulis ulang ke `terms.txt`. | 60 |
| `test_style_parity.py` | 8 | keep | Gate visual: tidak ada style token highlight, tidak ada style di luar reference, dan style retire tetap absen (ADR 0018/0019). | 0 |
| `test_style_reference.py` | 37 | rewrite | Nilai style (`Normal`, Heading, caption, abstract) pindah ke reference builder. Sekitar 15 test kontrak derived (A-08) dibuang; nilai 10/12 pt menunggu keputusan. | 15 |
| `test_tables.py` | 4 | drop | Mengunci `w:tblBorders`/`w:tcBorders` langsung (B-11). Border pindah ke style `Table`. | 4 |
| `test_terms.py` | 27 | rewrite | Loader `terms.yaml` dan proteksi sitasi/URL/abbr tetap; `applied == 5` (mengecualikan sel tabel) adalah anti-test; format pindah ke `terms.txt`. | 4 |
| `test_toc.py` | 68 | drop | Field TOC, SDT gallery, dan golden jumlah field. Sekitar 8 aturan tab position/verifikasi style ditulis ulang. | 60 |
| `test_toc_scope.py` | 35 | drop | C-22: mayoritas menguji `insert_toc(caption)` yang bukan jalur produksi; hanya 5 test menyentuh stage. | 35 |
| `test_tree_digest.py` | 8 | drop | `tree_digest` internal dan `changed`/idempotensi per stage. | 8 |
| `test_trust_boundary.py` | 3 | keep | Kode hanya dari package, tidak ada eksekusi dari folder input, dan `data_root` tidak fallback ke cwd. Path modul disesuaikan. | 0 |
| `test_validate_captions.py` | 53 | keep | Aturan caption tabel/gambar, E-05 (10 test), dan regresi B-02/B-03. Satu test metadata stage dibuang. | 2 |
| **Total** | **1.459** | — | 9 keep, 12 rewrite, 28 drop, 0 museum dominan | **896** |

## 3. Klasifikasi per file

| Klasifikasi | Arti | Tindakan |
| --- | --- | --- |
| keep | Menguji aturan panduan, kontrak input/output, atau invariant keamanan yang tetap berlaku. | Pindahkan berkas, sesuaikan import dan nama API. |
| rewrite | Perilaku yang sama tetap dibutuhkan, tetapi test menargetkan fungsi, stage, atau struktur lama. | Tulis ulang terhadap API `docx_next`; assertion lama tidak disalin. |
| drop | Mengunci XML internal, urutan/nama stage, fungsi privat, API mati, atau golden byte. | Hapus; jangan port apa pun kecuali butir yang disebut di catatan. |
| museum | Mereproduksi bug nyata dengan ID register. | Wajib ditulis ulang sebagai test regresi di engine baru. |

### 3.1 Keep (9 file, 280 test)

`test_document.py`, `test_markdown_headings.py`, `test_metadata.py`,
`test_package_security.py`, `test_pandoc_determinism.py`,
`test_plantuml_docx.py`, `test_style_parity.py`, `test_trust_boundary.py`,
`test_validate_captions.py`.

Alasan: isinya kontrak `document.md`, aturan panduan (H1 uppercase, caption
wajib, alt text, posisi nomor halaman), batas keamanan (ZIP bomb, trust
boundary), atau gate visual. Sebagian besar hanya perlu penyesuaian import.

### 3.2 Rewrite (12 file, 209 test)

`test_captions.py`, `test_command_paths.py`, `test_docx_body_errors.py`,
`test_docx_package.py`, `test_docx_page.py`, `test_docx_paragraphs.py`,
`test_markdown_blocks.py`, `test_page_numbers.py`, `test_pandoc_stage.py`,
`test_stages_equations.py`, `test_style_reference.py`, `test_terms.py`.

Alasan: perilakunya masih dipakai, tetapi objek yang diuji berubah
(`DocumentPackage` → package baru, stage → filter, `terms.yaml` → `terms.txt`,
derived reference → reference builder).

### 3.3 Drop (28 file, 970 test)

`test_adeu_manifest.py`, `test_adeu_paragraph_ids.py`,
`test_adeu_reconcile.py`, `test_api_removed.py`, `test_command.py`,
`test_docx_config.py`, `test_docx_numbering.py`, `test_docx_runs.py`,
`test_docx_xml.py`, `test_equations.py`, `test_fences.py`,
`test_fields_edges.py`, `test_front_matter.py`, `test_lists.py`,
`test_native_numbering.py`, `test_package_edges.py`, `test_pipeline.py`,
`test_pipeline_edges.py`, `test_sections.py`, `test_stages_captions.py`,
`test_stages_code.py`, `test_stages_layout.py`, `test_stages_numbering.py`,
`test_stages_terms.py`, `test_tables.py`, `test_toc.py`, `test_toc_scope.py`,
`test_tree_digest.py`.

Dari 970 test itu, sekitar 127 test diselamatkan sebagai museum atau aturan
yang ditulis ulang (lihat §2 dan §5), sehingga perkiraan yang benar-benar
dibuang adalah 843 test.

### 3.4 Museum (0 file dominan)

Tidak ada berkas yang mayoritas isinya reproduksi bug. Museum yang ada
tersebar sebagai subset di empat berkas drop:

| Berkas | ID museum | Perkiraan test |
| --- | --- | ---: |
| `test_lists.py` | C-01, C-17 | 8 |
| `test_pipeline_edges.py` | F01, F02 | 9 |
| `test_stages_captions.py` | B-01, B-02, B-03 | 25 |
| `test_stages_terms.py` | E-01, E-02, E-03 | 12 |

E-05 berada di berkas keep `test_validate_captions.py`; D-01 belum punya test
regresi di suite saat ini.

## 4. Anti-test yang harus dihapus

Anti-test adalah test yang lulus justru karena bug atau direct formatting
dipertahankan. Test berikut **tidak boleh** dibawa apa adanya.

| Lokasi | Anti-test | Alasan |
| --- | --- | --- |
| `tests/docx/test_terms.py:288` | `assert report.applied == 5` | Menetapkan jumlah istilah yang di-apply sambil mengecualikan satu sel tabel. Angka ini mengunci cakupan lama, bukan aturan. Ganti dengan assertion peristiwa: sel tabel ikut diproses dan teks berubah. |
| `tests/docx/test_stages_captions.py:92-118` | `assert_caption_style` | Mengunci direct formatting caption: `w:spacing before=0 after=0 line=240`, ukuran run 10 pt, `bold=False`, `italic=False`, dan `keepNext`. Semua ini milik `reference.docx`, bukan kode. |
| `tests/docx/test_tables.py:68-101` | `test_grid_style_sets_full_single_borders`, `test_scientific_style_keeps_current_borders` | Mengunci `w:tblBorders` per tabel (`val=single`, `sz=4/8`, `color=000000`) dan `nil` untuk layout. Border pindah ke style `Table`. |
| `tests/docx/test_stages_code.py:154` | `test_code_table_border_and_margin` | Mengunci `w:tblW=5000 pct`, `tcMar=108`, border `single 8`, dan memanggil `code_table_border_constant_matches()` yang membandingkan konstanta dengan dirinya sendiri. |
| `tests/docx/test_front_matter.py:91-101` | `test_section_break_uses_format_yaml_margins` | Mengunci margin `format.yaml` (`top=2268`, `left=2268`) dan menolak nilai reference (`top=1134`, `right=1417`). Ini kebalikan dari A-01/ADR 0019. |
| `tests/docx/test_stages_layout.py` | Seluruh `test_normalize_*` | Memeriksa `w:spacing`, `w:jc`, `w:ind`, tab stop, dan `strip_bold` yang ditulis langsung ke paragraf (A-07, D-11). |
| `tests/docx/test_stages_equations.py:265` | `test_tab_stop_and_indentation` | Mengunci `w:tabs`/`w:ind` per paragraf persamaan (C-14). |
| `tests/docx/test_pipeline.py:40-57` | `test_canonical_specs_requires_is_prefix` | Tautologis: `requires` dibuat sebagai prefix lalu diuji sebagai prefix. F02 lolos. |
| `tests/docx/test_pipeline.py:107-112` | `test_pipeline_registers_each_stage_exactly_once` | Mengunci urutan registry, bukan perilaku build. |
| `tests/docx/test_toc.py:293-320` | `test_golden_toc_field_count_and_instructions`, `test_golden_toc_sdt_count` | Menghitung jumlah field/SDT hasil build sendiri sebagai golden. |
| `tests/docx/test_sections.py:255-289` | `test_iter_sections_golden_baseline`, `test_golden_header_footer_per_section` | Golden 13 section dari satu fixture; mengunci struktur internal. |
| `tests/docx/test_validate_captions.py:488-494` | `test_validate_stage_metadata` | Mengunci `order == 10`, `mutates == frozenset()`, dan `idempotent` stage. |
| `tests/docx/test_lists.py:293` | `test_stage_metadata` | Mengunci `order == 150` dan `requires` prefix. |
| `tests/docx/test_fences.py` (banyak) | `assert masked[...] == "{{?setelah?}}"` | Mengharapkan marker istilah tetap ada dan hanya di-mask. Marker dihapus, jadi test ini tidak punya objek. |
| `tests/docx/test_stages_terms.py:504` | `test_apply_terms_ignores_marker_inside_code_block` | `assert texts[0] == "{{?validation dataset?}}"`: mengharapkan marker tetap literal di output. Setelah marker dihapus, tidak ada yang boleh dipertahankan. |
| `tests/docx/test_document.py:368-378` | `test_image_inside_marker_inline_code_is_ignored` | Menguji pengecualian gambar di dalam marker istilah. Marker tidak ada lagi. |
| `tests/docx/test_metadata.py:76-78` | `test_old_api_report_name_and_normalize_author_missing` | `assert not hasattr` untuk API yang memang dihapus; tidak menguji perilaku. |
| `tests/docx/test_docx_numbering.py:41-61` | `test_text_based_chapter_number_helpers_are_removed` | Sama: hanya memeriksa ketiadaan helper lama. |
| `tests/docx/test_docx_config.py:728-738` | `test_table_style_grid_is_loaded` | Menulis nilai yang sudah ada di `format.yaml` lalu meng-assert input (D-15). Tidak bisa gagal bila pembaca berhenti bekerja. |

Aturan umum pengganti:

- Assertion harus berupa perilaku output (teks caption, urutan daftar, field
  yang benar, error code), bukan bentuk XML atau angka metrik internal.
- Setiap test yang menyebut ukuran font, spasi, border, margin, atau warna
  harus membaca nilai dari `reference.docx`, bukan menuliskan konstanta.
- Test hitung (`applied`, `seq_fields`, `headings_numbered`, `tables`) hanya
  boleh dipakai bila definisi hitungannya adalah kontrak pengguna.

## 5. Museum yang wajib dibawa

ID diverifikasi terhadap [audit-register.md](audit-register.md). Semua museum
harus ditulis ulang di engine baru; test lama tidak boleh disalin mentah
karena memakai API stage/XML lama.

| ID | Bug yang direproduksi | Test sekarang | Wajib di engine baru |
| --- | --- | --- | --- |
| C-01 | Hanya marker gambar aktif → output GAMBAR lalu TABEL; anchor `None` menyisipkan sebelum bab. | `test_lists.py::test_partial_markers_keep_canonical_list_order`, `::test_marker_order_does_not_override_canonical_list_order`, `::test_list_order_is_tables_then_figures` | Urutan kanonik TABEL → GAMBAR → PERSAMAAN → LAMPIRAN untuk setiap subset marker. |
| C-17 | Posisi daftar diturunkan dari marker dan urutan kanonik; menghapus satu marker membalik urutan. | `test_lists.py::test_partial_markers_keep_canonical_list_order`, `::test_all_markers_keep_canonical_order_and_own_positions`, `::test_table_marker_anchors_to_matching_table_ordinal`, `::test_stage_is_idempotent_with_markers` | Hapus satu marker, run ulang: urutan daftar tidak berubah dan posisi tiap daftar tetap. |
| D-01 | `font.body.color`/`font.body.first_line_indent` didokumentasikan, tetapi build menolak atau menimpa nilai (`111111`→`000000`, indent 567 vs 709). | Belum ada test build. Yang ada hanya `test_docx_config.py::test_body_font_custom_color_and_indent_are_loaded` (input) dan `test_style_reference.py::test_custom_abstract_color_and_indent_come_from_reference`. | Test baru: set warna/indent body di `document.md`, build, lalu periksa `Normal`/body memakai nilai itu dan `AbstractBody` tidak berubah. |
| F01 | DOCX disimpan sebelum manifest; kegagalan tulis manifest meninggalkan DOCX final. | `test_pipeline_edges.py::test_pipeline_run_manifest_failure_leaves_no_final_docx`, `::test_pipeline_run_missing_docx_does_not_publish_manifest`, `::test_pipeline_run_validates_manifest_before_final_commit`, `::test_pipeline_run_docx_commit_failure_rolls_back_manifest`, `::test_pipeline_run_docx_commit_failure_restores_previous_files`, `::test_pipeline_run_manifest_commit_failure_reports_manifest_path`, `::test_pipeline_run_manifest_validation_failure_leaves_no_final_outputs` | Manifest ditulis dan divalidasi sebelum commit; kegagalan apa pun tidak meninggalkan `out/Tugas.docx` atau `out/build.json`. |
| F02 | Urutan eksekusi mengikuti argumen konstruktor, bukan urutan kanonik; `lists` berjalan sebelum `validate`. | `test_pipeline_edges.py::test_pipeline_rejects_reversed_stage_classes`, `::test_declared_order_accepts_full_set_and_rejects_permutation` | Pipeline menolak daftar stage terbalik dan subset, bukan hanya mendeklarasikan `requires`. |
| B-01 | Separator/label baru menyisakan prefix lama: `Tabel:1.1 1.1 Data penjualan`. | `test_stages_captions.py::test_separator_change_removes_old_number_from_prefix`, `::test_label_change_removes_old_label_and_number_from_prefix`, `::test_caption_prefix_truth_table`, `::test_historical_default_label_removed_without_number`, `::test_rejected_label_with_suffix_fails_loud`, `::test_prefix_regex_helpers_share_parser_boundary` (sekitar 20 test label/prefix) | Satu parser prefix menjadi satu-satunya sumber aturan; ganti separator/label, nomor lama hilang tepat satu kali, dan prefix asing gagal loud. Bila §18.3 memilih menghapus prefix, museum menjadi test error untuk prefix asing. |
| B-02 | Validasi caption memindai front matter; tabel 2×2 resmi tanpa caption menggagalkan build. | `test_stages_captions.py::test_front_matter_table_without_caption_is_not_validated`, `::test_body_table_without_caption_still_fails_with_front_matter_table`, `::test_without_body_heading_all_tables_remain_validated` | Caption wajib hanya setelah Heading 1 body pertama; tabel front matter tidak divalidasi. |
| B-03 | Gambar dalam sel tabel diberi `ImageCaption`; logo/tanda tangan berubah caption. | `test_stages_captions.py::test_image_inside_table_is_not_captioned`, `test_validate_captions.py::test_image_in_table_cell_without_alt_accepted`, `::test_validate_body_skips_image_in_table_cell` | Gambar dalam sel tidak pernah diberi caption dan tidak diwajibkan alt text. |
| E-01 | Marker istilah di sel tabel tidak di-apply; caption PlantUML tidak diproses. | `test_stages_terms.py::test_stage_terms_removes_markers_in_pandoc_table_and_caption`, `::test_apply_terms_removes_markers_in_non_body_paragraphs`, `::test_stage_terms_removes_non_body_markers_and_reviews_them` | Istilah di caption, tabel, dan sel tabel ikut italic; tidak ada marker tersisa di output. |
| E-02 | Istilah di `footnotes.xml` tidak di-apply dan tidak diverifikasi. | `test_stages_terms.py::test_apply_terms_processes_footnotes`, `::test_verify_terms_reports_footnote_term_and_marker`, `::test_verify_terms_footnote_label_uses_footnote_id`, `::test_apply_terms_footnote_survives_save_and_reload`, `::test_stage_terms_processes_pandoc_footnotes` | Footnote diproses, diverifikasi, dan lolos save/reload tanpa marker. |
| E-03 | Inline code multi-baris membocorkan marker; validate melihat tabel di code span; raw `sectPr` masuk `<pre>`. | `test_stages_terms.py::test_collect_markdown_terms_ignores_multiline_and_html_code`, `::test_collect_markdown_terms_sees_marker_in_table_after_code_span`, `::test_apply_terms_ignores_inline_code_runs`, `test_validate_captions.py::test_multiline_code_span_does_not_hide_real_table` | Code span/fence/HTML code tidak boleh menyembunyikan tabel nyata dan tidak boleh membocorkan istilah. |
| E-05 | Tabel header-only dengan caption bawah selalu ditolak; `_table_end` mengembalikan `None`. | `test_validate_captions.py::test_header_only_table_with_caption_below_accepted`, `::test_two_header_only_tables_do_not_share_one_caption`, `::test_two_tables_with_caption_above_accepted`, `::test_marker_table_does_not_claim_caption_below`, `::test_three_tables_with_mixed_captions_accepted`, `::test_caption_above_with_pipe_accepted`, `::test_caption_below_with_pipe_after_blank_accepted`, `::test_attached_colon_pipe_line_is_data_not_caption`, `::test_header_only_table_with_caption_below_with_pipe_accepted`, `::test_caption_text_in_table_cell_is_not_a_table_caption` | Tabel tanpa baris data boleh berakhir setelah delimiter, satu tabel mengklaim paling banyak satu caption, dan caption boleh mengandung pipa. |

Ringkasan: 12 ID, sekitar 64 test lama yang relevan, dan 1 test regresi baru
(D-01). C-20 tidak diminta sebagai museum, tetapi aturan performa
`_MarkerAnchorIndex` sebaiknya tetap diukur lewat bench, bukan test unit.

## 6. Ringkasan angka

| Metrik | Nilai |
| --- | ---: |
| Total berkas test DOCX | 49 |
| Fungsi `test_` | 1.080 |
| Test terkoleksi (termasuk parametriisasi) | 1.459 |
| File `keep` | 9 (280 test) |
| File `rewrite` | 12 (209 test) |
| File `drop` | 28 (970 test) |
| File `museum` (dominan) | 0 |
| Museum wajib dibawa | 12 ID, sekitar 64 test |
| Test yang diselamatkan dari berkas drop | sekitar 127 |
| **Perkiraan test dibuang** | **896 (61%)** |
| **Perkiraan test dibawa/ditulis ulang** | **563 (39%)** |

Rincian perkiraan dibuang:

- 843 test hilang dari 28 berkas drop (970 dikurangi 127 museum/aturan yang
  diselamatkan).
- 41 test hilang dari berkas rewrite karena mengunci detail lama (kontrak
  derived reference, alias, dan helper error).
- 12 test hilang dari berkas keep (anti-test, `balance_title`, `hasattr`, dan
  metadata stage).

Suite DOCX lama 26.113 baris. Dari 563 test yang dibawa, sebagian besar ditulis
ulang, sehingga LOC suite baru tidak bisa dibandingkan langsung. Target LOC di
[clean-room-plan.md](clean-room-plan.md) — unit filter 3.000–4.000, package
600–900, museum 1.000–1.500, parity 800–1.200 — cukup untuk sekitar 563 test
dengan rata-rata sekitar 10 baris per test.

## 7. Perubahan klasifikasi terbesar

1. **`test_stages_captions.py` (133 test, drop).** Ini berkas terbesar dan
   paling banyak berubah. Register menyebutnya "116 test relevan" untuk lane B,
   tetapi 38 dari 68 fungsi adalah matriks parser prefix/label/separator yang
   dihapus, dan helper `assert_caption_style` mengunci direct formatting.
   Hanya penomoran per bab, pemilihan tabel, dan museum B-01/B-02/B-03 yang
   dibawa.
2. **`test_docx_config.py` (71 test, drop).** Seluruh berkas menguji schema
   `format.yaml`/`structure.yaml` yang dihapus. Sebelum triase, berkas ini
   tampak sebagai "kontrak config"; setelah dibaca, 63 test tidak punya objek
   di engine baru.
3. **`test_lists.py` (84 test, drop).** Lane C memakai 191 test sebagai bukti
   cakupan, tetapi mayoritas menguji `TOC \c`/`\f`, SDT, metrik, dan fallback
   anchor. Nilai produknya kini hanya blok museum C-01/C-17 (8 test).
4. **`test_toc_scope.py` (35 test, drop).** C-22 sudah menandai bahwa
   mayoritas test menguji cabang `insert_toc(caption)` non-produksi. Setelah
   dibaca, hanya 5 test yang menyentuh `TocStage`; sisanya tidak melindungi
   perilaku build.
5. **`test_validate_captions.py` (53 test, keep).** Kebalikannya: meski
   namanya "validate", isinya justru aturan panduan dan museum E-05/B-02/B-03
   yang paling layak dibawa.

## 8. Batas dan hal yang belum diverifikasi

- Angka test berasal dari koleksi, bukan eksekusi. Suite tidak dijalankan
  karena triase ini read-only dan beberapa test membutuhkan Pandoc/PlantUML.
- Perkiraan "dibuang" adalah penilaian per berkas, bukan hasil hitung per
  test. Selisih beberapa test mungkin terjadi saat penulisan ulang.
- D-01 belum punya test regresi build; yang ada hanya test input config dan
  test nilai abstract. Museum D-01 harus ditulis baru.
- Keputusan §18.3 (hapus parser prefix) belum final. Jika parser
  dipertahankan, museum B-01 berubah dari "test error prefix" menjadi matriks
  11 kasus seperti sekarang; jumlah test yang dibawa bertambah sekitar 20.
- Keputusan pemilik numbering (register §6 butir 11) menentukan apakah
  `test_native_numbering.py` dan bagian numbering di `test_sections.py` perlu
  ditulis ulang. Dokumen ini menganggap keduanya drop karena saat ini mengunci
  derived reference.
