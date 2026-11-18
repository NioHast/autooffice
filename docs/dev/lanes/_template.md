# Kontrak <ID> — <judul>

Templat ini adalah format wajib kontrak kerja. Ganti seluruh placeholder, simpan
sebagai `docs/dev/lanes/<id>-<slug>.md`, dan tulis kontrak sebelum worker menulis
kode. Checker `tools/quality/check_lane_contracts.py` menolak bagian yang hilang,
kasus kurang dari enam, dan ID register yang tidak ada.

## Tujuan

| ID register | Ringkasan |
| --- | --- |
| `<ID>` | <Satu kalimat: gejala, akar masalah, dan hasil yang dituju.> |

Jelaskan mengapa lane ini ada dan perilaku apa yang berubah bagi pengguna.

## Input

<Sebutkan berkas Markdown/DOCX, bentuk input, dan precondition yang harus ada
sebelum lane berjalan.>

## Output

<Sebutkan artefak yang dihasilkan dan perilaku akhir yang bisa diamati.>

## Jaminan

- <Perilaku yang wajib benar setelah perbaikan.>
- <Perilaku lama yang tidak boleh berubah.>

## Nilai yang dikonfigurasi

Tabel ini adalah cermin `ConfigKey` pada kontrak kode. Setiap baris wajib
menunjuk path schema yang benar dan menamai kasus negatif yang ada di bagian
Matriks kasus. Isi `-` bila lane tidak memiliki kunci konfigurasi.

| Path | Owner | Required when | Kasus negatif |
| --- | --- | --- | --- |
| `<kunci.bertitik>` | `<document.md / metadata>` | `<kondisi kunci wajib ada>` | `<nama kasus>` |

## Error mode

| Kondisi | Error/pesan | Path/exit code |
| --- | --- | --- |
| <input tidak didukung> | <kode dan pesan domain> | <path final dan exit code> |

## Matriks kasus

| Kasus | Harapan |
| --- | --- |
| <kasus utama> | <output atau error yang diharapkan> |
| <kasus 2> | <output atau error yang diharapkan> |
| <kasus 3> | <output atau error yang diharapkan> |
| <kasus 4> | <output atau error yang diharapkan> |
| <kasus 5> | <output atau error yang diharapkan> |
| <kasus 6> | <output atau error yang diharapkan> |

Minimal 6 baris; minimal satu baris memuat `gagal`, `error`, `ditolak`, atau
`raise`. Kualitas dan cakupan kasus dinilai reviewer, bukan checker.

## Acceptance

- Test `<path test>` gagal sebelum perbaikan dan lulus sesudahnya.
- Test fix-sensitive: membalik perbaikan membuat test gagal.
- Gate penuh lulus → commit ke branch lane → gate lagi dari tree bersih →
  `git commit --amend` bila merah → merge hanya setelah run terakhir lulus.
- Saat merge, orchestrator mengubah baris `docs/dev/lanes/README.md` menjadi
  `selesai` + SHA.
- Hash sha256 dan jumlah halaman `examples/thesis-single`,
  `examples/proposal-single`, dan `examples/assignment-single` dicatat di
  laporan lane.

## Kepemilikan

- `<path/berkas.py>`
- `<path/direktori>/**`

Penanda `(baru)`/`(dihapus)` ditulis tepat setelah backtick dan berarti
keberadaannya tidak diperiksa; path tanpa penanda wajib ada.

## Di luar scope

- <Temuan atau path yang sengaja tidak diperbaiki di lane ini beserta alasannya.>
