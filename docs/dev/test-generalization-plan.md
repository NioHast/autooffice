# Rencana Generalisasi Test Format

- Status: rencana; belum ada kode atau test yang diubah.
- Tanggal: 2026-11-18.
- Basis: `main` `c7234cb`; branch `test-generalization/plan`.
- Pemilik keputusan: DOCX owner dan test owner.
- Rujukan: [test-quality.md](test-quality.md), [test-migration.md](test-migration.md), dan [kontrak DOCX](../contracts/docx.md).

Rencana ini mengganti test yang mengunci mekanisme internal DOCX dengan satu
harness conformance berbasis fixture format. Harness membaca input, menghitung
expected dengan logika independen, lalu memeriksa DOCX hasil build terhadap
sepuluh oracle. Test lama tidak dihapus sebelum harness terbukti bisa gagal.

## Daftar Isi

- [1. Prinsip](#1-prinsip)
- [2. Struktur harness](#2-struktur-harness)
- [3. Sepuluh oracle](#3-sepuluh-oracle)
- [4. Uji negatif harness](#4-uji-negatif-harness)
- [5. Format alien](#5-format-alien)
- [6. Kriteria hapus test](#6-kriteria-hapus-test)
- [7. Kandidat dan estimasi baris](#7-kandidat-dan-estimasi-baris)
- [8. Fase G0-G4](#8-fase-g0-g4)
- [9. Risiko](#9-risiko)
- [10. Metrik](#10-metrik)
- [11. Batas](#11-batas)
- [12. Rujukan](#12-rujukan)

## 1. Prinsip

1. Harness membaca input, bukan memanggil helper produksi. Satu kasus adalah
   satu direktori `tests/formats/fixtures/<format>/` berisi `document.md`,
   `reference.docx`, `terms.txt`, dan `logo.jpg`.
2. Expected dihitung oleh logika independen. Metadata dibaca langsung dari
   front matter, reference dibaca sebagai ZIP dan XML, dan aturan ditulis ulang
   di test. Expected tidak boleh berasal dari fungsi yang sedang diuji.
3. Test lama dihapus hanya setelah harness terbukti bisa gagal. Buktinya adalah
   uji negatif dan mutasi yang membuat oracle merah, bukan sekadar suite hijau.
4. Museum dipertahankan hanya jika revert fix tidak ditangkap harness. Museum
   adalah test regresi bug lama yang perilakunya belum punya oracle setara.
5. Format adalah data. Label, separator, margin, penomoran bab, dan judul daftar
   berasal dari fixture; tidak ada nilai tampilan di kode test.

## 2. Struktur harness

```text
tests/formats/
|-- conftest.py
|-- test_conformance.py
`-- fixtures/
    `-- <format>/
        |-- document.md
        |-- reference.docx
        |-- terms.txt
        `-- logo.jpg
```

| Berkas | Tanggung jawab |
| --- | --- |
| `conftest.py` | Fixture parametrik atas direktori format, build sekali per sesi, dan parser DOCX (ZIP + XML) yang dipakai oracle. Tidak menyimpan expected. |
| `test_conformance.py` | Satu test per oracle, diparameterisasi per format. Pesan gagal menyebut oracle dan nama format. |
| `fixtures/<format>/document.md` | Naskah lengkap: cover, front matter, minimal dua bab, caption tabel dan gambar, marker daftar, istilah asing, persamaan, dan sitasi. |
| `fixtures/<format>/reference.docx` | Sumber nilai visual: style, `w:pgSz`/`w:pgMar`, `TOCHeading`, dan footer. |
| `fixtures/<format>/terms.txt` | Glosarium untuk oracle `ForeignTerm`. |
| `fixtures/<format>/logo.jpg` | Aset gambar agar caption gambar dan resolusi resource ikut teruji. |

Build memakai `reference.docx` dari fixture secara eksplisit, bukan format
bawaan paket. Dengan begitu menambah format tidak mengubah `src/`, dan format
asing tidak perlu didaftarkan sebagai format bawaan.

## 3. Sepuluh oracle

| # | Oracle | Expected independen |
| ---: | --- | --- |
| 1 | Jumlah section sama dengan role | Hitung H1 dan `section-break` di luar code fence, lalu terapkan marker `<!-- section: ... -->`; expected adalah tuple role. Bandingkan dengan jumlah `w:sectPr` pada `word/document.xml`. |
| 2 | Setiap `pStyle` ada di reference | Kumpulkan semua nilai `w:pStyle` dari body, header, footer, dan footnote. Expected adalah himpunan `w:styleId` pada `word/styles.xml` reference; setiap referensi wajib ada. |
| 3 | `pgSz`/`pgMar` output sama dengan reference | Baca `w:pgSz` dan `w:pgMar` dari `w:sectPr` terakhir reference. Bandingkan seluruh atributnya dengan setiap `w:sectPr` output. |
| 4 | Caption = label + bab.urut + judul | Baca `captions.table.label`, `captions.figure.label`, dan `captions.separator`; hitung bab dari H1. Expected = `label + separator + <bab>.<urut> + judul`. Bandingkan teks paragraf caption. |
| 5 | TOC sesuai config dan `pStyle` `TOCHeading` | Baca `toc` dan `titles.toc`. Expected = satu paragraf berstyle `TOCHeading` dengan teks itu dan satu field `TOC \o "1-3" \h \z \u`. Bila `toc: false`, keduanya tidak boleh ada. |
| 6 | Jumlah field TC sama dengan caption bila marker | Untuk setiap marker daftar, hitung caption kategori itu. Expected = jumlah field `TC` dengan identifier kategori yang sama. Marker tanpa caption harus gagal. |
| 7 | `ForeignTerm` untuk istilah | Baca `terms.txt`, lalu hitung kemunculan kata utuh pada prosa body dan footnote. Expected = jumlah `w:rStyle` `ForeignTerm` pada rentang itu; header, caption, code, math, dan link tidak dihitung. |
| 8 | Tanpa direct formatting | Pindai body, header, dan footer. `w:jc`, `w:ind`, `w:rFonts`, dan `w:sz` hanya boleh muncul pada pengecualian yang tercatat: caption, tabel, kode, dan bibliography. Expected = himpunan pelanggaran kosong. |
| 9 | Field seimbang | Telusuri `w:fldChar` di seluruh part. Setiap `begin` wajib punya `separate` dan `end` berurutan; tidak boleh ada `end` yatim, dan field bersarang harus tertutup. |
| 10 | Manifest valid | `out/build.json` dapat diparse, schema version dikenal, sha256 input dan output ada serta cocok, versi Pandoc tidak kosong, durasi minimal 0, dan `warnings` berupa list. |

Setiap oracle wajib punya minimal satu assertion yang gagal ketika fixture
dimutasi. Oracle yang tidak bisa dibuat gagal belum layak menggantikan test lama.

## 4. Uji negatif harness

| Mutasi | Oracle yang harus gagal | Bukti |
| --- | --- | --- |
| Ubah satu atribut `pgMar` pada reference, misalnya `left` bertambah satu twip | `pgSz`/`pgMar` | Output masih memakai geometri reference lama sehingga nilainya berbeda. |
| Hapus `captions.figure.label` dari `document.md` | Caption | Build gagal dengan error config, atau caption tanpa label tidak lolos oracle. |
| Hapus satu H1 atau tambah `section-break` sehingga jumlah role berubah | Jumlah section | Build gagal dengan `PIPELINE-ROLES`. |
| Hapus config wajib, misalnya `titles.toc` saat `toc: true` | TOC | Build gagal dengan `TOC-TITLE` atau `CONFIG-TITLE`. |

Uji negatif dijalankan pada setiap perubahan harness. Bila mutasi lolos, harness
dianggap vakum dan belum boleh dipakai untuk menghapus test lama.

## 5. Format alien

Fixture `alien` sengaja tidak menyerupai `undip-msi`. Harness hanya lulus bila
semua nilai berasal dari fixture, bukan dari policy bawaan.

| Aspek | `undip-msi` | `alien` | Oracle |
| --- | --- | --- | --- |
| Label caption | `Tabel`, `Gambar` | `Grafik`, `Diagram` | Caption |
| Separator caption | satu spasi | `:` | Caption |
| Margin halaman | 4/3/4/3 cm | 2/2/2/2 cm | `pgSz`/`pgMar` |
| Nomor bab | Romawi | Arab | Caption, TOC, dan daftar |
| Judul daftar | `Daftar Tabel`, `Daftar Gambar` | judul berbeda, misalnya `Indeks Grafik` dan `Indeks Diagram` | TOC dan jumlah TC |

Alien bukan test tambahan yang boleh di-skip saat gagal. Kegagalan alien berarti
masih ada policy hardcode; perbaiki produksi atau schema, jangan mengubah
fixture agar cocok dengan nilai bawaan.

## 6. Kriteria hapus test

| Kategori | Keputusan | Alasan |
| --- | --- | --- |
| Duplikat oracle | Hapus setelah oracle setara lulus di harness. | Perilaku yang sama diuji di dua tempat menambah biaya perawatan. |
| Mekanisme internal | Hapus. Contoh: bentuk node AST, nama helper, urutan stage, dan XML yang tidak dibaca pengguna. | Test seperti ini pecah saat refactor yang tidak mengubah perilaku. |
| Unit logika | Pertahankan. Contoh: parsing label, normalisasi teks, dan perhitungan ordinal. | Logika murni tetap butuh test cepat dan spesifik. |
| Error path | Pertahankan. Contoh: kode error domain dan pesan untuk config tidak valid. | Harness conformance tidak menggantikan test error yang presisi. |
| Edge case | Pertahankan. Contoh: caption di dalam sel, code, marker ganda, dan istilah di dalam link. | Kombinasi ini tidak selalu ada di fixture format. |
| Museum | Pertahankan hanya jika revert fix tidak ditangkap harness. | Test regresi hanya bernilai selama harness belum mencakup bug itu. |

Satu commit hanya menghapus satu berkas. Commit menyebut oracle pengganti dan
bukti uji negatif yang membuat oracle itu gagal. Jika ragu, pertahankan test.

## 7. Kandidat dan estimasi baris

Angka di bawah adalah perkiraan yang dibulatkan; baseline tepat dicatat di G0.
Target bukan janji, melainkan arah pemangkasan setelah oracle setara ada.

| Berkas | Baris kini | Target | Yang disisakan |
| --- | ---: | ---: | --- |
| `tests/docx_next/test_filter_captions.py` | 400 | 250 | Unit label dan separator, caption di sel, dan error config. |
| `tests/docx_next/test_filter_lists.py` | 300 | 180 | Marker absen, `TC` idempoten, dan judul wajib. |
| `tests/docx_next/test_filter_toc.py` | 250 | 160 | Config, idempotensi, dan marker ganda. |
| `tests/docx_next/test_pipeline_sections.py` | 200 | 120 | Perintah Pandoc dan `section-break` di dalam fence. |
| Total | 5.377 | ±4.000 | Selisih sekitar 25% dari baseline G0. |

## 8. Fase G0-G4

| Fase | Deliverable | Exit criteria | Depends |
| --- | --- | --- | --- |
| G0 | Baseline: ukur baris test, inventaris oracle dan duplikat, bekukan kontrak fixture, dan daftar museum. | Baseline serta daftar berkas kandidat tertulis; tidak ada kode yang diubah. | - |
| G1 | Harness inti: `conftest.py`, `test_conformance.py`, fixture `undip-msi`, dan uji negatif. | Sepuluh oracle lulus pada `undip-msi`; empat mutasi gagal; harness terbukti bisa gagal. | G0 |
| G2 | Generalisasi: fixture `alien` dan perbaikan policy label, separator, margin, angka Arab, judul daftar, serta geometri reference. | `alien` lulus tanpa skip; tidak ada nilai `undip-msi` di harness. | G0 |
| G3 | Migrasi: hapus test duplikat dan mekanisme internal; pertahankan unit, error, edge, dan museum. | Target baris bagian 7 tercapai; coverage tidak turun lebih dari satu poin; museum terverifikasi. | G1, G2 |
| G4 | Gate dan metrik: langkah `formats`, pengukuran LOC dan coverage, uji revert bug lama, dan pembaruan docs. | Gate keluar 0 dan seluruh metrik bagian 10 terukur. | G3 |

G1 dan G2 berjalan paralel karena kepemilikan berkasnya terpisah. G1 memiliki
`tests/formats/conftest.py` dan `test_conformance.py`; G2 memiliki
`tests/formats/fixtures/alien/**` dan modul policy. Kontrak fixture dibekukan di
G0 sehingga G2 tidak perlu mengubah harness. G3 menunggu G1 dan G2 merge karena
baru pada titik itu test lama boleh dihapus. G4 eksklusif karena menyentuh gate
bersama.

## 9. Risiko

| Risiko | Gejala | Mitigasi |
| --- | --- | --- |
| Harness vakum | Oracle lulus karena fixture kosong atau selector tidak menemukan apa pun. | Tetapkan jumlah minimum untuk section, caption, dan `TC`; jalankan uji negatif; gagal bila selector menghasilkan nol. |
| Tautologi | Expected dihitung oleh helper produksi atau rumus yang sama. | Parser independen, nilai literal dari fixture, dan larangan mengimpor modul yang diuji di oracle. |
| Alien gagal karena policy | Nilai `undip-msi` masih hardcoded di produksi. | Perlakukan sebagai sinyal bug; perbaiki policy atau schema; larang skip dan larang penyesuaian fixture. |
| Hapus berlebihan | Test unik hilang sebelum oracle setara ada. | Hapus hanya di G3 setelah uji negatif; satu berkas per commit; museum dipertahankan sampai revert terbukti tertangkap. |
| Gate lambat | Build seluruh fixture dijalankan berulang per test. | Build session-scoped sekali per fixture, fixture kecil, dan marker `integration` atau `slow` untuk build penuh. |

## 10. Metrik

| Metrik | Target | Cara ukur |
| --- | --- | --- |
| Format baru | Dua file fixture wajib: `document.md` dan `reference.docx`; `terms.txt` serta `logo.jpg` hanya bila fitur dipakai. Tanpa perubahan kode. | Tambah direktori fixture, lalu jalankan harness tanpa mengubah `src/` atau test. |
| LOC test | Turun 25% dari baseline G0. | Hitung baris `tests/docx_next` dan `tests/formats` sebelum dan sesudah G3. |
| Coverage | Tidak turun lebih dari satu poin persentase. | Bandingkan laporan `pytest --cov --cov-branch` dengan baseline gate. |
| Bug lama | Tetap tertangkap. | Revert setiap fix museum satu per satu; harness atau museum wajib gagal. |

## 11. Batas

- Angka pada bagian 7 adalah perkiraan; G0 menetapkan baseline yang dipakai
  untuk menilai target.
- Fixture `alien` bersifat sintetis. Ia membuktikan tidak ada hardcode untuk
  kombinasi yang diuji, bukan kesiapan untuk semua format dunia nyata.
- Harness memeriksa struktur DOCX, bukan render Word atau jumlah halaman.
  Verifikasi visual tetap manual.
- Oracle manifest memeriksa schema dan kecocokan hash, bukan kebenaran isi
  dokumen.

## 12. Rujukan

- [test-quality.md](test-quality.md): prinsip test, oracle independen, dan
  batas test yang tidak layak.
- [test-migration.md](test-migration.md): klasifikasi keep, rewrite, drop, dan
  museum.
- [clean-room-plan.md](clean-room-plan.md): konteks engine baru dan fixture
  reference.
- [formats.md](formats.md): format sebagai data dan struktur paket.
- [quality-gates.md](quality-gates.md): langkah gate dan checker dokumentasi.
- [Kontrak DOCX](../contracts/docx.md): janji perilaku yang dilindungi oracle.
