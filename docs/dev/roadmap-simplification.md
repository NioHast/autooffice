# Roadmap Penyederhanaan DOCX

> **Superseded oleh [ADR 0024](../decisions/0024-clean-room-docx-engine.md) dan
> [`docs/dev/clean-room-plan.md`](clean-room-plan.md).** Dokumen ini disimpan
> sebagai catatan historis dan bukan acuan aktif.

- Status: superseded oleh ADR 0024
- Tanggal: 2026-11-16
- Rujukan: [ADR 0018](../decisions/0018-retire-styles-and-disable-highlighting.md),
  [ADR 0015](../decisions/0015-native-heading-numbering.md),
  [format dan struktur](formats.md), dan [style DOCX](docx/styles.md)

## Daftar isi

- [Konteks](#konteks)
- [Fase](#fase)
- [Rincian fase](#rincian-fase)
- [Yang tetap di Python](#yang-tetap-di-python)
- [Gate per fase](#gate-per-fase)
- [Keputusan terbuka](#keputusan-terbuka)

## Konteks

Rilis 4.0.0 sudah menghapus dua sumber drift yang jelas: style yang tidak
pernah dipakai dan syntax highlighting yang tidak pernah sampai ke output.
Sisa kompleksitas ada di jalur yang masih membangkitkan style, geometri
halaman, front matter, dan transformasi DOCX dari Python.

Roadmap ini mencatat urutan pengurangan itu secara bertahap. Setiap fase
adalah kontrak tersendiri: tidak ada fase yang boleh mencampur perubahan
schema, stage, dan output tanpa ADR. Semua perkiraan LOC adalah pengurangan
kode Python yang terlibat, bukan target ukuran seluruh repo.

## Fase

| Fase | Isi | Prasyarat | Perkiraan |
| --- | --- | --- | --- |
| 2a | Bake style ke reference; lima style sudah dibekukan, 35 sisanya masuk 3d. | — | -630 LOC |
| 2a-b | Hapus mode penomoran caption `document`; hanya `chapter`. | 2a | -60…-80 LOC |
| 2b | Header/footer/margin dari reference; `page_numbers` menyusut; **memperbaiki bug footer Romawi front matter**. | 2a | -228 LOC |
| 3a | Konvensi nama file (`references.bib`, `citation.csl`, `logo.jpg`). | 2b | -150 LOC |
| 3b | Front matter pindah ke `document.md`; cover memakai `\` sebagai pengganti `spacer()`. | 2b | -607 LOC |
| 3c | `format.yaml` dibubarkan tanpa sisa; tidak perlu key `figure_numbering` di front matter. | 3a, 3b | -1.400 LOC |
| 3d | Hapus derived reference: bake 35 style tersisa + numbering + geometri, lalu hapus stage `style_reference`. | 3a, 3c | -3.000 LOC |
| 4 | Hanya `terms` yang menjadi filter Python JSON; `blank_lines` dan `equations` tetap di Python. | 3d | -870…-1.570 LOC |

Jumlah indikatif seluruh fase: sekitar **6.945–7.665 LOC**. Angka per fase
adalah perkiraan dan tidak boleh dipakai sebagai janji rilis.

Urutan ini mengikat: konvensi nama file (3a) dan pembubaran `format.yaml` (3c)
tetap menjadi anteseden 3d; penghapusan derived reference adalah langkah
terakhir sebelum filter pada Fase 4.

## Rincian fase

### 2a — Bake style ke reference

Style yang dibangkitkan `style_reference.py` dipindahkan ke `reference.docx`
sumber secara bertahap. Lima style sudah dibekukan: `AbstractBody`,
`AbstractKeywords`, `IstilahAsing`, `IstilahReview`, dan `TableofFigures`.
Build tidak lagi menulis ulang kelima style itu; stage memverifikasinya. Sisa
35 style, numbering, dan geometri masuk Fase 3d.

### 2a-b — Hapus mode penomoran caption `document`

`figures.numbering` saat ini menerima dua nilai: `chapter` (`Gambar 2.3`) dan
`document` (`Gambar 7`). Pengguna memutuskan hanya mode `chapter` yang
dibutuhkan.

Yang dihapus:

- field `CaptionSpec.numbering`;
- parameter `scope` pada `format_captions`/`renumber_captions`/
  `_number_caption`/`_heading_chapter` (`package/captions.py`,
  `stages/captions.py`, dan `stages/lists.py`);
- key `figures.numbering` di `format.yaml` beserta parsing dan validasinya di
  `config/format.py`;
- percabangan `if scope == "chapter"`, termasuk `\s 1` di `stages/lists.py`
  yang kini selalu dipakai;
- dua test yang memakai mode `document` di `tests/docx/test_lists.py` dan
  `tests/docx/test_stages_captions.py`.

Perkiraan: **-60 sampai -80 LOC**.

**Efek penting.** Setelah fase ini tidak ada lagi flag perilaku di
`format.yaml`. Bersama `code.highlight` yang sudah dihapus di 4.0.0, fase 3c
dapat membubarkan `format.yaml` tanpa sisa; tidak perlu key `figure_numbering`
di front matter.

**Prasyarat:** 2a selesai, karena keduanya menyentuh `stages/lists.py`.

**Acceptance:** output tesis identik (21 halaman, heading+caption 36/36,
sha256 dua build sama); caption sebelum bab pertama tetap dilewati tanpa
nomor, sehingga perilaku `chapter` tidak berubah.

### 2b — Header, footer, dan margin dari reference

Geometri halaman, margin, header, footer, dan field nomor halaman dipindahkan
ke reference dan section default. `page_numbers` hanya menyisakan bagian yang
benar-benar dinamis. Fase ini juga memperbaiki bug footer Romawi front matter
yang tercatat di ADR 0015: semua section front matter mereferensikan
`footer1.xml`, lalu stage `page_numbers` menimpa part itu sebagai footer body
yang tersembunyi.

### 3a — Konvensi nama file

`references.bib`, `citation.csl`, dan `logo.jpg` dicari berdasarkan konvensi
di direktori format, bukan melalui key `citation.bibliography`, `citation.csl`,
dan `assets.logo`. Key konfigurasi yang menjadi redundan dihapus.

### 3b — Front matter di `document.md`

**Status: selesai.** Front matter yang sebelumnya dibangkitkan Python kini
ditulis di `document.md`. Sampul memakai baris `\` untuk jarak vertikal sebagai
pengganti `spacer()`. Stage `front_matter` hanya membaca artifact PlantUML,
mengganti marker `<!-- section-break -->` dengan raw `w:sectPr`, menyiapkan
heading body, lalu menulis `front_matter.md`.

Yang dihapus:

- parsing `front_matter` dan `cover` di `structure.yaml` beserta model
  `FrontMatterItem`/`CoverOverrides`;
- template `approval.md`/`statement.md` dan placeholder `{{ key }}`;
- `_render_cover`, `_render_abstract`, `_render_template`, `_div`,
  `_styled_span`, `spacer`, dan `_render_item`.

Yang menggantikan:

- `toc` dan `lists` kembali menjadi flag eksplisit di `structure.yaml`;
- `<!-- section-break -->` menjadi satu-satunya marker front matter;
- blok raw OpenXML `w:br w:type="page"` tetap dipakai untuk halaman baru;
- logo sampul ditulis `![](logo.jpg){width=...cm}` dan dicari di direktori
  format oleh `--resource-path`.

Acceptance fase ini: tesis 21 halaman dengan 13 `w:sectPr`; proposal 9 halaman
dengan 7 `w:sectPr`; assignment 8 halaman dengan 5 `w:sectPr`; pola `numPr`
`TTTTTFFFFFTT`, `TFFFFT`, dan `FFFT`; heading+caption 36/14/15; dua build
tesis menghasilkan sha256 identik. Perbedaan `word/document.xml` terhadap
baseline v4.0.0 hanya pada `rId`, `descr`, lima paragraf jarak sampul
(`spacer()` → `\`), dan style `AbstractBodyEn`/`AbstractKeywordText` yang sudah
ada sebelum fase ini.

### 3c — `figure_numbering` dan pembubaran `format.yaml`

`figure_numbering` menjadi baris front matter, bukan key `figures.numbering`
di `format.yaml`. Sisa `format.yaml` dibagikan ke reference dan front matter
sampai file itu tidak lagi diperlukan. Parser format, model konfigurasi, dan
validasi key ikut menyusut.

**Prasyarat:** 3a selesai. Konvensi nama file menghapus key aset dan sitasi
yang redundan sebelum sisa konfigurasi dibagikan ke reference dan front matter.

### 3d — Hapus derived reference

Sisa 35 style, numbering heading, dan geometri halaman dibekukan ke
`reference.docx`. Setelah base memuat seluruh tampilan, stage `style_reference`
dan derived reference dihapus; Pandoc memakai base reference langsung. Fase ini
adalah langkah terakhir sebelum filter dan memperkirakan **-3.000 LOC**.

Pemilik mengedit `reference.docx` melalui agent dan menyimpan backup biner di
luar repo. Karena itu tidak ada lagi penulisan style dari `format.yaml` saat
build. Verifikasi minimal yang dipertahankan ada di
[ADR 0019](../decisions/0019-reference-docx-as-single-visual-source.md): style
wajib ada di reference, setiap penanda `<!-- daftar-isi -->` menghasilkan field TOC,
dan front matter diakhiri section break.

**Prasyarat:** 3a dan 3c selesai. Konvensi nama file menghapus key aset dari
`format.yaml`, dan 3c membubarkan sisa konfigurasi sehingga reference menjadi
satu-satunya sumber tampilan.

**Acceptance:** output tesis, proposal, dan assignment identik setelah derived
reference dihapus; tiga verifikasi minimal lulus; stage `style_reference` tidak
lagi ada di urutan stage.

### 4 — Filter `terms` sebagai Python JSON

Filter adalah lapisan eksekusi kedua (Pandoc memanggil proses Python). Ia hanya
diambil kalau penghematannya nyata dan kode tetap berada di dalam gate
kualitas. Karena itu Lua ditolak meski lebih ringkas.

Hanya `terms` yang dijadikan filter. `blank_lines` dan `equations` tetap
dikerjakan stage Python seperti sekarang.

| Fitur | Keputusan | Alasan |
| --- | --- | --- |
| `terms` (istilah asing) | ✅ **dijadikan filter** | AST memetakan langsung ke `Span(custom-style)`; logika pencocokan yang sudah teruji bisa dipakai ulang |
| `blank_lines` | ❌ tidak | aturannya harus dipetakan ulang ke AST, dan hasil akhirnya tetap menulis raw openxml |
| `equations` | ❌ tidak | nomor tetap harus raw openxml; tidak ada penghematan nyata, risiko salah nomor tanpa ketahuan |

**Bentuk: Python JSON filter, bukan Lua.**

| | Lua | Python JSON |
| --- | ---: | ---: |
| Kode baru | ~380 | ~130 |
| Kode dipakai ulang | 0 | `load_glossary`, `match_terms` |
| Tercakup pytest/mypy/ruff/coverage | ❌ | ✅ |
| Shim Windows | tidak perlu | tidak perlu (lihat di bawah) |

**Distribusi: console_scripts, tanpa `.cmd`.**

```toml
[project.scripts]
autooffice-filter-terms = "autooffice.docx.filters.terms:main"
```

`uv`/`pip` membuatkan `Scripts/autooffice-filter-terms.exe`; Pandoc
memanggilnya lewat `--filter=autooffice-filter-terms`. Tidak ada file `.cmd`,
dan tidak bergantung pada `python` di PATH.

**Pola test:** logika ditulis sebagai fungsi murni
`transform(doc: dict) -> dict`; `main()` hanya pembungkus
`json.load(sys.stdin)` / `json.dump(sys.stdout)`. Test memanggil `transform`
langsung, sehingga tetap berjalan di `pytest` dan tercakup coverage. Sekitar
10 baris per kasus.

**Prasyarat:** setelah Fase 3d (hapus derived reference).

**Perkiraan:** ~130 baris kode baru + ~150 baris test; sekitar 1.000–1.700
baris Python lama dipensiunkan (pemecahan/bangunan ulang run di
`terms/model.py` dan `terms/apply.py`). Setelah kode filter baru, pengurangan
bersih sekitar **870–1.570 LOC**.

## Yang tetap di Python

Penyederhanaan ini tidak menghapus Python sepenuhnya. Empat area berikut tetap
di Python karena filter dan `reference.docx` tidak dapat menggantikannya:

- **`package/` (9.505 LOC).** `DocumentPackage`, part, relationship, style,
  numbering, section, field, bookmark, dan tabel adalah operasi tingkat paket
  DOCX. Filter hanya melihat AST Markdown; `reference.docx` menyediakan style,
  numbering, dan geometri halaman. Keduanya tidak dapat membuat atau
  memperbarui part seperti
  `word/numbering.xml`, `word/header*.xml`, `word/footnotes.xml`, atau
  `.laporan/manifest.json`.
- **Pipeline.** Urutan stage, satu `load`/`save`, workspace, artefak antara,
  kode error, validasi input, dan CLI tetap milik orkestrator. Filter tidak
  memiliki siklus hidup package.
- **PlantUML.** Render diagram membutuhkan proses Java 21, cache, hash,
  sidecar, mode `-secure`, dan penanganan error eksternal.
- **Adeu.** Bookmark `pNNNN`, manifest, source scan, dan rekonsiliasi bekerja
  pada package DOCX dan tidak dapat dilakukan oleh filter AST.

Batas ini yang membuat target LOC tidak menuju nol: yang dihapus adalah
lapisan konfigurasi dan transformasi yang memang bisa dipindahkan ke reference
atau filter, bukan mesin paket DOCX.

## Gate per fase

Setiap fase harus lulus gate yang sama sebelum dianggap selesai:

- build dokumen uji tetap 21 halaman;
- heading dan caption tetap 36/36 identik setelah field diperbarui;
- dua build berturut-turut menghasilkan sha256 yang sama;
- gate parity style dan kontrak DOCX tetap lulus;
- `uv run python tools/quality/check_docs.py` keluar 0.

## Keputusan terbuka

1. **Tag `v4.0.0`.** Tag sudah ter-push pada `3a21c63`, sedangkan ADR 0018
   ditulis setelah tag. Pilihannya: biarkan tag di commit rilis dan jadikan
   ADR catatan pasca-rilis, atau pindahkan tag ke commit yang memuat ADR
   (perlu force-push tag dan pengumuman ulang). Belum diputuskan.
2. **`spacer()` diganti `\`.** Sudah diputuskan pada Fase 3b: baris `\`
   dipakai. Satu `spacer()` lama menulis 640 twip; baris `\` menghasilkan
   sekitar 720 twip, selisih 80 twip atau 0,14 cm. Jumlah halaman ketiga
   contoh tidak berubah (21/9/8), sehingga selisih itu diterima.

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
