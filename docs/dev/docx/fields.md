# Field

Halaman ini menjelaskan field WordprocessingML yang ditulis pipeline.
Kontrak ada di [contracts/docx.md](../../contracts/docx.md).

`fields.py` menulis field kompleks lengkap: `begin`, `instrText`, `separate`,
hasil, dan `end`. Pipeline tidak menulis cache nomor halaman palsu. Word atau
aplikasi yang membuka dokumen mengisi hasil field. Atribut `w:dirty="true"`
hanya ditulis bila pemanggil memintanya.

AutoOffice tidak menjalankan Word. Setelah build, field masih berisi hasil
kosong atau cache terakhir. Pengguna membuka DOCX di Word, menekan Ctrl+A lalu
F9, sebelum review atau ekspor PDF. Field bertanda `w:dirty` diperbarui Word
saat dokumen dibuka.

| Field | Dipakai untuk |
| --- | --- |
| `TOC \o "1-3" \h \z \u` | Daftar isi native di dalam `w:sdt`. |
| `TOC \c "Tabel"` | Daftar tabel (caption SEQ). |
| `TOC \c "Gambar"` | Daftar gambar (caption SEQ). |
| `TOC \f "Persamaan"` | Daftar persamaan (field TC). |
| `TOC \f "Lampiran"` | Daftar lampiran (field TC). |
| `SEQ Tabel \* ARABIC \r <indeks>` | Nomor urut caption tabel per bagian. |
| `SEQ Gambar \* ARABIC \r <indeks>` | Nomor urut caption gambar per bagian. |
| `PAGEREF` | Rujukan halaman bila diperlukan. |
| `PAGE` | Nomor halaman di footer. |
| `NUMPAGES` | Jumlah halaman bila diperlukan. |

Field `PAGE` berada di footer: front matter rata kanan, body biasa rata kanan,
dan halaman pertama bab rata tengah. Header body kosong; tidak ada field
header berjalan (running header) dan judul bab tidak disalin ke header.

Daftar tabel/gambar memakai hybrid: prefix bab literal dari caption, lalu field
`SEQ` dengan reset eksplisit `\r <indeks>` yang sama dengan angka tercetak,
sehingga `Fields.Update()` tidak menggeser nomor. `insert_seq` hanya untuk
field non-caption; caption memakai jalur stage `lists`. Detail keputusan ada di
[../decisions/0007-seq-hybrid.md](../decisions/0007-seq-hybrid.md).

## Referensi resmi

Label registry yang dipakai halaman ini: `WordprocessingML API reference`.
URL resminya ada di [registry referensi](../references.md).

## Halaman terkait

- [captions.md](captions.md) untuk caption dan `SEQ`.
- [bookmarks.md](bookmarks.md) untuk bookmark paragraf.
- [sections.md](sections.md) untuk field nomor halaman.
- [../pipeline/stages.md](../pipeline/stages.md) untuk stage `toc`,
  `page_numbers`, dan `lists`.
