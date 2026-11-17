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
| E-05 tabel header-only | `e05-tabel-header-only.md` | aktif |
| B-11 mutation gaps | `b11-mutation-gaps.md` | aktif |
| gate-wiring | `gate-wiring.md` | aktif |
| 1.1 filter skeleton | `1.1-filter-skeleton.md` | aktif |
| 1.2 package layer | `1.2-package-layer.md` | aktif |
| 1.3 CLI engine | `1.3-cli-engine.md` | aktif |
| 1.4 reference final | `1.4-reference-final.md` | aktif |
| 1.5 manifest | `1.5-manifest.md` | aktif |
