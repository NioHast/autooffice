# Caption dan Tabel

Halaman ini menjelaskan caption tabel/gambar dan perlakuan tabel. Kontrak ada
di [contracts/docx.md](../../contracts/docx.md).

- Tabel biasa diberi caption `Tabel bab.n` di atas tabel.
- Gambar diberi caption `Gambar bab.n` di bawah gambar.
- Alt text gambar menjadi sumber caption.
- Lebar gambar dibatasi 14 cm.
- Blok kode menjadi tabel 1x1 dengan border penuh.
- Caption wajib ada; tabel tanpa caption menggagalkan stage.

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

## Referensi resmi

Label registry yang dipakai halaman ini: `WordprocessingML API reference`.
URL resminya ada di [registry referensi](../references.md).

## Halaman terkait

- [fields.md](fields.md) untuk field `SEQ` dan `TOC \c`.
- [numbering.md](numbering.md) untuk nomor bab.
- [layout.md](layout.md) untuk normalisasi paragraf.
- [../pipeline/stages.md](../pipeline/stages.md) untuk stage `captions`,
  `code`, dan `lists`.
