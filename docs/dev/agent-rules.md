# Aturan Agent

Halaman ini adalah checklist untuk agent yang mengubah AutoOffice. Setiap aturan
berasal dari kesalahan yang pernah terjadi dan dicatat di
[AUTO_OFFICE_EXECUTION_LOG.md](../../AUTO_OFFICE_EXECUTION_LOG.md). Ringkasan
invarian ada di [AGENTS.md](../../AGENTS.md); urutan langkah gate ada di
[quality-gates.md](quality-gates.md).

Aturan ini bukan pengganti gate. Sebelum commit, jalankan
`uv run python tools/quality/gate.py` dan pastikan seluruh langkah blocking lulus.

## Daftar isi

- [1. Jangan tinggalkan referensi ke fitur yang dihapus](#1-jangan-tinggalkan-referensi-ke-fitur-yang-dihapus)
- [2. Hapus kode mati setelah perubahan arsitektur](#2-hapus-kode-mati-setelah-perubahan-arsitektur)
- [3. Jangan percaya test hijau tanpa packaging atau wheel test](#3-jangan-percaya-test-hijau-tanpa-packaging-atau-wheel-test)
- [4. Cleanup harus sampai registry dan file, bukan hanya folder](#4-cleanup-harus-sampai-registry-dan-file-bukan-hanya-folder)
- [5. Jangan biarkan dokumen aktif menyebut perilaku lama](#5-jangan-biarkan-dokumen-aktif-menyebut-perilaku-lama)
- [6. Font dan aset harus punya hash dan divalidasi](#6-font-dan-aset-harus-punya-hash-dan-divalidasi)
- [7. Gate harus mendeteksi reintroduksi fitur yang dihapus](#7-gate-harus-mendeteksi-reintroduksi-fitur-yang-dihapus)
- [8. Jangan menambah dependency tanpa lock](#8-jangan-menambah-dependency-tanpa-lock)
- [9. Test harus menguji perilaku nyata, bukan mock yang selalu lulus](#9-test-harus-menguji-perilaku-nyata-bukan-mock-yang-selalu-lulus)
- [10. Jangan menulis nama fase, task, atau plan di kode dan dokumen aktif](#10-jangan-menulis-nama-fase-task-atau-plan-di-kode-dan-dokumen-aktif)
- [11. Jangan menambah fallback senyap untuk input wajib](#11-jangan-menambah-fallback-senyap-untuk-input-wajib)
- [12. Setiap perbaikan bug wajib punya test regresi](#12-setiap-perbaikan-bug-wajib-punya-test-regresi)
- [13. Verifikasi artefak final, bukan metadata build](#13-verifikasi-artefak-final-bukan-metadata-build)
- [14. Sinkronkan spec, token, dan template](#14-sinkronkan-spec-token-dan-template)
- [15. Validasi input tidak tepercaya pada batas yang benar-benar ada](#15-validasi-input-tidak-tepercaya-pada-batas-yang-benar-benar-ada)
- [16. Build gagal tidak boleh merusak sumber atau output lama](#16-build-gagal-tidak-boleh-merusak-sumber-atau-output-lama)
- [17. Jalankan gate penuh, bukan test subset](#17-jalankan-gate-penuh-bukan-test-subset)
- [18. Kontrak lane ditulis sebelum kode](#18-kontrak-lane-ditulis-sebelum-kode)

## 1. Jangan tinggalkan referensi ke fitur yang dihapus

- **Aturan:** Hapus nama package, path, entry point, import, dan dokumentasi
  fitur yang sudah dihapus. Docs, CLI, dan test tidak boleh menyebut fitur itu
  seolah masih aktif.
- **Alasan:** Setelah PDF/COM dihapus, docstring modul PDF masih menyebut
  adapter PowerShell; setelah rename package, 152 berkas package lama dan
  rujukan nama lama di docs serta test masih tersisa.
- **Ditegakkan oleh:** `tools/quality/check_removed_features.py` (langkah gate
  `removed-features`) dan `tools/quality/check_no_legacy.py` (langkah gate
  `no-legacy`), dengan test `tests/tools/test_removed_features.py` dan
  `tests/tools/test_no_legacy.py`.

## 2. Hapus kode mati setelah perubahan arsitektur

- **Aturan:** Setelah kontrak, entry point, atau pipeline berubah, hapus modul,
  helper, fallback, dan scaffolding yang tidak lagi dipanggil. Jangan
  mempertahankan shim agar test lama tetap lulus.
- **Alasan:** Nama preset lama, scaffolding lane, `CLI-LANE-*`, direktori tool
  pengembang lama, dan adapter PowerShell lama tetap hidup setelah arsitektur
  pengganti selesai; semuanya baru dihapus pada pembersihan lanjutan.
- **Ditegakkan oleh:** `tools/quality/check_no_legacy.py`,
  `tools/quality/check_removed_features.py`, dan
  `tests/packaging/test_autooffice_package.py::test_legacy_entry_point_and_package_are_removed`.

## 3. Jangan percaya test hijau tanpa packaging atau wheel test

- **Aturan:** Verifikasi entry point, package data, dan isi wheel secara
  terpisah dari test unit. Test unit yang hijau tidak membuktikan paket bisa
  dipasang atau dibangun.
- **Alasan:** Seluruh test unit bisa lulus sementara entry point, package data,
  dan isi wheel masih salah; verifikasi akhir memerlukan wheel 196 entri dengan
  0 entri package lama.
- **Ditegakkan oleh:** `tests/packaging/test_autooffice_package.py`,
  `tests/packaging/test_wheel_contents.py` (marker `slow`), dan `uv build` pada
  gate final.

## 4. Cleanup harus sampai registry dan file, bukan hanya folder

- **Aturan:** Hapus instalasi sampai ke registry, file font, cache, state, dan
  uninstaller. Hapus folder saja tidak cukup dan meninggalkan perilaku lama.
- **Alasan:** Penghapusan font membutuhkan 4 nilai registry HKCU, 4 TTF,
  `WM_FONTCHANGE`, dan enumerasi GDI 0 family; instalasi LibreOffice
  membutuhkan 2.037.820.221 byte dan 21.012 file plus registry, AppData, serta
  uninstaller.
- **Ditegakkan oleh:** bukti enumerasi di
  `AUTO_OFFICE_EXECUTION_LOG.md` dan
  `tools/quality/check_removed_features.py` untuk sisa direktori font,
  dependency, atau extra di repo.

## 5. Jangan biarkan dokumen aktif menyebut perilaku lama

- **Aturan:** Dokumentasi aktif hanya menjelaskan perilaku saat ini. Setelah
  fitur dihapus atau validasi ditambahkan, perbarui `docs/user/`,
  `docs/contracts/`, dan `docs/dev/` pada perubahan yang sama.
- **Alasan:** `docs/user/cli.md` dan kontrak masih menyebut target `pdf`/`all`
  setelah target itu dihapus, dan dokumentasi pengguna menyatakan validator
  chart kind belum ada setelah validator itu ditambahkan.
- **Ditegakkan oleh:** `tools/quality/check_docs.py` untuk tautan, TOC, dan
  indeks; `tools/quality/check_no_legacy.py` untuk nama path lama di teks;
  klaim perilaku diverifikasi saat review dan dicatat di
  `AUTO_OFFICE_EXECUTION_LOG.md`.

## 6. Font dan aset harus punya hash dan divalidasi

- **Aturan:** Setiap aset font wajib punya hash SHA-256 yang dicatat dan diuji.
  Validasi isi file, bukan hanya header atau signature pendek.
- **Alasan:** Validasi aset font pernah hanya membaca 4 byte header; validasi
  gambar sekarang membaca struktur chunk/marker, ukuran, dan dimensi sebelum
  build.
- **Ditegakkan oleh:**
  `tests/design/test_design_fonts.py::test_font_hash_matches_manifest`,
  `tests/design/test_design_fonts.py::test_sha256_detects_tampered_font_bytes`,
  `tests/media/test_validate.py`, dan allowlist font di
  `tools/quality/check_removed_features.py`.

## 7. Gate harus mendeteksi reintroduksi fitur yang dihapus

- **Aturan:** Setiap fitur yang dihapus wajib punya langkah gate yang menolak
  import, path, dependency, extra, dan konfigurasi lamanya kembali.
- **Alasan:** Tanpa langkah khusus, import `pywin32`, dependency `pypdf`, extra
  `windows`, path `autooffice.pdf`, dan font Plus Jakarta Sans dapat kembali
  tanpa gate gagal.
- **Ditegakkan oleh:** `tools/quality/check_removed_features.py` (langkah gate
  `removed-features`) dan
  `tests/tools/test_removed_features.py::test_gate_wires_removed_features_before_tests`.

## 8. Jangan menambah dependency tanpa lock

- **Aturan:** Setiap dependency baru harus masuk `pyproject.toml` dan
  `uv.lock` pada perubahan yang sama. Jangan mengedit lock manual.
- **Alasan:** `mutmut` gagal dipasang di Python 3.15 Windows karena PyYAML
  6.0.3 tidak punya wheel cp315; `cosmic-ray` dipilih dan `uv.lock` diperbarui.
- **Ditegakkan oleh:** langkah gate `lock` (`uv lock --check`) dan
  `tools/quality/check_removed_features.py` untuk dependency terlarang.

## 9. Test harus menguji perilaku nyata, bukan mock yang selalu lulus

- **Aturan:** Patch hanya di boundary eksternal. Utamakan fake yang menjaga
  perilaku nyata dan assertion pada output akhir, bukan koreografi panggilan
  internal.
- **Alasan:** Test keamanan ZIP pertama hanya memeriksa pesan error dan
  mempercayai `ZipInfo.file_size`; verifikasi kemudian menemukan bypass
  `file_size = 0`. Mutation run `title_case` menyisakan 22 survivor karena
  assertion lemah.
- **Ditegakkan oleh:** `tools/quality/check_tests.py` (langkah gate
  `test-quality`) dan `tests/docx/test_package_roundtrip.py`. Mutation testing
  manual bukan penegak gate; lihat [quality.md](quality.md).

## 10. Jangan menulis nama fase, task, atau plan di kode dan dokumen aktif

- **Aturan:** Komentar, docstring, dan dokumen aktif hanya menjelaskan perilaku
  saat ini. Nama fase, task, plan, nomor milestone, dan penanda TODO/FIXME
  tidak boleh muncul.
- **Alasan:** Komentar dan docstring pernah menyebut tag fase, lane, kata
  legacy, dan TODO; checker baru dibuat dan dijadikan blocking setelah
  pelanggaran itu tersebar.
- **Ditegakkan oleh:** `tools/quality/check_source_style.py` (langkah gate
  `source-style`) dan `tools/quality/check_identifiers.py` (langkah gate
  `identifiers`), dengan test `tests/tools/test_source_style.py` dan
  `tests/tools/test_identifiers.py`.

## 11. Jangan menambah fallback senyap untuk input wajib

- **Aturan:** Input wajib yang hilang, kosong, atau tidak valid harus melempar
  error domain. Jangan menambah nilai default atau jalur alternatif tersembunyi
  agar build tetap jalan.
- **Alasan:** Template hash yang tidak cocok, slot wajib hilang, aset gambar
  yang tidak ditemukan atau rusak, environment Pandoc invalid, dan kredensial
  Google yang tidak lengkap harus gagal dengan pesan domain, bukan menghasilkan
  output setengah jadi.
- **Ditegakkan oleh:** `tests/deck/test_schema.py`,
  `tests/deck/test_build.py`, `tests/docx/test_image_assets.py`,
  `tests/deck/slides/test_publish.py`, dan `tests/docx/test_front_matter_corpus.py`.

## 12. Setiap perbaikan bug wajib punya test regresi

- **Aturan:** Test perbaikan harus gagal bila perbaikan produksi dikembalikan.
  Buktikan dengan revert sementara, lalu pulihkan perbaikan.
- **Alasan:** Perbaikan renderer dan keamanan ZIP berulang kali menemukan
  regresi yang tidak tertangkap test lama; pengukuran tabel emphasis dan
  validasi byte ZIP baru benar setelah test regresi ditambahkan.
- **Ditegakkan oleh:** `tools/quality/check_tests.py` dan test regresi di
  `tests/deck/` serta `tests/docx/test_package_roundtrip.py`. Mutation manual
  bukan langkah gate; lihat [quality.md](quality.md).

## 13. Verifikasi artefak final, bukan metadata build

- **Aturan:** Placeholder, tabel, chart, picture, alt, notes, dan math harus
  diverifikasi dari DOCX atau PPTX final. Metadata build, manifest, YAML, dan
  state bukan bukti bahwa output benar.
- **Alasan:** Placeholder yang tersisa atau teks contoh di template bisa lolos
  dari pemeriksaan model; verifier harus membaca shape dan XML nyata.
- **Ditegakkan oleh:** `tests/deck/test_verify_output_edges.py`,
  `tests/deck/test_build.py`, dan `src/autooffice/deck/verify/output.py`.

## 14. Sinkronkan spec, token, dan template

- **Aturan:** Saat layout, slot, span, ukuran, warna, atau tipografi berubah,
  perbarui `template-spec.yaml` atau token, jalankan generator template, lalu
  perbarui hash dan test. Jangan mengedit PPTX template manual.
- **Alasan:** Template yang menyimpang dari spec membuat binder mengisi
  placeholder yang salah atau checker hash gagal; geometri runtime tidak
  dihitung ulang.
- **Ditegakkan oleh:** `tools/deck_template/build.py --check`,
  `tools/quality/check_deck_template.py`, dan
  `tests/deck/test_template_contract.py`.

## 15. Validasi input tidak tepercaya pada batas yang benar-benar ada

- **Aturan:** Jangan mengklaim batas keamanan yang tidak ditegakkan kode.
  Dokumen harus menyebut batas ukuran, kedalaman, timeout, dan validasi format
  yang benar-benar diperiksa.
- **Alasan:** Cutover deck menghapus helper ZIP bersama; beberapa dokumen lama
  masih mengklaim batas entry dan rasio kompresi yang tidak lagi ada. Loader
  deck sekarang memakai batas ukuran 1 MiB dan kedalaman 20, sedangkan
  validator gambar memeriksa struktur PNG/JPEG sampai IEND/EOI serta membatasi
  ukuran dan dimensi.
- **Ditegakkan oleh:** `tests/deck/test_schema.py`,
  `tests/media/test_validate.py`, `src/autooffice/deck/config/loader.py`, dan
  `src/autooffice/media/validate.py`.

## 16. Build gagal tidak boleh merusak sumber atau output lama

- **Aturan:** Tulis ke temporary, verifikasi, lalu ganti dengan `os.replace`.
  Kegagalan harus mempertahankan sumber, output final lama, workspace, dan
  state pengguna.
- **Alasan:** Tahap update field pernah membuka dan menyimpan DOCX sumber
  langsung; cleanup ambigu pernah menghapus workspace dan temp; jalur PDF lama
  pernah menghapus DOCX final lama.
- **Ditegakkan oleh:** `tests/cli/test_build_docx.py`,
  `tests/cli/test_deck_build.py`, dan
  `tests/docx/test_pipeline_roles.py`; bukti perilaku ada di
  `AUTO_OFFICE_EXECUTION_LOG.md`.

## 17. Jalankan gate penuh, bukan test subset

- **Aturan:** Jangan menyimpulkan kesiapan dari test subset atau hasil lane.
  Jalankan gate penuh dari working tree bersih sebelum commit, merge, atau
  rilis.
- **Alasan:** Banyak laporan menegaskan hasil lane bukan klaim gate final penuh;
  gate penuh baru dijalankan setelah seluruh perubahan selesai dan menjadi
  dasar kelayakan rilis.
- **Ditegakkan oleh:** `tools/quality/gate.py` dan catatan verifikasi di
  `AUTO_OFFICE_EXECUTION_LOG.md`.

## 18. Kontrak lane ditulis sebelum kode

- **Aturan:** Setiap lane perubahan perilaku wajib punya kontrak tertulis di
  `docs/dev/lanes/` sebelum worker menulis kode. Lane dokumentasi/governance
  dikecualikan eksplisit. Format wajib mengikuti
  [`_template.md`](lanes/_template.md) dan disimpan satu berkas per lane.
  Kontrak wajib memuat sembilan bagian: Tujuan (dengan kolom `ID register`),
  Input, Output, Jaminan, Error mode, Matriks kasus, Acceptance,
  `## Kepemilikan`, serta Di luar scope. Heading wajib persis `## Kepemilikan`,
  not `## Kepemilikan berkas dan properti`. Penanda `(baru)`/`(dihapus)`
  ditulis tepat setelah backtick dan berarti keberadaannya tidak diperiksa;
  path tanpa penanda wajib ada. Matriks kasus: minimal 6 baris dan minimal satu
  baris memuat "gagal", "error", "ditolak", atau "raise".
- **Indeks:** Checker menjamin setiap lane aktif yang terdaftar punya kontrak;
  lane baru wajib menambah baris di [`lanes/README.md`](lanes/README.md) sebagai
  langkah pertama.
- **Batas checker:** Checker hanya menegakkan struktur kontrak. Mutu isi dan
  definition of done dinilai reviewer; checker tidak membuktikan kelengkapan
  atau kebenaran isi.
- **Review:** Reviewer menerima kontrak yang sama dan menilai terhadap kontrak
  itu. Temuan di luar kontrak dicatat sebagai usulan lane baru, bukan penolakan
  lane ini. Satu properti satu pemilik: bila satu aturan dipakai di lebih dari
  satu tempat, lane memperbaiki semuanya atau menyatakan eksplisit bagian mana
  yang di luar scope beserta alasannya. Requirement baru di tengah lane menjadi
  lane baru; cakupan lane yang sedang berjalan dilarang ditambah.
- **Test:** Test wajib gagal-dulu dan fix-sensitive: test gagal bila perbaikan
  dibalik dan tidak lolos vakum, dengan assertion precondition bila perlu.
  Ketentuan test regresi mengikuti aturan 12.
- **Definition of done lane:** gate penuh lulus → commit ke branch lane → gate
  lagi dari tree bersih → `git commit --amend` bila merah → merge hanya setelah
  run terakhir lulus. Hash sha256 `examples/thesis-single/out/Tugas.docx`,
  `examples/proposal-single/out/Tugas.docx`, dan
  `examples/assignment-single/out/Tugas.docx` dicatat di laporan lane;
  dokumentasi perilaku di [docx-engine.md](docx-engine.md) disinkronkan;
  `tools/quality/check_lane_contracts.py` lulus; register ID kontrak dikelola
  orchestrator saat merge, bukan oleh lane. Saat merge,
  orchestrator mengubah baris `docs/dev/lanes/README.md` menjadi `selesai` +
  SHA. Lane tidak menulis entri `AUTO_OFFICE_EXECUTION_LOG.md`; entri itu
  ditulis scribe atau orchestrator.
- **Alasan:** Riwayat review lane perbaikan: caption 4 putaran, terms 4,
  atomic 4, layout 4, TOC 4, config 2, dan list-order 2, yaitu 24/7 ≈ 3,4
  putaran per lane. Angka ini berasal dari riwayat review lane tersebut, bukan
  target statistik. Penyebabnya worker menerima gejala bukan kontrak, reviewer
  menguji cakupan lebih luas, dan requirement bertambah di tengah lane.
- **Ditegakkan oleh:** `tools/quality/check_lane_contracts.py` (struktur
  kontrak: heading, isi bagian, hitungan kasus, path kepemilikan, ID register)
  dan review terhadap mutu serta definition of done.

Tabel berikut membandingkan biaya review per lane. Kolom "Tanpa kontrak" adalah
rata-rata riwayat sebelum kontrak wajib; kolom "Dengan kontrak" adalah target
operasional, bukan jaminan.

| Tanpa kontrak | Dengan kontrak |
| --- | --- |
| ±3 putaran review per lane | target ±1–2 putaran review per lane |
