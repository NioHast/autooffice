# ADR 0022: Kontrak Lane dan Kontrak Produk

- Status: diterima
- Tanggal: 2026-11-17
- Pemilik: DOCX owner
- Rujukan: [agent-rules.md](../dev/agent-rules.md),
  [audit-plan.md](../dev/audit-plan.md),
  [indeks kontrak](../dev/lanes/README.md), dan
  [kontrak DOCX](../contracts/docx.md)

## Konteks

AutoOffice sudah memakai `docs/contracts/` sebagai kontrak produk: perilaku
publik yang mengikat pengguna, CLI, pipeline, dan output. Kontrak produk
berubah hanya lewat ADR.

Pekerjaan perbaikan juga membutuhkan kontrak yang lebih sempit: tujuan lane,
input, output, jaminan, error mode, matriks kasus, acceptance, kepemilikan
berkas, dan hal di luar scope. Sebelumnya kontrak seperti itu ditulis di
deskripsi lane, sehingga tidak dapat di-diff, ditautkan, atau diuji checker.
Menaruhnya di `docs/contracts/` akan mencampur keputusan produk dengan rencana
kerja yang berumur pendek.

## Keputusan

1. **Kontrak produk tetap di `docs/contracts/`.** Isinya perilaku yang mengikat
   pengguna dan implementasi. Perubahan kontrak produk tetap memerlukan ADR.
2. **Kontrak lane berada di `docs/dev/lanes/`.** Setiap kontrak mengikuti
   `_template.md` dan terdaftar di `docs/dev/lanes/README.md` dengan status
   `aktif` atau `selesai`.
3. **Perubahan kontrak lane tidak memerlukan ADR.** Kontrak lane adalah alat
   kerja untuk satu perbaikan; perubahan cakupan di tengah lane menjadi lane
   baru sesuai aturan 18.
4. **Checker `lane-contracts` menegakkan struktur kontrak lane.** Checker
   memeriksa heading, isi bagian, jumlah kasus, path kepemilikan, ID register,
   dan indeks kontrak; checker menjadi langkah blocking di gate. Checker hanya
   menegakkan struktur, bukan mutu isi atau DoD. Lane dokumentasi/governance
   dikecualikan dari kewajiban kontrak lane.
5. **Kontrak produk menang bila bertabrakan dengan kontrak lane.** Kontrak lane
   tidak boleh menurunkan atau mengubah janji di `docs/contracts/`.

## Alternatif yang ditolak

| Alternatif | Alasan ditolak |
| --- | --- |
| Menyimpan kontrak lane di deskripsi lane. | Tidak dapat di-diff, ditautkan, atau diperiksa gate. |
| Menaruh semua kontrak lane di `docs/contracts/`. | Mencampur keputusan produk jangka panjang dengan rencana kerja per perbaikan. |
| Mewajibkan ADR untuk setiap kontrak lane. | Membebani perubahan kecil dan menggandakan keputusan yang sudah dicatat di kontrak lane. |
| Menegakkan kontrak lane hanya lewat review. | Aturan yang hanya hidup di dokumen mudah terlewat; checker memberi exit code yang dapat diuji. |

## Konsekuensi

- Lane baru wajib menambah kontrak dan baris indeks sebelum menulis kode.
- Kontrak produk dan kontrak lane memiliki jalur perubahan yang berbeda.
- Kontrak lane yang selesai dapat menunjuk berkas yang sudah dihapus; checker
  tidak memeriksa path kepemilikan lane berstatus `selesai`.
- Format kontrak lane diuji oleh `tests/tools/test_quality_tools.py` dan
  dijalankan pada setiap gate.

## Status

Diterima dan berlaku untuk seluruh lane perbaikan AutoOffice.
