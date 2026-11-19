> **Arsip lane.** Tidak ada merge commit khusus yang dapat dibuktikan untuk gate-wiring. Kontrak ini diarsipkan sebagai catatan historis dan bukan acuan aktif.

# Kontrak F06 + F12 — Wiring gate dan metadata stage

## Tujuan

| ID register | Ringkasan |
| --- | --- |
| F06 | 16 stage menghitung `metrics=` tanpa pembaca; `StageResult.artifacts`, `StageContext.repo_root/package_root`, dan `StageSpec.module` tidak dibaca. |
| F12 | Urutan dan metadata stage punya empat sumber: enum, `CANONICAL_ORDER`, `_RAW_STAGE_SPECS`, dan atribut kelas; `requires` dihitung dua kali. |

Lane ini menetapkan satu kontrak wiring sebelum lane checker menyentuh gate.
F06 dan F12 adalah temuan wiring yang menjadi alasan kontrak: metadata stage
dihitung tanpa pembaca, dan urutan stage punya empat sumber. Wiring gate juga
punya masalah yang sama: daftar langkah, dokumentasi gate, dan tabel alat dapat
berubah sendiri-sendiri. Kontrak ini menetapkan satu pemilik untuk keempat
berkas wiring tersebut serta satu sumber untuk daftar langkah gate dan metadata
stage.

## Input

- `tools/quality/gate.py` beserta tuple `build_steps()` dan test di
  `tests/tools/test_quality_tools.py`.
- `docs/dev/quality-gates.md` dan `tools/README.md` sebagai dokumentasi daftar
  langkah gate dan alat yang tersedia.
- Temuan F06 dan F12 di `docs/dev/audit-register.md` beserta path
  `src/autooffice/docx/pipeline.py` dan `src/autooffice/docx/stages/pandoc.py`
  sebagai bukti, bukan berkas yang diubah lane ini.
- Daftar checker di `tools/quality/` dan nama langkah gate yang sudah ada.

## Output

- Daftar langkah gate yang menjadi satu sumber untuk eksekusi, test, dan
  dokumentasi.
- Test kontrak wiring yang gagal bila checker baru tidak punya entri gate,
  baris dokumentasi, atau baris tabel alat.
- Kontrak tertulis untuk F06 dan F12: satu sumber metadata stage, satu
  perhitungan `requires`, dan field yang tidak dibaca dihapus atau diberi
  pembaca oleh lane pemilik pipeline.
- Baris `lane-contracts` dan `check_lane_contracts.py` tetap tercatat di gate,
  quality-gates, dan tabel alat.

## Jaminan

- Nama dan urutan langkah gate hanya didefinisikan di `build_steps()`; test,
  dokumentasi, dan tabel alat mengikuti daftar itu, bukan salinan terpisah.
- Setiap checker baru yang masuk gate punya satu baris di
  `docs/dev/quality-gates.md` dan satu baris di `tools/README.md`.
- Setiap langkah gate punya nama unik dan tidak ada checker yang dijalankan dua
  kali dengan nama berbeda.
- Metadata stage punya satu sumber; menambah stage hanya mengubah satu tabel
  dan `requires` dihitung satu kali per stage.
- Field F06 yang tidak punya pembaca dihapus atau dibaca oleh laporan build;
  tidak ada field yang dihitung lalu dibuang tanpa keputusan tertulis.
- Perilaku gate yang sudah ada tidak berubah: langkah lama tetap berjalan,
  blocking, dan berurutan seperti sebelumnya.

## Error mode

| Kondisi | Error/pesan | Path/exit code |
| --- | --- | --- |
| Checker baru tidak punya entri gate | Test kontrak wiring gagal dengan nama checker yang hilang | `tests/tools/test_quality_tools.py`; pytest exit 1 |
| Langkah gate tidak ada di `quality-gates.md` | Test kesesuaian dokumentasi gagal dengan nama langkah | `tests/tools/test_quality_tools.py`; pytest exit 1 |
| Langkah gate tidak ada di tabel `tools/README.md` | Test kesesuaian tabel alat gagal dengan nama langkah | `tests/tools/test_quality_tools.py`; pytest exit 1 |
| Dua langkah gate memakai nama sama | Gate menolak daftar langkah; test nama unik gagal | `tools/quality/gate.py`; exit 2 |
| Stage baru tidak punya metadata | Test cakupan metadata stage gagal | `tests/tools/test_quality_tools.py`; pytest exit 1 |
| `requires` dihitung dua kali | Test satu sumber metadata stage gagal | `tests/tools/test_quality_tools.py`; pytest exit 1 |

## Matriks kasus

| Kasus | Harapan |
| --- | --- |
| Checker baru ditambahkan ke `tools/quality/` tanpa entri gate | Test wiring gagal dan menyebut checker yang belum terdaftar |
| Checker baru ditambahkan ke gate tetapi dokumentasi belum diperbarui | Test kesesuaian docs gagal |
| Dua langkah gate memakai nama yang sama | Daftar langkah ditolak; test nama unik gagal |
| Urutan langkah gate diubah tanpa memperbarui test urutan | Test urutan gate gagal |
| Stage baru ditambahkan tanpa baris metadata | Test cakupan metadata stage gagal |
| `requires` stage dihitung di dua tempat | Test satu sumber metadata gagal |
| Field `metrics` dihitung tetapi tidak dibaca laporan | Test field tanpa pembaca gagal |
| Seluruh langkah gate, dokumentasi, dan tabel alat sinkron | Test wiring lulus dan `gate.py --list` mencetak daftar yang sama |

## Acceptance

- Test wiring di `tests/tools/test_quality_tools.py` gagal sebelum perubahan dan
  lulus sesudahnya.
- Test fix-sensitive: menghapus satu entri gate atau satu baris dokumentasi
  membuat test wiring gagal.
- `uv run pytest tests/tools/test_quality_tools.py -q` lulus.
- `uv run python tools/quality/gate.py` penuh setelah perubahan lane di-commit
  ke branch lane, sebelum merge.
- Hash sha256 dan jumlah halaman `examples/thesis-single`,
  `examples/proposal-single`, dan `examples/assignment-single` dicatat di
  laporan lane.

## Kepemilikan

- `tools/quality/gate.py`
- `tests/tools/test_quality_tools.py`
- `docs/dev/quality-gates.md`
- `tools/README.md`

## Di luar scope

- Perubahan runtime `src/autooffice/docx/pipeline.py`,
  `src/autooffice/docx/stages/pandoc.py`, dan modul stage untuk F06/F12;
  lane pemilik pipeline mengerjakannya memakai kontrak ini.
- Isi checker baru `check_dead_code`, `check_artifact_graph`, `check_complexity`,
  `check_invariants`, `check_value_ownership`, `check_style_overwrite`,
  `check_test_strength`, dan `check_scalability`; lane checker memilikinya.
- Perubahan isi `docs/dev/audit-register.md`; register diperbarui orchestrator
  saat merge, bukan oleh lane.
