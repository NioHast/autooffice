# Kontrak Kualitas Struktural Deck

Status: aktif. Kontrak ini menetapkan kapan `check`, `build`, `--dry-run`, dan
target Slides menolak deck karena terlalu monoton secara struktural. Sumber
perilaku adalah [`quality/flat.py`](../../src/autooffice/deck/quality/flat.py)
dan pemanggilnya di [`validation.py`](../../src/autooffice/deck/validation.py).
Bukti perilaku ada di
[`tests/deck/test_quality_flat.py`](../../tests/deck/test_quality_flat.py),
[`tests/deck/slides/test_build_slides.py`](../../tests/deck/slides/test_build_slides.py),
dan [`tests/cli/test_deck_flat.py`](../../tests/cli/test_deck_flat.py).
Keputusan arsitekturnya dicatat di
[ADR 0030](../decisions/0030-deck-quality.md).

## Istilah

- **Slide isi**: semua slide kecuali `cover` dan `closing`.
- **Slide prose**: slide berlayout `prose` yang body-nya paragraf teks. Body
  `code` dan `quote` memakai layout `prose` tetapi bukan prosa naratif, sehingga
  tidak dihitung untuk rasio dan memutus urutan. Slide `prose` tanpa blok body
  tetap dianggap prosa.
- **Layout visual**: `image-full`, `image-split`, `image-split-cards`, `table`,
  `chart`, `chart-split`, `diagram`, `cards-3`, `cards-2`, `comparison`,
  `matrix`, `flow`. `cards-2` dan `image-split-cards` belum ada di
  `LAYOUT_NAMES`; keduanya tetap masuk himpunan visual agar kontrak tidak
  berubah saat layout itu ditambahkan, tetapi tidak boleh disarankan dalam pesan
  sampai layout benar-benar tersedia.
- **Layout non-visual**: `cover`, `closing`, `list`, `prose`, `content`,
  `background`, `toc`, dan `kpi`. Daftar ini bukan daftar hitam; aturan hanya
  memakai himpunan visual di atas.

## Aturan DECK-FLAT

| Aturan | Kondisi | Path |
| --- | --- | --- |
| `prose-ratio` | Prosa lebih dari 30 persen slide isi dan total slide minimal 4. | `slides[i,...]` semua slide prosa |
| `layout-ratio` | Satu layout muncul lebih dari 50 persen slide isi dan total slide minimal 6. | `slides[i,...]` semua slide layout itu |
| `no-visual` | Tidak ada satu pun layout visual pada seluruh deck. | `slides` |
| `prose-run` | Tiga slide prosa atau lebih berurutan. Satu issue per rangkaian. | `slides[i,j,k]` rangkaian itu |

Ambang rasio memakai pembanding bilangan bulat, bukan pembulatan float:

- aturan 1 gagal bila `prosa * 100 > 30 * jumlah_slide_isi`;
- aturan 2 gagal bila `kemunculan * 100 > 50 * jumlah_slide_isi`.

Dengan begitu tepat 30 persen dan tepat 50 persen lulus, sedangkan nilai di
atasnya gagal. Ambang minimal dihitung dari total slide termasuk `cover` dan
`closing`.

## Pengecualian cover dan closing

`cover` dan `closing` dikecualikan dari pembilang dan penyebut rasio aturan 1
dan 2 karena keduanya slide struktural, bukan isi presentasi. Konsekuensinya,
deck `cover + 1 prose + 1 table + closing` menghasilkan rasio prosa 1 dari 2
slide isi (50 persen) dan gagal aturan 1, meskipun rasio terhadap total slide
hanya 25 persen.

Aturan 3 dan 4 memindai seluruh slide. `cover` dan `closing` bukan layout visual
dan bukan prosa, sehingga keduanya memutus rangkaian prosa. Total slide untuk
ambang minimal tetap memakai seluruh slide; deck `cover + 1 prose + 1 table +
closing` memenuhi minimal empat slide untuk aturan 1.

## Bentuk issue

`DECK-FLAT` adalah error, bukan warning. Setiap issue membawa path slide berbasis
nol dan pesan yang menyebut angka, urutan, serta jalan keluar. Contoh:

```text
[DECK-FLAT] slides[1,2,3]: 3 slide prose berurutan pada slides[1,2,3]
(urutan: s02, s03, s04). Gunakan cards-3, image-split, table, chart, atau list
untuk bagian ini.
```

Saran untuk aturan prosa, urutan prosa, dan rasio layout wajib memakai layout
yang ada di `LAYOUT_NAMES`:
`Gunakan cards-3, image-split, table, chart, atau list untuk bagian ini.`
Saran untuk aturan tanpa layout visual wajib berbunyi:
`Gunakan image-split, diagram, table, chart, atau cards-3 untuk bagian ini.`
`list` sengaja tidak disarankan untuk aturan tanpa layout visual karena bukan
layout visual. `cards-2` dan `image-split-cards` tidak boleh muncul dalam saran
sampai lane layout tersebut merge. Pesan `no-visual` mencantumkan daftar layout
visual yang tersedia di `LAYOUT_NAMES`; nama yang belum tersedia tidak ikut
dicantumkan. Pesan aturan rasio juga menyebut persentase dan batasnya, misalnya
`9 dari 29 slide isi (31.0%); batas 30%`.

## Integrasi

- `validate_deck_inputs` menjalankan pemeriksaan ini setelah template, copy,
  transkrip, dan aset. Urutan issue karena itu stabil: error input lain muncul
  lebih dulu.
- `check` menampilkan semua issue `DECK-FLAT`; `require_valid_deck` melempar
  issue pertama sebagai `DeckError`.
- `build --target pptx`, `build --target slides`, dan `--dry-run` menjalankan
  validasi yang sama sebelum direktori output, workspace, draft, state, atau
  manifest dibuat. Deck yang gagal tidak meninggalkan direktori output final.
- `build_slides()` memanggil `require_valid_deck` sebelum `_workspace`, dan
  `build_deck()` memanggilnya sebelum membuat direktori output atau draft.
  Keduanya menolak `DECK-FLAT` tanpa menyentuh Google API.
- Pemeriksaan tidak membaca berkas dan tidak menyentuh template, geometri, atau
  theme.

## Invariant

- Modul quality hanya menerima `DeckIR` dan mengembalikan tuple issue; tidak ada
  I/O, cache, atau state global.
- Himpunan visual tidak bergantung pada layout yang sudah diimplementasikan
  engine, tetapi saran pesan hanya memakai layout yang ada di `LAYOUT_NAMES`.
- Satu deck dapat menghasilkan beberapa issue, tetapi kode selalu `DECK-FLAT`.
- Path selalu `slides[...]` atau `slides`; tidak ada path berkas pada issue.
- Deck yang lebih kecil dari ambang aturan 1 atau 2 tetap diperiksa aturan 3
  dan 4.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Batas 30 persen lulus dan 31 persen gagal. | `tests/deck/test_quality_flat.py` |
| Batas 50 persen lulus dan lebih dari 50 persen gagal pada deck minimal enam slide. | `tests/deck/test_quality_flat.py` |
| Deck tanpa layout visual gagal dengan path `slides`; deck diagram-only lulus. | `tests/deck/test_quality_flat.py` |
| Tiga prosa berurutan gagal dan dua prosa berurutan lulus. | `tests/deck/test_quality_flat.py` |
| Deck di bawah empat slide tidak terkena aturan rasio prosa. | `tests/deck/test_quality_flat.py` |
| Cover dan closing dikecualikan dari rasio, tetapi dihitung untuk total slide. | `tests/deck/test_quality_flat.py` |
| Saran hanya memuat layout yang ada dan tidak menyebut cards-2/image-split-cards. | `tests/deck/test_quality_flat.py`, `tests/cli/test_deck_flat.py` |
| `check --json` memuat semua issue, severity, kode, path, dan pesan. | `tests/cli/test_deck_flat.py` |
| `--dry-run`, target Slides, dan `build_slides()` menolak DECK-FLAT tanpa output. | `tests/cli/test_deck_flat.py`, `tests/deck/slides/test_build_slides.py` |
| Build gagal tidak membuat direktori output atau state. | `tests/cli/test_deck_flat.py`, `tests/deck/slides/test_build_slides.py` |
| Demo deck tetap lolos. | `tests/deck/test_quality_flat.py` |
