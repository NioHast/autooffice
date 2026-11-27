# Quality Gates

Halaman ini mencatat gate lokal AutoOffice, urutan eksekusinya, dan batas
offline-nya. Wrapper lama `scripts/check.ps1` sudah dihapus;
`tools/quality/gate.py` adalah satu-satunya gate, seperti dijelaskan di
[testing.md](testing.md).

## Daftar Isi

- [Prinsip](#prinsip)
- [Perintah](#perintah)
- [Langkah gate](#langkah-gate)
- [Checker dokumentasi](#checker-dokumentasi)
- [Checker kualitas test](#checker-kualitas-test)
- [Gate final](#gate-final)
- [Rujukan](#rujukan)

## Prinsip

- Gate dijalankan lokal; tidak ada GitHub Actions dan tidak ada merge yang
  bergantung pada CI.
- Gate tidak memanggil Google API live atau jaringan. Tidak ada Word,
  PowerPoint, atau COM yang dipanggil.
- Setiap langkah read-only terhadap repo. Output build, coverage HTML, dan
  cache ditulis di luar jalur yang di-track atau diabaikan Git.
- Gate berhenti pada kegagalan pertama kecuali `--keep-going` diberikan.
- Coverage dihitung untuk `src/autooffice` dengan kebijakan berbasis risiko:
  global line+branch minimal 90%, modul kritis 100%, adapter minimal 85%,
  sesuai [kontrak coverage](../contracts/coverage.md).
- Gate lokal tidak menjalankan render PlantUML nyata; test renderer memakai
  fake. Gate final yang membangun contoh berdiagram memerlukan PlantUML dan
  Java 21, tanpa Node.js, Chromium, atau Graphviz. Deck memakai
  `AUTOOFFICE_PLANTUML`/`AUTOOFFICE_JAVA` tanpa fallback `PATH`.

## Perintah

```bash
uv run python tools/quality/gate.py
uv run python tools/quality/gate.py --list
uv run python tools/quality/gate.py --dry-run
uv run python tools/quality/gate.py --dry-run lock no-legacy
uv run python tools/quality/gate.py lint types tests
uv run python tools/quality/gate.py --keep-going docs test-quality
```

`--list` mencetak nama dan deskripsi langkah. `--dry-run` mencetak perintah
tanpa menjalankannya. Nama langkah yang tidak dikenal ditolak dengan exit 2.

## Langkah gate

<!-- generated: gate-steps -->
| Nama | Perintah | Tujuan |
| --- | --- | --- |
| `format` | `uv run ruff format --check .` | Ruff format check tanpa menulis berkas |
| `lint` | `uv run ruff check .` | Ruff lint untuk seluruh repo |
| `types` | `uv run mypy src/autooffice` | Mypy untuk paket AutoOffice |
| `imports` | `uv run lint-imports` | Import contracts via lint-imports |
| `gen-docs` | `uv run python tools/quality/gen_docs.py --check` | Pemeriksa blok tabel dokumentasi hasil generator |
| `doc-refs` | `uv run python tools/quality/check_doc_refs.py` | Pemeriksa path repo dan kode error pada dokumentasi |
| `removed-features` | `uv run python tools/quality/check_removed_features.py` | Pemeriksa import, path, istilah dokumen, dan konfigurasi fitur yang dihapus |
| `deck-template` | `uv run python tools/quality/check_deck_template.py` | Pemeriksa spec dan kedua template PPTX deck v2 tanpa pytest |
| `deck-corpus` | `uv run python tools/quality/check_deck_corpus.py` | Build setiap artefak dua kali dan bandingkan hash dengan baseline |
| `tests` | `uv run pytest -q --cov=autooffice --cov-branch --cov-fail-under=90` | Pytest dengan coverage line dan branch |
| `coverage-policy` | `uv run python tools/quality/check_coverage.py` | Kebijakan coverage berbasis risiko: global 90, kritis 100, adapter 85 |
| `lock` | `uv lock --check` | Pastikan uv.lock mutakhir tanpa menulis |
| `docs` | `uv run python tools/quality/check_docs.py` | Docs checker read-only |
| `test-quality` | `uv run python tools/quality/check_tests.py` | Test-quality checker statis |
| `no-legacy` | `uv run python tools/quality/check_no_legacy.py` | Pemeriksa path, package, dan teknologi legacy |
| `python-style` | `uv run python tools/quality/check_python.py` | Checker gaya Python 3.15 untuk future import dan API deprecated |
| `identifiers` | `uv run python tools/quality/check_identifiers.py` | Checker identifier Inggris untuk definisi dan referensi |
| `source-style` | `uv run python tools/quality/check_source_style.py` | Checker komentar dan docstring bebas bahasa rencana atau riwayat |
| `contracts` | `uv run python tools/quality/check_contracts.py` | Checker konsistensi kontrak kode, kasus minimum, cakupan, dan dokumen |
| `schema-symmetry` | `uv run python tools/quality/check_schema_symmetry.py` | Checker simetri field DocumentConfig dan pembacaan kunci engine |
| `display-literals` | `uv run python tools/quality/check_no_display_literals.py` | Checker teks tampilan hardcode pada filter, engine, dan package |
| `complexity` | `uv run python tools/quality/check_complexity.py` | Checker kompleksitas AST: statements, effective lines, branches, depth, dan params |
| `filter-contract` | `uv run python tools/quality/check_filter_contract.py` | Checker batas modul filter: stdout, impor proses/jaringan, dan tulis berkas |
| `lane-contracts` | `uv run python tools/quality/check_lane_contracts.py` | Checker struktur kontrak kerja, kasus minimum, path, dan ID register |
<!-- /generated -->

Blok tabel `cli-flags`, `config-keys`, dan `gate-steps` dihasilkan oleh
`tools/quality/gen_docs.py` dari parser CLI, skema konfigurasi, dan daftar
langkah gate. `uv run python tools/quality/gen_docs.py` menulis ulang blok;
mode `--check` hanya memeriksa dan gagal bila salah satu blok tidak sinkron.

Langkah `deck-corpus` menyalin direktori setiap artefak ke dua direktori temp
terpisah tanpa `.autooffice`, membangun masing-masing salinan, lalu
membandingkan hash, jumlah slide, serta tema dengan
`docs/dev/deck-baseline.json`; checker juga mewajibkan kedua build tidak
menghasilkan warning. Cache, output, dan transkrip berada di salinan temp
sehingga tidak ada cache bersama dan repo tidak berubah.

Bila `AUTOOFFICE_PLANTUML` atau `AUTOOFFICE_JAVA` tidak tersedia:

- tanpa mode ketat: checker mencetak satu baris `[LEWATI] deck-corpus: ...`
  yang menyebut jumlah artefak dan keluar 0, tetapi output artefak **tidak
  diperiksa** meskipun gate exit 0;
- dengan `AUTOOFFICE_REQUIRE_CORPUS` bernilai `1`, `true`, atau `yes`
  (case-insensitive): checker gagal dengan exit 1.

Untuk verifikasi rilis, set `AUTOOFFICE_REQUIRE_CORPUS=1` agar corpus tidak
dilewati diam-diam.

Langkah `coverage-policy` membaca `.coverage` hasil langkah `tests` tanpa
menjalankan ulang suite. Checker mencetak baris dan branch yang hilang untuk
setiap pemeriksaan yang gagal.

Langkah `no-legacy` menjalankan pemeriksa penuh dan bersifat blocking. Checker
memindai path, import, entry point, dan nama teknologi legacy; allowlist
eksplisit mencakup arsip, ADR, fixture golden, plan, execution log, dan guard
negatif. Temuan aktif menghentikan gate.

Langkah `doc-refs` memeriksa path repo yang ditulis di dalam inline code pada
`AGENTS.md`, `README.md` akar, dan `docs/**/*.md` di luar `docs/dev/archive`.
Path diresolusi relatif terhadap direktori dokumen dan akar repo. Checker juga
mengumpulkan kode error dari literal string di `src/**/*.py` dan menolak kode
yang tidak ada di kode. Code fence, path contoh non-repo, akhiran baris, dan
pemilih node pytest diabaikan.

Langkah `removed-features` memeriksa import nyata PDF/COM di `src`, `tests`,
dan `tools`; path terlarang PDF/COM serta modul, test, dan dokumen Mermaid;
berkas sumber Mermaid `.mmd`; isi direktori aset font terhadap allowlist Plus
Jakarta Sans (PJS); dependency, extra, serta kontrak import-linter PDF/COM; dan
istilah lama pada `AGENTS.md` serta `docs/**/*.md` aktif. Daftar target lengkap
dicetak oleh `--list`; contohnya flag glosarium dan intermediate lama,
konfigurasi format/structure YAML, package engine lama, dan manifest lama. ADR
di `docs/decisions/` dan arsip `docs/dev/archive/` dikecualikan sebagai catatan
historis. Literal string, assertion negatif, dan penyebutan `.mmd` sebagai teks
tidak dipindai.

Langkah `python-style` bersifat blocking. Seluruh future import sudah
dibersihkan, sehingga setiap temuan checker harus diperbaiki dan tidak lagi
dibiarkan sebagai peringatan. Checker juga menolak alias typing warisan yang
terdaftar di `LEGACY_TYPING`, seperti `typing.List`, `typing.Optional`, dan
`typing.Dict`; penggantinya `list`, `X | None`, dan `dict`.

Langkah `identifiers` memeriksa nama definisi dan referensi wajib bahasa
Inggris. Langkah `source-style` menolak komentar dan docstring yang memakai
bahasa rencana, fase, atau riwayat. Keduanya blocking.

Langkah `contracts` bersifat blocking dan memeriksa kontrak kode di
`src/autooffice/docx/contracts/` dan `src/autooffice/deck/contracts/`: setiap
modul wajib mengekspor `CONTRACT`, nama lane unik, minimal enam kasus dengan
satu kasus error, cakupan path relatif repo, serta jumlah kasus yang sama dengan
`docs/dev/lanes/<lane>.md` atau arsipnya di
`docs/dev/archive/lanes/<lane>.md`. Checker memakai `CONTRACT_DIRS` dan
melaporkan kedua direktori. Setiap `ConfigKey` wajib menunjuk path schema yang
benar dan `negative_case` yang ada di `cases`; `literals` hanya boleh berisi
literal beralasan. Checker mencetak pelanggaran yang menyebut berkas dan cara
memperbaikinya.

Langkah `schema-symmetry` bersifat blocking. Checker membaca field
`DocumentConfig` dan pembacaan kunci di `src/autooffice/docx`, lalu
melaporkan `dead-key` dan `undeclared-key`. `titles` dikecualikan dengan alasan
tertulis karena hanya divalidasi untuk fail-fast dan nilainya dibaca filter
dari metadata Pandoc.

Langkah `display-literals` bersifat blocking dan memindai literal string pada
`filter/**`, `engine/**`, dan `package/**`. Docstring serta literal yang menjadi
argumen `re.compile`, `re.match`, atau `re.fullmatch` dilewati. Teks tampilan
wajib berasal dari front matter atau metadata, sehingga checker harus tetap
nol temuan.

Langkah `complexity` bersifat blocking dan mengukur setiap fungsi serta method
pada target default `src/autooffice/docx/**/*.py` dan
`src/autooffice/deck/**/*.py`: statements maksimal 50 dengan plafon keras
80, effective lines 80, branches 10 dengan plafon keras 12, depth 4, dan params
5.

Langkah `filter-contract` bersifat blocking dan memeriksa AST
`src/autooffice/docx/filter`: penulisan ke stdout (kecuali `__main__.py`),
impor proses atau jaringan, penulisan berkas, dan impor paket DOCX lama.

Langkah `lane-contracts` membaca indeks `docs/dev/lanes/README.md` dan
memeriksa kontrak aktif: sembilan heading wajib berurutan, minimal enam baris
kasus dengan satu kata `gagal`/`error`/`ditolak`/`raise`, path kepemilikan,
ID register pada kolom tabel, dan duplikasi kepemilikan antar kontrak aktif.
Register audit hanya wajib bila ada kontrak aktif.
Penanda `(baru)`/`(dihapus)` tidak diperiksa keberadaannya. Checker menegakkan
struktur, bukan DoD atau kebenaran isi; mutu kontrak dinilai reviewer.

### Janji dan langkah yang menjalankannya

| Janji | Langkah gate |
| --- | --- |
| Drift `reference.docx` terdeteksi | `contracts` — kasus `drift_is_detected` di `src/autooffice/docx/contracts/reference.py` |
| Batas modul filter terjaga | `filter-contract` |
| Field `DocumentConfig` dan pembacaan kunci simetris | `schema-symmetry` |
| Struktur dan kepemilikan kontrak lane valid | `lane-contracts` |
| Teks tampilan tidak ditulis tetap di filter, engine, atau package | `display-literals` |
| Tautan relatif dan TOC dokumentasi valid | `docs` |

Langkah `contracts` memuat kontrak `src/autooffice/docx/contracts/reference.py`
beserta kasus `drift_is_detected`; isi kasus dijalankan test kontrak pada
langkah `tests`.

## Checker dokumentasi

`check_docs.py` memeriksa:

- tautan relatif di `README.md`, `docs/**/*.md`, dan README modul;
- TOC untuk dokumen lebih dari 150 baris dan anchor gaya GitHub;
- tepat satu judul level 1 dan bahasa pada setiap code fence;
- semua halaman `docs/` terjangkau dari `docs/README.md`;
- registry `docs/dev/references.md` memuat label dan URL unik yang valid.

`docs/dev/archive/**` dikecualikan. README internal `src/autooffice/**`
dimiliki lane domain dan tidak diperiksa sebagai dokumentasi kontrak.

## Checker kualitas test

`check_tests.py` memindai AST dan menolak:

- test tanpa assertion perilaku;
- `assert True`, `assert 1 == 1`, dan tautologi bentuk lain;
- `time.sleep`;
- akses `requests`, `urllib`, `httpx`, `aiohttp`, `socket`, atau `http.client`;
- penulisan yang jelas di luar `tmp_path`, termasuk `open()` mode tulis;
- `pytest.mark.skip` atau `skipif` tanpa alasan.

Checker mengabaikan `tests/fixtures/**`. Kode keluar 0 bersih, 1 ada
pelanggaran, dan 2 path tidak ditemukan.

## Gate final

Gate final menambahkan langkah yang tidak dijalankan gate lokal harian:

```bash
uv build
uv run autooffice doctor
uv run autooffice check examples/demo-deck/deck.yaml
uv run autooffice build examples/demo-deck/deck.yaml --target pptx --out <tmp>
uv run autooffice build examples/thesis-single/document.md --target docx --out <tmp>
```

Gate final berjalan di Windows, Linux, atau macOS. Tidak ada langkah Office
atau PDF. Smoke Google live adalah gerbang manual terpisah dan tidak boleh
dipanggil oleh `tools/quality/gate.py`.

## Rujukan

- [Kontrak test quality](../contracts/test-quality.md)
- [Kontrak coverage](../contracts/coverage.md)
- [Kontrak dokumentasi](../contracts/documentation.md)
- [Testing](testing.md)
