# Istilah dan Glosarium

Halaman ini menjelaskan fitur glosarium, penanda istilah, dan verifikasi DOCX.
Kontrak API ada di [kontrak DOCX](../../contracts/docx.md); kontrak stage ada di
[pipeline/stages.md](../pipeline/stages.md). Glosarium menentukan istilah asing
yang ditulis miring. Stage `terms` aktif default bila direktori format memiliki
`terms.yaml`: istilah format diterapkan ke paragraf prosa body dan catatan
kaki tanpa review atau verifikasi. Flag `--terms` mengaktifkan alur glosarium
penuh: check, apply, verify, dan review.

## Daftar Isi

- [Sumber italic](#sumber-italic)
- [Istilah format default](#istilah-format-default)
- [Berkas glosarium](#berkas-glosarium)
- [Penanda istilah](#penanda-istilah)
- [Stage terms](#stage-terms)
- [Verifikasi](#verifikasi)
- [Review dan verifikasi](#review-dan-verifikasi)
- [API package](#api-package)
- [Batasan](#batasan)

## Sumber italic

Italic istilah asing berasal dari style karakter `IstilahAsing` (italic dan
`w:lang en-US`), bukan dari penanda `*...*` di Markdown. Italic abstrak Inggris
berasal dari style paragraf `AbstractBodyEn`; teks kata kunci memakai style
karakter `AbstractKeywordText`. Dengan demikian front matter tidak memuat
asterisk untuk italic, dan penulisan Markdown tidak perlu mengetahui style
DOCX.

Italic daftar pustaka berasal dari CSL (`citation.csl`), bukan dari Markdown
maupun glosarium. Italic bawaan style `Caption`, `TableCaption`,
`ImageCaption`, dan `BlockText` juga sah dan tidak diperiksa sebagai
pelanggaran istilah. Italic dari `captions.*.font.italic: true` yang seragam
pada seluruh run paragraf caption juga sah; verifikasi hanya melewati
paragraf caption yang seragam italic. Heading, sel tabel, cover, dan TOC yang
seragam italic tetap diperiksa.

## Istilah format default

Format dapat menyediakan `terms.yaml` di direktori format:

```text
src/autooffice/docx/data/formats/undip-msi/terms.yaml
```

```yaml
terms:
  - survival analysis
  - machine learning
```

Setiap entri selalu dimiringkan dan tidak punya kolom keputusan. Bila berkas
ini ada, stage `terms` aktif tanpa `--terms`: istilah diterapkan ke paragraf
prosa body dan catatan kaki, sedangkan heading, caption, sampul, TOC, sel
tabel, front matter, daftar pustaka, dan kode dilewati. Mode default tidak
memproses penanda `{{?…?}}`, tidak menulis `.laporan/istilah-baru.txt`, dan
tidak memverifikasi glosarium. Berkas ini tidak menambah key di `format.yaml`.

## Berkas glosarium

Glosarium paket berada di:

```text
src/autooffice/docx/data/glossary/istilah.tsv
```

Glosarium pengguna opsional berada di samping `document.md`:

```text
istilah.tsv
```

Format TSV wajib memakai header `term` dan `italic`:

```tsv
term	italic
machine learning	yes
big data	yes
```

Header wajib persis `term<TAB>italic`; header lain ditolak dengan error
`GLOSSARY-HEADER`. Setiap baris harus memiliki tepat dua kolom. Nilai
`italic` hanya `yes` atau `no`. Baris kosong dan baris berawalan `#`
diabaikan.

Glosarium paket hanya memuat entri `yes`: setiap istilah di dalamnya
diwajibkan memakai style `IstilahAsing`. Entri `no` tetap diterima pada
glosarium pengguna dan berarti istilah tersebut tidak diproses sebagai istilah
asing; verifikasi tidak mewajibkan entri `no` ditulis tegak.

Pencocokan istilah:

- case-insensitive;
- hanya cocok sebagai kata utuh, bukan bagian kata lain;
- merge dilakukan per frasa dengan kunci casefold yang sama;
- entri yang dimerge belakangan menimpa entri sebelumnya.

Urutan merge pada mode `--terms`: `terms.yaml` format, glosarium paket, lalu
override eksplisit `ctx.glossary`, lalu `istilah.tsv` pengguna di samping
`document.md`. Artinya, glosarium pengguna mengalahkan override eksplisit,
paket, dan istilah format; sedangkan override eksplisit mengalahkan paket dan
istilah format. Entri unik dari setiap sumber tetap ditambahkan.

## Penanda istilah

Bila istilah belum diputuskan, tulis:

```markdown
Sistem memakai {{?machine learning?}} untuk klasifikasi.
```

Penanda yang valid adalah `{{?` diikuti isi non-kosong dan diakhiri `?}}`.
Isi tidak boleh memuat `{{`, `}}`, atau newline. Penanda kosong atau tidak
tertutup menghasilkan error saat stage `terms` berjalan.

Tanpa `--terms`, tidak ada pemrosesan penanda, tidak ada review file, dan
tidak ada verifikasi glosarium. Istilah dari `terms.yaml` tetap diterapkan
bila berkas format itu ada.

## Stage `terms`

Stage berjalan pada package DOCX setelah Pandoc dan sebelum TOC. Mode default
dengan `terms.yaml`:

1. Muat `terms.yaml` format.
2. Terapkan style `IstilahAsing` pada istilah di paragraf prosa body dan
   catatan kaki (`word/footnotes.xml`).
3. Tidak menulis review file dan tidak memverifikasi glosarium.

Mode `--terms` menjalankan alur penuh:

1. Muat `terms.yaml` format bila ada.
2. Muat glosarium paket.
3. Muat dan gabungkan `istilah.tsv` pengguna bila ada.
4. Kumpulkan penanda dari Markdown.
5. Terapkan style pada istilah prosa dan hapus penanda di semua paragraf
   non-kode.
6. Verifikasi invariant pada body dan catatan kaki.
7. Tulis `.laporan/istilah-baru.txt`.

Metrik `skipped_non_body` menghitung paragraf non-prosa yang dilewati untuk
styling istilah; `markers_removed_non_body` menghitung marker yang dihapus
dari paragraf non-prosa tersebut.

Perilaku penanda:

- kurung `{{?` dan `?}}` dihapus dari teks di semua paragraf non-kode,
  termasuk heading, caption, sampul, TOC, sel tabel, dan catatan kaki;
- isi penanda diberi style `IstilahReview` hanya pada paragraf prosa body dan
  catatan kaki; heading, caption, sampul, TOC, dan sel tabel menyimpan isi
  sebagai teks biasa tanpa styling;
- isi penanda masuk daftar review;
- paragraf kode dan run inline code dilewati: penanda di dalam kode tidak
  dihapus, tidak masuk daftar review, dan tidak dianggap pelanggaran;
- marker yang isinya inline code masuk daftar review sebagai teks isi kode
  tanpa backtick, mis. ``{{?`request_id`?}}`` menjadi `request_id`;
- build tidak otomatis gagal hanya karena ada penanda.

Style:

| Style | Efek |
| --- | --- |
| `IstilahAsing` | Italic dan `w:lang en-US`. |
| `IstilahReview` | Highlight kuning untuk istilah yang perlu keputusan. |

## Verifikasi

`verify_terms` memeriksa body dan catatan kaki:

- istilah `italic: yes` harus memakai style `IstilahAsing` pada paragraf
  prosa body dan catatan kaki;
- run `IstilahAsing` harus efektif italic dan memakai `en-US`;
- run `IstilahAsing` harus berisi istilah yang ada di glosarium;
- run `IstilahAsing` atau `IstilahReview` di heading, caption, sampul, TOC,
  dan sel tabel dilaporkan sebagai pelanggaran karena styling istilah hanya
  berlaku di paragraf prosa;
- istilah dengan italic manual di heading, sel tabel, cover, dan TOC
  dilaporkan; pada caption, italic manual dilaporkan bila paragrafnya tidak
  seragam italic. Hanya paragraf caption yang seragam italic dilewati karena
  italic tersebut berasal dari spec caption yang sah;
- penanda yang masih tersisa adalah pelanggaran di semua paragraf non-kode,
  termasuk heading, caption, sel tabel, dan catatan kaki;
- formatting italic manual tanpa style di paragraf prosa dilaporkan sebagai
  peringatan.

Entri `italic: no` dilewati oleh verifikasi. Pemeriksaan lama yang mewajibkan
entri `no` tegak dihapus karena italic sah dapat berasal dari style paragraf
(mis. abstrak Inggris), bukan hanya dari formatting langsung.

Pelanggaran menggagalkan build dengan `TermsError` dan exit code 1. Perbaiki
naskah atau glosarium, bukan DOCX.

## Review dan verifikasi

`--terms` selalu menulis:

```text
.laporan/istilah-baru.txt
```

Isinya satu istilah per baris, unik, deterministik, tanpa timestamp. File ini
adalah daftar keputusan, bukan output dokumen. Setelah istilah diputuskan:

1. ganti penanda di `document.md` dengan istilah yang benar; atau
2. tambahkan entri ke `istilah.tsv`;
3. build ulang.

Stage `terms` sudah memverifikasi invariant dan menggagalkan build dengan
`TERMS-VERIFY` bila ada pelanggaran. Audit istilah otomatis tidak disertakan di
paket AutoOffice; periksa `.laporan/istilah-baru.txt` dan hasil build secara
manual bila diperlukan.

## API package

`docx/terms/` menyediakan:

- `load_glossary` dan `merge_glossaries`;
- `apply_terms` untuk style `IstilahAsing` dan `IstilahReview`;
- `verify_terms` untuk memeriksa invariant;
- `write_review_file` untuk `.laporan/istilah-baru.txt`.

Stage `terms` memakai API ini; stage tidak memuat atau menyimpan package
target sendiri. Lihat [../pipeline/stages.md](../pipeline/stages.md) untuk
posisi stage.

## Batasan

- Glosarium hanya mengatur italic istilah, bukan padanan atau definisi.
- Paragraf kode dan run inline code di body maupun catatan kaki dilewati;
  isinya tidak diberi style dan penanda di dalamnya bukan pelanggaran.
- Istilah di dalam field atau hyperlink eksternal tidak diubah; penanda di
  sana dilaporkan sebagai peringatan atau pelanggaran.
- Bibliografi dilewati agar sitasi tidak diubah.
- Header dan footer tidak diproses oleh stage `terms`.
- Stage `terms` tidak berjalan bila `terms.yaml` tidak ada dan `--terms` tidak
  dipakai.
