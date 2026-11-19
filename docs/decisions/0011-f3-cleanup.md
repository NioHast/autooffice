# ADR 0011: Pembersihan F3 dan Penghapusan Legacy

- Status: diterima; sebagian superseded oleh [ADR 0013](0013-remove-pdf-arial.md)
- Tanggal: 2026-11-14
- Pemilik: integration owner
- Keputusan terkunci: L01, L02, L13, L16, L18, L20, L25
- Rujukan: `AUTO_OFFICE_PLAN.md` bagian 13.5, 16, 18.1, dan 18.12; ADR 0002, 0006, 0007-0010, dan 0013

## Konteks

F3 adalah fase integrasi dan finalisasi: kode legacy tidak boleh hidup
berdampingan dengan AutoOffice. Daftar berkas, inventaris referensi, urutan
operasi, rollback, dan definisi selesai dipindahkan ke
[arsip rencana F3](../dev/archive/0011-f3-cleanup-plan.md) agar ADR hanya
memuat keputusan yang mengikat.

## Keputusan

1. **Legacy dihapus setelah parity.** `src/docgen/**`, tes legacy, adapter
   PowerShell, tool pengembang legacy, dan kontrak internal lama dihapus hanya
   setelah parity test terhadap baseline legacy lulus.
2. **Satu package dan satu permukaan.** Repo hanya memiliki package
   `autooffice`, entry point `autooffice`, satu gate, dan checker di
   `tools/quality/`.
3. **Tanpa shim.** Tidak ada shim, alias package, alias import, atau fallback
   ke `src/docgen`. Identifier yang dipertahankan (`DocgenError`, `DOCGEN`,
   `DOCGEN_WINWORD`, `DOCGEN_PANDOC`, dan `LAPORAN_PANDOC`) hanya boleh
   diubah lewat ADR baru.
4. **Rename terpisah.** Rename repo GitHub dan folder lokal adalah langkah
   F3-RENAME tersendiri, membutuhkan persetujuan eksplisit pemilik, dan tidak
   boleh dicampur dengan commit penghapusan.
5. **PDF/COM tidak kembali.** Bagian rencana yang menyebut PDF, COM,
   `pywin32`, embedding font, atau target `all` superseded oleh
   [ADR 0013](0013-remove-pdf-arial.md).

## Konsekuensi

Urutan operasi dan daftar berkas rinci dicatat di arsip. Yang tetap mengikat
adalah parity sebelum penghapusan, satu package tanpa shim, dan rename sebagai
langkah terpisah.

## Alternatif yang ditolak

- **Mempertahankan shim atau entry point lama.** Ditolak karena melanggar
  L01/L02 dan no-dead-code.
- **Menggabungkan rename dengan penghapusan, atau menyunting arsip agar grep
  bersih.** Ditolak karena rollback menjadi tidak jelas dan arsip harus tetap
  historis.

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
