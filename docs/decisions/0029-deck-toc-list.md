# ADR 0029: Katalog 18 Layout, TOC Bernomor, dan Layout List

- Status: diterima; diamandemen (speaker note pada layout `list`)
- Tanggal: 2026-11-30
- Pemilik: deck owner
- Keputusan terkunci: L02, L06
- Rujukan: [ADR 0025](0025-deck-grid-areas.md),
  [ADR 0028](0028-deck-speaker-notes-and-kicker.md),
  [kontrak layout](../contracts/layout-spec.md),
  [kontrak schema deck](../contracts/deck-schema.md), dan
  [kontrak block](../contracts/block-spec.md)

## Konteks

Layout `toc` masih memakai tiga area bullet bebas. Tidak ada jaminan jumlah
baris, nomor antarbagian, divider, atau penyebaran vertikal; group dengan dua
butir menyisakan ruang kosong di bawah kartu, sedangkan group dengan isi penuh
berdesakan. Di sisi lain belum ada layout daftar penuh halaman untuk 1 sampai 7
butir yang membutuhkan nomor dan divider konsisten.

Review tahap 2 `toc-list` juga menemukan invariant kontrak template masih
menyebut 17 layout, invariant kontrak belum benar-benar dijalankan checker, dan
kasus kontrak schema belum mencakup batas baru TOC/list. Keputusan ini
menutup ketiganya bersama penambahan layout `list` sebagai layout ke-18.

## Keputusan

1. Katalog layout menjadi 18 layout dengan `list` sebagai entri terakhir.
   `LAYOUT_NAMES` adalah sumber urutan; invariant kontrak template memeriksa
   jumlah katalog dan checker menjalankan setiap invariant kontrak yang sudah
   `implemented`.
2. `toc` tetap memakai tiga kartu grup. Setiap grup menerima 1 sampai 5 label
   melalui `group1`, `group2`, dan `group3`. Nomor baris bersambung global
   antargrup pada satu slide; grup yang tidak ditulis tidak memakai nomor.
3. Binder hanya memakai baris yang terisi, membagi tinggi area grup secara
   merata, memindahkan nomor/teks/divider ke band barunya, dan menghapus baris
   kosong. Nomor memakai 12 pt bold accent pada kolom 0,5 inci, label 15,5 pt
   ink, dan divider 1 px warna border theme.
4. `list` adalah layout penuh halaman dengan `items` 1 sampai 7 butir. Baris
   memakai nomor 12 pt bold accent, teks 14 pt ink, dan divider 1 px. Baris
   didistribusikan dari 1,95 sampai 6,86 inci. `note` dan alias `notes`
   mengikuti aturan speaker notes yang sama dengan layout lain.
5. Wrap baris TOC/list dibatasi tiga baris. Overflow menghasilkan
   **DECK-FIT** pada `slides[N].groupX[i]` atau `slides[N].items[i]`.
6. Schema menolak grup TOC di atas lima label, list tanpa butir atau di atas
   tujuh butir, serta kunci area asing pada kedua layout. Template menyediakan
   sample lima baris untuk `toc_group` dan tujuh baris untuk `list_items`;
   generator menolak sample yang lebih pendek.
7. Verifier memeriksa jumlah baris terpakai, nomor global, teks, gaya nomor
   dan teks, divider, serta tidak adanya placeholder/baris sisa.

## Konsekuensi

- Kedua template dan kedua artefak demo di-rebaseline. Hash
  `templates.sha256`, `deck-baseline.json`, README demo, dan baseline.md
  berubah. Baseline DOCX tidak berubah.
- Demo memakai 30 slide: `s03` dan `s28` tetap TOC bernomor, `s29` menjadi
  layout `list`, dan `closing` bergeser ke `s30`.
- Nomor TOC bergantung pada urutan grup yang terisi, bukan pada indeks grup.
  Menghapus grup pertama membuat grup berikutnya mulai dari nomor 1.
- `note` dan `notes` pada layout `list` menjadi speaker notes; `false` atau
  field yang dihilangkan berarti tanpa notes. Speaker notes tidak memengaruhi
  layout.
- Distribusi baris berubah mengikuti jumlah butir. Test dan verifier memeriksa
  tinggi baris yang merata, bukan posisi baris tetap lima-slot.
- Batas 5 dan 7 adalah error schema, bukan **DECK-FIT**; wrap dan tinggi hasil
  wrap adalah **DECK-FIT** saat build.
- Jumlah kasus kontrak deck menjadi 53: 29 schema, 8 template, 8 chart, dan
  8 state.

## Alternatif yang ditolak

- **Mempertahankan TOC sebagai bullet bebas.** Ditolak karena jumlah baris,
  nomor, divider, dan distribusi vertikal tidak dapat dijamin.
- **Menyediakan lima baris tetap dengan celah kosong.** Ditolak karena group
  dua butir menyisakan ruang mati dan tampak tidak selesai.
- **Menomori ulang dari 1 di setiap grup.** Ditolak karena daftar isi adalah
  satu urutan global, bukan tiga daftar terpisah.
- **Melarang `note` pada layout list.** Diamandemen karena `note` adalah
  speaker notes, bukan bar visual, sehingga tidak memengaruhi layout. Deck ERP
  18 slide memakai `list` untuk Kesimpulan dan kehilangan note karena larangan
  lama.
- **Membiarkan sample lebih pendek dari jumlah baris shape.** Ditolak karena
  generator akan membuat baris tanpa teks contoh dan menyembunyikan kesalahan
  spec; sample wajib cukup untuk seluruh baris.
