# Format Panduan

Direktori ini menyimpan bahan acuan format tesis Program Studi Magister Sistem
Informasi UNDIP untuk implementasi DOCX. Isinya bukan kontrak produksi;
kontrak tetap berada di [kontrak DOCX](../contracts/docx.md) dan
[kontrak dokumentasi](../contracts/documentation.md).

## Berkas

| Berkas | Isi |
| --- | --- |
| [panduan-teks.md](panduan-teks.md) | Ekstraksi mentah teks PDF panduan tahun 2022 edisi 9, 33 halaman, tanpa perubahan kata atau ejaan. |
| `panduan.md` | Ringkasan aturan per topik dengan ID aturan dan rujukan halaman. Belum tersedia di branch ini; tautan ditambahkan setelah berkas itu tersedia. |
| [corpus.md](corpus.md) | Korpus dokumen uji, contoh nyata, dan snapshot DOCX. |

## Hubungan antarberkas

- `panduan-teks.md` adalah sumber. Berkas itu tidak disunting saat ringkasan
  dibuat.
- `panduan.md` memuat ketentuan yang tertulis pada sumber dan catatan
  inkonsistensi yang dipisahkan dari aturan.
- [corpus.md](corpus.md) menjelaskan dokumen uji, contoh nyata, dan cara
  menghasilkan ulang snapshot.
