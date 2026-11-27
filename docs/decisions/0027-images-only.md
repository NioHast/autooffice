# ADR 0027: Pipeline Images-Only

- Status: diterima; implementasi engine selesai
- Tanggal: 2026-11-28
- Menggantikan: [ADR 0014](0014-plantuml.md)
- Terkait: [panduan figures](../user/figures.md),
  [alur kerja](../user/workflows.md), [panduan PlantUML](../user/plantuml.md)

## Konteks

ADR 0014 menjadikan PlantUML sebagai mesin diagram di dalam engine. Sumber
diagram ditulis sebagai fence `{.plantuml ...}` di `document.md` atau sebagai
block `diagram` dengan berkas `.puml` di `deck.yaml`. Saat build, engine
menjalankan Java dan `plantuml.jar`, merender PNG, lalu menyisipkan PNG ke DOCX
atau PPTX.

Model itu membuat engine bergantung pada Java, versi PlantUML, dan layout
Smetana. Setiap perubahan diagram menuntut render ulang saat build, cache
menjadi bagian dari perilaku engine, dan dua jalur DOCX/deck memiliki aturan
environment yang berbeda. Kegagalan Java atau PlantUML adalah kegagalan build,
bukan kegagalan authoring.

Gambar yang dipakai naskah dan deck sebenarnya hanya perlu menjadi gambar biasa
di DOCX dan PPTX. PlantUML dan matplotlib adalah alat authoring, bukan bagian
dari kontrak output. Karena itu pipeline dipisahkan menjadi dua lapisan:
authoring figures menghasilkan berkas gambar, dan engine hanya menerima gambar.

## Keputusan

1. **Engine hanya menerima PNG dan JPEG.** DOCX, PPTX, dan Slides tidak
   merender diagram, tidak membaca `.puml`, dan tidak menjalankan Java,
   PlantUML, Graphviz, atau matplotlib. Format gambar lain seperti SVG, WebP,
   GIF, dan PDF tidak diterima sebagai gambar naskah atau deck.
2. **Pipeline PlantUML di engine dihapus.** Fence `{.plantuml ...}`, block
   `diagram`, field `source` berisi `.puml`, environment
   `AUTOOFFICE_PLANTUML`/`AUTOOFFICE_JAVA`, cache PlantUML, pemeriksaan
   `doctor` untuk PlantUML, dan kode error render PlantUML tidak lagi menjadi
   bagian perilaku yang didukung.
3. **Kind `diagram` diganti `image`.** Deck merujuk berkas gambar hasil render
   lewat block `image`. DOCX memakai gambar Markdown biasa. Detail schema,
   validasi, dan kode error final untuk kind `image` ditetapkan oleh lane kode
   images-only; ADR ini hanya membekukan arah dan larangan render di engine.
4. **Figures adalah alat authoring terpisah.** Source ditulis di `figures/src/`
   (PlantUML, skrip matplotlib, atau source lain yang disepakati). Render
   menghasilkan PNG di `figures/out/` dan manifest `figures/figures.json`.
   JPEG adalah aset foto naskah atau deck, bukan output figures. Alatnya adalah
   skrip build figures di `tools/`.
5. **Manifest adalah graf source ke output.** `figures/figures.json` mencatat
   pasangan source, `output`, `source_sha256`, dan `output_sha256`. Manifest
   dihasilkan alat figures; penulis tidak menyuntingnya manual.
6. **Gate menjalankan figures-check.** Langkah `figures-check` memeriksa bahwa
   setiap diagram punya source, setiap PNG punya source, output sesuai
   manifest, dan tidak ada output basi. Mode `--check` tidak menulis berkas;
   `--strict` memperlakukan temuan sebagai kegagalan.
7. **Tidak ada Word COM.** Update field DOCX dan ekspor PDF tetap dilakukan
   pengguna di Word atau PowerPoint. Repo tidak memuat COM, `pywin32`,
   PowerShell, atau otomasi Office.

## Konsekuensi

Positif:

- Build DOCX dan PPTX tidak memerlukan Java, PlantUML, Graphviz, atau
  matplotlib. Prasyarat build kembali ke Python, `uv`, dan Pandoc.
- Build lebih cepat, deterministik, dan tidak bergantung pada versi engine
  diagram atau font authoring.
- Source graf terpisah dari output build. Engine hanya melihat gambar yang
  dirujuk, sehingga kegagalan authoring tidak menyamar sebagai kegagalan build.
- Satu jalur gambar berlaku untuk DOCX, PPTX, dan Slides. Tidak ada lagi
  perbedaan aturan environment DOCX dan deck.
- PNG dan manifest dapat direview di diff, dan figures-check menangkap output
  basi atau PNG tanpa source sebelum commit.
- Permukaan dependency mengecil; tidak ada proses eksternal baru di build.

Negatif:

- Setiap perubahan source figures harus diikuti render dan commit output serta
  manifest. Build tidak akan merender ulang secara otomatis.
- Repo menyimpan berkas biner hasil render; ukuran repo bertambah dan diff
  biner tidak informatif. Manifest dan figures-check membatasi risiko ini.
- Penulis harus memasang Java/PlantUML atau matplotlib di mesin authoring,
  tetapi tidak di mesin build.
- Diagram lama yang masih memakai fence atau block `diagram` harus dimigrasikan
  ke `image` dan output figures.
- PNG tanpa source dan output basi menjadi kesalahan gate, bukan peringatan
  yang diabaikan.

Netral:

- Diagram di Google Slides tetap berupa gambar, bukan node native.
- Nomor gambar DOCX tetap diberikan stage caption, bukan alat figures.
- PlantUML masih boleh dipakai sebagai bahasa authoring; yang dihapus adalah
  render saat build.

## Mengapa PNG dan JPEG

- **Dukungan native.** DOCX (Word/Pandoc) dan PPTX (Aspose) menyematkan PNG dan
  JPEG tanpa konversi. Tidak ada langkah normalisasi tambahan di engine.
- **PNG untuk diagram dan teks.** PNG lossless, mendukung transparansi, dan
  menjaga garis, label, serta teks tetap tajam. Ini format utama untuk output
  PlantUML dan matplotlib.
- **JPEG untuk foto.** JPEG lebih kecil untuk gambar fotografi dan tidak
  membutuhkan kanal alpha. Kualitasnya cukup untuk aset foto naskah atau deck.
- **Validasi struktur.** Keduanya punya signature dan struktur yang dapat
  diperiksa tanpa dependency: chunk PNG dengan CRC, IDAT, dan IEND; marker
  JPEG sampai EOI. Engine menolak berkas rusak, terpotong, atau format lain
  sebelum build.
- **Alternatif format ditolak.** SVG membawa referensi eksternal, font, dan
  perilaku rendering yang berbeda antar aplikasi. WebP tidak didukung native
  oleh Word dan PowerPoint. GIF mengizinkan animasi yang tidak dipakai. PDF
  bukan format gambar untuk picture di DOCX/PPTX.

## Alternatif yang ditolak

- **`!include` di source PlantUML.** Ditolak karena membuat source tidak
  self-contained, membuka path traversal dan include remote, serta menyembunyikan
  dependency antarberkas. Setiap source figures harus berdiri sendiri; potongan
  bersama diduplikasi atau disusun oleh alat figures, bukan oleh engine.
- **Word COM untuk update field dan ekspor PDF.** Ditolak karena Windows-only,
  menambah `pywin32`/PowerShell, dan mengulang keputusan ADR 0013. Update field
  dan ekspor PDF adalah langkah pengguna di Word atau PowerPoint.
- **Render diagram saat build.** Ditolak karena build menjadi bergantung pada
  Java/PlantUML/matplotlib, lambat, dan tidak deterministik antarversi. Kegagalan
  diagram juga baru terlihat saat build. Render dipindahkan ke authoring dan
  diverifikasi gate.
- **Mempertahankan PlantUML hanya untuk DOCX atau hanya untuk deck.** Ditolak
  karena mempertahankan dua jalur, dependency Java, dan aturan environment yang
  berbeda tanpa manfaat output.
- **Menyimpan source di dalam `document.md`/`deck.yaml`.** Ditolak karena
  source graf harus terpisah dari input engine dan dapat dirender ulang tanpa
  membangun DOCX/PPTX.

## Status

Diterima dan diimplementasikan. ADR ini menggantikan ADR 0014 untuk render
diagram. Kontrak PlantUML sudah dihapus; kontrak final kind `image` ada di
[kontrak skema deck](../contracts/deck-schema.md) dan
[kontrak block](../contracts/block-spec.md). Penulisan baru mengikuti alur
figures di [panduan figures](../user/figures.md).

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
