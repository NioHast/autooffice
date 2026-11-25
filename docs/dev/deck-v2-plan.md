# Rencana Teknis Deck v2

Status: rencana. Dokumen ini menerjemahkan
[Panduan Deck v2](../format/panduan-deck.md) menjadi lapisan, kontrak,
checker, test, dan urutan implementasi. Tidak ada kode v2 di repo sampai
pekerjaan ini dimulai. Nama checker dan modul di bawah adalah rencana, bukan
permukaan yang sudah tersedia. Engine deck lama tetap berlaku sampai v2
menggantikannya.

## Daftar Isi

- [1. Keputusan yang sudah dikunci](#1-keputusan-yang-sudah-dikunci)
- [2. Arsitektur lapisan](#2-arsitektur-lapisan)
- [3. Kontrak dan checker](#3-kontrak-dan-checker)
- [4. Strategi test](#4-strategi-test)
- [5. Fase 0 sampai 6](#5-fase-0-sampai-6)
- [6. Non-goals](#6-non-goals)
- [7. Kesalahan docx dan pencegahan](#7-kesalahan-docx-dan-pencegahan)
- [8. Risiko dan mitigasi](#8-risiko-dan-mitigasi)

## 1. Keputusan yang sudah dikunci

- **Target:** PPTX native dan Google Slides push satu arah. PDF, HTML, dan
  DOCX dari YAML bukan target.
- **YAML v2:** satu `deck.yaml` dengan `schema: autooffice.deck/v2`, strict,
  tanpa include dan tanpa partial. `meta`, `theme`, `slides`, dan block
  adalah satu-satunya sumber konten.
- **16 layout:** `cover`, `toc`, `content`, `background`, `flow`, `kpi`,
  `table`, `chart`, `diagram`, `closing`, `prose`, `image-full`,
  `image-split`, `chart-split`, `comparison`, dan `matrix`.
- **7 block:** `text`, `bullets`, `table`, `chart`, `diagram`, `metric`, dan
  `image`.
- **Chart:** native `bar`, `line`, dan `donut` di PPTX; linked Sheets chart di
  Google Slides; maksimal empat slot warna, satu workbook per deck, satu tab
  per chart. `ph_legend` tersedia untuk semua kind dengan span 5; `ph_note`
  tetap caption. Batas seri dan kategori tetap: `bar`/`line` 1 sampai 4 seri
  dengan minimal 2 kategori, `donut` tepat 1 seri dengan 2 sampai 4 kategori.
- **Tabel:** native di PPTX dan Slides, tanpa merged cell. `emphasis_column`
  opsional dan menyorot satu kolom. Maksimum 12 kolom x 30 baris; di atas itu
  schema error. Estimasi tinggi melebihi kotak menjadi warning, dan `check`
  tetap exit 0 bila hanya warning.
- **Math:** sintaks `$...$` inline dan `$$...$$` display di dalam teks YAML;
  tanda dolar literal di-escape. Subset yang dijamin: pecahan,
  pangkat/subscript, akar, sigma/integral, huruf Yunani, operator dasar,
  delimiter, dan aksen. Di luar subset (mis. `align`, `cases`, matriks
  kompleks, `\text`) menjadi warning, bukan gagal build. PPTX memakai Pandoc
  sebagai subprocess ke OMML dan memverifikasi `a14:m`/`m:oMath`; Slides
  memakai PNG matplotlib mathtext resolusi 2x, dengan warning + teks
  alternatif LaTeX ternormalisasi bila render gagal. Alt gambar math wajib.
- **Overflow:** peringatan, bukan kegagalan build; tanpa autofit, shrink, atau
  ellipsis.
- **Tema dan template:** `indigo` dan `hitam`, keduanya light, satu template
  per tema. Theme hanya mengganti warna. Template digenerate oleh
  tools/deck_template/build.py dari
  src/autooffice/deck_next/data/template-spec.yaml; hasil
  `template-indigo.pptx` dan `template-hitam.pptx` di-commit dan hash keduanya
  diverifikasi checker. Tidak ada editing manual template; perubahan desain
  lewat spec.
- **Migrasi:** demo-deck menjadi 22 slide; `s04` (`section`) dihapus, slide
  bergambar memakai `image-full` atau `image-split`, dan transkrip diperbarui
  mengikuti slide yang tersisa. Deck metpen dimigrasikan 1:1 dengan 15 slide.
- **Tanpa key:** tidak ada `KeyManifest`, key teks, pull, diff, apply, atau
  sinkronisasi dua arah. Identitas slide dan block tetap stabil untuk chart,
  gambar, dan pesan diagnostik.

## 2. Arsitektur lapisan

| Lapisan | Tanggung jawab | Larangan |
| --- | --- | --- |
| Authoring | `deck.yaml`, aset, diagram, transkrip | Include, partial, koordinat, warna, font, ukuran |
| Schema | Parsing YAML strict, validasi field, tipe, path, dan ID | Default tersembunyi, field asing, fallback tipe |
| Normalisasi | Slot, placeholder `ph_*`, urutan block, dan identitas slide | Menebak layout, menciptakan block, key teks |
| Design | Resolve token, theme, kontras, dan template | Nilai visual di renderer atau YAML |
| Layout | Grid 12 kolom, row, span, ukur teks, dan warning overflow | Absolute positioning, shrink, tinggi tetap |
| Konten | Adapter chart, math, diagram, dan tabel native | Mengubah data, membuat teks, memotong data |
| Render | PPTX native dan staging Google Slides | Patch setelah serialisasi, fallback screenshot |
| Verifikasi | Struktur PPTX, staging Slides, determinisme, docs | Verifikasi yang tidak membaca output nyata |

Alur data:

```text
deck.yaml + aset + transcript
  -> schema strict
  -> IR v2 (tanpa key)
  -> design (theme + token + template)
  -> layout plan (slot, placeholder, row, overflow warning)
  -> render plan (teks, tabel, chart, math, diagram)
  -> PPTX native / staging Slides + workbook
  -> verifikasi struktur + parity
```

IR v2 immutable dan tidak memuat path output, state, atau objek remote.
Renderer tidak membaca YAML dan tidak menghitung ulang layout. Satu keputusan
hanya dihitung di satu lapisan, lalu dipakai lapisan berikutnya.

## 3. Kontrak dan checker

| Kontrak | Isi | Checker atau test |
| --- | --- | --- |
| `deck-schema-v2` | Top-level, meta, theme, slide, 7 block, ID, path, inline Markdown | `schema-v2`; corpus valid dan invalid |
| `layout-catalog-v2` | 16 layout, slot, placeholder, `ph_*`, row, `min_one_of` | `layout-v2`; contract per layout |
| `block-spec-v2` | Field dan batas setiap block, native table/chart, `emphasis_column`, maksimum 12 kolom x 30 baris | `schema-v2`; `pptx-verify` |
| `chart-v2` | Kind, seri, kategori, warna, label, `ph_legend` semua kind, workbook, linked chart | `chart-v2`; `pptx-verify`; `slides-verify` |
| `math-v2` | Sintaks `$...$`/`$$...$$`, subset dijamin, warning di luar subset, OMML Pandoc, PNG matplotlib 2x, alt | `math-v2`; corpus ekspresi |
| `theme-v2` | Dua theme, spec dan generator template, hash template, kontras, chart series | `theme-verify`; golden per theme |
| `overflow-v2` | Bentuk finding, severity warning, batas tabel versus schema error, `check` exit 0 | `layout-v2`; test overflow |
| `accessibility-v2` | Alt chart/diagram/math, header tabel, kontras, notes | `coverage-v2`; `pptx-verify` |
| `pptx-verify-v2` | Table/chart native, placeholder, alt, tanpa timing | `pptx-verify` |
| `slides-verify-v2` | Preflight, linked chart, posisi, idempotensi | `slides-verify`; fake API |

Setiap aturan di panduan wajib punya ID stabil, minimal satu test yang gagal
bila aturan dilanggar, dan nama checker yang jelas. Checker baru tidak boleh
menjadi satu-satunya bukti: test kontrak harus memanggil boundary output yang
nyata, bukan helper internal. Aturan yang hanya berupa anjuran tidak diberi
checker dan tidak boleh ditulis sebagai "wajib".

## 4. Strategi test

- **Unit:** aritmetika grid, lebar span, pemetaan slot ke placeholder, batas
  chart, parser math, path aset, dan aturan copy. Unit tidak memanggil
  PowerPoint, Google, atau PlantUML nyata.
- **Contract:** satu test per aturan panduan. Test memeriksa pesan error,
  field yang ditolak, dan bentuk finding overflow. Contract test memakai
  fixture YAML kecil, bukan deck demo besar.
- **Golden:** 16 layout x 2 theme menghasilkan golden geometri JSON dan
  golden struktur PPTX (nama shape, posisi, ukuran, tipe objek, alt). Golden
  tidak bergantung pada timestamp atau path checkout.
- **Failure:** corpus negatif untuk YAML rusak, field asing, slot hilang,
  placeholder duplikat, chart melewati batas, tabel tidak persegi, tabel di
  atas 12 kolom x 30 baris, alt kosong, aset hilang, dan transcript tidak
  lengkap.
- **Warning:** corpus untuk math di luar subset, render PNG math gagal, dan
  overflow tabel; build tetap exit 0, warning terlihat di ringkasan, dan teks
  alternatif math dipakai bila PNG gagal.
- **Determinisme:** input yang sama dibangun dua kali menghasilkan layout
  plan identik dan PPTX identik setelah timestamp dinormalisasi. Urutan map,
  set, dan file diurutkan eksplisit.
- **Parity:** staging Slides dibandingkan dengan PPTX untuk jumlah objek,
  posisi, teks, alt, dan data chart. Data chart dibandingkan dengan YAML dan
  workbook. Math OMML dan PNG dibandingkan dengan sumber LaTeX.

Visual raster bukan gate otomatis pada v1 karena tidak ada renderer PPTX
independen di lingkungan build. Golden struktur dan pemeriksaan manual
menggantikan pixel diff. Bila harness visual ditambahkan, ia harus
deterministik dan tidak menambah dependensi Office.

## 5. Fase 0 sampai 6

### Fase 0: Kontrak dan oracle

Bekukan panduan, ID aturan, bentuk error, dan fixture minimal. Tambahkan spec
template di src/autooffice/deck_next/data/template-spec.yaml, generator
template, dan review visual kedua theme. Buat kerangka checker serta daftar
test yang memetakan
setiap aturan ke penegak. Kriteria terima: semua aturan punya ID dan penegak
atau label anjuran; contoh YAML valid dan invalid tersedia; spec dan generator
template ada; review visual kedua theme disetujui; `check_docs.py` dan
`check_doc_refs.py` bersih.

### Fase 1: Schema, loader, dan IR

Implementasikan parser strict `autooffice.deck/v2`, 16 layout, 7 block, path
relatif, inline Markdown, dan IR tanpa key. Kriteria terima: corpus valid
lolos; seluruh field asing, geometri, style, `caption`, `source`, `rows`, dan
layout asing ditolak dengan pesan yang menyebut slide dan block; IR
deterministik dan immutable.

### Fase 2: Design, theme, dan template

Resolve token dan dua theme, lalu generate satu template per theme dari spec.
Tidak ada editing manual template. Kriteria terima: tidak ada nilai warna,
font, ukuran, margin, atau radius di renderer; `theme-verify` menolak theme
asing, palet chart yang gagal kontras, dan hash template yang tidak cocok;
regenerasi dari spec deterministik; golden geometri sama untuk kedua theme
kecuali warna.

### Fase 3: Layout dan overflow

Implementasikan grid, slot, row, placeholder `ph_*`, pengukuran teks, dan
finding overflow. Kriteria terima: 16 layout menempatkan slot sesuai kontrak;
duplikat placeholder dan slot wajib hilang gagal; tabel di atas 12 kolom x 30
baris ditolak schema; tabel di dalam batas yang estimasi tingginya melebihi
kotak menghasilkan warning; `check` exit 0 bila hanya warning; overflow
menghasilkan warning tanpa exception, tanpa shrink, dan tanpa perubahan tinggi
absolut.

### Fase 4: Render PPTX

Render teks, tabel native, chart native, diagram PNG, math OMML, alt, dan
notes. Kriteria terima: `pptx-verify` menemukan table dan chart native, tidak
ada gambar chart, semua `ph_*` terpakai tepat sekali, math OMML memuat
`a14:m`/`m:oMath` dan dapat disunting, math di luar subset hanya warning, alt
math ada, dan PPTX terbuka tanpa repair.

### Fase 5: Google Slides satu arah

Bangun staging, preflight placeholder, workbook, linked chart, dan math PNG
resolusi 2x. Kriteria terima: push tidak membuat duplikat chart; posisi dan
ukuran diambil dari placeholder; preflight gagal tidak menghapus placeholder;
PNG math punya alt; render PNG gagal menghasilkan warning + teks alternatif,
bukan kegagalan build; tidak ada pull, diff, apply, atau state teks; fake API
menguji urutan kegagalan.

### Fase 6: Hardening dan parity

Lengkapi golden 16 x 2 theme, corpus failure dan warning, determinisme 20 run,
parity PPTX/Slides, performance deck besar, dan dokumentasi. Kriteria terima:
gate penuh lulus, tidak ada dead code atau fallback tersembunyi, docs checker
bersih, dan semua risiko tinggi punya test atau mitigasi tertulis.

### Kriteria terima lintas fase

| Kriteria | Bukti |
| --- | --- |
| Math di luar subset hanya warning | corpus `math-v2`; build tetap exit 0 |
| `ph_legend` tersedia untuk semua kind | contract chart `bar`/`line`/`donut`; `chart-v2` |
| `emphasis_column` dipertahankan | schema dan golden tabel |
| Batas tabel 12 kolom x 30 baris; overflow warning | `schema-v2`, `layout-v2`; `check` exit 0 |
| Hash template per theme | `theme-verify`; hash `template-indigo.pptx` dan `template-hitam.pptx` |

## 6. Non-goals

- Tidak ada PDF, HTML, atau DOCX dari `deck.yaml`.
- Tidak ada layout `custom`, `rows` author, absolute positioning, atau
  koordinat dalam bentuk apa pun.
- Tidak ada block `code`, `quote`, `divider`, `spacer`, atau `callout` di v2.
- Tidak ada key teks, `KeyManifest`, pull, diff, apply, atau sinkronisasi dua
  arah.
- Tidak ada animasi, transisi, SmartArt, video, atau audio.
- Tidak ada merged cell, nested table, atau chart gambar.
- Tidak ada theme kustom, warna per slide, font di luar theme, atau gradient
  dekoratif selain cover.
- Tidak ada editing manual template; template hanya hasil generator dari spec.
- Tidak ada jaminan LaTeX di luar subset, fallback math gambar di PPTX, atau
  render math lewat browser dan jaringan.

## 7. Kesalahan docx dan pencegahan

| Kesalahan yang pernah muncul di jalur DOCX | Pencegahan di deck v2 |
| --- | --- |
| Menambal output setelah serialisasi | Tidak ada patch pasca-render; verifier menolak ketidakcocokan dan sumber diperbaiki. |
| Warning yang mudah diabaikan | Warning overflow, math, dan copy masuk ringkasan build; test memastikan semuanya terlihat. |
| Satu keputusan dihitung di dua tempat | Layout plan menjadi satu sumber posisi; renderer tidak mengukur ulang. |
| Test menguji helper, bukan output | Contract test memanggil parser, layout, dan PPTX nyata, bukan helper internal. |
| Verifier buta terhadap part yang rusak | `pptx-verify` membaca XML table, chart, placeholder, dan math, bukan hanya membuka file. |
| Path absolut bocor ke metadata | Aset distage dengan nama relatif; verifier menolak path absolut di paket. |
| Output tidak deterministik | Timestamp dinormalisasi, iterasi diurutkan, dan dua build dibandingkan hash-nya. |
| Dokumen atau tabel generated melenceng | `gen_docs.py --check`, `check_docs.py`, dan `check_doc_refs.py` masuk gate. |
| Fallback senyap saat input hilang | Semua input wajib gagal keras; satu-satunya fallback adalah teks alternatif math yang diwajibkan dan diberi warning. |

## 8. Risiko dan mitigasi

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| 16 layout mengurangi ekspresi deck lama | Slide lama tidak dapat dipetakan | Demo 24 slide dipetakan ke 22 slide v2 dan metpen 15 slide dipetakan 1:1; petakan per slide; pecah slide daripada menambah layout diam-diam. |
| Konversi LaTeX ke OMML tidak setia | Persamaan rusak atau tidak dapat disunting | Corpus ekspresi, subset ketat, verifikasi `a14:m`/`m:oMath`, uji buka PowerPoint, dan warning di luar subset. |
| Placeholder bertabrakan atau hilang | Chart atau teks salah posisi | Validasi `ph_*` per slide dan `pptx-verify` sebelum output final. |
| Overflow diabaikan karena hanya warning | Slide penuh atau tumpang tindih | Warning masuk ringkasan dan artefak CI; golden overflow dan review visual. |
| Google Slides berubah atau quota habis | Push gagal di tengah | Fake API untuk kontrak, preflight sebelum hapus, retry terbatas, dan state yang idempoten. |
| Font Arial tidak tersedia | Bentuk glyph berbeda | Ukur dengan Liberation Sans, tampilkan Arial, dan uji toleransi layout. |
| Template hasil generate melenceng dari spec | Tampilan beda antar build | Generator deterministik, hash template di-commit, `theme-verify`, dan review visual fase 0. |
| XML math atau chart membuat PPTX repair | Deliverable tidak dapat dibuka | Validasi skema XML, uji buka ulang, dan larangan menulis XML mentah di luar adapter. |
| Tanpa key menghilangkan sinkronisasi teks | Tidak ada pull, diff, atau apply | Terima sebagai non-goal v1; push selalu membangun ulang dari YAML. |
