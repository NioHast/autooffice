# Baseline keluaran contoh

Halaman ini mencatat baseline byte dan jumlah halaman DOCX untuk tiga contoh,
serta baseline byte PPTX untuk dua deck v2. Baseline dipakai sebagai pembanding
saat mengubah engine, filter, `reference.docx`, template deck, atau isi contoh;
angka di sini bukan jaminan kualitas visual.

## Apa yang diukur

Tiga dokumen di `examples/*-single/document.md` dibangun dengan target DOCX:

```bash
uv run autooffice build examples/thesis-single/document.md --target docx
uv run autooffice build examples/proposal-single/document.md --target docx
uv run autooffice build examples/assignment-single/document.md --target docx
```

Yang dicatat adalah SHA-256 berkas DOCX hasil build dan jumlah halaman hasil
baca Word. Build memakai `reference.docx` dan filter dari commit yang sama.

## Baseline

| Contoh | sha256 | Halaman |
| --- | --- | ---: |
| thesis-single | `4d88e5027c1190c48e17530f8faed6d0a18485d4a6ee0965a332d31864347bfb` | 21 |
| proposal-single | `5bec063792831118eb3800b69e8f4bff9ab6febb5105428659dcbcda0e126ead` | 9 |
| assignment-single | `fb39ae0934fc289854e526a995db88d47dc5aa5457e1939bcb334d65d3eff1e1` | 8 |

Baseline ini dikonfirmasi ulang pada `main` `f5de8aa` setelah empat perbaikan pipeline (citeproc, tulis-sekali, comparator, helper intermediate): hash dan halaman identik.

## Kondisi pengukuran

- Commit `ff40043` (`main`).
- Pandoc 3.13.
- Java 21 (Temurin).
- PlantUML jar lokal; build tidak memakai server atau unduhan saat berjalan.
- `SOURCE_DATE_EPOCH` dipin oleh pipeline; timestamp DOCX tidak mengikuti jam
  mesin.

## Cara memverifikasi

```text
build 2× ke dua direktori berbeda → cmp byte-identik
sha256 sama dengan tabel
build.json → output.sha256 == hash file
uv run python tools/parity/corpus/snapshot.py --check  → exit 0
halaman diukur Word COM read-only, tanpa update field (tanpa F9)
```

`snapshot.py --check` membangun ulang snapshot di direktori sementara dan tidak
menulis berkas. Jumlah halaman tidak termasuk snapshot; angka halaman berasal
dari pengukuran Word tersebut.

## Aturan perubahan baseline

Hash atau halaman yang berubah wajib disertai alasan yang bisa ditunjuk:
perubahan isi contoh, `reference.docx`, filter, atau metadata. Perubahan tanpa
penjelasan diperlakukan sebagai regresi, bukan baseline baru.

## Yang tidak dicakup

- Pemeriksaan visual penuh (tata letak, pagination, dan kualitas tipografi).
- Versi Word lain.
- Printer lain.
- Isi field TOC setelah F9; baseline halaman diukur tanpa update field.

## Baseline deck v2

Deck v2 dibangun dari YAML dengan target PPTX. Angka di sini bukan jaminan
kualitas visual.

### Template

| Template | sha256 |
| --- | --- |
| `template-indigo.pptx` | `4d5901577cd2a9c74d88383c9ff6f3f30196b170ae5f00bacb64c21a549e64d6` |
| `template-hitam.pptx` | `b275d963142f2eba86286a159ceb6d93ecd0fa6f185f18432f3f0efc69cacd59` |

Kedua nilai sama dengan `src/autooffice/deck/data/templates/templates.sha256`
dan lolos `sha256sum -c templates.sha256` dari direktori template.

### Baseline

| Artefak | sha256 | Slide | Warning |
| --- | --- | ---: | ---: |
| `examples/demo-deck/deck.v2.yaml` (indigo) | `6fd723bd6bddfaa46dd89acf68d1d6d19ae662a2c22d32839dc185e6652e34c7` | 26 | 0 |
| `C:/dev/apps/metpen/deck/deck.v2.yaml` (indigo) | `97a1e0d2adb7f4c3e93d71c67ee57d06d26f31a6d926d15db2875c245ac837b0` | 15 | 0 |

Demo v2: 26 slide, 4 chart, 2 tabel, 4 picture, 26 notes.
Metpen v2: 15 slide, 0 chart, 3 tabel, 3 picture, 15 notes.
Warning dibaca dari array `warnings` di `build.json`; keduanya kosong.

### Kondisi pengukuran

- Tanggal 2026-11-26; commit `b2450dc` (`chore/deck-baseline`, sebelum commit
  dokumentasi ini).
- AutoOffice 4.0.0, PlantUML 1.2026.10 (jar lokal), Java 21.0.13 Temurin.
- `AUTOOFFICE_PLANTUML` dan `AUTOOFFICE_JAVA` menunjuk instalasi lokal.
- Entri ZIP PPTX memakai timestamp tetap `2000-01-01`; tidak ada jam mesin.

### Determinisme

Demo dan metpen masing-masing dibangun dua kali ke direktori temp berbeda.
`cmp` kedua PPTX lolos (byte-identik), bukan sekadar hash kebetulan sama.
Transkrip demo juga identik. `build.json` hanya berbeda pada `duration_ms`;
`output_sha256` sama dengan hash berkas dan `warnings` tetap kosong.

### Baseline DOCX tetap berlaku

Ketiga contoh DOCX dibangun ulang pada commit ini dan hash-nya sama dengan
tabel di atas: `4d88e502` (thesis), `5bec0637` (proposal), `fb39ae09`
(assignment). Karena byte identik, jumlah halaman yang tercatat tetap berlaku;
angka DOCX tidak diubah.

### Cara menghasilkan ulang

```bash
export AUTOOFFICE_PLANTUML=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/plantuml.jar
export AUTOOFFICE_JAVA=C:/Users/nioha/AppData/Local/Programs/autooffice-plantuml/jre/bin/java.exe
a=$(mktemp -d); b=$(mktemp -d)
uv run autooffice build examples/demo-deck/deck.v2.yaml --target pptx --out "$a"
uv run autooffice build examples/demo-deck/deck.v2.yaml --target pptx --out "$b"
sha256sum "$a/deck.v2.pptx" "$b/deck.v2.pptx"
cmp "$a/deck.v2.pptx" "$b/deck.v2.pptx"
```

Ulangi dua build terakhir dengan `C:/dev/apps/metpen/deck/deck.v2.yaml` untuk
metpen. Hitung chart, tabel, picture, dan notes dari PPTX: `ppt/charts/*.xml`,
`<a:tbl>` dan `<p:pic>` di `ppt/slides/*.xml`, serta `ppt/notesSlides/*.xml`.
`build.json` memuat `output_sha256`, `template_sha256`, dan `warnings`.

### Aturan perubahan baseline deck

Hash hanya boleh berubah bila penyebabnya bisa ditunjuk: isi YAML, template,
tema/token, renderer, atau versi PlantUML. Setiap perubahan wajib mencantumkan
artefak, penyebab, dan bukti dua build byte-identik pada commit baru. Perubahan
template wajib memperbarui `templates.sha256`, tabel template, dan hash kedua
deck. Warning baru di atas 0 dianggap regresi sampai dijelaskan. Baseline tidak
boleh diperbarui hanya agar gate lulus. Tanggal dan commit diperbarui saat
re-baseline.

### Yang tidak dicakup (deck)

Pemeriksaan visual penuh, PowerPoint versi lain, Google Slides, kualitas isi
notes/transkrip, dan kesetiaan visual chart atau gambar.
