# Gambar dan Diagram

Pipeline images-only memisahkan authoring gambar dari build DOCX/PPTX. DOCX
dan PPTX hanya menerima PNG atau JPEG. PlantUML dan matplotlib adalah alat
authoring di luar engine; hasil render disimpan sebagai berkas gambar dan
dirujuk dari `document.md` atau `deck.yaml`.

Keputusan lengkap ada di [ADR 0027](../decisions/0027-images-only.md). Engine
sudah images-only: `kind: diagram` dan source `.puml` ditolak `DECK-SCHEMA`,
sedangkan fence `{.plantuml ...}` di `document.md` ditolak `DOCX-ASSET`.
Gambar dirujuk sebagai PNG/JPEG biasa.

## Daftar isi

- [Alur agent](#alur-agent)
- [Perintah](#perintah)
- [Manifest](#manifest)
- [Aturan](#aturan)
- [Merujuk gambar](#merujuk-gambar)
- [Format](#format)
- [Batas](#batas)

## Alur agent

1. Tulis source di `figures/src/`.
2. Jalankan `uv run python tools/figures/build.py --root . --render`.
3. Lihat PNG di `figures/out/`.
4. Ulangi sampai gambar sesuai.
5. Rujuk PNG di `document.md` atau `deck.yaml`.
6. Jangan edit PNG langsung.

```text
figures/src/<nama>.puml atau figures/src/<nama>.py
        |
        v
tools/figures/build.py --root . --render
        |
        v
figures/out/<nama>.png
figures/figures.json
```

Source adalah satu-satunya tempat perubahan. Bila gambar salah, perbaiki source
lalu render ulang. Menyunting `figures/out/` akan ditimpa render berikutnya dan
gagal di pemeriksaan berikutnya.

## Perintah

```bash
uv run python tools/figures/build.py --root . --render
uv run python tools/figures/build.py --root . --check
uv run python tools/figures/build.py --root . --strict
```

| Flag | Arti |
| --- | --- |
| `--root DIR` | Wajib. Akar proyek yang memuat `figures/`; gunakan `.` dari akar proyek. |
| `--render` | Render semua source, tulis PNG ke `figures/out/`, validasi PNG, lalu tulis manifest secara atomik. |
| `--check` | Periksa manifest, hash source, hash output, keberadaan berkas, dan keamanan path tanpa menulis berkas. |
| `--strict` | Jalankan `--check`, lalu render ulang setiap source ke direktori sementara dan bandingkan byte dengan PNG yang ada. |

`--render`, `--check`, dan `--strict` saling eksklusif; tepat satu wajib
dipilih. Kode keluar: 0 bersih, 1 masalah render/manifest, 2 pemakaian salah.

`--check` tidak memerlukan Java atau PlantUML. `--render` dan `--strict`
menjalankan toolchain source: `.puml` memerlukan `AUTOOFFICE_JAVA` dan
`AUTOOFFICE_PLANTUML`, sedangkan `.py` dijalankan dengan Python yang sama
dengan skrip figures. Skrip `.py` menerima path output sebagai argumen dan
wajib menulis PNG ke path itu.

`figures-check` adalah langkah gate (`tools/quality/check_figures.py`) yang
memeriksa setiap proyek figures dengan pemeriksaan yang sama seperti `--check`.
Gate tidak merender ulang; `--render` dijalankan terpisah saat authoring. Jalankan
`--check` manual bila ingin diagnosis sebelum commit.

## Manifest

`figures/figures.json` adalah object JSON yang memetakan source ke output.
Setiap entri memuat:

```json
{
  "figures/src/alur-pengajuan.puml": {
    "output": "figures/out/alur-pengajuan.png",
    "source_sha256": "<sha256>",
    "output_sha256": "<sha256>"
  }
}
```

Path memakai pemisah POSIX, relatif terhadap akar proyek, tanpa `..`, dan wajib
di bawah `figures/src/` atau `figures/out/`. Manifest dihasilkan alat figures
dan tidak boleh disunting manual. Jangan membuat pasangan source/output dengan
copy, `md5sum`, atau skrip ad hoc; semua penulisan output harus lewat alat
figures.

## Aturan

- Setiap diagram wajib punya source di `figures/src/`.
- PNG hanya boleh dihasilkan oleh alat figures; lihat
  [ADR 0027](../decisions/0027-images-only.md).
- Dilarang PNG tanpa source.
- Dilarang mengedit PNG/JPEG di `figures/out/`.
- Dilarang menyinkronkan aset dengan copy atau hash manual.
- Jangan merujuk `figures/src/` dari `document.md` atau `deck.yaml`; engine
  hanya membaca gambar hasil render.
- Nama output mengikuti stem source. Ganti nama lewat source dan render ulang,
  bukan dengan memindahkan berkas output.
- Jangan menulis `kind: diagram`; gunakan `image` dengan PNG/JPEG.
- Jangan menulis fence `{.plantuml ...}` di `document.md`; render source lalu
  rujuk PNG hasilnya.

JPEG boleh dipakai untuk foto yang tidak punya source render. PNG selalu
dianggap hasil figures dan wajib punya source. Bila ada PNG lama tanpa source,
buat source yang menghasilkannya atau hapus PNG itu; pemeriksaan figures akan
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

Layout yang memakai slot `diagram1` juga menerima block `image` yang sama,
misalnya `examples/demo-deck/deck.yaml`:

```yaml
diagram1:
  source: "figures/out/01-authoring-flow.png"
  alt: "Diagram alur authoring deck dari tulis YAML, check, build, sampai verifikasi output"
```

`source` menerima PNG atau JPEG. `kind: diagram` dan source `.puml` ditolak
`DECK-SCHEMA`; fence `{.plantuml ...}` di `document.md` ditolak `DOCX-ASSET`.
Path relatif terhadap `document.md` atau `deck.yaml`, memakai pemisah `/`;
path absolut, URL, dan `..` ditolak. Gambar DOCX wajib memakai bentuk inline
`![alt](path)`; reference-style `![alt][ref]`, `![alt][]`, dan `![alt]`
ditolak `DOCX-ASSET` dengan pesan yang meminta bentuk inline. URL `http(s)` dan
`data:` juga ditolak; unduh gambar ke folder dokumen sebagai PNG/JPEG lebih
dulu.

## Format

| Format | Pemakaian | Catatan |
| --- | --- | --- |
| PNG | Diagram, bagan, teks, tangkapan layar | Lossless, transparan, dan tajam untuk garis serta label. |
| JPEG | Foto | Lebih kecil untuk gambar fotografi; tanpa transparansi. |

Alat figures menghasilkan PNG. JPEG dipakai untuk foto dan tidak dikelola oleh
alat figures. SVG, WebP, GIF, dan PDF bukan format gambar yang diterima engine.

## Batas

- Build DOCX/PPTX tidak menjalankan Java, PlantUML, Graphviz, atau matplotlib.
- Update field DOCX dan ekspor PDF dilakukan pengguna di Word atau PowerPoint,
  bukan oleh agent.
- Jangan mengedit DOCX/PPTX hasil build. Perbaiki `document.md` atau `deck.yaml`
  lalu build ulang.
