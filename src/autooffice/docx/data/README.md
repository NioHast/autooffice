# Data paket DOCX (`src/autooffice/docx/data`)

## Tujuan

Folder ini menyimpan data deklaratif yang dibaca saat runtime: format tampilan,
struktur dokumen, template front matter, dan glosarium. Nilainya bukan kode:
tidak ada cabang logika, import, atau perhitungan di sini. Perubahan data
mengubah output build, jadi perlakukan seperti kontrak.

## Ownership

- [Kontrak format dan struktur](../../../../docs/dev/formats.md) adalah sumber
  kebenaran skema `format.yaml`, `structure.yaml`, dan front matter. README ini
  tidak mendefinisikan key baru.
- ID format dan struktur adalah nama direktori. Menambah format atau struktur
  berarti menambah direktori yang sesuai, data valid, dan pembaruan kontrak
  serta tes.
- Nilai format dimiliki pemilik format; nilai urutan dan struktur dimiliki
  pemilik struktur; keputusan istilah dimiliki peninjau glosarium. Jangan
  menambah file ad hoc di folder ini.
- Sumber kebenaran nilai: `formats/<id>/format.yaml`,
  `formats/<id>/terms.yaml`, `structures/<id>/structure.yaml`,
  `glossary/istilah.tsv`, dan aset di direktori yang sama.

## Struktur YAML

- `formats/<id>/format.yaml` mengatur nilai visual: `page`, `font`,
  `headings`, `captions`, `figures`, `tables`, `code`,
  `bibliography_style`, `citation`, dan `assets`. Semua dimensi memakai
  satuan yang didukung kontrak; warna memakai heksadesimal `RRGGBB`.
- `formats/<id>/terms.yaml` opsional memuat daftar istilah asing yang
  dimiringkan otomatis. Bila berkas ini ada, stage `terms` aktif default tanpa
  `--terms`; flag itu tetap diperlukan untuk gate glosarium penuh.
- `structures/<id>/structure.yaml` mengatur urutan dan pilihan: `body`,
  `back_matter`, `toc`, `numbering`, dan `lists`.
- Aset format berada di direktori format: `citation.csl`, `logo.jpg`, dan
  `reference.docx`. Path aset relatif terhadap direktori format, sedangkan
  path bibliografi mengikuti kontrak (default format dapat ditimpa
  `document.md`). Semua path tidak boleh keluar dari direktori basisnya.

## Istilah format default

`formats/<id>/terms.yaml` memakai skema minimal:

```yaml
terms:
  - survival analysis
  - machine learning
```

Semua entri selalu italic dan tidak punya kolom keputusan. Bila berkas ada,
stage `terms` aktif default dan menerapkan istilah ke paragraf body tanpa
menulis review atau memverifikasi glosarium. `--terms` mengaktifkan alur
glosarium lengkap dan menggabungkan istilah format dengan glosarium paket
serta `istilah.tsv` pengguna.

## Format glosarium

`glossary/istilah.tsv` adalah TSV UTF-8 dengan header wajib:

```tsv
term	italic
machine learning	yes
data	no
```

- Header harus persis `term<TAB>italic`; setiap baris data tepat dua kolom.
- Nilai `italic` hanya `yes` atau `no`.
- Baris kosong dan baris berawalan `#` diabaikan.
- Istilah duplikat (casefold) ditolak; pencocokan kata utuh dan
  case-insensitive.
- Glosarium pengguna di samping `document.md` bernama `istilah.tsv` dan
  menimpa entri paket dengan kunci yang sama.

## Larangan

- Jangan menaruh kode Python, logika kondisional, atau template executable di
  folder ini. Data hanya berisi nilai deklaratif.
- Jangan menambah key yang tidak dikenal kontrak; key mati adalah error.
- Jangan menulis output build, manifest, laporan, atau file sementara ke sini.
- Jangan menaruh kredensial, data pribadi, atau naskah pengguna di data paket.
- Jangan mengubah `reference.docx` atau `logo.jpg` tanpa memperbarui format
  dan tes terkait.

## Tautan

- [Kontrak format dan struktur](../../../../docs/dev/formats.md)
- [Format dan struktur](../../../../docs/dev/formats.md)
- [Peta repo](../../../../docs/dev/repo-map.md)
- [Rencana refactor](../../../../docs/dev/archive/refactor-plan.md)
- [README utama](../../../../README.md)
