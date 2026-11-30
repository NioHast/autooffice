# Kode Error

AutoOffice memakai kode error stabil untuk setiap kategori kegagalan. Registry
gabungan dibaca dari `autooffice.errors.iter_error_codes()`, yang menggabungkan
registry semua domain. Tabel di bawah dihasilkan oleh
`tools/quality/gen_docs.py`; jangan mengedit isi blok generated dengan tangan.
Ubah registry di sumber lalu jalankan:

```bash
uv run python tools/quality/gen_docs.py
```

## Domain dan arti kode

Setiap kode adalah pengenal stabil untuk satu kategori kegagalan. Kode yang
sama selalu merujuk kategori yang sama, sedangkan teks pesan dapat berubah;
pemanggil tidak boleh mencocokkan teks pesan. Awalan kode menunjukkan domain
pemilik registry:

- `cli`: kegagalan permukaan CLI, misalnya argumen, input, target, atau
  output. Kode yang terdaftar di registry memakai awalan `CLI-`, tetapi
  `CliError` memakai default `CLI` (tanpa tanda hubung) bila pemanggil tidak
  memberi kode; `CLI` tidak tercantum di tabel karena bukan kode registry.
  Sumber: [`src/autooffice/cli/errors.py`](../../src/autooffice/cli/errors.py).
- `deck`: kegagalan authoring, pemeriksaan, dan build deck. Semua kode
  berawalan `DECK-`. Sumber:
  [`src/autooffice/deck/errors.py`](../../src/autooffice/deck/errors.py).
- `docx`: kegagalan engine DOCX. Kode memakai awalan subsistem seperti
  `CONFIG-`, `PACKAGE-`, `PIPELINE-`, dan `TOC-`; `DOCX-ASSET` adalah kode
  umum untuk aset DOCX. Sumber:
  [`src/autooffice/docx/errors.py`](../../src/autooffice/docx/errors.py).

Registry gabungan ada di
[`src/autooffice/errors.py`](../../src/autooffice/errors.py). Setiap entri tabel
memetakan satu kode ke arti singkatnya. Format pesan mengikuti kelas error:

- `CliError`: `path: message (CODE)`. `path` opsional; bila tidak ada, pesannya
  menjadi `message (CODE)`. `CODE` default `CLI`.
- `DeckError`: `[CODE] path: message`. `path` selalu diisi.
- `DocxNextError`, termasuk `ConfigError`, `FilterError`, dan `PipelineError`:
  `CODE: message`.

## Tabel kode error

<!-- generated: error-codes -->
| Kode | Keterangan |
| --- | --- |
| `BIBLIOGRAPHY-TITLE` | Judul daftar pustaka wajib diisi saat dokumen memuat sitasi. |
| `CAPTION-CONFIG` | Konfigurasi caption tidak lengkap atau label wajibnya belum diisi. |
| `CAPTION-NODE` | Node caption, tabel, atau gambar tidak memiliki struktur yang diwajibkan. |
| `CAPTION-NUMBER` | Caption muncul sebelum Heading 1 sehingga nomornya tidak dapat ditentukan. |
| `CAPTION-TEXT-PREFIX` | Teks caption tidak memakai prefix label yang sesuai. |
| `CFG-BODY-ORDER` | Urutan heading body tidak valid karena Heading 2/3 mendahului Heading 1. |
| `CLI-ARGS` | Argumen CLI tidak valid. |
| `CLI-COMMAND` | Perintah CLI tidak dikenal. |
| `CLI-DOCX` | Build DOCX melalui CLI gagal. |
| `CLI-ERROR` | Kegagalan CLI yang tidak memiliki kode domain khusus. |
| `CLI-GOOGLE` | Kredensial atau akses Google melalui CLI gagal. |
| `CLI-INPUT-MISSING` | Berkas input CLI tidak ditemukan. |
| `CLI-INPUT-NAME` | Nama berkas input tidak aman atau tidak valid. |
| `CLI-INPUT-TYPE` | Jenis input tidak dapat ditentukan atau tidak didukung. |
| `CLI-IO` | Operasi berkas atau IO melalui CLI gagal. |
| `CLI-OUT-CREATE` | Direktori output gagal dibuat. |
| `CLI-OUT-NOT-DIR` | Path output ada tetapi bukan direktori. |
| `CLI-OUTPUT` | Penulisan output melalui CLI gagal. |
| `CLI-REPORT-NAME` | report_name tidak aman atau tidak valid. |
| `CLI-STATE-PATH` | Path state .autooffice tidak aman atau keluar dari direktori deck. |
| `CLI-SYNC-MODE` | Mode sinkronisasi tidak dikenal atau tidak didukung. |
| `CLI-SYNC-TARGET` | Mode sinkronisasi tidak cocok dengan target yang dipilih. |
| `CLI-TARGET-EMPTY` | Nilai target kosong. |
| `CLI-TARGET-INVALID` | Target tidak dikenal atau tidak cocok dengan jenis input. |
| `CLI-TARGET-MISSING` | Target wajib dipilih atau tidak dapat ditentukan dari input. |
| `CLI-THEME` | Nama theme tidak dikenal. |
| `CLI-THEME-TARGET` | Theme hanya berlaku untuk target deck. |
| `CONFIG-REFERENCE` | Berkas reference.docx untuk format yang dipilih tidak ditemukan. |
| `CONFIG-TYPE` | Nilai front matter atau konfigurasi memiliki tipe yang tidak diharapkan. |
| `CONFIG-UNKNOWN-KEY` | Front matter atau konfigurasi memuat kunci yang tidak dikenal. |
| `CONFIG-YAML` | Front matter YAML tidak dapat diparse. |
| `DECK-COPY-UNSUPPORTED-RULE` | Aturan copy pada konfigurasi deck tidak didukung. |
| `DECK-FIT` | Konten slide tidak muat pada area layout yang dipilih. |
| `DECK-FLAT` | Desain deck terlalu monoton secara struktural. |
| `DECK-INPUT` | Input, aset, atau referensi deck tidak ditemukan atau tidak valid. |
| `DECK-OUTPUT` | Output deck gagal ditulis atau tidak lolos verifikasi. |
| `DECK-RENDER` | Render slide atau objek deck gagal. |
| `DECK-SCHEMA` | Struktur atau nilai YAML deck tidak sesuai schema. |
| `DECK-SLIDES` | State atau transisi slide tidak valid. |
| `DECK-TEMPLATE` | Template PPTX tidak ditemukan, tidak valid, atau tidak sesuai kontrak. |
| `DECK-TOOL` | Alat eksternal yang dibutuhkan render deck tidak tersedia atau gagal. |
| `DECK-UNKNOWN-KEY` | YAML deck memuat kunci yang tidak dikenal. |
| `DECK-UNSUPPORTED` | Fitur deck yang diminta belum didukung. |
| `DECK-YAML` | YAML deck tidak dapat diparse atau diserialisasi. |
| `DOCUMENT-FRONT-MATTER` | Front matter dokumen tidak ditutup dengan '---' atau '...'. |
| `DOCUMENT-INPUT` | Berkas dokumen tidak ditemukan, bukan UTF-8, atau tidak dapat dibaca. |
| `DOCX-ASSET` | Gambar yang dirujuk tidak valid atau fence diagram tidak didukung. |
| `EQUATION-CHAPTER` | Nomor bab untuk persamaan tidak dapat ditentukan. |
| `EQUATION-NODE` | Node Math tidak memiliki struktur atau tipe tampilan yang valid. |
| `EQUATION-TAB` | Persamaan tidak memiliki tab perataan yang diwajibkan. |
| `FILTER-INPUT` | Input filter Pandoc tidak valid atau tidak dapat dibaca. |
| `FILTER-NODE` | Node dokumen dari Pandoc tidak sesuai kontrak filter. |
| `FILTER-OUTPUT` | Filter gagal menulis output atau output tidak valid. |
| `LIST-CATEGORY` | Kategori daftar tidak dikenal. |
| `LIST-TITLE` | Judul daftar wajib diisi untuk kategori daftar yang aktif. |
| `MANIFEST-HASH-MISMATCH` | Hash manifest tidak cocok dengan berkas output. |
| `MANIFEST-INPUT` | Berkas input manifest tidak ditemukan atau tidak dapat dibaca. |
| `MANIFEST-SCHEMA` | Struktur atau nilai manifest tidak sesuai schema. |
| `MANIFEST-WRITE` | Manifest gagal ditulis atau dipindahkan ke lokasi final. |
| `PACKAGE` | Kesalahan umum lapisan package DOCX tanpa kode khusus. |
| `PACKAGE-ABSOLUTE-PATH` | Paket DOCX memuat path absolut yang tidak diizinkan. |
| `PACKAGE-FIELD` | Struktur field DOCX tidak lengkap atau instruksinya kosong. |
| `PACKAGE-FOOTER` | Part atau relationship footer tidak dapat dipakai. |
| `PACKAGE-FOOTNOTE` | Part footnote tidak ada atau referensinya menggantung. |
| `PACKAGE-NUMBERING` | Definisi numbering heading tidak lengkap atau gagal dipasang. |
| `PACKAGE-OPEN` | Berkas DOCX bukan ZIP valid atau part wajibnya tidak dapat dibaca. |
| `PACKAGE-SAVE` | Paket DOCX gagal ditulis secara atomik atau gagal diverifikasi. |
| `PACKAGE-SECTPR` | Struktur w:sectPr tidak lengkap atau peran section tidak dikenal. |
| `PACKAGE-VERIFY` | Verifikasi paket DOCX menemukan pelanggaran. |
| `PIPELINE-ASSET` | Aset pipeline tidak ditemukan, di luar direktori, atau tidak dapat dibaca. |
| `PIPELINE-COMMIT` | Commit output DOCX atau manifest gagal dan rollback diperlukan. |
| `PIPELINE-METADATA` | Metadata dokumen gagal dibaca atau diterapkan. |
| `PIPELINE-OUTPUT` | Output DOCX tidak terbentuk di lokasi sementara. |
| `PIPELINE-PANDOC` | Pandoc tidak dapat dijalankan atau gagal menyelesaikan konversi. |
| `PIPELINE-REFERENCE` | reference.docx tidak dapat dibaca atau kehilangan properti section. |
| `PIPELINE-ROLES` | Rencana peran section tidak sesuai dengan jumlah section DOCX. |
| `REF-BUILD` | Build reference.docx gagal. |
| `REF-DRIFT` | Reference.docx menyimpang dari baseline yang diharapkan. |
| `REF-INPUT` | Berkas input reference.docx tidak ditemukan atau tidak dapat dibaca. |
| `REF-VERIFY` | Verifikasi reference.docx gagal. |
| `TERMS-DUPLICATE` | Glosarium memuat istilah duplikat. |
| `TERMS-GLOSSARY` | Glosarium tidak ditemukan, bukan UTF-8, atau memuat entri kosong. |
| `TOC-FIELD` | Field TOC tidak valid atau muncul lebih dari sekali. |
| `TOC-MARKER-MISSING` | Marker daftar isi yang diwajibkan tidak ditemukan. |
| `TOC-MARKER-UNEXPECTED` | Marker daftar isi muncul di posisi yang tidak diharapkan. |
| `TOC-TITLE` | Judul daftar isi wajib diisi dan tidak boleh kosong. |
| `VAL-CAPTION` | Caption tabel atau alt text gambar tidak valid. |
<!-- /generated -->
