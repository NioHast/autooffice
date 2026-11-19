# Baseline keluaran contoh

Halaman ini mencatat baseline byte dan jumlah halaman DOCX untuk tiga contoh.
Baseline dipakai sebagai pembanding saat mengubah engine, filter, `reference.docx`,
atau isi contoh; angka di sini bukan jaminan kualitas visual.

## Apa yang diukur

Tiga dokumen di `examples/*-single/document.md` dibangun dengan target DOCX:

```bash
uv run autooffice build examples/thesis-single/document.md --target docx
uv run autooffice build examples/proposal-single/document.md --target docx
uv run autooffice build examples/assignment-single/document.md --target docx
```

Yang dicatat adalah SHA-256 berkas DOCX hasil build dan jumlah halaman hasil
baca Word. Build memakai `reference.docx` dan filter dari commit yang sama.

## Baseline

| Contoh | sha256 | Halaman |
| --- | --- | ---: |
| thesis-single | `4d88e5027c1190c48e17530f8faed6d0a18485d4a6ee0965a332d31864347bfb` | 21 |
| proposal-single | `5bec063792831118eb3800b69e8f4bff9ab6febb5105428659dcbcda0e126ead` | 9 |
| assignment-single | `fb39ae0934fc289854e526a995db88d47dc5aa5457e1939bcb334d65d3eff1e1` | 8 |

Baseline ini dikonfirmasi ulang pada `main` `f5de8aa` setelah empat perbaikan pipeline (citeproc, tulis-sekali, comparator, helper intermediate): hash dan halaman identik.

## Kondisi pengukuran

- Commit `ff40043` (`main`).
- Pandoc 3.13.
- Java 21 (Temurin).
- PlantUML jar lokal; build tidak memakai server atau unduhan saat berjalan.
- `SOURCE_DATE_EPOCH` dipin oleh pipeline; timestamp DOCX tidak mengikuti jam
  mesin.

## Cara memverifikasi

```text
build 2× ke dua direktori berbeda → cmp byte-identik
sha256 sama dengan tabel
build.json → output.sha256 == hash file
uv run python tools/parity/corpus/snapshot.py --check  → exit 0
halaman diukur Word COM read-only, tanpa update field (tanpa F9)
```

`snapshot.py --check` membangun ulang snapshot di direktori sementara dan tidak
menulis berkas. Jumlah halaman tidak termasuk snapshot; angka halaman berasal
dari pengukuran Word tersebut.

## Aturan perubahan baseline

Hash atau halaman yang berubah wajib disertai alasan yang bisa ditunjuk:
perubahan isi contoh, `reference.docx`, filter, atau metadata. Perubahan tanpa
penjelasan diperlakukan sebagai regresi, bukan baseline baru.

## Yang tidak dicakup

- Pemeriksaan visual penuh (tata letak, pagination, dan kualitas tipografi).
- Versi Word lain.
- Printer lain.
- Isi field TOC setelah F9; baseline halaman diukur tanpa update field.
