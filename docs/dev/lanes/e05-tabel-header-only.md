# Kontrak E-05 — Tabel header-only dengan caption bawah

## Tujuan

| ID register | Ringkasan |
| --- | --- |
| E-05 | Validator menolak tabel header-only yang caption-nya berada di bawah tabel. |

Bug E-05 di [audit-register.md](../audit-register.md) baris 141: Pandoc
memproduksi `Table` + `Caption`, tetapi `check_text` menganggap tabel tanpa
baris data tidak berakhir sehingga caption bawah tidak terdeteksi. Lane ini
membuat validator menerima bentuk itu tanpa melonggarkan aturan caption tabel
normal.

## Input

- Body Markdown tanpa front matter; validator bekerja pada body setelah front
  matter dipotong.
- Tabel GFM header-only: satu baris header, satu baris delimiter, tanpa baris
  data, dengan caption bawah `: Judul tabel`.
- Tabel normal pembanding dengan header dan minimal satu baris data.
- Tabel di dalam code fence bukan tabel dan tetap diabaikan.

## Output

- `check_text` dan `check_markdown` mengembalikan daftar kosong untuk tabel
  header-only dengan caption bawah.
- Build DOCX menghasilkan satu tabel dengan satu caption di bawah; caption tidak
  digandakan dan tidak berpindah ke tabel lain.
- `CaptionIssue` kind `tabel` tetap dihasilkan untuk tabel header-only tanpa
  caption.

## Jaminan

- Caption bawah dikaitkan tepat sekali ke tabel header-only.
- Tabel normal dengan caption atas atau bawah tetap diterima seperti sebelumnya.
- Dua tabel berurutan tidak berbagi caption.
- Caption di dalam sel tabel bukan caption tabel.
- Tabel header-only tanpa caption tetap ditolak kecuali memakai marker resmi.

## Error mode

| Kondisi | Error/pesan | Path/exit code |
| --- | --- | --- |
| Tabel header-only tanpa caption dan tanpa marker | `CaptionIssue` kind `tabel` dengan pesan `tanpa caption; tambahkan baris ': Judul tabel' ...` | Path berkas Markdown; build gagal `VAL-CAPTION` dengan exit 1 |
| Caption berada di dalam sel tabel | Tidak dihitung sebagai caption tabel; issue tabel tanpa caption tetap muncul | Path berkas Markdown; build gagal `VAL-CAPTION` dengan exit 1 |

## Matriks kasus

| Kasus | Harapan |
| --- | --- |
| Header-only dengan caption bawah | Diterima, nol issue |
| Header-only tanpa caption | Gagal validasi dengan satu issue `tabel` pada baris header |
| Tabel normal dengan caption bawah | Diterima, nol issue |
| Dua tabel berurutan dengan caption bawah masing-masing | Diterima, dua tabel, dua caption, caption tidak tertukar |
| Caption di dalam sel tabel | Gagal validasi; caption sel bukan caption tabel |
| Tabel header-only di dalam code fence | Diabaikan; bukan tabel dan tidak menghasilkan issue |

## Acceptance

- Test regresi di `tests/docx/test_validate_captions.py` gagal sebelum
  perbaikan dan lulus sesudahnya.
- Test fix-sensitive: membalik perubahan deteksi akhir tabel membuat kasus
  header-only dengan caption bawah gagal.
- `uv run pytest tests/docx/test_validate_captions.py -q` lulus.
- `uv run python tools/quality/gate.py` penuh setelah perubahan lane di-commit
  ke branch lane, sebelum merge.
- Hash sha256 dan jumlah halaman `examples/thesis-single`,
  `examples/proposal-single`, dan `examples/assignment-single` dicatat di
  laporan lane.

## Kepemilikan

- `src/autooffice/docx/stages/validate.py`
- `tests/docx/test_validate_captions.py`

## Di luar scope

- E-01 marker istilah di sel tabel, E-02 footnote, E-03 inline code, dan E-04
  footnote code block: lane terpisah.
- Perubahan parser Pandoc dan caption styling.
- Perubahan label atau prefix caption; lane caption menanganinya.
