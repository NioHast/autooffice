# Indeks Kontrak Kerja

Tabel ini adalah daftar kontrak kerja di `docs/dev/lanes/`. Setiap lane baru
yang mengubah perilaku wajib menambah satu baris `aktif` di sini sebagai langkah
pertama; checker `tools/quality/check_lane_contracts.py` menolak kontrak aktif
yang tidak terdaftar. Lane dokumentasi/governance dikecualikan dari kewajiban
ini. Baris `selesai` wajib mencantumkan commit merge (`main @ <sha>`) dan boleh
tanpa file kontrak.

Bentuk resmi baris `selesai`:

```text
| <Lane> | `<nama>.md` main @ <sha> | selesai |
| <Lane> | main @ <sha> | selesai |
```

Kontrak boleh tetap disimpan di `docs/dev/lanes/` setelah lane selesai; SHA
wajib ada pada kedua bentuk. Bila file kontrak disimpan, nama file mendahului
`main @ <sha>` pada kolom yang sama. File yang disebut dengan cara itu tetap
terdaftar pada indeks dan tidak dianggap "tidak terdaftar di indeks kontrak".

| Lane | File kontrak | Status |
| --- | --- | --- |
| 1.1 filter skeleton | `1.1-filter-skeleton.md` main @ `e52a8f4` | selesai |
| 1.2 package layer | `1.2-package-layer.md` main @ `569b28d` | selesai |
| 1.3 CLI engine | `1.3-cli-engine.md` main @ `d30b80c` | selesai |
| 1.4 reference final | `1.4-reference-final.md` main @ `1e06fda` | selesai |
| 1.5 manifest | `1.5-manifest.md` main @ `fe7cbe0` | selesai |
| 2.1 filter captions | [`2.1-captions.md`](2.1-captions.md) main @ `c46f738` | selesai |
| 2.2 filter toc | [`2.2-toc.md`](2.2-toc.md) main @ `a8d40f2` | selesai |
| 2.3 filter lists | [`2.3-lists.md`](2.3-lists.md) main @ `6eb2c0b` | selesai |
| 2.4 filter equations | [`2.4-equations.md`](2.4-equations.md) main @ `e2daee6` | selesai |
| 2.5 filter terms | [`2.5-terms.md`](2.5-terms.md) main @ `639cc20` | selesai |

Kontrak lane yang tidak lagi aktif diarsipkan di
`archive/autooffice-history/`: `lane-e05-tabel-header-only.md` (selesai di
`main @ a1a1ecb`), `lane-b11-mutation-gaps.md`, dan `lane-gate-wiring.md`
(keduanya tidak punya bukti merge khusus). Arsip itu bukan acuan aktif.
