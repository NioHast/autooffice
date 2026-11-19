# Register ID Kontrak Kerja

Register ini memetakan ID yang dipakai kontrak kerja di
[`lanes/`](../lanes/README.md). ID tidak menyatakan status implementasi; status
aktual ada di setiap kontrak dan indeks lane.

Register audit lengkap 351 baris (temuan terbuka, riwayat penutupan, dan
inventaris test) diarsipkan di
[docx-audit-register.md](../../../archive/autooffice-history/docx-audit-register.md).
Arsip itu catatan historis dan bukan acuan perilaku aktif.

| ID register | Topik |
| --- | --- |
| F21 | Pemisahan registry filter dari eksekusi pipeline. |
| F02 | Urutan transformasi filter yang deterministik. |
| F03 | Verifikasi package sebelum build dinyatakan sukses. |
| F17 | Satu jalur artefak dan simpan atomik. |
| F10 | Permukaan CLI tanpa entry point rekonsiliasi. |
| A-01 | Reference sebagai satu sumber tampilan yang stabil. |
| A-12 | Verifikasi geometri halaman pada reference. |
| F01 | Urutan simpan DOCX dan manifest. |
| B-01 | Prefix caption sumber ditolak, bukan dinormalisasi. |
| B-06 | Label dan separator caption berasal dari `document.md`. |
| C-16 | Satu penulis field daftar isi. |
| C-21 | Lookup marker daftar isi yang linear. |
| C-01 | Urutan daftar tabel, gambar, persamaan, dan lampiran. |
| C-17 | Posisi daftar dari marker, bukan urutan struktur. |
| C-14 | Nomor persamaan tanpa direct formatting berlebih. |
| C-19 | Tanggung jawab nomor persamaan dipisahkan dari field. |
| E-01 | Istilah pada prosa body/back dan footnote diproses; sel tabel dilewati. |
| E-03 | Marker istilah tidak bocor dari code dan math. |

## Temuan yang diselesaikan setelah arsip

| ID | Status | Ringkasan |
| --- | --- | --- |
| F01 | selesai | DOCX dan manifest memakai commit berurutan dengan rollback: DOCX ke temp, manifest dari byte temp dengan path final, `os.replace` manifest, `os.replace` DOCX, rollback manifest bila commit DOCX gagal. Tidak ada DOCX final tanpa manifest yang cocok kecuali crash di antara dua replace. |
| F16 | selesai | `docProps/custom.xml` tidak ditulis ulang. `csl` dan `bibliography` lokal di-stage ke workspace dengan nama tetap `citation.csl` dan `references.bib`; path absolut di `custom.xml` atau `core.xml` menggagalkan build dengan `PACKAGE-ABSOLUTE-PATH`. |
