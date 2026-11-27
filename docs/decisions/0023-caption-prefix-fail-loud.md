# ADR 0023: Prefix Caption Fail-Loud dan Batas Nomor

> **Superseded oleh [ADR 0024](0024-clean-room-docx-engine.md).** Caption di
> `document.md` wajib judul saja; prefix asing menjadi error, dan parser
> prefix dihapus untuk penomoran/penulisan ulang. Pengenal prefix read-only
> dihidupkan kembali oleh
> [ADR 0026](0026-caption-prefix-verifier.md) untuk filter dan verifier.

- Status: superseded by ADR 0024
- Tanggal: 2026-11-17
- Pemilik: DOCX owner
- Rujukan: [kontrak DOCX](../contracts/docx.md),
  [engine DOCX](../dev/docx-engine.md) dan
  [ADR 0015](0015-native-heading-numbering.md)

## Konteks

Caption lama dapat ditulis dengan label dan separator yang berbeda dari
konfigurasi aktif. Stage `captions` harus membaca prefix lama untuk mengganti
nomor tanpa menyisakan label atau nomor ganda. Sebelum keputusan ini, aturan
label, nomor, tanda baca, dan batas token ditulis di tiga regex terpisah.
Akibatnya tanda baca tanpa spasi seperti `Tabel 1.1:Data` tidak dikenali,
label Inggris lolos tanpa error pada beberapa bentuk, dan fallback label-only
hanya mengenal label spec aktif sehingga label default lama tertinggal.

Dokumen juga memiliki front matter, dokumen tanpa Heading 1 body, dan gambar di
dalam sel tabel. Ketiganya membutuhkan batas yang eksplisit agar caption tidak
diwajibkan atau ditulis di luar konteksnya.

## Keputusan

1. **Satu parser prefix.** `parse_caption_prefix` menjadi satu-satunya sumber
   aturan label, nomor, tanda baca, dan batas. Regex pembaca prefix memakai
   builder yang sama.
2. **Tanda baca setelah nomor adalah separator.** Karakter `[.,:;!?)\]]*`
   setelah nomor selalu dikonsumsi; spasi setelahnya dinormalisasi menjadi satu.
   Nomor tidak dianggap prefix bila karakter tepat setelahnya huruf, angka, atau
   underscore, sehingga judul seperti `Gambar 3D` tidak terpotong.
3. **Label Inggris gagal keras.** Label `Table`/`Figure`, termasuk bentuk
   bersufiks huruf atau angka seperti `Table2` dan `Table1.1`, ditolak dengan
   kode error prefix caption bila nomor caption terbaca. Label yang dikonfigurasi
   di spec (mis. `Table2`) menang dan tidak ditolak.
4. **Front matter dikecualikan.** Caption sebelum Heading 1 bab body pertama
   tidak diberi nomor dan tidak divalidasi prefix.
5. **Tanpa Heading 1 body tetap fail-loud.** Bila tidak ada Heading 1 body,
   seluruh dokumen diperlakukan sebagai body; prefix Inggris tetap ditolak.
6. **Gambar di dalam sel tabel tidak diberi caption.** Caption tabel menjadi
   konteks sel; alt text gambar dekoratif di sel tidak diwajibkan.

## Konsekuensi

- Prefix Inggris yang tidak dikonfigurasi menggagalkan build dengan pesan yang
  menyebut prefix dan label yang dikenal. Tidak ada penulisan ulang diam-diam.
- Tabel dan gambar front matter tidak lagi mendapat caption atau validasi
  caption otomatis.
- Caption body tanpa Heading 1 tetap diperiksa prefix-nya.
- Gambar di dalam sel tabel tidak menambah `ImageCaption` dan tidak diwajibkan
  alt text oleh stage `captions` maupun `validate`.

## Alternatif yang ditolak

- **Mempertahankan tiga regex terpisah.** Ditolak karena setiap perbaikan batas
  harus diulang di tiga tempat dan terbukti meninggalkan jalur yang berbeda.
- **Membiarkan prefix Inggris ditulis ulang menjadi label aktif.** Ditolak
  karena menambah prefix baru secara diam-diam dan menyembunyikan input yang
  tidak didukung.
- **Melewati caption body tanpa Heading 1.** Ditolak karena dokumen tanpa
  Heading 1 tetap body dan tidak boleh lolos dari aturan fail-loud.
- **Memberi caption pada gambar di sel tabel.** Ditolak karena caption tabel
  sudah menjadi konteks sel dan logo/tanda tangan tidak memerlukan caption.

## Bukti

- `tests/docx/test_filter_captions.py` mengunci integrasi filter caption,
  dokumen tanpa Heading 1, idempotensi, label bersufiks, dan tiga sumber label
  (default, spec, historis). Tabel kebenaran 11 kasus adalah artefak gate lama
  yang sudah tidak ada (historis).
- `tests/docx/test_validate_stage.py` mengunci gambar di sel tabel yang tidak
  diwajibkan alt text.
- Build tiga contoh dua kali menghasilkan sha256 dan halaman yang sama.
