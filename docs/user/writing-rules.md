# Aturan Menulis

Panduan ini merangkum aturan prosa yang dipakai repo. Aturan ini bersifat
editorial; paket AutoOffice tidak menyertakan pemeriksa prosa terpisah.

## Daftar isi

- [Kontrak yang tidak berubah](#kontrak-yang-tidak-berubah)
- [Nada](#nada)
- [Kalimat dan paragraf](#kalimat-dan-paragraf)
- [Klaim dan sitasi](#klaim-dan-sitasi)
- [Istilah asing](#istilah-asing)
- [Glosarium](#glosarium)
- [Pemeriksaan otomatis](#pemeriksaan-otomatis)
- [Copy checker deck](#copy-checker-deck)
- [Checklist editorial](#checklist-editorial)
- [Presedensi](#presedensi)
- [Contoh](#contoh)

## Kontrak yang tidak berubah

1. Fakta, angka, satuan, sitasi, kutipan, nama, dan arah hubungan tidak boleh
   berubah saat menyunting prosa.
2. Jangan mengarang rujukan. Tulis `TODO-SITASI: <klaim>` bila sumber belum
   tersedia.
3. Jangan menebak istilah asing. Tetapkan satu bentuk, lalu daftarkan istilah
   asing di `terms.txt` bila istilah itu perlu dimiringkan.
4. Jangan menyunting DOCX (Word) atau PPTX hasil build. Perbaiki `document.md`
   atau `deck.yaml`.
5. Jangan memindahkan, menghapus, atau mengganti sitasi saat menyunting prosa.
6. Jangan memakai em dash.

## Nada

- Tulis kalimat berita, bukan sapaan atau ajakan kepada pembaca.
- Awali bagian dengan unsur konkret: angka, nama tempat, lembaga, atau
  peristiwa bertanggal.
- Samakan kekuatan klaim dengan bukti. Pakai `berhubungan` untuk korelasi dan
  `berpengaruh` hanya bila ada uji yang mendukung.
- Jangan menilai karya sendiri dengan kata seperti `inovatif`, `efektif`, atau
  `menarik`.
- Hapus kata penekan yang tidak mengubah makna, misalnya `sangat`,
  `benar-benar`, `tentu saja`, `pada dasarnya`, dan `secara umum`.

## Kalimat dan paragraf

- Awali kalimat dengan subjek berupa nomina atau frasa nomina.
- Jaga kalimat di bawah 35 kata dan pakai satu predikat utama.
- Pakai `di mana` hanya sebagai kata tanya. Sebagai perangkai, pilih `yang`,
  `tempat`, atau `saat`.
- Ganti `hal ini` dan `hal tersebut` dengan nomina yang ditunjuk.
- Tulis satu gagasan per paragraf. Panjang wajar 3 sampai 7 kalimat atau 80
  sampai 150 kata; paragraf di atas 200 kata dipecah.
- Hubungkan paragraf lewat isi, bukan dengan `Selain itu`, `Oleh karena itu`,
  atau `Lebih lanjut` di awal setiap paragraf.
- Gunakan butir hanya untuk prosedur, kriteria, atau rumusan.

## Klaim dan sitasi

- Beri sitasi pada setiap klaim faktual: angka, proporsi, hubungan
  antarvariabel, temuan penelitian lain, definisi yang diperdebatkan, dan isi
  kebijakan.
- Jangan menulis angka tanpa sumber. Data sendiri bersumber dari tabel,
  gambar, atau lampiran.
- Verifikasi kutipan pada sumber aslinya.
- Satu klaim cukup satu sitasi utama. Sitasi berderet hanya bila beberapa
  sumber memang dibandingkan.
- Jangan menulis daftar pustaka manual; daftar dibentuk dari `references.bib`.

## Istilah asing

- Tulis istilah asing yang belum diserap apa adanya di Markdown. Build memberi
  style `ForeignTerm` (miring dan `en-US`) pada istilah yang terdaftar di
  glosarium.
- Tulis istilah yang sudah diserap KBBI (Kamus Besar Bahasa Indonesia) dengan
  tegak: mikrokontroler, sensor, daring, unduh.
- Jangan menebak status serapan atau padanan. Bila ragu, pilih satu bentuk yang
  dipakai konsisten dan minta review editorial.
- Tetapkan satu bentuk untuk satu konsep dan pakai di seluruh naskah.
- Pada kemunculan pertama, tulis kepanjangan lalu singkatan:
  `Internet of Things` (`IoT`).
- Nama diri, nama algoritma, nama produk, standar, lambang satuan, dan nama
  takson tidak diterjemahkan.
- Jangan memakai penanda istilah khusus; pipeline hanya membaca glosarium
  `terms.txt` dan tidak memproses penanda lain.

## Glosarium

Glosarium naskah berada di `terms.txt` di samping `document.md`. Formatnya satu
istilah per baris; baris kosong dan baris berawalan `#` diabaikan. Tidak ada
header dan tidak ada kolom tambahan.

```text
# Istilah asing pada laporan ini
machine learning
data
Internet of Things
```

Kunci `glossary` di front matter menunjuk berkas lain bila nama atau lokasinya
berbeda:

```yaml
glossary: istilah/terms.txt
```

Pipeline membaca `terms.txt` secara otomatis saat build. Istilah yang cocok
pada section body dan back (prosa dan catatan kaki) menjadi span
`ForeignTerm`, sedangkan heading, caption, sel tabel, kode, math, dan link tidak
diubah. Entri daftar pustaka hasil citeproc tidak ditandai. Sampul, front matter
(termasuk daftar isi) tidak diproses; lampiran pada back matter tetap diproses.
Pencocokan tidak membedakan huruf besar-kecil, hanya pada kata utuh, dan
memilih istilah terpanjang lebih dulu.

Bila kunci `glossary` diisi tetapi berkasnya tidak ada, build gagal dengan
`TERMS-GLOSSARY`. Istilah duplikat dengan ejaan casefold yang sama ditolak
dengan `TERMS-DUPLICATE`. Tidak ada flag build tambahan untuk mengaktifkan
glosarium.

## Pemeriksaan otomatis

AutoOffice tidak menyertakan pemeriksa prosa terpisah. `autooffice check`
memvalidasi skema front matter, caption tabel, alt text gambar, dan urutan
heading body, bukan gaya prosa. Glosarium divalidasi saat build, bukan saat
`check`. Aturan di halaman ini dipakai saat review editorial.

## Copy checker deck

Deck memakai copy checker deterministik: tidak ada LLM, tidak ada jaringan, dan
tidak ada pemeriksaan selera. Hanya tiga rule yang didukung:

| Rule | Yang ditolak | Sifat |
| --- | --- | --- |
| `banned_phrases` | Frasa stok Indonesia dan Inggris | error |
| `dash` | Em dash U+2014 dan en dash U+2013 | error |
| `sentence_length` | Kalimat lebih dari 25 kata (dapat dikonfigurasi) | warning |

Error menghentikan build sebelum render; warning dicetak dan build tetap jalan.
Escape hatch hanya `copy.yaml`: severity, disable, atau allowlist dengan alasan.
Nama rule lama di luar tiga rule itu ditolak saat load dengan
`DECK-COPY-UNSUPPORTED-RULE`; daftar dan detail ada di
[kontrak copy](../contracts/copy.md). Kriteria di baliknya tetap bisa dipakai
sebagai checklist editorial, bukan gate mesin.

## Checklist editorial

- Setiap klaim penting punya angka, nama, atau sumber.
- Tidak ada superlatif tanpa pembanding dan tidak ada atribusi samar.
- Setiap kalimat membawa satu informasi baru; pembuka langsung menyebut hal
  konkret.
- Daftar memakai jumlah item sesuai isi, bukan demi irama.
- Label dua fragmen sudah diganti frasa benda yang jelas.
- Istilah teknis dan angka tidak diubah hanya demi gaya.
- Transkrip Indonesia dan Inggris menyampaikan isi yang sama.

Alur kerja: tulis naskah dalam bahasa utama deck, jalankan `check` atau `build`,
perbaiki seluruh error, tinjau warning, lalu jalankan checklist ini sebelum
review manusia.

## Presedensi

1. Fakta: angka, sitasi, kutipan, nama, dan arah hubungan.
2. Pedoman kampus dan format `undip-msi`.
3. Panduan ini.

## Contoh

```text
Sebelum:
Di era digital ini, tidak dapat dipungkiri bahwa pipeline build sering gagal.

Sesudah:
Pipeline build gagal pada 3 dari 10 percobaan.
```

```text
Sebelum:
Dari hasil pengujian menunjukkan bahwa waktu build turun 42%.

Sesudah:
Hasil pengujian menunjukkan bahwa waktu build turun 42%.
```

```text
Sebelum:
Sistem ini bukan cepat, tetapi boros.

Sesudah:
Sistem ini tidak cepat, tetapi boros.
```

Atribusi: kaidah Ejaan Bahasa Indonesia, Kamus Besar Bahasa Indonesia, dan Tata
Bahasa Baku Bahasa Indonesia. Sebagian kaidah dalam panduan ini diadaptasi dari
proyek naskah-id (MIT). Teks lisensi ada di `LICENSE`.
