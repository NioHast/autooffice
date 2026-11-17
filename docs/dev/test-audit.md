# Audit Test Fase 1b

Inventaris test yang dijalankan read-only pada commit `4849cf0` (`merge: struktur
proposal-bab`, 2026-11-17) di worktree `audit/test-inventory`. Dokumen ini tidak
menghapus atau mengubah test. Semua angka dapat diukur ulang dengan perintah di
[bagian 13](#13-perintah-reproduksi).

Lingkup: `src/autooffice` (166 berkas Python, 52.797 baris) dan `tests` (169
berkas test, 60.407 baris Python termasuk fixture). Suite default memakai
`pytest.ini` dengan marker `slow` dikecualikan.

## Daftar Isi

- [1. Ringkasan](#1-ringkasan)
- [2. Metode](#2-metode)
- [3. Yatim](#3-yatim)
- [4. Basi](#4-basi)
- [5. Duplikat](#5-duplikat)
- [6. Lemah](#6-lemah)
- [7. Cakupan hilang](#7-cakupan-hilang)
- [8. Runtime](#8-runtime)
- [9. 20 test yang disarankan dihapus](#9-20-test-yang-disarankan-dihapus)
- [10. 10 test yang perlu diperbarui](#10-10-test-yang-perlu-diperbarui)
- [11. Allowlist](#11-allowlist)
- [12. Batasan](#12-batasan)
- [13. Perintah reproduksi](#13-perintah-reproduksi)

## 1. Ringkasan

| Metrik | Nilai terukur | Baseline `audit-plan.md` | Catatan |
| --- | ---: | ---: | --- |
| Berkas test | 169 | 169 | sama |
| Fungsi `test_*` | 2.781 | 2.774 | +7 sejak baseline |
| Fungsi test DOCX | 889 | 883 | +6 |
| Test terkoleksi | 3.842 | tidak ada | 8 test `slow` dikecualikan |
| Test dijalankan | 3.834 | tidak ada | 3.831 lulus, 1 gagal karena PATH, 2 skip |
| Runtime suite | 207,12 detik | `null` | `pytest -q`, satu mesin |
| Test lebih dari 2 detik | 9 | `null` | total 33,62 detik atau 16,2% suite |
| Simbol src | 3.194 | tidak ada | 1.543 fungsi, 358 method, 360 class, 933 assignment |
| Simbol 0 referensi di `src/` | 49 | 56 (warisan) | kandidat mati |
| Simbol hanya dipakai test | 15 | 41 (warisan) | definisi baseline berbeda, lihat [batasan](#12-batasan) |
| Fungsi test menyentuh simbol test-only | 32 | `null` | 13 di antaranya hanya menargetkan simbol itu |
| Test mengimpor simbol yang tidak ada | 0 | `null` | suite terkoleksi, tidak ada import yatim |
| `stale_goldens` | 1 | `null` | hash dokumentasi fixture tidak cocok |
| `duplicate_test_ratio` lintas berkas | 1,98% (55/2.781) | `null` | kemiripan literal-aware lebih dari 0,90 |
| Kandidat duplikat struktural | 12,15% (338/2.781) | `null` | 135 klaster, mayoritas table-driven |
| Mutation score mentah | 60,0% (69/115) | `null` | 3 modul, bukan seluruh repo |
| Mutation score terkoreksi | 66,3% (69/104) | `null` | 11 mutant anotasi dikeluarkan |
| Kontrak publik tanpa test | 0 | `null` | pencocokan nama, bukan branch coverage |

Status suite: `pytest -q` menghasilkan `1 failed, 3831 passed, 2 skipped, 8
deselected in 207.12s`. Satu kegagalan adalah `test_import_contracts_respected`
karena `lint-imports` tidak ada di `PATH` saat Python venv dipanggil langsung.
Setelah `Scripts` venv ditambahkan ke `PATH`, ketiga test di berkas itu lulus.
Suite efektif hijau, tetapi test tersebut tidak hermetis dan dicatat sebagai
temuan `WK-05`.

## 2. Metode

| Langkah | Alat | Keluaran |
| --- | --- | --- |
| Inventaris simbol | `ast` atas 166 berkas `src/autooffice` | 3.194 definisi dengan `qualname`, jenis, dan rentang baris |
| Inventaris test | `ast` atas 169 berkas `tests/**/test_*.py`, `tests/fixtures` dikecualikan | 2.781 fungsi, target panggilan, jumlah statement, token normalisasi |
| Reachability | hitung `ast.Name` load, `ast.Attribute` load, dan alias import di `src/`, kecualikan rentang definisi sendiri | 49 simbol dengan 0 referensi |
| Referensi test | resolusi alias import lalu pencocokan `module.simbol` | 15 simbol test-only, 32 fungsi test penyentuh |
| Pola basi | `grep` dan `git log --all -S` | tabel sapuan pola di [bagian 4](#4-basi) |
| Duplikat | normalisasi token AST tanpa nama/konstanta, shingle 5-gram, `difflib` | 135 klaster struktural, 5 duplikat terkonfirmasi |
| Lemah | `check_tests.py`, heuristik assertion, `cosmic-ray` 3 modul | 0 pelanggaran statis, mutation score per modul |
| Runtime | `pytest --durations=20` | 20 durasi teratas, total suite |
| Golden | SHA-256 fixture dan pembacaan `docs/dev/testing.md` | 1 ketidakcocokan metadata |
| Cakupan hilang | `git log --diff-filter=D`, `git log -S`, peta kontrak ke test | 1 modul test-only, 2 export mati, 0 kontrak tanpa nama test |

Reachability memakai definisi konservatif: simbol dianggap yatim hanya bila
tidak ada satu pun `Name`, `Attribute`, atau alias import di `src/` di luar
definisinya. Referensi lewat string, `getattr`, registry dinamis, dan protokol
diperiksa manual sebelum diberi tindakan.

## 3. Yatim

Definisi operasional: simbol dengan 0 referensi di `src/` di luar definisinya.
Dari 49 kandidat, 15 masih dirujuk test, 34 tidak dirujuk siapa pun. Satu modul
utuh juga tidak punya importer produksi.

| ID | Simbol atau modul | Bukti | Test yang menyentuh | Tindakan |
| --- | --- | --- | --- | --- |
| OR-01 | `autooffice.design.contrast` (modul, 63 baris) | 0 importer di `src/`; `grep -rn design.contrast src` tidak menghasilkan baris; 3 berkas test mengimpornya | `test_contrast.py`, `test_colors.py`, `test_native.py` | Pindahkan ke `tests/_helpers/` sebagai oracle, atau pakai di validasi theme. Jangan biarkan modul produksi hanya hidup karena test. |
| OR-02 | `meets_contrast` `design/contrast.py:57` | `grep -w meets_contrast src` hanya baris definisi | `test_contrast.py:26,32` | Hapus wrapper; test memakai `contrast_ratio`. |
| OR-03 | `notes_key` `deck/render/pptx/notes.py:67` | `grep -w notes_key src` hanya baris definisi; produksi memakai `set_notes`, `notes_text`, `key_from_shape` | 5 test di `test_notes_edges.py` | Hapus helper dan 5 test, atau pakai helper di verifikasi coverage. |
| OR-04 | `sequence` `deck/render/pptx/shapes.py:386` | `grep -w sequence src` hanya baris definisi; logika `isinstance` ditulis inline di tempat lain | `test_shapes_edges.py:278` | Hapus helper dan test. |
| OR-05 | `configure_text_frame` `deck/render/pptx/shapes.py:393` | 0 pemanggil; urutan properti yang sama ditulis ulang di `notes.py:28-33` dan `textbox.py:194-199`; `table.py` memakai varian padding | `test_shapes_edges.py:286` | Pilih satu: pakai helper di dua pemanggil, atau hapus helper dan test. |
| OR-06 | `assert_no_overflow` `deck/layout/overflow.py:132` | 0 pemanggil; `plan_deck(fail_on_overflow=True)` sudah menangani kegagalan | `test_plan.py:227,246,261` | Hapus helper dan 2 test murni; test gabungan dipertahankan untuk `build_layout_plan`. |
| OR-07 | `preset_layouts` `deck/layout/registry.py:57` | Alias eksplisit `discover_layouts`; `layout_registry()` baris 64 dan `layout_names()` baris 74 memanggil `discover_layouts` langsung | `test_registry.py:56` | Hapus alias dan assertion alias di test. |
| OR-08 | `assign_slide_blocks` `deck/layout/slot.py:114` | Alias eksplisit `validate_slide`; produksi memanggil `validate_slide` di `overflow.py:222` | `test_slots.py:48` | Hapus alias, ubah test memakai `validate_slide`. |
| OR-09 | `_is_png` `deck/media/plantuml.py:1203` | 0 pemanggil produksi; `_validate_png` dan `_png_problem` yang dipakai di baris 179, 806, 1226 | `test_plantuml.py:700,721,1731,1740,1826` | Jadikan satu jalur `_png_problem`; hapus predikat dan assertion langsung di test. |
| OR-10 | `theme_names` `design/tokens.py:569` | 0 pemanggil; produksi memakai `load_theme` dan `THEME_NAMES` | `test_themes.py:210` | Hapus wrapper; test memakai `load_themes()["themes"]`. |
| OR-11 | `package_root()` `docx/paths.py:24` | 0 pemanggil; `data_root()` baris 49 dan fungsi root lain memakai konstanta `PACKAGE_ROOT` baris 17 | `test_docx_config.py:144` | Hapus fungsi; test membandingkan dengan `paths.PACKAGE_ROOT`. |
| OR-12 | `FONT_FAMILY`, `FONT_LICENSE`, `ASSET_FILES` `design/fonts.py:13-32` | 0 referensi src; hanya 4 test packaging, agent contract, dan design yang memakainya | 4 test | Pertahankan sebagai kontrak packaging, atau pindahkan ke test. Bukan kandidat hapus selama kontrak Arial dipertahankan. |
| OR-13 | `plan_slide` `deck/layout/overflow.py:81` | 0 referensi src | 7 test | Pertahankan: `docs/contracts/layout-spec.md:320` menyebutnya sebagai API diagnostik. |
| OR-14 | `build_layout_plan` `deck/layout/overflow.py:93` | 0 referensi src | 1 test | Pertahankan: `docs/contracts/layout-spec.md:322` menyebutnya sebagai kontrak. |
| OR-15 | `read_part`, `write_part` `docx/package/layout.py:465,483` | Keduanya diekspor di `__all__` baris 86 dan 90, 0 pemanggil, 0 test | tidak ada | Hapus dari modul dan `__all__`; perilakunya sudah tercakup `DocumentPackage.part`/`set_part`. |
| OR-16 | 34 simbol 0 referensi tanpa test | Contoh: `IdempotencyError`, `Metadata.author_names`, `DocumentPackage.remove_relationship`, `SectionType`, `StyleResolver.effective`, konstanta `W_*` di `styles.py`/`tables.py`/`equations.py`/`numbering.py` | tidak ada | Triase pemilik; konstanta namespace dan error class yang tidak dipakai dihapus. `seekable` dan `DeckRenderer` masuk allowlist. |

Catatan angka: 49 kandidat = 15 simbol yang masih disentuh test + 34 simbol
tanpa test. Untuk OR-02 sampai OR-11, `grep -w` umumnya hanya menghasilkan
baris definisi; `sequence` juga muncul sebagai kata di satu pesan error, dan
`package_root` juga muncul sebagai nama field `BuildReport` di `pipeline.py`
yang bukan fungsi ini. Reachability AST tidak menghitung keduanya sebagai
referensi fungsi.

## 4. Basi

| ID | Temuan | Bukti | Tindakan |
| --- | --- | --- | --- |
| ST-01 | Metadata golden fixture tidak cocok dengan berkas | `docs/dev/testing.md:55-56` menyebut 88.020 byte dan SHA-256 `f0d96979...`; berkas aktual 142.051 byte dan SHA-256 `7e5bd083...`. Fixture terakhir berubah di `f56a660`; hash di dokumen berasal dari baseline lain. Test golden tetap lulus karena tidak ada test yang meng-assert hash itu. | Perbarui dokumen atau tambahkan test hash fixture. Pemilik golden, bukan lane test. |
| ST-02 | `preset_layouts` dan `assign_slide_blocks` adalah alias yang tidak dipakai produksi | Docstring "Alias eksplisit"; produksi memakai `discover_layouts` dan `validate_slide` | Hapus alias; perbarui 2 test (`U-06`, `U-07`). |
| ST-03 | Wrapper `meets_contrast`, `theme_names`, `package_root` mengunci API yang sudah digantikan | Masing-masing 0 pemanggil; alternatif langsung dipakai produksi | Hapus wrapper; perbarui 3 test. |
| ST-04 | Helper `notes_key`, `sequence`, `configure_text_frame` mengunci jalur yang sudah ditinggalkan | 0 pemanggil; produksi memakai `set_notes`/`notes_text` dan menulis properti text frame inline | Hapus helper dan test, atau satukan implementasi duplikat. |
| ST-05 | `_is_png` mengunci predikat yang tidak lagi dipakai | Produksi memakai `_validate_png`/`_png_problem`; 5 test menyentuh `_is_png` | Hapus predikat; ubah test ke `_validate_png`. |
| ST-06 | `assert_no_overflow` mengunci gate lama | `plan_deck` sudah fail-hard; helper tidak dipanggil | Hapus helper dan 2 test murni. |
| ST-07 | Guard style pensiun masih relevan, bukan basi | `tests/docx/test_style_parity.py:94-119` memuat `RETIRED_STYLES` (`Heading6`-`Heading9`, `Definition`, `DefinitionTerm`, `HTMLPreformatted`, `HTMLCode`); `src/` tidak memuat style itu | Pertahankan; masuk allowlist. |
| ST-08 | Pola `spacer` dan `\s 1` adalah perilaku aktif, bukan basi | `spacer` dipakai `blocks/registry.py`, `model/schema.py`, `render/pptx/renderer.py`; `\s 1` adalah migrasi field SEQ di `stages/lists.py:411` dan `tests/docx/test_lists.py:932-996` | Tidak ada tindakan. |

Sapuan pola dari brief audit:

| Pola | `src/` | `tests/` | Kesimpulan |
| --- | ---: | ---: | --- |
| `fence_opening` | 0 | 0 | Dihapus di `87be829`; test baru memakai `docx/markdown/fences.py`. Bersih. |
| `_set_wrapped_heading_body_text` | 0 | 0 | Tidak pernah ada di histori (`git log --all -S` kosong). Tidak berlaku. |
| `caption_mode` | 0 | 0 | Tidak pernah ada di histori. Tidak berlaku. |
| `spacer` | 6 | 8 berkas | Fitur aktif. Pertahankan. |
| `\s 1` | 1 | 3 | Migrasi field SEQ aktif. Pertahankan. |
| `read_part`, `write_part` | 4 | 0 | Hanya definisi dan `__all__`; export mati. Lihat OR-15. |
| `Heading6`-`Heading9`, `Definition`, `HTMLFormatted` | 0 | guard di `test_style_parity.py` | Guard negatif; `HTMLFormatted` tidak pernah ada. Pertahankan guard. |

Tidak ada golden behavior yang basi: seluruh test golden lulus. Yang basi hanya
metadata hash di dokumen, bukan fixture yang dipakai test. Regenerasi golden
tidak dilakukan karena butuh pemilik tunggal sesuai `audit-plan.md`.

## 5. Duplikat

Dua ukuran dipakai agar tidak mencampur duplikat nyata dengan test table-driven:

- **Struktural**: token AST tanpa nama dan konstanta. Menghasilkan 135 klaster
  berisi 338 test (12,15%). Mayoritas adalah variasi input yang sengaja
  table-driven, bukan duplikat perilaku.
- **Literal-aware**: token yang sama tetapi konstanta dipertahankan. Similarity
  lebih dari 0,90 lintas berkas menghasilkan 41 pasangan dan 55 test (1,98%).
  Ini batas atas duplikat yang perlu dibaca manual.

| ID | Test A | Test B | Bukti | Tindakan |
| --- | --- | --- | --- | --- |
| DU-01 | `tests/test_import_contracts.py::test_pdf_module_is_removed` | `tests/cli/test_cli.py::test_removed_pdf_module_is_not_importable` | Badan identik: `importlib.util.find_spec("autooffice.pdf") is None` | Hapus salah satu; sisakan guard di `test_import_contracts.py`. |
| DU-02 | `tests/docx/test_pipeline.py::test_validate_stage_order_rejects_swapped_order` | `tests/docx/test_pipeline_edges.py::test_validate_stage_order_reports_swapped_order` | Input sama (`specs[4], specs[5] = specs[5], specs[4]`), panggilan sama; versi edges menambah `match` | Hapus versi `test_pipeline.py`; versi edges lebih kuat. |
| DU-03 | `tests/deck/media/test_plantuml.py::test_plantuml_version_truncated_output_is_rejected` | `tests/deck/media/test_plantuml_security.py::test_plantuml_version_truncated_output_is_rejected` | Monkeypatch `_run_captured` dengan `truncated=True`, keduanya mengharapkan `batas output` | Hapus salinan security. |
| DU-04 | `tests/deck/media/test_plantuml.py::test_plantuml_version_timeout_is_reported` | `tests/deck/media/test_plantuml_security.py::test_plantuml_version_timeout_is_reported` | Badan identik; salinan security juga tidak meng-assert `code == "PLANTUML-TIMEOUT"` | Hapus salinan security. |
| DU-05 | `tests/design/test_contrast.py::test_chart_series_meets_wcag_non_text_contrast` | `tests/deck/charts/test_colors.py::test_chart_series_meets_non_text_contrast` | Dua theme, ambang 3,0, dua surface, invariant sama | Hapus versi `test_contrast.py`; versi chart lebih dekat ke kontrak chart. |
| DU-06 | `test_caption_stage_metadata` | `test_code_stage_metadata`, `test_validate_stage_metadata` | Badan empat assertion identik; hanya data stage berbeda | Gabung menjadi satu test parametrize, lalu hapus tiga test lama. |
| DU-07 | `tests/docx/test_stages_captions.py::test_non_target_part_bytes_identical` | `tests/docx/test_stages_code.py::test_non_target_part_bytes_identical` | Badan identik; hanya fixture dan fungsi apply berbeda | Gabung menjadi test parametrize; hapus dua pembungkus. |
| DU-08 | 9 test `test_transcript_rejects_*` | satu klaster `test_transcript.py` | Similarity literal 0,84-0,97; input berbeda | Pertahankan; kandidat `parametrize`, bukan duplikat. |
| DU-09 | 7 test `test_custom_*_rejected` | satu klaster `test_custom.py` | Similarity literal 0,9; input invalid berbeda | Pertahankan; kandidat `parametrize`. |
| DU-10 | 5 pasangan test CLI di `tests/tools/test_identifiers.py` dan `test_source_style.py` | ditambah `test_no_legacy.py`, `test_removed_features.py` | `test_missing_path_returns_two`, `test_json_format_is_machine_readable`, `test_text_output_uses_diagnostic_format`, `test_list_prints_rules`, `test_default_paths_cover_source_tests_and_quality`; badan nyaris identik | Gabung menjadi test parametrize lintas checker, lalu hapus salinan. |

Duplikat terkonfirmasi: 5 pasangan (DU-01 sampai DU-05). Kelompok DU-06
sampai DU-10 adalah duplikat struktural yang dipertahankan sebagai table-driven
atau digabung dengan `parametrize`. Rasio 12,15% bukan angka "test berlebih";
ia adalah biaya normalisasi yang menghapus konstanta.

## 6. Lemah

`tools/quality/check_tests.py` melaporkan 0 pelanggaran: tidak ada `assert
True`, test tanpa assertion perilaku, `time.sleep`, atau skip tanpa alasan.
Kelemahan yang tersisa terlihat lewat mutation testing dan satu eksekusi suite
yang tidak hermetis.

| Modul | Mutan | Killed | Survived | Skor mentah | Mutan ekuivalen | Skor terkoreksi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `deck/copy/rules/sentence_length.py` | 48 | 25 | 23 | 52,1% | 0 | 52,1% |
| `deck/copy/rules/dash.py` | 4 | 4 | 0 | 100% | 0 | 100% |
| `deck/transcript/model.py` | 63 | 40 | 23 | 63,5% | 11 (anotasi union `None`) | 76,9% |
| Total | 115 | 69 | 46 | 60,0% | 11 | 66,3% |

| ID | Temuan | Bukti | Tindakan |
| --- | --- | --- | --- |
| WK-01 | Tiga test `sentence_length` hanya memeriksa nama rule | `tests/deck/copy/test_rules.py:265,273,282` hanya memakai `"sentence_length" in rules(...)`; 19 mutant aritmetika offset, 1 mutant `start=1`, 2 mutant alur, dan 1 mutant signature bertahan | Perbarui tiga test (`U-01` sampai `U-03`): assert message, offset, dan teks dua kalimat. |
| WK-02 | `transcript/model.py` tidak menguji imutabilitas, default line, dan batas duration | 6 mutant `frozen=True`/`slots=True`, 3 mutant default `line=0`/`heading_line=0`, 2 mutant `<= 0`, 1 mutant lookup `==` bertahan | Tambah assertion immutability, default, dan duration 1 pada test transcript (`U-04`, `U-05`). |
| WK-03 | `dash.py` kuat | 4/4 mutan killed | Pertahankan; jadikan contoh modul dengan assertion lengkap. |
| WK-04 | 126 test hanya memakai assertion `is None`/boolean/truthiness | 4,5% dari 2.781 test; banyak yang sah sebagai smoke check, tetapi tidak bisa membedakan nilai salah | Review manual; bukan vonis hapus. Prioritaskan yang menjaga output pengguna. |
| WK-05 | `test_import_contracts_respected` bergantung pada `PATH` | Gagal saat `python -m pytest` langsung karena `shutil.which("lint-imports")` None; lulus setelah `Scripts` venv ditambahkan | Perbarui (`U-08`) agar mencari executable di `Path(sys.executable).parent` atau skip dengan alasan. |
| WK-06 | `test_repository_is_clean` dan `test_source_has_no_forbidden_office_or_pdf_imports` memindai seluruh repo per test | 3,51 detik dan 2,08 detik; tumpang tindih dengan gate `removed-features` | Gabung ke fixture sekali jalan atau panggil checker, bukan implementasi kedua. |

Mutation testing tidak dijalankan untuk seluruh repo. Tiga modul dipilih karena
pure-logic, kecil, dan punya test terfokus. Modul `docx` kritis belum diukur
pada audit ini dan dicatat "belum diukur" di [batasan](#12-batasan).

## 7. Cakupan hilang

| ID | Temuan | Bukti | Tindakan |
| --- | --- | --- | --- |
| CG-01 | Modul `design/contrast.py` hanya dipakai test | 0 importer di `src/`; 3 berkas test memakainya sebagai oracle. Tidak ada jalur produksi yang memvalidasi kontras theme. | Pindahkan ke helper test atau sambungkan ke validasi theme. Ini gap integrasi, bukan sekadar dead code. |
| CG-02 | `read_part` dan `write_part` diekspor tetapi tidak punya pemanggil dan test | `layout.py:86,90` di `__all__`; definisi di baris 465, 483; `grep` di test hanya menemukan helper lokal `_read_parts` | Hapus export atau tambahkan test kontrak bila akan dipertahankan. |
| CG-03 | 34 simbol 0 referensi tanpa test | Lihat OR-16; termasuk `IdempotencyError`, `SectionType`, `remove_relationship`, `CoveragePlan.to_report`, `StyleResolver.effective` | Triase pemilik; hapus yang mati, beri test bila masih kontrak. |
| CG-04 | Fitur yang dihapus sudah punya guard | `autooffice.pdf` dijaga `test_import_contracts.py:17` dan `test_cli.py:360`; Mermaid/office/pdf path dijaga `check_removed_features.py`; font Jakarta dijaga test packaging dan `test_pptx_fonts.py`; highlight dijaga `test_style_parity.py:225-264` | Pertahankan guard; hapus hanya duplikat `DU-01`. |
| CG-05 | Tidak ada API publik kontrak yang tanpa nama test | Pencocokan nama simbol publik kontrak ke test: 0 tanpa mention. Tiga helper privat (`_buffer_for`, `_start_language`, `_measure_text_block`) dan dua tipe (`DeckRenderer`, `OverflowFinding`) tidak disebut namanya, tetapi diuji lewat pemanggil dan field. | Tidak ada aksi; ukur branch coverage pada fase berikutnya. |
| CG-06 | Template struktur yang dihapus tidak punya guard negatif | `approval.md` dan `statement.md` dihapus dari data structure; tidak ada referensi di `src/` atau `tests/` | Risiko rendah; tidak perlu test baru kecuali template akan dikembalikan. |

## 8. Runtime

Total suite 207,12 detik untuk 3.834 test. Sembilan test melewati 2 detik dan
menyumbang 33,62 detik (16,2%). Delapan test bertanda `slow` dikecualikan
default.

| ID | Test | Detik | Catatan |
| --- | --- | ---: | --- |
| RT-01 | `tests/tools/test_export_archive.py::test_export_without_upload_does_not_call_gh` | 7,22 | Menjalankan alur export dan banyak subprocess git |
| RT-02 | `tests/acceptance/test_document_structures.py::test_thesis_structure_has_front_matter_lists_and_chapter_captions` | 6,62 | Build DOCX penuh |
| RT-03 | `tests/property/test_chart_properties.py::test_bar_and_line_accept_one_to_four_series` | 4,38 | Hypothesis |
| RT-04 | `tests/tools/test_removed_features.py::test_repository_is_clean` | 3,51 | Memindai seluruh repo |
| RT-05 | `tests/acceptance/test_document_structures.py::test_assignment_structure_is_compact_without_toc` | 3,24 | Build DOCX penuh |
| RT-06 | `tests/deck/media/test_plantuml_security.py::test_timeout_terminates_child_process_tree` | 2,28 | Menunggu timeout proses nyata |
| RT-07 | `tests/acceptance/test_document_structures.py::test_proposal_structure_has_toc_without_lists_and_arabic_numbering` | 2,27 | Build DOCX penuh |
| RT-08 | `tests/agent_eval/test_agent_contract.py::test_source_has_no_forbidden_office_or_pdf_imports` | 2,08 | Memindai seluruh `src/` |
| RT-09 | `tests/cli/test_deck_build_errors.py::test_build_deck_sync_reports_review_directory_file` | 2,02 | Build deck dan filesystem |

Tiga test acceptance (RT-02, RT-05, RT-07) membangun dokumen penuh dan
mendominasi anggaran. Kandidat optimasi: fixture build session-scoped atau
tandai `integration` tanpa mengubah cakupan. RT-01 dan RT-04 adalah kandidat
`slow`/manual, bukan test unit harian.

## 9. 20 test yang disarankan dihapus

Semua baris adalah rekomendasi, bukan perubahan. Tidak ada test yang dihapus
pada audit ini.

| ID | Test | Alasan | Bukti |
| --- | --- | --- | --- |
| D-01 | `tests/deck/render/pptx/test_notes_edges.py::test_notes_key_returns_none_without_notes_slide` | `notes_key` 0 referensi produksi | OR-03 |
| D-02 | `...::test_notes_key_returns_none_without_placeholder` | Sama; helper test-only | OR-03 |
| D-03 | `...::test_notes_key_falls_back_to_slide_namespace` | Sama; produksi memakai `set_keyed_shape` | OR-03 |
| D-04 | `...::test_notes_key_reads_keyed_placeholder` | Sama; membaca key yang ditulis helper lain | OR-03 |
| D-05 | `...::test_notes_key_prefers_existing_shape_key` | Sama; tidak ada pemanggil | OR-03 |
| D-06 | `tests/deck/render/pptx/test_shapes_edges.py::test_sequence_normalizes_sequences_and_rejects_scalars` | `sequence` 0 pemanggil; logika inline | OR-04 |
| D-07 | `...::test_configure_text_frame_sets_wrap_size_anchor_and_margins` | `configure_text_frame` 0 pemanggil; properti ditulis ulang di 2 tempat | OR-05 |
| D-08 | `tests/deck/layout/test_plan.py::test_clean_plan_passes_assert_no_overflow` | Menguji `assert_no_overflow` yang mati; assertion `plan_overflow_keys == ()` dapat dipindah | OR-06 |
| D-09 | `tests/deck/layout/test_plan.py::test_assert_no_overflow_retains_findings_context` | Menguji helper mati; konteks findings sudah diuji `test_plan.py:200-224` | OR-06 |
| D-10 | `tests/design/test_contrast.py::test_contrast_meets_exact_boundary_only_when_reached` | Seluruh badan menguji `meets_contrast`; `maximum == 21.0` sudah ada di `test_contrast_ratio_extremes_and_symmetry` | OR-02 |
| D-11 | `tests/test_import_contracts.py::test_pdf_module_is_removed` | Duplikat identik dengan `test_cli.py:360` | DU-01 |
| D-12 | `tests/docx/test_pipeline.py::test_validate_stage_order_rejects_swapped_order` | Duplikat input dan panggilan; versi edges lebih kuat | DU-02 |
| D-13 | `tests/deck/media/test_plantuml_security.py::test_plantuml_version_truncated_output_is_rejected` | Duplikat identik | DU-03 |
| D-14 | `tests/deck/media/test_plantuml_security.py::test_plantuml_version_timeout_is_reported` | Duplikat dan lebih lemah (tanpa assert kode) | DU-04 |
| D-15 | `tests/design/test_contrast.py::test_chart_series_meets_wcag_non_text_contrast` | Duplikat invariant yang sama di `test_colors.py:76` | DU-05 |
| D-16 | `tests/docx/test_stages_captions.py::test_caption_stage_metadata` | Badan identik dengan dua test stage lain; gabung parametrize | DU-06 |
| D-17 | `tests/docx/test_stages_code.py::test_code_stage_metadata` | Sama; hanya data berbeda | DU-06 |
| D-18 | `tests/docx/test_validate_captions.py::test_validate_stage_metadata` | Sama; gabung parametrize | DU-06 |
| D-19 | `tests/docx/test_stages_captions.py::test_non_target_part_bytes_identical` | Badan identik dengan versi code; gabung parametrize | DU-07 |
| D-20 | `tests/docx/test_stages_code.py::test_non_target_part_bytes_identical` | Sama; satu test parametrize cukup untuk dua stage | DU-07 |

D-16 sampai D-20 adalah "hapus setelah digabung". Jumlah test turun, cakupan
perilaku tidak turun.

## 10. 10 test yang perlu diperbarui

| ID | Test | Perubahan | Alasan |
| --- | --- | --- | --- |
| U-01 | `tests/deck/copy/test_rules.py::test_sentence_length_accepts_exactly_25_words` | Tambah batas 26 kata dan assert tidak ada violation pada 25 | Menutup boundary `max_words` |
| U-02 | `...::test_sentence_length_warns_above_25_words` | Assert `message` dan `offset` untuk satu kalimat panjang | 19 mutant aritmetika offset dan 1 offset awal bertahan |
| U-03 | `...::test_sentence_length_honors_configured_max_words` | Pakai teks dua kalimat dengan indentasi dan assert dua offset | Menutup `continue`/loop dan offset `start + leading` |
| U-04 | `tests/deck/copy/test_transcript.py::test_section_rejects_non_positive_duration` | Tambah duration 1 diterima, 0 dan -1 ditolak | Mutant `<= 0` menjadi `== 0` dan `<= 1` bertahan |
| U-05 | `tests/deck/copy/test_transcript.py::test_transcript_ir_iter_len_and_section_lookup` | Assert default `indonesian.line == 0`, `section.heading_line == 0`, dan imutabilitas dataclass | 3 mutant default dan 6 mutant frozen/slots bertahan |
| U-06 | `tests/deck/layout/test_slots.py::test_optional_slot_is_placed_in_row_order` | Ganti `assign_slide_blocks` dengan `validate_slide` | Alias tidak dipakai produksi |
| U-07 | `tests/deck/layout/test_registry.py::test_discovery_sorts_by_layout_id_not_module_name` | Hapus assertion `preset_layouts`; sisakan `discover_layouts`, `layout_registry`, `layout_names` | Alias tidak dipakai produksi |
| U-08 | `tests/test_import_contracts.py::test_import_contracts_respected` | Cari `lint-imports` di `Path(sys.executable).parent` sebelum `shutil.which`, atau skip dengan alasan eksplisit | Gagal saat `lint-imports` tidak ada di `PATH` |
| U-09 | `tests/design/test_themes.py::test_only_two_product_themes_exist` | Hapus `theme_names()`; bandingkan `load_themes()["themes"]` | Wrapper tidak dipakai produksi |
| U-10 | `tests/docx/test_docx_config.py::test_data_root_uses_package_not_cwd` | Bandingkan dengan `paths.PACKAGE_ROOT / "data"` | Wrapper `package_root()` tidak dipakai produksi |

## 11. Allowlist

Temuan berikut sengaja tidak dihitung sebagai yatim atau basi.

| Area | Alasan | Pemilik tinjauan |
| --- | --- | --- |
| `tests/docx/test_api_removed.py` | Guard negatif: memastikan API dan alias yang dihapus tidak kembali | DOCX owner |
| `tests/docx/test_style_parity.py` (`RETIRED_STYLES`) | Guard negatif untuk 12 style pensiun | DOCX owner |
| `tests/test_import_contracts.py` dan `tests/cli/test_cli.py` | Guard `autooffice.pdf`; satu duplikat dihapus, satu guard dipertahankan | integration |
| `tests/tools/test_removed_features.py` | Test checker, bukan test fitur yang dihapus | tools |
| `plan_slide`, `build_layout_plan` | API kontrak di `docs/contracts/layout-spec.md` | deck layout |
| `DeckRenderer` `deck/render/protocol.py:64` | Protokol kontrak di `docs/contracts/pptx-renderer.md`, dipakai lewat implementasi | deck render |
| `FONT_FAMILY`, `FONT_LICENSE`, `ASSET_FILES` | Konstanta kontrak packaging dan agent contract | design/packaging |
| Modul `deck/layout/presets/*` | Dimuat dinamis oleh registry, bukan import statis | deck layout |
| `_CountingReadFile.seekable` | Dipanggil `zipfile` secara dinamis, bukan lewat `Attribute` di `src/` | common |
| Test dengan `pytest.skip` PlantUML/Java/symlink | Skip bersyarat environment, bukan test mati | media/cli |

## 12. Batasan

- **Reachability statis** tidak melihat `getattr`, registry berbasis string,
  plugin dinamis, atau protokol yang dipanggil library. Kandidat yatim
  diperiksa manual; `seekable` dan `DeckRenderer` masuk allowlist.
- **Resolusi test** hanya menghitung panggilan langsung dan akses atribut
  `module.simbol`. Test yang memakai fixture atau objek hasil fungsi tidak
  diatribusikan ke simbol di dalamnya. Angka 32 adalah batas bawah.
- **Baseline `test_only_symbols` 41** berasal dari audit sebelumnya dengan
  definisi yang tidak terdokumentasi. Metode ini menemukan 15 simbol test-only
  dan 49 simbol 0 referensi. Selisih tidak boleh dibaca sebagai perbaikan tanpa
  mengukur ulang dengan definisi yang sama.
- **Duplikat** dinormalisasi dengan membuang nama dan konstanta. Test
  table-driven yang sah ikut masuk klaster; 12,15% adalah kandidat review,
  bukan jumlah duplikat final. Hanya 5 pasangan yang dikonfirmasi manual.
- **Mutation testing** hanya 3 modul dan 115 mutant. Modul DOCX kritis, CLI, dan
  Google belum diukur. Skor tidak boleh digeneralisasi ke seluruh repo.
- **Klasifikasi mutant** dilakukan manual. Mutan anotasi `TranscriptSection |
  None` dianggap ekuivalen karena tidak dievaluasi saat test memanggil API.
  Mutan `frozen`/`slots` dianggap gap karena kontrak imutabilitas tidak diuji.
- **Tidak ada coverage run** pada audit ini. Peta kontrak ke test memakai nama
  simbol, bukan branch coverage, sehingga `uncovered_contracts = 0` berarti
  "tidak ada kontrak tanpa mention test", bukan "semua branch tercakup".
- **Runtime** diukur pada satu mesin Windows, Python 3.15.2, pytest 9.2.0.
  Durasi adalah waktu `call`, bukan wall clock per berkas. Suite `slow`
  dikecualikan sesuai `pytest.ini`.
- **Golden** tidak diregenerasi. `stale_goldens = 1` hanya metadata hash;
  seluruh test golden lulus terhadap fixture saat ini. Perubahan fixture butuh
  pemilik tunggal.
- **Tidak ada test yang dihapus atau diubah**. Daftar D-01 sampai D-20 dan U-01
  sampai U-10 adalah rekomendasi untuk lane 3c/3d.

## 13. Perintah reproduksi

Suite dan durasi:

```bash
python -m pytest -q -p no:cacheprovider --durations=20
```

Jalankan dari environment yang memasang extra `dev` dan pastikan direktori
`Scripts` venv ada di `PATH` agar `lint-imports` ditemukan.

Jumlah koleksi dan marker `slow`:

```bash
python -m pytest --collect-only -q -p no:cacheprovider
python -m pytest --collect-only -q -m slow -p no:cacheprovider
```

Checker test statis:

```bash
python tools/quality/check_tests.py tests
```

Sapuan pola basi:

```bash
grep -rn --include='*.py' -w 'read_part\|write_part\|meets_contrast\|notes_key\|preset_layouts' src
git log --all --oneline -S'fence_opening'
git log --all --oneline -S'caption_mode'
```

Golden:

```bash
python -c "import hashlib,pathlib; p=pathlib.Path('tests/fixtures/golden/laporan-baseline.docx'); print(p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())"
```

Mutation tiga modul (konfigurasi sementara di luar repo, modul disalin ke
workspace terpisah agar `src/` tidak berubah):

```toml
[cosmic-ray]
module-path = "src/autooffice/deck/copy/rules/sentence_length.py"
timeout = 60.0
excluded-modules = []
test-command = "python -m pytest -q -p no:cacheprovider tests/deck/copy/test_rules.py"

[cosmic-ray.distributor]
name = "local"
```

```bash
cosmic-ray init mut-sentence.toml .mutation/sentence.sqlite
cosmic-ray exec mut-sentence.toml .mutation/sentence.sqlite
cosmic-ray dump .mutation/sentence.sqlite
```

Modul lain memakai pola yang sama dengan test command
`tests/deck/copy/test_transcript.py` untuk `deck/transcript/model.py` dan
`tests/deck/copy/test_rules.py` untuk `deck/copy/rules/dash.py`.
