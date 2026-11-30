# AutoOffice Execution Log

Log ini mencatat masalah yang muncul saat eksekusi plan, resolusi yang diambil, efek sampingnya, dan catatan penting. Entri ditulis oleh scribe/orchestrator setelah lane melapor.

## Format

- Tanggal:
- Fase/lane:
- Masalah:
- Resolusi:
- Efek samping:
- Catatan:
- File yang berubah:

## 2026-11-14 - F0 contract freeze dan scaffold

- Fase/lane: F0-CONTRACTS, branch `autooffice/f0-contracts`.
- Masalah:
  - Belum ada package `autooffice`, kontrak, scaffold, atau gate import.
  - Scaffold awal memakai bentuk `DeckIR`, `BlockSpec`, `LayoutSpec`, `Theme`, dan renderer protocol yang berbeda dari dokumen kontrak.
  - Theme token belum mencakup radius, shadow, code, ukuran slide, row gap, tracking, dan divider.
  - `.autooffice/**` dan `.autooffice-build/**` belum di-ignore.
  - Import-linter baru menegakkan dua kontrak, belum seluruh domain.
  - Dokumen ownership, acceptance table, dan execution log belum lengkap.
- Resolusi:
  - Bentuk kanonik dibekukan: `DeckIR(schema, meta, theme_name, slides, keys)`, `SlideIR(..., order, source)`, `BlockIR(..., span, role)`, `BlockSpec(..., allowed_in_preset)`, `LayoutSpec(..., rows berisi slot ID)`, `PlacedBlock` dengan EMU, `Theme` dengan colors/chart/typography/grid/spacing/radius/shadow/code, `RenderRequest`/`RenderResult`.
  - Mapping dibuat read-only dengan `MappingProxyType`; dataclass frozen dan slots.
  - Theme token dilengkapi: radius, shadow, code, slide width/height, row gap, tracking, divider.
  - Static layout registry dipertahankan untuk F0; discovery diserahkan ke F1-LAYOUT.
  - `docgen` entry point dipertahankan sampai parity F1-DOCX, dicatat sebagai transitional exception.
  - Import-linter diperluas menjadi 17 kontrak; `.gitignore` diperbarui; ownership dan acceptance table direkonsiliasi.
- Efek samping:
  - F1 worker wajib memakai bentuk kanonik ini; perubahan setelah F0 memerlukan ADR.
  - `docgen` dan `autooffice` hidup berdampingan sampai F1-DOCX parity.
  - Registry layout masih statis sampai F1-LAYOUT menggantinya dengan discovery.
- Catatan gate:
  - `uv run pytest tests/contract -q`: 73 passed.
  - `uv run ruff check ...`: All checks passed.
  - `uv run ruff format --check ...`: 28 files already formatted.
  - `uv run mypy src/autooffice`: Success, 26 source files.
  - `uv run lint-imports`: 17 kept, 0 broken.
  - `python tools/dev/check_docs.py`: 97 documents, 679 links, 23 TOCs, 0 broken.
  - `uv run python -c "import autooffice"`: 0.1.0.
  - `uv run autooffice --help`: exit 0.
  - `git diff --check`: clean.
- File yang berubah:
  - `AGENTS.md`, `AUTO_OFFICE_PLAN.md`, `AUTO_OFFICE_EXECUTION_LOG.md`, `.gitignore`, `pyproject.toml`, `docs/README.md`.
  - `docs/contracts/**` (18 kontrak), `docs/decisions/**` (6 ADR + index), `docs/learn/README.md`.
  - `src/autooffice/**` (scaffold package, CLI minimal, registry, model/layout/design/render contract shapes, package markers).
  - `tests/contract/**` (73 test), `tools/quality/check_no_legacy.py`.

## 2026-11-14 - F0 selesai, siap review final

- Fase/lane: F0-CONTRACTS.
- Masalah: Review awal menemukan 21 isu; review kedua menemukan 6 isu lanjutan pada Theme, order test, ownership, acceptance table, README, dan log.
- Resolusi: Semua isu ditutup; gate F0 hijau; menunggu review final sebelum commit dan merge ke `autooffice/integration`.
- Efek samping: F1 belum boleh mulai sebelum review final PASS.
- Catatan: F0 masih di branch `autooffice/f0-contracts`, belum di-commit.
  - Gate final: 74 contract test lulus; ruff check/format lulus; mypy 26 file lulus; import-linter 17 kept, 0 broken; docs 97 dokumen, 679 tautan, 23 TOC, 0 broken; `autooffice --help` exit 0.
- File yang berubah: `AUTO_OFFICE_EXECUTION_LOG.md` (entri ini), `AGENTS.md`, `.gitignore`, `AUTO_OFFICE_PLAN.md`, `docs/README.md`, `docs/learn/README.md`, `docs/contracts/README.md`, `docs/contracts/ownership.md`, `docs/contracts/design-token.md`, `docs/contracts/cli.md`, `docs/contracts/copy.md`, `docs/contracts/google-state.md`, `docs/contracts/transcript.md`, `docs/contracts/coverage.md`, `docs/contracts/test-quality.md`, `src/autooffice/design/theme.py`, `src/autooffice/deck/model/deck_ir.py`, dan `tests/contract/test_contract_shapes.py`.

## 2026-11-14 - F0 PASS, siap commit dan merge

- Fase/lane: F0-CONTRACTS.
- Masalah: Tidak ada; seluruh temuan review sudah ditutup.
- Resolusi: F0 dibekukan pada branch `autooffice/f0-contracts`, siap commit dan merge ke `autooffice/integration`.
- Efek samping: F1 boleh mulai setelah merge; bentuk kontrak kanonik tidak boleh berubah tanpa ADR.
- Catatan: Gate final hijau. `docgen` tetap hidup sampai parity F1-DOCX.
- File yang berubah: `AUTO_OFFICE_EXECUTION_LOG.md` pada entri ini.

## 2026-11-14 - F0 merged, F1 dimulai

- Fase/lane: transisi F0 ke F1.
- Masalah: Tidak ada. F0 sudah PASS dan gate hijau.
- Resolusi: F0 di-commit sebagai `3b4ab27`, merge ke `autooffice/integration` sebagai `147a4de`, dan kedua branch di-push ke origin.
- Efek samping: `autooffice` dan `docgen` hidup berdampingan. F1 mulai di branch `autooffice/f1`.
- Catatan: Lane F1 yang aktif: dependencies (python-pptx/google/windows), design token/font, model/compiler deck, dan port DOCX. Lane layout, PPTX renderer, copy checker, test infra, dan CLI menyusul setelah dependency-nya siap.
- File yang berubah: `AUTO_OFFICE_EXECUTION_LOG.md` (entri ini).

## 2026-11-14 - check.ps1 dihapus, word.ps1 menunggu F2-PDF

- Fase/lane: F1 quality/CLI transition.
- Masalah: Gate lokal masih memakai PowerShell wrapper, padahal `tools/quality/gate.py` sudah tersedia.
- Resolusi: `scripts/check.ps1` dihapus; semua referensi aktif diarahkan ke `gate.py`.
- Efek samping: `scripts/word.ps1` tetap ada sampai adapter COM Python F2-PDF selesai; menghapusnya sekarang akan memutus PDF DOCX.
- Catatan: `word.ps1` dijadwalkan dihapus setelah `src/autooffice/pdf/word.py` dan test fake COM lulus.
- File yang berubah: `scripts/check.ps1` (dihapus), `AGENTS.md`, `docs/dev/testing.md`, `docs/dev/quality-gates.md`, `scripts/README.md`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - SlotSpec span untuk preset asimetris

- Fase/lane: F1-LAYOUT / F2 preset preparation.
- Masalah: SlotSpec tidak punya span; preset hanya bisa membagi kolom rata.
- Resolusi: Tambah SlotSpec.span (default 1), validasi row sum <= 12, dan ADR 0007.
- Efek samping: Preset F2 harus mengisi span per slot; custom tetap memakai span block.
- Catatan: Perubahan kontrak pasca-F0, dicatat sebagai ADR.
- File yang berubah: `src/autooffice/deck/layout/spec.py`, `grid.py`, `slot.py`, `tests/deck/layout/**`, `docs/contracts/layout-spec.md`, `docs/decisions/0007-slot-span.md`, `docs/decisions/README.md`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - AutoOffice DOCX beralih ke Word COM Python

- Fase/lane: F2-PDF / F1-DOCX integration.
- Masalah: AutoOffice DOCX masih memanggil `scripts/word.ps1`.
- Resolusi: Stage office AutoOffice memakai `autooffice.pdf.word`; PowerShell hanya tersisa untuk docgen legacy.
- Efek samping: `word.ps1` tetap ada sampai F3 menghapus docgen.
- Catatan: Tidak ada subprocess PowerShell di AutoOffice.
- File yang berubah: `src/autooffice/docx/stages/office.py`, `tests/docx/**`, `scripts/README.md`, `docs/dev/pdf.md`, `docs/dev/com.md`, log.

## 2026-11-14 - Keputusan layout media

- Fase/lane: F2 preset layout.
- Masalah: `image-full` dan `diagram` full-width tidak bisa memakai tinggi natural 16:9 karena melebihi area konten; `LayoutSpec` juga tidak punya overlay/z-index.
- Resolusi: Media block memakai tinggi yang tersedia (contain), bukan tinggi natural tetap. `image-full` dirender sebagai gambar full-width dengan judul di atas, tanpa overlay absolut. Overlay preset ditunda; tidak ada posisi absolut dari author.
- Efek samping: Gambar bisa letterbox; visual `image-full` tidak identik dengan full-bleed deck-studio.
- Catatan: Jika overlay preset dibutuhkan, tambahkan kontrak `SlotSpec.overlay` lewat ADR, bukan absolute positioning.
- File yang berubah: `AUTO_OFFICE_EXECUTION_LOG.md` (entri ini).

## 2026-11-14 - LayoutSpec.min_one_of

- Fase/lane: F1-LAYOUT / F2 preset.
- Masalah: required per slot tidak bisa menyatakan minimal satu dari beberapa slot.
- Resolusi: Tambah LayoutSpec.min_one_of dan validasi slide; preset toc/kpi memakainya.
- Efek samping: Layout lain tidak berubah; kontrak berubah lewat ADR 0008.
- Catatan: Test F0 registry diubah dari urutan statis ke set discovery.
- File yang berubah: `src/autooffice/deck/layout/spec.py`, `slot.py`, `presets/toc.py`, `presets/kpi.py`, tests, docs, log.

## 2026-11-14 - Media contain height diterapkan

- Fase/lane: F1-LAYOUT.
- Masalah: Media block memakai tinggi natural 16:9 dan overflow pada image-full/diagram.
- Resolusi: `measure_block` menerima `max_height_emu`; media memakai tinggi tersedia (contain).
- Efek samping: Gambar bisa letterbox; tinggi media tidak lagi natural.
- Catatan: Tidak ada posisi absolut.
- File yang berubah: `measure.py`, `overflow.py`, tests, `docs/contracts/layout-spec.md`, log.

## 2026-11-14 - Riset Python 3.15 dan checker gaya

- Fase/lane: code quality.
- Masalah: 88 file memakai `from __future__ import annotations` padahal target Python 3.15; PEP 649/749 membuatnya tidak perlu.
- Resolusi: Dokumentasi anti-pattern + checker `tools/quality/check_python.py`.
- Efek samping: Checker akan gagal sampai lane pembersihan menghapus 88 import.
- Catatan: Tidak ada perubahan kode produksi pada entri ini.
- File yang berubah: `docs/dev/python-315-style.md`, `tools/quality/check_python.py`, `tests/tools/test_python_style.py`, `tools/quality/gate.py`, `tests/tools/test_quality_tools.py`, docs index, log.

## 2026-11-14 - Cleanup from __future__ import annotations

- Fase/lane: code quality / Python 3.15.
- Masalah: 108 file memakai `from __future__ import annotations` padahal target 3.15 dan PEP 649 sudah default.
- Resolusi: Hapus semua future import non-Google; aturan AGENTS.md dan step gate `python-style` ditambahkan.
- Efek samping: Anotasi sekarang memakai deferred evaluation PEP 649; tidak ada stringization PEP 563.
- Catatan: File Google dibersihkan setelah lane Google selesai; gate `python-style` baru blocking setelah itu.
- File yang berubah: `src/autooffice/**` dan `tests/**` non-Google, `AGENTS.md`, `docs/dev/quality-gates.md`, log.

## 2026-11-14 - Python 3.15 cleanup selesai, gate blocking

- Fase/lane: code quality.
- Masalah: 108 file memakai `from __future__ import annotations`; test checker saling menimpa nama modul.
- Resolusi: Semua future import dihapus; tools/dev dan tools/quality menjadi package; gate python-style blocking.
- Efek samping: Tidak ada; anotasi memakai PEP 649.
- Catatan: 0 findings check_python; full pytest harus hijau.
- File yang berubah: Google files, tools packages, tests/conftest.py, test imports, gate.py, docs, log.

## 2026-11-14 - SlideIR.rows eksplisit

- Fase/lane: F1-MODEL/F2-CUSTOM-GRID.
- Masalah: Row custom di-flatten ke blocks; batas row direkonstruksi heuristik.
- Resolusi: SlideIR.rows menyimpan block ID per row; compiler mengisi; custom planner memakainya.
- Efek samping: SlideIR berubah lewat ADR 0009; preset tetap rows=().
- Catatan: Partial row unkeyed kini deterministik.
- File yang berubah: deck_ir.py, compiler.py, custom.py, tests, docs, log.

## 2026-11-14 - Font embedding via PowerPoint COM

- Fase/lane: F1-PPTX/F2-PDF.
- Masalah: Font embedding masih deferred; PPTX hanya membawa nama font.
- Resolusi: `embed_fonts` memakai PowerPoint SaveAs/SaveCopyAs dengan EmbedTrueTypeFonts=msoTrue; CLI memanggilnya untuk PPTX/PDF.
- Efek samping: Final PPTX embedding Windows-only; Slides tetap Google Fonts.
- Catatan: Verifikasi `ppt/fonts/*.fntdata` dan `embeddedFontLst`.
- File yang berubah: `src/autooffice/pdf/powerpoint.py`, `src/autooffice/cli/build.py`, tests, docs, log.

## 2026-11-14 - Acceptance build demo deck

- Fase/lane: F2/F3 acceptance.
- Masalah: Font harus terpasang sebelum PowerPoint COM bisa embed; belum ada installer Python.
- Resolusi: `tools/install_fonts.py` per-user, doctor check, build demo PPTX+PDF.
- Efek samping: PPTX/PDF final Windows-only untuk embedding; Slides memakai Google Fonts.
- Catatan: Verifikasi `ppt/fonts/*.fntdata`, `embeddedFontLst`, 24 slide, 24 halaman PDF.
- Hasil:
  - `deck.pptx`: 24 slide, 1,636,045 bytes, 6 `ppt/fonts/*.fntdata`, `embeddedFontLst` Plus Jakarta Sans + Cascadia Mono, tanpa timing/transition.
  - `deck.pdf`: 24 halaman, 722,424 bytes.
  - `deck.transcript.md`: 13,833 bytes.
  - Font install: 4 TTF per-user, idempotent, doctor 4/4.
- File yang berubah: tools, tests, cli/doctor, docs, plan, log.

## 2026-11-14 - Risk-based coverage policy

- Fase/lane: quality.
- Masalah: target 100% global tidak realistis dan tidak menjamin correctness.
- Resolusi: global 90%, critical 100%, adapter 85%, policy checker + ADR 0010.
- Efek samping: gate tidak lagi menuntut 100% global; modul kritis tetap 100%.
- Catatan: mutation/property/visual tests menyusul.
- File yang berubah: check_coverage.py, gate.py, pyproject, coverage.md, ADR 0010, tests, log.

## 2026-11-14 - Perbaikan correctness deck core

- Fase/lane: correctness review.
- Masalah: block ID source ambigu, URL malformed, teks invisible, URL tanpa host, link `)` terpotong, symlink loop.
- Resolusi: validasi baru dan test regresi.
- Efek samping: block ID `source` ditolak; URL tanpa host ditolak; teks kontrol ditolak.
- Catatan: Tidak ada perubahan kontrak produk.
- File yang berubah: schema.py, keys.py, markdown.py, tests, log.

## 2026-11-14 - Mutation testing setup

- Fase/lane: quality.
- Masalah: line/branch coverage tidak mengukur kekuatan assertion.
- Resolusi: mutation testing pada modul kritis memakai `cosmic-ray==8.9.0`. `mutmut==3.8.1` dicoba lebih dulu tetapi gagal dipasang di Python 3.15.2 Windows karena PyYAML 6.0.3 (lewat libcst) tidak punya wheel cp315 dan build sdist membutuhkan MSVC. Target dikonfigurasi di `tools/mutation/cosmic-ray.toml`: keys, bindings, layout spec, title_case, charts spec.
- Efek samping: tidak masuk gate default karena mahal; dijalankan manual/berkala.
- Catatan: smoke run `title_case` 81 mutant: 59 killed, 22 survived, 0 incompetent, skor 72,8%, runtime 4m22s. Survivor utama: assertion offset tidak diperiksa, batas first/last token, dan `continue` yang berubah menjadi `break`; sebagian survivor adalah equivalent mutant. Tidak ada production code atau test yang diubah untuk membunuh mutant.
- File yang berubah: `pyproject.toml`, `uv.lock`, `tools/mutation/*.toml`, `docs/dev/mutation-testing.md`, `docs/dev/README.md`, `docs/dev/references.md`, `docs/dev/test-quality.md`, log.

## 2026-11-14 - Perbaikan Google sync

- Fase/lane: correctness review Google.
- Masalah: payload Sheets chart invalid, 404/403 mapping salah, reuse staging basi, apply unknown, ownership slide, table marker, chart geometry, workbook persistence.
- Resolusi: payload valid, error mapping, state/reuse checks, ownership validation, preflight ordering, persist workbook lebih awal.
- Efek samping: push/pull lebih ketat; staging basi ditolak.
- Catatan: Live smoke tetap belum dijalankan tanpa kredensial.
- File yang berubah: google/**, tests/google/**, log.

## 2026-11-14 - Renderer findings A: chart caption, bobot font, validasi aset TTF

- Fase/lane: F1-PPTX renderer hardening.
- Masalah: caption chart dibuang tetapi dihitung coverage lewat metadata; bobot 600/800 tidak pernah memilih family SemiBold/ExtraBold; validasi aset font hanya membaca 4 byte header.
- Resolusi:
  - `render_chart` merender caption sebagai text box berkey `autooffice:key:<slide>.<block>.caption`; tinggi frame chart dikurangi tinggi caption + `sm`. `.caption` dihapus dari `_chart_keys()` sehingga coverage hanya lolos bila shape caption nyata ada.
  - `apply_run_style` memetakan 400/600/700/800 ke Regular/SemiBold/Bold/ExtraBold sesuai family TTF bundled, dengan fallback family dasar + bold dan warning bila family bobot tidak tersedia.
  - `font_files_for_theme` memakai `primary_typeface` (menerima stack) dan memvalidasi setiap TTF dengan hash SHA-256 dari `autooffice.design.fonts`.
- Test: caption chart native dan placeholder Slides, coverage gagal saat shape caption dihilangkan, typeface header/display/body di XML, fallback bobot, hash valid dan byte korup, family stack.
- Efek samping: family turunan yang tidak dikenal turun ke family dasar + bold dan mengembalikan warning; tidak ada fallback senyap.
- Catatan: tidak menyentuh `table.py`, `textbox.py`, `measure.py`, `pdf/**`, atau `media/**`.
- File yang berubah: `src/autooffice/deck/render/pptx/renderer.py`, `chart.py`, `shapes.py`, `fonts.py`, `tests/deck/render/pptx/*`, log.

## 2026-11-14 - Mermaid security dan correctness

- Fase/lane: media Mermaid hardening.
- Masalah: cache hanya memvalidasi delapan byte signature; cache hit menyalin PNG korup; penyalinan memakai nama temp prediktabel; timeout hanya membunuh proses `mmdc` langsung; ukuran sumber, output, dan waktu render tidak dibatasi; cache dicek setelah `mmdc` diwajibkan.
- Resolusi: validasi PNG lengkap (`IHDR`/`IDAT`/`IEND` plus CRC) dan hapus entri cache korup; `_copy_png` memakai `tempfile.mkstemp` di direktori target, menulis lewat descriptor, `fsync`, lalu `os.replace`; `mmdc` berjalan di process group baru (POSIX `start_new_session`, Windows `CREATE_NEW_PROCESS_GROUP` plus Job Object) dan seluruh pohon proses dihentikan saat timeout; batas 1.000.000 byte sumber, 64 KiB per stream output, timeout render 180 detik; lookup cache-first lewat sidecar metadata sehingga PNG cache valid dipakai tanpa `mmdc`.
- Efek samping: cache kini memiliki sidecar `mermaid-<sha256>.json`; cache key tetap memuat versi `mmdc`; output atau waktu berlebih menjadi `MermaidError` keras; Windows memakai Job Object dengan fallback `%SystemRoot%\System32\taskkill.exe /T`.
- Catatan: test pohon proses berjalan di Windows; test symlink di-skip bila OS tidak mengizinkan symlink. Smoke `mmdc` asli lulus.
- File yang berubah: `src/autooffice/deck/media/mermaid.py`, `tests/deck/media/test_mermaid.py`, `docs/contracts/mermaid.md`, log.

## 2026-11-14 - Layout review fixes: media starvation, code/table sizing, overflow leaves

- Fase/lane: F1-LAYOUT layout review.
- Masalah:
  - Media preset/custom memakai seluruh sisa tinggi sehingga row subtitle/credit/body setelahnya starvation.
  - `_measure_code_block` tidak menghitung filename dan gap.
  - Ukuran/bobot role text tidak sama dengan renderer; caption/label/kicker belum memakai `minimum_pt`.
  - Tabel belum menghitung margin sel vertikal `2 * sm` dan gap caption.
  - Overflow selalu memakai kandidat leaf pertama; media tanpa caption memakai `.caption` yang tidak ada di manifest.
  - Code memakai wrapping kata Plus Jakarta Sans sehingga spasi hilang dan lebar tidak konservatif.
  - Span bool/float/string lolos `LayoutSpec`; `assert_no_overflow` kehilangan konteks findings.
- Resolusi:
  - Planner preset/custom mereservasi tinggi minimum row berikutnya ditambah row gap sebelum meng-cap media. `image-full` dengan title+image+subtitle/credit dan custom span-12 image+body kini muat.
  - Code mengukur filename dengan body style dan gap `sm`; code memakai advance monospace konservatif `0.62 em`, pemecahan per karakter, tab 4 kolom, dan mempertahankan spasi awal/ganda.
  - Text memakai mapping role renderer: display/title/lead/body sesuai renderer, caption/label/kicker `minimum_pt`, bobot 400/600/700/800.
  - Tabel memakai lebar sel renderer (`column_width - 2 * sm`), margin vertikal `2 * sm` per header/body row, dan gap caption `sm`.
  - `BlockMeasurement` membawa leaf overflow aktual; planner memakai leaf itu untuk width/height dan fallback block-scoped `s01.image1` untuk media tanpa caption.
  - `LayoutSpec` menolak span bool/float/string dengan `LayoutSpecError`; `assert_no_overflow` membaca findings dari cache `WeakKeyDictionary` pada `LayoutPlan` tanpa mengubah field kontrak.
- Test:
  - `uv run pytest tests/deck/layout tests/deck/model -q`: 653 passed.
  - `uv run pytest tests/deck/layout --cov=autooffice.deck.layout --cov-branch --cov-report=term-missing -q`: 296 passed; total layout 98% (measure 97%, custom 94%, overflow 98%, grid/spec 100%).
  - `uv run ruff check src/autooffice/deck/layout tests/deck/layout`: All checks passed.
  - `uv run mypy src/autooffice/deck/layout`: Success, 28 source files.
  - `uv run lint-imports`: 17 kept, 0 broken.
- Efek samping:
  - Plan media bisa lebih pendek dari sebelumnya agar row berikutnya muat.
  - Code line yang melewati slot dipecah per karakter; tinggi code bertambah, overflow horizontal hanya bila satu karakter tidak muat.
  - `LayoutPlan` sekarang memakai weakref slot internal untuk cache findings; field kontrak tidak berubah.
- Dependency table renderer (lane lain):
  - `src/autooffice/deck/render/pptx/table.py` tidak diubah. Pengukuran mengasumsikan `cell.margin_top/bottom = sm`, `cell.margin_left/right = sm`, caption di bawah dengan gap `sm`, dan font header/body `max(body_pt, minimum_pt)`.
  - Bila lane renderer mengubah margin, gap caption, atau ukuran font tabel, `_measure_table_block` harus disinkronkan.
  - Caption media di `image.py`/`diagram.py` dan caption tabel di `table.py` masih menghitung tinggi caption memakai `body_pt` mentah; theme saat ini `body_pt > minimum_pt` sehingga belum terlihat. Itu tetap milik lane renderer.
- Catatan: Tidak commit/push. Branch `autooffice/f1`.
- File yang berubah: `src/autooffice/deck/layout/measure.py`, `overflow.py`, `custom.py`, `spec.py`, `tests/deck/layout/*`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - CLI review fixes: path safety, PDF-only, doctor, dry-run, cache, sync

- Fase/lane: F1-CLI / security hardening.
- Masalah: Review CLI menemukan blocker nama stem `.`/`..`/trailing-space yang bisa membuat `rmtree` menghapus direktori sumber/output; symlink aset/state/build belum ditolak; `--out` tidak dinormalisasi; PDF-only menghapus DOCX final lama; doctor belum mencerminkan target deck/slides; dry-run belum memvalidasi API lane; cache Mermaid hilang saat workspace dibersihkan; sync-only membuat `--out` dan mengklaim artefak final; error adapter PDF DOCX tidak dibungkus; hitungan font instalasi bisa memuat weight lain; nama perangkat Windows belum ditolak.
- Resolusi:
  - `deck_outputs` mengambil stem literal setelah ekstensi, menolak stem kosong/`.`/`..`/spasi/titik, nama perangkat Windows (case-insensitive, dengan/tanpa ekstensi), dan nama >200 karakter. `build_dir` di-resolve dan wajib berada di bawah `<document_dir>/.autooffice-build`; cleanup memvalidasi ulang sebelum `rmtree`.
  - `.autooffice`, `.autooffice-build/<stem>`, `assets`, dan `diagrams` menolak symlink/junction yang keluar dari root deck; `assets`/`diagrams` tidak pernah diikuti. Containment destination dicek ulang tepat sebelum setiap salin/tulis.
  - `--out` dinormalisasi sekali dengan `resolve_output_directory` lalu diteruskan ke `build_docx` dan `docx_outputs`.
  - PDF-only Markdown membangun DOCX di `.laporan-build/`; DOCX final lama tidak disentuh. `--keep-intermediate` menyimpan dan melaporkan DOCX intermediate. Adapter Word COM dibungkus `CliError` dengan path DOCX selesai dan menangkap `OSError`/`ValueError`.
  - Doctor memisahkan aset font dan font terpasang; `pptx`/`pdf` deck mewajibkan PowerPoint COM, pywin32, dan font; PDF dokumen mewajibkan Word; `slides` mewajibkan aset font + token OAuth lokal tetapi tidak font terpasang; OAuth diperiksa tanpa jaringan.
  - Dry-run memvalidasi `PptxRenderer`, converter PDF, serta `push_deck`/`sync_deck` yang relevan sebelum menyatakan rencana; tidak ada COM/jaringan dan tidak ada tulisan.
  - Cache Mermaid disalin dari `.autooffice/cache/mermaid` ke workspace sebelum render dan dikembalikan setelah render, sehingga bertahan dari cleanup.
  - Sync `diff`/`pull`/`apply` tidak membuat `--out`, tidak menyalin transcript, dan `outcome.files` hanya berisi file review + state yang benar-benar ditulis.
  - Atomic write/copy melakukan flush + `fsync` sebelum `os.replace` dan membersihkan file sementara pada kegagalan serialisasi/write selain `OSError`.
- Kontrak/klarifikasi:
  - `--out` hanya memindahkan artefak final deck; state, cache, intermediate, dan review tetap di samping YAML agar cleanup workspace aman.
  - `doctor` tidak menerima path input. `pdf` tunggal tetap menerima Word atau PowerPoint; kombinasi `docx,pdf` menyiratkan Word dan `pptx,pdf`/`slides,pdf` menyiratkan PowerPoint. `all` mewajibkan keduanya.
- Test:
  - `uv run pytest tests/cli -q`: 279 passed.
  - `uv run pytest tests/cli --cov=autooffice.cli --cov-branch --cov-report=term-missing -q`: 279 passed; total `autooffice.cli` 95%.
  - `uv run ruff check src/autooffice/cli tests/cli`: All checks passed.
  - `uv run mypy src/autooffice/cli`: Success, 7 source files.
  - `uv run lint-imports`: 17 kept, 0 broken.
- Catatan: Tidak commit/push. Branch `autooffice/f1`.
- File yang berubah: `src/autooffice/cli/outputs.py`, `build.py`, `doctor.py`, `tests/cli/*`, `docs/contracts/cli.md`, `docs/user/cli.md`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - Hardening COM/security PDF adapter

- Fase/lane: F2-PDF correctness/security review, branch `autooffice/f1`.
- Masalah:
  - Tracker PID bisa memilih PID Office baru terendah; bila snapshot tasklist gagal atau pengguna membuka Word/PowerPoint setelah `begin`, cleanup berpotensi menghentikan proses pengguna.
  - `tasklist`/`taskkill` dipanggil lewat nama sehingga executable di CWD/PATH berpotensi dibajak.
  - Watchdog membiarkan worker daemon menulis setelah timeout dan tidak punya error cleanup ambigu.
  - `timeout_s` hanya membatasi COM; lock dan cleanup memakai batas default terpisah.
  - Verifikasi font hanya mengecek fntdata/embeddedFontLst generik, tanpa typeface Plus Jakarta Sans, regular/bold, atau pengecekan ulang timing/transition/metadata/alt.
  - `update_fields` membuka dan menyimpan DOCX sumber langsung sehingga kegagalan COM bisa menyentuh sumber.
- Resolusi:
  - Snapshot proses kini `set[int] | None`; `begin()` membatalkan operasi sebelum `DispatchEx` bila snapshot gagal.
  - PID automation diidentifikasi dari `Application.Hwnd` + `GetWindowThreadProcessId`, dicek terhadap snapshot, image, dan creation time. Tidak ada fallback ke PID baru terendah; PID ambigu berarti tanpa cleanup.
  - `terminate_owned()` membaca ulang image + creation time dan hanya menghentikan PID yang sama persis.
  - `tasklist`/`taskkill` memakai path absolut `%SystemRoot%\System32` atau `%SystemRoot%\Sysnative` untuk Python 32-bit, dengan timeout turunan.
  - Watchdog memanggil cleanup, menunggu worker berhenti, lalu melempar `WordTimeoutError`; bila worker tetap hidup, `WordCleanupError` menandai cleanup ambigu dan temp tidak dihapus.
  - Deadline diteruskan ke `com_lock`, watchdog, tasklist/taskkill, dan cleanup. `update_fields` memakai snapshot + verifikasi + `os.replace` atomik.
  - Verifikasi embedding menuntut `p:font typeface="Plus Jakarta Sans"`, `p:regular`/`p:bold` yang menunjuk dua part fntdata non-kosong, tidak ada `p:timing`/`p:transition`, marker key/alt sumber tetap ada, dan python-pptx dapat membuka paket.
- Efek samping:
  - Cleanup PID yang tidak dapat diidentifikasi secara unik sengaja tidak dilakukan; proses Office dapat tertinggal dan harus dibersihkan manual.
  - Saat cleanup ambigu, direktori kerja/temp dipertahankan agar worker tidak menulis ke path yang sudah dihapus.
- Catatan gate:
  - `uv run pytest tests/pdf tests/docx -q`: 890 passed.
  - `uv run pytest tests/pdf --cov=autooffice.pdf --cov-branch --cov-report=term-missing -q`: 114 passed, total 94%.
  - `uv run ruff check src/autooffice/pdf tests/pdf`: All checks passed.
  - `uv run mypy src/autooffice/pdf`: Success.
  - `uv run lint-imports`: Success.
- File yang berubah: `src/autooffice/pdf/com.py`, `src/autooffice/pdf/word.py`, `src/autooffice/pdf/powerpoint.py`, `src/autooffice/pdf/__init__.py`, `tests/pdf/*`, `docs/dev/com.md`, log.

## 2026-11-14 - Kind chart pada slot preset

- Fase/lane: F1-LAYOUT / F2 preset chart.
- Masalah:
  - `SlotSpec` tidak menyimpan kind chart, sehingga preset `bars`, `line`, dan
    `donut` menerima block `chart` dengan kind apa pun dan nama preset tidak
    mengikat visual.
  - Dokumentasi pengguna masih menyatakan validator kind belum ada.
- Resolusi:
  - Tambah `SlotSpec.chart_kind` (`bar`, `line`, `donut`, atau `None`), validasi
    nilai saat `LayoutSpec` dibuat, dan pemeriksaan kecocokan di `validate_slide`
    hanya untuk block bertipe `chart`.
  - `bars`, `line`, dan `donut` menetapkan `chart_kind` pada slot `chart1`.
  - Test shape, data preset, dan slot ditambah; ADR 0012 serta dokumentasi
    kontrak dan pengguna diperbarui.
- Efek samping:
  - Bentuk `SlotSpec` berubah pasca-F0; preset chart baru yang mengikat satu kind
    wajib mengisi `chart_kind`.
  - Deck dengan chart kind tidak sesuai nama layout kini gagal
    `autooffice check`/build dengan `LayoutSpecError`.
  - Layout custom tidak berubah karena tidak memakai `SlotSpec`.
- Catatan gate:
  - `uv run pytest tests/deck/layout tests/contract tests/deck/model -q`: 746 passed.
  - `uv run autooffice check examples/demo-deck/deck.yaml`: bersih (306 key, 3 chart).
  - `uv run ruff check src/autooffice/deck/layout tests/deck/layout tests/contract`: All checks passed.
  - `uv run mypy src/autooffice/deck/layout`: Success, 28 source files.
  - `uv run lint-imports`: 17 kept, 0 broken.
  - `uv run ruff format --check` pada berkas Python lane ini: 7 formatted; literal
    `_spec_with` yang sudah ada di `tests/deck/layout/test_slots.py` masih perlu
    format dan tidak diubah lane ini.
  - `uv run python tools/dev/check_docs.py`: 1 temuan lama di luar lane,
    `docs/contracts/mermaid.md` 177 baris tanpa daftar isi; dokumen yang diubah
    lane ini tidak menghasilkan tautan atau anchor rusak.
- File yang berubah:
  - `src/autooffice/deck/layout/spec.py`, `slot.py`, `presets/bars.py`,
    `presets/line.py`, `presets/donut.py`.
  - `tests/deck/layout/test_presets_data.py`, `test_slots.py`,
    `tests/contract/test_contract_shapes.py`.
  - `docs/contracts/layout-spec.md`, `docs/user/deck-authoring.md`,
    `docs/decisions/0012-chart-kind-preset.md`, `docs/decisions/README.md`.
  - `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - Renderer findings B: tinggi tabel, alignment, overflow, line-height, ignored fields

- Fase/lane: F1-PPTX renderer hardening.
- Masalah: tinggi baris tabel dibagi rata; margin dan caption gap tidak dijamin;
  regex angka menerima `1.2.3`, `1,2,3`, `nan`, dan `inf`; bullets/metric menyusutkan
  shape terakhir; line-height dirender sebagai persentase, bukan multiplier ukuran
  font; `line_numbers`, `emphasis_column`, dan `metric.status` diabaikan.
- Resolusi:
  - Table mengukur tinggi konten header/body dengan lebar sel nyata, menetapkan
    minimum `konten + 2 * sm`, lalu membagi sisa tinggi proporsional terhadap
    konten. Caption diposisikan `sm` di bawah tabel; bila konten tidak muat,
    render gagal tanpa shrink.
  - Alignment angka memakai regex ketat; versi/rentang/non-finite/string kosong
    rata kiri, angka valid rata kanan.
  - Bullets dan metric tidak lagi menyusutkan shape terakhir; overflow total
    melempar `PptxRenderError` dan semua shape tetap di dalam kotak.
  - `apply_paragraph_style` menulis `a:lnSpc/a:spcPts` sebesar
    `round(font_size_pt * line_height * 100)` untuk text, caption, bullet, quote,
    metric, code, dan sel tabel; tidak ada lagi `a:spcPct`.
  - Code dengan `line_numbers` menghasilkan text box chrome
    `chrome:code-lines:<namespace>` berisi nomor baris dan bukan key.
  - `emphasis_column` mengisi header dengan `accent_deep`, sel body dengan
    `accent_soft`, dan menaikkan bobot body ke SemiBold.
  - `metric.status` memetakan `success`/`warning`/`danger`/`neutral` ke token
    `theme.colors.status` pada run value.
- Test: tinggi baris berbeda dan tall row >= konten + margin; exact-height
  header + 2 row + caption; tabel overflow; strict numeric alignment; bullets dan
  metric overflow; `a:spcPts` eksak untuk text/table/code; chrome line numbers;
  emphasis fill/weight; status color; coverage chrome tetap bersih.
- Efek samping: fixture metric `test_blocks` dinaikkan ke tinggi natural baru
  karena shrink dihapus.
- Catatan: gutter nomor baris mengurangi lebar code box, sedangkan
  `autooffice.deck.layout.measure.measure_code_block` belum menghitung gutter;
  lane layout perlu menambahkan reservasi gutter agar pengukuran dan render code
  kembali identik. Tidak ada perubahan pada `measure.py`, `renderer.py`,
  `chart.py`, `fonts.py`, PDF, atau media.
- File yang berubah:
  - `src/autooffice/deck/render/pptx/table.py`, `textbox.py`, `shapes.py`.
  - `tests/deck/render/pptx/test_table.py`, `test_textbox_edges.py`,
    `test_shapes_edges.py`, `test_blocks.py`, `test_renderer.py`,
    `_edge_helpers.py`.
  - `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - Perbaikan correctness DOCX

- Fase/lane: correctness review DOCX.
- Masalah: word_available mengabaikan COM/pywin32; output di dalam workspace bisa terhapus; error direktori/cleanup tidak dipetakan; retry COM transient hilang; bookmark/titlePg/TOC/~ path salah.
- Resolusi: COM-aware availability, output_dir guard, OutputError mapping, cleanup chaining, one-retry COM, bookmarkEnd verification, titlePg override, TOC anchor reuse, path expansion.
- Efek samping: DOCX-only build tetap jalan tanpa Word COM; output di workspace ditolak.
- Catatan: 776 test DOCX lulus; coverage 85%.
- File yang berubah: src/autooffice/docx/**, tests/docx/**, log.


## 2026-11-14 - Perbaikan correctness copy checker dan transcript

- Fase/lane: F1-COPY correctness review, branch `autooffice/f1`.
- Masalah:
  - Markdown mentah pada judul/transkrip ikut dilint (link, URL, penanda daftar, emphasis, backtick).
  - `copy.yaml` menolak semua `..` dan tidak memeriksa containment folder deck untuk path absolut.
  - Apostrof U+2018/U+2019 dan infleksi frasa Inggris lolos; diagnostic duplikat; offset token judul berulang salah.
  - `sentence_length` menghitung penanda daftar dan tidak memecah kalimat setelah kutip tutup.
  - `targets.transcript: false` tetap memvalidasi mapping; allow entry transkrip tanpa transkrip menjadi error stale.
  - `source.text` tidak diperiksa; error prosa transkrip kosong tanpa baris heading; Title Case memaksa kapital pada skrip tanpa huruf besar; paired clause meloloskan newline+spasi; copy.yaml kosong/komentar memberi pesan salah.
- Resolusi:
  - Renderer teks tampil baru (`copy/prose.py`) dengan peta offset; dipakai semua entry checker.
  - `load_copy_config(path, deck_dir=...)` resolve path dan containment; `check_copy` menurunkan deck_dir dari `deck_file`. API mandiri tanpa deck_dir hanya resolve.
  - Normalisasi apostrof + varian infleksi eksplisit; dedupe (rule,key,offset); token judul memakai posisi regex.
  - Marker daftar diabaikan; batas kalimat mendukung kutip tutup.
  - Validasi mapping transkrip dilewati saat target off; allow transkrip inert saat transkrip absen/target off.
  - `source.text` diperiksa sebagai prosa non-display; error prosa kosong memakai `heading_line`; skrip tanpa case lolos; trailing newline+spasi ditolak; YAML kosong/komentar -> "tidak boleh kosong".
- Efek samping:
  - `copy.yaml` di luar folder deck hanya ditolak bila konteks deck tersedia (`deck_file`/`deck_dir`).
  - Allow entry transkrip bersifat inert selama transkrip tidak tersedia.
- Catatan:
  - `docs/contracts/copy.md` tidak diubah karena batas lane; kebijakan path dan allow inert didokumentasikan di docstring checker/config.
  - Gate:
    - `uv run pytest tests/deck/copy -q`: 258 passed.
    - `uv run pytest tests/deck/copy --cov=autooffice.deck.copy --cov-branch --cov-report=term-missing -q`: 258 passed, total 97%, title_case/prose 100%.
    - `uv run ruff check src/autooffice/deck/copy src/autooffice/deck/transcript tests/deck/copy`: All checks passed.
    - `uv run mypy src/autooffice/deck/copy src/autooffice/deck/transcript`: Success.
    - `uv run lint-imports`: 17 contracts kept.
- File yang berubah: `checker.py`, `config.py`, `prose.py`, `rules/banned_phrases.py`, `rules/patterns.py`, `rules/sentence_length.py`, `rules/title_case.py`, `transcript/parser.py`, `tests/deck/copy/test_copy_config.py`, `tests/deck/copy/test_copy_correctness.py`, log.

## 2026-11-14 - Batas keamanan resource ZIP, XML, dan YAML

- Fase/lane: F1 security hardening.
- Masalah: `read_zip` membaca entry tanpa batas jumlah/ukuran/rasio; helper XML PPTX memakai `etree.fromstring` default sehingga DOCTYPE/entity dapat masuk; loader deck memuat YAML tanpa batas ukuran, dokumen, alias, atau kedalaman.
- Resolusi:
  - DOCX `read_zip` memeriksa `ZipInfo.file_size`/`compress_size` sebelum `archive.read`: maksimum 4.096 entry, 256 MiB per entry, 1 GiB total, dan rasio kompresi 200:1. Pelanggaran melempar `PackageError` berkode `PKG-ZIP-LIMIT`.
  - Helper PPTX menerapkan batas yang sama untuk paket PPTX dan workbook XLSX tertanam pada `forbidden_node_paths`, `validate_package`, `normalize_embedded_workbooks`, dan `content_hash`; pelanggaran melempar `PptxRenderError` berkode `PPTX-ZIP-LIMIT`.
  - Parser XML PPTX memakai `resolve_entities=False`, `no_network=True`, `load_dtd=False`, `huge_tree=False`, tanpa recover; DOCTYPE/internal DTD/entity ditolak dengan `PptxRenderError` berkode `PPTX-XML-UNSAFE`.
  - Loader deck membatasi 5 MiB, 1 dokumen, 100 alias, dan kedalaman 64. Ukuran diperiksa dari `stat`/panjang UTF-8, dokumen di-`islice`, alias dihitung dari event parser, kedalaman memakai `YAML.max_depth`; pelanggaran melempar `DeckLoadError` dengan saran perbaikan.
  - Fixture ZIP bom di bawah 1 KB mengklaim entry 100 MB; test memasang monkeypatch `ZipFile.read` untuk membuktikan error muncul sebelum alokasi/isi dibaca.
- Efek samping:
  - Renderer PPTX tidak mengimpor parser DOCX karena kontrak import melarangnya; konfigurasi parser aman dijaga ekuivalen dan diuji terpisah. Pemindahan ke modul bersama memerlukan perubahan kontrak import.
  - Deck dengan lebih dari 100 alias atau kedalaman efektif di atas 64 kini ditolak meskipun schema-nya valid.
- Catatan gate:
  - `uv run pytest tests/docx tests/deck/render/pptx tests/deck/model -q`: 1382 passed.
  - `uv run ruff check src/autooffice/docx/package/io.py src/autooffice/deck/render/pptx/xml.py src/autooffice/deck/model/loader.py tests/docx tests/deck/render/pptx tests/deck/model`: All checks passed.
  - `uv run mypy src/autooffice/docx src/autooffice/deck/render/pptx src/autooffice/deck/model`: Success, 85 source files.
  - `uv run lint-imports`: 17 contracts kept, 0 broken.
- File yang berubah: `src/autooffice/docx/package/io.py`, `src/autooffice/deck/render/pptx/xml.py`, `src/autooffice/deck/model/loader.py`, `tests/docx/test_package_security.py`, `tests/deck/render/pptx/test_xml_security.py`, `tests/deck/model/test_loader_limits.py`, `docs/dev/security.md`, log.

## 2026-11-14 - Final acceptance build PASS

- Fase/lane: acceptance.
- Masalah: Tidak ada; verifikasi end-to-end setelah gelombang fix.
- Resolusi: Demo deck build PPTX+PDF dan DOCX example berhasil.
- Hasil: deck.pptx 24 slide, 1.688.643 B, 8 fntdata (Plus Jakarta Sans + Cascadia Mono), tanpa timing/transition; deck.pdf 24 halaman, 758.945 B; deck.transcript.md 24 section, 13.833 B; Tugas.docx 132.463 B, title benar; 25/25 verifikasi struktural.
- Efek samping: Font embedding Windows-only; visual fidelity belum diperiksa manual.
- Catatan: Artefak di temp, tidak masuk repo.
- File yang berubah: `AUTO_OFFICE_EXECUTION_LOG.md` (entri ini).

## 2026-11-14 - Perbaikan temuan verifikasi keamanan ZIP

- Fase/lane: F1 security verification follow-up, branch `autooffice/f1`.
- Masalah:
  - Metadata `ZipInfo.file_size`/`compress_size` dipercaya untuk batas memori; central directory yang menyatakan `file_size = 0` melewati pemeriksaan, lalu `archive.read` dapat mendekompresi data jauh lebih besar.
  - Batas jumlah entry baru diperiksa setelah `ZipFile` membangun seluruh daftar `ZipInfo`; EOCD juga bisa memalsukan jumlah entry.
  - Belum ada test yang membuktikan entity eksternal XML tidak dibuka; test lama hanya memeriksa pesan error.
  - Batas kedalaman YAML belum dijamin aktif pada implementasi Python murni.
  - `load_deck` memakai `stat()` lalu `read_bytes()`, sehingga berkas dapat membesar di antara kedua operasi.
- Resolusi:
  - Helper baru `autooffice.common.zip` menjadi satu sumber batas ZIP untuk DOCX dan PPTX: 4.096 entry, 256 MiB per entry, 1 GiB total, rasio 200:1, central directory 16 MiB, dan potongan baca 1 MiB.
  - `preflight_zip` membaca EOCD/ZIP64 EOCD, memeriksa jumlah entry dan ukuran central directory, lalu memindai record central directory tanpa membuat `ZipInfo`. Jumlah entry dari EOCD dihitung ulang dari record aktual sehingga EOCD palsu tidak melewati batas.
  - `ZipReader` memakai `ZipFile.open()` dan `read(1 MiB)` berulang; batas per-entry dan total dihitung dari byte hasil dekompresi. `file_size` palsu diatasi dengan salinan `ZipInfo` yang diberi ruang baca di atas batas, tetapi output tetap diputus oleh penghitung byte aktual.
  - DOCX `read_zip`, PPTX `forbidden_node_paths`, `validate_package`, `normalize_embedded_workbooks`, `content_hash`, dan workbook XLSX tertanam semuanya memakai `ZipReader`; `validate_package` tidak lagi memakai `testzip()`.
  - Loader YAML memakai `YAML(typ="safe", pure=True)` dan membaca maksimum `MAX_DECK_BYTES + 1` byte dari handle, tanpa `stat()`/`read_bytes()`.
  - Test baru: bom deflate 2 MiB dengan central directory `file_size = 0` (fixture 2.185 B, ditolak pada 81.920 byte dengan batas 64 KiB), total byte aktual, preflight jumlah entry/central directory dengan `zipfile.ZipFile` di-monkeypatch agar tidak boleh dipanggil, EOCD palsu di komentar, ZIP64 valid, dan spy opsi `etree.XMLParser` plus sentinel file.
- Efek samping:
  - Konstanta batas ZIP sekarang berasal dari `autooffice.common.zip`; nilai yang diekspor modul DOCX/PPTX tetap sama untuk kompatibilitas.
  - `validate_package` mendekompresi setiap entry untuk verifikasi CRC dan batas aktual, bukan `testzip()`.
  - Arsip dengan EOCD yang tidak konsisten dengan central directory kini ditolak sebagai ZIP tidak valid.
- Catatan gate:
  - `uv run pytest tests/docx tests/deck/render/pptx tests/deck/model -q`: 1412 passed.
  - `uv run ruff check src/autooffice/common src/autooffice/docx/package/io.py src/autooffice/deck/render/pptx/xml.py src/autooffice/deck/model/loader.py tests/docx tests/deck/render/pptx tests/deck/model`: All checks passed.
  - `uv run mypy src/autooffice/common src/autooffice/docx src/autooffice/deck/render/pptx src/autooffice/deck/model`: Success, 87 source files.
  - `uv run lint-imports`: 17 contracts kept, 0 broken.
- File yang berubah: `src/autooffice/common/zip.py` (baru), `src/autooffice/docx/package/io.py`, `src/autooffice/deck/render/pptx/xml.py`, `src/autooffice/deck/model/loader.py`, `tests/docx/test_package_security.py`, `tests/deck/render/pptx/test_xml_security.py`, `tests/deck/model/test_loader_limits.py`, `tests/deck/model/test_loader_edges.py`, `docs/dev/security.md`, log.

## 2026-11-14 - Perbaikan temuan verifikasi renderer-B

- Fase/lane: renderer-B verification fix, branch `autooffice/f1`.
- Masalah:
  - Pengukuran tinggi baris tabel memakai bobot header/body dasar, bukan bobot kolom emphasis yang dipakai renderer (700/600), sehingga baris emphasis bisa kurang tinggi.
  - Notes memakai `paragraph.line_spacing` python-pptx yang menulis `a:spcPct`, tidak konsisten dengan `a:spcPts` eksak di renderer lain.
  - Regex angka menerima pemisah ribuan dipakai ulang sebagai pemisah desimal (`1,234,56`, `1.234.56`, `1,234,567,89`).
- Resolusi:
  - `table.py` resolve `emphasis_column` sebelum pengukuran lalu mengukur header emphasis dengan weight 700 dan body emphasis dengan weight 600; style emphasis yang sama dipakai saat render.
  - `layout/measure.py` membaca `emphasis_column` dan memakai weight 700/600 pada pengukuran header/body tabel.
  - `notes.py` memakai `apply_paragraph_style` sehingga line-height ditulis `a:lnSpc/a:spcPts` eksak, bukan `a:spcPct`.
  - Regex angka memisahkan pola ribuan koma/titik dengan desimal yang wajib memakai pemisah berbeda; angka real tetap diterima.
- Tes:
  - `uv run pytest tests/deck/render/pptx tests/deck/layout -q`: 583 passed.
  - `uv run ruff check src/autooffice/deck/render/pptx src/autooffice/deck/layout tests/deck/render/pptx tests/deck/layout`: All checks passed.
  - `uv run mypy src/autooffice/deck/render/pptx src/autooffice/deck/layout`: Success, 41 source files.
  - `uv run lint-imports`: 17 contracts kept, 0 broken.
- File yang berubah: `src/autooffice/deck/render/pptx/table.py`, `src/autooffice/deck/render/pptx/notes.py`, `src/autooffice/deck/layout/measure.py`, `tests/deck/render/pptx/test_table.py`, `tests/deck/render/pptx/test_table_edges.py`, `tests/deck/render/pptx/test_notes_edges.py`, `tests/deck/render/pptx/test_renderer.py`, `tests/deck/layout/test_measure.py`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - Rasio kompresi ZIP berdasarkan byte aktual

- Fase/lane: follow-up keamanan ZIP, branch `autooffice/f1`.
- Masalah: batas rasio 200:1 baru diperiksa dari `ZipInfo.file_size`/`compress_size`; central directory yang menyatakan `file_size = 0` melewati pemeriksaan deklarasi, sehingga payload yang sangat kompresibel lolos sampai batas per-entry.
- Resolusi:
  - `_CountingReadFile` membungkus `ZipFile.fp` sehingga `ZipReader` menghitung byte mentah yang benar-benar dibaca `ZipExtFile`.
  - Setiap chunk menghitung rasio `byte dekompresi aktual / byte compressed aktual`; entry ditolak jika melebihi 200:1. Denominator memakai minimum 64 byte agar entry sangat kecil tidak memicu rasio palsu.
  - Pemeriksaan rasio deklarasi tetap ada sebagai preflight murah, tetapi keputusan akhir memakai byte aktual.
  - Test baru di DOCX dan PPTX memakai payload 2 MiB sangat kompresibel dengan `file_size = 0`; fixture 2.187 byte, compressed size 2.049 byte, dan pembaca menolak pada rasio aktual 207:1 sebelum seluruh payload dibaca.
- Tes:
  - `uv run pytest tests/docx/test_package_security.py tests/deck/render/pptx/test_xml_security.py -q`: 33 passed.
  - `uv run pytest tests/docx tests/deck/render/pptx tests/deck/model -q`: 1436 passed.
  - `uv run ruff check src/autooffice/common src/autooffice/docx/package/io.py src/autooffice/deck/render/pptx/xml.py src/autooffice/deck/model/loader.py tests/docx tests/deck/render/pptx tests/deck/model`: All checks passed.
  - `uv run mypy src/autooffice/common src/autooffice/docx src/autooffice/deck/render/pptx src/autooffice/deck/model`: Success, 87 source files.
  - `uv run lint-imports`: 17 contracts kept, 0 broken.
- File yang berubah: `src/autooffice/common/zip.py`, `tests/docx/test_package_security.py`, `tests/deck/render/pptx/test_xml_security.py`, `docs/dev/security.md`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - Perbaikan blocker COM font dan cleanup ambigu

- Fase/lane: F2-PDF dan F1 cleanup review, branch `autooffice/f1`.
- Masalah:
  - Verifikasi font PowerPoint masih memakai fallback `unresolved`: relasi `p:regular`/`p:bold` boleh tidak terselesaikan asalkan ada dua part fntdata. Tipe relasi dan content type fntdata juga belum divalidasi.
  - `WordCleanupError` diterjemahkan menjadi timeout generik, sehingga pipeline dan CLI tetap menghapus workspace serta temp saat cleanup ambigu.
  - Timeout `tasklist`/`taskkill` memakai floor 0,1 detik yang dapat melebihi sisa budget; `SYSTEMROOT` relatif dipakai apa adanya; `limit_process_control()` berada di luar suppression; `unlink(missing_ok=True)` dapat menimpa error utama dengan `PermissionError`; dan `remaining_or_raise()` dapat mengembalikan sisa waktu negatif.
- Resolusi:
  - `powerpoint.embed_fonts` mewajibkan `p:regular` dan `p:bold` menunjuk relasi bertipe `.../font` ke dua part `ppt/fonts/*.fntdata` berbeda, ada, dan tidak kosong; `[Content_Types].xml` wajib mendeklarasikan content type fntdata yang valid. Fallback `unresolved` dihapus.
  - `WordCleanupError` membawa `cleanup_ambiguous=True`. Stage `office`/`pdf` menerjemahkannya ke kode `WORD-CLEANUP`/`PDF-CLEANUP`, pipeline melewati `Workspace.cleanup()`, `pdf/word.py` dan `pdf/powerpoint.py` tidak menghapus snapshot/temp, dan `cli/build.py` mempertahankan workspace dengan kode `CLI-FONT-CLEANUP`/`PDF-CLEANUP`.
  - Timeout proses memakai clamp `max(0, min(15, sisa_budget))`; `SYSTEMROOT`/`WINDIR` relatif diabaikan dan path absolut dicari lewat `GetSystemDirectoryW`; cleanup `limit_process_control()` disuppress terpisah; unlink temp disuppress; `remaining_or_raise()` membaca sisa waktu sekali dan melempar `WordTimeoutError` bila sudah habis.
- Efek samping:
  - Build dengan cleanup Office ambigu kini sengaja meninggalkan workspace/temp untuk inspeksi manual dan dapat melewati `timeout_s` sebesar budget cleanup terbatas.
  - Verifikasi font lebih ketat: paket hasil PowerPoint tanpa relasi font, content type fntdata, atau part regular/bold terpisah sekarang ditolak sebelum PPTX sumber diganti.
- Catatan gate:
  - `uv run pytest tests/pdf tests/cli tests/docx -q`: 1232 passed.
  - `uv run ruff check src/autooffice/pdf src/autooffice/docx src/autooffice/cli tests/pdf tests/cli tests/docx`: All checks passed.
  - `uv run mypy src/autooffice/pdf src/autooffice/docx src/autooffice/cli`: Success, 74 source files.
  - `uv run lint-imports`: 17 contracts kept, 0 broken.
- File yang berubah:
  - `src/autooffice/pdf/com.py`, `word.py`, `powerpoint.py`.
  - `src/autooffice/docx/stages/office.py`, `stages/pdf.py`, `pipeline.py`, `errors.py`.
  - `src/autooffice/cli/build.py`, `src/autooffice/cli/__init__.py`.
  - `tests/pdf/test_com.py`, `test_word.py`, `test_powerpoint.py`, `test_powerpoint_verify_edges.py`.
  - `tests/docx/test_office.py`, `test_pdf.py`, `test_pipeline_edges.py`.
  - `tests/cli/test_build_markdown.py`, `test_deck_build_errors.py`.
  - `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 cleanup legacy dan rename package

- Fase/lane: F3 cleanup, branch `autooffice/f1`.
- Masalah: package, test, tool, dan dokumen legacy `docgen` masih hidup berdampingan dengan `autooffice`; metadata package masih memakai nama `docgen`.
- Resolusi:
  - 152 berkas legacy dihapus: `src/docgen/**`; `tests/unit`, `tests/integration`, `tests/e2e`, `tests/packaging` legacy; tool/test/script yang dihapus; `docs/dev/contracts/**`.
  - Tag lokal `pre-autooffice-cleanup` dibuat di `34e472d`; tidak di-push.
  - Metadata package di `pyproject.toml` di-rename menjadi `autooffice`; `uv.lock` resolve 76 package, entri editable `docgen` hilang, `autooffice` masuk.
  - `scripts/word.ps1`, `tools/dev`, `tests/factories`, dan `tests/autooffice/conftest.py` dihapus.
- Efek samping: path, import, dan entry point lama tidak tersedia; tidak ada jalur editable `docgen` yang tersisa.
- Catatan/verifikasi: collection `3307/3315` (8 deselected); ruff, mypy (171 file), dan import-linter (12 kontrak) lulus. Ini bukan klaim gate final penuh.
- File yang berubah:
  - `src/docgen/**` (dihapus), `tests/unit/**`, `tests/integration/**`, `tests/e2e/**`, `tests/packaging/**` legacy (dihapus).
  - `scripts/word.ps1`, `tools/dev/**`, `tests/factories/**`, `tests/autooffice/conftest.py` (dihapus).
  - `docs/dev/contracts/**` (dihapus), `pyproject.toml`, `uv.lock`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 fallback layout dihapus

- Fase/lane: F3 fallback fixes, layout, branch `autooffice/f1`.
- Masalah: fallback senyap pada layout: `F0_LAYOUT_NAMES` masih ada; discovery preset kosong tidak melempar error; slide custom tanpa `rows` tidak melempar error; warning bobot font tidak sampai ke `RenderResult.warnings`.
- Resolusi: `F0_LAYOUT_NAMES` dihapus; discovery preset kosong melempar `LayoutRegistryError`; slide custom tanpa `rows` melempar `CustomLayoutError`; warning bobot font diteruskan ke `RenderResult.warnings`.
- Efek samping: konfigurasi/preset yang sebelumnya jatuh ke fallback senyap kini gagal keras; warning font terlihat pada hasil render.
- Catatan/verifikasi: `tests/deck/layout tests/deck/render/pptx` 587 passed; `tests/deck` 1487 passed, 1 deselected.
- File yang berubah: `src/autooffice/deck/layout/{registry,presets/__init__,custom,spec,overflow}.py`, `src/autooffice/deck/render/pptx/{renderer,shapes,table,textbox}.py`, `tests/deck/layout/**`, `tests/deck/render/pptx/**`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 fallback DOCX, config, dan terms dihapus

- Fase/lane: F3 fallback fixes, DOCX/config/terms, branch `autooffice/f1`.
- Masalah: fallback senyap pada DOCX/config/terms: `ctx.output_dir` hilang, `ctx.word` invalid, environment Pandoc invalid, relationship terms korup, glossary packaged hilang, guard overwrite style, dan string config kosong eksplisit.
- Resolusi: `ctx.output_dir` hilang melempar error; `ctx.word` invalid melempar error; environment Pandoc invalid melempar error; relationship terms korup dipropagasikan; glossary packaged hilang gagal; style overwrite guard fail closed; string config kosong eksplisit melempar `CFG-REQUIRED`.
- Efek samping: build gagal keras alih-alih memakai fallback; string config kosong eksplisit tidak lagi diterima.
- Catatan/verifikasi: `tests/docx` 828 passed.
- File yang berubah: `src/autooffice/docx/{pipeline,errors,document,command}.py`, `src/autooffice/docx/config/format.py`, `src/autooffice/docx/stages/**`, `src/autooffice/docx/terms/**`, `tests/docx/**`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 fallback CLI/Google terverifikasi

- Fase/lane: F3 fallback fixes, CLI/Google, branch `autooffice/f1`.
- Masalah: tiga fallback senyap dilaporkan: Google sync `None` dianggap sukses; scaffolding lane dan `CLI-LANE-*` masih ada; `convert_docx_to_pdf` masih memiliki hidden fallback.
- Resolusi: Google sync `None` tidak lagi dianggap sukses; scaffolding lane/`CLI-LANE-*` dihapus; hidden fallback `convert_docx_to_pdf` dihapus.
- Status: terverifikasi; ketiga perubahan dikonfirmasi.
- Efek samping: sync tanpa hasil eksplisit kini gagal; kode error lane tidak lagi tersedia.
- Catatan/verifikasi: `uv run pytest tests/cli tests/google -q`: 602 passed.
- File yang berubah: `src/autooffice/google/sync.py`, `src/autooffice/cli/build.py`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 check_no_legacy aktif dan blocking

- Fase/lane: F3 quality gate, branch `autooffice/f1`.
- Masalah: `check_no_legacy` belum memindai secara aktif; `*.egg-info` dan metadata fixture `docgen-golden` di `docs/dev/testing.md` memicu false positive; checker belum menjadi langkah gate blocking. Sisa pelanggaran aktif saat itu adalah docstring `pdf/com.py` yang menyebut `word.ps1`.
- Resolusi: checker kini memindai aktif, melewati `*.egg-info`, mengizinkan hanya metadata fixture `docgen-golden` di `docs/dev/testing.md`, dan menjadi langkah gate blocking.
- Efek samping: pelanggaran legacy kini menggagalkan gate, bukan hanya dilaporkan.
- Catatan/verifikasi: saat pencatatan, `check_no_legacy` melaporkan 489 berkas diperiksa dan 0 pelanggaran aktif; ini bukan gate final penuh.
- File yang berubah: `tools/quality/check_no_legacy.py`, `tools/quality/gate.py`, `tests/tools/test_no_legacy.py`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 test packaging, acceptance, dan coverage visibility

- Fase/lane: F3 tests/packaging, branch `autooffice/f1`.
- Masalah: belum ada test yang mengunci paket AutoOffice, demo deck end-to-end, dan coverage yang hanya berbasis metadata.
- Resolusi:
  - `tests/packaging/test_autooffice_package.py`: 6 test mencakup console script, font/OFL, design data, DOCX data, dan tidak ada `docgen`.
  - `tests/acceptance/test_demo_deck.py`: 1 test integration/slow; PPTX 24 slide nyata, Plus Jakarta Sans ter-embed, tanpa timing/transition; PDF 24 halaman; transcript identik.
  - Meta-test `tests/contract/test_coverage_visibility.py`: 2 test; menolak key coverage yang hanya metadata.
  - Pruning test: model/copy/charts 767 passed; deck/media/design/performance/visual/contract 306 passed.
- Efek samping: test acceptance bergantung pada PowerPoint COM/Windows dan aset font; test lambat ditandai integration/slow.
- Catatan/verifikasi: angka di atas adalah hasil lane test, bukan gate final penuh.
- File yang berubah: `tests/packaging/test_autooffice_package.py`, `tests/acceptance/test_demo_deck.py`, `tests/contract/test_coverage_visibility.py`, `tests/tools/test_no_legacy.py`, test yang dipangkas di `tests/deck/**` dan `tests/contract/**`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 audit COM: tasklist/taskkill dipertahankan

- Fase/lane: F3 COM audit, branch `autooffice/f1`.
- Masalah: perlu keputusan apakah kontrol proses Office berbasis `tasklist`/`taskkill` diganti pywin32/Job Object.
- Resolusi: untuk v1, `tasklist`/`taskkill` dipertahankan; rewrite ke pywin32/Job Object tidak dilakukan sekarang. Alasan: pywin32 tidak memperbaiki kepemilikan `Application.Hwnd` maupun `Quit` PowerPoint bersama; `KILL_ON_JOB_CLOSE` lebih destruktif bila kepemilikan salah.
- Prototipe:
  - A (`tasklist`/`taskkill` absolut) dan B (`win32process` + Job Object `KILL_ON_JOB_CLOSE`) diuji pada process tree dummy yang tidak berbahaya, bukan Office.
  - A membunuh tree, tetapi `taskkill` mengembalikan exit code nonzero pada 4/10 iterasi cleanup meskipun tree sudah mati; A tidak dapat membunuh orphan setelah root exit.
  - B membunuh tree saat job close dan child tetap tercakup setelah root exit, tetapi assignment root yang sudah berjalan tidak menangkap child yang dibuat sebelum assignment; stale handle ditolak dengan aman.
  - Assignment B berhasil lewat `HWND -> PID -> OpenProcess -> AssignProcessToJobObject` di Windows 11, termasuk nested job.
  - Ukuran: A 243 baris fisik/198 baris kode, 4 Win32 API + `tasklist`/`taskkill`; B 225 baris fisik/146 baris kode, 12 Win32 API. Waktu assignment B ~0,16 ms, job close <0,2 ms; cleanup A ~0,7–1,2 s median.
- Temuan:
  - P0: `Quit` PowerPoint tanpa syarat dapat menutup instance pengguna; `Application.Hwnd` tidak terdokumentasi.
  - P1: cleanup watchdog memakai deadline yang sudah habis sehingga `taskkill` tidak pernah berjalan.
  - Bug deterministik terkonfirmasi: deadline habis -> `limit_process_control(..., 0)` -> `image_name()` None -> `terminate()` False -> tidak ada kill. Perbaikan ditangani terpisah.
- Rekomendasi: secara teknis hybrid B-primary (Job Object plus fallback `taskkill /T /F`) lebih robust, tetapi jangan rewrite sekarang bila AutoOffice pindah ke LibreOffice; perbaiki bug deadline/ownership lebih dulu.
- Efek samping: risiko P0/P1 tetap ada sampai probe/fix selesai; prototipe tidak mengubah kode produksi.
- Catatan/verifikasi: Job Object belum diimplementasikan dan tidak ada klaim perubahan kode. Belum diuji: topologi child Word/PowerPoint nyata, Windows localized (non-Inggris), dan PID reuse nyata. Probe/fix sedang berjalan; belum diklaim fixed.
- Tindak lanjut: probe/fix final dan verifikasi ada di entri `F3 COM final`.
- File yang berubah: tidak ada perubahan kode dari audit/prototipe ini; catatan terkait di `docs/dev/com.md`.

## 2026-11-14 - F3 dokumentasi AutoOffice dan invariant AGENTS

- Fase/lane: F3 docs, branch `autooffice/f1`.
- Masalah: dokumentasi, README, kontrak, dan halaman dev masih memakai path/istilah `docgen`; invariant engineering belum tercatat di `AGENTS.md`.
- Resolusi: invariant engineering ditambahkan ke `AGENTS.md`; `docs/README.md`, `docs/contracts/**`, dan `docs/dev/**` diperbarui ke path AutoOffice.
- Efek samping: tidak ada perubahan perilaku; dokumentasi mengikuti struktur AutoOffice.
- Catatan/verifikasi: `check_docs.py`: 110 dokumen, 763 tautan, 28 TOC, 63 entri registry, 0 broken.
- File yang berubah: `AGENTS.md`, `docs/README.md`, `docs/contracts/**`, `docs/dev/**`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 COM final: ownership probe dan P0/P1 fix

- Fase/lane: F3 COM final, branch `autooffice/f1`.
- Masalah: probe Office nyata membuktikan `Application.Hwnd` Word tidak ada; `ActiveWindow.Hwnd` hanya tersedia setelah dokumen dibuka. Pada PowerPoint, `Application.Hwnd` tidak dapat dipakai, `DispatchEx` menempel ke instance PowerPoint bersama, dan `Quit` menutup presentasi pengguna.
- Resolusi:
  - P0: Word claim memakai PID baru + enumerasi window `OpusApp`; PowerPoint preflight fail-fast bila `POWERPNT.EXE` sudah berjalan; claim memakai PID baru; `Quit` hanya untuk instance milik AutoOffice; tanpa Job Object.
  - P1: budget cleanup tetap 5 detik; `taskkill` exit code nonzero + PID hilang dianggap sukses; `WordCleanupError` bukan lagi subclass `WordTimeoutError`.
- Efek samping: instance Office pengguna tidak disentuh; build gagal cepat bila PowerPoint sudah terbuka; cleanup ambigu tetap meninggalkan proses untuk inspeksi manual.
- Catatan/verifikasi:
  - `uv run pytest tests/pdf tests/docx -q`: 988 passed.
  - Smoke COM nyata Word/PowerPoint: tidak ada proses tersisa.
  - Timeout paksa: cleanup selesai sekitar 0,5 detik.
- File yang berubah: `src/autooffice/pdf/{__init__,com,word,powerpoint}.py`, `tests/pdf/**`, `tests/docx/test_pdf.py`, `docs/dev/com.md`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 acceptance dan packaging final PASS

- Fase/lane: F3 acceptance/packaging, branch `autooffice/f1`.
- Masalah: verifikasi end-to-end demo deck, wheel, dan build Word penuh belum final.
- Resolusi:
  - `tests/acceptance/test_demo_deck.py`: 1 passed dalam 24,98 detik; PPTX 24 slide, PDF 24 halaman, transcript, Plus Jakarta Sans ter-embed, tanpa timing/transition.
  - `tests/packaging/test_wheel_contents.py -m slow`: 1 passed; wheel bersih, 0 entri `docgen`.
  - Build Word `examples/assignment-single/document.md --target docx,pdf`: PDF 6 halaman, teks, DAFTAR ISI, font ter-embed; tidak ada Word/PowerPoint tersisa.
  - Wheel: 196 entri, 0 `docgen`; `include = ["autooffice*"]`.
  - `check_identifiers.py` dan `check_source_style.py` menjadi langkah gate blocking dan hijau.
- Efek samping: acceptance tetap membutuhkan Windows, PowerPoint COM, dan aset font.
- Catatan/verifikasi: tidak ada klaim visual layer deck-studio.
- File yang berubah: `tests/acceptance/test_demo_deck.py`, `tests/packaging/test_wheel_contents.py`, `tools/quality/check_identifiers.py`, `tools/quality/check_source_style.py`, `tools/quality/gate.py`, `pyproject.toml`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-14 - F3 final gate PASS

- Fase/lane: F3 final gate, branch `autooffice/f1`.
- Masalah: gate final penuh belum dijalankan setelah seluruh lane F3.
- Resolusi: `uv run python tools/quality/gate.py` PASS.
- Hasil:
  - 3.482 passed, 10 deselected.
  - Coverage global 90,61% (line 92,54%, branch 85,48%); modul kritis 8/8 pada 100%.
  - Adapter: google 89,35%, pdf 90,90%, cli 94,35%, docx 86,08%.
  - Docs: 110 dokumen, 763 tautan, 0 broken.
  - test-quality: 0 pelanggaran (2.618 test function).
  - no-legacy 0; python-style 0; identifiers/source-style 0.
  - ruff, mypy, import-linter, dan lock lulus.
- Efek samping: tidak ada; gate final menjadi bukti kelayakan F3.
- Catatan/verifikasi: fallback CLI/Google sudah terverifikasi (602 test). F3 belum di-commit/merge/push.
- File yang berubah: `AUTO_OFFICE_EXECUTION_LOG.md` (entri ini).

## 2026-11-14 - F3 sisa lingkup dan status commit

- Fase/lane: F3 penutup, branch `autooffice/f1`.
- Masalah: belum seluruh lingkup F3 selesai; beberapa item menunggu eksternal.
- Resolusi/sisa:
  - Visual layer deck-studio belum dimulai.
  - Google live smoke membutuhkan OAuth.
  - Rename repo GitHub menunggu persetujuan.
  - Belum ada commit/merge/push; perubahan F3 masih uncommitted.
- Efek samping: F3 belum boleh dianggap selesai penuh atau di-merge.
- Catatan/verifikasi: tidak ada klaim visual layer atau Google live selesai.
- File yang berubah: `AUTO_OFFICE_EXECUTION_LOG.md` (entri ini).

## 2026-11-15 - Hapus PDF/COM dan render deck dengan Arial

- Masalah: jalur PDF/COM membuat build bergantung pada Microsoft Office dan Windows, menanam font ke PPTX, serta menyisakan dependensi `pywin32`/`pypdf`; theme deck masih memakai Plus Jakarta Sans.
- Resolusi:
  - PDF dan COM dihapus dari produksi: `src/autooffice/pdf/**`, `src/autooffice/docx/stages/{office,pdf}.py`, `OutputTarget.PDF`, dan font embedding dihapus.
  - Dependensi `pywin32`, `pypdf`, dan extra `windows` dihapus; CLI hanya menerima target `docx` untuk `.md` serta `pptx,slides` untuk `.yaml`; `pdf` dan `all` ditolak.
  - Theme deck memakai `Arial`. `Liberation Sans` Regular/Bold dibundel hanya untuk pengukuran layout; tidak ada font yang ditanam ke PPTX. Aset dan installer Plus Jakarta Sans dihapus.
  - `autooffice doctor` memeriksa `font-assets` bundled (keberadaan dan hash), bukan font terpasang.
  - Langkah gate baru `removed-features`: mendeteksi impor terlarang, path terlarang (termasuk `plus-jakarta-sans`), serta dependency/extra/konfigurasi yang dihapus.
- Pembersihan mesin (bukti):
  - 4 nilai registry font Plus Jakarta Sans HKCU dan 4 TTF dihapus; `WM_FONTCHANGE` disiarkan; enumerasi GDI menunjukkan 0 family Jakarta.
  - Instalasi admin sementara LibreOffice dihapus: 2.037.820.221 byte / 21.012 file; tidak ada sisa registry, AppData, atau uninstaller LibreOffice.
  - Cache/generated repo sekitar 30 MB dihapus; `pypdf` dan `pywin32` dihapus dari `.venv`; MS Office tidak disentuh.
- Catatan/verifikasi:
  - Gate PASS: 14 langkah, `3214 passed, 9 deselected`; coverage global 90,68%.
  - Full suite: 3.223 passed. Acceptance + wheel `-m slow`: 2 passed.
  - Smoke build DOCX dan PPTX OK; PPTX tidak memuat font ter-embed.
- File yang berubah: `src/autooffice/**`, `tests/**`, `tools/**`, `docs/**`, `pyproject.toml`, `uv.lock`, `README.md`, `AGENTS.md`, `AUTO_OFFICE_PLAN.md`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-15 - Arsip riwayat dan aturan agent

- Masalah: pelajaran dari insiden sebelumnya hanya ada di log naratif tanpa pemetaan ke commit, sehingga sulit ditelusuri; agent baru tidak mewarisi aturan proyek dan berisiko mengulang kesalahan yang sama (target `pdf`/`all`, font ditanam ke PPTX, dokumen aktif menyebut perilaku lama, cleanup yang tidak tuntas sampai registry dan file).
- Resolusi:
  - Invarian proyek ditambahkan ke `AGENTS.md`: 7 invarian engineering, larangan, dan definition of done.
  - `docs/dev/agent-rules.md` memuat 17 aturan agent; setiap aturan mencantumkan alasan dari insiden nyata dan mekanisme penegakan (gate, test, atau checker).
  - `docs/dev/release.md` menetapkan prosedur rilis, ekspor arsip, restore dari bundle, dan aturan imutabilitas arsip.
  - `archive/autooffice-history/` berisi `lessons.jsonl` dengan 48 lessons dan `eval-cases.md` dengan 16 eval case, plus `README.md` untuk cara pakai dan pemulihan.
  - `tests/agent_eval/` menegakkan kontrak agent secara executable (23 fungsi test): target yang dihapus, larangan embedding font, dokumen usang, dan kepatuhan arsip.
  - `tools/history/export_archive.py` menghasilkan bundle seluruh ref (`git bundle --all` + `verify`), snapshot log persis pada tag, `history-map.md`, salinan korpus (`agent-rules.md`, `lessons.jsonl`, `eval-cases.md`), dan `SHA256SUMS` yang diverifikasi ulang.
  - `check_no_legacy` menambahkan `archive/autooffice-history/` ke direktori yang diizinkan; tidak ada direktori `archive/**` lain yang diizinkan.
- Catatan/verifikasi:
  - Gate 14 langkah PASS: `3252 passed, 9 deselected`; coverage global 90,68% (line 92,65%, branch 85,56%); 8 modul kritis 100%; docs 112 dokumen, 806 tautan, 29 TOC, 61 entri registry, Broken 0; test-quality 0; no-legacy 0; removed-features 0; python-style 0; ruff, mypy, import-linter, dan lock lulus.
  - `uv run python tools/quality/check_docs.py` setelah entri ini: Broken 0.
  - Release GitHub `v1.0.0` memuat aset arsip: `autooffice-v1.0.0.bundle` 4,3 MB, `AUTO_OFFICE_EXECUTION_LOG.md`, `history-map.md`, `agent-rules.md`, `lessons.jsonl`, `eval-cases.md`, dan `SHA256SUMS`; mirror privat ada di `NioHast/autooffice-history`.
- File yang berubah: `AGENTS.md`, `README.md`, `docs/**`, `archive/**`, `tests/**`, `tools/**`.

## 2026-11-15 - Seragamkan ekstensi YAML

- Masalah: repo mencampur `.yml` dan `.yaml` untuk format yang sama sehingga pencarian, dokumentasi, dan tooling tidak konsisten.
- Resolusi:
  - Empat berkas data di-rename dengan `git mv` ke `.yaml`: `src/autooffice/docx/data/formats/undip-msi/format.yml` menjadi `format.yaml`, dan `src/autooffice/docx/data/structures/{assignment,proposal,thesis}/structure.yml` menjadi `structure.yaml`.
  - Referensi kode diperbarui di `src/autooffice/docx/config/**` dan `src/autooffice/docx/stages/**`, termasuk path yang dibaca `load_format`/`load_structure`, label error, dan docstring.
  - Nama intermediate `pandoc-metadata.yml` menjadi `pandoc-metadata.yaml` di `stages/pandoc.py` dan seluruh test yang membuat atau mengukurnya.
  - Test, fixture, contoh, `AGENTS.md`, `docs/user/**`, `docs/dev/**`, `docs/contracts/**`, `docs/README.md`, dan README data diperbarui. ADR `docs/dev/decisions/**` serta arsip historis dibiarkan karena catatan lampau.
  - Contoh ekstensi asing pada test target CLI memakai `.json`, bukan `.yml`, agar tidak ada contoh `.yml` aktif yang tersisa.
- Catatan/verifikasi: `git ls-files '*.yml'` kosong; gate 14 langkah PASS (`3252 passed, 9 deselected`, coverage global 90,68%, 8 modul kritis 100%); docs 112 dokumen, 806 tautan, 29 TOC, 0 broken; test-quality 0; no-legacy 0; removed-features 0; python-style 0; identifiers/source-style 0; ruff, mypy, import-linter, dan lock lulus.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `AGENTS.md`, `docs/README.md`, `docs/contracts/docx.md`
  - `docs/dev/architecture.md`, `docs/dev/contributing.md`, `docs/dev/formats.md`, `docs/dev/glossary.md`
  - `docs/dev/repo-map.md`, `docs/dev/test-quality.md`, `docs/dev/docx/page.md`, `docs/dev/docx/styles.md`
  - `docs/dev/pipeline/stages.md`, `docs/dev/learn/00-start-here.md`, `docs/dev/learn/01-mental-model.md`, `docs/dev/learn/02-first-build.md`
  - `docs/dev/learn/03-pipeline-stages.md`, `docs/dev/learn/05-testing-and-debugging.md`, `docs/dev/learn/06-change-recipes.md`, `docs/user/document-format.md`
  - `docs/user/single-file.md`, `examples/README.md`, `examples/assignment-single/document.md`, `examples/proposal-single/document.md`
  - `examples/thesis-single/document.md`, `src/autooffice/docx/config/__init__.py`, `src/autooffice/docx/config/common.py`, `src/autooffice/docx/config/format.py`
  - `src/autooffice/docx/config/structure.py`, `src/autooffice/docx/data/README.md`, `src/autooffice/docx/data/formats/undip-msi/format.yaml`, `src/autooffice/docx/data/structures/assignment/structure.yaml`
  - `src/autooffice/docx/data/structures/proposal/structure.yaml`, `src/autooffice/docx/data/structures/thesis/structure.yaml`, `src/autooffice/docx/package/tables.py`, `src/autooffice/docx/stages/front_matter.py`
  - `src/autooffice/docx/stages/pandoc.py`, `src/autooffice/docx/stages/sections.py`, `src/autooffice/docx/stages/style_reference.py`, `tests/cli/test_targets.py`
  - `tests/docx/test_docx_config.py`, `tests/docx/test_front_matter.py`, `tests/docx/test_pandoc_stage.py`, `tests/packaging/test_autooffice_package.py`
  - `tests/packaging/test_wheel_contents.py`

## 2026-11-15 - Prasyarat runtime dan development di README

- Masalah: README mencampur prasyarat runtime dan development serta tidak menegaskan bahwa dependency transitif dipasang otomatis.
- Resolusi: bagian Prasyarat dipecah menjadi Runtime dan Development, hanya memuat kebutuhan langsung, plus daftar paket yang tidak perlu dipasang manual.
- Catatan/verifikasi: `check_docs` 0 broken; `doctor` memeriksa Pandoc dan aset font.
- File yang berubah: `README.md`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-15 - Ganti Mermaid dengan PlantUML

- Masalah: Mermaid/mmdc membutuhkan Node.js + Chromium (~725 MB), cakupan UML terbatas, dan menambah permukaan dependensi yang tidak sejalan dengan build offline.
- Resolusi: engine diagram diganti PlantUML 1.2026.10 + Java 21; renderer `deck/media/plantuml.py` dan stage DOCX `stages/plantuml.py`; StageName `PLANTUML`; sumber `.puml`; fence `{.plantuml}`; cache `cache/plantuml`; `-secure`, Smetana, dpi 192, stdin/stdout `-pipe`; doctor check `plantuml`; guard `removed-features` menolak path Mermaid dan `.mmd`; dokumen/ADR 0014 diperbarui; Mermaid dihapus.
- Catatan/verifikasi: gate 14 langkah PASS; `3445 passed, 9 deselected`; coverage 90,95%; acceptance demo deck `1 passed` dengan PlantUML nyata; build PPTX 24 slide 0 temuan; DOCX dengan diagram PNG tertanam; dua render identik (deterministik); `removed-features`/no-legacy 0.
- File yang berubah: `src/**`, `tests/**`, `tools/**`, `docs/**`, `examples/**`, `README.md`, `AGENTS.md`, `pyproject.toml`, `uv.lock`, `pytest.ini`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-15 - Perbaikan audit test PlantUML

- Masalah: audit manual menemukan `-secure` hanya diuji terhadap fake, smoke nyata selalu ter-skip, flag Job Object tidak diassert, cache symlink valid bisa lolos, dan validasi cache/PNG DOCX lebih lemah dari deck; `deck/media/plantuml` juga belum masuk critical coverage.
- Resolusi:
  - Test nyata `-secure`/`!include` ditambahkan; smoke memakai `find_plantuml`; flag dan hak akses Job Object diassert.
  - Cache symlink ditolak; validasi PNG/cache DOCX disetarakan dengan deck, termasuk paritas env kosong; doctor menandai versi PlantUML yang tidak terbaca.
  - `autooffice.deck.media.plantuml` masuk `CRITICAL_MODULES`; test duplikat digabung/dihapus dan test perilaku pengganti ditambah.
  - Versi paket dinaikkan ke `2.0.1` pada metadata, dokumentasi, test versi, dan lock.
- Catatan/verifikasi: gate PASS; `3449 passed, 8 deselected`; coverage 90,92%; critical PlantUML 100%; test media nyata 4 integration lulus. `uv lock` memperbarui autooffice v2.0.0 -> v2.0.1; targeted version test `43 passed`; `check_docs` 0 broken.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `pyproject.toml`, `uv.lock`, `tools/quality/check_coverage.py`
  - `src/autooffice/__init__.py`, `src/autooffice/cli/doctor.py`, `src/autooffice/deck/media/plantuml.py`, `src/autooffice/docx/stages/plantuml.py`
  - `tests/cli/test_cli.py`, `tests/cli/test_cli_lazy.py`, `tests/cli/test_doctor.py`, `tests/cli/test_doctor_checks.py`
  - `tests/contract/test_f0_scaffold.py`, `tests/deck/media/test_plantuml.py`, `tests/deck/media/test_plantuml_security.py`
  - `tests/deck/render/pptx/test_diagram.py`, `tests/docx/test_plantuml_docx.py`, `tests/tools/test_coverage_policy.py`, `tests/tools/test_removed_features.py`
  - `docs/dev/learn/00-start-here.md`, `docs/dev/packaging.md`

## 2026-11-15 - Optimasi performa dan determinisme Pandoc

- Masalah: build DOCX mengulang render PlantUML antar-build, hashing C14N
  dipanggil 241 kali per build, layout deck mengukur teks yang sama berulang
  kali, coverage memindai seluruh binding secara kuadratik, pembacaan versi
  PlantUML menyalakan JVM, dan output Pandoc tidak deterministik karena
  timestamp serta path absolut di `docProps/custom.xml`.
- Resolusi:
  - Cache PlantUML DOCX persisten di `.laporan/cache/plantuml`; kunci cache
    memuat hash render, opsi render, dan fingerprint executable (path,
    `mtime_ns`, ukuran), dengan sidecar JSON untuk lookup saat engine tidak
    tersedia; symlink dan junction ditolak.
  - Deteksi perubahan pohon XML yang sama pada stage DOCX memakai `tree_digest`
    (SHA-256 serialisasi langsung) menggantikan C14N; C14N tetap dipakai untuk
    idempotensi byte dan perbandingan antar-pohon.
  - Pengukuran teks dan kode deck memakai `lru_cache` 8.192 entri dengan kunci
    nilai tipografi yang sudah diresolusi.
  - `build_coverage_plan` dan `collect_coverage` memakai indeks binding per key
    dan per slide, bukan pemindaian ulang seluruh binding.
  - Versi PlantUML dibaca dari `META-INF/MANIFEST.MF` field
    `Implementation-Version` tanpa JVM; probe subprocess `--version` hanya
    menjadi fallback.
  - Pandoc dipanggil dengan `--to=docx` eksplisit dan
    `SOURCE_DATE_EPOCH=1577836800`; `custom.xml` disanitasi sehingga `csl` dan
    `bibliography` memakai basename, bukan path absolut checkout.
- Catatan/verifikasi:
  - Angka benchmark lane optimasi di mesin pengembangan: layout 2,62x cold dan
    19,3x warm; coverage 16x dan 7,86x; versi manifest 11,5x; `tree_digest`
    sekitar 12x; cache PlantUML DOCX 4x cold dan 2,4x warm. Angka ini hasil
    pengukuran, bukan ambang test.
  - Verifikasi lane dokumen/versi: `check_docs` 113 dokumen, 831 tautan, 30 TOC,
    62 entri registry, Broken 0; `tests/docx/test_command.py` 2 passed; test
    versi `tests/cli/test_cli.py` + `tests/cli/test_cli_lazy.py` +
    `tests/contract/test_f0_scaffold.py` 43 passed; test targeted cache
    PlantUML, manifest, `tree_digest`, measurement, dan coverage 44 passed;
    `uv lock --check` lulus setelah `autooffice` 2.0.1 -> 2.1.0 dan
    `uv sync --extra dev --extra google --reinstall-package autooffice`.
  - Gate penuh tidak dijalankan ulang di lane dokumen/versi ini; file produksi
    performa dimiliki lane lain.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `pyproject.toml`, `uv.lock`
  - `src/autooffice/__init__.py`, `src/autooffice/deck/layout/measure.py`,
    `src/autooffice/deck/media/plantuml.py`
  - `src/autooffice/deck/model/coverage.py`,
    `src/autooffice/deck/render/pptx/coverage.py`
  - `src/autooffice/docx/package/heading_numbering.py`,
    `src/autooffice/docx/package/layout.py`,
    `src/autooffice/docx/package/tables.py`, `src/autooffice/docx/package/xml.py`
  - `src/autooffice/docx/stages/blank_lines.py`,
    `src/autooffice/docx/stages/captions.py`,
    `src/autooffice/docx/stages/code.py`,
    `src/autooffice/docx/stages/equations.py`
  - `src/autooffice/docx/stages/lists.py`,
    `src/autooffice/docx/stages/normalize.py`,
    `src/autooffice/docx/stages/numbering.py`,
    `src/autooffice/docx/stages/page_numbers.py`
  - `src/autooffice/docx/stages/pandoc.py`,
    `src/autooffice/docx/stages/plantuml.py`,
    `src/autooffice/docx/stages/sections.py`,
    `src/autooffice/docx/stages/toc.py`
  - `tests/cli/test_cli.py`, `tests/cli/test_cli_lazy.py`,
    `tests/contract/test_f0_scaffold.py`
  - `tests/deck/layout/test_measure.py`,
    `tests/deck/layout/test_measure_edges.py`,
    `tests/deck/media/test_plantuml.py`
  - `tests/deck/model/test_coverage.py`,
    `tests/deck/render/pptx/test_renderer_coverage.py`
  - `tests/docx/test_pandoc_determinism.py`, `tests/docx/test_pandoc_stage.py`,
    `tests/docx/test_plantuml_docx.py`, `tests/docx/test_tree_digest.py`
  - `tests/fixtures/golden/docx/minimal/baseline.json`
  - `docs/contracts/plantuml.md`, `docs/dev/docx/package.md`,
    `docs/dev/learn/00-start-here.md`, `docs/dev/packaging.md`
  - `docs/dev/performance.md`, `docs/dev/pipeline/stages.md`

## 2026-11-17 - Lane terms: marker non-body, footnote, dan masking kode

- Masalah: marker `{{?…?}}` di heading, caption, dan sel tabel tidak dihapus
  walau sudah masuk review; footnote di `word/footnotes.xml` tidak diproses
  apply/verify; masking inline code dan HTML `<pre>`/`<code>` melewati batas
  blok sehingga tabel/gambar nyata tidak divalidasi dan raw `sectPr` masuk
  `<pre>`. Parser Markdown untuk fences tidak mengaktifkan tabel sehingga code
  span menelan tabel tanpa baris kosong. Metrik `skipped_non_body` hilang,
  label footnote memakai nomor paragraf, dan verify melewati semua paragraf
  non-prosa seragam italic.
- Resolusi:
  - Marker dihapus di semua paragraf non-kode, termasuk heading, caption,
    sel tabel, dan footnote; `IstilahReview` hanya dipasang pada prosa.
  - Apply/verify memproses `word/footnotes.xml`; `TermsStage.mutates`,
    `_RAW_STAGE_SPECS`, dan `_KNOWN_PARTS` mencantumkan part itu.
  - `markdown/parser.py` menyatukan parser `commonmark + table` untuk fences
    dan blocks; code span dibatasi blok inline/baris kosong, `<code>` berhenti
    di batas blok, `<pre>` boleh sampai EOF.
  - `skipped_non_body` dan `markers_removed_non_body` dipertahankan;
    `ReviewItem` memakai label `Catatan kaki <w:id>`.
  - Pengecualian uniform italic dipersempit ke style caption
    (`names.is_caption_style`); `IstilahAsing`/`IstilahReview` tetap
    dilaporkan di caption seragam italic.
  - Dokumen terms, pipeline stages, package part, dan audit register
    diselaraskan.
- Efek samping: verifikasi menolak marker sisa dan styling istilah di
  paragraf non-prosa; caption dengan `captions.*.font.italic: true` tetap
  lolos selama seragam italic dan tanpa style istilah.
- Verifikasi: `uv run pytest -q` 3.990 passed, 2 skipped, 8 deselected;
  `uv run python tools/quality/gate.py` exit 0, coverage 91,22%; build tiga
  contoh dua kali menghasilkan sha256 dan halaman tetap (thesis 21, proposal
  9, assignment 8); `git diff main --check` bersih.
- Catatan: `stages/plantuml.py` masih memakai instance `MarkdownIt` sendiri;
  penyatuan parser itu di luar lane terms.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/dev/audit-register.md`,
    `docs/dev/docx/package.md`, `docs/dev/docx/terms.md`,
    `docs/dev/learn/03-pipeline-stages.md`,
    `docs/dev/pipeline/stages.md`
  - `src/autooffice/docx/markdown/blocks.py`,
    `src/autooffice/docx/markdown/fences.py`,
    `src/autooffice/docx/markdown/parser.py`
  - `src/autooffice/docx/pipeline.py`, `src/autooffice/docx/stages/terms.py`,
    `src/autooffice/docx/stages/validate.py`
  - `src/autooffice/docx/terms/apply.py`, `src/autooffice/docx/terms/model.py`,
    `src/autooffice/docx/terms/verify.py`
  - `tests/docx/test_document.py`, `tests/docx/test_front_matter.py`,
    `tests/docx/test_pipeline.py`, `tests/docx/test_stages_terms.py`,
    `tests/docx/test_validate_captions.py`

## 2026-11-17 - Perbaikan prefix caption, front matter, dan gambar sel tabel

- Fase/lane: lane `fix/caption-prefix`, branch `fix/caption-prefix`; setelah merge `main` `0d95bc4`.
- Masalah:
  - Prefix caption lama meninggalkan label atau nomor ganda saat label/separator berubah, mis. `Tabel:1.1 1.1 Data`.
  - Aturan batas dan tanda baca ditulis terpisah di tiga regex sehingga tanda baca tanpa spasi (`Tabel 1.1:Data`, `Tabel 1.1.Data`) lolos dan mengulang nomor.
  - Fail-loud prefix Inggris hanya berjalan setelah Heading 1 body, sehingga dokumen tanpa heading tidak memeriksa prefix.
  - Label spec yang memuat angka (`Table2`, `Figure2`) terpotong.
  - Stage `captions` memindai tabel dan gambar front matter sehingga tabel resmi tanpa caption gagal build.
  - Gambar di dalam sel tabel diberi `ImageCaption` dan diwajibkan alt text, padahal caption tabel menjadi konteks sel.
- Resolusi:
  - Satu parser `parse_caption_prefix` menjadi sumber aturan label, nomor, tanda baca, dan batas; `caption_prefix_re`, `historical_caption_prefix_re`, dan `_rejected_caption_prefix` memakai builder/parser yang sama.
  - Batas nomor diperiksa sebelum tanda baca: karakter setelah nomor tidak boleh huruf, angka, atau underscore; tanda baca `[.,:;!?)\]]*` selalu dikonsumsi dan spasi dinormalisasi menjadi satu.
  - Fail-loud memakai keanggotaan front matter, bukan `current_chapter`; seluruh caption body diperiksa, termasuk dokumen tanpa Heading 1.
  - `front_matter_elements` membatasi caption ke elemen setelah Heading 1 bab body pertama; tanpa heading body seluruh dokumen tetap body.
  - `iter_image_paragraphs` dan `check_text` melewati gambar di sel tabel; indeks marker tabel memakai basis absolut yang sama dengan `format_tables`.
  - Merge `main` `0d95bc4` menyatukan perbaikan terms (masking bersama, footnote, caption italic) dengan perbaikan output atomic, urutan/indeks daftar, dan validasi config. Konflik diselesaikan dengan mempertahankan kedua sisi: `validate.py` memakai `masked_lines` bersama plus indeks baris tabel caption, sedangkan test, `stages.md`, register audit, dan log memuat terms dan caption.
- Efek samping:
  - Dokumen dengan prefix caption `Table`/`Figure` tanpa label spec kini gagal build; label harus dikonfigurasi eksplisit.
  - Tabel dan gambar front matter tidak lagi mendapat caption atau validasi caption otomatis.
- Catatan/verifikasi:
  - `uv run pytest -q`: 4128 passed, 10 deselected.
  - `uv run python tools/quality/gate.py`: exit 0.
  - Test fokus: tabel kebenaran 11 kasus, integrasi `CaptionsStage` untuk `Tabel 1.1:Data` dan `Table 1.1:Data`, dokumen tanpa Heading 1, idempotensi 2x, serta test struktural parser vs renumber untuk label spec/default/historis dan test batas regex helper.
  - Build dua kali dengan PlantUML 1.2026.10 dan JRE `autooffice-plantuml`, identik byte:
    - `thesis-single`: `b83cf42bebe3872185e75248e2e2b9b3acb33dbf7f97235390cf78a5acdb13e6`, 21 halaman.
    - `proposal-single`: `13dcf5c4087e074028a7bff61f7c7c042a75b358937d18586ad9c1b75d7318ae`, 9 halaman.
    - `assignment-single`: `ddb1e84f0d3e0f73247eb6abd7510ea7b8808751c8133fcf84fa153d8e40b5fe`, 8 halaman.
  - Halaman dibaca Word COM read-only tanpa F9.
  - `git diff main --check` bersih.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/dev/audit-register.md`, `docs/dev/docx/captions.md`
  - `docs/dev/pipeline/stages.md`, `docs/dev/python-315-style.md`
  - `src/autooffice/docx/package/captions.py`, `src/autooffice/docx/stages/captions.py`, `src/autooffice/docx/stages/validate.py`
  - `tests/docx/test_stages_captions.py`, `tests/docx/test_validate_captions.py`

## 2026-11-17 - Penutupan prefix caption: label historis, suffix, dan ADR

- Fase/lane: lane `fix/caption-prefix`, branch `fix/caption-prefix`.
- Masalah:
  - Fallback label-only hanya memakai label spec aktif sehingga label default lama
    (`Gambar 3D`, `Tabel 3D Data`) tertinggal saat label aktif berbeda.
  - Label Inggris bersufiks (`Table2`, `Table1.1`, `Figure2`) lolos tanpa error.
  - Test struktural lama menurunkan expected dari parser dan mengulang kombinasi
    default/spec, sehingga tidak bisa menangkap divergensi aturan batas.
- Resolusi:
  - Fallback label-only memakai himpunan label dikenal (spec aktif + default
    `Tabel`/`Gambar`); label yang ditolak tidak ikut dihapus dan tetap fail-loud
    bila nomor terbaca.
  - Parser mendeteksi label ditolak yang diikuti huruf/angka sebelum nomor;
    label spec yang dikonfigurasi (mis. `Table2`) menang dan tidak error.
  - Test struktural memakai expected literal untuk tiga sumber label (default,
    spec, historis); ADR 0023 mencatat kontrak fail-loud.
- Catatan/verifikasi:
  - `uv run pytest -q`: 4135 passed, 10 deselected.
  - `uv run python tools/quality/gate.py`: exit 0.
  - Build tiga contoh dua kali identik byte: thesis `b83cf42b…` 21 halaman,
    proposal `13dcf5c4…` 9 halaman, assignment `ddb1e84f…` 8 halaman; halaman
    dibaca Word COM read-only tanpa F9.
  - `git diff main --check` bersih.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/decisions/0023-caption-prefix-fail-loud.md`,
    `docs/decisions/README.md`, `docs/dev/audit-register.md`,
    `docs/dev/docx/captions.md`, `docs/dev/python-315-style.md`
  - `src/autooffice/docx/package/captions.py`, `tests/docx/test_stages_captions.py`

## 2026-11-19 - Akurasi prosa contoh pasca cutover

- Fase/lane: `docs/examples-current`, branch `docs/examples-current`; basis `bd65157`.
- Masalah:
  - Tiga contoh masih menjelaskan stage engine lama; model dua lapis filter AST
    dan package pass belum tercermin.
  - `autooffice check` digambarkan memvalidasi aset dan path gambar, padahal
    implementasinya hanya front matter, caption, alt text, dan urutan heading.
  - `examples/README.md` memuat pohon artefak lama (`manifest` di `.laporan` dan
    `--keep-intermediate`) serta angka matriks yang tidak sesuai isi contoh.
  - Prosa menganggap kunci `structure` menentukan urutan dan penomoran.
- Resolusi:
  - Prosa pipeline diganti menjadi dua lapis: filter JSON (`captions`, `toc`,
    `equations`, `lists`, `terms`, `frontmatter`) pada AST sebelum DOCX, lalu
    package pass (`section`, numbering, field, verifikasi) pada OOXML.
  - Klaim `check` diselaraskan dengan `validate/`: front matter, caption tabel,
    alt text gambar, dan urutan Heading 1 body; klaim validasi path dihapus.
  - Pohon artefak menjadi `out/Tugas.docx`, `out/build.json`, dan
    `out/Tugas.pandoc.docx` hanya dengan `--keep`; matriks dihitung ulang.
  - Fixture `04-tanpa-heading-1.md` menjelaskan `CFG-BODY-ORDER` dari
    `validate/body_order.py`; snapshot tidak diregenerasi pada commit itu karena
    F01 belum merge.
- Efek samping:
  - `tools/parity/corpus/snapshots/` tidak disentuh pada commit itu; snapshot
    diregenerasi setelah F01 dan docs-dev merge (lihat entri berikutnya).
  - Front matter dan struktur dokumen contoh tidak berubah.
- Catatan/verifikasi:
  - Diperbarui: snapshot diregenerasi di `db4c36a`; `snapshot.py --check` hijau
    pada 13 berkas.
  - `uv run python -m autooffice check` tiga contoh bersih.
  - `uv run pytest tests/formats -q`: 37 passed, 1 skipped.
  - Build saat itu (pre-F01) dua kali identik byte:
    - thesis `65a5b1c68d038707b69f4f4ba3a7d51d1a4d376e2603d4be37132aa48e6cc5a0`, 21 halaman.
    - proposal `3144e328351ae1f99438fe519d37f498ef21534da3112b10c55804e6a7e47404`, 9 halaman.
    - assignment `a1dc504045a53fa01e4826821f1847b5dfe26637aba37b7f11b1f5332017abc9`, 8 halaman.
  - Halaman dibaca Word COM read-only di skrip luar repo.
  - `git grep -n "keep-intermediate\|format\.yaml\|structure\.yaml\|\.laporan" -- examples` kosong.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `examples/README.md`,
    `examples/assignment-single/.gitignore`,
    `examples/assignment-single/document.md`,
    `examples/proposal-single/document.md`,
    `examples/thesis-single/document.md`,
    `tools/parity/corpus/docs/04-tanpa-heading-1.md`

## 2026-11-19 - Regenerasi snapshot pasca-cutover

- Fase/lane: `docs/examples-current`, branch `docs/examples-current`; setelah merge `main` `880bd14` (F01 dan docs-dev), commit snapshot `db4c36a`.
- Masalah:
  - Snapshot korpus dan contoh usang setelah cakupan `terms` berubah menjadi
    body dan back saja (cover, front matter, TOC, sel tabel, dan daftar pustaka
    dilewati).
  - Staging aset sitasi menyalin `citation.csl` dan `references.bib` ke
    workspace, sehingga hash DOCX berubah.
- Resolusi:
  - `uv run python tools/parity/corpus/snapshot.py` dijalankan ulang setelah
    merge `main` `880bd14`.
  - Seluruh snapshot ditulis ulang; `snapshot.py --check` exit 0 dengan 13
    berkas mutakhir.
- Efek samping:
  - 11 snapshot berubah: 3 `example-*` berubah `source_sha256`, teks paragraf,
    dan `docx_sha256`; thesis juga `paragraph_count` 148 -> 142. Tujuh korpus
    sukses hanya `docx_sha256`; `04-tanpa-heading-1` hanya `source_sha256`
    dengan `docx_sha256` tetap `null`; 2 fixture error tidak berubah.
- Catatan/verifikasi:
  - `snapshot.py --check`: exit 0, `Snapshot mutakhir: 13 berkas`; tiga
    `[ERROR]` adalah fixture negatif yang memang diharapkan.
  - Build tiga contoh dua kali identik byte: thesis `4d88e5027c1190c48e17530f8faed6d0a18485d4a6ee0965a332d31864347bfb` 21 halaman,
    proposal `5bec063792831118eb3800b69e8f4bff9ab6febb5105428659dcbcda0e126ead` 9 halaman,
    assignment `fb39ae0934fc289854e526a995db88d47dc5aa5457e1939bcb334d65d3eff1e1` 8 halaman.
  - `uv run python tools/quality/check_docs.py`: Broken 0.
  - `uv run pytest tests/formats -q`: 37 passed, 1 skipped.
- File yang berubah:
  - 11 berkas di `tools/parity/corpus/snapshots/`, `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-19 - Baseline keluaran ditetapkan

- Fase/lane: `docs/baseline`, branch `docs/baseline`; basis `main` `ff40043`.
- Masalah:
  - SHA-256 dan jumlah halaman tiga contoh hanya ada di percakapan dan entri
    log tersebar; tidak ada halaman rujukan yang mencatat baseline secara utuh.
  - Tanpa halaman rujukan, perubahan hash atau halaman tidak bisa dibedakan
    dari regresi saat engine, filter, `reference.docx`, atau contoh berubah.
- Resolusi:
  - Menambahkan `docs/dev/baseline.md` berisi tabel baseline, kondisi
    pengukuran, cara verifikasi, aturan perubahan, dan batas cakupan.
  - Menautkan halaman itu dari `docs/dev/README.md` di dekat `prevention.md`.
- Catatan/verifikasi:
  - Baseline commit `ff40043`:
    - thesis-single `4d88e5027c1190c48e17530f8faed6d0a18485d4a6ee0965a332d31864347bfb`, 21 halaman.
    - proposal-single `5bec063792831118eb3800b69e8f4bff9ab6febb5105428659dcbcda0e126ead`, 9 halaman.
    - assignment-single `fb39ae0934fc289854e526a995db88d47dc5aa5457e1939bcb334d65d3eff1e1`, 8 halaman.
  - `uv run python tools/quality/check_docs.py`: Broken 0.
  - `uv run python tools/quality/gate.py`: exit 0.
  - `git status --porcelain` bersih setelah commit.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/dev/README.md`, `docs/dev/baseline.md`.

## 2026-11-19 - Materialized Markdown ditulis sekali

- Fase/lane: `refactor/single-write`, branch `refactor/single-write`; basis `main` `1f51b2c`.
- Masalah:
  - Satu keluaran materialized diserialisasi hingga tiga kali: `render_plantuml`
    menulis Markdown, `strip_front_matter_file` membacanya lalu menulis ulang,
    dan `materialize_section_break_file` membacanya lalu menulis ulang lagi.
  - Kegagalan di tengah meninggalkan berkas materialized setengah jadi; shim
    tulis-ulang lama tetap hidup setelah pipeline memakai transformasi murni.
  - `render_plantuml` DOCX hanya dipakai test dan ekspor, bukan produksi.
- Resolusi:
  - Tahap PlantUML memakai `render_plantuml_text`: PNG tetap dirender, Markdown
    tidak ditulis.
  - Pipeline menghitung `render_plantuml_text` -> `strip_front_matter` ->
    `materialize_section_breaks` di memori, lalu memanggil `write_markdown`
    satu kali.
  - Sumber lengkap termasuk front matter tetap diserahkan ke tahap PlantUML
    agar nomor baris error menunjuk `document.md` asli.
  - `strip_front_matter_file`, `materialize_section_break_file`, dan
    `render_plantuml` DOCX dihapus; test PlantUML memakai komposisi
    `render_plantuml_text` + `write_markdown`.
- Bukti:
  - Spy `Path.write_text` pada materialized: 3 penulisan sebelum, 1 sesudah;
    test baru gagal di kode lama (`assert 3 == 1`).
  - Golden materialized lama vs baru identik untuk fixture front matter +
    PlantUML + marker section.
  - Error PlantUML menunjuk `document.md:10` untuk fence rusak di baris 10.
  - Build tiga contoh dua kali identik byte: thesis `4d88e5027c1190c48e17530f8faed6d0a18485d4a6ee0965a332d31864347bfb` 21 halaman,
    proposal `5bec063792831118eb3800b69e8f4bff9ab6febb5105428659dcbcda0e126ead` 9 halaman,
    assignment `fb39ae0934fc289854e526a995db88d47dc5aa5457e1939bcb334d65d3eff1e1` 8 halaman.
  - `uv run python tools/quality/gate.py`: exit 0.
  - `uv run python tools/parity/corpus/snapshot.py --check`: exit 0, 13 berkas mutakhir.
  - Halaman dibaca Word COM read-only tanpa F9.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/docx.md`,
    `docs/contracts/plantuml.md`, `docs/dev/docx-engine.md`,
    `docs/dev/prevention.md`
  - `src/autooffice/docx/engine/pipeline.py`,
    `src/autooffice/docx/engine/metadata.py`,
    `src/autooffice/docx/engine/section_break.py`,
    `src/autooffice/docx/plantuml/materialize.py`,
    `src/autooffice/docx/plantuml/__init__.py`,
    `src/autooffice/docx/plantuml/options.py`
  - `tests/docx/test_pipeline_single_write.py`,
    `tests/docx/test_pipeline_determinism.py`,
    `tests/docx/test_plantuml_stage.py`

## 2026-11-19 - Perbaikan pipeline lanjutan

- Fase/lane: verifikasi `main` `f5de8aa` setelah empat lane merge; docs di branch `docs/konfirmasi-baseline-pipeline`.
- Masalah:
  - Keputusan citeproc dihitung dari dua sumber: `_citeproc_requested` hanya memeriksa direktori sumber, sedangkan `resolve_citation_assets` juga mencari di direktori format/reference. Aset sitasi bisa di-stage dan `--csl`/`--bibliography` dikirim tanpa `--citeproc`.
  - Materialized Markdown diserialisasi hingga tiga kali (`render_plantuml`, `strip_front_matter_file`, `materialize_section_break_file`); kegagalan di tengah meninggalkan berkas setengah jadi.
  - `tools/parity/compare_docx.py` hanya membandingkan `word/document.xml` dan footer, sehingga DOCX dengan body sama tetapi `docProps` rusak tetap dinyatakan parity.
  - Path intermediate `<stem>.pandoc.docx` dihitung terpisah di `engine/pipeline.py` dan `cli/docx_build.py`; perubahan satu sisi bisa membuat intermediate tertinggal atau salah dihapus.
- Resolusi:
  - `CitationAssets.requested` menjadi satu sumber keputusan untuk `--citeproc`, flag aset, dan H1 bibliografi; `_citeproc_requested` dihapus dan resolusi aset dipanggil sekali di `build_document`.
  - Pipeline menghitung `render_plantuml_text` -> `strip_front_matter` -> `materialize_section_breaks` di memori lalu memanggil `write_markdown` satu kali; shim tulis-ulang lama dihapus.
  - Comparator membaca `docProps/custom.xml`, `docProps/core.xml`, dan `docProps/app.xml` lalu membandingkan nilai properti per nama; `pid` dan urutan hanya dicatat, statistik turunan `app.xml` diabaikan.
  - `docx/paths.py` menyediakan `intermediate_path` sebagai satu sumber nama intermediate untuk engine dan CLI.
- Efek samping:
  - Tidak ada perubahan byte atau halaman pada tiga contoh; perilaku pipeline dan alat parity tetap, hanya jalur ganda dan jalur tulis-ulang yang dihapus.
- Bukti:
  - Build tiga contoh 2x ke dua direktori temp berbeda, byte-identik dan sama dengan baseline `docs/dev/baseline.md`:
    - thesis-single `4d88e5027c1190c48e17530f8faed6d0a18485d4a6ee0965a332d31864347bfb`, 21 halaman.
    - proposal-single `5bec063792831118eb3800b69e8f4bff9ab6febb5105428659dcbcda0e126ead`, 9 halaman.
    - assignment-single `fb39ae0934fc289854e526a995db88d47dc5aa5457e1939bcb334d65d3eff1e1`, 8 halaman.
  - `build.json` `output.sha256` cocok dengan hash berkas pada kedua run untuk ketiga contoh.
  - Halaman dibaca Word COM read-only tanpa F9.
  - `uv run python tools/parity/corpus/snapshot.py --check`: exit 0, 13 berkas mutakhir.
  - `uv run python tools/quality/gate.py`: exit 0; 3411 passed, 1 skipped, 8 deselected; coverage 92,28%.
- Commit merge:
  - `1f51b2c` `merge: satu sumber keputusan citeproc`.
  - `8e89b06` `merge: comparator memeriksa docProps`.
  - `fcebaff` `merge: materialized ditulis sekali`.
  - `f5de8aa` `merge: satu helper path intermediate`.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/dev/baseline.md`.
  - Citeproc: `src/autooffice/docx/engine/assets.py`, `src/autooffice/docx/engine/pipeline.py`, `docs/contracts/docx.md`, `docs/user/document-format.md`, `docs/dev/prevention.md`, `tests/docx/test_pipeline_determinism.py`, `tests/docx/test_pipeline_metadata.py`, `tests/docx/test_pipeline_skeleton.py`, `tests/formats/test_conformance.py`.
  - Comparator: `tools/parity/compare_docx.py`, `tests/tools/test_compare_docx.py`, `docs/dev/prevention.md`.
  - Tulis-sekali: `src/autooffice/docx/engine/pipeline.py`, `src/autooffice/docx/engine/metadata.py`, `src/autooffice/docx/engine/section_break.py`, `src/autooffice/docx/plantuml/materialize.py`, `src/autooffice/docx/plantuml/__init__.py`, `src/autooffice/docx/plantuml/options.py`, `docs/contracts/docx.md`, `docs/contracts/plantuml.md`, `docs/dev/docx-engine.md`, `docs/dev/prevention.md`, `tests/docx/test_pipeline_single_write.py`, `tests/docx/test_pipeline_determinism.py`, `tests/docx/test_plantuml_stage.py`.
  - Helper intermediate: `src/autooffice/docx/paths.py`, `src/autooffice/cli/docx_build.py`, `src/autooffice/docx/engine/pipeline.py`, `docs/dev/docx-engine.md`, `docs/dev/prevention.md`, `docs/dev/repo-map.md`, `tests/docx/test_intermediate_path.py`, `tests/cli/test_build_docx.py`.

## 2026-11-27 - Aturan final grid areas

- Fase/lane: DECK grid areas docs, branch `docs/deck-grid-2`; basis
  `feat/deck-grid-int` `2727234`.
- Masalah:
  - Dokumen kontrak masih menyebut `MIN_ONE_OF`/`min_one_of`, padahal schema
    menurunkan grup min-one langsung dari spec.
  - Aturan payload kind deterministik, quote tanpa math, kapasitas code/quote
    setelah wrap, dan cakupan semua overflow tabel belum tertulis.
  - `grid.columns` = token theme (12) dan `weight` finite belum tercatat di
    kontrak.
  - ADR 0016 masih menyebut code card sebagai perilaku normatif, dan ADR 0025
    masih menyatakan setiap perubahan aturan DECK-FIT memerlukan ADR baru.
- Resolusi:
  - Kontrak skema, block, layout, dan renderer memuat urutan pemilihan kind,
    quote literal, varian tabel 13/15/17 pt (default 15), serta semua overflow
    tabel/code/quote gagal DECK-FIT tanpa warning.
  - Panduan format, authoring, dan learn memakai istilah aturan min-one turunan
    spec; contoh code/quote memakai `kind` eksplisit dan menunjukkan `Harga $5`
    literal.
  - ADR 0025 mencatat rincian kapasitas tidak memerlukan ADR baru; ADR 0016
    ditandai superseded sebagian untuk code card.
- Efek samping:
  - Tidak ada perubahan kode, schema, template, atau baseline; lane baseline
    tetap terpisah.
- Catatan gate:
  - `uv run python tools/quality/gen_docs.py --check`: exit 0, 3 blok sinkron.
  - `uv run python tools/quality/check_doc_refs.py`: exit 0, 92 dokumen,
    0 referensi mati.
  - `uv run python tools/quality/check_docs.py`: exit 0, 93 dokumen, 496
    tautan, 39 TOC, 55 entri registry, 0 broken.
  - `git diff --check`: clean.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/deck-schema.md`,
    `docs/contracts/block-spec.md`, `docs/contracts/layout-spec.md`,
    `docs/contracts/pptx-renderer.md`, `docs/format/panduan-deck.md`,
    `docs/user/deck-authoring.md`, `docs/learn/layout-system.md`,
    `docs/decisions/0025-deck-grid-areas.md`,
    `docs/decisions/0016-visual-system-alignment.md`,
    `docs/decisions/README.md`.

## 2026-11-27 - Rumus kapasitas sesuai implementasi

- Fase/lane: DECK grid areas docs, branch `docs/deck-grid-2`; basis merge
  `feat/deck-grid-int` `e8c2bc6`. Pengukuran baseline berasal dari kode
  `2727234`, sedangkan `e8c2bc6` hanya mencatat hasil rebaseline.
- Masalah:
  - ADR 0025 dan enam dokumen aktif menulis tabel = baris × tinggi varian +
    header, serta code/quote = jumlah baris × line height. Implementasi
    memakai tinggi aktual `max(minimum, hasil ukur wrap)`, memeriksa lebar
    tiap baris code, dan mengestimasi baris visual quote setelah wrap.
  - Estimator belum tercatat menghitung karakter lebar (CJK) 2 unit; tab code
    juga belum dinyatakan ditolak, dan token panjang tanpa spasi tabel belum
    dihitung `ceil(lebar_token / lebar_kolom)`.
  - `check`/`--dry-run` tidak menghitung kapasitas, tetapi dokumen tidak
    menyatakannya sehingga pembaca mengira `DECK-FIT` bisa muncul di `check`.
  - Rujukan lama `MIN_ONE_OF`/`min_one_of` tidak sesuai schema yang memakai
    `MIN_ONE_GROUPS` turunan penanda `min_one`.
  - `language` code diterima schema tetapi tidak pernah dirender; lane kode
    menghapusnya dan mewajibkan `kind` eksplisit untuk code di area multi-kind.
- Blocker:
  - Tidak ada blocker dokumen. Perubahan kode `language`, CJK, tab, dan token
    panjang berada di lane kode terpisah (`1ac4699`); lane dokumen tidak
    mencampur kode dan hanya mencatat kontrak finalnya.
- Resolusi:
  - Semua dokumen kapasitas memakai rumus tabel minimum/aktual, batas karakter
    code, estimasi quote, karakter lebar 2, tab ditolak, dan token panjang
    tanpa spasi.
  - `check` dan `--dry-run` dinyatakan tidak menghitung kapasitas; `DECK-FIT`
    hanya muncul saat build.
  - `docs/learn/layout-system.md` memakai `MIN_ONE_GROUPS` dan `min_one`;
    `docs/contracts/deck-ir.md` membedakan `source` slide-level yang tidak ada
    dengan `source` payload image/diagram/quote.
  - `emphasis_column` dinyatakan hanya berlaku pada block tabel; layout
    `comparison` tidak punya area tabel.
  - Contoh code tidak lagi memuat `language`; `body` dijelaskan menerima string
    atau mapping, dan code/quote literal terhadap math. Payload
    `{text, language}` dinyatakan ditolak `DECK-UNKNOWN-KEY` di path
    `slides[0].body.language` sebagai kesalahan migrasi.
  - `TableFit.overflows` dinyatakan tidak ada; overflow tabel langsung
    **DECK-FIT** tanpa jalur warning terpisah.
  - Bukti code/quote memakai `tests/deck/test_components.py`; test integrasi
    build code/quote dari lane kode dirujuk di `tests/deck/test_build.py`.
- Efek samping:
  - Tidak ada perubahan kode, schema, template, atau baseline DOCX; lane ini
    hanya dokumen.
- Catatan gate:
  - `uv run python tools/quality/gen_docs.py --check`: exit 0, 3 blok sinkron.
  - `uv run python tools/quality/check_doc_refs.py`: exit 0, 92 dokumen,
    0 referensi mati.
  - `uv run python tools/quality/check_docs.py`: exit 0, 93 dokumen, 496
    tautan, 39 TOC, 55 entri registry, 0 broken.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/decisions/0025-deck-grid-areas.md`,
    `docs/decisions/0008-min-one-of.md`, `docs/contracts/block-spec.md`,
    `docs/contracts/layout-spec.md`, `docs/contracts/pptx-renderer.md`,
    `docs/contracts/deck-ir.md`, `docs/contracts/deck-schema.md`,
    `docs/format/panduan-deck.md`, `docs/user/deck-authoring.md`,
    `docs/learn/layout-system.md`, `docs/dev/baseline.md`.

## 2026-11-27 - Caption native: SEQ lampiran dan parser prefix

- Fase/lane: DOCX caption native, branch `feat/docx-native-captions`.
- Masalah:
  - `SEQ ... \s 1` direset Word pada setiap Heading 1, tetapi filter hanya
    mereset ordinal pada H1 body; caption lampiran memakai cache ordinal salah.
  - Verifier memeriksa caption di dalam sel tabel, menganggap semua `Math`
    sebagai persamaan, dan memakai heuristik prefix yang berbeda dari filter.
  - `w:updateFields` dihapus karena Word 16 tidak menghormatinya; daftar
    turunan perlu `References > Update Table`.
  - ADR 0024 masih menyatakan parser prefix dihapus, padahal parser read-only
    dipakai filter dan verifier.
- Resolusi:
  - Ordinal caption/persamaan direset pada setiap H1, nomor bab hanya naik
    pada H1 body; cache lampiran menjadi 1 dan sama setelah F9.
  - Deteksi persamaan hanya untuk `Para`/`Plain` top-level dengan satu
    `DisplayMath` dan `Div` Equation; display math di blockquote/sel/figure/
    catatan tidak dinomori.
  - Parser prefix bersama `src/autooffice/docx/caption_prefix.py` dipakai
    filter dan verifier; label berasal dari config, ditambah label Inggris.
  - Verifier melewati caption di dalam sel tabel, mewajibkan cache `SEQ`
    numerik, menolak `TC` tanpa `SEQ`, dan memakai label aktif.
  - ADR 0026 dan amandemen eksplisit ADR 0024 mencatat parser prefix
    read-only.
- Verifikasi:
  - Tiga contoh dibangun dua kali byte-identik: thesis
    `1c77c90cf984b14bc730f3c488efad4020eda38f08a9e78ab5aff26749abb4b1`
    21 halaman, proposal
    `9393d302dfbfe65b29b8703abad3a5b9cb6fdc354f176b15e78dbbeda6699bd9`
    9 halaman, assignment
    `0ba36b7033666341a59cb06b1f461853da6ff810ec46fe8cf7d9f871f775fc1c`
    8 halaman.
  - COM body+lampiran: caption/tabel/persamaan sebelum dan sesudah
    `Fields.Update` sama; lampiran memakai ordinal 1.
  - `uv run pytest tests/docx tests/tools tests/formats -q`: 0 gagal.
  - Gate `AUTOOFFICE_REQUIRE_CORPUS=1`: exit 0.
- File yang berubah:
  - `src/autooffice/docx/caption_prefix.py`,
    `src/autooffice/docx/filter/captions.py`,
    `src/autooffice/docx/filter/equations.py`,
    `src/autooffice/docx/package/verify.py`, pipeline/port/adapter DOCX.
  - Test filter, package, pipeline, conformance, dan dokumentasi caption.
  - `docs/decisions/0026-caption-prefix-verifier.md`,
    `docs/decisions/README.md`, dan amandemen ADR 0024.

## 2026-11-28 - Keputusan images-only

- Fase/lane: Docs images-only, branch `docs/images-only`; basis `main`
  `4ac13c0`.
- Masalah:
  - Engine masih merender PlantUML saat build DOCX dan deck. Build bergantung
    pada Java, versi PlantUML, layout Smetana, dan dua jalur environment yang
    berbeda; cache render menjadi bagian perilaku engine.
  - Dokumentasi user dan kontrak masih mengajarkan fence `{.plantuml ...}`,
    block `diagram`, source `.puml`, serta environment
    `AUTOOFFICE_PLANTUML`/`AUTOOFFICE_JAVA`.
  - Aturan `AGENTS.md` masih mewajibkan PlantUML dan mengizinkan block
    `diagram`, sehingga bertentangan dengan keputusan images-only.
- Resolusi:
  - ADR 0027 menetapkan engine hanya menerima PNG/JPEG; PlantUML dan
    matplotlib menjadi alat authoring di luar engine. Kind `diagram` diganti
    `image`, dan detail schema `image` menunggu lane kode.
  - Figures memakai source `figures/src/`, output `figures/out/`, dan manifest
    `figures/figures.json`. Alat figures mendukung `--render`, `--check`, dan
    `--strict`; gate menjalankan `figures-check`.
  - `docs/user/figures.md` menambahkan alur agent, larangan PNG tanpa source,
    larangan edit output, dan rujukan PNG di `document.md`/`deck.yaml`.
  - `docs/user/workflows.md` menambahkan tabel tugas ke perintah: figures-check,
    `check --json`, `build --json`, serta batas update field/PDF oleh pengguna.
  - `AGENTS.md` memuat invariant baru: setiap diagram punya source, PNG hanya
    dari alat figures, dilarang PNG tanpa source, dilarang Word COM/update
    field/ekspor PDF, dilarang edit DOCX/PPTX hasil build, dan dilarang
    sinkronisasi aset manual. Aturan PlantUML lama dihapus.
  - `document-format.md`, `deck-authoring.md`, `quickstart.md`, `cli.md`, dan
    `troubleshooting.md` diarahkan ke figures. Kontrak PlantUML, block, deck,
    DOCX, layout, renderer, CLI, ownership, dan copy ditandai dicabut atau
    disesuaikan tanpa menulis kontrak final kind `image`.
- Efek samping:
  - Tidak ada perubahan kode, schema, template, atau dependency. Engine lama
    masih merender PlantUML sampai lane kode images-only merge; dokumen
    menyatakan status transisi secara eksplisit.
  - Halaman figures dan workflows adalah alur target; perintah figures dan
    flag `--json` baru berlaku setelah lane kode terkait merge.
- Catatan gate:
  - `uv run python tools/quality/gen_docs.py --check`: exit 0, 3 blok sinkron.
  - `uv run python tools/quality/check_doc_refs.py`: exit 0, 89 dokumen,
    0 referensi mati.
  - `uv run python tools/quality/check_docs.py`: exit 0, 90 dokumen, 569
    tautan, 37 TOC, 55 entri registry, 0 broken.
  - `git diff --check`: clean.
- File yang berubah:
  - `AGENTS.md`, `AUTO_OFFICE_EXECUTION_LOG.md`,
    `docs/README.md`, `docs/contracts/README.md`,
    `docs/contracts/block-spec.md`, `docs/contracts/cli.md`,
    `docs/contracts/copy.md`, `docs/contracts/deck-ir.md`,
    `docs/contracts/deck-schema.md`, `docs/contracts/docx.md`,
    `docs/contracts/layout-spec.md`, `docs/contracts/ownership.md`,
    `docs/contracts/plantuml.md`, `docs/contracts/pptx-renderer.md`,
    `docs/decisions/0014-plantuml.md`, `docs/decisions/0027-images-only.md`,
    `docs/decisions/README.md`, `docs/user/README.md`, `docs/user/cli.md`,
    `docs/user/deck-authoring.md`, `docs/user/document-format.md`,
    `docs/user/figures.md`, `docs/user/plantuml.md`,
    `docs/user/quickstart.md`, `docs/user/troubleshooting.md`,
    `docs/user/workflows.md`.

## 2026-11-28 - Sinkronisasi CLI JSON dan figures

- Fase/lane: Docs images-only, branch `docs/images-only`; merge `main`
  `e5084aa` (CLI JSON dan ringkasan verifier, tool figures).
- Masalah:
  - Blok generated `cli-flags` tidak sinkron setelah `build --json` dan
    `check --json` ditambahkan. Gate gagal di `gen_docs`.
  - Prosa `docs/user/cli.md` dan `docs/contracts/cli.md` belum menjelaskan
    bentuk JSON, pemisahan stdout/stderr, atau jaminan exit code.
  - Contoh perintah figures di `figures.md`, `workflows.md`, dan `AGENTS.md`
    belum memakai `--root` wajib dan masih memakai `--check --strict` yang
    saling eksklusif.
- Resolusi:
  - `gen_docs.py` meregenerasi blok `cli-flags`; dua baris `--json` untuk
    `build` dan `check` ditambahkan tanpa mengedit blok dengan tangan.
  - Bagian Keluaran JSON ditambahkan ke dokumen user dan kontrak CLI:
    field `ok`/`kind`/`issues`/`warnings` untuk `check`, ditambah
    `output`/`manifest`/`slides`/`pages` untuk `build`; issue berbentuk
    `{code, path, severity, message}`; stdout hanya satu objek JSON; warning
    dan error tidak dicetak sebagai log manusia; exit code tetap 0/1/2.
  - Perintah figures diselaraskan dengan implementasi `tools/figures/build.py`:
    `--root` wajib, mode `--render`/`--check`/`--strict` saling eksklusif,
    output hanya PNG, manifest memuat `output`, `source_sha256`, dan
    `output_sha256`, serta `--strict` merender ulang ke direktori sementara.
  - Dokumen menyatakan bahwa langkah gate `figures-check` belum terpasang di
    `gate.py`; jalankan `--check` manual sampai lane gate merge.
- Efek samping:
  - Tidak ada perubahan kode pada lane ini; merge membawa CLI JSON, ringkasan
    verifier, validasi media, dan tool figures dari `main`.
  - `uv sync --extra dev` dipakai agar perintah gate (ruff, mypy, pytest)
    tersedia di environment lokal.
- Catatan gate:
  - `uv run python tools/quality/gate.py`: exit 0. 2605 passed, 2 skipped,
    1 deselected; coverage total 90.93%.
  - `uv run python tools/quality/gen_docs.py --check`: exit 0, 3 blok sinkron.
  - `uv run python tools/quality/check_doc_refs.py`: exit 0, 89 dokumen,
    0 referensi mati.
  - `uv run python tools/quality/check_docs.py`: exit 0, 90 dokumen, 569
    tautan, 37 TOC, 55 entri registry, 0 broken.
- File yang berubah:
  - `AGENTS.md`, `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/cli.md`,
    `docs/user/cli.md`, `docs/user/figures.md`, `docs/user/workflows.md`.

## 2026-11-28 - Bersihkan sisa pipeline PlantUML

- Fase/lane: Docs images-only, branch `docs/images-only`; merge `main`
  `10e2648` (DOCX/deck images-only) dan `37af9b3` (langkah gate
  `figures-check`).
- Masalah:
  - `check_doc_refs` melaporkan 19 referensi mati ke modul dan test PlantUML
    yang sudah dihapus: `src/autooffice/deck/media/plantuml.py`,
    `src/autooffice/docx/plantuml/**`, `tests/deck/test_plantuml.py`, dan
    `tests/docx/test_plantuml_stage.py`.
  - README, docs/dev, dan beberapa kontrak masih mengajarkan fence
    `{.plantuml}`, block `kind: diagram`, source `.puml`, Java 21,
    `plantuml.jar`, environment `AUTOOFFICE_PLANTUML`/`AUTOOFFICE_JAVA`,
    cache PlantUML, `-pipe`, dan Smetana sebagai bagian build.
  - Dokumentasi belum mencatat `DOCX-ASSET` dan validasi aset gambar sebelum
    Pandoc.
- Resolusi:
  - `docs/contracts/plantuml.md` dihapus karena kontrak untuk pipeline yang
    sudah tidak ada; tautan ke kontrak itu dialihkan ke ADR 0027 dan panduan
    figures.
  - Semua referensi mati diganti dengan test dan modul yang ada:
    `tests/deck/test_schema.py`, `tests/docx/test_image_assets.py`,
    `tests/media/test_validate.py`, dan `src/autooffice/media/validate.py`.
  - README akar, docs/dev, kontrak, dan panduan user menyatakan build hanya
    menerima PNG/JPEG; PlantUML/matplotlib adalah alat authoring lewat
    `tools/figures/build.py`. Fence `{.plantuml}` ditolak `DOCX-ASSET`;
    `kind: diagram` dan `.puml` ditolak `DECK-SCHEMA`.
  - `docs/user/figures.md` memakai bentuk final `image1`/`diagram1` dengan
    `figures/out/01-flowchart.png`; langkah gate `figures-check` memakai
    `tools/quality/check_figures.py` tanpa render.
  - `DOCX-ASSET` dicatat di kontrak DOCX dan daftar kode error
    `docs/dev/docx-engine.md`.
- Efek samping:
  - Tidak ada perubahan kode pada lane ini. Merge membawa penghapusan
    `src/autooffice/deck/media/**`, `src/autooffice/docx/plantuml/**`, dan
    test PlantUML.
- Catatan gate:
  - `uv run python tools/quality/check_doc_refs.py`: exit 0, 88 dokumen,
    0 referensi mati.
  - `uv run python tools/quality/check_docs.py`: exit 0, 89 dokumen, 551
    tautan, 37 TOC, 55 entri registry, 0 broken.
  - `uv run python tools/quality/gen_docs.py --check`: exit 0, 3 blok sinkron.
  - `uv run python tools/quality/check_removed_features.py`: exit 0, 361
    berkas, 0 pelanggaran.
  - `uv run python tools/quality/gate.py`: exit 1 pada `deck-corpus`.
    `figures-check` lulus untuk `examples/demo-deck` dan
    `examples/showcase-deck`. `[GAGAL] deck-corpus showcase: hash build
    922510e8... tidak sama dengan baseline d2ddd4b4...`. Demo lulus. Baseline
    tidak diperbarui karena contoh masih dimigrasikan di lane lain; gate tidak
    dilonggarkan.
- File yang berubah:
  - `AGENTS.md`, `AUTO_OFFICE_EXECUTION_LOG.md`, `README.md`,
    `docs/README.md`, `docs/contracts/README.md`,
    `docs/contracts/block-spec.md`, `docs/contracts/cli.md`,
    `docs/contracts/deck-ir.md`, `docs/contracts/deck-schema.md`,
    `docs/contracts/docx.md`, `docs/contracts/layout-spec.md`,
    `docs/contracts/pptx-renderer.md`, `docs/contracts/plantuml.md` (dihapus),
    `docs/decisions/0014-plantuml.md`, `docs/decisions/0027-images-only.md`,
    `docs/decisions/README.md`, `docs/dev/README.md`,
    `docs/dev/agent-rules.md`, `docs/dev/architecture.md`,
    `docs/dev/baseline.md`, `docs/dev/docx-engine.md`,
    `docs/dev/performance.md`, `docs/dev/prevention.md`,
    `docs/dev/quality-gates.md`, `docs/dev/references.md`,
    `docs/dev/repo-map.md`, `docs/dev/security.md`, `docs/dev/testing.md`,
    `docs/format/panduan-deck.md`, `docs/user/cli.md`,
    `docs/user/deck-authoring.md`, `docs/user/document-format.md`,
    `docs/user/figures.md`, `docs/user/plantuml.md`,
    `docs/user/quickstart.md`, `docs/user/troubleshooting.md`,
    `docs/user/workflows.md`.

## 2026-11-28 - Bukti `--strict` figures pasca-hardening

- Fase/lane: figures-refresh, branch `chore/figures-refresh`, di-merge ke
  `main` di `b7f3e0d`.
- Masalah:
  - Langkah gate `figures-check` hanya menjalankan `--check`, sehingga hash
    manifest dan PNG tersimpan diperiksa tanpa membuktikan bahwa render ulang
    menghasilkan byte yang sama.
- Resolusi:
  - Jalankan `--strict` untuk empat proyek figures. Mode ini memeriksa
    manifest, merender ulang setiap sumber ke direktori sementara, lalu
    membandingkan byte PNG dengan berkas tersimpan; tidak menulis output atau
    manifest proyek.
  - `examples/thesis-single`, `examples/assignment-single`, `examples/demo-deck`,
    dan `examples/showcase-deck` semuanya lulus tanpa temuan.
- Catatan gate:
  - `uv run python tools/figures/build.py --root examples/thesis-single --strict`:
    exit 0.
  - `uv run python tools/figures/build.py --root examples/assignment-single --strict`:
    exit 0.
  - `uv run python tools/figures/build.py --root examples/demo-deck --strict`:
    exit 0.
  - `uv run python tools/figures/build.py --root examples/showcase-deck --strict`:
    exit 0.
  - `git status --porcelain` tidak menunjukkan perubahan pada
    `examples/*/figures`; tidak ada output atau manifest yang ditulis.
- Efek samping:
  - Tidak ada output figures yang berubah; hash DOCX dan deck tetap seperti
    dicatat di `docs/dev/baseline.md` dan `docs/dev/deck-baseline.json`.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`.

## 2026-11-28 - Penutup temuan review cleanup deck

- Fase/lane: deck-cleanup, branch `fix/deck-cleanup`, basis `main` `ece1593`.
- Masalah:
  - Legend native Slides masih ditulis `RIGHT_LEGEND`/`BOTTOM_LEGEND`,
    sehingga legend tampil dua kali bersama legend teks.
  - Verifier unit hanya membandingkan teks; ukuran, warna, dan rect unit tidak
    diperiksa.
  - Cover subtitle belum diuji positif bersama `decor_cover_rule`.
  - Gate `deck-corpus` masih mewajibkan PlantUML/Java dan bisa `[LEWATI]`
    tanpa memverifikasi hash.
  - Subtitle media pada `diagram` dan `image-full` masih ada.
  - Token `chart.title` mati, path media di kontrak ownership salah, ADR 0016
    belum menandai role `lead` superseded.
- Resolusi:
  - Spec Sheets memakai `legendPosition: NO_LEGEND` untuk bar, line, dan donut;
    chart-split tetap tanpa shape legend.
  - Verifier unit memeriksa teks, 10 pt, warna muted, posisi di bawah plot, dan
    batas note. Test memutasi font/posisi unit dan mengharapkan kegagalan.
  - Test cover memeriksa teks subtitle dan `decor_cover_rule`; cover tanpa
    subtitle menghapus keduanya.
  - `check_deck_corpus.py` selalu membangun semua artefak dan gagal bila build
    atau hash tidak cocok; syarat Java/PlantUML dan perilaku skip dihapus.
  - Area subtitle dihapus dari layout `diagram` dan `image-full`; schema
    menolak field itu, contoh/README/transkrip diperbarui, image-full memakai
    gambar lebih tinggi dan credit tetap.
  - Baseline deck mendapat artefak `showcase-hitam`; test corpus memeriksa tiga
    artefak. Token `chart.title` dihapus dari token/theme/parser/docs. Path
    `src/autooffice/media/**` dikoreksi di kontrak ownership. ADR 0016 diberi
    catatan superseded role `lead`.
- Catatan gate:
  - `uv run python tools/deck_template/build.py`: exit 0.
  - `uv run python tools/deck_template/build.py --check`: exit 0, 2 template
    cocok.
  - `uv run autooffice check examples/demo-deck/deck.yaml` dan
    `examples/showcase-deck/deck.yaml`: bersih.
  - Build demo, showcase indigo, dan showcase hitam: 0 warning; dua build per
    artefak byte-identik.
  - `uv run python tools/quality/check_deck_corpus.py`: exit 0, tiga artefak
    diperiksa, tanpa `[LEWATI]`.
  - `uv run pytest tests/deck tests/design tests/tools/test_deck_corpus.py
    tests/tools/test_deck_template.py -q`: 888 passed.
  - `uv run python tools/quality/gate.py`: exit 0.
- Efek samping:
  - Hash template dan deck berubah; baseline
    `docs/dev/deck-baseline.json`, `docs/dev/baseline.md`,
    `tests/tools/test_deck_corpus.py`, dan `examples/showcase-deck/README.md`
    diperbarui.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/block-spec.md`,
    `docs/contracts/chart-contract.md`, `docs/contracts/design-token.md`,
    `docs/contracts/layout-spec.md`, `docs/contracts/ownership.md`,
    `docs/decisions/0016-visual-system-alignment.md`,
    `docs/dev/baseline.md`, `docs/dev/deck-baseline.json`,
    `docs/dev/quality-gates.md`, `docs/dev/testing.md`,
    `docs/format/panduan-deck.md`, `docs/user/deck-authoring.md`,
    `examples/demo-deck/README.md`, `examples/demo-deck/deck.yaml`,
    `examples/demo-deck/transcripts.md`, `examples/showcase-deck/README.md`,
    `examples/showcase-deck/deck.yaml`,
    `src/autooffice/deck/data/template-spec.yaml`,
    `src/autooffice/deck/data/templates/**`,
    `src/autooffice/deck/slides/charts.py`,
    `src/autooffice/deck/verify/output.py`,
    `src/autooffice/design/data/themes.yaml`,
    `src/autooffice/design/data/tokens.yaml`,
    `src/autooffice/design/theme.py`, `src/autooffice/design/tokens.py`,
    `tests/deck/**`, `tests/design/**`,
    `tests/tools/test_deck_corpus.py`,
    `tools/quality/check_deck_corpus.py`.

## 2026-11-29 - Konsolidasi demo dan contoh 29 slide

- Fase/lane: konsolidasi contoh deck, branch `feat/consolidate-demo`, basis
  `main` `609d87f`.
- Masalah:
  - Dua folder contoh deck harus dipelihara: demo 26 slide dan deck referensi
    29 slide. Aset dan figure terduplikasi di dua folder.
  - `copy.yaml` hanya ada di demo, sedangkan isi yang memakai seluruh komponen
    ada di deck kedua.
  - `transcripts.md` demo masih memuat 26 bagian dan tidak cocok dengan deck
    29 slide.
  - Baseline corpus mencatat tiga artefak dari dua folder, sehingga gate
    membangun deck yang seharusnya tidak ada lagi.
- Resolusi:
  - Isi, aset, figure, dan README deck 29 slide dipindahkan ke
    `examples/demo-deck`; `examples/showcase-deck` dihapus seluruhnya.
  - `copy.yaml` demo dipertahankan tanpa menurunkan severity dan lulus untuk
    teks gabungan.
  - Figure lama `01-flowchart` dihapus; `01-authoring-flow` dari deck 29 slide
    menjadi satu-satunya figure. Manifest figures memakai hash yang sudah ada,
    tanpa render ulang.
  - `transcripts.md` 26 slide dihapus karena tidak sesuai. Dokumentasi
    menjelaskan bahwa transkrip opsional disalin build ke
    `out/deck.transcript.md` bila `transcripts.md` tersedia.
  - Baseline menjadi dua artefak dari satu sumber:
    `demo` indigo 29 slide dan `demo-hitam` hitam 29 slide. Entri lama dan
    referensi path deck kedua dihapus dari baseline, test corpus, README,
    dokumentasi pengguna, dan dokumentasi baseline.
- Hash baru:
  - demo indigo:
    `e1de0423ab94de9e806a9aeec09037905d03ab88f2121a9b5110b3be8a87d93e`
  - demo hitam:
    `67c5da5da12c14bd79fbec8c68f4bb6bb3ba0f9ecfc406ab603325a062c1e21c`
- Catatan gate:
  - `uv run autooffice check examples/demo-deck/deck.yaml`: exit 0.
  - Build indigo dan hitam: exit 0, 29 slide, 4 chart, 3 tabel, 4 gambar,
    0 warning.
  - `uv run python tools/figures/build.py --root examples/demo-deck --check`:
    exit 0 tanpa render.
  - `uv run python tools/quality/check_deck_corpus.py`: exit 0, 2 artefak
    (demo indigo dan demo-hitam), tanpa `[LEWATI]`; setiap artefak dibangun
    dua kali dan hash kedua build sama dengan baseline.
  - `uv run pytest tests/deck tests/tools/test_deck_corpus.py -q`: 765 passed.
  - `uv run python tools/quality/check_doc_refs.py`: 88 dokumen, 0 referensi
    mati.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2690 passed,
    2 skipped (di luar corpus), dan `deck-corpus` melaporkan 2 artefak.
- Efek samping:
  - Slide demo berubah dari 26 menjadi 29; hash demo indigo dan hitam berubah.
  - Artefak `showcase` dan `showcase-hitam` dihapus dari baseline.
  - Aset tetap satu salinan di `examples/demo-deck/assets`; figure demo lama
    `01-flowchart.png`/`.puml` dihapus.
  - Tidak ada perubahan template, engine, figure tool, atau dependency.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `README.md`,
    `docs/dev/baseline.md`, `docs/dev/deck-baseline.json`,
    `docs/user/deck-authoring.md`, `docs/user/figures.md`,
    `examples/demo-deck/README.md`, `examples/demo-deck/deck.yaml`,
    `examples/demo-deck/figures/**`, `tests/tools/test_deck_corpus.py`.
- File yang dihapus:
  - `examples/showcase-deck/**`, `examples/demo-deck/transcripts.md`,
    `examples/demo-deck/figures/out/01-flowchart.png`,
    `examples/demo-deck/figures/src/01-flowchart.puml`.

## 2026-11-29 - Blok error-codes tersambung ke registry gabungan

- Fase/lane: error-codes-docs, branch `fix/error-codes-docs`, basis `main`
  `609d87f`.
- Masalah:
  - `docs/dev/error-codes.md` belum ada sehingga blok `error-codes` tidak punya
    dokumen integrasi.
  - `_error_codes_registry()` hanya membaca `module.ERROR_CODES`, sedangkan
    `autooffice.errors` hanya mengekspor `iter_error_codes()`.
  - Blok `error-codes` masih opsional dan test registry nyata di-skip.
- Resolusi:
  - `_error_codes_registry()` memakai `ERROR_CODES` bila modul menyediakannya
    dan `iter_error_codes()` bila tidak; pasangan `(kode, keterangan)` dipakai
    sebagai entri. Kode kosong, kode duplikat, dan registry kosong tetap
    ditolak, dan pesan error menyebut kedua API.
  - Halaman `docs/dev/error-codes.md` dibuat dengan penanda generated,
    menjelaskan domain `cli`, `deck`, dan `docx` serta arti kode. Halaman
    ditautkan dari `docs/README.md` dan `docs/dev/README.md`.
  - Blok `error-codes` menjadi wajib. Generator menulis 86 kode dari registry
    nyata; skip test registry dihapus dan test jalur `iter_error_codes()`
    ditambahkan.
- Catatan gate:
  - `uv run python tools/quality/gen_docs.py`: menulis blok `error-codes`.
  - `uv run python tools/quality/gen_docs.py --check`: 4 blok sinkron.
  - `uv run pytest tests/tools/test_gen_docs.py -q`: 42 passed.
  - `uv run pytest tests/tools/test_gen_docs.py -q -k error_codes -rs`:
    7 passed, tanpa skip.
  - `uv run python tools/quality/check_doc_refs.py`: 89 dokumen, 0 referensi
    mati.
  - `uv run python tools/quality/check_docs.py`: 90 dokumen, 0 broken.
  - `uv run python tools/quality/gate.py`: exit 0; 2695 passed, 1 skipped di
    luar test error-codes, 1 deselected.
- Efek samping:
  - Tidak ada perubahan `src/**` atau dependensi.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/README.md`,
    `docs/dev/README.md`, `docs/dev/error-codes.md`,
    `tests/tools/test_gen_docs.py`, `tools/quality/gen_docs.py`.

## 2026-11-30 - Penutup temuan review akhir

- Fase/lane: final-nits, branch `fix/final-nits`, basis `main` `7b29992`;
  commit `ad985fe`.
- Masalah:
  - `examples/design-probe/` masih menyisakan deck contoh kedua sehingga klaim
    satu deck tidak benar.
  - `docs/dev/error-codes.md` menyamakan format `CliError` dengan `DeckError`
    dan mengklaim semua kode CLI berawalan `CLI-`.
  - README contoh memuat kalimat historis 26 slide dan path absolut mesin
    penulis; `docs/dev/baseline.md` menyalin hash deck meski menyatakan hash
    tidak boleh disalin, TOC belum lengkap, dan `gen_docs.py` menerima kode error
    whitespace-only.
- Resolusi:
  - `examples/design-probe/deck.yaml` dihapus; `examples/showcase-deck` dan
    `examples/design-probe` masuk daftar path terlarang checker.
  - Invariant test memastikan satu-satunya sumber deck di `examples/` adalah
    `examples/demo-deck/deck.yaml`.
  - Format error didokumentasikan per kelas: `CliError` memakai
    `path: message (CODE)` dengan default `CLI`, `DeckError` memakai
    `[CODE] path: message`, dan DOCX memakai `CODE: message`.
  - Hash deck/template tidak lagi disalin di `docs/dev/baseline.md`; sumbernya
    `deck-baseline.json` dan `templates.sha256`. TOC dilengkapi, README contoh
    memakai placeholder shell yang dapat disalin, dan generator menolak kode
    whitespace-only.
- Catatan gate:
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2699 passed,
    1 skipped, 1 deselected; coverage 91.65%.
  - `uv run pytest tests/tools/test_gen_docs.py tests/tools/test_deck_corpus.py
    tests/tools/test_check_doc_refs.py -q`: 81 passed.
  - `uv run python tools/quality/check_removed_features.py`: 363 berkas,
    0 pelanggaran.
  - `uv run python tools/quality/check_deck_corpus.py`: 2 artefak, exit 0.
- Efek samping:
  - Tidak ada perubahan `src/**`, template, engine, atau baseline hash.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/dev/baseline.md`,
    `docs/dev/error-codes.md`, `examples/README.md`,
    `examples/demo-deck/README.md`, `tests/tools/test_deck_corpus.py`,
    `tests/tools/test_gen_docs.py`, `tools/quality/check_removed_features.py`,
    `tools/quality/gen_docs.py`.
- File yang dihapus:
  - `examples/design-probe/deck.yaml`.

## 2026-11-30 - Penutup catatan review layout

- Fase/lane: layout-fixes tahap 1, branch `fix/layout-fixes`, basis `main`
  `2695605`; commit awal `ac6e397`.
- Masalah:
  - Locator copy speaker notes berubah dari `sXX.notes` menjadi `sXX.note`
    sehingga allow lama tidak lagi menekan temuan.
  - Kapasitas code/quote pada body `image-split` memakai tinggi shape mentah,
    padahal `text_box: surface` mengurangi ruang teks dengan padding atas.
  - Dokumentasi masih menyebut bar catatan, `text_box` belum didokumentasikan,
    dan copy demo masih menjelaskan note sebagai elemen penutup slide.
  - Kicker panjang dapat membungkus ke judul tanpa error.
  - Test urutan XML hanya mencakup `a:rPr` slide, belum `a:defRPr`,
    `a:endParaRPr`, dan `ppt/notesSlides/`.
- Resolusi:
  - Copy checker memakai locator diagnostik stabil `notes`; allow menerima
    `sXX.notes` dan alias `sXX.note` beserta bentuk `.text`.
  - Binder menghitung tinggi teks efektif dari `a:bodyPr` (`tIns`/`bIns`) untuk
    kapasitas code dan quote; teks yang masuk padding bawah gagal **DECK-FIT**.
  - Kicker dicek satu baris untuk semua layout yang memakainya dan gagal
    **DECK-FIT** di `slides[N].kicker` dengan pesan yang menyebut layout.
  - Dokumen kontrak dan panduan author diperbarui: `note` kosong hanya lewat
    `false`; `null` dan `""` ditolak. Key `text_box: surface` didokumentasikan.
  - Copy demo yang menyebut note sebagai bar/penutup diganti menjadi speaker
    notes; judul dan butir demo ikut disesuaikan.
  - Test XML ditambah untuk `a:defRPr`, `a:endParaRPr`, dan part notes.
  - ADR 0028 mencatat kicker wajib non-cover, note sebagai speaker notes, dan
    penghapusan `surface: note`.
- Catatan gate:
  - `uv run pytest tests/deck tests/tools/test_deck_template.py
    tests/deck/test_copy_transcript.py -q`: 815 passed. Path
    `tests/tools/test_copy_transcript.py` pada instruksi review tidak ada;
    test copy transcript berada di `tests/deck/`.
  - `uv run python tools/quality/gen_docs.py` dan `--check`: 6 blok sinkron.
  - `uv run python tools/quality/check_docs.py`: 91 dokumen, 570 tautan relatif,
    0 broken.
  - `uv run python tools/quality/check_deck_corpus.py`: 2 artefak, indigo
    `50fdb21610ea5821a8e21e01a0f8b83ef88536e61a278c3437c7e011840edb33`,
    hitam `d848e948933de6644900eaa7f49bb1b75e56aab9939906b15c23389892c44c87`.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2750 passed,
    1 skipped, 1 deselected; coverage 91,74%.
- Efek samping:
  - Template tidak berubah pada tahap ini; hash template tetap
    `ddc6adf7...` (hitam) dan `ef177c3a...` (indigo).
  - Hash demo berubah karena copy YAML berubah; baseline DOCX tidak berubah.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/decisions/README.md`,
    `docs/decisions/0028-deck-speaker-notes-and-kicker.md`,
    `docs/contracts/copy.md`, `docs/contracts/deck-schema.md`,
    `docs/contracts/design-token.md`, `docs/contracts/layout-spec.md`,
    `docs/contracts/pptx-renderer.md`, `docs/dev/baseline.md`,
    `docs/dev/deck-baseline.json`, `docs/user/deck-authoring.md`,
    `examples/demo-deck/README.md`, `examples/demo-deck/deck.yaml`,
    `src/autooffice/deck/copy/checker.py`,
    `src/autooffice/deck/render/binder.py`,
    `src/autooffice/deck/render/build.py`, `tests/deck/test_build.py`,
    `tests/deck/test_copy_transcript.py`, `tests/deck/test_layouts_extra.py`,
    `tests/deck/test_schema.py`, `tests/deck/test_xml_order.py`,
    `tests/tools/test_deck_corpus.py`.

## 2026-11-30 - TOC bernomor dan layout list tahap 2

- Fase/lane: `toc-list` tahap 2, branch `feat/toc-list`, basis `main`
  `d0360c4`; commit awal `ceea7a1`.
- Masalah:
  - Invariant kontrak template masih menghitung 17 layout, padahal kontrak
    sekarang 18 layout termasuk `list`.
  - `run_cases` tidak menjalankan invariant dan `check_contracts` hanya
    memeriksa callable, sehingga invariant yang salah tidak menggagalkan gate.
  - Kontrak schema belum memuat kasus batas TOC/list: grup lebih dari lima,
    list kosong atau lebih dari tujuh, dan kunci area asing.
  - Dokumen lane masih mencatat 24 schema/48 kasus deck dan 138 kasus total.
  - ADR dan execution log untuk tahap TOC/list belum ada.
  - Overflow TOC belum diuji; konstanta `NUMBERED_ROW_KINDS` tidak dipakai;
    README generator belum menjelaskan sample 5/7 baris.
- Resolusi:
  - Invariant `layout_catalog` sekarang memeriksa 18 layout melalui
    `LAYOUT_NAMES`; test deck memanggil setiap `invariant.check()`.
  - `check_contracts` menjalankan seluruh invariant kontrak `implemented` dan
    melaporkan invariant yang error atau bernilai salah. Test baru memastikan
    invariant palsu menggagalkan checker.
  - Kontrak schema ditambah lima kasus: grup TOC > 5, list items 0, list items
    8, kunci `items` pada TOC, dan kunci `group1` pada list. Jumlah deck
    menjadi 53 kasus (29 schema, 8 template, 8 chart, 8 state); total checker
    143 kasus.
  - Dokumen lane, kontrak schema/layout, dan test checker diperbarui mengikuti
    hitungan baru.
  - ADR 0029 mencatat katalog 18 layout, TOC bernomor, layout `list`, batas
    schema, distribusi baris, dan konsekuensi baseline.
  - Test overflow TOC menegakkan **DECK-FIT** di `slides[0].group1[0]`;
    `NUMBERED_ROW_KINDS` dihapus; README generator mendokumentasikan sample
    lima baris `toc_group` dan tujuh baris `list_items`.
- Catatan gate:
  - `uv run pytest tests/deck tests/tools/test_check_contracts.py
    tests/tools/test_deck_template.py -q`: 832 passed.
  - `uv run python tools/quality/check_contracts.py`: 14 kontrak, 143 kasus,
    0 pelanggaran.
  - `uv run python tools/quality/gen_docs.py` dan `--check`: 6 blok sinkron.
  - `uv run python tools/quality/check_docs.py`: 92 dokumen, 577 tautan,
    0 broken. `check_doc_refs.py`: 91 dokumen, 0 referensi mati.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2762 passed,
    1 skipped, 1 deselected; coverage 92,01%.
- Efek samping:
  - Tidak ada perubahan template, deck, atau hash baseline pada tahap ini.
  - Jumlah kasus kontrak deck naik dari 48 menjadi 53; total seluruh kontrak
    naik dari 138 menjadi 143.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/decisions/README.md`,
    `docs/decisions/0029-deck-toc-list.md`,
    `docs/contracts/deck-schema.md`, `docs/contracts/layout-spec.md`,
    `docs/dev/lanes/deck-v2.md`,
    `src/autooffice/deck/contracts/schema.py`,
    `src/autooffice/deck/contracts/template.py`,
    `src/autooffice/deck/template/spec.py`,
    `tests/deck/test_toc_list_layout.py`,
    `tests/tools/test_check_contracts.py`,
    `tools/deck_template/README.md`,
    `tools/quality/check_contracts.py`.

## 2026-11-30 - Speaker note pada layout list

- Fase/lane: `fix-list-note`, branch `fix/list-note`, basis `main` `f7afe1f`;
  commit awal `fcfd2bc`, rebaseline demo `e434cdf`.
- Masalah:
  - Schema menolak `note`/`notes` pada layout `list` melalui
    `_reject_list_notes`, dan verifier juga menolak speaker note pada layout
    itu. Larangan berasal dari masa note masih berupa bar visual.
  - Deck ERP 18 slide memakai `list` untuk Kesimpulan dan kehilangan speaker
    note karena aturan tersebut.
  - Dokumen kontrak, panduan author, ADR 0029, dan copy demo `s29` masih
    menyatakan layout `list` tidak menerima note.
  - `LIST_LAYOUT` menjadi ekspor mati setelah helper dihapus; test list belum
    mencakup alias `notes`.
- Resolusi:
  - `_reject_list_notes` beserta pemanggilannya dihapus. `note`/`notes` pada
    `list` memakai jalur speaker notes generik: string menjadi speaker notes,
    `false` atau field yang dihilangkan berarti tanpa notes.
  - Verifier tidak lagi memberi cabang khusus layout `list`; notes
    dibandingkan dengan payload seperti layout lain.
  - Test layout list mencakup `note` string, `note: false`, alias `notes`
    string, dan `notes: false`, termasuk build dan verifikasi PPTX. Ekspektasi
    penolakan note dihapus.
  - Dokumen kontrak, panduan author, panduan format, ADR 0029, indeks ADR, dan
    copy demo disamakan dengan aturan speaker notes generik.
  - Copy `s29` demo diganti; demo indigo dan hitam di-rebaseline. Hash baru
    dicatat di `deck-baseline.json`, `baseline.md`, README demo, dan test
    corpus.
  - `LIST_LAYOUT` dihapus dari definisi dan `__all__` karena tidak lagi dipakai.
- Catatan gate:
  - `uv run pytest tests/deck tests/tools/test_check_contracts.py -q`: 805
    passed.
  - `uv run python tools/quality/check_contracts.py`: 14 kontrak, 143 kasus,
    0 pelanggaran.
  - `uv run python tools/quality/check_docs.py`: 92 dokumen, 578 tautan,
    0 broken.
  - `uv run python tools/quality/gen_docs.py --check`: 6 blok sinkron.
  - `uv run python tools/quality/check_deck_corpus.py`: 2 artefak; demo indigo
    `c73d8a6c85f6b17055aa142a8b1e646a34785100117d619cde216e3079be5223`,
    demo hitam `a8312a3105d873ce5d1d6abf69495357dff2baebd09093916fcbfca980768b03`.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2763 passed,
    1 skipped, 1 deselected; coverage 92,01%.
- Efek samping:
  - Template dan baseline DOCX tidak berubah. Hash demo berubah hanya karena
    copy `s29` pada YAML berubah; jumlah slide, chart, tabel, gambar, notes,
    dan warning tetap.
  - Jumlah kasus kontrak dan katalog layout tidak berubah.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/block-spec.md`,
    `docs/contracts/deck-schema.md`, `docs/contracts/layout-spec.md`,
    `docs/decisions/0029-deck-toc-list.md`, `docs/decisions/README.md`,
    `docs/dev/baseline.md`, `docs/dev/deck-baseline.json`,
    `docs/format/panduan-deck.md`, `docs/user/deck-authoring.md`,
    `examples/demo-deck/README.md`, `examples/demo-deck/deck.yaml`,
    `src/autooffice/deck/config/schema.py`,
    `src/autooffice/deck/verify/output.py`,
    `tests/deck/test_toc_list_layout.py`,
    `tests/deck/test_verify_output_edges.py`,
    `tests/tools/test_deck_corpus.py`.

## 2026-11-30 - DECK-FLAT dan saran layout valid

- Fase/lane: `deck-flat`, branch `feat/deck-flat`, basis `main` `02fcfab`;
  commit awal `d8faa89`.
- Masalah:
  - Pesan `DECK-FLAT` menyarankan `cards-2` dan `image-split-cards`, padahal
    kedua layout itu belum ada di `LAYOUT_NAMES`. Author tidak dapat langsung
    memakai saran tersebut.
  - `diagram` belum masuk himpunan layout visual, sehingga deck yang hanya
    memakai `diagram` dapat salah ditolak `no-visual`.
  - Jalur `--dry-run`, target Slides, dan `build_slides()` belum punya test
    penolakan `DECK-FLAT`; test build lama hanya memeriksa berkas, bukan
    direktori output.
  - `check --json` belum diuji untuk seluruh issue, severity, dan path.
  - Kontrak lane, ADR kontrak kualitas, dan entri execution log belum ada.
- Resolusi:
  - Saran dipisah per aturan. Aturan prosa, urutan prosa, dan rasio layout
    memakai `cards-3`, `image-split`, `table`, `chart`, atau `list`. Aturan
    tanpa layout visual memakai `image-split`, `diagram`, `table`, `chart`,
    atau `cards-3`. `cards-2` dan `image-split-cards` tetap berada di himpunan
    visual untuk kompatibilitas kontrak, tetapi tidak muncul di pesan sampai
    layout itu benar-benar terdaftar.
  - `diagram` ditambahkan ke `VISUAL_LAYOUTS`; pesan `no-visual` hanya
    mencantumkan nama visual yang ada di `LAYOUT_NAMES`.
  - Test baru mencakup `--dry-run`, target Slides, `build_slides()` langsung,
    direktori output tidak dibuat, serta `check --json` yang memeriksa semua
    issue, severity, dan path.
  - Kontrak `docs/contracts/deck-quality.md`, lane `deck-flat`, ADR 0030, dan
    entri log ini ditambahkan. Indeks lane, register audit, indeks ADR, dan
    panduan author diperbarui.
  - Fixture test lama yang memakai deck satu sampai tiga slide tanpa layout
    visual ditambah slide tabel atau flow. Alasannya, aturan `no-visual` tidak
    punya ambang minimal sehingga deck fixture lama akan gagal lebih dulu
    sebelum perilaku yang diuji tercapai. Perubahan ini hanya menyentuh fixture
    test; template, geometri, deck demo, dan baseline tidak berubah.
- Efek samping:
  - Tidak ada perubahan template, hash baseline, output demo, atau geometri.
  - Jumlah issue `DECK-FLAT` tidak berubah; hanya teks saran dan daftar visual
    pada pesan `no-visual` yang berubah.
  - Lane `deck-flat` aktif bersamaan dengan `deck-v2`; kepemilikan path dibagi
    agar tidak ada pemilik ganda.
- Catatan gate:
  - `uv run pytest tests/deck tests/cli tests/tools/test_check_contracts.py -q`:
    1124 passed.
  - `uv run python tools/quality/gen_docs.py` dan `--check`: 6 blok sinkron.
  - `uv run python tools/quality/check_docs.py`: 95 dokumen, 592 tautan,
    37 TOC, 0 broken.
  - `uv run python tools/quality/check_lane_contracts.py`: 2 kontrak, 66 kasus,
    0 pelanggaran.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2786 passed,
    1 skipped, 1 deselected; coverage 92,06%.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/deck-quality.md`,
    `docs/user/deck-authoring.md`, `docs/decisions/0030-deck-quality.md`,
    `docs/decisions/README.md`, `docs/dev/audit-register.md`,
    `docs/dev/lanes/deck-flat.md`, `docs/dev/lanes/README.md`.
  - `src/autooffice/deck/quality/flat.py`,
    `src/autooffice/deck/quality/__init__.py`.
  - `tests/deck/test_quality_flat.py`, `tests/cli/test_deck_flat.py`,
    `tests/deck/slides/test_build_slides.py`.

## 2026-11-30 - Layout cards-2 dan image-split-cards

- Fase/lane: Wave 2 layout kartu, branch `feat/cards-2`, basis `main`
  `f43a215`.
- Masalah:
  - `cards-2` belum ada, padahal dua kartu lebar dibutuhkan untuk pasangan
    kelebihan/kekurangan tanpa tiga kolom sempit.
  - `image-split-cards` belum ada, sehingga gambar dan dua kartu bertumpuk
    tidak dapat ditulis dalam satu layout.
  - `CardIR` hanya menyimpan body; belum ada bullets per kartu, formatting
    bullet, maupun kapasitas bullets.
  - `DECK-FLAT` masih menyebut `cards-2` dan `image-split-cards` sebagai layout
    yang belum tersedia.
- Resolusi:
  - Menambahkan layout `cards-2` (dua kartu 5,60 x 4,91 in, gutter 0,33) dan
    `image-split-cards` (gambar 5,2 x 4,91 in di kiri; dua kartu 5,98 x 2,35
    in di kanan). Keduanya memakai surface putih, border `#E5E7EB`, radius
    6 persen, tanpa strip dekorasi.
  - `CardIR` mendapat `bullets`; body menjadi opsional dan minimal satu dari
    body/bullets wajib. Schema menerima tepat 2 kartu untuk kedua layout baru,
    maksimal 6 bullets, dan menolak bullets pada `cards-3`.
  - Template dan checker menurunkan peran shape per layout: `bullets` hanya
    ada pada `cards-2` dan `image-split-cards`. Token `cards2` dan
    `split_cards` menyimpan geometri internal; tipografi tetap memakai
    `cards.typography`.
  - Binder mengisi body lalu bullets, mempertahankan bullet char, dan
    memeriksa kapasitas keduanya dengan pesan **DECK-FIT** di
    `slides[N].cards[i].body` atau `slides[N].cards[i].bullets`.
  - Verifier memeriksa jumlah kartu, surface, peran teks, bullet char,
    picture image-split-cards, dan tidak ada placeholder.
  - Saran `DECK-FLAT` kini menyebut `cards-2` dan `image-split-cards` karena
    keduanya sudah ada di `LAYOUT_NAMES`.
- Rebaseline:
  - Template indigo `0928e32650557ca2e55660355bb30c3528a7d65d67a52e788d123ef39f701fd8`,
    hitam `6a6e37ddc00c19b00a4f61a60f86910c2960e3fa74d0c1be6f32f682abac5631`.
  - Demo indigo `7623611e6e475e4dedf8a6bd1c752033902d71b29b726353dee8adedc78ddb75`,
    demo hitam `356abbfee2a2cc2526367c36110f9a9dfaafbd06101349952a24f1d82ff691d5`.
    Demo tidak memakai layout baru; hash berubah karena template berubah.
  - Baseline DOCX tidak berubah.
- Contoh pesan DECK-FIT:
  - `slides[0].cards[0].body: body kartu 'card1_body' meluap setelah wrap
    (28 baris): butuh 423.4 pt, tersedia 86.4 pt`
  - `slides[0].cards[0].bullets: bullets kartu 'card1_bullets' meluap setelah
    wrap (36 baris): butuh 544.3 pt, tersedia 93.6 pt`
  - Kartu image-split-cards yang lebih pendek dapat menolak tiga baris bullets:
    `slides[0].cards[1].bullets: bullets kartu 'card2_bullets' meluap setelah
    wrap (3 baris): butuh 45.4 pt, tersedia 30.2 pt`
- Catatan gate:
  - `uv run python tools/deck_template/build.py` dan `--check`: kedua template
    cocok dengan manifest.
  - `uv run autooffice check examples/demo-deck/deck.yaml`: bersih.
  - Build demo indigo dan hitam: 30 slide, 4 chart, 3 tabel, 4 gambar,
    0 warning; dua build byte-identik.
  - `uv run python tools/quality/check_deck_corpus.py`: 2 artefak lulus.
  - `uv run pytest tests/deck tests/design tests/tools/test_deck_template.py
    tests/tools/test_deck_template_checker.py tests/tools/test_deck_corpus.py
    -q`: 999 passed.
  - `uv run python tools/quality/gen_docs.py` dan `--check`: 6 blok sinkron.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2810 passed,
    1 skipped, 1 deselected; coverage 92,02%.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/block-spec.md`,
    `docs/contracts/deck-ir.md`, `docs/contracts/deck-quality.md`,
    `docs/contracts/deck-schema.md`, `docs/contracts/design-token.md`,
    `docs/contracts/layout-spec.md`, `docs/contracts/pptx-renderer.md`,
    `docs/decisions/0030-deck-quality.md`, `docs/dev/baseline.md`,
    `docs/dev/deck-baseline.json`, `docs/dev/lanes/deck-flat.md`,
    `docs/dev/lanes/deck-v2.md`, `docs/format/panduan-deck.md`,
    `docs/user/deck-authoring.md`, `examples/demo-deck/README.md`.
  - `src/autooffice/deck/config/schema.py`,
    `src/autooffice/deck/contracts/template.py`,
    `src/autooffice/deck/copy/checker.py`,
    `src/autooffice/deck/data/template-spec.yaml`,
    `src/autooffice/deck/data/templates/*`,
    `src/autooffice/deck/model/ir.py`,
    `src/autooffice/deck/quality/flat.py`,
    `src/autooffice/deck/render/binder.py`,
    `src/autooffice/deck/render/build.py`,
    `src/autooffice/deck/template/contract.py`,
    `src/autooffice/deck/template/spec.py`,
    `src/autooffice/deck/verify/output.py`,
    `src/autooffice/design/data/tokens.yaml`,
    `src/autooffice/design/theme.py`, `src/autooffice/design/tokens.py`,
    `tools/deck_template/build.py`, `tools/quality/check_deck_template.py`.
  - `tests/cli/test_deck_flat.py`, `tests/deck/test_cards2_layout.py`,
    `tests/deck/test_packaging.py`, `tests/deck/test_quality_flat.py`,
    `tests/deck/test_template_contract.py`, `tests/deck/test_template_spec.py`,
    `tests/design/test_themes.py`, `tests/tools/test_deck_corpus.py`,
    `tests/tools/test_deck_template.py`,
    `tests/tools/test_deck_template_checker.py`.

## 2026-12-01 - Tutup temuan review cards-2

- Fase/lane: lanjutan Wave 2 kartu, branch `feat/cards-2`, HEAD awal
  `18c3dbf`.
- Masalah:
  - `bullets` kartu menerima newline internal; binder meratakan newline
    sedangkan verifier membandingkan teks mentah, sehingga input schema-valid
    dapat gagal `DECK-OUTPUT`.
  - Beberapa dokumen masih menyebut 18 layout.
  - `docs/contracts/layout-spec.md` menyebut jumlah shape kartu baru secara
    keliru, dan `docs/contracts/deck-schema.md` belum memisahkan field
    `cards-3` dari `cards-2`/`image-split-cards`.
  - Belum ada pemeriksaan satu baris untuk judul kartu.
  - `CARD_COUNT` dan `CARD_REQUIRED_FIELDS` diekspor tetapi tidak dipakai.
- Resolusi:
  - `_card_bullets` menolak `\n`, `\r`, dan `\r\n` dengan `DECK-SCHEMA` pada
    path `slides[N].cards[i].bullets[j]`.
  - README dan README generator tidak lagi menyalin jumlah layout; katalog
    generated di `docs/contracts/layout-spec.md` menjadi rujukan.
  - Kontrak layout menuliskan enam peran teks `cards-3` dan tujuh peran teks
    `cards-2`/`image-split-cards`; kontrak schema memisahkan field per layout.
  - Copy checker mendokumentasikan field kartu yang diperiksa, termasuk
    locator `sXX.cards[i].bullets[j]`.
  - Binder memeriksa judul kartu maksimal satu baris dan gagal `DECK-FIT` di
    `slides[N].cards[i].title`.
  - `CARD_COUNT` dan `CARD_REQUIRED_FIELDS` dihapus dari definisi dan ekspor.
  - Test baru mencakup newline bullets, judul kartu hilang, bullets kosong,
    overflow title/body/bullets, body+bullets bersamaan, gambar top-align/
    contain, z-order surface, serta fill/border/radius kartu.
- Catatan gate:
  - `uv run pytest tests/deck tests/cli tests/tools/test_deck_template.py -q`:
    1182 passed.
  - `uv run python tools/quality/gen_docs.py` dan `--check`: 6 blok sinkron.
  - `uv run python tools/quality/check_docs.py`: 95 dokumen, 595 tautan,
    37 TOC, 0 broken.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2822 passed,
    1 skipped, 1 deselected.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `README.md`, `tools/deck_template/README.md`,
    `docs/contracts/block-spec.md`, `docs/contracts/copy.md`,
    `docs/contracts/deck-schema.md`, `docs/contracts/layout-spec.md`,
    `docs/contracts/pptx-renderer.md`, `docs/format/panduan-deck.md`,
    `docs/user/deck-authoring.md`.
  - `src/autooffice/deck/config/schema.py`,
    `src/autooffice/deck/render/binder.py`,
    `src/autooffice/deck/template/spec.py`, `src/autooffice/design/theme.py`,
    `src/autooffice/design/tokens.py`, `tools/deck_template/build.py`.
  - `tests/deck/test_cards2_layout.py`, `tests/deck/test_copy_transcript.py`.

## 2026-12-01 - Geometri teks image-split-cards

- Fase/lane: lanjutan Wave 2 kartu, branch `fix/split-cards-geometry`, basis
  `main` `7d03dd0`.
- Masalah:
  - Token `split_cards` hanya memberi body dan bullets 0,42 in per shape pada
    kartu 2,35 in, sehingga konten harus dipadatkan ekstrem dan kartu tampak
    kosong.
  - Body dan bullets `image-split-cards` memakai area berbeda di token,
    padahal kartu pendek tidak cukup untuk dua blok teks terpisah.
- Resolusi:
  - Token `split_cards` ditata ulang: kicker 0,08–0,22 in, title 0,24–0,54 in,
    body dan bullets berbagi area 0,55–1,60 in, metric 1,65–1,97 in, metric
    label 1,68–1,82 in, dan source 1,92–2,06 in. Seluruh nilai disimpan dalam
    EMU di `tokens.yaml`.
  - Validator token menolak `split_cards` yang memisahkan rect body dan
    bullets, sehingga area bersama tidak bisa dilanggar lewat data.
  - Schema menolak kartu `image-split-cards` yang memuat body dan bullets
    sekaligus dengan **DECK-SCHEMA** di `slides[N].cards[i].bullets`.
    `cards-2` tetap menerima keduanya karena memakai shape terpisah.
  - Template kedua theme diregenerasi dari token baru; kapasitas body menjadi
    lima baris 14 pt (75,6 pt) dan baris keenam gagal **DECK-FIT**.
  - Dokumen kontrak, authoring, panduan, dan baseline diperbarui.
- Rebaseline:
  - Template indigo `5143d534ec8ae61cd237b048876b56aef7d237eb2a001305c8dc1c107064cab1`,
    hitam `5b6ee3b2fe9414d9b4771be67125a3de146f3b6be85959ce081c8fc604288a52`.
  - Demo indigo `7623611e6e475e4dedf8a6bd1c752033902d71b29b726353dee8adedc78ddb75`
    dan demo hitam `356abbfee2a2cc2526367c36110f9a9dfaafbd06101349952a24f1d82ff691d5`
    tidak berubah: demo tidak memakai `image-split-cards` dan layout yang tidak
    dipakai tidak masuk paket keluaran. Dua build per tema byte-identik.
  - Baseline DOCX tidak berubah.
- Catatan gate:
  - `uv run python tools/deck_template/build.py` dan `--check`: kedua template
    cocok dengan manifest.
  - `uv run autooffice check examples/demo-deck/deck.yaml`: bersih.
  - Build demo indigo dan hitam: 30 slide, 4 chart, 3 tabel, 4 gambar,
    0 warning; dua build byte-identik.
  - `uv run python tools/quality/check_deck_corpus.py`: 2 artefak lulus.
  - `uv run pytest tests/deck tests/design tests/tools/test_deck_template.py
    tests/tools/test_deck_template_checker.py tests/tools/test_deck_corpus.py
    -q`: 1018 passed.
  - `uv run python tools/quality/gen_docs.py` dan `--check`: 6 blok sinkron.
  - `uv run python tools/quality/gate.py`: exit 0; pytest penuh 2829 passed,
    1 skipped, 1 deselected; coverage 92,04%.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/block-spec.md`,
    `docs/contracts/deck-schema.md`, `docs/contracts/design-token.md`,
    `docs/contracts/layout-spec.md`, `docs/contracts/pptx-renderer.md`,
    `docs/dev/baseline.md`, `docs/format/panduan-deck.md`,
    `docs/user/deck-authoring.md`.
  - `src/autooffice/deck/config/schema.py`,
    `src/autooffice/deck/data/templates/*`,
    `src/autooffice/design/data/tokens.yaml`, `src/autooffice/design/theme.py`,
    `src/autooffice/design/tokens.py`.
  - `tests/deck/test_cards2_layout.py`, `tests/design/test_themes.py`,
    `tests/design/test_tokens_validation.py`.

## 2026-12-01 - Kartu bertumpuk tanpa metric

- Fase/lane: lanjutan `fix/split-cards-geometry`, HEAD awal `3571fb0`.
- Masalah:
  - Setelah area body/bullets dibesarkan, metric 28 pt pada kartu 2,35 in
    tidak muat dan bertumpuk dengan source; label 10 pt juga hanya menyisakan
    ruang sempit.
  - Mempertahankan metric, label, dan source berarti mengorbankan area body
    yang baru diperbaiki.
- Resolusi:
  - `image-split-cards` hanya mendukung kicker, title, dan body **atau**
    bullets. Metric, metric label, dan source dihapus dari layout ini.
  - Token `split_cards` kini berisi empat peran; body/bullets memakai
    0,55-2,10 in (height 1,55) dan menyisakan padding bawah 0,25 in.
    Validator token menolak peran di luar empat itu dan memastikan body dan
    bullets berbagi rect.
  - Tipe token dipisah menjadi `SplitCardsTokens`/`SplitCardsData`; template,
    checker, dan verifier memakai `SPLIT_CARD_TEXT_ROLES` sehingga shape
    metric/label/source tidak dibuat pada layout ini.
  - Schema menolak `metric`, `metric_label`, dan `source` pada item kartu
    `image-split-cards` dengan **DECK-UNKNOWN-KEY**; body dan bullets tetap
    tepat satu.
  - Template kedua theme diregenerasi; jumlah shape layout
    `image-split-cards` turun dari 20 menjadi 14.
  - Dokumen layout, schema, block, token, authoring, panduan, renderer, dan
    baseline diperbarui.
- Rebaseline:
  - Template indigo `bbb297e62bbdbbedff4a185ee981ad88b0150f092b40d7dea34384f389a38157`,
    hitam `b7eb74ffe0d293ff72d0761fef9f2c698f21f65e27bd6adfd6a0a2ad75720d7e`.
  - Demo indigo `7623611e6e475e4dedf8a6bd1c752033902d71b29b726353dee8adedc78ddb75`
    dan demo hitam `356abbfee2a2cc2526367c36110f9a9dfaafbd06101349952a24f1d82ff691d5`
    tidak berubah karena demo tidak memakai `image-split-cards`. Dua build per
    tema byte-identik.
  - Baseline DOCX tidak berubah.
- Catatan gate:
  - `uv run python tools/deck_template/build.py` dan `--check`: kedua template
    cocok dengan manifest.
  - `uv run autooffice check examples/demo-deck/deck.yaml`: bersih.
  - Build demo indigo dan hitam: 30 slide, 4 chart, 3 tabel, 4 gambar,
    0 warning.
  - `uv run python tools/quality/check_deck_corpus.py`: 2 artefak lulus.
  - `uv run pytest tests/deck tests/design tests/tools/test_deck_template.py
    tests/tools/test_deck_template_checker.py tests/tools/test_deck_corpus.py
    -q`: 1021 passed.
  - `uv run python tools/quality/gen_docs.py` dan `--check`: 6 blok sinkron.
  - `uv run python tools/quality/gate.py`: exit 0.
- File yang berubah:
  - `AUTO_OFFICE_EXECUTION_LOG.md`, `docs/contracts/block-spec.md`,
    `docs/contracts/deck-schema.md`, `docs/contracts/design-token.md`,
    `docs/contracts/layout-spec.md`, `docs/contracts/pptx-renderer.md`,
    `docs/dev/baseline.md`, `docs/format/panduan-deck.md`,
    `docs/user/deck-authoring.md`.
  - `src/autooffice/deck/config/schema.py`,
    `src/autooffice/deck/data/templates/*`,
    `src/autooffice/deck/template/spec.py`,
    `src/autooffice/design/data/tokens.yaml`, `src/autooffice/design/theme.py`,
    `src/autooffice/design/tokens.py`.
  - `tests/deck/test_cards2_layout.py`,
    `tests/deck/test_template_contract.py`, `tests/design/test_themes.py`,
    `tests/design/test_tokens_validation.py`, `tests/tools/test_deck_template.py`.
