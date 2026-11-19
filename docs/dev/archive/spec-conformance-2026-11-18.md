Status: historis. Audit read-only pada basis `639cc20`, sebelum cutover
(`docx_next` → `docx`). Sebagian besar temuan sudah ditutup di `main`;
halaman ini disimpan sebagai jejak, bukan acuan aktif.

Sudah ditutup di `main`: T1–T3, K1–K2, C6–C9, C11, D1, D3, D5, P1–P2.
Ditutup setelah arsip: C3 (nama kasus dan penolakan penerapan kedua),
C4 (exit code filter di lane 1.1), C10 (rujukan gate di ADR 0024). Perbaikan
ada di commit perbaikan C3, C4, C10 pada branch ini; isi laporan di bawah
tidak diubah.

# Laporan Kesuaian Spec Engine DOCX

- Status: audit read-only; bukan gate rilis dan tidak mengubah kode.
- Basis: `main` di `639cc20` (`merge: wave2/terms`), worktree `C:/dev/apps/autooffice-spec-audit`.
- Lingkup: `src/autooffice/docx_next/**`, kontrak DOCX/CLI, kontrak lane Wave 1–2, contoh, dan korpus parity.
- Metode: baca berkas, `grep`, `check_contracts`, `check_lane_contracts`, `check_filter_contract`, `check_docs`, dan probe Python read-only. Tidak ada build yang menulis ke `examples/**`.
- Catatan path: `filter/...`, `config/...`, `engine/...`, `package/...`, dan `contracts/...` relatif ke `src/autooffice/docx_next/`; path lain ditulis relatif akar repo.
- Catatan branch: worktree `autooffice-caption-config` pada branch `config/caption-labels` masih di HEAD `639cc20` dengan perubahan belum di-commit. Temuan bertanda "sedang diperbaiki" merujuk snapshot worktree itu, bukan commit yang sudah merge.

## Ringkasan

| Kategori | High | Medium | Low | Total |
| --- | ---: | ---: | ---: | ---: |
| 1. Teks dokumen hardcoded | 3 | 1 | 0 | 4 |
| 2. Kunci konfigurasi | 3 | 3 | 0 | 6 |
| 3. Kontrak vs kode | 3 | 7 | 2 | 12 |
| 4. CLI dan flag | 0 | 2 | 3 | 5 |
| 5. Path dan reference | 1 | 1 | 1 | 3 |
| 6. Contoh dan korpus | 1 | 3 | 1 | 5 |
| **Total** | **11** | **17** | **7** | **35** |

Lima temuan paling berbahaya:

1. **D4** — branch `config/caption-labels` mewajibkan `captions.table.label`, `captions.figure.label`, dan `titles.toc`, tetapi tidak ada contoh/korpus yang memuatnya. Merge akan menggagalkan semua build contoh.
2. **T1 + K2** — label dan separator caption selalu memakai nilai in-code `Tabel`/`Gambar`; map `captions` yang didukung filter ditolak schema sehingga teks caption tidak bisa berasal dari `document.md`.
3. **K3** — default `toc` berbeda: schema `False`, filter `True`; dokumen tanpa kunci `toc` tetap mendapat TOC.
4. **C7** — perintah Pandoc engine baru tidak memuat `--citeproc`; sitasi dan daftar pustaka tidak dirender.
5. **C8** — filter `frontmatter` masih no-op dan pipeline hanya memakai role `body`; marker `<!-- section-break -->` di semua contoh tidak menghasilkan section cover/front/body.

## 1. Teks Dokumen Hardcoded

| # | Temuan | Bukti (file:baris) | Dampak | Severity | Usulan perbaikan |
| --- | --- | --- | --- | --- | --- |
| T1 | Label dan separator caption punya fallback in-code `_DEFAULT_LABELS` dan `_DEFAULT_SEPARATOR`; produksi selalu menulis `Tabel`/`Gambar`. | `filter/captions.py:27-28,53-55,63-66,93-95`; `config/schema.py:110-116` | Teks caption tidak berasal dari `document.md`; nilai `captions.table.label` dan `captions.figure.label` tidak dapat dipakai lewat CLI karena schema menolak map. | high | Hapus fallback, wajibkan label di schema, teruskan metadata apa adanya, dan perbarui lane 2.1. Sedang diperbaiki di branch `config/caption-labels` (belum commit). |
| T2 | Judul dan identifier daftar ditulis tetap di `CATEGORIES`: `DAFTAR TABEL`, `DAFTAR GAMBAR`, `DAFTAR PERSAMAAN`, `DAFTAR LAMPIRAN`; tidak ada kunci `titles` di schema. | `filter/lists.py:41-63`; `config/schema.py:24-34` | Judul daftar tidak dapat diubah dari `document.md`; `Persamaan` dan `Lampiran` juga terkunci sebagai identifier field `TC` dan `TOC \f`. | high | Tambahkan `titles.{toc,tables,figures,equations,appendices}` ke schema dan filter; jangan simpan judul di kode. Sedang diperbaiki di branch `config/caption-labels` (kode; dokumen lane dan contoh belum). |
| T3 | Judul daftar isi default `DAFTAR ISI` hardcoded; filter membaca `toc-title`, tetapi schema menolak kunci itu. | `filter/toc.py:21-22,56-60`; `config/schema.py:36-60,144-149` | Dokumen tanpa kunci memakai judul hardcoded; dokumen yang menulis `toc-title` gagal `CONFIG-UNKNOWN-KEY`. | high | Pakai `titles.toc` dari schema, hapus `DEFAULT_TITLE`, dan perbarui lane 2.2. Sedang diperbaiki di branch `config/caption-labels`. |
| T4 | Deteksi lampiran memakai regex `^Lampiran\s+\d+` dan identifier `Lampiran`; label lain tidak dikenali. | `filter/lists.py:24,62,208-221` | Jika judul lampiran dilokalkan atau diubah, daftar lampiran kosong tanpa error. | medium | Turunkan prefix lampiran dari konfigurasi label/judul; tambahkan uji label non-`Lampiran`. |

## 2. Kunci Konfigurasi

| # | Temuan | Bukti (file:baris) | Dampak | Severity | Usulan perbaikan |
| --- | --- | --- | --- | --- | --- |
| K1 | Filter membaca `toc-title`; `ALLOWED_FRONT_MATTER_KEYS` tidak memuatnya. | `filter/toc.py:22,56-60`; `config/schema.py:36-60,144-149` | Fitur judul TOC dari `document.md` tidak dapat dicapai lewat pipeline; muncul `CONFIG-UNKNOWN-KEY`. | high | Ganti ke `titles.toc` di schema dan filter; tambahkan kasus end-to-end pipeline. Sedang diperbaiki di branch `config/caption-labels`. |
| K2 | Filter menerima map `captions` (`table.label`, `figure.label`, `separator`), schema hanya menerima boolean atau `on`/`off`; pipeline juga menulis `--metadata=captions=true` atau `false` yang berpotensi menimpa map. | `filter/captions.py:84-96,112-122`; `config/schema.py:110-116`; `engine/pipeline.py:110-120` | Label dan separator kustom tidak bisa dipakai dari `document.md`; kasus kontrak `caption_label_comes_from_config` hanya lolos saat filter dipanggil langsung, bukan lewat CLI. | high | Validasi map di schema dan teruskan metadata utuh; hapus override boolean di `build_pandoc_command`. Sedang diperbaiki di branch `config/caption-labels`. |
| K3 | Default `toc` berbeda: `DocumentConfig.toc=False`, sedangkan `filter/toc.py` memakai default `True`. | `config/schema.py:80,163`; `filter/toc.py:46` | Dokumen tanpa kunci `toc` tetap mendapat TOC sebelum Header pertama; perilaku berbeda dari kontrak config dan menambah halaman pada dokumen yang tidak meminta TOC. | high | Tetapkan satu default; jika `true`, ubah schema dan dokumen; jika `false`, ubah filter. Tambahkan test pipeline tanpa `toc`. Sedang diperbaiki: branch mengubah default schema menjadi `true`. |
| K4 | `lists` divalidasi sebagai mapping atau daftar, tetapi filter `lists` membuang context (`del context`) dan hanya bereaksi pada marker. | `config/schema.py:126-139,162`; `filter/lists.py:77-79` | `lists: {tables: false}` atau daftar kategori tidak berpengaruh; pengguna tidak bisa mematikan atau memilih daftar dari front matter. | medium | Baca `lists` di filter dan hormati kategori nonaktif, atau hapus kunci dari schema sampai diimplementasikan. |
| K5 | `heading_numbering`, `pagination`, dan `tables` divalidasi tetapi tidak dibaca di `docx_next` selain schema. | `config/schema.py:24-34,64-66,152-164`; grep `src/autooffice/docx_next` tidak menemukan konsumen lain | Setelan dokumen tampak diterima tetapi tidak mengubah output; kontrak `docs/contracts/docx.md:40-45` menjanjikan numbering dan page number. | medium | Hubungkan ke package/filter atau tolak nilainya sebagai belum didukung; jangan validasi lalu diamkan. |
| K6 | Default `glossary` di schema `None`, tetapi pipeline otomatis memuat `terms.txt` di samping `document.md` bila ada. | `config/schema.py:74,153`; `engine/pipeline.py:45,198-211` | Dokumen tanpa kunci `glossary` tetap dapat berubah karena `terms.txt` yang tidak diminta; berbeda dari `--terms` opt-in di `docs/contracts/cli.md:78`. | medium | Samakan kontrak: wajibkan kunci `glossary` atau dokumentasikan auto-discovery; tambahkan test tanpa kunci dan tanpa berkas. |

## 3. Kontrak vs Kode

| # | Temuan | Bukti (file:baris) | Dampak | Severity | Usulan perbaikan |
| --- | --- | --- | --- | --- | --- |
| C1 | Lane 2.1 menyatakan "tidak ada label cadangan in-code", tetapi `_DEFAULT_LABELS` ada dan dipakai. | `docs/dev/lanes/2.1-captions.md:34`; `filter/captions.py:27,53-55,63-66` | Kontrak lane memberi jaminan yang salah; reviewer mengira label hanya dari config. | high | Perbaiki kode dan dokumen lane dalam commit yang sama. Kode sedang diperbaiki di branch `config/caption-labels`; dokumen lane belum berubah. |
| C2 | Lane 2.1 menyatakan label yang tidak ada di config menghasilkan `CAPTION-CONFIG`; kode mengembalikan default untuk label yang hilang. | `docs/dev/lanes/2.1-captions.md:42`; `filter/captions.py:63-66,89-96` | Konfigurasi tidak lengkap diterima diam-diam, bukan gagal; bertentangan dengan mode error yang dijanjikan. | medium | Tolak label hilang atau perbaiki tabel error lane; tambahkan kasus negatif. Sedang diperbaiki di branch `config/caption-labels` (kode). |
| C3 | Kasus kontrak `caption_written_once_on_repeat` hanya menjalankan filter sekali; penerapan kedua melempar `CAPTION-TEXT-PREFIX`. | `contracts/captions.py:142-146`; `filter/captions.py:204-210` | Nama kasus dan klaim "on repeat" menyesatkan; filter caption tidak idempoten. | medium | Ganti nama kasus atau buat filter idempoten; uji dua kali terpisah. |
| C4 | Lane 1.1 menulis error filter exit 1, implementasi `main` mengembalikan 2. | `docs/dev/lanes/1.1-filter-skeleton.md:41-44`; `filter/__main__.py:79,90-98` | Otomasi yang mengandalkan exit code 1 tidak mengenali kegagalan filter. | medium | Samakan dokumen dan kontrak exit code; tambahkan test exit code. |
| C5 | Lane 1.1 dan 1.2 masih menyatakan kontrak `implemented=False`/placeholder, padahal `implemented=True` dan kasusnya nyata. | `docs/dev/lanes/1.1-filter-skeleton.md:13-14`; `docs/dev/lanes/1.2-package-layer.md:12-13`; `contracts/skeleton.py:131`; `contracts/package.py:190` | Status lane menyesatkan; pembaca mengira belum ada implementasi. | low | Perbarui status lane dan indeks `docs/dev/lanes/README.md`. |
| C6 | Lane 1.5 menjanjikan `output.bytes`, ukuran, daftar artefak, dan verifikasi hash sebelum sukses; manifest hanya memuat path dan sha256, dan pipeline tidak memanggil `verify_manifest`. | `docs/dev/lanes/1.5-manifest.md:8,22,28,36`; `engine/manifest.py:42-43,198-211,215`; `engine/pipeline.py:304-311` | Klaim kontrak tidak dapat diverifikasi; output dapat berubah setelah hash dihitung tanpa pemeriksaan ulang. | medium | Tambahkan field bila dijanjikan atau koreksi lane; panggil `verify_manifest` sebelum menyatakan sukses. |
| C7 | Kontrak DOCX menyatakan `--citeproc` tetap dipakai; perintah Pandoc engine baru tidak memuat `--citeproc`. | `docs/contracts/docx.md:34`; `engine/pipeline.py:114-124`; probe `build_pandoc_command` | Sitasi `[@...]` tidak dirender dan daftar pustaka tidak dibuat untuk dokumen yang memakai `bibliography`. | high | Tambahkan `--citeproc` dan metadata CSL/bibliography; uji build contoh bertanda sitasi. |
| C8 | Filter `frontmatter` masih no-op; pipeline hanya menerapkan role `body`, sedangkan package menuntut jumlah role sama dengan jumlah section. | `filter/frontmatter.py:1-13`; `engine/pipeline.py:46,298`; `package/sections.py:317-329`; `examples/thesis-single/document.md:55` | Marker `<!-- section-break -->` di semua contoh tidak diproses; engine next tidak menghasilkan cover/front/body/back section dan penomoran per peran. | high | Implementasikan front matter Wave 3.1 dan turunkan roles dari dokumen; sampai itu, jangan ekspos `--engine next` untuk contoh multi-section. |
| C9 | ADR 0024 dan kontrak menyatakan import `docx_next` dibatasi dan dijaga import-linter; `pyproject.toml` tidak punya kontrak untuk `docx_next`, dan `contracts/cli.py` mengimpor `autooffice.cli`. | `docs/decisions/0024-clean-room-docx-engine.md:40-43`; `docs/contracts/docx.md:123-126`; `contracts/cli.py:13-15`; `pyproject.toml:188-240` | Batas arsitektur tidak ditegakkan; subpaket kontrak dapat menarik CLI ke domain. | medium | Tambahkan kontrak forbidden `autooffice.docx_next` terhadap `autooffice.docx`, `deck`, `google`, `cli`; pindahkan test CLI keluar dari paket domain atau kecualikan `contracts/**` secara eksplisit. |
| C10 | ADR 0024 dan rencana clean room menyebut gate `reference-check`; `tools/quality/gate.py` tidak punya langkah itu. | `docs/decisions/0024-clean-room-docx-engine.md:44-48`; `docs/dev/clean-room-plan.md:117`; `tools/quality/gate.py:49-139` | Perubahan manual `reference.docx` tidak otomatis menggagalkan gate; klaim ADR tidak terpenuhi. | medium | Tambahkan `Step("reference-check", ...)` ke gate dan dokumentasikan di `quality-gates.md`. |
| C11 | Lane 1.3 menjamin `--out` tidak menimpa output lama bila build gagal; `package.save` menulis output sebelum `write_manifest`, dan kegagalan manifest tidak menghapus output. | `docs/dev/lanes/1.3-cli-engine.md:38`; `engine/pipeline.py:296-311`; `engine/manifest.py:9-11` | Build yang gagal di manifest tetap mengganti DOCX lama; jaminan lane tidak berlaku. | medium | Tulis manifest sebelum rename final atau pulihkan output lama; perbarui jaminan. |
| C12 | Rencana clean room masih menyatakan "belum ada kode yang diubah" dan Wave 2 memakai `SEQ`/`TOC \c`; implementasi memakai nomor literal dan `TC`/`TOC \f`. Dokumen user juga menyatakan `toc` front matter ditolak. | `docs/dev/clean-room-plan.md:1-4,124-126`; `filter/lists.py:1-11,269`; `docs/user/document-format.md:113-114`; `config/schema.py:24-34` | Pembaca mendapat mekanisme yang sudah tidak dipakai dan status yang salah. | low | Perbarui rencana dan dokumen user saat Wave 2/3 selesai; tandai bagian historis. |

## 4. CLI dan Flag

| # | Temuan | Bukti (file:baris) | Dampak | Severity | Usulan perbaikan |
| --- | --- | --- | --- | --- | --- |
| L1 | `--terms` didokumentasikan untuk semua `.md`, tetapi CLI menolaknya untuk `--engine next`; engine next selalu membaca `terms.txt` default. | `docs/contracts/cli.md:78`; `docs/contracts/docx.md:54-58`; `src/autooffice/cli/main.py:325-330`; `engine/pipeline.py:45,198-211` | Pengguna engine next yang mengikuti kontrak mendapat `CLI-FLAG`; perilaku terms berbeda dari dokumentasi. | medium | Dokumentasikan pengecualian engine next atau terima `--terms` sebagai alias `glossary`; samakan dengan auto-discovery. |
| L2 | `--keep` didokumentasikan `.md` tetapi hanya sah dengan engine next; `--keep-intermediate` didokumentasikan legacy tetapi ikut mempertahankan intermediate engine next. | `docs/contracts/cli.md:80-81`; `src/autooffice/cli/main.py:170,311-316` | Kombinasi flag yang tampak sah gagal, dan flag legacy tetap bekerja di engine baru. | low | Perjelas tabel flag per engine dan tolak `--keep-intermediate` untuk next atau dokumentasikan sebagai alias. |
| L3 | Kode error `CLI-USAGE` tercantum di kontrak dan lane 1.3, tetapi tidak pernah dilempar; argparse hanya keluar 2. | `contracts/cli.py:110-116`; `docs/dev/lanes/1.3-cli-engine.md:52`; `src/autooffice/cli/main.py:126-159` tidak memuat `CLI-USAGE` | Kontrak error tidak lengkap; pengguna tidak pernah melihat kode yang dijanjikan. | low | Tambahkan handler argparse yang memetakan usage error ke `CLI-USAGE` atau hapus dari kontrak. |
| L4 | Kontrak menyatakan intermediate dan workspace tetap di samping dokumen sumber saat `--out` dipakai; kode menaruh intermediate di direktori output. | `docs/contracts/cli.md:98-99`; `src/autooffice/cli/next_engine.py:147-149`; `engine/pipeline.py:278` | Lokasi intermediate berbeda dari dokumentasi; `--out` juga memindahkan intermediate. | medium | Hitung intermediate dari `source.parent` atau perbaiki kontrak. |
| L5 | Dokumen CLI pengguna tidak memuat `--engine` dan `--keep`; tabel flag hanya menyebut `--terms` dan `--keep-intermediate`. | `docs/user/cli.md:66-71`; `src/autooffice/cli/main.py:60-89` | Pengguna tidak tahu cara memilih engine clean room atau mempertahankan intermediate. | low | Tambahkan flag dan catatan transisi sampai cutover. |

## 5. Path dan Reference

| # | Temuan | Bukti (file:baris) | Dampak | Severity | Usulan perbaikan |
| --- | --- | --- | --- | --- | --- |
| P1 | Kontrak package mengarah ke `src/autooffice/docx/data/.../reference.docx` (hash `a4327905...`), bukan `docx_next/data` (hash `24b3df3f...`). | `contracts/package.py:31-34`; `config/resolve.py:19-21`; `sha256sum` kedua berkas | Kasus kontrak menguji reference lama; style baru seperti `ForeignTerm` dan `AbstractBody` tidak divalidasi, dan path hilang saat cutover. | high | Arahkan `REFERENCE` ke `docx_next/data/formats/undip-msi/reference.docx` dan tambahkan pemeriksaan hash. |
| P2 | Kontrak reference memverifikasi `tools/reference/reference.docx`; build default menulis ke sana; runtime membaca `docx_next/data`; tidak ada pemeriksaan kesetaraan. | `contracts/reference.py:20-25`; `tools/reference/build.py:43`; `config/resolve.py:19-21`; `docs/format/reference-catalog.md:4` | Reference yang diuji dan reference yang dipakai build bisa berbeda; drift tidak terdeteksi. | medium | Jadikan `docx_next/data` output build atau tambahkan langkah salin dan bandingkan hash di gate. |
| P3 | Dokumen dev aktif masih menunjuk `docx/data` atau `format.yaml` sebagai sumber: architecture, learn, spike. | `docs/dev/architecture.md:14`; `docs/dev/learn/00-start-here.md:99`; `docs/dev/spikes/package.md:29` | Pembaca baru mengikuti jalur lama yang tidak dipakai engine next. | low | Perbarui atau tandai historis; sisakan referensi lama hanya di arsip dan ADR. |

## 6. Contoh dan Korpus

| # | Temuan | Bukti (file:baris) | Dampak | Severity | Usulan perbaikan |
| --- | --- | --- | --- | --- | --- |
| D1 | Tidak ada contoh atau korpus yang menulis `captions`, `titles`, atau `glossary`; tidak ada marker `<!-- daftar-* -->`; snapshot tidak menguji teks daftar/caption dari config. | `examples/*/document.md:1-9`; `tools/parity/corpus/docs/*.md:1-9`; grep marker kosong | Jalur teks yang dijanjikan tidak teruji end-to-end; regresi label atau judul tidak tertangkap parity. | medium | Tambahkan satu contoh dengan semua kunci teks dan satu korpus dengan marker daftar/TOC. |
| D2 | Semua 13 dokumen masih memakai `structure` (kunci engine lama) dan tidak memakai `toc`, `lists`, `heading_numbering`, `pagination`, atau `tables`. | `examples/thesis-single/document.md:7`; `tools/parity/corpus/docs/01-tabel-header-only.md:7`; `config/schema.py:50`; grep tanpa konsumen `structure` | Kunci lama dipertahankan dan kunci baru tidak pernah dicoba; `structure` diterima tetapi diabaikan engine next. | medium | Hapus `structure` dari contoh dan schema metadata atau tandai legacy; tambahkan contoh kunci baru. |
| D3 | Tidak ada `terms.txt` di examples atau korpus; `05-footnote-istilah-asing.md` memakai istilah tetapi tidak punya glosarium, sehingga engine next tidak menghasilkan `ForeignTerm`. | `tools/parity/corpus/docs/05-footnote-istilah-asing.md:15-25`; tidak ada `examples/*/terms.txt` atau `tools/parity/corpus/docs/terms.txt` | Acceptance 2.5 dapat lulus tanpa membuktikan istilah; parity terms tidak bermakna. | medium | Tambahkan `terms.txt` dan blok `glossary` pada contoh 05; snapshot harus memeriksa style `ForeignTerm`. |
| D4 | Branch `config/caption-labels` membuat `captions.table.label`, `captions.figure.label`, dan `titles.toc` wajib; tidak ada contoh atau korpus yang memuatnya, dan diff branch belum memperbarui examples. | worktree `autooffice-caption-config` diff `config/schema.py` (`_caption_config`, `_titles`, `validate_front_matter`); `examples/*/document.md:1-9`; `tools/parity/corpus/docs/*.md:1-9` | Setelah merge, semua build contoh dan korpus gagal `CAPTION-CONFIG` atau `TOC-TITLE`; ini merge blocker. Branch juga menambah 3 kasus kontrak (8 menjadi 11) tanpa memperbarui Matriks kasus lane 2.1, sehingga `check_contracts` gagal. | high | Perbarui semua examples dan korpus dengan `captions` dan `titles` atau beri default yang aman, lalu sinkronkan lane 2.1. Sedang diperbaiki di branch `config/caption-labels`. |
| D5 | `04-tanpa-heading-1.md` masih mengharapkan error engine lama `CFG-BODY-ORDER`; engine next tidak memvalidasi urutan struktur. | `tools/parity/corpus/docs/04-tanpa-heading-1.md:12-13`; `config/schema.py` tidak memuat validasi urutan; `filter/frontmatter.py:11-13` | Ekspektasi korpus tidak berlaku untuk engine next; dokumentasi parity menyesatkan. | low | Tandai sebagai fixture legacy atau pindahkan ke jalur validasi baru. |

## Yang Sudah Sesuai

- Path produksi `config/resolve.py:19-21` sudah menunjuk `docx_next/data/formats`; tidak ada sisa `docx/data` di kode produksi `docx_next`.
- Entry point `autooffice-pandoc-filter` di `pyproject.toml:39` cocok dengan kontrak `contracts/cli.py:18-19` dan terpasang sebagai `autooffice.docx_next.filter.__main__:main`.
- Tidak ada literal `Pustaka` atau `DAFTAR PUSTAKA` di `src/autooffice/docx_next/**`.
- Nilai `--engine` dan validasi `--keep` untuk engine next sesuai lane 1.3 dan kontrak CLI.

## Verifikasi

- `uv run python tools/quality/check_contracts.py`: 10 kontrak, 71 kasus, 0 pelanggaran.
- `uv run python tools/quality/check_lane_contracts.py`: 13 kontrak, 96 baris matriks, 0 pelanggaran.
- `uv run python tools/quality/check_filter_contract.py`: 9 berkas, 0 pelanggaran.
- `uv run python tools/quality/check_docs.py`: 151 dokumen, 1006 tautan, 0 tautan relatif rusak. Checker mencetak `Broken: 1` dengan satu-satunya temuan `docs/dev/spec-conformance.md:0: halaman tidak terjangkau dari docs/README.md`; laporan ini sengaja belum ditautkan sesuai instruksi, sehingga penautan saat merge akan menghapus temuan itu.
- Probe read-only: schema menolak `toc-title` dengan `CONFIG-UNKNOWN-KEY`, menolak map `captions` dengan `CONFIG-TYPE`, filter TOC menyisipkan field tanpa metadata `toc`, filter caption melempar `CAPTION-TEXT-PREFIX` pada penerapan kedua, `build_pandoc_command` tidak memuat `--citeproc`, dan intermediate `--out` berada di direktori output.
- Tidak dijalankan: `pytest` penuh dan `tools/quality/gate.py`; keduanya bukan syarat audit ini dan tidak menambah bukti untuk temuan di atas.
