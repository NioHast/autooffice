# Indeks Kontrak Kerja
Dua lane aktif, `deck-v2` dan `deck-flat`, memakai kontrak
[`deck-v2.md`](deck-v2.md) dan [`deck-flat.md`](deck-flat.md); lane baru memakai
[`_template.md`](_template.md) dan kontrak selesai diarsipkan di
[archive/lanes/](../archive/lanes/). ID lane aktif tercatat di
[register audit](../audit-register.md).

## Cara menambah lane

Tambahkan satu baris ke tabel indeks. Lane `aktif` wajib mencantumkan nama
berkas kontrak di kolom kedua; lane `selesai` wajib mencantumkan SHA commit
merge. Contoh:

```markdown
| Lane | Commit | Status |
| --- | --- | --- |
| 3.1 contoh | `3.1-contoh.md` | aktif |
| 3.0 contoh selesai | main @ `abc1234` | selesai |
```

| Lane | Commit | Status |
| --- | --- | --- |
| 1.1 filter skeleton | main @ `e52a8f4` | selesai |
| 1.2 package layer | main @ `569b28d` | selesai |
| 1.3 CLI engine | main @ `d30b80c` | selesai |
| 1.4 reference final | main @ `1e06fda` | selesai |
| 1.5 manifest | main @ `fe7cbe0` | selesai |
| 2.1 filter captions | main @ `c46f738` | selesai |
| 2.2 filter toc | main @ `a8d40f2` | selesai |
| 2.3 filter lists | main @ `6eb2c0b` | selesai |
| 2.4 filter equations | main @ `e2daee6` | selesai |
| 2.5 filter terms | main @ `639cc20` | selesai |
| deck-v2 | `deck-v2.md` | aktif |
| deck-flat | `deck-flat.md` | aktif |
