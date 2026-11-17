# Spike Package lxml

Status: bukti spike Wave 0.5, bukan kontrak. Tanggal: 2026-11-18.
Basis: `main` `5d622ce`, branch `wave0/package`.

Halaman ini membuktikan bahwa seluruh kebutuhan package pass DOCX dapat
dikerjakan dengan `lxml` dan standard library (`zipfile`, `hashlib`, `os`),
tanpa `python-docx` saat runtime. Semua mutasi dilakukan pada salinan di
direktori sementara; `src/`, `tests/`, dan `reference.docx` tidak diubah.

## Daftar Isi

- [1. Ringkasan](#1-ringkasan)
- [2. Tabel hasil](#2-tabel-hasil)
- [3. Operasi dan bukti](#3-operasi-dan-bukti)
- [4. Yang tidak bisa dilakukan lxml](#4-yang-tidak-bisa-dilakukan-lxml)
- [5. Rekomendasi](#5-rekomendasi)
- [6. Reproduksi](#6-reproduksi)
- [7. Yang tidak terverifikasi](#7-yang-tidak-terverifikasi)
- [8. Rujukan](#8-rujukan)

## 1. Ringkasan

Lingkungan uji: Python 3.15.2, `lxml` 6.1.3, Windows. Bahan uji dibaca
read-only:

| Bahan | Part | SHA-256 | Keterangan |
| --- | --- | --- | --- |
| [`reference.docx`](../../../src/autooffice/docx/data/formats/undip-msi/reference.docx) | 17 | `a4327905c5043701142bc60a0736cd8d144aec97f874451737244582b386e329` | Format `undip-msi`; satu `sectPr`, footer `rIdF1`, footnote `w:id=31`. |
| DOCX hasil build | 30 | `31a2ef4c57f8d8bcb902401ee1d2356c9aef8c1fa4a535619fb602b5f93a1427` | Contoh `assignment-single`; lima `sectPr`, footer `default` dan `first`, `pgNumType`, `titlePg`. |

DOCX hasil build dibuat dari salinan `examples/assignment-single` di direktori
sementara dengan blok PlantUML dihapus karena PlantUML tidak terpasang di
lingkungan uji. Build berhasil dan menghasilkan `Tugas.docx`; penghapusan
diagram tidak memengaruhi operasi package yang diuji.

Seluruh operasi yang diuji berhasil dan diverifikasi dengan membuka ulang paket
memakai `lxml`. Pemeriksaan paket mencakup semua part XML dapat diparse, setiap
relationship internal menunjuk part yang ada, setiap part punya content type,
tidak ada duplikasi `Id`/`Override`, dan semua `r:id` footer serta `w:id`
footnote menunjuk target yang valid. Spike tidak mengimpor `python-docx`;
`"docx" in sys.modules` bernilai `False` sebelum dan sesudah skrip berjalan.

## 2. Tabel hasil

| # | Kebutuhan | API `lxml` yang dipakai | Hasil | Catatan |
| --- | --- | --- | --- | --- |
| 1 | Baca/tulis `sectPr`: `pgSz`, `pgMar`, `pgNumType`, `titlePg`, `footerReference` default dan first | `findall`, `find`, `get`, `set`, `SubElement`, `insert`, `remove` | Berhasil | Dibaca dari `reference.docx` dan DOCX build; ditulis ke lima section lalu dibuka ulang dengan nilai identik. Urutan anak `sectPr` dijaga manual. |
| 2 | Tambah part `word/footer2.xml`, relationship, `[Content_Types].xml`, lalu rujuk dari `sectPr` | `etree.Element`, `SubElement`, `tostring`, `fromstring` | Berhasil | Relationship baru `rIdF2` tipe footer, override content type footer, `footerReference type="first"`. Paket dibuka ulang; semua invariant OPC lolos. |
| 3 | Tulis dan baca `w:fldChar`/`w:instrText` PAGE, TOC, SEQ | `iter`, `findall`, `SubElement`, atribut `w:fldCharType`, `xml:space` | Berhasil | Instruksi TOC sengaja dipecah menjadi dua `w:instrText`; pembaca menggabungkannya kembali menjadi `TOC \o "1-3" \h \z \u`. |
| 4 | Baca/tulis `word/footnotes.xml`, `w:footnote`, `w:footnoteReference`, `w:id` | `findall`, `get`, `SubElement`, `iter`, `itertext` | Berhasil | `reference.docx` memiliki id `-1`, `0`, `31`; id `32` ditambahkan beserta referensinya. Tidak ada referensi menggantung. |
| 5 | Simpan deterministik: timestamp tetap, urutan entri tetap, dua kali simpan byte identik | `etree.tostring`; determinisme ZIP memakai `zipfile.ZipInfo` dan `os.replace` (stdlib) | Berhasil | Dua simpan dan satu simpan dengan urutan input dibalik menghasilkan SHA-256 sama; mtime berkas berbeda. Part yang tidak dimutasi tetap byte-identik setelah dibuka ulang. |
| 6 | Baca `word/styles.xml` dan pastikan style tertentu ada | `findall`, `get`, `find` | Berhasil | 58 style di kedua bahan. 15 style wajib ada; 18 style yang dipakai DOCX build semuanya terdefinisi. Penulisan satu style karakter juga diuji. |

## 3. Operasi dan bukti

Semua potongan kode di bawah adalah bentuk minimal dari kode yang benar-benar
dijalankan di skrip spike. Nama `parts` adalah `dict[str, bytes]` berisi seluruh
entri ZIP, `parse_xml(data)` adalah `etree.fromstring(data)` dengan parser
non-resolving, dan `w()` adalah pembantu namespace WordprocessingML.

### 3.1 Membaca dan menulis `sectPr`

Bacaan dari `reference.docx` dan DOCX build. Nilai DOCX build diambil dari
`w:sectPr` terakhir:

| Field | `reference.docx` | DOCX build |
| --- | --- | --- |
| Jumlah `w:sectPr` | 1 | 5 (4 di `w:pPr`, 1 di `w:body`) |
| `w:pgSz` | `w=11906 h=16838` | `w=11906 h=16838 orient=portrait` |
| `w:pgMar` | `top=1134 right=1417 bottom=1701 left=1417 header=720 footer=720 gutter=0` | `top=2268 right=1701 bottom=1701 left=2268 header=720 footer=720 gutter=0` |
| `w:pgNumType` | tidak ada | `fmt=decimal`, `start` tidak ada |
| `w:titlePg` | tidak ada | ada, tanpa `w:val` |
| `footerReference` | `default → rIdF1` | `default → rIdF1`; `first → rIdF37` pada section terakhir |

Penulisan diuji pada kelima section DOCX build: `pgNumType` diubah menjadi
`lowerRoman` dengan `start` 1 sampai 5, `titlePg` ditambahkan, `footerReference`
default ditulis di kelima section, dan `footerReference` first ditulis di empat
section yang memang memilikinya (section cover tetap hanya default). Setelah
simpan dan buka ulang, kelima section menghasilkan nilai yang sama persis,
termasuk urutan referensi `default` lalu `first`.

```python
from lxml import etree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
ORDER = (
    "headerReference", "footerReference", "footnotePr", "endnotePr", "type",
    "pgSz", "pgMar", "pgNumType", "titlePg",
)


def w(tag: str) -> str:
    return f"{W}{tag}"


def insert_sectpr(sect: etree._Element, child: etree._Element) -> None:
    target = ORDER.index(etree.QName(child).localname)
    index = len(sect)
    for position, existing in enumerate(sect):
        name = etree.QName(existing).localname
        if name in ORDER and ORDER.index(name) > target:
            index = position
            break
    sect.insert(index, child)


sect = document.findall(".//" + w("sectPr"))[-1]
print(sect.find(w("pgSz")).get(w("w")))          # 11906
print(sect.find(w("pgMar")).get(w("top")))       # 2268
print(sect.find(w("pgNumType")).get(w("fmt")))   # decimal
print(sect.find(w("titlePg")) is not None)       # True

for ref in sect.findall(w("footerReference")):
    print(ref.get(w("type")), ref.get(R + "id"))

pg_num = sect.find(w("pgNumType"))
if pg_num is None:
    pg_num = etree.SubElement(sect, w("pgNumType"))
    insert_sectpr(sect, pg_num)   # jangan append: pgNumType harus sebelum titlePg
pg_num.set(w("fmt"), "lowerRoman")
pg_num.set(w("start"), "3")

if sect.find(w("titlePg")) is None:
    insert_sectpr(sect, etree.Element(w("titlePg")))

first = etree.Element(w("footerReference"))
first.set(w("type"), "first")
first.set(R + "id", "rIdF2")
insert_sectpr(sect, first)
```

Catatan penting: `w:sectPr` adalah elemen sequence. `footerReference` harus
sebelum `footnotePr`, `pgSz`, `pgMar`, `pgNumType`, dan `titlePg`. Menambahkan
dengan `append` menghasilkan urutan yang tidak sesuai schema walau tetap
well-formed. Helper `insert_sectpr` di atas menyisipkan berdasarkan urutan
tersebut dan dipakai di seluruh spike.

### 3.2 Menambah part footer baru

Langkah yang diuji: buat `word/footer2.xml`, tambahkan relationship
`rIdF2` bertipe footer di `word/_rels/document.xml.rels`, tambahkan
`Override` di `[Content_Types].xml`, lalu tambahkan
`<w:footerReference w:type="first" r:id="rIdF2"/>` ke `sectPr`.

Hasil buka ulang dengan `lxml`:

- `word/footer2.xml` ada dan root-nya `w:ftr`;
- instruksi field yang dibaca dari footer baru adalah `PAGE`;
- relationship `rIdF2` bertipe footer dan menunjuk `footer2.xml`;
- `[Content_Types].xml` memuat `Override` untuk `/word/footer2.xml` dengan
  content type footer;
- urutan anak `sectPr` adalah `footerReference`, `footerReference`,
  `footnotePr`, `pgSz`, `pgMar`;
- verifikasi paket: 2 default content type, 14 override, 16 relationship,
  18 part XML dapat diparse, tidak ada target relationship yang hilang.

```python
FOOTER_REL = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer"
)
FOOTER_CT = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"
)
CT = "{http://schemas.openxmlformats.org/package/2006/content-types}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"

footer = etree.Element(w("ftr"), nsmap={"w": W[1:-1], "r": R[1:-1]})
paragraph = etree.SubElement(footer, w("p"))
# isi footer: field PAGE (lihat 3.3)
parts["word/footer2.xml"] = etree.tostring(
    footer, xml_declaration=True, encoding="UTF-8", standalone=True
)

rels = etree.fromstring(parts["word/_rels/document.xml.rels"])
etree.SubElement(
    rels,
    REL + "Relationship",
    Id="rIdF2",
    Type=FOOTER_REL,
    Target="footer2.xml",
)
parts["word/_rels/document.xml.rels"] = etree.tostring(
    rels, xml_declaration=True, encoding="UTF-8", standalone=True
)

types = etree.fromstring(parts["[Content_Types].xml"])
etree.SubElement(
    types,
    CT + "Override",
    PartName="/word/footer2.xml",
    ContentType=FOOTER_CT,
)
parts["[Content_Types].xml"] = etree.tostring(
    types, xml_declaration=True, encoding="UTF-8", standalone=True
)
```

`nsmap` pada elemen baru penting agar serialisasi memakai prefix `w:`/`r:`
seperti part Word pada umumnya. Tanpa itu `lxml` dapat memakai prefix
`ns0:`/`ns1:`. Keduanya valid secara XML dan tetap dibaca Word, tetapi
menyulitkan perbandingan byte dengan paket lain. Untuk part hasil parse,
prefix asli dipertahankan oleh `lxml`.

### 3.3 Field PAGE, TOC, dan SEQ

Field yang dibaca dari `word/footer1.xml` pada kedua bahan adalah `PAGE`.
Field baru ditulis ke footer baru dan ke `document.xml`:

- `PAGE` di footer, dengan nilai cache `1`;
- `TOC \o "1-3" \h \z \u`, ditulis sebagai dua elemen `w:instrText`
  (`"TOC "` dan `"\o \"1-3\" \h \z \u"`);
- `SEQ Gambar \* ARABIC`, ditulis sebagai tiga elemen `w:instrText`.

Setelah buka ulang, pembaca menggabungkan teks `w:instrText` di antara
`w:fldChar` `begin` dan `end`, sehingga tiga instruksi kembali persis seperti
yang ditulis:

```text
PAGE
TOC \o "1-3" \h \z \u
SEQ Gambar \* ARABIC
```

```python
def write_field(paragraph: etree._Element, chunks: list[str], cached: str) -> None:
    def run() -> etree._Element:
        return etree.SubElement(paragraph, w("r"))

    begin = etree.SubElement(run(), w("fldChar"))
    begin.set(w("fldCharType"), "begin")
    for chunk in chunks:
        instruction = etree.SubElement(run(), w("instrText"))
        instruction.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        instruction.text = chunk
    separate = etree.SubElement(run(), w("fldChar"))
    separate.set(w("fldCharType"), "separate")
    etree.SubElement(run(), w("t")).text = cached
    end = etree.SubElement(run(), w("fldChar"))
    end.set(w("fldCharType"), "end")


def read_instructions(root: etree._Element) -> list[str]:
    completed: list[str] = []
    stack: list[list[str]] = []
    for element in root.iter():
        if element.tag == w("fldChar"):
            kind = element.get(w("fldCharType"))
            if kind == "begin":
                stack.append([])
            elif kind == "end" and stack:
                completed.append("".join(stack.pop()))
        elif element.tag == w("instrText") and stack:
            stack[-1].append(element.text or "")
    return completed

read_instructions(parse_xml(parts["word/footer2.xml"]))  # [' PAGE ']
```

### 3.4 Footnote

Bacaan `word/footnotes.xml`:

| Bahan | Footnote | Referensi di `document.xml` |
| --- | --- | --- |
| `reference.docx` | `-1` separator, `0` continuationSeparator, `31` normal berisi teks | `[31]` |
| DOCX build | `-1` separator, `0` continuationSeparator | `[]` |

Penulisan: id baru dihitung dari id maksimum (`31 + 1 = 32`), lalu
`w:footnote w:id="32"` ditambahkan ke `footnotes.xml` dan
`w:footnoteReference w:id="32"` ditambahkan ke run di `document.xml`. Setelah
buka ulang, id `-1`, `0`, `31`, `32` semuanya ada, referensi `[31, 32]` cocok
dengan footnote yang ada, dan tidak ada referensi menggantung. Separator
tidak berubah.

```python
root = etree.fromstring(parts["word/footnotes.xml"])
ids = [int(note.get(w("id"))) for note in root.findall(w("footnote"))]
new_id = max(ids) + 1

note = etree.SubElement(root, w("footnote"))
note.set(w("id"), str(new_id))
paragraph = etree.SubElement(note, w("p"))
ppr = etree.SubElement(paragraph, w("pPr"))
style = etree.SubElement(ppr, w("pStyle"))
style.set(w("val"), "FootnoteText")
run = etree.SubElement(paragraph, w("r"))
run_pr = etree.SubElement(run, w("rPr"))
ref_style = etree.SubElement(run_pr, w("rStyle"))
ref_style.set(w("val"), "FootnoteReference")
etree.SubElement(run, w("footnoteRef"))
etree.SubElement(etree.SubElement(paragraph, w("r")), w("t")).text = "Catatan baru."

marker_paragraph = etree.Element(w("p"))
marker_run = etree.SubElement(marker_paragraph, w("r"))
marker = etree.SubElement(marker_run, w("footnoteReference"))
marker.set(w("id"), str(new_id))
body.insert(body.index(sect), marker_paragraph)
```

### 3.5 Simpan deterministik

Paket 18 entri dari langkah field disimpan tiga kali: dua simpan identik dan
satu simpan dengan urutan iterasi `parts` dibalik. Ketiganya menghasilkan
SHA-256 `4fe156e41e02f89d4a969fc65bc423787c42d9ce576bbdf15151037533d1c6a1`.
Dua simpan dilakukan dengan jeda lebih dari satu detik; `mtime` berkas berbeda
tetapi byte isi sama. Seluruh entri memakai timestamp ZIP `1980-01-01 00:00:00`,
kompresi deflate, `external_attr` tetap, dan `[Content_Types].xml` selalu
menjadi entri pertama. Part yang tidak dimutasi tetap byte-identik setelah
dibuka ulang.

```python
import zipfile

FIXED = (1980, 1, 1, 0, 0, 0)


def save(path: str, parts: dict[str, bytes]) -> None:
    names = ["[Content_Types].xml"] + sorted(
        name for name in parts if name != "[Content_Types].xml"
    )
    with zipfile.ZipFile(path, "w", allowZip64=True) as archive:
        for name in names:
            info = zipfile.ZipInfo(name, date_time=FIXED)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0o600 << 16
            info.internal_attr = 0
            archive.writestr(info, parts[name], compresslevel=9)
```

Simpan atomik diuji dengan menulis ke `atomic.tmp` di direktori tujuan lalu
`os.replace(atomic.tmp, "atomic.docx")`. Hasilnya dapat dibuka ulang dan sama
dengan paket asal. `os.replace` dan `zipfile` berasal dari standard library,
bukan `lxml`.

### 3.6 Style

`word/styles.xml` pada `reference.docx` dan DOCX build sama-sama berisi 58
style. Pemeriksaan wajib memakai 15 style: `Normal`, `Heading1`, `Heading2`,
`Heading3`, `FootnoteText`, `FootnoteReference`, `Caption`, `TableCaption`,
`ImageCaption`, `TOC1`, `TOC2`, `TOC3`, `IstilahAsing`, `CoverTitle`, dan
`CoverInstitution`. Semuanya ada dengan tipe yang benar di kedua bahan.

Pemeriksaan silang terhadap pemakaian style:

- DOCX build memakai 18 style; semuanya terdefinisi di `styles.xml`.
- Body `reference.docx` memakai 28 style; enam di antaranya tidak terdefinisi:
  `Definition`, `DefinitionTerm`, `Heading6`, `Heading7`, `Heading8`, dan
  `Heading9`. Ini isi contoh Pandoc di body reference, bukan style yang
  dihasilkan pipeline. Verifikasi output harus memakai DOCX hasil build, bukan
  body `reference.docx`.

Penulisan style juga diuji: satu style karakter `SpikeVerify` dengan
`w:name`, `w:basedOn`, dan `w:rPr` ditambahkan, paket disimpan, lalu dibuka
ulang. Style tersebut terbaca kembali dengan tipe, nama, dan `basedOn` yang
benar.

```python
styles = etree.fromstring(parts["word/styles.xml"])
table = {
    style.get(w("styleId")): style for style in styles.findall(w("style"))
}
assert "Heading1" in table
assert table["Heading1"].get(w("type")) == "paragraph"

style = etree.SubElement(styles, w("style"))
style.set(w("type"), "character")
style.set(w("styleId"), "SpikeVerify")
etree.SubElement(style, w("name")).set(w("val"), "Spike Verify")
etree.SubElement(style, w("basedOn")).set(w("val"), "DefaultParagraphFont")
etree.SubElement(style, w("rPr"))
parts["word/styles.xml"] = etree.tostring(
    styles, xml_declaration=True, encoding="UTF-8", standalone=True
)
```

## 4. Yang tidak bisa dilakukan lxml

Daftar berikut adalah batas nyata dari spike, bukan kekurangan implementasi.

1. **Kontainer ZIP dan OPC.** `lxml` hanya memproses XML. Membaca/menulis
   entri `word/footerN.xml`, `[Content_Types].xml`, dan `_rels/*.rels` tetap
   memerlukan `zipfile` (standard library). `lxml` tidak tahu urutan entri,
   timestamp, kompresi, atau nama part.
2. **Determinisme ZIP.** Timestamp tetap, urutan entri, `external_attr`, dan
   level kompresi diatur `zipfile.ZipInfo`, bukan `lxml`. Hasil byte juga
   bergantung pada versi zlib/Python; determinisme lintas implementasi ZIP
   tidak diuji.
3. **Validasi schema OOXML penuh.** `lxml` punya `XMLSchema`, tetapi repo tidak
   menyertakan XSD ECMA-376. Yang diuji hanya well-formedness dan invariant
   yang ditulis manual: urutan anak `sectPr`, target relationship, content
   type, duplikasi `Id`, dan referensi footnote. Validasi content model
   lengkap, `mc:AlternateContent`, serta aturan bisnis Word tidak dicakup.
4. **Hasil field dan pagination.** `lxml` dapat menulis `w:fldChar`,
   `w:instrText`, dan nilai cache, tetapi tidak menghitung nomor halaman,
   isi TOC, nomor `SEQ`, nomor footnote, atau layout. Word tetap perlu
   memperbarui field saat dokumen dibuka.
5. **Membuka/menyegarkan dokumen di Word.** Tidak ada COM/Word di lingkungan
   ini. Spike membuktikan paket dapat dibuka ulang oleh `lxml`, bukan bahwa
   Word menerima dan merender hasilnya.
6. **Tanda tangan digital dan enkripsi.** Keduanya memerlukan library
   kriptografi dan format CFB; bukan ranah `lxml`.
7. **Operasi filesystem atomik.** `os.replace` dan pembersihan berkas
   sementara berasal dari standard library, bukan `lxml`.
8. **Preservasi prefix/namespace secara otomatis.** `lxml` mempertahankan
   prefix part yang diparse, tetapi elemen baru memakai prefix sesuai `nsmap`.
   Tanpa `nsmap`, muncul `ns0:`/`ns1:`. Ini valid, tetapi perlu disengaja bila
   targetnya perbandingan byte atau C14N dengan paket lain.
9. **Metadata dan waktu.** `docProps/core.xml` berisi timestamp. `lxml` dapat
   menulisnya, tetapi nilai waktu harus ditentukan pemanggil agar build
   deterministik; `lxml` tidak menyediakan jam tetap.

## 5. Rekomendasi

**Cukup `lxml` + standard library; `python-docx` tidak diperlukan sebagai
runtime dependency untuk package pass.**

Alasan:

- seluruh operasi package pass yang diuji berhasil: `sectPr`, part footer baru,
  relationship, content type, field, footnote, style, verifikasi paket, dan
  simpan deterministik;
- `lxml` memberi kontrol langsung atas byte part, urutan anak, prefix, dan
  serialisasi, sehingga invariant "part non-target byte-identik" dan
  determinisme dapat dijaga tanpa lapisan abstraksi tambahan;
- `python-docx` akan menambah dependency runtime, menyembunyikan beberapa
  detail serialisasi, dan tidak menghilangkan kebutuhan verifikasi OPC manual;
- `zipfile`, `hashlib`, dan `os.replace` sudah cukup untuk kontainer,
  digest, dan simpan atomik.

`python-docx` tetap boleh dipakai sebagai alat dev/parity di luar runtime bila
suatu saat diperlukan untuk pemeriksaan independen, tetapi spike ini tidak
memakainya sama sekali. Batas yang harus diterima: verifikasi schema penuh dan
render Word tidak digantikan oleh `lxml`; keduanya tetap menjadi gate manual
atau gate parity terpisah.

## 6. Reproduksi

Skrip spike, paket hasil mutasi, dan `results.json` berada di
`%TEMP%/opencode/package-spike/` (scratch, tidak di-commit). Perintah yang
dijalankan dari akar repo:

```bash
uv run python "$TEMP/opencode/package-spike/spike.py" \
  src/autooffice/docx/data/formats/undip-msi/reference.docx \
  "$TEMP/opencode/package-spike/build/Tugas.docx" \
  "$TEMP/opencode/package-spike/out"
```

Skrip berhenti dengan `AssertionError` bila satu pemeriksaan gagal. Skrip
menulis `results.json` dan paket hasil mutasi untuk tiap langkah; semuanya
dibuka ulang dengan `lxml` sebelum laporan ditulis. Skrip dijalankan dua kali
pada lingkungan yang sama; hash paket langkah 1 sampai 6 identik pada kedua
run.

## 7. Yang tidak terverifikasi

- Pembukaan dan rendering oleh Microsoft Word, LibreOffice, atau aplikasi
  Office lain. Tidak ada COM/Word; LibreOffice juga tidak terpasang.
- Validasi terhadap XSD ECMA-376 transitional/strict. Hanya well-formedness
  dan invariant manual yang diperiksa.
- Perhitungan hasil field, pagination, nomor footnote, dan TOC oleh Word.
- Determinisme ZIP lintas versi Python/zlib atau lintas sistem operasi.
- Part yang memakai `mc:AlternateContent`, `w14`/`wp14` extension, atau
  namespace tambahan yang tidak muncul di dua bahan uji.
- Perbandingan independen dengan `python-docx` (sengaja tidak dipakai).
- Dokumen dengan footnote yang belum punya `word/footnotes.xml`; kedua bahan
  uji sudah memilikinya. Pembuatan part dari nol mengikuti mekanisme OPC yang
  sama seperti footer dan belum diuji terpisah.
- Part XML lain di luar enam butir, misalnya `word/numbering.xml`, bookmark,
  komentar, dan pembuatan header, belum diuji khusus. Operasi dasarnya sama
  (parse, cari, ubah, serialisasi), tetapi belum ada bukti spike untuk part
  tersebut.
- Build contoh tidak memuat diagram PlantUML karena PlantUML tidak terpasang;
  hal ini tidak mengubah hasil operasi package.

## 8. Rujukan

Label registry yang dipakai halaman ini: `lxml documentation`,
`OOXML ECMA-376`, dan `python-docx documentation`. URL resminya ada di
[registry referensi](../references.md). Konteks pekerjaan ada di
[rencana clean room](../clean-room-plan.md), dan aturan package ada di
[dokumentasi package DOCX](../docx/package.md).
