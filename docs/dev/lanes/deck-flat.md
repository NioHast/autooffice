# Kontrak Deck Flat — DECK-FLAT

## Tujuan

| ID register | Ringkasan |
| --- | --- |
| T-02 | Deck yang terlalu monoton secara struktural gagal dengan `DECK-FLAT` dan saran layout yang benar-benar tersedia. |

Lane ini menambahkan penjagaan kualitas struktural pada validasi deck. Pengguna
mendapat error yang menyebut rasio atau urutan prosa, path slide, dan layout
pengganti yang dapat langsung dipakai di `deck.yaml`.

## Input

- `DeckIR` hasil `load_deck` untuk deck schema `autooffice.deck/v2`.
- Layout yang terdaftar di `LAYOUT_NAMES`: 20 layout engine saat ini.
- Pemeriksaan `check`, `build --target pptx`, `build --target slides`,
  `--dry-run`, `build_deck()`, dan `build_slides()`.

## Output

- Kode error `DECK-FLAT` di `autooffice.deck.errors` dan tabel generated
  `docs/dev/error-codes.md`.
- Issue dengan path `slides[i,...]` atau `slides`, severity `error`, dan pesan
  yang menyebut persentase/urutan serta layout pengganti.
- `check --json` menampilkan semua issue `DECK-FLAT`; build gagal sebelum
  direktori output, workspace, draft, state, atau manifest dibuat.

## Jaminan

- Prosa lebih dari 30 persen slide isi gagal pada deck minimal 4 slide; tepat 30
  persen lulus.
- Satu layout lebih dari 50 persen slide isi gagal pada deck minimal 6 slide;
  tepat 50 persen lulus.
- Deck tanpa layout visual gagal; `diagram` dihitung sebagai visual.
- Tiga prosa berurutan gagal; dua prosa berurutan lulus.
- `cover` dan `closing` dikecualikan dari rasio, tetapi dihitung untuk total
  slide pada ambang minimal.
- Body `code` dan `quote` tidak dihitung sebagai prosa naratif dan memutus
  urutan.
- Saran hanya memakai layout yang ada; `cards-2` dan `image-split-cards` ikut
  disarankan setelah kedua layout tersedia.

## Nilai yang dikonfigurasi

Lane ini tidak menambah kunci konfigurasi `deck.yaml`. Ambang 30 persen, 50
persen, minimal 4/6 slide, dan batas 3 prosa berurutan adalah konstanta kontrak
di `src/autooffice/deck/quality/flat.py`; perubahan nilainya memerlukan ADR baru.

## Error mode

| Kondisi | Error/pesan | Path/exit code |
| --- | --- | --- |
| Prosa melebihi 30 persen slide isi | `DECK-FLAT` dengan rasio dan saran layout | `slides[i,...]`, exit 1 |
| Satu layout melebihi 50 persen slide isi | `DECK-FLAT` dengan rasio dan saran layout | `slides[i,...]`, exit 1 |
| Tidak ada layout visual | `DECK-FLAT` dengan daftar visual dan saran | `slides`, exit 1 |
| Tiga prosa berurutan | `DECK-FLAT` dengan urutan slide | `slides[i,j,k]`, exit 1 |
| `cards-2`/`image-split-cards` disebut sebagai saran | boleh, karena kedua layout sudah tersedia | test `tests/deck/test_quality_flat.py` |

## Matriks kasus

| Kasus | Harapan |
| --- | --- |
| Prosa 30 persen | Lulus, tidak ada issue `DECK-FLAT`. |
| Prosa 31 persen | Gagal dengan `prose-ratio` dan path semua slide prosa. |
| Layout 50 persen | Lulus pada deck minimal 6 slide. |
| Layout lebih dari 50 persen | Gagal dengan `layout-ratio` dan path slide layout itu. |
| Tanpa layout visual | Gagal dengan `no-visual`, path `slides`, dan saran tanpa `list`. |
| Deck diagram-only | Lulus aturan `no-visual` karena `diagram` adalah visual. |
| Tiga prosa berurutan | Gagal dengan `prose-run` dan urutan slide id. |
| Dua prosa berurutan | Lulus aturan urutan. |
| `cover`/`closing` dalam rasio | Keduanya tidak masuk pembilang/penyebut rasio, tetapi total slide tetap dihitung. |
| `--dry-run` deck monoton | Ditolak `DECK-FLAT`; direktori output tidak dibuat. |
| Target Slides deck monoton | Ditolak `DECK-FLAT` sebelum kredensial Google; output/state tidak dibuat. |
| `build_slides()` langsung | Ditolak `DECK-FLAT` sebelum workspace dibuat. |
| `check --json` deck monoton | Semua issue memuat `code`, `severity=error`, `path`, dan pesan. |

## Acceptance

- `uv run pytest tests/deck tests/cli tests/tools/test_check_contracts.py -q`
  lulus.
- `uv run python tools/quality/check_lane_contracts.py` lulus.
- `uv run python tools/quality/check_docs.py` dan `gen_docs.py --check` lulus.
- `uv run python tools/quality/gate.py` exit 0.
- Test fix-sensitive: menghapus salah satu panggilan validasi membuat test
  `tests/cli/test_deck_flat.py` atau
  `tests/deck/slides/test_build_slides.py` gagal.
- Saat merge, baris `deck-flat` di `docs/dev/lanes/README.md` diubah menjadi
  `selesai` dengan SHA merge.

## Kepemilikan

- `src/autooffice/deck/quality/flat.py`
- `src/autooffice/deck/quality/__init__.py`
- `src/autooffice/deck/errors.py`
- `src/autooffice/deck/validation.py`
- `src/autooffice/docx/contracts/cli.py`
- `docs/contracts/deck-quality.md`
- `docs/decisions/0030-deck-quality.md`
- `docs/dev/lanes/deck-flat.md`
- `docs/user/deck-authoring.md`
- `AUTO_OFFICE_EXECUTION_LOG.md`
- `tests/deck/test_quality_flat.py`
- `tests/deck/test_build.py`
- `tests/deck/test_copy_transcript.py`
- `tests/deck/test_layouts_extra.py`
- `tests/deck/test_math.py`
- `tests/deck/test_toc_list_layout.py`
- `tests/deck/test_validation.py`
- `tests/deck/slides/test_build_slides.py`
- `tests/cli/test_deck_flat.py`
- `tests/cli/test_cli.py`
- `tests/cli/test_cli_json.py`
- `tests/cli/test_deck_build.py`

## Di luar scope

- Menambah layout `cards-2` atau `image-split-cards`; lane layout terpisah.
- Mengubah template, geometri, theme, atau baseline demo.
- Menjalankan ulang deck demo atau Slides live.
