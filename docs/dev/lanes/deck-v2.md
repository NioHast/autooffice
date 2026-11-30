# Kontrak Deck V2 — Gate Setara DOCX

## Tujuan

| ID register | Ringkasan |
| --- | --- |
| T-01 | Deck v2 punya kontrak executable, kebijakan coverage, dan langkah gate yang setara DOCX. |

Lane ini mengubah deck v2 dari kumpulan test menjadi kontrak yang diperiksa
gate: schema, template, batas chart, dan state Slides. Pengguna mendapat jaminan
bahwa field lama, layout asing, dan path absolut ditolak dengan kode error serta
path field yang stabil.

## Input

- `src/autooffice/deck/config/schema.py` sebagai validator deck.
- `src/autooffice/deck/data/template-spec.yaml` dan kedua template PPTX.
- `src/autooffice/deck/slides/state.py` sebagai state adapter Slides.
- Data coverage dari pytest dengan branch coverage.

## Output

- Paket `src/autooffice/deck/contracts` berisi kontrak schema, template,
  chart, dan state dengan ID kasus stabil.
- Checker `tools/quality/check_deck_template.py` yang memeriksa spec dan kedua
  template tanpa pytest.
- Langkah gate `deck-template` sebelum pytest dan kebijakan coverage baru.

## Jaminan

- Semua kasus kontrak deck lulus, invariant dijalankan, dan setiap kasus memeriksa
  kode error serta path field.
- Pemeriksaan kontrak DOCX tetap berjalan tanpa pengurangan aturan.
- Modul legacy deck tidak lagi menjadi syarat coverage kritis.
- Kedua template tetap memiliki 20 layout, placeholder wajib, dan judul `ink`.

## Error mode

| Kondisi | Error/pesan | Path/exit code |
| --- | --- | --- |
| Kunci atau field lama muncul | `DECK-UNKNOWN-KEY` | path field, exit 1 |
| Layout, ID, chart, tabel, atau math tidak valid | `DECK-SCHEMA` | path field, exit 1 |
| Shape atau spec template menyimpang | `DECK-TEMPLATE` | `templates.<tema>`, exit 1 |
| State Slides memuat field asing atau path absolut | `DECK-SLIDES` | field state, exit 1 |

## Matriks kasus

Total 53 kasus: 29 schema, 8 template, 8 chart, dan 8 state.

| Kasus | Harapan |
| --- | --- |
| DECK-SCHEMA-01 | Kunci root asing ditolak dengan path `defaults`. |
| DECK-SCHEMA-02 | Field `blocks` lama ditolak. |
| DECK-SCHEMA-03 | Field `type` lama ditolak. |
| DECK-SCHEMA-04 | Field `span` lama ditolak. |
| DECK-SCHEMA-05 | Field `code` lama ditolak. |
| DECK-SCHEMA-06 | Field `image` lama ditolak. |
| DECK-SCHEMA-07 | Layout tidak dikenal ditolak. |
| DECK-SCHEMA-08 | ID slide yang tidak berpola ditolak. |
| DECK-SCHEMA-09 | Chart dengan lima seri ditolak. |
| DECK-SCHEMA-10 | Chart dengan kurang dari dua kategori ditolak. |
| DECK-SCHEMA-11 | Nilai chart yang tidak sepanjang kategori ditolak. |
| DECK-SCHEMA-12 | Baris tabel yang tidak persegi ditolak. |
| DECK-SCHEMA-13 | Tabel dengan lebih dari dua belas kolom ditolak. |
| DECK-SCHEMA-14 | Tabel dengan lebih dari tiga puluh baris ditolak. |
| DECK-SCHEMA-15 | Path diagram absolut ditolak. |
| DECK-SCHEMA-16 | Alt diagram kosong ditolak. |
| DECK-SCHEMA-17 | Status metric tidak dikenal ditolak. |
| DECK-SCHEMA-18 | Kind `diagram` ditolak dengan arahan `image`. |
| DECK-SCHEMA-19 | Dolar inline tidak berpasangan ditolak. |
| DECK-SCHEMA-20 | Dolar display tidak berpasangan ditolak. |
| DECK-SCHEMA-21 | Blok `code` diterima pada area `body`. |
| DECK-SCHEMA-22 | Blok `quote` diterima pada area `body`. |
| DECK-SCHEMA-23 | Teks `code` kosong ditolak. |
| DECK-SCHEMA-24 | Ukuran tabel asing ditolak. |
| DECK-SCHEMA-25 | Grup TOC lebih dari lima label ditolak. |
| DECK-SCHEMA-26 | Layout `list` tanpa `items` ditolak. |
| DECK-SCHEMA-27 | Layout `list` lebih dari tujuh `items` ditolak. |
| DECK-SCHEMA-28 | Kunci `items` pada layout `toc` ditolak. |
| DECK-SCHEMA-29 | Kunci `group1` pada layout `list` ditolak. |
| DECK-TEMPLATE-01 | Spec memuat 20 layout sesuai urutan. |
| DECK-TEMPLATE-02 | Area wajib ada di setiap layout spec. |
| DECK-TEMPLATE-03 | Kedua template lulus kontrak. |
| DECK-TEMPLATE-04 | Shape asing pada template ditolak. |
| DECK-TEMPLATE-05 | Judul memakai warna `ink` kedua tema. |
| DECK-TEMPLATE-06 | Kind slot asing pada spec ditolak. |
| DECK-TEMPLATE-07 | Area yang bertumpuk ditolak. |
| DECK-TEMPLATE-08 | Kind `code` dan `quote` diterima. |
| DECK-CHART-01 | Chart bar menerima empat seri. |
| DECK-CHART-02 | Chart bar menolak lima seri. |
| DECK-CHART-03 | Chart line menerima satu seri. |
| DECK-CHART-04 | Chart line menolak lima seri. |
| DECK-CHART-05 | Chart donut menerima empat kategori dan satu seri. |
| DECK-CHART-06 | Chart donut menolak lima kategori. |
| DECK-CHART-07 | Chart donut menolak dua seri. |
| DECK-CHART-08 | Chart bar menolak nilai yang tidak sepanjang kategori. |
| DECK-STATE-01 | State valid bertahan melalui roundtrip. |
| DECK-STATE-02 | Field top-level asing ditolak. |
| DECK-STATE-03 | Field wajib yang hilang ditolak. |
| DECK-STATE-04 | Path absolut pada ID presentasi ditolak. |
| DECK-STATE-05 | Path absolut pada kunci chart ditolak. |
| DECK-STATE-06 | Field chart asing ditolak. |
| DECK-STATE-07 | Hash yang bukan SHA-256 ditolak. |
| DECK-STATE-08 | Tab chart yang tidak sama dengan kunci ditolak. |

## Acceptance

- `uv run python tools/quality/check_contracts.py` memuat 14 kontrak dan 143 kasus.
- `uv run python tools/quality/check_deck_template.py` lulus pada kedua template.
- `uv run pytest tests/tools -q` lulus untuk checker kontrak, coverage, dan template.
- `uv run python tools/quality/gate.py` lulus dan menjalankan `deck-template` sebelum pytest.
- Lane contract checker lulus dengan baris `deck-v2` berstatus aktif.

## Kepemilikan

- `src/autooffice/deck/contracts/**` (baru)
- `tools/quality/check_contracts.py`
- `tools/quality/check_coverage.py`
- `tools/quality/check_deck_template.py` (baru)
- `tools/quality/gate.py`
- `tests/tools/test_check_contracts.py` (baru)
- `tests/tools/test_coverage_policy.py`
- `tests/tools/test_deck_template_checker.py` (baru)
- `docs/dev/lanes/deck-v2.md`
- `docs/dev/lanes/README.md`
- `docs/dev/audit-register.md` (baru)

## Di luar scope

- Perubahan perilaku renderer, binder, dan adapter Google Slides.
- Penghapusan fisik modul legacy deck; lane ini hanya melepas syarat coverage-nya.
- Penambahan layout baru di luar 20 layout kontrak.
