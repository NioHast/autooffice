# Kontrak Dokumentasi

Status: F0 contract, version 1
Sumber: `AUTO_OFFICE_PLAN.md` bagian 12.9, 18.11, dan keputusan L18.
Pemilik kontrak: integration owner dan docs owner.

## Tujuan

Kontrak ini membekukan struktur, navigasi, dan aturan isi dokumentasi
AutoOffice. Dokumentasi harus bisa dipahami tanpa membaca plan dan tanpa
menebak urutan baca.

## Invarian

1. Dokumentasi berada di enam direktori:
   - `docs/user` untuk pengguna dan penulis.
   - `docs/dev` untuk developer dan kontributor.
   - `docs/learn` untuk materi konsep bertahap.
   - `docs/contracts` untuk kontrak normatif.
   - `docs/decisions` untuk ADR.
   - `docs/format` untuk panduan teks acuan.
2. `docs/README.md` adalah indeks utama dan wajib menautkan
   `docs/user/README.md`, `docs/dev/README.md`, `docs/learn/README.md`,
   `docs/contracts/README.md`, dan `docs/decisions/README.md`. Setiap halaman
   terdaftar di indeks direktori atau indeks utamanya. Saat Wave 0 mengisi
   `docs/format`, `docs/format/README.md` wajib dibuat dan ditautkan dari
   `docs/README.md`.
3. Setiap halaman punya tepat satu judul level 1.
4. Setiap code fence punya language. Perintah `autooffice` yang
   didokumentasikan harus ada di kontrak CLI.
5. Semua tautan relatif harus resolve. Tautan ke nama repo lama dilarang di
   docs user. Dokumen migrasi historis dikecualikan sesuai A24.
6. Fakta yang dapat digenerate dari kode, spec, atau test wajib merujuk
   sumbernya, bukan disalin. Tabel angka, rumus, daftar layout, hash, dan deret
   fakta sejenis tidak boleh diduplikasi di docs user, dev, atau learn;
   ringkasan prosa boleh selama tidak menyalin deret fakta itu. Audit duplikasi
   dijalankan manual sebagai alat review, bukan langkah gate.
7. Tidak ada tutorial per fitur untuk v1. Dokumentasi v1 berisi quickstart,
   model authoring, CLI, konsep, kontrak, dan troubleshooting.
8. Halaman yang usang ditandai `superseded` atau dihapus. Arsip berada di
   `docs/dev/archive/**` dan `archive/autooffice-history/**`; keduanya tidak
   boleh menjadi acuan aktif. Tautan di dalam arsip yang menunjuk berkas yang
   sudah tidak ada dinetralkan menjadi teks/backtick, bukan dihapus.
9. Navigasi harus jelas dari `docs/README.md` menuju indeks direktori, lalu
   ke halaman konkret. Setiap halaman kontrak menautkan balik ke plan.
10. Docs checker `python tools/quality/check_docs.py` wajib keluar 0 untuk
    dokumentasi aktif. Checker memeriksa tautan relatif, TOC halaman lebih
    dari 150 baris, dan registry referensi.
11. Halaman lebih dari 150 baris wajib punya `## Daftar Isi` dengan anchor
    yang valid menurut slug GitHub.
12. Dokumentasi tidak boleh mengklaim perilaku yang belum ada di kontrak atau
    plan. Label `F0`, `rencana`, dan `historis` dipakai bila relevan.

## Struktur direktori

```text
docs/
  README.md
  user/
    README.md
  dev/
    README.md
  learn/
    README.md
  contracts/
    README.md
    cli.md
    docx.md
    design-token.md
    coverage.md
    test-quality.md
    documentation.md
    ownership.md
    copy.md
    transcript.md
    google-state.md
  decisions/
    README.md
    0001-assumption-closure.md
    0002-scope-and-package.md
    0003-deck-model-and-keys.md
    0004-layouts-and-rendering.md
    0005-google-sheets-and-pdf.md
    0006-quality-migration-and-humanizer.md
  format/
    README.md
    panduan-teks.md
    panduan.md
```

Daftar di atas adalah kontrak minimum F0, bukan daftar lengkap kontrak lane
lain. Kontrak inti deck berada di direktori yang sama dan tetap dimiliki
lane-nya. `format/README.md` dan `format/panduan.md` ditambahkan pada Wave 0
rencana clean room; `format/panduan-teks.md` sudah ada.

## Direktori format

1. `docs/format` menyimpan teks acuan yang dibekukan, bukan tutorial dan bukan
   kontrak. Panduan pengguna ditulis di `docs/user`; keputusan normatif di
   `docs/contracts`.
2. `docs/format/README.md` adalah indeks direktori. Setiap halaman di
   `docs/format` terdaftar di sana dengan tujuan satu baris; halaman tidak
   boleh hanya terjangkau lewat tautan silang dari `docs/dev`.
3. `docs/README.md` menautkan `docs/format/README.md`; `docs/dev` dan
   `docs/user` merujuk halaman format, bukan menyalin isinya.
4. `panduan-teks.md` adalah ekstraksi teks sumber dan diperlakukan beku.
   Perubahan hanya boleh berupa perapian spasi atau baris disertai catatan
   sumber; kata dan ejaan tidak diubah.
5. `panduan.md` memuat digest dengan rujukan halaman. Korpus parity beserta
   snapshot didokumentasikan di [testing.md](../dev/testing.md#korpus-parity-docx);
   data binernya berada di `tools/parity/corpus/**`, bukan di `docs/format`.

## Contoh

```text
docs/README.md
  -> contracts/README.md
     -> contracts/cli.md
        -> ../../AUTO_OFFICE_PLAN.md
  -> decisions/README.md
     -> decisions/0001-assumption-closure.md
```

Setiap panah harus berupa tautan relatif yang resolve dan diuji oleh docs
checker.

## Pemetaan acceptance

| Invarian | Bukti |
| --- | --- |
| Enam direktori dan indeks | Review `docs/README.md` dan `docs/learn/README.md`; `check_docs.py`. |
| Tautan valid dan TOC | `python tools/quality/check_docs.py` keluar 0. |
| Judul dan code fence | Docs checker dan review F2-DOCS. |
| Tidak ada tutorial per fitur | Review struktur `docs/user` dan `docs/learn`. |
| Fakta yang dapat digenerate merujuk sumber | Audit duplikasi manual dan review docs user/dev/learn; bukan langkah gate. |
| Perintah ada di CLI | Bandingkan dengan `docs/contracts/cli.md`; docs checker. |

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
