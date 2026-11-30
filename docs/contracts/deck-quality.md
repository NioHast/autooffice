# Kontrak Kualitas Struktural Deck

Status: aktif. Kontrak ini menetapkan kapan `check` dan `build` menolak deck
karena terlalu monoton secara struktural. Sumber perilaku adalah
[`quality/flat.py`](../../src/autooffice/deck/quality/flat.py) dan pemanggilnya
di [`validation.py`](../../src/autooffice/deck/validation.py). Bukti perilaku ada
di [`tests/deck/test_quality_flat.py`](../../tests/deck/test_quality_flat.py) dan
[`tests/cli/test_deck_flat.py`](../../tests/cli/test_deck_flat.py).

## Istilah

- **Slide isi**: semua slide kecuali `cover` dan `closing`.
- **Slide prose**: slide berlayout `prose` yang body-nya paragraf teks. Body
  `code` dan `quote` memakai layout `prose` tetapi bukan prosa naratif, sehingga
  tidak dihitung untuk rasio dan memutus urutan. Slide `prose` tanpa blok body
  tetap dianggap prosa.
- **Layout visual**: `image-full`, `image-split`, `image-split-cards`, `table`,
  `chart`, `chart-split`, `cards-3`, `cards-2`, `comparison`, `matrix`, `flow`.
  Dua nama pertama yang belum ada di engine tetap masuk himpunan agar kontrak
  tidak berubah saat layout itu ditambahkan.
- **Layout non-visual**: `list`, `prose`, `content`, `background`, `toc`,
  `closing`, `cover`, `kpi`, dan `diagram`. Daftar ini bukan daftar hitam;
  aturan hanya memakai himpunan visual di atas.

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
(urutan: s02, s03, s04). Gunakan cards-2, image-split-cards, atau list untuk
bagian ini.
```

Kalimat pengganti wajib berbunyi persis
`Gunakan cards-2, image-split-cards, atau list untuk bagian ini.` Pesan aturan
rasio juga menyebut persentase dan batasnya, misalnya
`9 dari 29 slide isi (31.0%); batas 30%`.

## Integrasi

- `validate_deck_inputs` menjalankan pemeriksaan ini setelah template, copy,
  transkrip, dan aset. Urutan issue karena itu stabil: error input lain muncul
  lebih dulu.
- `check` menampilkan semua issue `DECK-FLAT`; `require_valid_deck` melempar
  issue pertama sebagai `DeckError`.
- `build` menjalankan validasi sebelum direktori output, draft, atau manifest
  dibuat. Deck yang gagal tidak meninggalkan output final.
- Pemeriksaan tidak membaca berkas dan tidak menyentuh template, geometri, atau
  theme.

## Invariant

- Modul quality hanya menerima `DeckIR` dan mengembalikan tuple issue; tidak ada
  I/O, cache, atau state global.
- Nama layout visual tidak bergantung pada layout yang sudah diimplementasikan
  engine.
- Satu deck dapat menghasilkan beberapa issue, tetapi kode selalu `DECK-FLAT`.
- Path selalu `slides[...]` atau `slides`; tidak ada path berkas pada issue.
- Deck yang lebih kecil dari ambang aturan 1 atau 2 tetap diperiksa aturan 3
  dan 4.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Batas 30 persen lulus dan 31 persen gagal. | `tests/deck/test_quality_flat.py` |
| Batas 50 persen lulus dan lebih dari 50 persen gagal pada deck minimal enam slide. | `tests/deck/test_quality_flat.py` |
| Deck tanpa layout visual gagal dengan path `slides`. | `tests/deck/test_quality_flat.py` |
| Tiga prosa berurutan gagal dan dua prosa berurutan lulus. | `tests/deck/test_quality_flat.py` |
| Deck di bawah empat slide tidak terkena aturan rasio prosa. | `tests/deck/test_quality_flat.py` |
| Cover dan closing dikecualikan dari rasio, tetapi dihitung untuk total slide. | `tests/deck/test_quality_flat.py` |
| `check --json` memuat kode, path, dan pesan; build gagal tanpa output. | `tests/cli/test_deck_flat.py` |
| Demo deck tetap lolos. | `tests/deck/test_quality_flat.py` |
