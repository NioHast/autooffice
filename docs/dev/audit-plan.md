# Rencana Audit DOCX

- Status: aktif; dokumen ini mengikat pelaksanaan audit.
- Tanggal: 2026-11-17.
- Basis: `eb944ec` (merge 13 perbaikan bug DOCX).
- Pemilik keputusan: DOCX owner.
- Bukan: refactor, daftar keluhan, atau janji bahwa semua temuan diperbaiki.
- Rujukan: [roadmap-simplification.md](roadmap-simplification.md), [ADR 0019](../decisions/0019-reference-docx-as-single-visual-source.md), dan [kontrak DOCX](../contracts/docx.md).

## Daftar Isi

- [Tujuan dan posisi](#1-tujuan-dan-posisi)
- [Sembilan rubrik](#2-sembilan-rubrik)
- [Sub-rubrik 1b: invarian](#3-sub-rubrik-1b-invarian)
- [Enam lane audit](#4-enam-lane-audit)
- [Fase 1b: audit test](#5-fase-1b-audit-test)
- [Delapan checker baru + lane-contracts](#6-delapan-checker-baru--lane-contracts)
- [Baseline](#7-baseline)
- [Aturan keputusan](#8-aturan-keputusan)
- [Urutan dan batas paralel](#9-urutan-dan-batas-paralel)
- [Yang tidak bisa diotomatiskan](#10-yang-tidak-bisa-diotomatiskan)

## 1. Tujuan dan posisi

Audit adalah input keputusan, bukan daftar keluhan. Setiap temuan wajib punya satu keputusan di bagian 8 dan satu bukti yang bisa dijalankan ulang. Temuan tanpa bukti dicatat sebagai pertanyaan terbuka, bukan temuan.

- Dijalankan setelah empat lane bug DOCX merge di `eb944ec` dan sebelum fase 3c membubarkan `format.yaml`. Bukan gate rilis; gate harian tetap `uv run python tools/quality/gate.py`.

| Area | Path | Perlakuan |
| --- | --- | --- |
| Inti | `document.py`, `pipeline.py`, `assets.py`, `paths.py`, `command.py`, `metadata.py`, `errors.py` | Audit penuh sembilan rubrik. |
| Package, stages, terms | `package/**`, `stages/**`, `terms/**` | Audit penuh; fokus mutasi XML, urutan, dan invarian. |
| Config dan markdown | `config/**`, `markdown/**` | Audit penuh; fokus nilai ganda, key usang, dan kompleksitas. |
| Adeu | `adeu/**` | Ringan: `Mati`, `1b`, dan kontrak entry/exit. |
| Di luar scope | `deck/**`, `google/slides.py` | Dikecualikan atas keputusan pemilik. |

Snapshot `eb944ec`: 63 berkas Python, 27.834 baris. LOC = jumlah baris berkas, bukan SLOC.

## 2. Sembilan rubrik

Sembilan rubrik disusun 3×3. Rubrik adalah pertanyaan diagnostik, bukan skor. Satu temuan boleh menyentuh beberapa rubrik; tulis satu rubrik utama dan rubrik sekunder.

| Isi dan perilaku | Nilai dan tampilan | Bentuk dan kecepatan |
| --- | --- | --- |
| Salah | Dobel | Kusut |
| Mati | Timpa | Lambat |
| Usang | Berlapis | Lemah |

| Rubrik | Pertanyaan | Yang dicari | Detektor | Bukti yang diterima |
| --- | --- | --- | --- | --- |
| Salah | Apakah perilaku berbeda dari kontrak? | Bug logika, error path salah, output menyimpang. | Repro manual dan test kontrak. | Perintah repro yang dijalankan; gagal sebelum perbaikan, lulus sesudahnya. |
| Mati | Apakah simbol ini bisa dicapai dari entry point? | Dead code, test-only, import yatim. | `check_dead_code`. | Jalur reachability dari entry point; `grep -R <nama> src/` kosong. |
| Usang | Apakah ini peninggalan yang sudah digantikan? | Alias, stage, key, dan path lama. | Indeks ADR dan `check_no_legacy`. | Nomor ADR yang menggantikan dan path pengganti. |
| Dobel | Apakah satu nilai punya lebih dari satu pemilik? | Style, numbering, geometri, dan default ganda. | `check_value_ownership`. | Inventaris kode, config, dan reference: nilai, pemilik, file:baris. |
| Timpa | Apakah nilai ditulis langsung, bukan lewat style? | Direct formatting pada konten. | `check_style_overwrite`. | file:baris dan properti, mis. `w:jc` atau `w:sz`. |
| Berlapis | Apakah ada sumber atau derivasi berlebih? | Artefak antara ganda, derivasi paralel. | `check_artifact_graph`. | Graf artefak dan hasil uji kausal. |
| Kusut | Apakah fungsi terlalu besar untuk diubah aman? | Fungsi panjang, bercabang, berderajat tinggi. | `check_complexity` dan `lint-imports`. | Statement, effective lines, branches, depth, params, dan kouplings. |
| Lambat | Apakah biaya tumbuh superlinear? | O(n²), parse berulang, render ganda. | `check_scalability`. | Waktu 1×/2×/4× dan profil. |
| Lemah | Apakah test bisa gagal saat perilaku rusak? | Tautologi, duplikat, test mahal. | `check_test_strength` dan `check_tests`. | Mutation score, rasio duplikasi, runtime. |

**Definisi:** **Salah** = bug/perilaku keliru, bukti repro dieksekusi. **Mati** = dead code/test-only, bukti reachability + grep kosong di `src/`. **Usang** = legacy, bukti ADR.
**Dobel** = nilai >1 pemilik, bukti inventaris. **Timpa** = direct formatting, bukti file:baris + properti. **Berlapis** = sumber/derivasi berlebih, bukti graf + uji kausal.
**Kusut** = fungsi besar, bukti statement + effective lines + cabang + depth + params + kouplings. **Lambat** = superlinear, bukti 1×/2×/4× + profil. **Lemah** = test tidak bisa gagal, bukti mutation score + duplikasi + runtime.

## 3. Sub-rubrik 1b: invarian

Rubrik 1–9 menilai bentuk dan nilai. Sub-rubrik 1b menilai apakah setiap mutasi menjaga janji dokumen. Setiap fungsi yang memutasi dokumen wajib mendeklarasikan minimal satu invarian.

| Invarian | Arti | Contoh pelanggaran | Bukti minimal |
| --- | --- | --- | --- |
| `idempotent` | Dijalankan dua kali menghasilkan keadaan yang sama. | Nomor ganda atau bookmark bertambah. | Dua run; diff C14N kosong. |
| `scope_preserved` | Hanya part atau rentang target yang berubah. | Footer ikut berubah saat memformat body. | Hash part non-target sebelum dan sesudah. |
| `tolerant` | Struktur asing atau hilang dilewati dengan warning. | Exception saat DOCX tidak punya styles. | Fixture tanpa part; error domain atau warning. |
| `unique_ids` | ID bookmark, `w:id`, `docPr@id`, dan relationship unik. | Dua `w:id` sama setelah numbering. | Scan ID dan hitung duplikat. |
| `content_preserved` | Teks terlihat tidak berubah selain transformasi target. | Apply istilah menghapus teks. | Digest teks sebelum dan sesudah. |
| `deterministic` | Input sama menghasilkan output sama. | Urutan `set` atau `dict` bocor ke XML. | Dua build; sha256 sama. |
| `atomic` | Kegagalan tidak meninggalkan state atau output separuh. | Save parsial saat stage gagal. | Suntik kegagalan; hash input tidak berubah. |

Registry tunggal akan berada di `src/autooffice/docx/invariants.py` pada lane invarian:

```text
INVARIANTS = {
  "autooffice.docx.<module>.<fungsi>": {"idempotent", "atomic"},
}
```

1. Kunci = `module.fungsi`; rename wajib mengubah kunci; nilai tidak kosong dan hanya dari tujuh nama di atas.
2. Semua mutator `package/`, `run`/`apply` stage, `terms.apply`, dan `adeu.reconcile` wajib terdaftar.
3. Setiap pasangan wajib punya test `@pytest.mark.invariant("<nama>")` di `pytest.ini` yang harus gagal pada mutasi. Gate `invariants` dan marker `@pytest.mark.invariant` belum ada; target lane invarian. Rencananya gate menjalankan `check_invariants` lalu `pytest -m invariant` dan gagal pada mutator tanpa registry, kunci yatim, invarian tanpa test, atau marker tanpa pasangan.

## 4. Enam lane audit

Pembagian lane berbasis file, bukan selera. Satu lane = satu auditor = satu branch. Total cakupan 27.834 LOC dalam 63 berkas.

| Lane | Area | File | LOC |
| --- | --- | --- | --- |
| A | Inti dan kontrak | `document.py`, `pipeline.py`, `command.py`, `metadata.py`, `paths.py`, `assets.py`, `errors.py`, `__init__.py`, `stages/__init__.py` | 2.557 |
| B | Package OOXML | `package.py`, `io.py`, `xml.py`, `names.py`, `bookmarks.py`, `fields.py`, `sections.py`, `page.py`, `styles.py` | 5.804 |
| C | Package isi dan layout | `paragraphs.py`, `runs.py`, `layout.py`, `tables.py`, `captions.py`, `numbering.py`, `heading_numbering.py`, `native_numbering.py`, `package/__init__.py` | 4.629 |
| D | Stages isi dan terms | `pandoc.py`, `plantuml.py`, `code.py`, `normalize.py`, `front_matter.py`, `sections.py`, `validate.py`, `stages/terms.py`, `terms/**` | 5.099 |
| E | Stages tata letak | `style_reference.py`, `lists.py`, `captions.py`, `numbering.py`, `page_numbers.py`, `toc.py`, `blank_lines.py`, `equations.py` | 4.222 |
| F | Config, Markdown, Adeu | `config/**` (2.630), `markdown/**` (876), `adeu/**` (2.017) | 5.523 |
| Total | 6 lane | 63 berkas | 27.834 |

Setiap auditor wajib mengisi sembilan kolom rubrik. Sel kosong tidak valid. Isi `temuan:<ID>` bila ada, atau tulis `tidak ada temuan`; `tidak berlaku` hanya boleh dipakai dengan alasan eksplisit dan persetujuan pemilik.

| Lane | Salah | Mati | Usang | Dobel | Timpa | Berlapis | Kusut | Lambat | Lemah |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib |
| B | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib |
| C | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib |
| D | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib |
| E | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib |
| F | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib | wajib |

Temuan akan disimpan di `docs/dev/audit/findings-<lane>.md`; berkas itu belum dibuat. Kolom wajib: ID (`<lane>-<nn>`), rubrik, severity, lokasi, bukti, keputusan, pemilik, dan fase.

### Ringkasan kontrak lane

Kontrak lengkap ada di `docs/dev/lanes/` dengan format wajib
[`_template.md`](lanes/_template.md) dan aturan
[aturan 18](agent-rules.md#18-kontrak-lane-ditulis-sebelum-kode); tabel berikut
adalah ringkasan, bukan lane audit A–F.

| Lane | Jaminan perilaku | Kasus negatif wajib | Kepemilikan | Kontrak |
| --- | --- | --- | --- | --- |
| E-05 tabel header-only | Tabel header-only dengan caption bawah diterima; tabel normal tetap divalidasi; caption bawah tidak menggandakan caption. | Header-only + caption bawah; header-only tanpa caption; tabel normal + caption bawah; dua tabel berurutan; caption di dalam sel tabel. | `src/autooffice/docx/stages/validate.py`, `tests/docx/test_validate_captions.py` | [e05-tabel-header-only.md](lanes/e05-tabel-header-only.md) |
| B-11 mutation gaps | Test menangkap fallback header `[]`, warna caption `FF0000`, dan margin kiri sel `0`; tidak ada survivor. | Header baris tabel; warna caption `FF0000`; margin kiri sel `0`; fixture tanpa properti; assertion precondition gagal. | `tests/docx/test_tables.py`, `tests/docx/test_stages_captions.py`, `src/autooffice/docx/package/tables.py`, `src/autooffice/docx/package/captions.py` | [b11-mutation-gaps.md](lanes/b11-mutation-gaps.md) |
| bug museum (berikutnya) | Setiap bug audit punya test fix-sensitive. | Perbaikan dibalik → test gagal. | `tests/docx/test_validate_captions.py`, `tests/docx/test_tables.py`, `tests/docx/test_stages_captions.py` | belum ditulis |
| gate-wiring | Satu pemilik wiring gate: `tools/quality/gate.py`, `tests/tools/test_quality_tools.py`, `docs/dev/quality-gates.md`, dan `tools/README.md` berubah dalam satu lane. | Perubahan wiring dari dua lane bersamaan, atau checker baru tanpa entri gate. | `tools/quality/gate.py`, `tests/tools/test_quality_tools.py`, `docs/dev/quality-gates.md`, `tools/README.md` | [gate-wiring.md](lanes/gate-wiring.md) |
| checker statis (berikutnya) | Checker statis deterministik, offline, read-only, dan memakai exit code 0/1/2; baseline hilang atau scope tidak cocok = gagal. | Baseline hilang, scope tidak cocok, exit code di luar 0/1/2. | `tools/quality/check_dead_code.py`, `tools/quality/check_artifact_graph.py`, `tools/quality/check_complexity.py`, `tools/quality/check_invariants.py`; bergantung pada `gate-wiring` | belum ditulis |
| checker nilai (berikutnya) | Checker nilai membaca `tools/quality/baseline.json`; metrik memburuk = gagal; exit code 0/1/2. | Baseline hilang, scope tidak cocok, metrik naik, exit code di luar 0/1/2. | `tools/quality/check_value_ownership.py`, `tools/quality/check_style_overwrite.py`, `tools/quality/check_test_strength.py`, `tools/quality/check_scalability.py`, `tools/quality/baseline.json`; bergantung pada `gate-wiring` | belum ditulis |
| 3c-3d (berikutnya) | Satu nilai satu sumber; menghapus `stages/style_reference.py` tidak mengubah output. | Output berubah setelah `src/autooffice/docx/stages/style_reference.py` dihapus; nilai yang sama masih punya dua pemilik. | `src/autooffice/docx/data/formats/undip-msi/reference.docx`, `src/autooffice/docx/data/formats/undip-msi/format.yaml`, `src/autooffice/docx/stages/style_reference.py` | belum ditulis |

Kolom `Jaminan perilaku` adalah ringkasan perilaku, bukan nama registry invarian
di §3.

#### Status lane yang sudah dikerjakan

Tabel ini mencatat commit dan commit merge, bukan jaminan perilaku atau status
bug. Lane yang belum merge tidak diklaim sebagai bukti aturan kontrak.

| Lane | Commit / lokasi | Commit merge | Catatan |
| --- | --- | --- | --- |
| config | `debc658` | `main @ ae931db` | sudah di `main` |
| list-order | `32861c2` | `main @ c120a04` | sudah di `main` |
| atomic | `8867827` | `main @ 1801fce` | sudah di `main` |
| caption | branch `fix/caption-prefix` | `main @ e4ea219` | sudah di `main` |
| terms | `ab40e04` | `main @ 0d95bc4` | sudah di `main` |

Lane berikutnya tidak boleh mulai sebelum kontraknya ditulis. Perubahan kontrak di tengah lane membatalkan review yang sedang berjalan; kontrak yang berubah wajib ditulis ulang dan direview sebelum pekerjaan dilanjutkan.

## 5. Fase 1b: audit test

Audit test dijalankan di gelombang 2 oleh satu lane khusus. Tujuannya menemukan test yang tidak memberi sinyal, bukan menambah jumlah test. Keluaran wajib: `docs/dev/test-audit.md` dan pembaruan baseline.

| Dimensi | Pertanyaan | Metode | Metrik |
| --- | --- | --- | --- |
| Yatim | Apakah test mengimpor simbol yang sudah tidak ada? | `pytest --collect-only`, grep import, bandingkan dengan `src/`. | `orphan_tests` |
| Basi | Apakah fixture atau golden mewakili output sekarang? | Regenerasi di workspace terpisah lalu bandingkan hash. | `stale_goldens` |
| Duplikat | Apakah perilaku sama diuji berulang di level berbeda? | Normalisasi AST test dan kemiripan badan test. | `duplicate_test_ratio` |
| Lemah | Apakah assertion tidak bisa gagal? | `check_tests` dan mutation score modul kritis. | `mutation_score` |
| Cakupan hilang | Apakah kontrak publik tanpa test? | Peta `docs/contracts/docx.md` ke test dan branch coverage. | `uncovered_contracts` |
| Runtime | Test mana yang mahal dan apakah tumbuh? | Durasi per test dari JUnit XML; bandingkan baseline. | `test_runtime_seconds` |

1. Guard negatif seperti `test_api_removed.py` bukan test yatim; masukkan ke allowlist dengan alasan. Jangan hapus test saat audit; tandai `orphan`, `stale`, `duplicate`, atau `weak`, lalu putuskan di bagian 8.
2. Golden hanya diregenerasi dengan flag eksplisit dan satu pemilik, sesuai batas fisik di bagian 9. Runtime diukur pada mesin dan commit yang sama dengan baseline, memakai suite default `pytest -q` tanpa `slow`.

## 6. Delapan checker baru + lane-contracts

Delapan checker baru dan `lane-contracts` berada di `tools/quality/` dan menjadi langkah gate. Baru `check_lane_contracts.py` yang ada; delapan checker baru lainnya belum ada dan dibuat di gelombang 2. Semua blocking, read-only, offline, dan memakai exit code 0/1/2 seperti checker lama.

| Rubrik | Checker | File | Gate step | Data masukan | Gagal bila |
| --- | --- | --- | --- | --- | --- |
| Mati | `check_dead_code` | `tools/quality/check_dead_code.py` | `dead-code` | Graf impor dan daftar entry point | Simbol tidak terjangkau dan grep di `src/` kosong, di luar allowlist. |
| Dobel | `check_value_ownership` | `tools/quality/check_value_ownership.py` | `value-ownership` | `tools/quality/value_ownership.yaml` | Satu nilai punya dua pemilik, atau key tanpa pemilik dan fase. |
| Timpa | `check_style_overwrite` | `tools/quality/check_style_overwrite.py` | `style-overwrite` | AST `src/autooffice/docx` dan allowlist | Setter properti tampilan baru di luar allowlist beralasan. |
| Berlapis | `check_artifact_graph` | `tools/quality/check_artifact_graph.py` | `artifact-graph` | `tools/quality/artifact_graph.json` dan metadata stage | Siklus, artefak tanpa konsumen, atau dua derivasi untuk artefak yang sama. |
| Kusut | `check_complexity` | `tools/quality/check_complexity.py` | `complexity` | AST dan `baseline.json` | Default: statements >50, effective lines >80, branches >10, depth >4, atau params >5. Hard ceiling: statements >80 atau branches >12. |
| Lambat | `check_scalability` | `tools/quality/check_scalability.py` | `scalability` | `tools/quality/scalability.json` | Eksponen pertumbuhan >1,2 pada beban 1×/2×/4×. |
| Lemah | `check_test_strength` | `tools/quality/check_test_strength.py` | `test-strength` | Mutation report, duplikasi, dan runtime | Mutation score atau duplikasi memburuk; runtime > baseline +10%. |
| 1b | `check_invariants` | `tools/quality/check_invariants.py` | `invariants` | Registry dan marker test | Mutator tanpa registry, invarian tanpa test, atau kunci yatim. |

Ambang `check_complexity`:

```json
{"default": {"statements": 50, "effective_lines": 80, "branches": 10, "depth": 4, "params": 5}, "hard_ceiling": {"statements": 80, "branches": 12}}
```

- **Statement** = unit eksekusi; satu call 5 baris = 1 statement. Metrik primer karena mengukur kerapatan logika.
- **Effective lines** = baris non-kosong, non-komentar. Metrik sekunder untuk fungsi panjang karena literal/data.
- **Branches 10** dari McCabe/Ruff C901; **12** plafon keras. **Depth 4** dari Sonar; **params 5** dari Pylint. Kouplings tetap di `lint-imports` (`imports`) dan mypy.

| Fungsi | Baris | Baris efektif | Statement |
| --- | ---: | ---: | ---: |
| `load_format` | 181 | 170 | 37 |
| `insert_toc` | 155 | 143 | 94 |
| `parse_markdown_blocks` | 152 | 140 | 102 |
| `build_paragraph_model` | 132 | 116 | 12 |
| `normalize_layout` | 70 | 57 | 42 |

Kesimpulan: baris saja menyesatkan (`load_format` 37 statement tetapi 170 baris efektif); statement saja tidak cukup (`build_paragraph_model` hanya 12 statement karena kerja di helper).

Kalibrasi wajib sebelum baseline dikunci: jalankan Pylint pada 10 fungsi terbesar, bandingkan dengan counter AST kita, selisih harus 0 atau didokumentasikan. Ini langkah pertama implementasi `check_complexity`.

- `check_test_strength` berbeda dari `check_tests.py`: yang lama menolak pelanggaran statis keras; yang baru membaca artefak mutasi, duplikasi, dan runtime dari fase 1b.
- `check_dead_code` membaca import dinamis (`stages/__init__.py`, CLI lazy) sebagai entry edge. Temuan palsu diperbaiki dengan menambah entry point, bukan suppress nama.
- `check_style_overwrite` memakai allowlist berisi alasan dan `file:baris`; baseline 9 berkas.
- `check_scalability` membangun 250/500/1000 paragraf di `tmp_path`, mengambil median tiga run, lalu menghitung `log(t4/t1)/log(4)`.
- Semua checker membandingkan hasil dengan `tools/quality/baseline.json`; baseline hilang atau scope tidak cocok = gagal.

Urutan di gate: `format`, `lint`, `types`, `imports`, `tests`, `coverage-policy`, `lock`, `docs`, `test-quality`, `no-legacy`, `removed-features`, `python-style`, `identifiers`, `source-style`, `lane-contracts`, lalu `dead-code`, `value-ownership`, `style-overwrite`, `artifact-graph`, `complexity`, `invariants`, `test-strength`, `scalability`.

## 7. Baseline

Baseline disimpan di `tools/quality/baseline.json`. Bentuk awal:

```json
{
  "schema": 1, "commit": "eb944ec", "measured_at": "2026-11-17",
  "scope": "src/autooffice/docx",
  "metrics": {
    "functions_over_50_lines": 86, "functions_over_12_branches": 24,
    "display_property_writer_files": 9, "dead_symbols": 56, "test_only_symbols": 41,
    "test_files": 169, "test_functions": 2774, "docx_test_files": 45, "docx_test_functions": 883,
    "complexity": {"statements_over_50": null, "effective_lines_over_80": null, "branches_over_10": null, "depth_over_4": null, "params_over_5": null},
    "test_runtime_seconds": null, "duplicate_test_ratio": null,
    "mutation_score_docx_critical": null
  }
}
```

Angka `display_property_writer_files`, `dead_symbols`, dan `test_only_symbols` adalah warisan audit sebelumnya dan belum punya checker; checker mengukurnya ulang di fase 2. `functions_over_50_lines` dan `functions_over_12_branches` adalah metrik lama; gate complexity memakai statements + effective lines, jadi angka statements untuk 86 fungsi lama harus diukur ulang sebelum baseline dikunci dan tidak boleh ditebak.

| Key | Definisi | Awal | Asal |
| --- | --- | --- | --- |
| `functions_over_50_lines` | Fungsi atau method dengan `end_lineno - lineno + 1 > 50`. | 86 | terukur ulang; metrik lama |
| `functions_over_12_branches` | Jumlah fungsi dengan lebih dari 12 `if`, `for`, `while`, `try`, dan `except`. `match`, `ifexp`, dan `BoolOp` tidak dihitung. | 24 | terukur ulang; metrik lama |
| `complexity` | Fungsi yang melewati statements 50, effective lines 80, branches 10, depth 4, atau params 5. | null | belum diukur; wajib sebelum baseline dikunci |
| `display_property_writer_files` | Berkas yang menulis properti tampilan langsung di luar allowlist style. | 9 | warisan audit sebelumnya |
| `dead_symbols` | Simbol tidak terjangkau dari entry point dan tidak muncul di `src/`. | 56 | warisan audit sebelumnya |
| `test_only_symbols` | Simbol yang hanya dirujuk dari `tests/`. | 41 | warisan audit sebelumnya |
| `test_files`, `test_functions`, `docx_test_files`, `docx_test_functions` | Berkas test dan fungsi `test_*` statis, termasuk subdirektori `tests/docx/`. | 169, 2774, 45, 883 | terukur ulang |
| `mutation_score_docx_critical`, `test_runtime_seconds`, `duplicate_test_ratio` | Diisi fase 1b. | null | belum diukur |

1. **Hanya boleh turun.** Checker gagal bila nilai sekarang lebih besar dari baseline.
2. Penurunan dicatat di commit yang sama dengan perubahan kode, memuat commit, tanggal, dan perintah pengukuran.
3. Kenaikan hanya lewat ADR atau persetujuan tertulis pemilik. Pengecualian sementara di `tools/quality/baseline-exceptions.yaml`, maksimal 30 hari, dan dicetak gate.
4. Tidak ada skor gabungan; setiap metrik di-ratchet sendiri.
5. Pengukuran pada tree bersih di commit basis, bukan working tree kotor atau branch yang belum merge.
6. `null` berarti belum diukur; fase 1b wajib mengisi. Nilai `null` tidak memblokir gate, tetapi tidak boleh dipakai melewati audit.
7. Baseline wajib ada sebelum 3c. Checker gagal bila berkas hilang, scope tidak cocok, atau commit tidak terverifikasi.
8. Dilarang mengubah baseline agar gate hijau. Perubahan baseline adalah keputusan quality owner.

## 8. Aturan keputusan

Setiap temuan menerima tepat satu label. Label menentukan kapan pekerjaan dilakukan, bukan siapa yang benar.

| Temuan | Keputusan | Alasan |
| --- | --- | --- |
| Salah `high` dengan repro yang jalan | PERBAIKI SEKARANG | Output salah atau input didukung gagal. |
| Salah `medium` atau `low` di file 3c/3d | DI 3C-3D | Menumpang perubahan yang sudah dijadwalkan. |
| Salah `medium` atau `low` di luar file 3c/3d | SETELAH | Tidak menghalangi gate 3c. |
| Mati, kecuali file dijadwalkan 3c/3d | PERBAIKI SEKARANG | Dead code dan test-only tidak boleh diwariskan. |
| Mati di file yang akan dihapus 3c/3d | DI 3C-3D | Penghapusan menyatu dengan fase. |
| Usang dengan ADR pengganti | PERBAIKI SEKARANG | ADR sudah menetapkan pengganti. |
| Usang yang ADR-nya menunda penghapusan | DI 3C-3D | Ikuti fase di ADR. |
| Dobel | DI 3C-3D | Nilai dengan lebih dari satu sumber masuk daftar kerja 3c. |
| Timpa di jalur output | PERBAIKI SEKARANG | Direct formatting mengalahkan style. |
| Timpa terisolasi dan tidak terlihat | SETELAH | Tidak mengubah output pengguna. |
| Berlapis yang menghalangi uji kausal | PERBAIKI SEKARANG | Tanpa itu, bukti audit tidak sah. |
| Berlapis pada derived reference | DI 3C-3D | 3d menghapus derivasi. |
| Kusut yang menghalangi perbaikan `high` | PERBAIKI SEKARANG | Fungsi harus bisa diubah aman. |
| Kusut tanpa bug terkait | SETELAH | Biaya perbaikan lebih besar dari risiko. |
| Lambat >2× baseline atau >5 detik per halaman | PERBAIKI SEKARANG | Melewati anggaran pemakaian. |
| Lambat di bawah ambang | SETELAH | Catat di baseline dan profil. |
| Lemah yang menjaga bug `high` | PERBAIKI SEKARANG | Test harus bisa gagal. |
| Lemah berupa duplikat atau basi | DI 3C-3D | Dibersihkan bersama audit test. |
| 1b: mutator tanpa deklarasi | PERBAIKI SEKARANG | Deklarasi murah dan mengikat. |
| 1b: invarian tanpa test | DI 3C-3D | Butuh fixture dan mutation. |
| Temuan disengaja dan sesuai ADR/kontrak | TERIMA+DOKUMENTASI | Catat alasan dan pemilik. |

Ambang severity:
- `high` = output salah, data hilang, exception pada input yang didukung, atau invarian `content_preserved`, `unique_ids`, `atomic` dilanggar.
- `medium` = warning salah, duplikasi nilai, atau performa >2× baseline tanpa kehilangan data.
- `low` = bentuk kode, nama, duplikasi test, atau biaya perawatan.

`TERIMA+DOKUMENTASI` wajib menyebut ADR atau kontrak, pemilik, dan pemicu tinjau ulang. Temuan diterima tanpa itu dianggap belum diputuskan.

Gerbang sebelum 3c:

| # | Gerbang | Bukti | Pemilik |
| --- | --- | --- | --- |
| 1 | 13 bug merged dan gate hijau | `eb944ec` leluhur HEAD; `uv run python tools/quality/gate.py` exit 0. | integration |
| 2 | Setiap nilai visual punya satu pemilik yang disepakati dan tercatat | Inventaris `value_ownership` memuat pemilik yang disepakati; nilai dengan lebih dari satu sumber tercatat di daftar kerja 3c. | DOCX owner |
| 3 | Harness paritas hijau | `uv run pytest tests/docx/test_style_parity.py tests/docx/test_command.py tests/docx/test_tree_digest.py` exit 0. | test owner |
| 4 | Tidak ada bug `high` terbuka di file 3c | Query findings: 0 baris `high` pada `config/**` dan pemanggil `figure_numbering`. | auditor |
| 5 | Baseline tercatat | `tools/quality/baseline.json` ada, commit cocok, delapan checker baru membacanya, dan `lane-contracts` sudah ada. | quality owner |

Gerbang ini tidak menuntut pemindahan selesai. 3c adalah fase pemindahannya. Tiga sumber yang dipetakan: base `reference.docx`, nilai `format.yaml` lewat `stages/style_reference.py`, dan numbering `structure.yaml`. Yang disyaratkan hanya keputusan pemilik yang tercatat: siapa pemilik setiap nilai, dan nilai mana yang masih punya lebih dari satu sumber sehingga masuk daftar kerja 3c.

## 9. Urutan dan batas paralel

| Gelombang | Lane | Isi | Batas |
| --- | --- | --- | --- |
| 1 | 2 | dokumen, lists | 2 worker; berkas tidak tumpang tindih. |
| 2 | 4 | 1b, checker statis, checker nilai, 3a | 4 worker; berkas checker tidak boleh tumpang tindih. |
| 3–4 | 1 | 3c lalu 3d | Satu lane; tidak ada lane lain di `config/**` dan `stages/style_reference.py`. |
| 5 | 3 | kontrak pipeline, reference-tugas, dead code | 3 worker; berkas terpisah. |

**Pekerjaan di luar repo (bukan lane audit):** lane deck mengerjakan dokumen pengguna di luar repo. Pekerjaan itu tidak menghasilkan temuan audit dan tidak memakai slot worker audit.

- Lane checker statis: `check_dead_code`, `check_artifact_graph`, `check_complexity`, `check_invariants`. Lane checker nilai: `check_value_ownership`, `check_style_overwrite`, `check_test_strength`, `check_scalability`, plus baseline. Lane `gate-wiring` memiliki `tools/quality/gate.py`, `tests/tools/test_quality_tools.py`, `docs/dev/quality-gates.md`, dan `tools/README.md`; lane checker statis dan checker nilai bergantung pada `gate-wiring`. Delapan checker baru + `lane-contracts` menjadi langkah gate.
- 3c dan 3d satu lane karena menyentuh `config/**`, front matter, dan `stages/style_reference.py` yang sama. Gelombang 5 menutup `docs/contracts/docx.md`, menulis prosedur reference-tugas, dan menyapu dead code sisa.

Batas fisik yang tidak boleh diparalelkan:

| Sumber daya | Mengapa serial | Aturan |
| --- | --- | --- |
| `reference.docx` biner | Tidak bisa di-diff atau direview sebagai teks. | Satu pemilik; backup di luar repo; edit lalu ukur ulang paritas. |
| Golden fixture | Perubahan satu fixture memengaruhi banyak test. | Satu pemilik; regenerasi dengan flag eksplisit; lane lain read-only. |
| Word COM | Tidak dipakai repo atau gate (kontrak DOCX butir 11). | Hanya verifikasi manual pemilik; tidak di gate dan tidak paralel. |
| PlantUML | Proses Java eksternal dan cache bersama. | Satu render job; gate memakai fake; cache dikunci. |
| `tests/docx/test_stages_layout.py` | 1.126 baris, disentuh banyak lane. | Satu pemilik per gelombang; perubahan lain menunggu rebase. |

Batas worker audit: maksimal 2 di gelombang 1, 4 di gelombang 2, 1 di gelombang 3–4, dan 3 di gelombang 5. Menambah worker bukan cara mempercepat lane yang berbagi berkas.

## 10. Yang tidak bisa diotomatiskan

- **Apakah abstraksi ini perlu.** Hanya pemilik yang bisa memutuskan. Audit memberi biaya (LOC, call site, invarian), bukan vonis.
- **Kualitas nama.** `check_identifiers` hanya memeriksa bahasa. Nama yang tepat tetap keputusan reviewer.
- **Apakah test ini perlu.** Prinsip di [test-quality.md](test-quality.md) memandu, tetapi tidak ada metrik yang menggantikan keputusan pemilik.
- **Apakah lambatnya wajar.** Checker mendeteksi pertumbuhan superlinear; anggaran waktu absolut adalah keputusan produk.
- **Apakah tampilan ini benar.** `reference.docx` adalah biner dan Word COM tidak dipakai gate; kecocokan visual diverifikasi manual oleh pemilik.
