# Caption dan Tabel

Halaman ini menjelaskan caption tabel/gambar dan perlakuan tabel. Kontrak ada
di [contracts/docx.md](../../contracts/docx.md).

- Tabel biasa diberi caption `Tabel bab.n` di atas tabel.
- Gambar diberi caption `Gambar bab.n` di bawah gambar.
- Alt text gambar menjadi sumber caption.
- Lebar gambar dibatasi 14 cm.
- Blok kode menjadi tabel 1x1 dengan border penuh.
- Caption wajib ada; tabel tanpa caption menggagalkan stage. Ini termasuk
  tabel header-only (header dan delimiter tanpa baris data); caption
  `: Judul tabel` di bawah tabel header-only diterima dan dikaitkan ke tabel
  itu, bukan ke tabel berikutnya. Satu tabel mengklaim paling banyak satu
  caption (atas dulu, lalu bawah); tabel ber-marker tidak mengklaim caption.
- Baris caption diawali `: ` dan boleh mengandung `|`. Baris `: x | 1` yang
  menempel langsung pada tabel adalah baris data; caption bawah yang mengandung
  `|` harus dipisahkan baris kosong dari tabel. Caption atas berdiri sebagai
  paragraf sebelum tabel.
- Front matter sebelum Heading 1 bab body pertama tidak diberi caption dan
  tidak divalidasi caption. Tanpa Heading 1 body, seluruh dokumen diperlakukan
  sebagai body.
- Gambar di dalam sel tabel tidak diwajibkan alt text; stage `captions` dan
  `validate` sama-sama melewatinya karena caption tabel menjadi konteks sel.

Prefix caption lama dibaca hanya untuk label yang dikenal: label
`captions.*.label` aktif dan label default pipeline `Tabel`/`Gambar`. Tidak ada
daftar label lama yang dipelihara. Prefix berlabel Inggris seperti `Table 1.1`,
`Figure 1.1`, `Table2 1.1`, atau `Table1.1` tidak ditulis ulang; stage gagal
keras dengan `CAPTION-PREFIX-UNKNOWN`, dan pesannya menyebut prefix serta label
yang dikenal. Label spec boleh memuat angka (`Table2`, `Figure2`) dan dikenali
utuh. Label lama yang dikenal tetap dihapus walau nomornya tidak terbaca (mis.
`Gambar 3D` menjadi `Grafik:1.1 3D`); label yang ditolak tidak ikut dihapus.
Tanda baca apa pun setelah nomor dianggap separator dan dikonsumsi, termasuk
saat tidak diikuti spasi (`Tabel 1.1:Data`, `Tabel 1.1.Data`,
`Tabel 1.1]Data`). Spasi setelah tanda baca dinormalisasi menjadi satu spasi.
Nomor tidak dianggap prefix bila langsung diikuti huruf, angka, atau
underscore; batas ini mencegah judul seperti `Gambar 3D` terpotong. Angka tahun
tanpa titik setelah label dikenal, mis. `Tabel 2024`, tetap ambigu dan
diperlakukan sebagai nomor caption; tulis judul yang tidak diawali label dan
angka bila ingin dipertahankan utuh.

Nomor bab pada caption dihitung dari urutan heading bernomor di dokumen
(`heading_numbering.is_unnumbered`), bukan dibaca dari teks heading. Field
`SEQ` ditulis oleh `fields.py` dengan reset eksplisit `\r <indeks>`; `<indeks>`
adalah angka urut yang sama dengan angka yang tercetak, sehingga
`Fields.Update()` di Word tidak menggeser nomor, termasuk di back matter dan
lampiran berurutan. Label caption wajib satu token (diawali huruf, lalu
huruf/angka/underscore) karena `SEQ` dan `TOC \c` memakai label sebagai
identifier. `captions.*.separator` ditulis apa adanya: nilai kosong `""`
berarti tanpa separator (mis. `Tabel1.1`), dan spasi di dalam separator
dipertahankan.
Detail keputusan ada di [../decisions/0007-seq-hybrid.md](../decisions/0007-seq-hybrid.md).
Aturan fail-loud dan batas prefix ada di
[ADR 0023](../../decisions/0023-caption-prefix-fail-loud.md).

## Referensi resmi

Label registry yang dipakai halaman ini: `WordprocessingML API reference`.
URL resminya ada di [registry referensi](../references.md).

## Halaman terkait

- [fields.md](fields.md) untuk field `SEQ` dan `TOC \c`.
- [numbering.md](numbering.md) untuk nomor bab.
- [layout.md](layout.md) untuk normalisasi paragraf.
- [../pipeline/stages.md](../pipeline/stages.md) untuk stage `captions`,
  `code`, dan `lists`.
