# Contoh AutoOffice

Tiga contoh single-file di direktori ini memakai format `undip-msi`. Setiap
contoh berdiri sendiri: front matter, naskah, `references.bib`, dan `terms.txt`
berada dalam satu direktori; aset gambar, bila ada, berada di `gambar/`.

## Deck

Contoh deck v2 ada di [`demo-deck`](demo-deck/README.md). Folder itu memuat
satu `deck.yaml`, aset, figure, dan `copy.yaml`; tidak ada deck contoh kedua.

## Matriks fitur

| Fitur | `assignment-single` | `thesis-single` | `proposal-single` |
| --- | --- | --- | --- |
| Struktur (warisan) | `assignment` | `thesis` | `proposal` |
| Format | `undip-msi` | `undip-msi` | `undip-msi` |
| Bab body | 3 | 5 | 4 |
| Front matter dari dokumen | - | lembar pengesahan, pernyataan, kata pengantar, abstrak ID/EN | halaman persetujuan |
| Tabel | 1 | 2 | 1 |
| Gambar biasa | - | - | - |
| Diagram PlantUML | 1 | 2 | - |
| Persamaan display | - | 1 | - |
| Blok kode | 1 | 1 | - |
| Sitasi BibTeX | 2 kunci | 5 kunci | 5 kunci |
| Daftar isi | tidak | ya | ya |
| Daftar gambar/tabel | tidak | ya | tidak |
| Lampiran | - | 1 | - |

Baris `Struktur (warisan)` adalah kunci `structure` lama yang masih diterima
sebagai metadata kompatibilitas; nilainya tidak menentukan urutan atau
penomoran bab.

Daftar isi diaktifkan oleh kunci `toc` di front matter `document.md` dan
diposisikan oleh marker `<!-- daftar-isi -->`; `assignment-single` menulis
`toc: false`, sedangkan contoh lain memakai nilai bawaan aktif. Jangan menulis
`daftar_gambar` atau `daftar_tabel` di contoh.

## Check

Jalankan pemeriksaan konfigurasi tanpa membangun DOCX:

```bash
uv run --project <repo> autooffice check examples/assignment-single/document.md
uv run --project <repo> autooffice check examples/thesis-single/document.md
uv run --project <repo> autooffice check examples/proposal-single/document.md
```

`check` memvalidasi front matter, caption tabel, alt text gambar, dan urutan
Heading 1 di body. Perintah ini tidak memanggil Pandoc atau Word.

## Build

Build DOCX:

```bash
uv run --project <repo> autooffice build examples/thesis-single/document.md --target docx
```

DOCX memakai field native yang tidak diisi otomatis. Buka DOCX di Word, tekan
Ctrl+A lalu F9, sebelum review atau ekspor PDF. PDF diekspor manual dari Word;
lihat [docs/user/pdf-export.md](../docs/user/pdf-export.md). Tidak ada target
`pdf` atau `all`.

## Artefak

Untuk dokumen di `examples/<name>/document.md`, output ditulis ke
`examples/<name>/out/`:

```text
examples/thesis-single/
|-- document.md
|-- references.bib
|-- terms.txt
|-- out/
|   |-- Tugas.docx
|   |-- build.json
|   `-- Tugas.pandoc.docx   # hanya dengan --keep
```

`out/` di-ignore Git. Nama berkas mengikuti `report_name` yang wajib ditulis
eksplisit di front matter; tidak ada nama default. Intermediate
`Tugas.pandoc.docx` dan workspace `Tugas.build/` hanya disimpan dengan `--keep`.
PDF tidak ditulis oleh build. Tidak ada output di `build/` atau `review/`.

## Catatan

- `assignment-single` adalah contoh ringkas tiga bab dengan satu tabel, satu
  diagram PlantUML, dan satu blok kode bash.
- `thesis-single` adalah contoh terlengkap: front matter tesis, lima bab, dua
  tabel, dua diagram PlantUML, persamaan, blok kode, sitasi, dan lampiran.
- `proposal-single` adalah contoh empat bab dengan daftar isi dan satu tabel.

Rincian format ada di
[docs/user/document-format.md](../docs/user/document-format.md). Rincian
perintah ada di [docs/user/quickstart.md](../docs/user/quickstart.md).
