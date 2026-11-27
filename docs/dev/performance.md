# Performance dan Cache

Repo ini tidak memiliki suite benchmark deck atau marker `slow` khusus untuk
deck besar. Gate default menjaga determinisme dan correctness, bukan angka
waktu absolut. Dokumen ini mencatat cache yang ada dan cara membaca performa
build tanpa mengklaim benchmark yang tidak dijalankan.

## Yang memengaruhi waktu build

- Jumlah slide dan jumlah shape template per slide.
- Jumlah gambar yang dibaca dan dinormalisasi; WebP dikonversi ke PNG.
- Jumlah diagram PlantUML yang belum ada di cache.
- Jumlah ekspresi math yang belum ada di cache OMML.
- Waktu Aspose menyimpan PPTX dan verifier membaca seluruh slide.
- Jumlah chart native dan workbook tertanam.
- Target `slides`: upload, snapshot, preflight, Sheets, dan linked chart.

Tidak ada pengukuran teks runtime untuk shape umum. Satu-satunya pengukuran
tambahan adalah tinggi tabel.

## Cache PlantUML deck

- Lokasi: mengikuti [kontrak PlantUML](../contracts/plantuml.md).
- Nama entri: SHA-256 dari isi sumber dan opsi render.
- Isi: PNG tervalidasi.
- Entri rusak dibuat ulang, tetapi symlink/junction di `.autooffice` termasuk
  cache ditolak CLI dengan `CLI-STATE-PATH` sebelum render; hapus manual.
  Renderer tidak memperbaiki symlink.
- Cache tidak mengubah output; ia hanya menghindari render ulang.
- Sumber di atas 1.000.000 byte ditolak sebelum render.

## Cache math OMML

- Lokasi: `.autooffice/cache/omml/` di samping `deck.yaml`.
- Nama entri: SHA-256 dari format cache, jenis math, dan LaTeX.
- Isi: elemen XML math yang sudah divalidasi.
- Cache ditulis atomik dengan timestamp tetap.
- Cache hanya dipakai bila XML masih memuat bentuk `a14:m`/`m:oMath` yang
  diharapkan.
- Kegagalan Pandoc tidak di-cache sebagai hasil sukses.

## Cache PlantUML DOCX

Cache DOCX memakai mekanisme terpisah dengan sidecar metadata dan fingerprint
executable. Detailnya ada di
[kontrak PlantUML](../contracts/plantuml.md#cache). Cache deck dan cache DOCX
tidak saling bergantung.

## Determinisme

- Input, template, dan theme yang sama harus menghasilkan struktur dan isi
  yang sama.
- Urutan map dan set diurutkan eksplisit di bagian yang memengaruhi output.
- ZIP PPTX dan workbook tertanam memakai timestamp tetap.
- Manifest tidak memuat durasi sebagai penentu identitas output.
- Dua build dapat berbeda durasi, tetapi hash output harus sama bila input dan
  environment sama.

## Menjalankan verifikasi

```bash
uv run pytest tests/deck -q
uv run pytest tests/deck/slides -q
uv run python tools/quality/gate.py
```

Tidak ada perintah benchmark resmi. Bila benchmark ditambahkan, ia harus
memakai fixture tetap, tidak memanggil Google, dan tidak menjadi gate blocking
sampai ambangnya stabil.

## Interpretasi

- Jangan menyimpulkan performa dari satu mesin pengembangan.
- Perbedaan hash biasanya berasal dari timestamp, urutan iterasi, path kerja,
  atau environment, bukan dari kecepatan.
- Cache tidak menggantikan verifier. Output tetap diverifikasi setelah render.
- Tes tidak memakai jaringan atau Office. Target `slides` memakai fake client
  di test.

## Terkait

- [testing.md](testing.md): cara menjalankan tes dan prinsip test.
- [quality-gates.md](quality-gates.md): urutan gate lokal.
- [contracts/plantuml.md](../contracts/plantuml.md): cache dan batas PlantUML.
