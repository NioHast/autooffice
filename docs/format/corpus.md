# Korpus Dokumen Uji

Korpus ini menyimpan dokumen Markdown kecil, contoh nyata, dan snapshot DOCX
untuk membandingkan hasil pipeline. Snapshot dibaca dari DOCX final, bukan dari
state renderer atau dari maksud build.

## Daftar Isi

- [Lokasi dan perintah](#lokasi-dan-perintah)
- [Dokumen uji](#dokumen-uji)
- [Contoh nyata](#contoh-nyata)
- [Isi snapshot](#isi-snapshot)
- [Kegagalan yang diharapkan](#kegagalan-yang-diharapkan)
- [Batasan](#batasan)
- [Menambah dokumen](#menambah-dokumen)

## Lokasi dan perintah

| Path | Isi |
| --- | --- |
| `tools/parity/corpus/docs/` | Delapan dokumen uji dan aset gambar. |
| `tools/parity/corpus/errors/` | Fixture negatif di luar delapan dokumen uji. |
| `tools/parity/corpus/real.json` | Daftar tiga contoh nyata beserta path `document.md`. |
| `tools/parity/corpus/snapshot.py` | Pembangun snapshot DOCX. |
| `tools/parity/corpus/snapshots/` | Snapshot JSON hasil build. |

Snapshot dibangun dengan pipeline DOCX yang sedang berjalan. Perintahnya:

```bash
export AUTOOFFICE_PLANTUML="C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/plantuml.jar"
export AUTOOFFICE_JAVA="C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/jre/bin/java.exe"
uv run python tools/parity/corpus/snapshot.py
uv run python tools/parity/corpus/snapshot.py --check
```

`--check` membangun ulang seluruh snapshot di direktori sementara, lalu
membandingkan hasilnya dengan berkas di `snapshots/`. Tidak ada penulisan ke
repo pada mode itu.

## Dokumen uji

Setiap dokumen menguji satu aturan. Tujuh dokumen menghasilkan DOCX. Dokumen
nomor 4 menguji kegagalan validasi struktur dan tidak menghasilkan DOCX.

| Berkas | Aturan | Hasil snapshot |
| --- | --- | --- |
| `01-tabel-header-only.md` | Tabel dengan baris header saja dan caption bawah. | Satu tabel, caption `Tabel 1.1 Data header-only`. |
| `02-caption-prefix.md` | Caption ditulis sebagai judul saja tanpa label dan nomor. | Caption `Tabel 1.1 Data responden` dan `Gambar 1.1 Kotak`; prefix ditulis filter. |
| `03-dua-tabel-caption-atas.md` | Dua tabel berurutan dengan caption atas. | Dua tabel, caption `Tabel 2.1 Data pertama` dan `Tabel 2.2 Data kedua`. |
| `04-tanpa-heading-1.md` | Dokumen tanpa Heading 1. | Build berhenti dengan `CFG-BODY-ORDER`; tidak ada DOCX dan hash DOCX bernilai `null`. |
| `05-footnote-istilah-asing.md` | Footnote berisi istilah asing. | Dua footnote gaya `FootnoteText`; istilah `machine learning` dan `transfer learning` tetap utuh. |
| `06-persamaan-nomor-bab.md` | Persamaan tampil dan nomor per bab. | Dua persamaan tampil dengan nomor `(1.1)` dan `(2.1)`. |
| `07-lampiran.md` | Lampiran pada struktur tesis. | Tujuh section; heading `Lampiran 1 Data Dictionary` dan `Lampiran 2 Kuesioner`; tabel lampiran menjadi `Tabel 5.1`. |
| `08-campuran.md` | Tabel, gambar, dan blok kode dalam satu dokumen. | Dua tabel (satu tabel data dan satu tabel blok kode), satu gambar, caption `Tabel 2.1` dan `Gambar 2.1`. |

Dokumen `02-caption-prefix.md` kini memakai caption judul-saja. Prefix label
dan nomor di caption sumber ditolak dengan `CAPTION-TEXT-PREFIX` dan diuji
terpisah di `errors/caption-prefix.md`. Label Inggris `Table` tetap diuji di
`errors/table-prefix-english.md`.

## Contoh nyata

[`real.json`](../../tools/parity/corpus/real.json) berisi daftar contoh yang
sudah ada di repo. Setiap entri memuat `id` dan path `document.md` relatif
terhadap akar repo:

```json
[
  {"id": "thesis-single", "document": "examples/thesis-single/document.md"},
  {"id": "proposal-single", "document": "examples/proposal-single/document.md"},
  {"id": "assignment-single", "document": "examples/assignment-single/document.md"}
]
```

Snapshot contoh memakai nama `example-<id>.json`. Build contoh memakai salinan
direktori di tempat sementara, sehingga `.laporan/` tidak ditulis ke repo.

## Isi snapshot

Setiap snapshot memakai `schema_version: 1` dan memuat:

| Kunci | Isi |
| --- | --- |
| `document` | Path dokumen sumber relatif terhadap akar repo. |
| `source_sha256` | SHA-256 berkas Markdown. |
| `build` | `{"status": "ok"}` atau status error beserta `exit_code`, `error_code`, dan pesan yang sudah dibersihkan dari path sementara. |
| `docx_sha256` | SHA-256 DOCX hasil build, atau `null` bila build gagal. |
| `docx_file` | Nama berkas DOCX, atau `null` bila build gagal. |
| `paragraph_count` | Jumlah paragraf pada body, termasuk paragraf di dalam tabel. |
| `table_count` | Jumlah elemen `w:tbl` pada body, termasuk tabel satu sel untuk blok kode. |
| `caption_count` | Jumlah paragraf bergaya `TableCaption` atau `ImageCaption`. |
| `captions` | Teks caption sesuai urutan dokumen. |
| `paragraphs` | Daftar paragraf body. |
| `sections` | Daftar `w:sectPr` sesuai urutan dokumen. |
| `footnotes` | Daftar catatan kaki selain footnote pemisah. |

Paragraf memuat `index`, `style`, `text`, `jc`, `spacing`, `ind`, `fields`, dan
`in_table`. Nilai `text` adalah gabungan `w:t` dan `m:t` sesuai urutan dokumen,
sehingga teks persamaan OMML ikut terbaca. `w:br` dan `w:cr` menjadi newline,
sedangkan tab pada run menjadi karakter tab. Instruksi field tidak masuk ke
`text`. Nilai `spacing` dan `ind` adalah atribut OOXML apa adanya, atau `null`
bila elemen tidak ada. Nilai `fields` adalah instruksi field dari `w:instrText`
dan `w:fldSimple`, dengan spasi dirapatkan.

Section memuat `index`, `pgSz`, `pgMar`, `pgNumType`, `titlePg`, dan
`footer_references`. Referensi footer memuat `type`, `id`, dan `target` part
yang sudah diselesaikan dari relationship `document.xml`.

Footnotes memuat `id`, `style`, dan `text`. Footnote dengan id `0` dan `-1`
dilewati karena merupakan footnote pemisah.

Contoh potongan snapshot:

```json
{
  "schema_version": 1,
  "document": "tools/parity/corpus/docs/01-tabel-header-only.md",
  "source_sha256": "...",
  "build": {"status": "ok"},
  "docx_sha256": "...",
  "docx_file": "01-tabel-header-only.docx",
  "paragraph_count": 19,
  "table_count": 1,
  "caption_count": 1,
  "captions": ["Tabel 1.1 Data header-only"]
}
```

Snapshot error tetap memakai bentuk yang sama. Kunci yang bergantung pada DOCX
bernilai `null` atau daftar kosong, misalnya:

```json
{
  "schema_version": 1,
  "build": {
    "status": "error",
    "exit_code": 1,
    "error_code": "CFG-BODY-ORDER",
    "message": "[ERROR] <stage>/04-tanpa-heading-1.md: kunci 'body': body belum memuat bab: ..."
  },
  "docx_sha256": null,
  "paragraphs": [],
  "sections": []
}
```

## Kegagalan yang diharapkan

| Berkas | Kode | Alasan |
| --- | --- | --- |
| `tools/parity/corpus/docs/04-tanpa-heading-1.md` | `CFG-BODY-ORDER` | Dokumen tidak memiliki Heading 1, sehingga urutan `body` pada struktur tidak terpenuhi. |
| `errors/caption-prefix.md` | `CAPTION-TEXT-PREFIX` | Caption sumber sudah memuat label dan nomor; judul wajib ditulis tanpa prefix. |
| `errors/table-prefix-english.md` | `CAPTION-TEXT-PREFIX` | Caption body memakai label dan nomor Inggris `Table 1.1`; judul wajib ditulis tanpa prefix. |

Ketiga kegagalan dicatat di `snapshot.py` pada `EXPECTED_FAILURES`. Fixture
`errors/caption-prefix.md` dibangun dengan pipeline DOCX agar error filter
`CAPTION-TEXT-PREFIX` teruji; snapshot-nya tidak memiliki `docx_sha256`.
Build yang tiba-tiba berhasil, atau gagal dengan kode lain, membuat skrip
berhenti dengan kode keluar 2.

## Batasan

- Tidak ada jumlah halaman pada snapshot. Penghitungan halaman memerlukan
  Microsoft Word atau COM, dan keduanya tidak dipakai.
- Tidak ada pembacaan header atau footer. Snapshot hanya menyimpan referensi
  footer pada section.
- `table_count` menghitung seluruh `w:tbl`, termasuk tabel blok kode. Untuk
  membandingkan tabel data saja, saring paragraf dengan `in_table: true` dan
  periksa gaya sel.
- Hash DOCX terikat pada versi Pandoc, `reference.docx`, konfigurasi format, dan
  aset gambar. Regenerasi snapshot harus memakai environment build yang sama.
- Snapshot tidak menyimpan run, font, border, atau lebar kolom. Informasi itu
  dibandingkan oleh harness parity DOCX, bukan oleh snapshot korpus.

## Menambah dokumen

1. Tambahkan `document.md` kecil di `docs/` dengan `report_name` yang unik.
2. Tambahkan aset di `docs/` bila diperlukan dan gunakan path relatif.
3. Daftarkan kegagalan yang diharapkan di `EXPECTED_FAILURES` bila dokumen
   memang menguji error.
4. Jalankan `uv run python tools/parity/corpus/snapshot.py`.
5. Periksa diff snapshot, lalu jalankan mode `--check`.
6. Perbarui tabel pada halaman ini dan
   [`README.md`](README.md) bila jumlah atau aturan dokumen berubah.
