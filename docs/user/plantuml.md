# PlantUML untuk Authoring

PlantUML adalah alat authoring di luar engine AutoOffice. Engine DOCX/PPTX
hanya menerima PNG/JPEG dan tidak menjalankan Java atau PlantUML. Status
keputusan ada di [ADR 0027](../decisions/0027-images-only.md); alur render ada
di [panduan figures](figures.md).

Halaman ini menjelaskan cara memakai PlantUML untuk menghasilkan source gambar.
AutoOffice tidak menerima fence `{.plantuml ...}` di `document.md` atau block
`diagram` di `deck.yaml`; kedua bentuk itu ditolak. Jangan menulis diagram inline di naskah atau deck.

## Alur

1. Tulis satu diagram per berkas di `figures/src/`.
2. Render lewat alat figures:
   `uv run python tools/figures/build.py --root . --render`.
3. Rujuk PNG hasil render di `figures/out/` dari `document.md` atau
   `deck.yaml`.

Alat figures memakai PlantUML secara lokal dan menulis PNG ke `figures/out/`.
Jangan menjalankan PlantUML langsung untuk menimpa output figures; render
manual hanya untuk memeriksa sintaks.

## Prasyarat

- Java 21 atau lebih baru.
- PlantUML 1.2026.10 atau lebih baru, berupa `plantuml.jar`.

AutoOffice tidak memasang keduanya. Versi acuan dokumentasi adalah PlantUML
1.2026.10; alat figures yang menetapkan versi finalnya.

```bash
java -version
java -jar plantuml.jar -version
```

## Sintaks

Satu berkas sebaiknya memuat satu diagram di antara `@startuml` dan `@enduml`:

```plantuml
@startuml
start
:Ajukan formulir;
if (Lengkap?) then (ya)
  :Verifikasi;
else (tidak)
  :Kembalikan ke pemohon;
endif
stop
@enduml
```

Layout gambar mengikuti bawaan PlantUML. Alat figures tidak menambahkan pragma
layout; Smetana hanya aktif bila source menulis `!pragma layout smetana`.
Periksa sintaks tanpa menulis gambar:

```bash
java -jar plantuml.jar -check-syntax -secure figures/src/alur-pengajuan.puml
```

## Keamanan

- Jalankan PlantUML dengan `-secure`; `!include` dan akses berkas atau URL dari
  diagram ditolak.
- Jangan memakai server, upload diagram, atau layanan online.
- Source figures harus self-contained. Potongan bersama disalin ke berkas atau
  disusun oleh alat figures, bukan lewat include tersembunyi.
- Path source dan output relatif terhadap akar proyek; jangan menulis path
  absolut atau `..`.

## Batas

- PlantUML tidak dijalankan saat build DOCX/PPTX.
- Output yang dirujuk engine adalah PNG/JPEG di `figures/out/`, bukan `.puml`.
- Update field DOCX dan ekspor PDF tetap dilakukan pengguna di Word atau
  PowerPoint.

## Troubleshooting

| Gejala | Sebab | Tindakan |
| --- | --- | --- |
| `java: command not found` | Java tidak ada di `PATH` | Pasang Java 21 dan pastikan executable-nya bisa dipanggil. |
| Sintaks ditolak | Directive tidak didukung `-secure` atau sintaks salah | Perbaiki source; lihat stderr PlantUML. |
| Gambar tidak berubah | PNG lama atau source salah | Jalankan render figures, lalu periksa manifest. |
| PNG tanpa source | Output lama atau berkas disalin manual | Buat source di `figures/src/` atau hapus PNG. |

## Referensi

- [Panduan figures](figures.md)
- [ADR 0027](../decisions/0027-images-only.md)
- [PlantUML download](https://plantuml.com/download)
- [Pragma layout Smetana](https://plantuml.com/smetana02)
