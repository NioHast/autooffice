# Testing

Halaman ini adalah acuan tunggal untuk menjalankan tes, memilih kasus test,
menilai test baru, dan membaca korpus parity. Kontrak perilaku ada di
[docs/contracts](../contracts/README.md); ambang coverage yang mengikat ada di
[kontrak coverage](../contracts/coverage.md). Gaya penulisan kode diatur di
[coding.md](coding.md).

## Daftar Isi

- [Gerbang lokal](#gerbang-lokal)
- [Peta suite](#peta-suite)
- [Tes engine DOCX](#tes-engine-docx)
- [Harness konformasi](#harness-konformasi)
- [Korpus parity DOCX](#korpus-parity-docx)
- [Prinsip test](#prinsip-test)
- [Layak dijadikan test](#layak-dijadikan-test)
- [Anti-pola](#anti-pola)
- [Parametrize](#parametrize)
- [Mocking](#mocking)
- [Golden dan snapshot](#golden-dan-snapshot)
- [Coverage dan mutation](#coverage-dan-mutation)
- [Memeriksa test baru](#memeriksa-test-baru)
- [Fixture dan fake](#fixture-dan-fake)
- [Marker](#marker)
- [Batas offline](#batas-offline)

## Gerbang lokal

Jalankan `uv run python tools/quality/gate.py` dari akar repo sebelum commit.
Gate menjalankan seluruh langkah di [quality-gates.md](quality-gates.md),
termasuk `tests` dengan coverage, `coverage-policy`, dan `test-quality`. Gate
berhenti pada kegagalan pertama dan tidak memanggil Word, PowerPoint, Google
live, atau jaringan. Untuk membaca temuan test quality tanpa menjalankan gate,
jalankan `uv run python tools/quality/check_tests.py`.

Suite test mewajibkan Pandoc 3.13 atau lebih baru terpasang dan dapat dipanggil
sebagai `pandoc` dari `PATH`. `tests/conftest.py` memeriksa prasyarat itu di
awal sesi;
bila tidak ditemukan, pytest berhenti dengan kode keluar 1 dan menunjuk
[quickstart pengguna](../user/quickstart.md). Tidak ada skip karena Pandoc atau
filter Lua: filter berada di repo dan ketersediaannya tidak diperiksa terpisah.

Langkah `deck-corpus` membangun setiap artefak dari dua salinan temp terpisah,
membandingkan hash, jumlah slide, dan tema dengan baseline, serta mewajibkan
kedua build tidak menghasilkan warning. Gambar yang dipakai sudah berupa
PNG/JPEG di `figures/out/`, sehingga corpus tidak merender diagram dan tidak
memerlukan Java/PlantUML. Detail langkah ada di
[quality-gates](quality-gates.md#langkah-gate).

## Peta suite

| Path | Isi |
| --- | --- |
| `tests/docx/test_filter_*.py` | Transformasi AST: caption, TOC, daftar, persamaan, istilah, heading, metadata. |
| `tests/docx/test_pipeline_*.py` | Urutan build, peran section, metadata Pandoc, section break. |
| `tests/docx/test_package_*.py` | `DocumentPackage`, section, field, numbering, roundtrip. |
| `tests/docx/test_manifest.py` | Skema `build.json`, hash, tulis atomik. |
| `tests/docx/test_validate_stage.py` | Caption tabel, alt text, marker, urutan heading. |
| `tests/docx/test_image_assets.py` | Validasi PNG/JPEG, path aset, dan penolakan fence plantuml. |
| `tests/media/test_validate.py` | Struktur chunk/marker, CRC, ukuran, dimensi, dan containment gambar. |
| `tests/docx/test_numbering_modes.py` | Mode `bab_roman` dan `arabic_dotted`. |
| `tests/formats/` | Harness konformasi keluaran per fixture format. |
| `tests/cli/` | Parser, target, output, build Markdown/deck, doctor, filter entry point. |
| `tests/deck/`, `tests/design/` | Schema, IR, template, binder, verifier, copy, transkrip, math, media, dan token. |
| `tests/deck/slides/` | Variant, Sheets, linked chart, publish, state, dan fake Google client. |
| `tests/google/` | Auth dan helper Drive. |
| `tests/packaging/` | Isi wheel dan entry point. |
| `tests/tools/` | Checker quality dan builder reference. |

Perintah yang sering dipakai:

```bash
uv run pytest tests/docx -q
uv run pytest tests/cli -q
uv run pytest tests/docx/test_filter_toc.py -q
uv run pytest tests/formats -q
uv run pytest -m "not slow" -q
```

## Tes engine DOCX

- `tests/docx/test_pipeline_skeleton.py` menjaga urutan
  `read -> validate -> validate_image_assets -> pandoc -> package -> manifest`,
  perintah Pandoc, metadata, dan pembersihan workspace.
- `tests/docx/test_pipeline_roles.py` menjaga rencana peran section, jumlah
  section, dan error `PIPELINE-ROLES`.
- `tests/docx/test_pipeline_section_break.py` menjaga materialisasi
  `<!-- section-break -->` menjadi raw `w:sectPr`.
- `tests/docx/test_pipeline_metadata.py` menjaga metadata yang diteruskan ke
  Pandoc dan yang sengaja tidak diteruskan.
- `tests/docx/test_package_roundtrip.py` menjaga satu load/save, part yang tidak
  disentuh, dan simpan atomik.
- `tests/docx/test_manifest.py` menjaga schema version, hash nyata, dan
  kegagalan tulis yang tidak merusak manifest lama.
- `tests/docx/test_filter_entry.py` menjaga entry point
  `autooffice-pandoc-filter`: satu JSON masuk, satu JSON keluar, diagnostik di
  stderr.

Marker `unit` tidak menyentuh Pandoc; test yang membutuhkannya memakai fake di
level unit atau marker `integration` dengan executable nyata.

## Harness konformasi

`tests/formats/test_conformance.py` membangun fixture `document.md` lewat
`run_pipeline`, lalu membandingkan hasil dengan oracle yang dihitung langsung
dari Markdown dan `terms.txt`. Oracle tidak memanggil helper filter, sehingga
tidak mewarisi bug implementasi. Cakupan pemeriksaan meliputi style, caption,
TOC, daftar, persamaan, istilah, footnote, sitasi, section, geometri halaman,
dan manifest.

## Korpus parity DOCX

`tools/parity/corpus/` menyimpan dokumen Markdown kecil, contoh nyata, dan
snapshot DOCX untuk membandingkan hasil pipeline. Snapshot dibaca dari DOCX
final, bukan dari state renderer atau maksud build.

### Lokasi dan perintah

| Path | Isi |
| --- | --- |
| `tools/parity/corpus/docs/` | Delapan dokumen uji dan aset gambar. |
| `tools/parity/corpus/errors/` | Fixture negatif di luar delapan dokumen uji. |
| `tools/parity/corpus/real.json` | Daftar tiga contoh nyata beserta path `document.md`. |
| `tools/parity/corpus/snapshot.py` | Pembangun snapshot DOCX. |
| `tools/parity/corpus/snapshots/` | Snapshot JSON hasil build. |

Snapshot dibangun dengan pipeline DOCX yang sedang berjalan:

```bash
uv run python tools/parity/corpus/snapshot.py
uv run python tools/parity/corpus/snapshot.py --check
```

Mode `--check` membangun ulang snapshot di direktori sementara, lalu
membandingkannya dengan `snapshots/` tanpa menulis ke repo. Snapshot tidak
memerlukan PlantUML/Java; gambar yang dirujuk sudah dirender di `figures/out/`.
Jangan menulis path mesin di snapshot atau dokumen. Contoh nyata
`thesis-single`, `proposal-single`, dan `assignment-single` terdaftar di
`tools/parity/corpus/real.json`; snapshot-nya memakai nama `example-<id>.json`.

### Dokumen uji

Sebagian besar dokumen menguji satu aturan; `08-campuran.md` menggabungkan
tabel, gambar, dan blok kode. Tujuh dokumen menghasilkan DOCX. Dokumen nomor 4
menguji kegagalan urutan heading body dan tidak menghasilkan DOCX.

| Berkas | Aturan | Hasil snapshot |
| --- | --- | --- |
| `01-tabel-header-only.md` | Tabel dengan baris header saja dan caption bawah. | Satu tabel, caption `Tabel 1.1 Data header-only`; angka urut berasal dari field `SEQ` dengan cache. |
| `02-caption-prefix.md` | Caption ditulis sebagai judul saja tanpa label dan nomor. | Caption `Tabel 1.1 Data responden` dan `Gambar 1.1 Kotak`; prefix dan field `SEQ` ditulis filter. |
| `03-dua-tabel-caption-atas.md` | Dua tabel berurutan dengan caption atas. | Dua tabel, caption `Tabel 2.1 Data pertama` dan `Tabel 2.2 Data kedua`; urutan berasal dari field `SEQ`. |
| `04-tanpa-heading-1.md` | Dokumen tanpa Heading 1. | Build berhenti dengan `CFG-BODY-ORDER`; tidak ada DOCX dan hash DOCX bernilai `null`. |
| `05-footnote-istilah-asing.md` | Footnote berisi istilah asing. | Dua footnote gaya `FootnoteText`; istilah asing `machine learning` dan `transfer learning` tetap utuh. |
| `06-persamaan-nomor-bab.md` | Persamaan tampil dan nomor per bab. | Dua persamaan tampil dengan nomor `(1.1)` dan `(2.1)` dari prefix bab dan field `SEQ Persamaan`. |
| `07-lampiran.md` | Lampiran pada struktur tesis. | Tujuh section; heading `Lampiran 1 Data Dictionary` dan `Lampiran 2 Kuesioner`; caption `Tabel 5.1 Kamus data lampiran` dengan field `SEQ Tabel`. |
| `08-campuran.md` | Tabel, gambar, dan blok kode dalam satu dokumen. | Satu tabel data, satu gambar, dan satu blok kode paragraf `SourceCode` (`in_table: false`); caption `Tabel 2.1 Hasil pengujian` dan `Gambar 2.1 Diagram kotak` dengan field `SEQ`. |

Dokumen `02-caption-prefix.md` memakai caption judul-saja. Prefix label dan
nomor di caption sumber ditolak dengan `CAPTION-TEXT-PREFIX` dan diuji terpisah
di `errors/caption-prefix.md`. Label Inggris `Table` diuji di
`errors/table-prefix-english.md`.

### Isi snapshot

Setiap snapshot memakai `schema_version: 1` dan memuat:

| Kunci | Isi |
| --- | --- |
| `document` | Snapshot korpus memakai path relatif terhadap `tools/parity/corpus/`; snapshot contoh nyata memakai path relatif terhadap akar repo. |
| `source_sha256` | SHA-256 berkas Markdown. |
| `build` | `{"status": "ok"}` atau status error beserta `exit_code`, `error_code`, dan pesan tanpa path sementara. |
| `docx_sha256` | SHA-256 DOCX hasil build, atau `null` bila build gagal. |
| `docx_file` | Nama berkas DOCX, atau `null` bila build gagal. |
| `paragraph_count` | Jumlah paragraf body, termasuk paragraf di dalam tabel. |
| `table_count` | Jumlah elemen `w:tbl` pada body. Blok kode menjadi paragraf `SourceCode` dengan `in_table: false`, bukan tabel. |
| `caption_count` | Jumlah paragraf bergaya `TableCaption` atau `ImageCaption`. |
| `captions` | Teks caption sesuai urutan dokumen. |
| `paragraphs` | Daftar paragraf body. |
| `sections` | Daftar `w:sectPr` sesuai urutan dokumen. |
| `footnotes` | Daftar catatan kaki selain footnote pemisah. |

Paragraf memuat `index`, `style`, `text`, `jc`, `spacing`, `ind`, `fields`, dan
`in_table`. `text` menggabungkan `w:t` dan `m:t` sesuai urutan dokumen sehingga
persamaan OMML ikut terbaca; `w:br` dan `w:cr` menjadi newline, dan tab pada run
menjadi karakter tab. Instruksi field tidak masuk ke `text`. `spacing` dan `ind`
adalah atribut OOXML apa adanya atau `null`. `fields` adalah instruksi field
dari `w:instrText` dan `w:fldSimple`, dengan spasi dirapatkan.

Section memuat `index`, `pgSz`, `pgMar`, `pgNumType`, `titlePg`, dan
`footer_references`; referensi footer memuat `type`, `id`, dan `target` part
yang sudah diselesaikan dari relationship `document.xml`. Footnotes memuat
`id`, `style`, dan `text`; id `0` dan `-1` dilewati karena footnote pemisah.
Snapshot error memakai bentuk yang sama; kunci yang bergantung pada DOCX
bernilai `null` atau daftar kosong.

### Kegagalan yang diharapkan

| Berkas | Kode | Alasan |
| --- | --- | --- |
| `tools/parity/corpus/docs/04-tanpa-heading-1.md` | `CFG-BODY-ORDER` | Dokumen tidak memiliki Heading 1, sehingga urutan `body` tidak terpenuhi. |
| `tools/parity/corpus/errors/caption-prefix.md` | `CAPTION-TEXT-PREFIX` | Caption sumber sudah memuat label dan nomor; judul wajib tanpa prefix. |
| `tools/parity/corpus/errors/table-prefix-english.md` | `CAPTION-TEXT-PREFIX` | Caption body memakai label dan nomor Inggris `Table 1.1`. |

Ketiganya dicatat di `snapshot.py` pada `EXPECTED_FAILURES`. Fixture
`errors/caption-prefix.md` dibangun agar filter `CAPTION-TEXT-PREFIX` teruji;
snapshot-nya tidak memiliki `docx_sha256`. Build yang tiba-tiba berhasil atau
gagal dengan kode lain membuat skrip berhenti dengan kode keluar 2.

### Batasan snapshot

- Tidak ada jumlah halaman: penghitungan memerlukan Word atau COM.
- Tidak ada pembacaan header; snapshot hanya menyimpan referensi footer.
- `table_count` hanya menghitung elemen `w:tbl`; blok kode adalah paragraf
  `SourceCode` dengan `in_table: false`.
- Hash DOCX terikat pada versi Pandoc, `reference.docx`, konfigurasi format,
  dan aset gambar; regenerasi harus memakai environment build yang sama.
- Snapshot tidak menyimpan run, font, border, atau lebar kolom.

### Menambah dokumen

1. Tambahkan `document.md` kecil di `tools/parity/corpus/docs/` dengan
   `report_name` unik dan aset berpath relatif di direktori yang sama.
2. Daftarkan kegagalan di `EXPECTED_FAILURES` bila dokumen menguji error.
3. Jalankan `uv run python tools/parity/corpus/snapshot.py`, periksa diff, lalu
   jalankan mode `--check`.
4. Perbarui tabel dokumen di halaman ini bila jumlah atau aturannya berubah.

## Prinsip test

Test yang baik memberi sinyal saat perilaku rusak dan tetap lulus saat kode
dirapikan. Pilih level test terendah yang masih menangkap risiko; test yang
lebih predictive lebih mahal karena memakai Pandoc, subprocess, atau pipeline.

- **Perilaku, bukan implementasi.** Assert hasil yang terlihat pemanggil, bukan
  nama helper atau urutan pemanggilan internal.
- **API publik.** Uji permukaan yang dijanjikan; helper privat diuji lewat
  efeknya kecuali itu satu-satunya seam menuju error path.
- **State, bukan interaksi.** Interaksi hanya diperiksa bila interaksi itu
  sendiri adalah kontrak, misalnya penulisan berkas atau subprocess.
- **Structure-insensitive.** Refactor internal tidak boleh memecahkan test;
  perubahan perilaku harus memecahkannya.
- **Deterministik dan terisolasi.** Waktu, locale, urutan acak, jaringan, dan
  state global tidak boleh menentukan hasil; test bisa berjalan sendiri.
- **Spesifik dan terbaca.** Satu test punya satu alasan utama gagal; nama
  menyatakan perilaku dan assertion menunjukkan nilai yang diharapkan.
- **DAMP over DRY.** Duplikasi kecil yang membuat skenario jelas dapat diterima.

## Layak dijadikan test

Gunakan daftar berikut sebagai saringan, bukan kewajiban. Satu perilaku cukup
diuji di level paling murah yang masih meyakinkan.

- **Kontrak publik dan perilaku pengguna.** Flag CLI, kode error domain,
  struktur DOCX, skema front matter, dan isi manifest.
- **Regresi.** Test harus gagal pada kode lama dan lulus pada perbaikan, tanpa
  bergantung pada detail perbaikan.
- **Boundary dan error path.** Input kosong, XML hilang, nilai negatif, tipe
  salah, dan batas ukuran; assert kode error domain, bukan sekadar exception.
- **Invariant data dan format.** Urutan elemen OOXML, field daftar isi, target
  relationship, dan hash manifest; tulis invariant yang dilindungi.
- **Idempotency.** Operasi dua kali harus menghasilkan keadaan yang sama.
- **Integrasi boundary eksternal.** Satu test pada Pandoc, filesystem nyata,
  atau subprocess lebih bernilai daripada banyak unit yang memalsukan semua.
- **Trust dan security boundary.** Kode pipeline hanya berasal dari package,
  input pengguna tidak dieksekusi, dan path tidak keluar dari direktori izin.
- **Golden output bila output adalah produk.** DOCX dan PPTX adalah produk
  pengguna; bekukan invariant penting, bukan seluruh byte berkas.

## Anti-pola

Tidak semua pola di bawah ini salah. Beberapa tetap sah bila ada alasan
eksplisit dan biaya perawatannya diterima. Periksa dulu apakah ada alternatif
yang lebih tepat sebelum menambah test.

| Pola | Alasan | Alternatif yang lebih baik |
| --- | --- | --- |
| Test yang mengunci bug | Test menuliskan perilaku lama sebagai expected, atau diubah agar mengikuti bug. Regresi seperti ini tidak akan menangkap bug yang sama di kemudian hari. | Tulis expected dari kontrak atau spesifikasi. Untuk test regresi, kembalikan perbaikan sementara dan pastikan test gagal, lalu pulihkan. |
| Test yang tidak menguji apa pun | Tidak ada assertion, `assert True`, tautologi, expected dihitung dengan rumus yang sama dengan implementasi, atau test yang hanya memeriksa keberadaan nama. Test seperti ini tidak bisa gagal saat perilaku rusak. | Assert nilai expected independen, invariant, atau efek yang terlihat pemanggil. Buat test gagal secara sengaja pada implementasi rusak sebelum mengandalkannya. |
| Over-mock | Mock yang terlalu banyak membuat unit yang diuji tidak benar-benar berjalan; test hanya memeriksa koreografi mock. | Mock hanya boundary eksternal; biarkan kolaborator internal berjalan nyata. Utamakan fake di atas mock. |
| Detail privat dan Fragile Test | Nama helper, urutan pemanggilan internal, urutan atribut XML, atau snapshot seluruh output berubah saat refactor yang aman. | Assert efek yang terlihat publik atau invariant yang stabil; normalisasi bagian yang tidak relevan. |
| Duplikasi test di level lain | Perilaku yang sama diuji unit dan integration menambah waktu serta perawatan ganda. | Pilih satu level paling murah yang masih meyakinkan; simpan test integration tipis bila perlu. |
| Snapshot seluruh output tanpa invariant | Perubahan format yang tidak penting memecahkan test, dan diff besar jarang dibaca serius. | Assert field, elemen, atau hash kanonis tertentu yang punya alasan jelas. |
| Test environment-specific | Locale mesin, versi Word, path absolut, atau urutan filesystem membuat hasil berubah tanpa perilaku rusak. | Normalisasi input, pakai `tmp_path`, tandai marker, dan uji invariant yang stabil. |
| Menguji stdlib atau framework | Python, pytest, lxml, dan zipfile sudah punya test sendiri. Test duplikat menambah biaya tanpa menambah keyakinan. | Uji perilaku repo di boundary: adapter, validasi, dan pemetaan error. |
| Getter dan delegasi trivial | Method yang hanya mengembalikan field atau meneruskan argumen tidak punya keputusan untuk diuji. | Uji di pemanggil yang memakai nilai itu, atau saat getter mulai punya logika. |
| Dead code atau API yang sudah dihapus | Menguji perilaku kode mati membuat kode itu tetap dipertahankan. Pengecualian: test kontrak ketiadaan API justru menjaga penghapusan. | Hapus test yang mengeksekusi kode mati. Pertahankan test yang memastikan nama lama tidak muncul lagi. |

Gejala yang perlu diperiksa, bukan vonis: Fragile Test, Assertion Roulette atau
Eager Test, Obscure Test atau Mystery Guest, Erratic Test, Slow Tests, dan Test
Code Duplication. Perbaiki gejala yang membuat sinyal test menyesatkan; jangan
menghapus test hanya karena bentuknya terlihat tidak rapi.

## Parametrize

Parameterized test dipakai bila satu perilaku punya beberapa kelas input, bukan
variasi kosmetik. Bedakan batas dan error path: minimum, maksimum, kosong,
hilang, tipe salah, dan di luar rentang. Jangan menduplikasi path yang sudah
diuji; kasus dengan assertion atau setup berbeda menjadi test tersendiri. Beri
id yang terbaca dan jangan memaksa matriks besar untuk perilaku tak
berhubungan. Contoh: `tests/docx/test_package_sections.py` memakai parameter
untuk peran section, jumlah `sectPr`, dan footer. Lihat
[pytest parametrize](references.md#registry).

## Mocking

Mock memotong boundary yang mahal atau tidak deterministik, bukan mengganti
kolaborator internal. Boundary yang biasa dimock atau difake: Pandoc,
filesystem untuk kegagalan yang sulit dibuat nyata, serta waktu, jaringan, dan
environment variable.

- Mock di seam yang dimiliki repo, misalnya pemanggil proses. Assert kontrak
  seam, bukan urutan pemanggilan helper internal.
- Jangan memock value object, dataclass, atau struktur data sederhana.
- Interaction assertion sah bila interaksi itu sendiri adalah kontrak, misalnya
  memastikan pipeline tidak memanggil shell.
- Jika satu test butuh banyak mock untuk berjalan, level test atau desain seam
  perlu dipertanyakan. Fake lebih baik daripada mock bila perilaku yang ditiru
  sederhana. `tests/docx/test_image_assets.py` memakai berkas gambar nyata dan
  fake pembaca untuk menguji path, struktur gambar, dan kegagalan validasi.

## Golden dan snapshot

Golden test cocok ketika output adalah produk dan detail kecilnya penting,
misalnya DOCX atau PPTX. Golden tidak menggantikan invariant yang tidak
dipahami; snapshot besar tanpa daftar invariant hanya memindahkan kebingungan
ke diff.

- Normalisasi timestamp, path absolut, metadata, urutan zip, dan prefix
  namespace yang tidak bermakna.
- Assert invariant tertentu: jumlah field daftar isi, instruksi field, style
  paragraf, jumlah halaman, ukuran halaman, teks kunci, dan target relationship.
- Gunakan fixture kecil dan jelaskan alasan setiap hash. Hash berguna untuk
  idempotency atau canonical XML, tetapi hash tanpa penjelasan tidak memberi
  tahu apa yang dilindungi.
- Perbarui fixture hanya setelah memahami penyebab perubahan. Jangan regenerate
  golden agar test hijau tanpa memeriksa output.
- Test tidak membandingkan byte ZIP mentah. Untuk DOCX, bandingkan part yang
  relevan atau hash c14n seperti golden yang sudah ada.
- Jangan menambahkan marker Word atau Windows; AutoOffice tidak memakai COM.

`tests/docx/test_package_roundtrip.py` menguji invariant, bukan menyalin XML;
fixture di `tests/fixtures/golden/` sudah dinormalisasi.

## Coverage dan mutation

Coverage adalah diagnostik, bukan target. Ambang dan exclusion yang mengikat
ada di [kontrak coverage](../contracts/coverage.md); kebijakan gate dijelaskan
di [quality-gates.md](quality-gates.md). `tools/quality/check_coverage.py`
membaca `.coverage` dan menerapkan kebijakan itu. Flag yang tersedia:
`--format {text,json}`, `--coverage-file PATH`, `--root ROOT`, dan `--list`.
`--list` mencetak aturan kebijakan tanpa membaca data; skrip keluar 1 bila
kebijakan gagal dan 2 bila data tidak ada atau tidak dapat dianalisis.

- Gunakan coverage untuk melihat error path dan cabang yang terlewat, terutama
  di modul berisiko tinggi.
- Jangan mengejar persentase dengan test tanpa assertion. File dengan coverage
  100 persen tetap bisa punya test yang tidak mungkin gagal.
- Pengecualian seperti `if TYPE_CHECKING`, platform-specific branch, dan kode
  defensif perlu dikecualikan secara sadar dan terdaftar di kontrak.
- Mutation testing manual dan batas verifikasi visual ada di
  [quality.md](quality.md); keduanya bukan langkah gate default.

## Memeriksa test baru

Kebijakan kualitas test yang mengikat ada di
[kontrak test quality](../contracts/test-quality.md). Sebelum menambah test,
pastikan kontrak dan risikonya jelas: kontrak apa yang dilindungi, bug pengguna
apa yang dicegah, apakah test bisa lulus saat perilaku rusak, apakah refactor
aman memecahkannya, dan apakah sudah ada test di level lebih tepat.

Langkah pemeriksaan:

1. Tulis test dari kontrak, bukan dari implementasi saat ini.
2. Buktikan test bisa gagal: untuk regresi, kembalikan perbaikan sementara dan
   pastikan test gagal; untuk test baru, rusak implementasi secara lokal bila
   perlu, lalu pulihkan.
3. Jalankan test target dan periksa nama, assertion, serta pesan gagal tanpa
   membuka implementasi.
4. Jalankan `uv run python tools/quality/check_tests.py tests`. Checker menerima
   path posisional dan default `tests/`; ia menolak test tanpa assertion
   perilaku, `assert True` atau tautologi, `time.sleep`, akses network langsung,
   penulisan di luar `tmp_path`, dan skip tanpa alasan. Exit 1 bila ada temuan.
5. Jalankan `uv run python tools/quality/check_coverage.py` setelah suite.
   Checker menerapkan ambang kontrak pada data `.coverage`; detail flag dan
   exit code ada di [Coverage dan mutation](#coverage-dan-mutation).
6. Review: nama menyatakan perilaku; assertion memeriksa hasil yang terlihat
   pemanggil; tidak bergantung pada urutan, waktu, jaringan, atau state global;
   fixture minimal; boundary memakai kode error spesifik; mock hanya di boundary
   eksternal; golden punya invariant dan alasan hash; tidak menduplikasi test.

Subaturan Ruff `PT010` sampai `PT028` yang dipilih di `pyproject.toml`
dijalankan lewat `ruff check`: `pytest.raises` wajib menyebut tipe, exception
yang terlalu luas wajib memakai `match=`, blok raises berisi satu statement,
`parametrize` tidak duplikat dan tidak memakai default, assertion tidak
digabung, dan fixture yang hanya perlu aktif memakai `usefixtures`. Detail gate
ada di [quality-gates.md](quality-gates.md).

## Fixture dan fake

| Lokasi | Kegunaan |
| --- | --- |
| `tests/conftest.py` | Konfigurasi pytest bersama. |
| `tests/cli/test_cli.py` | Deck contoh dan aset CLI. |
| `tests/_helpers/paths.py` | Path repo yang tidak bergantung cwd. |
| `tests/fixtures/golden/` | Fixture DOCX untuk pemeriksaan struktur. |
| `tests/formats/fixtures/` | `document.md`, `reference.docx`, `terms.txt`, CSL, dan bibliografi per format. |
| `tests/deck/slides/` | Fake Drive, Slides, dan Sheets tanpa transport HTTP. |
| `tests/fixtures/google/` | Deck fixture untuk pengujian Google. |

Aturan yang ditegakkan checker dan review: tidak ada network atau panggilan
Google live di unit test; setiap test punya assertion perilaku, bukan
`assert True`; penulisan berkas hanya di `tmp_path` atau fixture turunannya;
golden membandingkan invariant, bukan seluruh byte output. Bersihkan artefak di
akhir test; jangan memakai `sleep`, tunggu kondisi eksplisit; assertion error
memeriksa tipe dan pesan kunci, bukan seluruh teks.

Test validasi gambar di `tests/docx/test_image_assets.py` memakai berkas PNG
dan JPEG valid lengkap serta fake pembaca untuk menguji path, struktur, dan
`DOCX-ASSET`. Test deck memakai gambar di `figures/out/`; build tidak
memerlukan Java atau environment PlantUML.

## Marker

`pytest.ini` mendaftarkan `unit`, `integration`, `packaging`, dan `slow` dengan
`--strict-markers`. `addopts` default melewati marker `slow` dan memakai `-rs`
agar alasan skip terlihat. Pandoc wajib untuk seluruh suite; tidak ada marker
khusus Pandoc dan tidak ada skip karena Pandoc atau filter. Sesi berhenti di
awal bila `pandoc` tidak ditemukan, sehingga kegagalan prasyarat terlihat jelas
alih-alih menjadi skip. Tidak ada marker Word, Windows, atau COM.

## Batas offline

- Tidak ada Word, PowerPoint, COM, `pywin32`, atau konversi PDF.
- Field caption memakai cache build; TOC diperbarui dengan Ctrl+A lalu F9,
  sedangkan daftar tabel/gambar/persamaan memerlukan References > Update Table
  (`TablesOfFigures.Update`).
- PlantUML dan matplotlib adalah alat authoring di luar engine; build tidak
  memerlukan Java atau PlantUML. Gambar divalidasi sebagai PNG/JPEG sebelum
  Pandoc/render, bukan dirender saat build.
