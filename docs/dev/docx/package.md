# Model Package

Halaman ini menjelaskan `DocumentPackage`, part, relationship, dan aturan
global yang berlaku untuk semua modul DOCX. Kontrak lengkap ada di
[contracts/docx.md](../../contracts/docx.md).

## Model package

`DocumentPackage` memiliki:

- daftar part dengan byte asli dan `ZipInfo`;
- XML yang sudah diparse untuk part yang dimutasi;
- relationship per part;
- operasi `load`, `save`, `xml`, `set_xml`, `has_part`, dan `relationships`.

## Aturan global

1. **Satu load dan satu save.** Pipeline memanggil `load` setelah Pandoc dan
   `save` sekali di akhir pipeline. Stage tidak boleh memanggil keduanya untuk
   package target. Model lengkap ada di
   [../pipeline/overview.md](../pipeline/overview.md#satu-load-dan-satu-save).
2. **Part non-target byte-identik.** Hanya part yang dideklarasikan stage yang
   boleh berubah. Part lain dipertahankan apa adanya, termasuk metadata ZIP.
   Pengecualiannya `docProps/custom.xml`, yang disanitasi saat save agar tidak
   memuat path absolut; lihat [../docx-engine.md](../docx-engine.md).
3. **Deteksi perubahan pada pohon yang sama memakai `tree_digest`.** Stage yang
   memutasi pohon XML yang sama membandingkan SHA-256 serialisasi langsung
   sebelum dan sesudah, tanpa `deepcopy` atau C14N. Ini digest serialisasi,
   bukan digest semantik: perbedaan serialisasi boleh menghasilkan false
   positive, tetapi perubahan nyata tidak boleh lolos (false negative).
4. **Idempotensi byte dan antar-pohon memakai c14n.** Dua hasil build atau dua
   pohon terpisah dianggap sama bila canonical XML dan SHA-256-nya sama
   (`sha256_c14n`).
5. **Save atomic.** Output ditulis ke file sementara di direktori tujuan, lalu
   `os.replace`.
6. **Tidak ada intermediate DOCX di direktori output.** DOCX antara hanya ada
   di workspace dan dihapus kecuali `--keep-intermediate`.

## Part yang lazim berubah

| Part | Stage | Isi |
| --- | --- | --- |
| `word/document.xml` | sebagian besar stage | Isi, paragraf, tabel, field, bookmark. |
| `word/styles.xml` | `style_reference`, `terms`, `toc` | Definisi style. |
| `word/footnotes.xml` | `terms` | Catatan kaki, teks istilah, dan run `IstilahAsing`. |
| `word/numbering.xml` | `numbering` | Definisi daftar. |
| `word/header*.xml`, `word/footer*.xml` | `page_numbers` | Field nomor halaman. |
| `word/_rels/document.xml.rels` | `page_numbers` | Relationship header/footer. |
| `[Content_Types].xml` | `page_numbers` | Content type part baru. |

Part di luar tabel ini tidak boleh diubah oleh stage DOCX; part target setiap
stage tercantum pada kolom `mutates` kontrak stage. Matriks lengkap ada di
[contracts/docx.md](../../contracts/docx.md).

## Idempotensi package

Stage yang memutasi DOCX harus idempoten. Dua run dengan input sama
menghasilkan:

- hash c14n `document.xml` yang sama;
- byte part non-target yang sama;
- output akhir yang sama.

Deteksi perubahan internal satu stage tidak memakai c14n. Untuk pohon XML yang
sama sebelum dan sesudah mutasi, stage memakai `tree_digest`, yaitu SHA-256
serialisasi langsung. Biayanya jauh lebih rendah karena tidak ada `deepcopy` dan
C14N, dengan konsekuensi digest sensitif terhadap perbedaan serialisasi. C14N
tetap menjadi ukuran idempotensi dua run atau dua pohon terpisah, karena
perbandingan itu harus tahan terhadap perbedaan namespace prefix dan urutan
atribut.

Tidak ada pass Word atau PDF setelah save. Package ditulis sekali dan menjadi
output final DOCX. Field native yang belum terisi tidak mengubah byte package
selain nilai cache yang ditulis pipeline.
Definisi pipeline ada di
[../pipeline/overview.md](../pipeline/overview.md#idempotensi).

## Referensi resmi

Label registry yang dipakai halaman ini: `OOXML ECMA-376`, `Open XML SDK`.
URL resminya ada di [registry referensi](../references.md).

## Halaman terkait

- [overview.md](overview.md) untuk peta modul.
- [../pipeline/artifacts.md](../pipeline/artifacts.md) untuk workspace.
- [fields.md](fields.md) dan [bookmarks.md](bookmarks.md) untuk part yang
  sering dimutasi.
