# ADR 0030: Kontrak Kualitas Struktural Deck

- Status: diterima
- Tanggal: 2026-11-30
- Pemilik: deck owner
- Keputusan terkunci: L04, L06
- Rujukan: [kontrak kualitas deck](../contracts/deck-quality.md),
  [kontrak schema deck](../contracts/deck-schema.md),
  [kontrak layout](../contracts/layout-spec.md), dan
  [ADR 0029](0029-deck-toc-list.md)

## Konteks

Deck v2 sudah menolak schema, template, copy, transkrip, aset, dan overflow yang
tidak valid. Belum ada penjagaan terhadap deck yang lolos semua pemeriksaan itu
tetapi terlalu monoton secara struktural: seluruh isi berupa prosa berurutan,
satu layout mendominasi hampir semua slide, atau deck tidak memakai satu pun
layout visual.

Tanpa aturan ini, `check` menyatakan deck bersih dan `build` menulis PPTX
walaupun hasilnya hanya kumpulan slide teks. Author juga tidak mendapat sinyal
sebelum render. Di sisi lain, saran layout harus dapat langsung dipakai:
menyarankan layout yang belum ada di `LAYOUT_NAMES` membuat pesan error tidak
dapat ditindaklanjuti.

## Keputusan

1. Kode error baru `DECK-FLAT` dengan pesan error, bukan warning. Registry
   `autooffice.deck.errors` menjadi sumber kode; tabel generated di
   `docs/dev/error-codes.md` ikut diperbarui.
2. Empat aturan berada di modul murni
   `src/autooffice/deck/quality/flat.py`:
   - prosa lebih dari 30 persen slide isi dan total slide minimal 4;
   - satu layout muncul lebih dari 50 persen slide isi dan total slide minimal
     6;
   - tidak ada satu pun layout visual;
   - tiga slide prosa atau lebih berurutan.
3. Slide isi adalah semua slide kecuali `cover` dan `closing`. Keduanya
   dikecualikan dari pembilang dan penyebut rasio aturan 1 dan 2, tetapi total
   slide untuk ambang minimal tetap menghitung seluruh slide. Aturan visual dan
   urutan memindai semua slide.
4. Slide prosa adalah layout `prose` dengan body paragraf teks. Body `code` dan
   `quote` bukan prosa naratif: tidak dihitung untuk rasio dan memutus urutan.
   Slide `prose` tanpa blok body tetap dianggap prosa agar IR minimal dapat
   diuji.
5. Layout visual adalah `image-full`, `image-split`, `image-split-cards`,
   `table`, `chart`, `chart-split`, `diagram`, `cards-3`, `cards-2`,
   `comparison`, `matrix`, dan `flow`. `diagram` adalah layout visual yang sudah
   tersedia. `cards-2` dan `image-split-cards` tetap berada di himpunan visual
   untuk menjaga kontrak saat layout ditambahkan, tetapi tidak boleh muncul
   dalam saran sampai layout itu benar-benar ada di `LAYOUT_NAMES`.
6. Saran pesan hanya memakai layout yang tersedia:
   - aturan prosa, urutan prosa, dan rasio layout: `cards-3`, `image-split`,
     `table`, `chart`, atau `list`;
   - aturan tanpa layout visual: `image-split`, `diagram`, `table`, `chart`,
     atau `cards-3`.
   `list` tidak disarankan untuk aturan tanpa layout visual karena bukan layout
   visual.
7. Pemeriksaan dipanggil dari `validate_deck_inputs` setelah template, copy,
   transkrip, dan aset. Dengan demikian `check`, `build --target pptx`,
   `build --target slides`, `--dry-run`, `build_deck()`, dan `build_slides()`
   memakai aturan yang sama. Build gagal sebelum direktori output, workspace,
   draft, state, atau manifest dibuat.

## Konsekuensi

- Deck yang terlalu monoton gagal lebih awal dan tidak meninggalkan output
  parsial. `check --json` menampilkan semua issue `DECK-FLAT` dengan severity
  `error`, kode, path slide, dan pesan yang menyebut persentase atau urutan.
- Ambang rasio memakai perbandingan bilangan bulat. Tepat 30 persen dan tepat
  50 persen lulus; nilai di atasnya gagal.
- `cover` dan `closing` tidak memperkecil rasio isi. Deck `cover + 1 prose + 1
  table + closing` tetap dianggap 1 dari 2 slide isi untuk aturan prosa.
- Menambah layout visual baru hanya memerlukan perubahan himpunan di modul
  quality dan kontrak. Mengubah saran pesan ke layout baru memerlukan layout
  tersebut benar-benar terdaftar di `LAYOUT_NAMES`.
- Fixture test lama yang memakai deck satu sampai tiga slide perlu ditambah satu
  slide visual karena aturan tanpa layout visual tidak memiliki ambang minimal.
  Perubahan ini hanya menyentuh fixture test, bukan template, geometri, deck
  demo, atau baseline.
- Tidak ada perubahan template, geometry, token, atau output demo.

## Alternatif yang ditolak

- **Menjadikan `DECK-FLAT` warning.** Ditolak karena output tetap dianggap
  berhasil meskipun deck tidak layak dipresentasikan.
- **Menghitung `cover` dan `closing` dalam rasio.** Ditolak karena keduanya
  slide struktural; deck pendek akan tampak lebih bervariasi daripada isinya.
- **Menghitung semua layout `prose` termasuk code dan quote sebagai prosa.**
  Ditolak karena code dan quote bukan paragraf prosa dan sudah memberi variasi
  visual. Aturan urutan hanya menangkap prosa naratif.
- **Menyarankan `cards-2` dan `image-split-cards` sekarang.** Ditolak karena
  kedua nama belum ada di `LAYOUT_NAMES`; saran harus dapat dipakai tanpa
  menunggu lane lain.
- **Memasukkan `diagram` sebagai non-visual.** Ditolak karena `diagram` adalah
  layout gambar penuh yang sama-sama memberi variasi visual seperti
  `image-full`.
- **Memeriksa hanya di CLI check.** Ditolak karena pemanggil API `build_deck()`
  dan `build_slides()` juga harus mendapat jaminan yang sama.
