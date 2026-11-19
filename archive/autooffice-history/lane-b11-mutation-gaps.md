> **Arsip lane.** Tidak ada merge commit khusus yang dapat dibuktikan untuk B-11. Kontrak ini diarsipkan sebagai catatan historis dan bukan acuan aktif.

# Kontrak B-11 — Mutation gaps tabel dan caption

## Tujuan

| ID register | Ringkasan |
| --- | --- |
| B-11 | Tiga mutasi tampilan tabel dan caption lolos dari 116 test yang ada. |

Bug B-11 di `audit-register.md` baris 252: fallback
header baris tabel `[]`, warna caption `FF0000`, dan margin kiri sel `0` tidak
tertangkap test. Lane ini menambah regresi yang gagal pada setiap mutasi dan
tidak lolos secara vakum.

## Input

- Suite `tests/docx/test_tables.py` dan `tests/docx/test_stages_captions.py`
  beserta fixture DOCX/Markdown yang sudah ada.
- Tiga operator mutasi: ganti header baris tabel dengan `[]`, paksa warna run
  caption menjadi `FF0000`, dan paksa margin kiri sel menjadi `0`.
- `reference.docx` dan style caption sebagai pembanding warna dan margin.

## Output

- Test regresi baru yang gagal pada setiap mutasi dan lulus pada kode benar.
- Mutation report tiga operator dengan nol survivor.
- Build normal tidak berubah: header, warna caption, dan margin kiri sel tetap
  mengikuti style/reference.

## Jaminan

- Header baris tabel dibaca dari baris header atau `w:tblHeader`, bukan fallback
  `[]` saat baris tersedia.
- Warna caption mengikuti style/reference, bukan `FF0000` hardcoded.
- Margin kiri sel mengikuti style/reference, bukan `0` paksa.
- Test tidak lolos vakum: assertion precondition memeriksa fixture benar-benar
  memiliki header, caption, dan margin yang diuji.

## Error mode

| Kondisi | Error/pesan | Path/exit code |
| --- | --- | --- |
| Mutasi bertahan pada kode | Test regresi gagal pada assertion nilai | `tests/docx/test_tables.py` atau `tests/docx/test_stages_captions.py`; pytest exit 1 |
| Fixture tidak memiliki properti yang diuji | Assertion precondition gagal, bukan skip | Path test; pytest exit 1 |
| Mutation run tidak menghasilkan laporan | Lane tidak memenuhi acceptance | Laporan lane; gate tidak boleh dinyatakan lulus |

## Matriks kasus

| Kasus | Harapan |
| --- | --- |
| Header baris tabel tersedia | Header berisi teks header, bukan `[]`; mutasi `[]` membuat test gagal |
| Header baris tabel kosong secara eksplisit | Fallback `[]` hanya dipakai bila baris header benar-benar tidak ada |
| Caption memakai warna default style | Run color bukan `FF0000` dan sama dengan nilai reference |
| Caption memakai warna eksplisit dari input | Warna eksplisit dipertahankan, tidak ditimpa `FF0000` |
| Margin kiri sel memakai default style | Nilai mengikuti style/reference, bukan `0` paksa |
| Margin kiri sel eksplisit dari input | Nilai eksplisit dipertahankan |

## Acceptance

- `uv run pytest tests/docx/test_tables.py tests/docx/test_stages_captions.py -q`
  lulus.
- Mutation run untuk tiga operator menghasilkan nol survivor.
- Test fix-sensitive: membalik setiap perbaikan membuat test regresi gagal.
- `uv run python tools/quality/gate.py` penuh setelah perubahan lane di-commit
  ke branch lane, sebelum merge.
- Hash sha256 dan jumlah halaman `examples/thesis-single`,
  `examples/proposal-single`, dan `examples/assignment-single` dicatat di
  laporan lane.

## Kepemilikan

- `tests/docx/test_tables.py` (dihapus)
- `tests/docx/test_stages_captions.py` (dihapus)
- `src/autooffice/docx/package/tables.py` (dihapus)
- `src/autooffice/docx/package/captions.py` (dihapus)

## Di luar scope

- B-08 direct formatting dan B-09 duplikasi builder; lane lain.
- Golden visual PPTX dan pengecekan tampilan manual di Word.
- Test lemah di berkas selain dua test pemilik di atas.
