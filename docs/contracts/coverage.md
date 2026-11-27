# Kontrak Coverage

Status: F0 contract, version 1, diamendemen ADR 0010 untuk kebijakan
coverage berbasis risiko.
Sumber: `AUTO_OFFICE_PLAN.md` bagian 12.3, 12.11, 18.9, keputusan L17, dan
[ADR 0010](../decisions/0010-risk-based-coverage.md).
Pemilik kontrak: integration owner.

## Daftar Isi

- [Tujuan](#tujuan)
- [Target berbasis risiko](#target-berbasis-risiko)
- [Rasional](#rasional)
- [Invarian](#invarian)
- [Exclusion terdaftar](#exclusion-terdaftar)
- [Perintah gate](#perintah-gate)
- [Contoh](#contoh)
- [Pemetaan acceptance](#pemetaan-acceptance)

## Tujuan

Kontrak ini membekukan definisi coverage, target berbasis risiko, kebijakan
exclusion, dan bukti yang diterima gate. Coverage adalah alat risiko, bukan
jaminan correctness: angka tinggi hanya berarti kode dieksekusi, bukan bahwa
assertion memeriksa perilaku yang benar.

## Target berbasis risiko

| Cakupan | Target | Dasar |
| --- | ---: | --- |
| Global line+branch | >= 90.0% | Sinyal kesehatan suite; menahan regresi luas. |
| Modul kritis | 100.0% | Jalur kontrak dan keputusan yang mahal bila salah. |
| Modul adapter | >= 85.0% | Boundary Google, CLI, DOCX, dan render deck sulit diuji penuh. |
| Kode baru per commit | 95-99% | Mendorong test untuk perubahan tanpa menuntut angka sempurna. |

Modul kritis (sumber: `CRITICAL_MODULES` di `tools/quality/check_coverage.py`):

- `autooffice.deck.config.schema`
- `autooffice.deck.math.text`
- `autooffice.deck.model.ir`

Modul adapter memakai pola:

- `autooffice.google.*`
- `autooffice.cli.*`
- `autooffice.docx.*`
- `autooffice.deck.math.*`
- `autooffice.deck.media.*`
- `autooffice.deck.render.*`
- `autooffice.deck.slides.*`
- `autooffice.deck.template.*`

Modul math dan slides kini memakai ambang adapter 85.0%. Angka gate penuh
2026-11-26 untuk modul paling berisiko cutover:

| Modul | Line | Branch | Gabungan | Ambang berlaku |
| --- | ---: | ---: | ---: | --- |
| `autooffice.deck.render.binder` | 95.90% | 86.81% | 93.83% | Adapter render 85% |
| `autooffice.deck.math.package` | 100.00% | 100.00% | 100.00% | Adapter math 85% |
| `autooffice.deck.math.omml` | 100.00% | 100.00% | 100.00% | Adapter math 85% |

`binder` membungkus Aspose dan tetap berada di adapter 85%; angkanya belum
mencapai 100% line dan branch sehingga tidak dimasukkan ke `CRITICAL_MODULES`.
`math/package.py` (package OMML) dan `math/omml.py` (konversi OMML) mencapai
100% setelah test menutup cabang package, cache, runner gagal, escaping XML,
dan injeksi idempoten. Keduanya tetap diukur pada adapter 85% dalam perubahan
ini; promosi ke daftar kritis 100% adalah keputusan kebijakan terpisah.
Ambang global, kritis, dan adapter tidak diturunkan.

Target kode baru 95-99% adalah target review, bukan ambang gate terpisah.
Perubahan yang menurunkan coverage global, kritis, atau adapter wajib
dijelaskan di PR dan disetujui integration owner.

## Rasional

- Google Testing Blog, *Code Coverage Best Practices*, menempatkan coverage
  sebagai alat menemukan area yang belum diuji. Pengejaran 100% di seluruh repo
  memberi diminishing returns dan mendorong test tanpa assertion.
- CMU SEI, *Don't Play Developer Testing Roulette: How to Use Test Coverage*,
  memperingatkan bahwa partial coverage dapat menyembunyikan risiko. Karena itu
  modul kritis tetap 100%; angka global 90% adalah lantai untuk suite, bukan
  izin melemahkan test pada jalur berisiko.
- Mutation testing, misalnya `mutmut`, menguji kekuatan assertion. Coverage
  100% tetap bisa memiliki mutan yang bertahan; mutation testing belum menjadi
  gate dan batasnya ada di [quality.md](../dev/quality.md).

Label referensi tersedia di [registry referensi](../dev/references.md#registry).
Target 100% global tidak cost-effective: biaya mengejar baris terakhir lebih
baik dialokasikan ke modul kritis, mutation testing, dan test perilaku.

## Invarian

1. Coverage dihitung hanya untuk `src/autooffice`, bukan test, tools, atau
   contoh.
2. Line dan branch global wajib minimal 90.0%.
3. Setiap modul kritis wajib 100.0% line dan branch.
4. Setiap kelompok adapter wajib minimal 85.0% line dan branch.
5. Gate memakai `--cov-fail-under=90` dan langkah `coverage-policy` setelah
   `tests`.
6. `tools/quality/check_coverage.py` keluar 1 bila kebijakan gagal dan
   mencetak baris serta branch yang hilang.
7. Tidak ada `omit` global untuk modul bisnis.
8. Exclusion default hanya:
   - blok `if TYPE_CHECKING:`;
   - deklarasi `@overload`;
   - baris yang tidak dapat dieksekusi oleh Python karena deklarasi tipe.
9. Exclusion tambahan wajib terdaftar di tabel kontrak ini dengan file, baris
   atau fungsi, alasan, dan approver. Tanpa entri, exclusion tidak sah.
10. Dilarang mengecualikan seluruh file `cli/main.py`, `google/*`, `docx/*`,
    atau modul bisnis lain.
11. Dilarang memakai `coverage combine` untuk menutupi modul yang tidak pernah
    dijalankan.
12. Google diuji dengan fake di unit dan contract test. Jalur nyata hanya
    smoke manual terpisah.
13. Coverage report ditinjau oleh integration owner saat merge dan gate final.
14. Angka 100% tanpa assertion perilaku tetap dianggap gagal oleh test-quality
    checker.
15. Data branch wajib ada; checker menolak `.coverage` tanpa arc branch.
16. Tidak ada key teks atau coverage plan di deck v2. `check_coverage.py`
    mengukur modul kritis dan adapter berdasarkan eksekusi test, bukan daftar
    key.

## Exclusion terdaftar

Tidak ada exclusion tambahan saat ini. Bila exclusion ditambahkan, setiap
entri wajib menyebut file, baris/fungsi, alasan, approver, dan tanggal, lalu
gate harus dijalankan ulang.

## Perintah gate

```bash
uv run pytest --cov=autooffice --cov-branch --cov-fail-under=90
uv run python tools/quality/check_coverage.py
uv run python tools/quality/check_coverage.py --format json
uv run python tools/quality/check_coverage.py --list
uv run python -m coverage html
```

Report terminal harus menunjukkan angka global, setiap modul kritis, dan
setiap kelompok adapter. Report HTML ditulis ke `htmlcov/` dan tidak di-track
Git.

## Contoh

```text
coverage policy: FAIL
PASS global: 92.40% (minimum 90.00%; line 94.10%, branch 88.20%)
FAIL critical autooffice.deck.config.schema: 90.00% (minimum 100.00%; line 90.00%, branch 100.00%)
  autooffice.deck.config.schema: missing lines 4
PASS adapter autooffice.google.*: 86.00% (minimum 85.00%; line 87.00%, branch 82.00%)
```

Contoh ini sah hanya bila test benar-benar mengeksekusi cabang error dan
sukses, bukan karena file di-omit.

## Pemetaan acceptance

Test bentuk schema ada di `tests/deck/test_schema.py`; test perilaku ada di
suite per modul yang dicakup.

| Invarian | Bukti |
| --- | --- |
| Global 90%, kritis 100%, adapter 85% | `tools/quality/check_coverage.py` dan `tests/tools/test_coverage_policy.py`. |
| Gate memakai ambang 90% | Step `tests` di `tools/quality/gate.py`. |
| Tidak ada omit global | Review `pyproject.toml` dan coverage config. |
| Exclusion tertulis | Tabel di halaman ini; review integration owner. |
| Fake Google | `tests/deck/slides/**`, `tests/google/**`. |
| Tidak ada whole-file exclusion | Review gate dan tabel exclusion. |
| Report dihasilkan | `htmlcov/` dan terminal report pada gate final. |
| Kebijakan berbasis risiko | [ADR 0010](../decisions/0010-risk-based-coverage.md). |

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
