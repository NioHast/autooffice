> **Status: DRAF — tidak mengikat.**
> Rencana ini belum boleh dijadikan dasar implementasi (Wave 0 belum boleh mulai)
> sampai lima keputusan di §18 diselesaikan dan ADR terkait diperbarui.

# Rencana Clean Room DOCX

Status: draf, tidak mengikat (menunggu §18). Belum ada kode yang diubah.
Tanggal: 2026-11-18

## Daftar Isi

- [1. Keputusan yang diusulkan](#1-keputusan-yang-diusulkan)
- [2. Lingkup](#2-lingkup)
- [3. Arsitektur target](#3-arsitektur-target)
- [4. Wave 0 — Fondasi (6 lane paralel, tanpa kode produksi)](#4-wave-0--fondasi-6-lane-paralel-tanpa-kode-produksi)
- [5. Wave 1 — Kerangka (5 lane paralel)](#5-wave-1--kerangka-5-lane-paralel)
- [6. Wave 2 — Filter (5 lane paralel)](#6-wave-2--filter-5-lane-paralel)
- [7. Wave 3 — Integrasi (2 lane)](#7-wave-3--integrasi-2-lane)
- [8. Wave 4 — Cutover (3 lane)](#8-wave-4--cutover-3-lane)
- [9. Kebijakan test](#9-kebijakan-test)
- [10. Parity harness](#10-parity-harness)
- [11. Reference builder](#11-reference-builder)
- [12. Manifest](#12-manifest)
- [13. Gate](#13-gate)
- [14. Risiko](#14-risiko)
- [15. Kebijakan dokumentasi dan komentar](#15-kebijakan-dokumentasi-dan-komentar)
- [16. Fitur terms](#16-fitur-terms)
- [17. Pertanyaan terbuka](#17-pertanyaan-terbuka)
- [18. Blocker keputusan (wajib sebelum Wave 0)](#18-blocker-keputusan-wajib-sebelum-wave-0)

## 1. Keputusan yang diusulkan

| # | Keputusan |
| --- | --- |
| 1 | Seluruh fitur DOCX saat ini masuk scope |
| 2 | Adeu, manifest lama, dan paragraph ID tidak dibawa |
| 3 | Implementasi baru di `docx_next/`, rename saat cutover |
| 4 | `docx_next` tidak mengimpor `autooffice.docx.*` |
| 5 | Satu entry point filter (JSON filter, Python) |
| 6 | Runtime tetap `lxml`; `python-docx` hanya untuk dev/parity |
| 7 | Pandoc dipin minimum; versi dicek di `doctor` |
| 8 | Semua konfigurasi dokumen di `document.md` |
| 9 | `reference.docx` dibangun oleh `tools/reference/build.py` |
| 10 | Manifest build sederhana di `out/build.json` |
| 11 | Word COM hanya untuk verifikasi dev |
| 12 | Reviewer approve → merge otomatis |

Catatan: butir 9 dan 11 bertabrakan dengan ADR 0019 dan ADR 0013/`AGENTS.md`; keduanya diblokir di §18.2 dan §18.1.

## 2. Lingkup

Ditulis ulang: lapisan AST (filter), pipeline DOCX, config DOCX, package pass.

Tidak disentuh: `deck/` (PPTX), PlantUML (dipindah), validate (dipindah), aset font, CLI deck.

- humanizer dan copy checker (khusus deck; DOCX tidak memakainya menurut
  `docs/contracts/docx.md` poin 9 dan ADR 0006)

## 3. Arsitektur target

```text
document.md
   ├─ validate   (Python, dipindah)
   ├─ plantuml   (Python, dipindah)
   ▼
pandoc --reference-doc ... --filter autooffice-pandoc-filter
   ▼
DOCX mentah
   ▼
package pass (Python + lxml)
   sectPr per peran · footer ref · pgNumType · verifikasi · simpan atomik
   ▼
out/Tugas.docx + out/build.json
```

Struktur modul:

```text
src/autooffice/docx_next/
  errors.py, document.py
  config/{schema,resolve}.py
  filter/{__init__,__main__,captions,toc,lists,equations,terms,frontmatter}.py
  package/{docx,sections,fields,verify}.py
  build/{pipeline,artifacts,manifest}.py
  validate/, plantuml/
tools/reference/{base.docx,build.py,check_ref.py}
tools/parity/{compare_docx.py,corpus/**}
docs/format/{panduan-teks.md,panduan.md,corpus.md}
docs/dev/{clean-room-plan.md,test-migration.md,spikes/**}
```

Aturan isolasi: `docx_next` tidak mengimpor `autooffice.docx.*`; hanya `autooffice.common` yang boleh, dan itu dicek import-linter.

Teks panduan yang menjadi acuan: [panduan-teks.md](../format/panduan-teks.md). Saat disalin ke repo ini, `## Daftar Isi` ditambahkan di awal dan heading `## Halaman N` bergeser nomor barisnya; isi teks tidak diubah.

## 4. Wave 0 — Fondasi (6 lane paralel, tanpa kode produksi)

| Lane | Deliverable | File milik | Depends |
| --- | --- | --- | --- |
| 0.1 | digest panduan + rujukan halaman | `docs/format/panduan.md` | teks sudah ada |
| 0.2 | korpus 3 contoh + 8 dokumen uji + snapshot | `tools/parity/corpus/**`, `docs/format/corpus.md` | — |
| 0.3 | parity harness | `tools/parity/compare_docx.py`, `tests/tools/test_compare_docx.py` | — |
| 0.4 | triase test | `docs/dev/test-migration.md` | — |
| 0.5 | spike package lxml | `docs/dev/spikes/package.md` | — |
| 0.6 | spike reference builder | `tools/reference/**` | — |

Acceptance: korpus 11 dokumen dengan snapshot; harness mendeteksi perbedaan; triase menandai setiap file test; spike membuktikan operasi lxml; build reference identik via C14N.

Catatan: `docs/format/` perlu didaftarkan di `docs/README.md` dan `docs/format/README.md` saat Wave 0.

## 5. Wave 1 — Kerangka (5 lane paralel)

| Lane | Deliverable | File milik |
| --- | --- | --- |
| 1.1 | skeleton, registry, filter entry point, stub transformasi | `docx_next/__init__.py`, `errors.py`, `document.py`, `filter/__init__.py`, `filter/__main__.py`, `build/pipeline.py`, `config/**` |
| 1.2 | package: buka/simpan, sectPr, footer, field, verifikasi | `docx_next/package/**` |
| 1.3 | CLI `--engine next`, `--keep`, `--out` | `cli/**` |
| 1.4 | reference final + regenerate + gate `reference-check` | `tools/reference/**`, `reference.docx` |
| 1.5 | manifest `build.json` | `docx_next/build/manifest.py` |

## 6. Wave 2 — Filter (5 lane paralel)

| Lane | Deliverable | File |
| --- | --- | --- |
| 2.1 | caption: label, ordinal bab, `SEQ` | `filter/captions.py` |
| 2.2 | TOC di marker struktur (TOC/section-break) + `toc-title` | `filter/toc.py` |
| 2.3 | daftar tabel/gambar: `TC` + `TOC \c` | `filter/lists.py` |
| 2.4 | nomor persamaan + tab kanan | `filter/equations.py` |
| 2.5 | terms: italic (`ForeignTerm`) | `filter/terms.py` |

## 7. Wave 3 — Integrasi (2 lane)

| Lane | Deliverable | File milik |
| --- | --- | --- |
| 3.1 | front matter dari metadata | `filter/frontmatter.py` |
| 3.2 | integrasi pipeline + parity seluruh korpus | `build/pipeline.py`, `build/artifacts.py` |

## 8. Wave 4 — Cutover (3 lane)

| Lane | Deliverable | File milik |
| --- | --- | --- |
| 4.1 | rename `docx_next` → `docx`, hapus legacy | `src/autooffice/docx/**`, `cli/**` |
| 4.2 | dokumentasi dev (arsitektur, pipeline, filter, parity, migrasi) | `docs/dev/**` |
| 4.3 | dokumentasi user (document.md, CLI, troubleshooting) | `docs/user/**` |

## 9. Kebijakan test

| Klasifikasi | Kriteria | Tindakan |
| --- | --- | --- |
| Bawa | aturan panduan atau museum yang masih relevan | pindahkan |
| Tulis ulang | perilaku sama, API berubah | tulis baru |
| Buang | mengunci XML internal, urutan stage, privat | hapus |
| Museum | bug nyata | wajib |
| Anti-test | mengharapkan bug | hapus |

Tidak dibawa: parser prefix caption, direct formatting caption, jumlah/urutan stage, idempotensi stage yang hilang, manifest Adeu, test yang mengharapkan output bug.

Target test: unit filter 3.000–4.000 LOC; package 600–900; museum 1.000–1.500; parity 800–1.200.

## 10. Parity harness

`tools/parity/compare_docx.py old.docx new.docx [--pages]` menghasilkan JSON: per paragraf (style, teks, jc, spacing, ind, field), per section (pgSz, pgMar, pgNumType, titlePg, footer refs), per tabel (border, margin), halaman (Word COM, dev), dan ringkasan jumlah beda.

Aturan lulus: Wave 2 harus 0 beda selain yang didaftarkan; Wave 3 boleh beda field asal diverifikasi setelah F9.

## 11. Reference builder

```text
tools/reference/base.docx     # default Pandoc, di-vendor
tools/reference/build.py      # semua nilai + komentar rujukan halaman panduan
tools/reference/check_ref.py  # rebuild, bandingkan C14N per part
```

Aturan: ubah nilai di `build.py`, jalankan build, commit keduanya. Edit `reference.docx` langsung akan menggagalkan gate.

## 12. Manifest

`out/build.json` berisi input path+sha256, output path+sha256+halaman, versi pandoc, durasi, warnings.

## 13. Gate

Langkah baru: `reference-check`. Langkah lama yang dihapus saat cutover: kontrak lane yang tidak relevan dan test stage lama.

## 14. Risiko

| Risiko | Mitigasi |
| --- | --- |
| Reference tidak lengkap | spike 0.6 + verifikasi style |
| Parity tidak tercapai | korpus + panduan + museum |
| Pandoc berubah perilaku | pin minimum + `base.docx` |
| Filter menulis output non-JSON ke stdout | test kontrak filter |
| Entry point filter di Windows | console script |
| Test lama hilang tanpa pengganti | triase + museum |

## 15. Kebijakan dokumentasi dan komentar

- Setiap modul wajib punya docstring: tujuan, kontrak, invarian, dan hal yang **tidak** boleh dilakukan.
- Setiap fungsi publik wajib punya docstring: input, output, error yang dilempar.
- Nilai/konstanta non-obvious wajib punya komentar + rujukan halaman panduan (`docs/format/panduan.md`).
- Dilarang menyebut nama fase/task/plan di kode atau dokumen aktif (aturan repo).
- Setiap lane memperbarui dokumen terkait **dalam commit yang sama**, bukan ditunda ke cutover.
- `docs/dev/` wajib memuat: arsitektur, alur pipeline, kontrak filter, reference builder, parity harness, strategi test, panduan migrasi.
- `docs/user/` wajib memuat: format `document.md` (front matter, marker struktur (TOC/section-break), caption, glosarium), CLI, troubleshooting, dan catatan bahwa field perlu `Ctrl+A` → `F9`.
- Gate: `check_docs` (tautan/TOC) tetap; ditambah review checklist untuk docstring.

## 16. Fitur terms

Mekanisme: AST Span (bukan Markdown asterisk, bukan XML). Style yang dipakai hanya `ForeignTerm` untuk italic.

```text
ForeignTerm -> italic
```

Glosarium: kunci `glossary: terms.txt` di front matter `document.md`.

Format `terms.txt`:

```text
# komentar (baris diawali #)
machine learning
time-to-event
remaining useful life
```

Satu istilah per baris, UTF-8, baris kosong diabaikan, spasi di ujung dipangkas, spasi ganda di tengah dirapikan, duplikat (casefold) = error saat build.

Alasan: isinya hanya daftar istilah, tidak ada metadata, jadi YAML tidak memberi nilai tambah dan justru menambah escaping.

Loader ±30 baris, dengan test parsing untuk komentar, baris kosong, duplikat, dan spasi berlebih.

Marker: tidak ada marker; tidak ada `TermReview`. Verifikasi tetap di Python (bukan filter): istilah yang muncul di dokumen tapi tidak ada di `terms.txt` dilaporkan ke `build.json` warnings (lihat §18.4). Verifikasi tidak mengubah teks.

Deteksi hanya berdasarkan kandidat yang sudah ada di glosarium/daftar istilah. Konsekuensi: tidak ada cara menandai istilah baru saat menulis.

Catatan: pemakaian nama Inggris `ForeignTerm` berarti `reference.docx` (build.py), filter, docs, dan test ikut berubah; tampilan tidak berubah.

Perkiraan: filter 150–200 LOC; test 250 LOC.

## 17. Pertanyaan terbuka

1. Panduan 33 halaman sudah mencakup sitasi, lampiran, dan front matter?

Keputusan yang sebelumnya terbuka—nama entry point `autooffice-pandoc-filter`, lokasi manifest `out/build.json`, dan penghapusan engine lama saat cutover—sudah dijawab oleh §1 dan Wave 4.

## 18. Blocker keputusan (wajib sebelum Wave 0)

Rencana ini belum mengikat. Lima keputusan berikut wajib diselesaikan lebih dulu; bila keputusannya mencabut ADR aktif, ADR pengganti harus ditulis dan ditautkan sebelum Wave 0 mulai.

### 18.1 Word COM untuk hitung halaman

- Konflik: `AGENTS.md` melarang COM; `check_removed_features.py` menolak `win32com`/`pywin32` di `src`, `tests`, `tools`; ADR 0013 mencabut COM.
- Opsi:
  - (a) tanpa COM — halaman diukur manual di luar repo, tidak masuk gate;
  - (b) ADR baru + pengecualian checker untuk alat dev.
- Rekomendasi: (a).

### 18.2 `reference.docx` dibangun kode

- Konflik: ADR 0019 menetapkan reference diedit langsung di Word dan tidak diregenerasi.
- Opsi:
  - (a) ADR baru mencabut 0019, `build.py` jadi sumber;
  - (b) ikuti 0019, `build.py` hanya alat rebuild darurat (bukan sumber).
- Rekomendasi: (a), karena tujuan clean room adalah reproducibility.

### 18.3 Parser prefix caption dihapus

- Konflik: ADR 0023 menetapkan parser prefix + fail-loud untuk label Inggris.
- Opsi:
  - (a) ADR baru: caption di `document.md` wajib judul saja; prefix asing = error; parser dihapus;
  - (b) pertahankan parser dan seluruh matriks 11 kasus di engine baru.
- Rekomendasi: (a), dengan dokumentasi error mode baru.

### 18.4 Verifikasi terms

- Konflik: warning "istilah muncul tapi tidak ada di `terms.txt`" tidak mungkin jika kandidat hanya dari `terms.txt`.
- Opsi:
  - (a) warning dari italic manual di `document.md` (kandidat kedua);
  - (b) warning dari daftar kandidat terpisah;
  - (c) hapus warning, hanya validasi glosarium.
- Rekomendasi: (c) untuk scope minimal, atau (a) bila ingin deteksi.

### 18.5 Dua rencana aktif

- Konflik: `docs/dev/roadmap-simplification.md` menetapkan hanya terms yang jadi filter; rencana ini memakai filter untuk caption/TOC/lists/equations/terms.
- Opsi:
  - (a) tandai roadmap superseded oleh rencana ini;
  - (b) selaraskan rencana dengan roadmap.
- Rekomendasi: (a), dengan catatan di roadmap.
