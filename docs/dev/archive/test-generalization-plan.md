# Rencana Generalisasi Test Format

> **Catatan historis.** Dokumen ini adalah rencana generalisasi test pra-cutover.
> Isi dan hasil pruning dipertahankan; path tes dinormalkan ke lokasi saat ini.
> Acuan perilaku aktif ada di [docx-engine.md](../docx-engine.md) dan
> [testing.md](../testing.md).

- Status: historis; rencana sudah dieksekusi dan dipangkas.
- Tanggal: 2026-11-18.
- Basis: `main` `c7234cb`; branch `test-generalization/plan`.
- Pemilik keputusan: DOCX owner dan test owner.
- Rujukan: [test-quality.md](../test-quality.md), [testing.md](../testing.md), dan [kontrak DOCX](../../contracts/docx.md).

Rencana ini mengganti test yang mengunci mekanisme internal DOCX dengan satu
harness conformance berbasis fixture format. Harness membaca input, menghitung
expected dengan logika independen, lalu memeriksa DOCX hasil build terhadap
sepuluh oracle. Test lama tidak dihapus sebelum harness terbukti bisa gagal.

## Daftar Isi

- [1. Prinsip](#1-prinsip)
- [2. Struktur harness](#2-struktur-harness)
- [3. Sepuluh oracle](#3-sepuluh-oracle)
- [4. Uji negatif harness](#4-uji-negatif-harness)
- [5. Format alien](#5-format-alien)
- [6. Kriteria hapus test](#6-kriteria-hapus-test)
- [7. Kandidat dan estimasi baris](#7-kandidat-dan-estimasi-baris)
- [8. Fase G0-G4](#8-fase-g0-g4)
- [9. Risiko](#9-risiko)
- [10. Metrik](#10-metrik)
- [11. Batas](#11-batas)
- [12. Rujukan](#12-rujukan)
- [13. Hasil](#13-hasil)

## 1. Prinsip

1. Harness membaca input, bukan memanggil helper produksi. Satu kasus adalah
   satu direktori `tests/formats/fixtures/<format>/` berisi `document.md`,
   `reference.docx`, `terms.txt`, dan `logo.jpg`.
2. Expected dihitung oleh logika independen. Metadata dibaca langsung dari
   front matter, reference dibaca sebagai ZIP dan XML, dan aturan ditulis ulang
   di test. Expected tidak boleh berasal dari fungsi yang sedang diuji.
3. Test lama dihapus hanya setelah harness terbukti bisa gagal. Buktinya adalah
   uji negatif dan mutasi yang membuat oracle merah, bukan sekadar suite hijau.
4. Museum dipertahankan hanya jika revert fix tidak ditangkap harness. Museum
   adalah test regresi bug lama yang perilakunya belum punya oracle setara.
5. Format adalah data. Label, separator, margin, penomoran bab, dan judul daftar
   berasal dari fixture; tidak ada nilai tampilan di kode test.

## 2. Struktur harness

```text
tests/formats/
|-- conftest.py
|-- test_conformance.py
`-- fixtures/
    `-- <format>/
        |-- document.md
        |-- reference.docx
        |-- terms.txt
        `-- logo.jpg
```

| Berkas | Tanggung jawab |
| --- | --- |
| `conftest.py` | Fixture parametrik atas direktori format, build sekali per sesi, dan parser DOCX (ZIP + XML) yang dipakai oracle. Tidak menyimpan expected. |
| `test_conformance.py` | Satu test per oracle, diparameterisasi per format. Pesan gagal menyebut oracle dan nama format. |
| `fixtures/<format>/document.md` | Naskah lengkap: cover, front matter, minimal dua bab, caption tabel dan gambar, marker daftar, istilah asing, persamaan, dan sitasi. |
| `fixtures/<format>/reference.docx` | Sumber nilai visual: style, `w:pgSz`/`w:pgMar`, `TOCHeading`, dan footer. |
| `fixtures/<format>/terms.txt` | Glosarium untuk oracle `ForeignTerm`. |
| `fixtures/<format>/logo.jpg` | Aset gambar agar caption gambar dan resolusi resource ikut teruji. |

Build memakai `reference.docx` dari fixture secara eksplisit, bukan format
bawaan paket. Dengan begitu menambah format tidak mengubah `src/`, dan format
asing tidak perlu didaftarkan sebagai format bawaan.

## 3. Sepuluh oracle

| # | Oracle | Expected independen |
| ---: | --- | --- |
| 1 | Jumlah section sama dengan role | Hitung H1 dan `section-break` di luar code fence, lalu terapkan marker `<!-- section: ... -->`; expected adalah tuple role. Bandingkan dengan jumlah `w:sectPr` pada `word/document.xml`. |
| 2 | Setiap `pStyle` ada di reference | Kumpulkan semua nilai `w:pStyle` dari body, header, footer, dan footnote. Expected adalah himpunan `w:styleId` pada `word/styles.xml` reference; setiap referensi wajib ada. |
| 3 | `pgSz`/`pgMar` output sama dengan reference | Baca `w:pgSz` dan `w:pgMar` dari `w:sectPr` terakhir reference. Bandingkan seluruh atributnya dengan setiap `w:sectPr` output. |
| 4 | Caption = label + bab.urut + judul | Baca `captions.table.label`, `captions.figure.label`, dan `captions.separator`; hitung bab dari H1. Expected = `label + separator + <bab>.<urut> + judul`. Bandingkan teks paragraf caption. |
| 5 | TOC sesuai config dan `pStyle` `TOCHeading` | Baca `toc` dan `titles.toc`. Expected = satu paragraf berstyle `TOCHeading` dengan teks itu dan satu field `TOC \o "1-3" \h \z \u`. Bila `toc: false`, keduanya tidak boleh ada. |
| 6 | Jumlah field TC sama dengan caption bila marker | Untuk setiap marker daftar, hitung caption kategori itu. Expected = jumlah field `TC` dengan identifier kategori yang sama. Marker tanpa caption harus gagal. |
| 7 | `ForeignTerm` untuk istilah | Baca `terms.txt`, lalu hitung kemunculan kata utuh pada prosa body dan footnote. Expected = jumlah `w:rStyle` `ForeignTerm` pada rentang itu; header, caption, code, math, dan link tidak dihitung. |
| 8 | Tanpa direct formatting | Pindai body, header, dan footer. `w:jc`, `w:ind`, `w:rFonts`, dan `w:sz` hanya boleh muncul pada pengecualian yang tercatat: caption, tabel, kode, dan bibliography. Expected = himpunan pelanggaran kosong. |
| 9 | Field seimbang | Telusuri `w:fldChar` di seluruh part. Setiap `begin` wajib punya `separate` dan `end` berurutan; tidak boleh ada `end` yatim, dan field bersarang harus tertutup. |
| 10 | Manifest valid | `out/build.json` dapat diparse, schema version dikenal, sha256 input dan output ada serta cocok, versi Pandoc tidak kosong, durasi minimal 0, dan `warnings` berupa list. |

Setiap oracle wajib punya minimal satu assertion yang gagal ketika fixture
dimutasi. Oracle yang tidak bisa dibuat gagal belum layak menggantikan test lama.

## 4. Uji negatif harness

| Mutasi | Oracle yang harus gagal | Bukti |
| --- | --- | --- |
| Ubah satu atribut `pgMar` pada reference, misalnya `left` bertambah satu twip | `pgSz`/`pgMar` | Output masih memakai geometri reference lama sehingga nilainya berbeda. |
| Hapus `captions.figure.label` dari `document.md` | Caption | Build gagal dengan error config, atau caption tanpa label tidak lolos oracle. |
| Hapus satu H1 atau tambah `section-break` sehingga jumlah role berubah | Jumlah section | Build gagal dengan `PIPELINE-ROLES`. |
| Hapus config wajib, misalnya `titles.toc` saat `toc: true` | TOC | Build gagal dengan `TOC-TITLE` atau `CONFIG-TITLE`. |

Uji negatif dijalankan pada setiap perubahan harness. Bila mutasi lolos, harness
dianggap vakum dan belum boleh dipakai untuk menghapus test lama.

## 5. Format alien

Fixture `alien` sengaja tidak menyerupai `undip-msi`. Harness hanya lulus bila
semua nilai berasal dari fixture, bukan dari policy bawaan.

| Aspek | `undip-msi` | `alien` | Oracle |
| --- | --- | --- | --- |
| Label caption | `Tabel`, `Gambar` | `Grafik`, `Diagram` | Caption |
| Separator caption | satu spasi | `:` | Caption |
| Margin halaman | 4/3/4/3 cm | 2/2/2/2 cm | `pgSz`/`pgMar` |
| Nomor bab | Romawi | Arab | Caption, TOC, dan daftar |
| Judul daftar | `Daftar Tabel`, `Daftar Gambar` | judul berbeda, misalnya `Indeks Grafik` dan `Indeks Diagram` | TOC dan jumlah TC |

Alien bukan test tambahan yang boleh di-skip saat gagal. Kegagalan alien berarti
masih ada policy hardcode; perbaiki produksi atau schema, jangan mengubah
fixture agar cocok dengan nilai bawaan.

## 6. Kriteria hapus test

| Kategori | Keputusan | Alasan |
| --- | --- | --- |
| Duplikat oracle | Hapus setelah oracle setara lulus di harness. | Perilaku yang sama diuji di dua tempat menambah biaya perawatan. |
| Mekanisme internal | Hapus. Contoh: bentuk node AST, nama helper, urutan stage, dan XML yang tidak dibaca pengguna. | Test seperti ini pecah saat refactor yang tidak mengubah perilaku. |
| Unit logika | Pertahankan. Contoh: parsing label, normalisasi teks, dan perhitungan ordinal. | Logika murni tetap butuh test cepat dan spesifik. |
| Error path | Pertahankan. Contoh: kode error domain dan pesan untuk config tidak valid. | Harness conformance tidak menggantikan test error yang presisi. |
| Edge case | Pertahankan. Contoh: caption di dalam sel, code, marker ganda, dan istilah di dalam link. | Kombinasi ini tidak selalu ada di fixture format. |
| Museum | Pertahankan hanya jika revert fix tidak ditangkap harness. | Test regresi hanya bernilai selama harness belum mencakup bug itu. |

Satu commit hanya menghapus satu berkas. Commit menyebut oracle pengganti dan
bukti uji negatif yang membuat oracle itu gagal. Jika ragu, pertahankan test.

## 7. Kandidat dan estimasi baris

Angka di bawah adalah perkiraan yang dibulatkan; baseline tepat dicatat di G0.
Target bukan janji, melainkan arah pemangkasan setelah oracle setara ada.

| Berkas | Baris kini | Target | Yang disisakan |
| --- | ---: | ---: | --- |
| `tests/docx/test_filter_captions.py` | 400 | 250 | Unit label dan separator, caption di sel, dan error config. |
| `tests/docx/test_filter_lists.py` | 300 | 180 | Marker absen, `TC` idempoten, dan judul wajib. |
| `tests/docx/test_filter_toc.py` | 250 | 160 | Config, idempotensi, dan marker ganda. |
| `tests/docx/test_pipeline_sections.py` | 200 | 120 | Perintah Pandoc dan `section-break` di dalam fence. |
| Total | 5.377 | ±4.000 | Selisih sekitar 25% dari baseline G0. |

## 8. Fase G0-G4

| Fase | Deliverable | Exit criteria | Depends |
| --- | --- | --- | --- |
| G0 | Baseline: ukur baris test, inventaris oracle dan duplikat, bekukan kontrak fixture, dan daftar museum. | Baseline serta daftar berkas kandidat tertulis; tidak ada kode yang diubah. | - |
| G1 | Harness inti: `conftest.py`, `test_conformance.py`, fixture `undip-msi`, dan uji negatif. | Sepuluh oracle lulus pada `undip-msi`; empat mutasi gagal; harness terbukti bisa gagal. | G0 |
| G2 | Generalisasi: fixture `alien` dan perbaikan policy label, separator, margin, angka Arab, judul daftar, serta geometri reference. | `alien` lulus tanpa skip; tidak ada nilai `undip-msi` di harness. | G0 |
| G3 | Migrasi: hapus test duplikat dan mekanisme internal; pertahankan unit, error, edge, dan museum. | Target baris bagian 7 tercapai; coverage tidak turun lebih dari satu poin; museum terverifikasi. | G1, G2 |
| G4 | Gate dan metrik: langkah `formats`, pengukuran LOC dan coverage, uji revert bug lama, dan pembaruan docs. | Gate keluar 0 dan seluruh metrik bagian 10 terukur. | G3 |

G1 dan G2 berjalan paralel karena kepemilikan berkasnya terpisah. G1 memiliki
`tests/formats/conftest.py` dan `test_conformance.py`; G2 memiliki
`tests/formats/fixtures/alien/**` dan modul policy. Kontrak fixture dibekukan di
G0 sehingga G2 tidak perlu mengubah harness. G3 menunggu G1 dan G2 merge karena
baru pada titik itu test lama boleh dihapus. G4 eksklusif karena menyentuh gate
bersama.

## 9. Risiko

| Risiko | Gejala | Mitigasi |
| --- | --- | --- |
| Harness vakum | Oracle lulus karena fixture kosong atau selector tidak menemukan apa pun. | Tetapkan jumlah minimum untuk section, caption, dan `TC`; jalankan uji negatif; gagal bila selector menghasilkan nol. |
| Tautologi | Expected dihitung oleh helper produksi atau rumus yang sama. | Parser independen, nilai literal dari fixture, dan larangan mengimpor modul yang diuji di oracle. |
| Alien gagal karena policy | Nilai `undip-msi` masih hardcoded di produksi. | Perlakukan sebagai sinyal bug; perbaiki policy atau schema; larang skip dan larang penyesuaian fixture. |
| Hapus berlebihan | Test unik hilang sebelum oracle setara ada. | Hapus hanya di G3 setelah uji negatif; satu berkas per commit; museum dipertahankan sampai revert terbukti tertangkap. |
| Gate lambat | Build seluruh fixture dijalankan berulang per test. | Build session-scoped sekali per fixture, fixture kecil, dan marker `integration` atau `slow` untuk build penuh. |

## 10. Metrik

| Metrik | Target | Cara ukur |
| --- | --- | --- |
| Format baru | Dua file fixture wajib: `document.md` dan `reference.docx`; `terms.txt` serta `logo.jpg` hanya bila fitur dipakai. Tanpa perubahan kode. | Tambah direktori fixture, lalu jalankan harness tanpa mengubah `src/` atau test. |
| LOC test | Turun 25% dari baseline G0. | Hitung baris `tests/docx` dan `tests/formats` sebelum dan sesudah G3. |
| Coverage | Tidak turun lebih dari satu poin persentase. | Bandingkan laporan `pytest --cov --cov-branch` dengan baseline gate. |
| Bug lama | Tetap tertangkap. | Revert setiap fix museum satu per satu; harness atau museum wajib gagal. |

## 11. Batas

- Angka pada bagian 7 adalah perkiraan; G0 menetapkan baseline yang dipakai
  untuk menilai target.
- Fixture `alien` bersifat sintetis. Ia membuktikan tidak ada hardcode untuk
  kombinasi yang diuji, bukan kesiapan untuk semua format dunia nyata.
- Harness memeriksa struktur DOCX, bukan render Word atau jumlah halaman.
  Verifikasi visual tetap manual.
- Oracle manifest memeriksa schema dan kecocokan hash, bukan kebenaran isi
  dokumen.

## 12. Rujukan

- [test-quality.md](../test-quality.md): prinsip test, oracle independen, dan
  batas test yang tidak layak.
- [testing.md](../testing.md): suite tes aktif dan harness konformasi.
- [docx-engine.md](../docx-engine.md): konteks engine baru, fixture reference,
  pipeline, dan format sebagai data.
- [quality-gates.md](../quality-gates.md): langkah gate dan checker dokumentasi.
- [Kontrak DOCX](../../contracts/docx.md): janji perilaku yang dilindungi oracle.

## 13. Hasil

- Tanggal: 2026-11-19.
- Basis: `main` `52e26b6`.
- Lingkup: `tests/docx/**` dibandingkan oracle `tests/formats/test_conformance.py`
  (19 oracle, 38 test atas dua fixture). Tidak ada berkas test yang dihapus;
  tujuh fungsi duplikat dihapus dari lima berkas.

### 13.1 Angka sebelum dan sesudah

| Metrik | Sebelum | Sesudah | Selisih |
| --- | ---: | ---: | ---: |
| Test terkoleksi `tests/docx` | 439 | 432 | -7 |
| Test terkoleksi `tests/formats` | 38 | 38 | 0 |
| Test terkoleksi gabungan | 477 | 470 | -7 |
| Baris `tests/docx/**` | 7.608 | 7.327 | -281 |
| Baris `tests/formats/**` | 1.068 | 1.068 | 0 |
| Coverage global (`--cov-branch`, seluruh suite) | 92,1945% | 92,1991% | +0,0046 poin |

Target baris bagian 7 tidak dipakai sebagai target G3 final karena angka itu
disusun sebelum cutover dan sebelum audit museum. Pemangkasan berhenti pada test
yang benar-benar duplikat oracle; test unit logika, error, edge case, dan museum
tetap dipertahankan sesuai bagian 6.

### 13.2 Test yang dihapus

| Berkas | Fungsi | Oracle pengganti | Alasan |
| --- | --- | --- | --- |
| `test_pipeline_sections.py` | `test_two_headings_produce_two_sections` | Oracle 1 (jumlah section) | Menjalankan Pandoc nyata, lalu hanya menghitung `w:sectPr`. Harness membangun fixture dua format dan membandingkan section dengan rencana peran. |
| `test_pipeline_section_break.py` | `test_materialized_section_break_produces_two_sections` | Oracle 1 dan 3 (`pgSz`/`pgMar`) | Hanya memeriksa dua section dan geometri reference. Kedua fixture memuat `section-break` dan oracle sudah memeriksa jumlah section serta seluruh atribut geometri. |
| `test_pipeline_roles.py` | `test_twelve_section_plan_has_one_role_per_section` | Oracle 1 (jumlah section dan role) | Hanya mengulang tuple role untuk 12 section. Fixture `undip-msi` mencakup cover, front, dua body, dan back sehingga oracle 1 menguji kelas yang sama. |
| `test_pipeline_metadata.py` | `test_build_keeps_logo_citation_and_caption_without_title_block` | Oracle 4, 5, media/logo, dan larangan `Title`/`Author` | Seluruh assertion-nya sudah jadi oracle conformance: caption, judul TOC, field TOC tunggal, sitasi `(Nama, Tahun)`, logo tertanam, dan tidak ada paragraf `Title`/`Author`. |
| `test_filter_toc.py` | `test_marker_is_replaced_by_title_and_single_field` | Oracle 5 dan posisi TOC | Hanya memeriksa judul, `TOCHeading`, satu field, dan urutan paragraf. Marker ganda dan idempotensi tetap diuji oleh test lain. |
| `test_filter_toc.py` | `test_custom_title_comes_from_metadata` | Oracle 5 (judul dari `titles.toc`) | Kedua fixture memakai judul TOC kustom; oracle membandingkan judul output dengan nilai fixture. |
| `test_filter_toc.py` | `test_pandoc_writes_toc_heading_paragraph_style` | Oracle 5, posisi TOC, dan oracle 8 | Hanya memeriksa posisi, `TOCHeading`, dan tidak adanya direct formatting. Semua sudah diperiksa oracle pada DOCX hasil build penuh. |

Test berikut tidak dihapus meskipun berdekatan dengan kategori duplikat:

| Test | Alasan dipertahankan |
| --- | --- |
| `test_filter_toc.py::test_field_instruction_is_complete_and_uncached` | Oracle 5 saat ini memeriksa keberadaan field dan judul, bukan isi instruksi `TOC \o "1-3" \h \z \u`, urutan `fldChar`, dan ketiadaan cache. |
| `test_filter_toc.py` config, error, marker ganda, idempotensi | `toc: false` tidak punya fixture, sedangkan error `TOC-MARKER-*`, `TOC-TITLE`, `TOC-FIELD`, marker ganda, dan idempotensi adalah error/edge path. |
| `test_filter_captions.py` unit label, nomor, counter, prefix, dan sel tabel | Logika ordinal, parser label, error `CAPTION-*`, dan edge gambar/tabel dalam sel tidak diproduksi fixture; sebagian adalah museum B-01/B-03. |
| `test_filter_lists.py` urutan kanonik, teks TC, persamaan, lampiran, dan idempotensi | Oracle hanya menghitung TC per kategori; urutan daftar, posisi, teks TC, TC persamaan/lampiran, dan idempotensi tidak diperiksa conformance. Ini museum C-01/C-17. |
| `test_package_sections.py`, `test_package_numbering.py`, `test_package_roundtrip.py` | Unit package, error path, idempotensi, dan roundtrip; conformance hanya memeriksa boundary DOCX akhir. |
| `test_manifest.py` kegagalan tulis manifest | F01 membutuhkan failure injection; oracle manifest hanya memeriksa schema dan hash output sukses. |
| `test_pipeline_metadata.py::test_build_with_toc_disabled_writes_no_toc_field` | Tidak ada fixture `toc: false`; oracle belum bisa menggantikan test ini. |

### 13.3 Audit museum

> Catatan: tabel ini snapshot sebelum F01. Baris F01 yang menyebut perilaku
> "masih terbuka" tidak lagi berlaku; statusnya dicatat di
> [audit-register.md](audit-register.md).

| ID | Test museum yang dipertahankan | Conformance menangkap kelas bug? | Keputusan | Alasan |
| --- | --- | --- | --- | --- |
| B-01 | `test_filter_captions.py::test_table_source_prefix_is_rejected`, `::test_english_source_prefix_is_rejected`, `::test_figure_source_prefix_with_colon_is_rejected`, `::test_label_without_number_is_allowed`, `::test_figure_3d_title_is_allowed`, `::test_filter_writes_prefix_once` | Tidak. Fixture hanya memuat caption tanpa prefix. | Dipertahankan | Butuh input prefix asing dan pembeda `3D`/label tanpa nomor; oracle 4 hanya memeriksa caption normal. |
| B-02 | `test_validate_stage.py::test_front_matter_layout_table_without_caption_is_ignored`, `::test_body_start_line_skips_unnumbered_front_matter`, `::test_body_start_line_skips_code_fence_heading`, `::test_table_without_caption_rejected` | Tidak. Fixture tidak punya tabel front matter. | Dipertahankan | Butuh letak tabel di front matter dan batas `body_start_line`. |
| B-03 | `test_filter_captions.py::test_figure_inside_table_cell_is_untouched`, `::test_nested_table_inside_cell_is_untouched`, `test_validate_stage.py::test_image_in_table_cell_without_alt_accepted` | Tidak. Fixture tidak punya gambar di dalam sel. | Dipertahankan | Butuh edge gambar dalam sel dan alt text sel. |
| C-01 | `test_filter_lists.py::test_canonical_order_ignores_marker_order` | Tidak. Oracle hanya menghitung TC, bukan urutan daftar. | Dipertahankan | Urutan kanonik TABEL, GAMBAR, PERSAMAAN, LAMPIRAN adalah kelas C-01. |
| C-17 | `test_filter_lists.py::test_canonical_order_ignores_marker_order`, `::test_every_list_title_starts_on_new_page`, `::test_duplicate_markers_render_one_list_with_one_page_break` | Tidak. Oracle tidak memeriksa posisi daftar. | Dipertahankan | Posisi dan jumlah page break per daftar adalah kelas C-17. |
| D-01 | Tidak ada test di suite saat ini. | Tidak. Fixture tidak mengeset `font.body.color`/`first_line_indent` kustom. | Tidak ada yang dihapus | Gap lama; perlu test build baru di luar G3. |
| E-01 | `test_filter_terms.py::test_table_caption_is_untouched_but_cell_is_styled` | Tidak. Fixture tidak memuat istilah di caption/sel tabel. | Dipertahankan | Butuh edge istilah di caption dan sel tabel. |
| E-02 | `test_filter_terms.py::test_term_in_footnote_is_wrapped` | Ya untuk output footnote, tetapi test unit memeriksa node `Note` dan bukan duplikat murni. | Dipertahankan | Oracle 7 menjaga output; test filter menjaga jalur AST dan tetap murah. |
| E-03 | `test_filter_terms.py::test_code_span_and_code_block_are_untouched`, `test_validate_stage.py::test_multiline_code_span_does_not_hide_table` | Tidak. Fixture tidak punya inline code multi-baris. | Dipertahankan | Butuh input code span/fence dan interaksi dengan scanner tabel. |
| E-05 | Test `test_validate_stage.py` untuk header-only table, caption pipa, dan dua tabel | Tidak. Fixture tidak punya tabel header-only. | Dipertahankan | Seluruh edge E-05 hanya muncul pada input khusus. |
| F01 | `test_manifest.py::test_pipeline_writes_manifest_after_package_save`, `::test_pipeline_manifest_failure_fails_build_and_keeps_docx` | Tidak. Oracle manifest hanya memeriksa build sukses. | Dipertahankan | Butuh failure injection; test saat ini mereproduksi perilaku F01 yang masih terbuka, bukan regression fix-sensitive. |
| F02 | `test_pipeline_skeleton.py::test_pipeline_calls_stages_in_fixed_order` | Tidak. Oracle tidak memeriksa urutan stage. | Dipertahankan | Urutan tetap adalah kontrak pipeline yang tidak terlihat dari DOCX sukses. |
