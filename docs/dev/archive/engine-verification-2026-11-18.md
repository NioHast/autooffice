Status: historis. Verifikasi engine sebelum perbaikan section dan logo. Angka halaman di sini bukan baseline saat ini.

# Verifikasi engine `next` (arsip 18 November 2026)

Konteks: verifikasi engine `next` pada 3 contoh + 8 dokumen korpus, basis
`c7234cb`, sebelum cutover. Tidak ada perubahan `src/`; artefak tidak dikomit.

Halaman saat itu: **18/8/8** (thesis/proposal/assignment), dibanding legacy
**21/9/8**; selisih −3/−1/0.

Temuan utama: logo sampul `logo.jpg` hilang di ketiga contoh — proposal `next`
tidak punya part media — dan peran section belum sepenuhnya sesuai legacy:
DAFTAR PUSTAKA memperoleh peran `back`, sedangkan legacy `body`. Laporan asli
menjelaskan selisih halaman dari TOC yang menyatu dengan halaman lain (tanpa
marker `<!-- daftar-isi -->`) dan daftar tabel/gambar yang tidak dibuat karena
marker daftar tidak dipakai.

Status sekarang: logo sudah tertanam dan peran section sudah diperbaiki;
baseline aktif **21/9/8** di `docs/dev/baseline.md`.

Halaman ini disimpan hanya untuk menjelaskan mengapa baseline berubah dari
18 ke 21.
