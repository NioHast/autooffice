# ADR 0028: Kicker Wajib dan Note sebagai Speaker Notes

- Status: diterima
- Tanggal: 2026-11-30
- Pemilik: deck owner
- Keputusan terkunci: L06, L23
- Rujukan: [ADR 0025](0025-deck-grid-areas.md),
  [kontrak layout](../contracts/layout-spec.md),
  [kontrak schema deck](../contracts/deck-schema.md),
  [kontrak renderer](../contracts/pptx-renderer.md), dan
  [kontrak copy](../contracts/copy.md)

## Konteks

Template deck v2 mewarisi bar `note` dari desain lama. Bar itu memakan area
kanvas, punya token tinggi sendiri, dan membingungkan dengan speaker notes yang
sudah didukung `SlideIR.notes`. Pada saat yang sama, hanya sebagian layout
memiliki kicker, sehingga header antarlayout tidak konsisten. `image-split`
juga menaruh gambar di tengah area sehingga teks body dan gambar tidak rata
atas.

Review tahap layout fixes menemukan tiga hal yang perlu ditutup: locator copy
untuk speaker notes berubah dari `sXX.notes` menjadi `sXX.note`, kapasitas
code/quote memakai tinggi shape mentah padahal body `image-split` memakai
padding atas, dan kicker panjang dapat membungkus ke judul.

## Keputusan

1. Kicker wajib pada semua layout non-cover; cover menerima kicker opsional.
   Kicker memakai area `0,55 in`, tinggi `0,24 in`, 11 pt bold accent, dan
   kapital. Kicker wajib muat satu baris; build gagal **DECK-FIT** di
   `slides[N].kicker` bila membungkus.
2. Field slide `note` adalah speaker notes. Nilainya string tidak kosong atau
   `false`. `false` dan field yang dihilangkan berarti tanpa notes; `null`,
   string kosong, dan tipe lain ditolak **DECK-SCHEMA**. `notes` lama tetap
   diterima sebagai alias, tetapi tidak boleh ditulis bersamaan.
3. Tidak ada lagi area, surface, shape, role, atau token geometri `note` di
   template. Setelah PPTX disimpan, notes ditulis ke notes slide dengan
   python-pptx dan diverifikasi persis terhadap payload.
4. Copy checker mempertahankan locator diagnostik stabil `sXX.notes`. Allow
   menerima `sXX.notes` dan alias field baru `sXX.note` agar `copy.yaml` lama
   tidak rusak.
5. Body `image-split` memakai `surface: card` dengan `text_box: surface`:
   gambar dan body rata atas, padding atas menjadi margin teks, dan kapasitas
   code/quote memakai tinggi efektif setelah padding, bukan tinggi shape
   mentah.

## Konsekuensi

- Template kedua tema dan kedua artefak demo harus di-rebaseline. Hash
  `templates.sha256`, `deck-baseline.json`, README demo, test corpus, dan
  baseline.md berubah.
- Demo 29 slide kini memakai kicker di semua slide dan 17 speaker notes.
  Kalimat demo yang menyebut note sebagai elemen penutup diganti menjadi
  speaker notes.
- Output yang kicker-nya terlalu panjang gagal build, bukan menabrak judul.
  Code/quote yang pas di shape tetapi masuk padding bawah juga gagal
  **DECK-FIT**.
- Tidak ada perubahan baseline DOCX, dependency, atau layout `toc`/`list`.
- `note` kosong eksplisit hanya boleh lewat `false`; `null` dan `""` bukan
  cara mematikan notes.

## Alternatif yang ditolak

- **Mempertahankan bar note.** Ditolak karena bersaing dengan speaker notes,
  memakan kanvas, dan memaksa token tinggi yang tidak dipakai lagi.
- **Membiarkan `note: null` atau `""` sebagai kosong.** Ditolak karena dua
  representasi kosong yang tidak eksplisit menyulitkan validasi dan migrasi;
  `false` sudah menjadi penanda kosong yang jelas.
- **Hanya menerima locator `sXX.note`.** Ditolak karena `copy.yaml` dan
  diagnostic lama memakai `sXX.notes`; perubahan locator akan memunculkan
  temuan yang sudah di-allow.
- **Membiarkan kicker membungkus.** Ditolak karena kicker berbagi ruang dengan
  judul dan tidak ada autofit; membungkus berarti tabrakan visual.
- **Menghitung kapasitas code/quote dari tinggi shape mentah.** Ditolak karena
  padding atas `text_box: surface` bukan ruang teks; teks akan dilaporkan muat
  lalu terpotong di padding.
