# Format Panduan

Direktori ini menyimpan bahan acuan format tesis Program Studi Magister Sistem
Informasi UNDIP untuk implementasi DOCX. Isinya bukan kontrak produksi;
kontrak tetap berada di [kontrak DOCX](../contracts/docx.md) dan
[kontrak dokumentasi](../contracts/documentation.md).

## Berkas

| Berkas | Isi | Status |
| --- | --- | --- |
| [panduan-teks.md](panduan-teks.md) | Ekstraksi mentah teks PDF panduan tahun 2022 edisi 9, 33 halaman, tanpa perubahan kata atau ejaan. | sumber |
| [panduan.md](panduan.md) | Ringkasan aturan per topik dengan ID aturan dan rujukan `hal. N`. | turunan |
| [reference-catalog.md](reference-catalog.md) | Katalog isi `reference.docx`: style, numbering, footer, geometri halaman, dan font tema. Dihasilkan `tools/reference/catalog.py`. | turunan |
| [corpus.md](corpus.md) | Korpus dokumen uji, contoh nyata, dan snapshot DOCX. | indeks |

## Hubungan antarberkas

- `panduan-teks.md` adalah sumber. Berkas itu tidak disunting saat ringkasan
  dibuat.
- `panduan.md` memuat ketentuan yang tertulis pada sumber dan catatan
  inkonsistensi yang dipisahkan dari aturan. Setiap baris aturan punya rujukan
  halaman, dan setiap topik mencantumkan hal yang `tidak diatur`.
- Bila `panduan.md` berbeda dengan `panduan-teks.md`, teks asli yang berlaku.
- [corpus.md](corpus.md) menjelaskan dokumen uji, contoh nyata, dan cara
  menghasilkan ulang snapshot.
- [reference-catalog.md](reference-catalog.md) dihasilkan dari `reference.docx`
  oleh `tools/reference/catalog.py`. Jangan disunting manual; jalankan ulang
  katalog setelah `build.py` berubah.
