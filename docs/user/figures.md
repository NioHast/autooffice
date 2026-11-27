# Gambar dan Diagram

Pipeline images-only memisahkan authoring gambar dari build DOCX/PPTX. DOCX
dan PPTX hanya menerima PNG atau JPEG. PlantUML dan matplotlib adalah alat
authoring di luar engine; hasil render disimpan sebagai berkas gambar dan
dirujuk dari `document.md` atau `deck.yaml`.

Keputusan lengkap ada di [ADR 0027](../decisions/0027-images-only.md). Selama
lane kode images-only belum merge, engine lama masih menerima fence PlantUML
dan block `diagram`; jangan menulis input baru dengan bentuk itu. Detail schema
kind `image` menyusul setelah lane kode merge.

## Alur agent

1. Tulis source di `figures/src/`.
2. Jalankan `uv run python tools/figures/build.py --render`.
3. Lihat PNG di `figures/out/`.
4. Ulangi sampai gambar sesuai.
5. Rujuk PNG di `document.md` atau `deck.yaml`.
6. Jangan edit PNG langsung.

```text
figures/src/<nama>.puml atau figures/src/<nama>.py
        |
        v
tools/figures/build.py --render
        |
        v
figures/out/<nama>.png
figures/figures.json
```

Source adalah satu-satunya tempat perubahan. Bila gambar salah, perbaiki source
lalu render ulang. Menyunting `figures/out/` akan ditimpa render berikutnya dan
gagal di figures-check.

## Perintah

```bash
uv run python tools/figures/build.py --render
uv run python tools/figures/build.py --check
uv run python tools/figures/build.py --check --strict
```

| Perintah | Arti |
| --- | --- |
| `--render` | Render semua source, tulis PNG/JPEG ke `figures/out/`, lalu perbarui manifest. |
| `--check` | Periksa source, output, dan manifest tanpa menulis berkas. |
| `--strict` | Jalankan pemeriksaan dengan temuan diperlakukan sebagai kegagalan. |

Gate menjalankan langkah `figures-check`, yang memakai pemeriksaan yang sama
dengan `--check`. Jalankan `--check` sebelum commit setelah mengubah source
atau output. `--render` bukan bagian gate karena gate tidak boleh menulis.

## Manifest

`figures/figures.json` adalah manifest source ke output. Isinya mencatat source,
output, format, dan hash. Manifest dihasilkan alat figures dan tidak boleh
disunting manual. Jangan membuat pasangan source/output dengan copy, `md5sum`,
atau skrip ad hoc; semua penulisan output harus lewat alat figures.

Detail schema manifest menyusul bersama lane kode figures. Sampai saat itu,
perlakukan manifest sebagai berkas generated: baca untuk diagnosis, jangan
ubah isinya.

## Aturan

- Setiap diagram wajib punya source di `figures/src/`.
- PNG hanya boleh dihasilkan oleh alat figures; lihat
  [ADR 0027](../decisions/0027-images-only.md).
- Dilarang PNG tanpa source.
- Dilarang mengedit PNG/JPEG di `figures/out/`.
- Dilarang menyinkronkan aset dengan copy atau hash manual.
- Jangan merujuk `figures/src/` dari `document.md` atau `deck.yaml`; engine
  hanya membaca gambar hasil render.
- Nama output mengikuti nama source. Ganti nama lewat source dan render ulang,
  bukan dengan memindahkan berkas output.

JPEG boleh dipakai untuk foto yang tidak punya source render. PNG selalu
dianggap hasil figures dan wajib punya source. Bila ada PNG lama tanpa source,
buat source yang menghasilkannya atau hapus PNG itu; figures-check akan
menolak PNG tanpa source.

## Merujuk gambar

DOCX memakai gambar Markdown biasa. Alt text menjadi caption dan wajib tidak
kosong.

```markdown
![Alur pengajuan cuti](figures/out/alur-pengajuan.png)
```

Deck memakai block `image` dengan `source` dan `alt`. Block `diagram` dan
berkas `.puml` adalah bentuk lama yang dicabut ADR 0027.

```yaml
image1:
  source: "figures/out/alur-pengajuan.png"
  alt: "Diagram alur pengajuan cuti dari formulir sampai keputusan"
```

Path relatif terhadap `document.md` atau `deck.yaml`, memakai pemisah `/`.
Jangan menulis path absolut, URL, atau `..`.

## Format

| Format | Pemakaian | Catatan |
| --- | --- | --- |
| PNG | Diagram, bagan, teks, tangkapan layar | Lossless, transparan, dan tajam untuk garis serta label. |
| JPEG | Foto | Lebih kecil untuk gambar fotografi; tanpa transparansi. |

SVG, WebP, GIF, dan PDF bukan format gambar yang diterima engine. PlantUML
menghasilkan PNG; matplotlib dapat menghasilkan PNG atau JPEG sesuai kebutuhan.

## Batas

- Build DOCX/PPTX tidak menjalankan Java, PlantUML, Graphviz, atau matplotlib.
- Update field DOCX dan ekspor PDF dilakukan pengguna di Word atau PowerPoint,
  bukan oleh agent.
- Jangan mengedit DOCX/PPTX hasil build. Perbaiki `document.md` atau `deck.yaml`
  lalu build ulang.
- Rincian kontrak kind `image`, kode error, dan perilaku figures-check final
  ditetapkan lane kode images-only. Halaman ini akan diperbarui setelah lane
  itu merge.
