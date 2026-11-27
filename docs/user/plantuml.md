# Diagram PlantUML

AutoOffice memakai PlantUML sebagai mesin diagram untuk fence DOCX dan block
`diagram` deck. Sumber diagram berupa berkas `.puml` atau isi code fence
PlantUML. AutoOffice menjalankan PlantUML secara lokal, menerima PNG, lalu
menyisipkan PNG itu ke DOCX atau PPTX. Tidak ada server, browser, Node.js,
Chromium, atau Graphviz eksternal yang dibutuhkan.

## Daftar Isi

- [Dua jalur pemakaian](#dua-jalur-pemakaian)
- [Prasyarat dan instalasi](#prasyarat-dan-instalasi)
- [Variabel lingkungan](#variabel-lingkungan)
- [Sintaks dasar](#sintaks-dasar)
- [Fence DOCX](#fence-docx)
- [Block diagram di deck](#block-diagram-di-deck)
- [Jenis diagram](#jenis-diagram)
- [Cache dan output](#cache-dan-output)
- [Keamanan dan batas](#keamanan-dan-batas)
- [Troubleshooting](#troubleshooting)
- [Referensi](#referensi)

## Dua jalur pemakaian

| Target | Tempat menulis | Bentuk sumber | Output |
| --- | --- | --- | --- |
| DOCX | `document.md` | fence `{.plantuml caption="..."}` | `gambar/plantuml-<hash>.png` di workspace |
| Deck | `deck.yaml` | slot `diagram1` dengan `source` `.puml` | PNG di cache render |

Keduanya memakai PlantUML, tetapi konfigurasi environment dan perintahnya
berbeda. Deck mewajibkan jar dan dua environment variable; DOCX menerima jar,
executable, atau skrip Python dan punya fallback `PATH`.

## Prasyarat dan instalasi

Diagram memerlukan Java 21 dan PlantUML. AutoOffice tidak memasang keduanya.
Versi acuan dokumentasi adalah PlantUML 1.2026.10, tetapi engine tidak
memeriksa versi secara otomatis.

### Java 21

Periksa versi Java dari shell yang sama dengan tempat build dijalankan:

```bash
java -version
```

Keluaran harus menyebut versi 21 atau lebih baru. Deck memerlukan
`AUTOOFFICE_JAVA` yang menunjuk executable Java. DOCX dapat memakai
`AUTOOFFICE_JAVA`, `JAVA_HOME/bin/java`, atau `java` di `PATH`.

### PlantUML

Unduh PlantUML dari halaman resmi:

- [PlantUML download](https://plantuml.com/download)
- [Rilis PlantUML 1.2026.10](https://github.com/plantuml/plantuml/releases/tag/v1.2026.10)

Deck memerlukan path ke `plantuml.jar`. DOCX juga menerima executable atau
skrip Python sebagai pengganti jar.

### Pemeriksaan doctor

```bash
uv run autooffice doctor
```

`doctor` menampilkan baris `plantuml` berisi path jar dan Java yang diset.
Pemeriksaan ini tidak memanggil PlantUML dan tidak memvalidasi versi. Dokumen
atau deck tanpa diagram tidak memerlukan PlantUML.

## Variabel lingkungan

| Variabel | Deck | DOCX |
| --- | --- | --- |
| `AUTOOFFICE_PLANTUML` | wajib, harus `plantuml.jar` | opsional; jar, executable, atau skrip; fallback `plantuml` di `PATH` |
| `AUTOOFFICE_JAVA` | wajib, executable Java | opsional; fallback `JAVA_HOME/bin/java`, lalu `java` di `PATH` |
| `JAVA_HOME` | tidak dipakai deck | fallback Java untuk DOCX |

Linux atau macOS:

```bash
export AUTOOFFICE_PLANTUML="$HOME/tools/plantuml-1.2026.10.jar"
export AUTOOFFICE_JAVA="/usr/lib/jvm/java-21/bin/java"
```

Windows PowerShell:

```powershell
$env:AUTOOFFICE_PLANTUML = "C:\tools\plantuml-1.2026.10.jar"
$env:AUTOOFFICE_JAVA = "C:\Program Files\Eclipse Adoptium\jdk-21\bin\java.exe"
```

Nilai path yang tidak ada ditolak saat render. Jangan mengandalkan
`PLANTUML_SECURITY_PROFILE`; AutoOffice selalu memakai `-secure`.

## Sintaks dasar

Satu berkas `.puml` sebaiknya memuat satu diagram yang dibatasi
`@startuml` dan `@enduml`:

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

Fence DOCX dan block deck sama-sama meneruskan isi/sumber ke PlantUML. Jangan
menulis jalur output PlantUML di sumber; AutoOffice mengatur stdin/stdout.

## Fence DOCX

Caption wajib:

````markdown
```plantuml caption="Alur pengajuan cuti"
@startuml
start
:Ajukan formulir;
stop
@enduml
```
````

Pipeline DOCX:

- merender fence menjadi PNG di `<nama>.build/gambar/`;
- mengganti fence dengan `![Alur pengajuan cuti](gambar/plantuml-<hash>.png)`;
- menulis dokumen materialized sekali;
- memberi nomor `Gambar bab.n` lewat filter caption.

`check` tidak merender PlantUML dan tidak memvalidasi isi fence. Caption dan
isi fence diperiksa saat build. Bila PlantUML belum ditemukan dan belum ada
cache, build gagal dengan kode `PLANTUML-*`.

## Block diagram di deck

```yaml
- id: s13
  layout: diagram
  title: "Alur Pengajuan Cuti"
  subtitle: "Dari formulir sampai keputusan."
  diagram1:
    source: "diagrams/01-flowchart.puml"
    alt: "Diagram alur pengajuan cuti dari mulai sampai selesai"
```

Aturan deck:

- slot `diagram1` wajib `source` dan `alt`;
- `source` relatif terhadap direktori `deck.yaml`; pemisah `\` dan `/` diterima
  dan dinormalisasi ke `/`, serta tidak boleh keluar dari root deck;
- hanya `.puml` yang diterima;
- PlantUML tidak ditulis inline di YAML;
- `check` memvalidasi schema, path, ekstensi, dan alt tanpa merender;
- `build` merender PNG dan memasangnya sebagai picture contain dengan alt.

Deck memerlukan `AUTOOFFICE_PLANTUML` dan `AUTOOFFICE_JAVA`. Tanpa keduanya,
build diagram gagal dengan `DECK-TOOL`. Contoh demo memakai diagram pada `s13`.

## Jenis diagram

PlantUML mendukung banyak jenis diagram: sequence, activity, use case, state,
class, component, deployment, ER, mindmap, WBS, gantt, JSON, YAML, network,
archimate, salt, dan regex. AutoOffice tidak membatasi daftar jenis selama
PlantUML menghasilkan PNG yang valid dan tidak memakai direktif yang dilarang
`-secure`.

Untuk deck, perintah tidak memaksa `layout=smetana`; layout mengikuti default
PlantUML. Untuk DOCX, pipeline menambahkan `--pragma layout=smetana` agar
Graphviz eksternal tidak diperlukan. Jangan memasang Graphviz hanya untuk deck.

## Cache dan output

Output selalu PNG. AutoOffice tidak menerima SVG, PDF, atau gambar error
PlantUML sebagai output diagram.

### Cache deck

- Lokasi: mengikuti [kontrak PlantUML](../contracts/plantuml.md).
- Nama: `plantuml-<sha256>.png`.
- Key: hash isi `.puml` dan opsi render deck.
- Tidak ada sidecar, fingerprint theme, atau versi engine di key.
- Entri rusak dibuat ulang, tetapi symlink/junction di `.autooffice` termasuk
  cache ditolak CLI dengan `CLI-STATE-PATH`; hapus symlink manual. Renderer
  tidak memperbaiki symlink.
- Cache valid dapat dipakai walau engine tidak tersedia.

### Cache DOCX

- Workspace: `<nama>.build/gambar/plantuml-<hash>.png`.
- Persisten: `.laporan/cache/plantuml/` di samping `document.md`.
- Nama hash lebih pendek dan memakai opsi render DOCX (dpi 192, background
  putih, Smetana).
- Cache persisten memakai sidecar metadata; detailnya ada di
  [kontrak PlantUML](../contracts/plantuml.md).

Jangan menyalin PNG hasil render menjadi sumber. Sumber tetap `.puml` atau
fence di `document.md`.

## Keamanan dan batas

- PlantUML dijalankan lokal dengan `-secure`; `!include` dan akses berkas/URL
  dari diagram ditolak.
- Sumber dikirim lewat stdin; PNG diterima lewat stdout (`-pipe`).
- Tidak ada server, jaringan, browser, atau upload diagram.
- Path `source` deck wajib relatif dan tetap di dalam root deck.
- Path absolut, UNC, drive letter, URL remote, dan segmen `..` ditolak.
- Sumber `.puml` deck dibatasi 1.000.000 byte.
- Render deck dibatasi 180 detik dan PNG 32 MiB.
- Render DOCX dibatasi 180 detik, PNG 32 MiB, dan stderr 64 KiB.
- Deck tidak memeriksa versi PlantUML; DOCX juga tidak memeriksa versi.
- Kegagalan tidak menghasilkan fallback teks, shape, SVG, screenshot, atau PNG
  setengah jadi.

Karena `!include` dilarang, diagram yang membutuhkan potongan bersama harus
menyalin isi potongan ke dalam `.puml` atau fence.

## Troubleshooting

| Kode atau gejala | Sebab | Tindakan |
| --- | --- | --- |
| `DECK-TOOL` | `AUTOOFFICE_PLANTUML` atau `AUTOOFFICE_JAVA` tidak diset/tidak valid | Set keduanya ke path jar dan Java yang ada. |
| `DECK-INPUT` | Path, ekstensi, ukuran, atau keberadaan sumber salah | Pastikan `.puml`, path relatif, dan berada di dalam root deck. |
| `DECK-RENDER` | Proses gagal, timeout, atau output bukan PNG valid | Periksa stderr PlantUML dan validitas diagram. |
| `DECK-OUTPUT` | PNG tidak dapat ditulis | Periksa izin direktori cache/output. |
| `PLANTUML-INPUT` | Caption atau isi fence DOCX salah | Tulis caption dan isi diagram. |
| `PLANTUML-JAVA` | Java untuk jar tidak ditemukan | Set `AUTOOFFICE_JAVA`, `JAVA_HOME`, atau `PATH`. |
| `PLANTUML-EXEC` | Executable PlantUML tidak ditemukan/gagal | Set `AUTOOFFICE_PLANTUML` atau pasang `plantuml`. |
| `PLANTUML-FAILED` | Proses PlantUML keluar dengan error | Periksa stderr dan sintaks diagram. |
| `PlantUML tidak menghasilkan PNG` | Sumber kosong, error, atau output bukan PNG | Periksa sintaks dan opsi yang dipakai. |

Periksa instalasi manual:

```bash
java -version
java -jar <path>/plantuml-1.2026.10.jar -version
java -jar <path>/plantuml-1.2026.10.jar -check-syntax diagrams/01-flowchart.puml
```

## Referensi

- [Kontrak PlantUML](../contracts/plantuml.md)
- [Panduan deck](deck-authoring.md)
- [PlantUML download](https://plantuml.com/download)
- [Smetana layout](https://plantuml.com/smetana02)
