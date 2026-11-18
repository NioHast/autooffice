# tools/reference

## base.docx

Bukan unduhan dari internet. Diekspor dari data yang tertanam di binary Pandoc:

    pandoc --print-default-data-file reference.docx > base.docx

- Pandoc saat ekspor: 3.13
- Ukuran: 11.031 byte
- sha256: f7143208d970de644eecc88b5586b037d9769f285a7dd81165460daba0896ac0
- Alasan di-vendor: hasil `build.py` harus deterministik dan tidak berubah
  ketika versi Pandoc di mesin pengguna berbeda.
- Regenerasi hanya dilakukan sengaja: ekspor ulang, perbarui hash di README,
  jalankan `build.py`, lalu `check_ref.py`.

## Lisensi

Pandoc dan data bawaannya (termasuk `reference.docx` default) didistribusikan
di bawah GPL-2.0-or-later. `base.docx` berasal dari data tersebut. Periksa
kewajiban lisensi sebelum distribusi produk; bila perlu, ganti dengan
referensi yang dibuat sendiri.
