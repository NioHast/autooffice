# Register Audit DOCX

- Status: register kerja, bukan gate rilis. Basis kode `c314557`; basis rencana audit `eb944ec`.
- Lingkup: enam lane audit ([audit-plan.md](audit-plan.md) §4) dan [test-audit.md](test-audit.md) fase 1b.
- Sumber temuan: `lane-A.md` sampai `lane-F.md` di `C:/Users/nioha/AppData/Local/Temp/audit-docx/` (di luar repo) dan `docs/dev/test-audit.md`.
- Dokumen ini tidak mengubah `src/`, `tests/`, atau laporan lane. Tidak ada commit, push, atau merge.
- Rujukan keputusan: [ADR 0019](../decisions/0019-reference-docx-as-single-visual-source.md), [roadmap-simplification.md](roadmap-simplification.md), dan aturan §8 [audit-plan.md](audit-plan.md).

Cara hitung:

1. **Mentah lane** = 106 temuan ber-ID (A 12, B 11, C 24, D 15, E 19, F 25). **Mentah audit test** = 6 kelompok temuan yang relevan DOCX (T-01 sampai T-06). Total mentah 112.
2. **Unik** = 106 baris register. Sembilan temuan digabung menjadi tiga baris lintas lane (reduksi 6): A-06/B-07/D-10/F13, A-08/D-12/F19, dan D-11/F15. Pengelompokan dalam lane yang sama tidak dihitung sebagai dedupe; temuan tetap tampil dengan ID asalnya.
3. **Severity** mengikuti lane dan ditulis `high`, `med` (medium), `low`. D-10 tidak menyebut severity; register memakai `medium` sesuai audit-plan §8 (duplikasi nilai = medium).
4. **Wave**: `W1` = sekarang sebelum 3c (gelombang 1–2), `W3` = 3c–3d (gelombang 3–4), `W5` = setelah 3d (gelombang 5), `DOC` = dokumentasi saja.
5. Satu temuan boleh menyentuh beberapa rubrik. Register menulis rubrik utama di kolom `Rubrik`; rubrik sekunder disebut di kolom temuan bila relevan.
6. Label `BUKAN TEMUAN` tidak dipakai. Catatan lane yang bukan temuan (page break ganda, penomoran lampiran) dipindahkan ke §6.

## Daftar Isi

- [1. Ringkasan angka](#1-ringkasan-angka)
- [2. Register per rubrik](#2-register-per-rubrik)
- [3. Top 10 perbaikan sekarang](#3-top-10-perbaikan-sekarang)
- [4. Prasyarat 3c](#4-prasyarat-3c)
- [5. Yang ditunda](#5-yang-ditunda)
- [6. Keputusan yang masih terbuka](#6-keputusan-yang-masih-terbuka)
- [7. Indeks bukti](#7-indeks-bukti)

## 1. Ringkasan angka

| Metrik | Mentah | Unik | Catatan |
| --- | ---: | ---: | --- |
| Lane A | 12 | 12 | style, reference, format.yaml |
| Lane B | 11 | 11 | caption dan tabel |
| Lane C | 24 | 24 | field, TOC, daftar, persamaan |
| Lane D | 15 | 15 | config dan nilai |
| Lane E | 19 | 19 | parsing teks, terms, validasi |
| Lane F | 25 | 25 | pipeline, aset, integrasi |
| Audit test | 6 | 6 | T-01 sampai T-06; 55 ID/9 RT repo diagregasi, hanya yang relevan DOCX |
| **Total** | **112** | **106** | reduksi 6 dari 3 baris gabungan |

Pada tabel rubrik, kolom `Mentah` menghitung temuan mentah; kolom `Unik`, `High`, `Medium`, dan `Low` menghitung baris register setelah dedupe. Karena itu jumlah H+M+L lebih kecil dari `Mentah` pada Dobel dan Timpa.

| Rubrik | Mentah | Unik | High | Medium | Low |
| --- | ---: | ---: | ---: | ---: | ---: |
| Salah | 28 | 28 | 9 | 12 | 7 |
| Mati | 14 | 14 | 0 | 4 | 10 |
| Usang | 11 | 11 | 0 | 5 | 6 |
| Dobel | 12 | 9 | 0 | 7 | 2 |
| Timpa | 8 | 7 | 0 | 4 | 3 |
| Berlapis | 9 | 7 | 2 | 3 | 2 |
| Kusut | 9 | 9 | 1 | 7 | 1 |
| Lambat | 7 | 7 | 2 | 1 | 4 |
| Lemah | 14 | 14 | 3 | 8 | 3 |
| **Total** | **112** | **106** | **17** | **51** | **38** |

Angka kunci:

- **Bug Salah**: 28 temuan, 9 high, 12 medium, 7 low. Sembilan high adalah B-01, B-02, C-01, D-01, E-01, E-02, E-03, E-05, dan F01. E-01, E-02, dan E-03 sudah selesai di branch `fix/terms-scope`; B-01 dan B-02 sudah selesai di branch `fix/caption-prefix`; E-05 sudah selesai di branch `fix/e05-header-only-table`; sisa high terbuka 3: C-01, D-01, dan F01.
- **Dead/test-only/legacy**: 25 baris (Mati 14, Usang 11). Rincian: 13 baris dead/test-only lane, 1 baris audit test, 10 baris legacy lane, 1 baris stale golden.
- **Nilai ganda**: 9 baris Dobel; baris gabungan A-06/B-07/D-10/F13 memuat 16 nilai visual dengan lebih dari satu pemilik.
- **Direct formatting**: 7 baris Timpa, 22 lokasi penulisan properti langsung di jalur output.
- **Fungsi melewati ambang**: 33 fungsi dalam 9 baris Kusut (statements, effective lines, branches, depth, atau params).
- **Keputusan**: 30 `PERBAIKI SEKARANG`, 8 `SELESAI` (B-01, B-02, B-03, C-20, E-01, E-02, E-03, E-05), 35 `DI 3C-3D`, 30 `SETELAH 3D`, 3 `TERIMA+DOKUMENTASI`.

## Aturan tetap

### 1. Precedence nilai

Jika satu nilai visual muncul di lebih dari satu tempat, urutan pemenang:

1. **Panduan UNDIP** (dokumen resmi program studi).
2. **`reference.docx`** (sumber visual, ADR 0019).
3. **Config lama** (`format.yaml`) — hanya sampai 3c menghapusnya.

Jika panduan tidak mengatur, `reference.docx` menang. Jika reference tidak memuat, config lama boleh dipakai sementara dan wajib dicatat sebagai utang 3c.

### 2. Reference-only formatting

Perubahan style/formatting **hanya** dilakukan di `reference.docx`.

Kode **tidak boleh** menulis properti tampilan baru:

```text
w:jc · w:spacing · w:sz · w:b · w:rFonts · w:ind · w:tblBorders · w:tcMar
```

Kode hanya boleh menulis **struktur**: field, `w:sectPr`, page break, bookmark, `numId`, teks/caption.

Pengecualian sementara: `package/styles.py` saat menulis definisi style — targetnya dihapus di 3d. Pelanggaran yang sudah ada (`layout.py`, `paragraphs.py`, `captions.py`, `tables.py`, derived reference) adalah **sasaran 3c/3d**, bukan preseden untuk menambah yang baru.

### 3. Contoh penerapan

| Nilai | Panduan | Reference | Config | Pemenang | Tindakan |
|---|---|---|---|---|---|
| Margin | 4/3/4/3 | 2/2,5/3/2,5 | 4/3/4/3 | Panduan | tulis 4/3/4/3 ke reference |
| Heading1 | 12 pt | 14 pt | 12 pt | Panduan | reference → 12 pt |
| Caption | 12 pt | 12 pt | 10 pt | Panduan | reference 12 pt; config dihapus |
| Cover spacing | tidak diatur | 567/170/454/227/170 | 0 | Reference | pertahankan reference |
| Gutter | tidak diatur | 0 | 0 | Reference | tetap |

### 4. Cara mengubah style

1. backup `reference.docx`;
2. edit di Word;
3. build tiga contoh;
4. bandingkan halaman, heading, caption;
5. commit reference + perbarui test yang mengunci nilainya.

Bukan lewat `format.yaml`, bukan lewat kode.

## 2. Register per rubrik

Kolom `file:baris` memakai path relatif `src/autooffice/docx/` kecuali disebut lain. `reference.docx` merujuk `src/autooffice/docx/data/formats/undip-msi/reference.docx`. Kolom bukti merujuk ID lane dan skrip di §7; angka adalah hasil yang dijalankan lane, bukan render Word.

### 2.1 Salah

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-01 | Salah | `stages/style_reference.py:575,586-600`; `package/styles.py:637,890-955` | Edit pemilik di reference dibuang build: Heading1 36→24, ImageCaption 30→20, page Letter/A4, margin reference hilang | repro A-01: output sz24/20, 11906/16838, 2268/1701 | med | DI 3C-3D | W3 |
| A-02 | Salah | `package/styles.py:481,487` | `level=True` menulis `w:ilvl val="True"`; `num_id` menolak bool, `level` tidak | repro A-02: XML tidak valid | low | SETELAH 3D | W5 |
| A-03 | Salah | `package/styles.py:548,551` | `ilvl`/`numId` non-integer melempar `ValueError` mentah, bukan `StyleError` | repro A-03: `ilvl=abc` → ValueError | low | SETELAH 3D | W5 |
| A-12 | Salah | `stages/style_reference.py:618-634`; `tests/docx/test_native_numbering.py:207` | `verify_reference_docx` tidak memeriksa `pgSz`/`pgMar`; geometri rusak lolos | repro A-12: `pgMar top=1 left=1` lolos | low | DI 3C-3D | W3 |
| B-01 | Salah | `package/captions.py:353-540,579-610` | Separator/label baru menyisakan prefix lama: `Tabel:1.1 1.1 Data penjualan`; kini satu parser prefix dipakai semua jalur, tanda baca setelah nomor selalu dikonsumsi, dan nomor tidak dianggap prefix bila langsung diikuti huruf/angka | repro B-01 kini `Tabel:1.1 Data`; test `test_separator_change_removes_old_number_from_prefix`, `test_caption_prefix_truth_table`, `test_caption_prefix_sources_are_literal`, `test_historical_default_label_removed_without_number`, `test_rejected_label_with_suffix_fails_loud`, `test_configured_suffixed_label_wins_and_is_idempotent`, `test_prefix_regex_helpers_share_parser_boundary` | high | SELESAI | W1 |
| B-02 | Salah | `stages/captions.py:191-297,382-405`; `package/captions.py:858-891`; `docs/user/document-format.md:214` | Validasi caption memindai front matter; tabel 2×2 resmi tanpa caption gagal build; kini caption hanya diwajibkan setelah Heading 1 bab body pertama, sedangkan tabel body tanpa caption tetap `CAPTION-MISSING` | test `test_front_matter_table_without_caption_is_not_validated`, `test_body_table_without_caption_still_fails_with_front_matter_table`, `test_without_body_heading_all_tables_remain_validated` | high | SELESAI | W1 |
| B-03 | Salah | `package/captions.py:893-916`; `stages/validate.py:180-197,231-260` | Gambar dalam sel tabel diberi `ImageCaption`; logo/tanda tangan berubah caption; kini gambar sel dilewati dan alt text sel tidak diwajibkan karena caption tabel menjadi konteks sel | test `test_image_inside_table_is_not_captioned`, `test_image_in_table_cell_without_alt_accepted` | med | SELESAI | - |
| B-04 | Salah | `stages/captions.py:358`; `package/tables.py:977-1000` | Metrik `tables` = jumlah tabel berubah, bukan jumlah tabel; run kedua 1→0 | repro B-04: `table_captions` tetap 1 | low | SETELAH 3D | W5 |
| C-01 | Salah | `stages/lists.py:769-793`; `docs/dev/formats.md:165` | Hanya marker gambar aktif → output GAMBAR lalu TABEL; anchor `None` menyisipkan sebelum bab | repro C-01: urutan kontrak TABEL lalu GAMBAR dilanggar | high | PERBAIKI SEKARANG | W1 |
| C-02 | Salah | `stages/lists.py:562-579` | TC lampiran tidak ditulis ulang saat heading berubah; judul basi bertahan | repro C-02: run 2 masih `Lampiran 1 Data Lama` | med | SETELAH 3D | W5 |
| C-03 | Salah | `stages/lists.py:743-747`; `package/fields.py:1126-1148` | Judul daftar lama di luar SDT + field `TOC \c` → dua `DAFTAR TABEL` | repro C-03: duplikat judul | med | SETELAH 3D | W5 |
| C-04 | Salah | `stages/lists.py:488,572`; `stages/equations.py:356`; `package/fields.py:489-540` | Field malformed di heading/caption/persamaan menggagalkan seluruh build; `TocStage` toleran | repro C-04: `StageError [lists] (FIELD)` | med | SETELAH 3D | W5 |
| C-05 | Salah | `package/fields.py:270-279,848-861` | `TC "..." \f "Persamaan"` dianggap list TOC; gallery TOC utama + TC menghasilkan dua gallery | repro C-05: satu gallery kosong | med | SETELAH 3D | W5 |
| C-06 | Salah | `package/fields.py:1001-1057` | `_remove_field` tidak menghapus run `w:instrText`; instruksi yatim tertinggal | repro C-06: `instrText=2`, `fldChar=3` | low | SETELAH 3D | W5 |
| C-07 | Salah | `stages/lists.py:776-789`; `package/fields.py:1375-1389` | Daftar ke-2/3 setelah page break tidak mendapat `pageBreakBefore`; menumpuk di halaman TABEL | repro C-07: tiga judul satu halaman | med | SETELAH 3D | W5 |
| D-01 | Salah | `stages/style_reference.py:361-389,42-52,579-580,611`; `config/format.py:361-391` | `font.body.color`/`first_line_indent` didokumentasikan, tetapi `AbstractBody` dibekukan dan hanya diverifikasi | repro D-01: `111111`→`000000`; indent `567` vs `709` | high | PERBAIKI SEKARANG | W1 |
| D-03 | Salah | `config/format.py:487-496` | `outline_level` float dipotong diam-diam: 1.7→1, 2.9→2; skema menuntut integer | repro D R1 | low | DI 3C-3D | W3 |
| D-04 | Salah | `config/structure.py:238-243` | `structure.format` hanya `validate_id`; format hantu diterima sampai `CFG-DATA-MISSING` saat build | repro D-04: `format_id=tidak-ada` lolos | med | DI 3C-3D | W3 |
| E-01 | Salah | `terms/apply.py:312-323`; `terms/model.py:517-529`; `stages/terms.py:190` | Marker istilah di sel tabel tidak di-apply; review tetap melihat marker; caption PlantUML tidak pernah diproses | repro E-01: `{{?machine learning?}}` tetap di XML | high | SELESAI | W1 |
| E-02 | Salah | `terms/model.py:543-545`; `terms/apply.py:312`; `terms/verify.py:86-91` | Istilah di `footnotes.xml` tidak di-apply dan tidak diverifikasi; tidak italic | repro E-02: footnote tetap `{{?deep learning?}}`, 0 violation | high | SELESAI | W1 |
| E-03 | Salah | `markdown/fences.py:14,88-103`; `terms/model.py:272`; `stages/validate.py:99`; `stages/front_matter.py:115` | Inline code multi-baris membocorkan marker; validate melihat tabel di code span; raw sectPr masuk `<pre>` | repro E-03: `collect("Teks \`kode\n{{?x?}}\`")` → `('x',)` | high | SELESAI | W1 |
| E-04 | Salah | `markdown/blocks.py:194-203,229` | Lanjutan footnote setelah baris kosong diparse sebagai code block; fenced code dalam footnote bocor | repro E-04: `[('code','Lanjutan.',3)]` | med | SETELAH 3D | W5 |
| E-05 | Salah | `stages/validate.py:82-253` | Tabel header-only dengan caption bawah selalu ditolak karena `_table_end` mengembalikan `None`; Pandoc memparsenya Table + Caption. Kini tabel tanpa baris data berakhir setelah delimiter, satu tabel mengklaim paling banyak satu caption (atas dulu, lalu bawah), tabel ber-marker tidak mengklaim caption, dan caption boleh mengandung karakter pipa selama posisinya paragraf caption | test `test_header_only_table_with_caption_below_accepted`, `test_two_tables_with_caption_above_accepted`, `test_marker_table_does_not_claim_caption_below`, `test_three_tables_with_mixed_captions_accepted`, `test_caption_above_with_pipe_accepted`, `test_caption_below_with_pipe_after_blank_accepted`, `test_attached_colon_pipe_line_is_data_not_caption`, `test_header_only_table_with_caption_below_with_pipe_accepted`, `test_two_header_only_tables_do_not_share_one_caption`, `test_caption_text_in_table_cell_is_not_a_table_caption` | high | SELESAI | W1 |
| E-06 | Salah | `terms/model.py:198-233`; `docs/dev/docx/terms.md` | Marker bersarang diterima dan berubah bentuk: `{{?a {{?b?}} c?}}` → review `a {{?b` | repro E-06 | med | SETELAH 3D | W5 |
| F01 | Salah | `pipeline.py:852-858`; `adeu/manifest.py:519-545` | DOCX disimpan sebelum manifest; kegagalan tulis manifest meninggalkan DOCX final | repro F01: `ManifestError`, `out/Tugas.docx` ada | high | PERBAIKI SEKARANG | W1 |
| F02 | Salah | `pipeline.py:685-690,608-649` | Validasi memakai himpunan nama; urutan eksekusi mengikuti argumen konstruktor, bukan `CANONICAL_ORDER` | repro F02: `stages[0]=lists`, `validate` tidak pertama | med | PERBAIKI SEKARANG | W1 |
| F03 | Salah | `pipeline.py:837-866`; `docs/dev/pipeline/overview.md:33-34` | Dokumen menjanjikan verifikasi manifest setelah save; tidak ada pemanggil `validate_manifest` | repro F03: manifes 10 vs DOCX 11, build exit 0 | med | SETELAH 3D | W5 |
| F05 | Salah | `stages/pandoc.py:180-202`; `metadata.py:35-58` | `title`/`author` tidak pernah masuk `docProps/core.xml`; properti berkas kosong | build nyata: `<dc:title></dc:title>` | low | SETELAH 3D | W5 |

### 2.2 Mati

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-04 | Mati | `package/styles.py:151,161,396,1019,1090,1092`; `stages/style_reference.py:33` | `read_style_ids`/`style_exists`/`STYLE_REFERENCE_PART` 0 call-site; `patch_style`/`build_style_patch`/`StylePatch` test-only | grep `src/` kosong; hanya `test_style_reference.py:603` | low | PERBAIKI SEKARANG | W1 |
| B-05 | Mati | `package/captions.py:991,1010`; `package/tables.py:232,636,646,652,730`; `stages/captions.py:54` | `iter_captions`, `set_caption`, `set_cell_margins`, `format_code_table`, `set_borders`, `normalize_table`, `CODE_BORDER_SPEC`, `TRANSPARENT_TABLE_MARKER` tanpa pemakai `src/` | grep 0 pemakai | low | PERBAIKI SEKARANG | W1 |
| C-08 | Mati | `package/fields.py:1620,1633,1690,1718`; `stages/equations.py:113,131,168,509` | `insert_seq`, `insert_pageref`, `field_has_result`, `is_bold_exempt`, `SETTINGS_PART`, `iter_fields`, `is_chapter_paragraph`, `iter_equation_paragraphs`, `EquationReport.as_dict` 0 call-site; `_spec_from_context` `del ctx` | grep `src/` kosong | low | PERBAIKI SEKARANG | W1 |
| C-09 | Mati | `package/fields.py:1042-1057` | Loop kedua `_remove_field` identik dan no-op setelah loop pertama menghapus run hasil | 16 baris no-op | low | PERBAIKI SEKARANG | W1 |
| D-05 | Mati | `config/format.py:1236-1254,1220-1225`; `config/structure.py:199-203,268` | Tanpa pembaca: `assets.logo`, `citation.locale`, `Format.id/name/description`, `Structure.id/data`, `FontFormat.monospace`, `lists.abbreviations` | `scan_fields.py` | med | DI 3C-3D | W3 |
| D-06 | Mati | `config/format.py:807-834` | `captions.figure.keep_next` diterima lalu dibuang; hanya tabel yang membaca `keep_next` | `repro_keepnext.py`: true→False | low | DI 3C-3D | W3 |
| D-07 | Mati | `config/format.py:1393-1409`; `package/tables.py:264-272` | `tables.style` divalidasi lalu hasil `_enum` dibuang; `Format` tidak punya field `tables`; konsumen memakai `format.data` | `hasattr(format,'tables')==False` | med | DI 3C-3D | W3 |
| D-08 | Mati | `package/names.py`; `package/layout.py:177-178` | 47/117 ekspor `names.py` tidak diimpor konsumen; 6 konstanta tanpa pemakai; 40 literal style tersebar di 10 berkas | `scan_names2.py` | med | PERBAIKI SEKARANG | W1 |
| E-12 | Mati | `terms/model.py:553,676,727,755`; `markdown/headings.py:128,135`; `stages/validate.py:265` | `iter_document_paragraphs`, `StyleResolver.effective`, `ReviewItem`, `list_review_items`, `heading_level`, `is_unnumbered`, `validate_markdown` 0 call-site | grep hanya definisi/`__all__` | med | PERBAIKI SEKARANG | W1 |
| E-13 | Mati | `terms/model.py:786`; `docs/dev/learn/04-docx-model.md:279` | `open_docx` 0 call-site dan 0 test, tetapi didokumentasikan sebagai loader publik | grep | low | SETELAH 3D | W5 |
| F06 | Mati | `pipeline.py:322,324,531-532,102` | 16/16 stage menghitung `metrics=`; tidak ada pembaca; `StageResult.artifacts`, `StageContext.repo_root/package_root`, `StageSpec.module` tidak dibaca | grep `.metrics` kosong | low | PERBAIKI SEKARANG | W1 |
| F07 | Mati | `assets.py:24-40,43-84,168-190` | `Assets.images` tidak dibaca produksi; `ImageReference.alt/destination/line` hanya ditulis; `images_dir*` dan `glossary_is_override` test-only | grep | low | PERBAIKI SEKARANG | W1 |
| F08 | Mati | `pipeline.py:425,495,511,515`; `paths.py:24`; `adeu/paragraph_ids.py:407-425` | Test-only: `Workspace.intermediate`, `ArtifactStore.require`, `BuildReport.changed/add_warning`, `paths.package_root`, `adeu.run_docx` | grep | low | PERBAIKI SEKARANG | W1 |
| T-01 | Mati | `test-audit.md:39-42,84-108`; `package/layout.py:465,483` | 49 simbol 0 referensi di `src/`, 15 di antaranya test-only, 34 tanpa referensi sama sekali; ekstra DOCX `read_part`/`write_part`; 32 test menyentuh simbol test-only | inventaris AST test-audit | low | DI 3C-3D | W3 |

### 2.3 Usang

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-05 | Usang | `format.yaml:195`; `package/styles.py:1022`; ADR 0019:81-83 | Base reference masih menyimpan 19 style/74 properti lama; `format.yaml` masih pemilik 22 style + 10 properti halaman; rujukan `tools/build_style.py` dan `structure.cover` basi | derived vs base: 19 style berubah | med | DI 3C-3D | W3 |
| B-06 | Usang | `package/captions.py:94-103`; `stages/captions.py:54` | `FIGURE_CAPTION_SPEC`/`TABLE_CAPTION_SPEC` tinggal sebagai default in-code; `TRANSPARENT_TABLE_MARKER` alias lama tanpa pemakai `src/` | grep; commit `05f4f33` | low | DI 3C-3D | W3 |
| C-10 | Usang | `package/fields.py:1525-1557,1633`; `stages/lists.py:777-787` | Jalur native-list + PAGEREF diganti TC + `TOC \f`; `insert_pageref`/`insert_seq` test-only; cabang `insert_toc(caption=)` tidak dipanggil produksi | commit `196b098`→`05f4f33` | med | PERBAIKI SEKARANG | W1 |
| C-11 | Usang | `docs/dev/docx/fields.md:37`; `docs/dev/docx/captions.md:23`; `docs/dev/README.md:110`; `docs/README.md:100` | Empat dokumen menautkan `docs/decisions/0007-seq-hybrid.md` yang tidak ada; ADR 0007 sebenarnya slot-span | berkas tidak ditemukan | low | PERBAIKI SEKARANG | W1 |
| D-02 | Usang | `stages/style_reference.py:42-52,579-580,611`; `docs/dev/formats.md:62` | `abstract.*` dibekukan dan hanya diverifikasi; docs menjanjikan blok abstract "mengatur" abstrak | mengubah `abstract.size` → `STYLE-CONTRACT` | med | TERIMA+DOKUMENTASI | W3 |
| D-09 | Usang | `format.yaml:192-195`; `config/format.py:1177-1270`; `assets.py:94-101` | Key/komentar peninggalan: `structure.cover`, jadwal hapus `assets.logo`/`citation.csl`, basis path bibliography | `CFG-UNKNOWN-KEY` | low | DI 3C-3D | W3 |
| E-11 | Usang | `markdown/headings.py:256-289`; `markdown/__init__.py:24` | `balance_title`/`_best_partition`/`_has_orphan` kehilangan pemanggil di `15e61a1`; hanya definisi, ekspor, dan test | grep `src/` | med | PERBAIKI SEKARANG | W1 |
| F09 | Usang | `document.py:45-69`; `metadata.py:35-58` | 16/21 kunci front matter tidak punya pembaca produksi; `title`/`author` hanya divalidasi | peta kunci | med | DI 3C-3D | W3 |
| F10 | Usang | `adeu/cli.py:23-37`; `adeu/paragraph_ids.py:3` | `register_reconcile` tidak dipanggil CLI; docstring menunjuk `tools/add_paragraph_ids.py` yang sudah dihapus ADR 0011 | grep | low | PERBAIKI SEKARANG | W1 |
| F11 | Usang | `stages/pandoc.py:123` | `DOCGEN_PANDOC`/`LAPORAN_PANDOC` masih dibaca; nama produk lama ditahan ADR 0011 §7 | ADR 0011 §7 | low | TERIMA+DOKUMENTASI | DOC |
| T-02 | Usang | `test-audit.md:114`; `docs/dev/testing.md:55-56` | Metadata golden basi: dokumen menyebut 88.020 byte/`f0d96979`, berkas aktual 142.051 byte/`7e5bd083` | hash fixture | low | DI 3C-3D | W3 |

### 2.4 Dobel

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-06 + B-07 + D-10 + F13 | Dobel | `format.yaml:15-19,57,120,126-139,151,181-188`; `reference.docx word/styles.xml:19-30,219-233,234,454-478,509-544,585-604,693-775`; `package/captions.py:94-103`; `package/tables.py:279`; `package/paragraphs.py:53-55`; `stages/style_reference.py:212-252,422-439` | Satu nilai, banyak pemilik (16 nilai): margin, Heading1, ImageCaption, TableCaption, Bibliography, body TNR, label/alignment/separator/font caption, table style, SourceCode, cover spacing, TocHeading | inventaris A-06/B-07/D-10/F13; repro A-01 | med | DI 3C-3D | W3 |
| C-12 | Dobel | `package/fields.py:1565,1571`; `stages/lists.py:772,789` | `w:id` SDT dihitung `insert_toc` (hash), lalu ditimpa `ListsStage` (`next_id+index`); hash tidak pernah dipakai daftar | dua penulis nilai | med | DI 3C-3D | W3 |
| C-13 | Dobel | `stages/toc.py:207-258,276-314`; `stages/lists.py:537-554,627-722,795,862`; `stages/equations.py:69` vs `stages/blank_lines.py:89` | Geometri tab punya dua pembaca, verifikasi tab/leader duplikat, cek gallery inline, cleanup dua kali, `EQUATION_NUMBER_RE` dua salinan | grep duplikat | med | DI 3C-3D | W3 |
| E-08 | Dobel | `markdown/fences.py:63-85`; `terms/model.py:61,144-156` | Dua parser marker: `find_marker_spans` code-aware vs regex `_MARKER_SPAN_RE`; `{{??}}` dilindungi regex tetapi ditolak parser resmi | `protected_spans` vs `iter_markers` | med | DI 3C-3D | W3 |
| E-09 | Dobel | `markdown/fences.py:63-137`; `markdown/blocks.py:168-319`; `stages/validate.py:106-187` | Aturan fence/kode/tabel punya empat pemilik; E-03/E-04/E-05 adalah divergensinya | repro E-03..E-05 | med | DI 3C-3D | W3 |
| E-10 | Dobel | `terms/glossary.py:115-142`; `terms/format_terms.py:85-110` | Dua loader glosarium menduplikasi validasi entri kosong, duplikat casefold, dan kode error | grep | low | DI 3C-3D | W3 |
| F04 | Dobel | `assets.py:94-101`; `stages/pandoc.py:322-325`; `format.yaml:193` | Basis path bibliography punya tiga pernyataan: relatif format, relatif dokumen, dan dua percobaan Pandoc | repro F04: `CFG-ASSET-MISSING` | med | DI 3C-3D | W3 |
| F12 | Dobel | `pipeline.py:54-90,109-206`; `stages/pandoc.py:645-649` | Urutan dan metadata stage punya empat sumber: enum, `CANONICAL_ORDER`, `_RAW_STAGE_SPECS`, atribut kelas; `requires` dihitung dua kali | 5 nilai × 16 stage | med | DI 3C-3D | W3 |
| F14 | Dobel | `document.py:45-69`; `metadata.py:311-390` | Daftar kunci front matter dipertahankan manual di dua modul; tidak ada test kesetaraan himpunan | dua edit per field | low | DI 3C-3D | W3 |

### 2.5 Timpa

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-07 | Timpa | `package/styles.py:932-955`; `stages/style_reference.py:422-439,135` | `apply_page_layout` menulis 10 properti `pgSz`/`pgMar`; `_cover_spec` menghapus 5 spacing (567/170/454/227/170→0) dan 2 bold; `_body_spec` menulis `firstLine` ke `Normal` | repro A-01; cover base berubah 0 | med | PERBAIKI SEKARANG | W1 |
| B-08 | Timpa | `package/captions.py:517-538,541-579,582-604`; `package/tables.py:399-411,414-432,454-463,466-470,587-613,695-727` | Caption/gambar/tabel menulis `rFonts`, `b/i`, `color`, `sz`, `spacing`, `jc`, `ind`, `tblBorders`, `tcMar` langsung; direct formatting mengalahkan style | 9 lokasi tulis | med | DI 3C-3D | W3 |
| C-14 | Timpa | `stages/equations.py:185-228,286-305` | Setiap paragraf persamaan menulis `w:tabs`, `w:spacing`, `w:ind`, `w:jc`; reference tidak punya style persamaan | grep `pStyle` persamaan kosong | low | DI 3C-3D | W3 |
| C-15 | Timpa | `package/fields.py:1281-1296,1304-1306,1392-1402,1613-1614` | `pageBreakBefore` ditulis pada heading `TOCHeading`; `w:sdtPr/w:rPr` memaksa bold 0; gap memakai rPr langsung | inspeksi XML | low | TERIMA+DOKUMENTASI | DOC |
| D-11 + F15 | Timpa | `package/paragraphs.py:185-207`; `stages/page_numbers.py:86-97`; `stages/blank_lines.py:545` | Paragraf kosong dan footer menulis `w:spacing`/`w:rFonts`/`w:sz`/`w:jc`/`w:ind` langsung dengan konstanta TNR 24/360, bukan style `Normal` | repro D R6: body Arial/11 → paragraf kosong TNR/24 | med | PERBAIKI SEKARANG | W1 |
| E-07 | Timpa | `terms/apply.py:151-177` | Run hasil apply menulis `rStyle IstilahAsing` plus `w:i` dan `w:lang en-US`; style yang sama sudah memuat keduanya | inspeksi run XML | med | PERBAIKI SEKARANG | W1 |
| F16 | Timpa | `stages/pandoc.py:524-554` | `docProps/custom.xml` properti `csl`/`bibliography` ditulis Pandoc lalu ditimpa stage (path absolut → basename) | output `csl=citation.csl` | low | SETELAH 3D | W5 |

### 2.6 Berlapis

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-08 + D-12 + F19 | Berlapis | `stages/style_reference.py:506-511,529-615,576-579,658-681`; ADR 0019 | Base→derived→Pandoc: 26 spec, 4 baked dibuang, 22 ditulis, 19 style berubah, 74 properti; verifikasi membangun ulang 26 spec yang sama; derived reference diregenerasi tiap build | 22/28 verifikasi memeriksa tulisan build sendiri; hapus stage → output harus identik (3d) | high | DI 3C-3D | W3 |
| B-09 | Berlapis | `package/captions.py:374-389` vs `stages/captions.py:136-174`; `package/tables.py:503-513` vs `package/captions.py:473-493`; `stages/captions.py:354-355`; `stages/code.py:137` | Dua builder spec (package lossy), dua detector caption, ekstraktor ganda, tabel kode diformat dua stage, Markdown diparse 4× | builder package: `alignment=left`, `keep_next=False`; stage: `center`, `True` | med | PERBAIKI SEKARANG | W1 |
| C-16 | Berlapis | `stages/toc.py:425-434`; `stages/lists.py:749,777,795,862` | Satu artefak TOC ditulis dua stage; keduanya memverifikasi tab dan membersihkan break; `lists` cleanup dua kali | grep `insert_toc` | med | DI 3C-3D | W3 |
| C-17 | Berlapis | `stages/lists.py:754-793` | Posisi daftar diturunkan dari marker Markdown dan urutan kanonik struktur; menghapus satu marker membalik urutan | repro C-01 (uji kausal) | high | PERBAIKI SEKARANG | W1 |
| E-14 | Berlapis | `markdown/blocks.py:176`; `markdown/fences.py:127`; `stages/plantuml.py:266`; `stages/validate.py:99-187` | Tiga instance MarkdownIt mem-parse sumber yang sama plus scanner tabel validate; satu build mem-parse Markdown berkali-kali | E-03 adalah uji kausal | med | PERBAIKI SEKARANG | W1 |
| F17 | Berlapis | `pipeline.py:853-858`; `stages/pandoc.py:740-767`; `stages/plantuml.py:1304-1319`; `stages/front_matter.py:233-243`; `stages/style_reference.py:679-691`; `stages/terms.py:209-230` | Dua kanal artefak untuk path yang sama: `ctx.artifacts.put` dan `StageResult.artifacts`; kanal kedua tanpa konsumen produksi | grep `StageResult.artifacts` | low | PERBAIKI SEKARANG | W1 |
| F18 | Berlapis | `stages/plantuml.py:1298-1302`; `stages/front_matter.py:165-181` | `plantuml.md` selalu ditulis, termasuk 0 blok (salinan penuh body); front matter menulis salinan kedua | dua salinan Markdown per build | low | DI 3C-3D | W3 |

### 2.7 Kusut

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-09 | Kusut | `package/styles.py:191-269,396-405,754-817,820-887,890-899`; `stages/style_reference.py:529-615` | `verify_toc_heading_style` 16 cabang; `build_reference_docx` 87 baris/84 efektif; `_verify_updates` depth 5; `verify_style_contract` 11 cabang; `apply_page_layout`/`patch_style` 7 parameter | AST lane A | med | SETELAH 3D | W5 |
| B-10 | Kusut | `stages/captions.py:326`; `package/captions.py:703` | `apply_captions` 21 statement/7 cabang/10 parameter; `_is_empty_layout_paragraph` 11 cabang | AST + `ruff C901` | low | SETELAH 3D | W5 |
| C-18 | Kusut | `package/fields.py:1447-1617` | `insert_toc` 171 baris/103 statement/36 cabang/11 parameter; `_remove_field` 49/22; `_parse_complex_fields_tolerant` 45/15/depth 5 | AST lane C | high | PERBAIKI SEKARANG | W1 |
| C-19 | Kusut | `stages/lists.py:1-895`; `stages/equations.py:313-382` | Satu modul mencampur rewrite caption, anchor, verifikasi style, ID SDT, dan field (895 baris/25 fungsi); `verify_list_entry_style` 90 efektif; `_insert_list_fields` 37/6; `_apply_numbers` 37/5 | AST lane C | med | SETELAH 3D | W5 |
| D-13 | Kusut | `config/format.py:424-515,518-623,749-861,907-1027,1273-1471`; `config/common.py:187,237` | `load_format` 199/187/31/11; `_parse_captions` 107, `_parse_code` 119, `_parse_toc_heading` 104, `_parse_heading_style` 90 efektif; `_dimension`/`_number` 6 parameter | AST lane D | med | SETELAH 3D | W5 |
| E-15 | Kusut | `markdown/blocks.py:168` | `parse_markdown_blocks` 152/140/102 statement/43 cabang/depth 7 | AST lane E | med | SETELAH 3D | W5 |
| E-16 | Kusut | `terms/model.py:367`; `terms/verify.py:72`; `terms/apply.py:286`; `stages/terms.py:117` | `build_paragraph_model` 116 efektif (`walk` 69/28/depth 7); `verify_terms` 99/28; `apply_terms` 98/28/6; `TermsStage.run` 104/11 | AST lane E | med | SETELAH 3D | W5 |
| F20 | Kusut | `document.py:313-447`; `stages/page_numbers.py:367-474`; `stages/pandoc.py:651-779`; `stages/plantuml.py:1031-1234` | `_validate_body` 128 efektif; `page_numbers.run` 100; `pandoc.run` 115; `_render_plantuml` 94/16; `render_blocks` 87/14 | AST lane F | med | SETELAH 3D | W5 |
| F21 | Kusut | `pipeline.py:783-884` | `pipeline.py` 885 LOC; `run` 42 statement/87 efektif/11 cabang/depth 4; modul memuat registry, workspace, artefak, report, eksekusi, hook | AST lane F | med | SETELAH 3D | W5 |

### 2.8 Lambat

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-10 | Lambat | `package/styles.py:590,646` | `apply_style_specs` kuadratik: `_find_style` linear per spec; 100/200/400 style = 45,7/207,5/968,4 ms, eksponen 2,2; beban nyata 26 spec = 31 ms | `bench_lane_a.py` | low | SETELAH 3D | W5 |
| C-20 | Lambat | `stages/toc.py:110-226`; `stages/lists.py:586-604` | `_find_paragraph`/pindai body per blok O(B×N); kini `_MarkerAnchorIndex` dibangun sekali dan dipakai `toc` serta `lists` | bench 200 pasangan: lists 4 marker 4,15→0,05 s (eksponen 1,99→1,04), toc `daftar-isi` 1,10→0,03 s (2,02→1,06); 400 pasangan lists 15,76→0,10 s, toc 3,76→0,07 s | high | SELESAI | W1 |
| C-21 | Lambat | `stages/toc.py:130-178`; `stages/lists.py:583-599` | `marker_target` mem-parse `document.md` per marker; `_paragraph_key` menormalkan teks berulang; 35% profil | cProfile 1.000 caption | low | SETELAH 3D | W5 |
| D-14 | Lambat | `config/common.py:41-43,68-71` | Compose lalu load mem-parse YAML yang sama dua kali; 250/500/1000 bab = 301/596/1.264 ms, eksponen 1,04 | `bench_scale2.py` | low | SETELAH 3D | W5 |
| E-17 | Lambat | `terms/model.py:210-211` | `collect_markdown_terms` 500/1000/2000/4000 marker = 0,081/0,205/0,607/2,604 s; eksponen 1,40/1,66; 2,0 juta call `inside_valid` | `bench2.py` | med | SETELAH 3D | W5 |
| F22 | Lambat | `stages/plantuml.py:530-567` | Cache fallback PlantUML kuadratik: 100/200/400 lookup = 8,86/30,59/122,55 s; eksponen 1,79/2,00 | lane-F bukti F22 | high | PERBAIKI SEKARANG | W1 |
| T-06 | Lambat | `test-audit.md:208-227` | 9 test >2 detik = 33,62 s (16,2% suite); tiga build acceptance 6,62/3,24/2,27 s | `pytest --durations` | low | SETELAH 3D | W5 |

### 2.9 Lemah

| ID | Rubrik | file:baris | Temuan | Bukti | Sev | Keputusan | Wave |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-11 | Lemah | `tests/docx/test_style_reference.py:359-385,566-589,592-625` | Tiga mutasi manual lolos: cover `before/after=999`+bold, warna patch `BADC0D`, semua nilai rPr `999` | mutation manual lane A | med | DI 3C-3D | W3 |
| B-11 | Lemah | `tests/docx/test_tables.py`; `tests/docx/test_stages_captions.py:85-115,773,835` | 3/3 mutasi tampilan lolos 116 test: fallback header `[]`, warna caption `FF0000`, margin kiri tabel 0 | mutation shadow lane B | high | PERBAIKI SEKARANG | W1 |
| C-22 | Lemah | `tests/docx/test_toc_scope.py`; `tests/docx/test_lists.py:1418,1538` | Mayoritas test menguji cabang `insert_toc(caption)` non-produksi; tidak ada test `tables+figures` dengan satu marker hilang; C-01 lolos | 18 kemunculan `caption=` | high | PERBAIKI SEKARANG | W1 |
| C-23 | Lemah | `tests/docx/test_lists.py:1608-1631` | Test daftar persamaan menyisipkan TC sendiri, bukan lewat `EquationsStage`; kontrak lintas stage tidak diuji | inspeksi test | med | DI 3C-3D | W3 |
| C-24 | Lemah | `tests/docx/test_lists.py:578`; `tests/docx/test_equations.py:162`; `tests/docx/test_toc.py:454,770` | Idempotensi hanya pada input tidak berubah; tidak ada edit heading lalu run ulang; modul test duplikat | inspeksi test | low | DI 3C-3D | W3 |
| D-15 | Lemah | `tests/docx/test_docx_config.py:644-650` | Test `tables.style` menulis nilai yang sudah ada lalu meng-assert input; tidak ada test D-01/D-03/D-04/D-06/D-07 | test boleh berhenti memvalidasi dan tetap lulus | med | DI 3C-3D | W3 |
| E-18 | Lemah | `tests/docx/test_stages_terms.py:819,839` | Mutasi `collect_markdown_terms = lambda body: ()` lolos 2 test code-marker | mutation temp lane E | med | SETELAH 3D | W5 |
| E-19 | Lemah | `tests/docx/test_stages_terms.py:255,628`; `tests/docx/test_validate_captions.py:43`; `tests/docx/test_markdown_blocks.py:36` | Tidak ada test untuk `{{`/`}}`, atau marker di tabel/heading/footnote; tabel header-only kini punya test regresi E-05 | suite lane E | med | PERBAIKI SEKARANG | W1 |
| F23 | Lemah | `tests/docx/test_pipeline.py:39-55,96-101`; `tests/docx/test_pipeline_edges.py:277-296` | Test urutan stage tautologis (`requires` dibuat sebagai prefix); tidak pernah membalik daftar kelas; F02 lolos | inspeksi test | med | DI 3C-3D | W3 |
| F24 | Lemah | `tests/docx/test_pipeline_edges.py:573-589`; `tests/docx/test_pipeline.py` | Tidak ada test kegagalan tulis manifest setelah save atau verifikasi pasca-save; F01/F03 lolos | suite lane F | high | PERBAIKI SEKARANG | W1 |
| F25 | Lemah | `tests/docx/test_pipeline_edges.py:332-337,494-515`; `tests/docx/test_pipeline.py:104-111` | Test menghitung cakupan jalur non-produksi (`intermediate`, `require`, `changed`, `add_warning`, `StageSpec.module`, dry-run) | inspeksi test | low | DI 3C-3D | W3 |
| T-03 | Lemah | `test-audit.md:152-159,251-256` | DU-01..DU-10: 5 pasangan duplikat terkonfirmasi; DOCX: DU-02 urutan pipeline, DU-06 metadata stage, DU-07 non-target bytes | audit test §5 | low | DI 3C-3D | W3 |
| T-04 | Lemah | `test-audit.md:187-189` | 126 test hanya assertion boolean/None; WK-05 tidak hermetis (`PATH`); WK-06 memindai repo 3,51/2,08 s | audit test §6 | med | SETELAH 3D | W5 |
| T-05 | Lemah | `test-audit.md:47-49,191-193,307-308` | Mutation score DOCX kritis belum diukur; skor repo 60,0%/66,3% hanya dari 3 modul deck | audit test §6 dan §12 | med | DI 3C-3D | W3 |

## 3. Top 10 perbaikan sekarang

Dipilih dari 37 baris `PERBAIKI SEKARANG` saat audit, diurutkan menurut risiko pengguna. C-20, E-01/E-02/E-03, B-01/B-02, dan E-05 sudah `SELESAI` sehingga tersisa 30 baris `PERBAIKI SEKARANG`; B-03 (med) juga selesai dari wave `SETELAH 3D` dan tidak mengurangi jumlah tersebut. Perkiraan LOC adalah perubahan produksi plus test fokus, bukan total diff.

1. **F01 — save DOCX sebelum manifest (high).** Dampak: kegagalan tulis manifest meninggalkan DOCX final yang tampak sukses, melanggar invarian `atomic`. Bukti: `.laporan` sebagai berkas → `ManifestError(MANIFEST-WRITE)`, `out/Tugas.docx` tetap ada. File: `pipeline.py:852-858`, `adeu/manifest.py:519-545`. LOC: ~10.
2. **E-01/E-02/E-03 — marker istilah bocor di tabel, footnote, dan inline code (high).** Dampak: teks `{{?…?}}` tampil di dokumen, review tidak melihatnya, istilah glosarium tidak italic; satu build bisa gagal karena validate melihat tabel di code span. Bukti: `build_cell.py`, `build_footnote.py`, `collect_markdown_terms` → `('x',)`; raw sectPr di `<pre>`. File: `terms/apply.py:312-323`, `terms/model.py:272,543-545`, `markdown/fences.py:14,88-103`, `stages/front_matter.py:115`. LOC: ~40. Status: `SELESAI` di branch `fix/terms-scope`.
3. **B-01/B-02 — caption rusak saat config berubah dan validasi merambah front matter (high).** Dampak: `Tabel:1.1 1.1 Data` dan `Grafik 1.1 Tabel 1.1 Data`; tabel resmi di lembar pengesahan menggagalkan build. Bukti: repro B-01/B-02, `CAPTION-MISSING`. File: `package/captions.py:392-398,418-449`, `stages/captions.py:188-233`. LOC: ~35. **Status 2026-11-17:** B-01, B-02, dan B-03 selesai di `fix/caption-prefix`; satu parser prefix menjadi sumber aturan label/nomor/tanda baca, tanda baca tanpa spasi (`Tabel 1.1:Data`, `Table 1.1:Data`) mengikuti aturan yang sama, fail-loud berlaku di seluruh body termasuk tanpa Heading 1, tabel/gambar front matter dilewati, dan gambar sel tabel tidak diberi caption. Tabel body tanpa caption tetap gagal. Test: `test_caption_prefix_truth_table`, `test_caption_prefix_sources_are_literal`, `test_front_matter_table_without_caption_is_not_validated`, `test_image_inside_table_is_not_captioned`.
4. **D-01 — `font.body.color`/`first_line_indent` didokumentasikan tetapi gagal build (high).** Dampak: input yang didukung menghasilkan `STYLE-CONTRACT` pada `AbstractBody`; pengguna tidak bisa memakai warna/indent body. Bukti: `111111`→`000000`, indent `1cm`→`567` vs `709`. File: `stages/style_reference.py:361-389,42-52,579-580,611`, `config/format.py:361-391`. LOC: ~15.
5. **C-01/C-17/C-20 — urutan daftar salah dan pencarian kuadratik (high).** Dampak: `tables+figures` dengan satu marker menghasilkan GAMBAR lalu TABEL; anchor `None` melewati daftar ber-anchor; 200 blok = 1,94 s. Bukti: repro C-01, `bench_lane_c.py` eksponen 1,87. File: `stages/lists.py:754-793`, `stages/toc.py:108-178`. LOC: ~50. **Status 2026-11-17:** C-20 selesai di `fix/list-order` untuk `toc`+`lists`; bench 200 pasangan lists 4 marker 4,15 s → 0,05 s (eksponen 1,04), toc 1,10 s → 0,03 s (1,06). Baris C-01/C-17 tidak diubah oleh pembaruan C-20 ini.
6. **E-05 — tabel header-only dengan caption bawah ditolak (high).** Dampak: input yang diparse Pandoc sebagai Table + Caption selalu gagal `validate`. Bukti: `check_text` → 1 issue. File: `stages/validate.py:82-253`. LOC: ~10. **Status 2026-11-17:** SELESAI di `fix/e05-header-only-table`; `_table_end` mengenali tabel tanpa baris data, satu tabel mengklaim paling banyak satu caption (atas dulu, lalu bawah), marker tidak mengklaim caption, dan caption boleh mengandung karakter pipa selama posisinya paragraf caption. Test: `test_header_only_table_with_caption_below_accepted`, `test_two_tables_with_caption_above_accepted`, `test_marker_table_does_not_claim_caption_below`, `test_three_tables_with_mixed_captions_accepted`, `test_caption_above_with_pipe_accepted`, `test_caption_below_with_pipe_after_blank_accepted`, `test_attached_colon_pipe_line_is_data_not_caption`, `test_header_only_table_with_caption_below_with_pipe_accepted`.
7. **F22 — cache fallback PlantUML kuadratik (high).** Dampak: 400 diagram = 122,55 s; build lambat superlinear. Bukti: 100/200/400 = 8,86/30,59/122,55 s, eksponen 1,79/2,00. File: `stages/plantuml.py:530-567`. LOC: ~25.
8. **C-18 — `insert_toc` 36 cabang/11 parameter (high).** Dampak: setiap perbaikan C-01/C-17/C-20 harus mengubah fungsi yang tidak aman diubah; risiko regresi tinggi. Bukti: AST 171 baris/103 statement/36 cabang. File: `package/fields.py:1447-1617`. LOC: ~60.
9. **F02 — urutan stage terbalik diterima (medium, kontrak pipeline).** Dampak: `Pipeline(stages=reversed(default_stages()))` menjalankan `lists` sebelum `validate`, output salah tanpa error. Bukti: `stages[0]=lists`; F23 tautologis. File: `pipeline.py:685-690,608-649`. LOC: ~10. Catatan: lane F memberi `SETELAH`; register menaikkan ke `W1` karena ini kontrak pipeline dan biayanya kecil.
10. **B-11/C-22/E-19/F24 — test tidak bisa gagal saat perilaku rusak (high).** Dampak: 3/3 mutasi tampilan, 18 test cabang mati, 206 test lane E, dan suite pipeline semuanya lulus meski F01/F03/B-01/E-01/E-02 rusak. Bukti: mutation shadow lane B, inspeksi `test_toc_scope.py`, suite lane E, `test_pipeline_edges.py:573-589`. File: `tests/docx/test_tables.py`, `tests/docx/test_stages_captions.py`, `tests/docx/test_toc_scope.py`, `tests/docx/test_stages_terms.py`, `tests/docx/test_pipeline_edges.py`. LOC: ~80. Catatan: E-05 kini punya test regresi di `tests/docx/test_validate_captions.py`.

## 4. Prasyarat 3c

Sebelas nilai harus punya pemilik tunggal sebelum `format.yaml` dihapus. "Pemenang sekarang" adalah nilai yang benar-benar masuk derived reference atau output build saat ini. Angka twip mengikuti OOXML.

| Nilai | Nilai reference | Nilai config | Pemenang sekarang | Tindakan |
| --- | --- | --- | --- | --- |
| Margin halaman | top 1134, right 1417, bottom 1701, left 1417 (`word/document.xml:330`) = 2/2,5/3/2,5 cm | 4/3/4/3 cm = 2268/1701/1701/2268 (`format.yaml:16-19`) | Config; edit reference dibuang | Pemilik memilih; tulis ke reference dan hentikan `apply_page_layout` menulis `pgMar` |
| Heading1 | sz 28 = 14 pt (`word/styles.xml:234-252`) | 12 pt = sz 24 (`format.yaml:57`) | Config; derived sz 24 | Pilih 14 atau 12; freeze `Heading1`, hapus `headings.heading1.font_size` |
| ImageCaption | sz 24 = 12 pt, italic on, before 120/after 240 (`word/styles.xml:526-544`) | 10 pt, italic false, spasi 0/0, line 1,0 (`format.yaml:126-133`) | Config; derived sz 20, italic off | Pilih 12/italic atau 10/non-italic; freeze style caption, hapus `captions.figure.*` |
| TableCaption | sz 24 = 12 pt, italic on, keepNext, before 240/after 120 (`word/styles.xml:509-525`) | 10 pt, italic false, keepNext true, alignment left (`format.yaml:138-147`) | Config; derived sz 20, italic off | Sama dengan ImageCaption; satu keputusan untuk kedua caption |
| TocHeading | sz 24 = 12 pt, bold, center, line 360, firstLine 0, `numPr numId=0`, `outlineLvl 9` (`word/styles.xml:585-604`) | 12 pt, bold, center, line 1,5, firstLine 0; tanpa `numPr`/`outlineLvl` (`format.yaml:105-117`) | Campuran: config menulis properti utama, reference menyimpan `numPr`/`outlineLvl` | Freeze `TOCHeading` utuh di reference; hapus penulisan dari `_toc_heading_spec` |
| Tabel | Style `Table`: border single 4 (0,5 pt) warna 8C8C8C, cell margin 80/120, firstRow bold (`word/styles.xml:454-478`) | `tables.style: grid` (`format.yaml:120`); `GRID_TABLE_SPEC` border hitam 4, margin 108/0 (`package/tables.py:240-260`) | Kode direct formatting, bukan style `Table` | Pindahkan border/margin/header ke style `Table`; hentikan `w:tblBorders`/`w:tcMar` per tabel; beri field bertipe untuk `tables.style` |
| Cover spacing | CoverTitle 567, CoverSubtitle 170, CoverCourse 454, CoverLecturer 227, CoverName 170; bold pada CoverSubtitle/CoverInstitution (`word/styles.xml:693-775`) | Tidak ada di config; `_cover_spec` menulis 0/0 dan bold hanya CoverTitle (`stages/style_reference.py:422-439`) | Kode; derived menghapus 5 spacing dan 2 bold | Freeze cover styles di reference; hapus `_cover_spec`; pemilik mengonfirmasi spacing |
| Normal dan body indent | `Normal` tanpa `ind`; `BodyText`/`FirstParagraph` firstLine 709 (`word/styles.xml:19-54`) | body first_line_indent 1,25 cm = 709 (`format.yaml:27-33`) | Config menulis `firstLine` ke `Normal`, sehingga `Title`/`FootnoteText`/`Caption` ikut mewarisi | Putuskan apakah `Normal` ber-indent; pindahkan `firstLine` ke `BodyText`; freeze `Normal` |
| Bibliography | left 709, hanging 709, after 120 (`word/styles.xml:219-233`) | 1,27 cm = 720/720, after 0 (`format.yaml:181-188`) | Config; derived 720/720 | Pilih 709 atau 720; freeze `Bibliography`, hapus `bibliography_style.*` |
| Identitas caption | Style hanya mengatur alignment/spacing; tidak ada label/separator | `figures.caption_alignment: center` (`format.yaml:151`); tabel left; label `Gambar`/`Tabel` dan separator `" "` hanya default kode (`package/captions.py:94-103`); `tables.py:513` hardcoded `"tabel"` | Tiga pemilik: config alignment, kode label/separator, hardcode `"tabel"` | Tetapkan satu pemilik untuk label/separator/alignment; hapus hardcode `"tabel"`; visual caption tetap di reference |
| Numbering bab | `numbering.xml` hanya 1 abstractNum/1 num bullet; tidak ada BAB Romawi | `structures/thesis/structure.yaml:26-28` `BAB_ROMAN`; `package/native_numbering.py:66-86,305` membangun dan menulis level | Structure/native code; reference belum memiliki numbering heading | Sesuai ADR 0019, pindahkan numbering ke reference per format × struktur atau catat pengecualian structure sebagai keputusan pemilik |

## 5. Yang ditunda

| Kategori | ID | Alasan ditunda | Wave |
| --- | --- | --- | --- |
| Dead/test-only/legacy | A-05, B-06, D-05, D-06, D-07, D-09, E-13, F09, T-01, T-02 | File akan dihapus/diubah di 3c/3d, butuh adapter test, atau menunggu triase pemilik. Menghapus sekarang mengganggu pemindahan nilai. | W3/W5 |
| Complexity | A-09, B-10, C-19, D-13, E-15, E-16, F20, F21 | Tidak menghalangi bug high; refactor sebelum 3c berisiko. C-18 naik ke top 10 karena menghalangi C-01/C-17/C-20. | W5 |
| Inefficiency non-high | A-10, C-21, D-14, E-17, T-06 | Eksponen di bawah 1,2 atau beban nyata kecil (A-10 = 31 ms untuk 26 spec); catat di baseline dan profil. | W5 |
| Test lemah non-high | A-11, C-23, C-24, D-15, E-18, F23, F25, T-03, T-04, T-05 | Duplikat, basi, tautologi, atau biaya runtime; dibersihkan bersama audit test. T-05 (mutation score DOCX) tetap wajib diukur sebelum baseline 3c dikunci. | W3/W5 |

Yang tidak ditunda meski rubriknya sering ditunda: C-18 (Kusut high yang menghalangi perbaikan daftar), F22 (Lambat high; C-20 sudah selesai di `fix/list-order`), B-11/C-22/E-19/F24 (Lemah high yang menjaga bug high), serta A-07/D-11/F15/E-07 (Timpa di jalur output). A-07 tetap `PERBAIKI SEKARANG` walau mekanismenya menyatu dengan 3c; A-01 tetap `DI 3C-3D` karena nilainya pindah kepemilikan di 3c.

## 6. Keputusan yang masih terbuka

| # | Pertanyaan | Pemilik | Terkait |
| --- | --- | --- | --- |
| 1 | Margin mana yang benar: 4/3/4/3 cm (config) atau 2/2,5/3/2,5 cm (reference)? | DOCX owner | A-01, A-06, D-10 |
| 2 | Heading1 12 pt atau 14 pt; caption 10 pt atau 12 pt; italic caption on/off? Satu keputusan untuk ImageCaption dan TableCaption. | DOCX owner | A-05, A-06, B-07, D-10 |
| 3 | Cover spacing 567/170/454/227/170 atau 0; bold CoverSubtitle/CoverInstitution dipertahankan? | DOCX owner | A-07, A-06 |
| 4 | `abstract.*` dianggap verifikasi (pertahankan key + dokumentasi) atau dihapus di 3c? | DOCX owner | D-02 |
| 5 | Apakah `insert_toc(caption=…)` masih API publik? Jika ya, C-03/C-05 butuh test produksi; jika tidak, hapus bersama C-10. | DOCX owner | C-03, C-05, C-10 |
| 6 | Page break per daftar dihitung dari anchor asli atau sibling SDT terakhir? Pilihan ini menentukan apakah `default_cursor` membawa status break. | DOCX owner | C-07 |
| 7 | `TableofFigures` ditulis pada placeholder daftar atau cukup diandalkan dari Word setelah `Fields.Update()`? | DOCX owner | C-13 |
| 8 | Caption lampiran melanjutkan nomor bab terakhir (`Tabel 1.2`) atau per-lampiran (`Tabel A.1`)? | DOCX owner | B-02 catatan lampiran |
| 9 | `tables.style` diberi field bertipe di `Format` atau tetap fallback `format.data`? | DOCX owner | D-07 |
| 10 | `docProps/core.xml` masuk kontrak DOCX atau di luar kontrak? Jika di luar, F05 menjadi pertanyaan terbuka, bukan temuan. | DOCX owner | F05, F09 |
| 11 | Numbering `BAB_ROMAN` pindah ke reference atau tetap milik `structure.yaml` sebagai pengecualian? | DOCX owner | A-05, D-10 |
| 12 | Simbol mati yang diekspor `package/__init__.py` (C-08) dihapus atau dipertahankan sebagai API? | DOCX owner | C-08, E-12 |
| 13 | Mutation score DOCX kritis diukur sebelum 3c atau boleh masuk baseline bertahap? | quality owner | T-05, A-11, B-11 |
| 14 | `open_docx` dipertahankan sebagai loader publik (tambah test kontrak) atau dihapus? | DOCX owner | E-13 |

## 7. Indeks bukti

Semua skrip lane berada di `C:/Users/nioha/AppData/Local/Temp/audit-docx/`, di luar repo. Laporan lane adalah sumber klaim; skrip adalah bukti yang bisa dijalankan ulang.

| Lane | Laporan | Repro dan bench | Suite lane |
| --- | --- | --- | --- |
| A | `lane-A.md` | `repro_lane_a.py`, `bench_lane_a.py`, `mutate_lane_a.py` | 41 passed (`test_style_reference`, `test_style_parity`) |
| B | `lane-B.md` | `lane-b/repro.py`, `lane-b/scale.py`, `lane-b/mutate.py`; output `lane-b/bukti.txt`, `scale.txt`, `mutate.txt` | 116 test relevan; 3/3 mutan lolos |
| C | `lane-C.md` | `repro_lane_c.py` (8 kasus), `bench_lane_c.py` | 191 passed (`fields_edges`, `toc`, `lists`, `equations`, `stages_equations`) |
| D | `lane-D.md` | `repro_lane_d.py`, `repro_abstract.py`, `repro_abstract2.py`, `repro_keepnext.py`, `bench_scale2.py`, `scan_fields.py`, `scan_names2.py` | 60 passed (`test_docx_config`) |
| E | `lane-E.md` | `build_cell.py`, `build_footnote.py`, `bench2.py`, `complexity.py`, `probe_timpa.py` | 206 passed (fences, blocks, headings, terms, stages_terms, validate, front_matter) |
| F | `lane-F.md` | Bukti F01–F05 dan F22 di `lane-F.md:41-51`; tidak ada skrip terpisah | 312 passed (8 berkas pipeline/DOCX) |
| Test | `docs/dev/test-audit.md` | Perintah §13: `pytest -q`, `check_tests.py`, mutation `cosmic-ray` | 3.831 passed, 1 gagal PATH, 2 skip; 207,12 s |

Item test-audit yang hanya menyentuh `deck/**` atau `design/**` tidak masuk register karena audit-plan §1 mengecualikan area itu dari audit DOCX; item tersebut tetap tercatat di `docs/dev/test-audit.md`.

Perintah verifikasi minimum untuk register ini:

```bash
python tools/quality/check_docs.py
```

Hasil yang diharapkan: `Broken: 0`. Register tidak menjalankan ulang suite lane; angka suite di atas adalah hasil yang dilaporkan lane pada basis `c314557`.
