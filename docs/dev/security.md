# Batas Keamanan Resource

Dokumen ini mencatat batas resource dan parser aman untuk input yang tidak
sepenuhnya tepercaya: paket DOCX, output PPTX, berkas `deck.yaml`, dan media
gambar. Tidak ada proses Office, COM, atau `pywin32` pada build.

## Package DOCX

`DocumentPackage.load` membaca byte DOCX dari disk dan `from_bytes` membuka ZIP
di memori. Paket menolak arsip yang bukan ZIP, entry dengan nama ganda, nama
part yang tidak aman, serta paket tanpa `[Content_Types].xml` atau
`word/document.xml`. Setelah itu seluruh entry dibaca sekali dan disimpan
sebagai byte part; XML hanya di-parse saat diminta.

Parser XML memakai `resolve_entities=False`, `no_network=True`, dan
`load_dtd=False`. Package pass hanya memutasi part yang memang menjadi
tanggung jawabnya; part lain dipertahankan byte-identik. Penyimpanan memakai
berkas sementara di direktori tujuan lalu `os.replace`.

## Berkas YAML deck

`autooffice.deck.config.loader` membatasi input sebelum dan sesudah safe load:

| Batas | Nilai | Konstanta |
| --- | --- | --- |
| Ukuran berkas | 1 MiB | `MAX_FILE_BYTES` |
| Kedalaman struktur | 20 | `MAX_DEPTH` |
| Jumlah dokumen YAML | 1 | - |
| Duplikat key mapping | ditolak | `allow_duplicate_keys = False` |
| Alias melingkar | ditolak | `_check_depth` |

Loader memakai `ruamel.yaml` safe mode dan menolak tag kustom. Path aset
divalidasi sebagai path relatif; path absolut, URL, drive letter, dan segmen
`..` ditolak schema. Build meresolusi path gambar dan menolak berkas yang
keluar dari direktori deck.

## Parser XML PPTX dan OMML

Parser XML untuk normalisasi paket, verifier, serta injeksi math memakai
`resolve_entities=False`, `no_network=True`, `load_dtd=False`, dan
`huge_tree=False`. Output PPTX yang dibaca verifier adalah output build
sendiri, bukan input pengguna, tetapi tetap diperlakukan sebagai data yang
harus divalidasi.

Pemeriksaan output mencakup:

- paket dapat dibuka `python-pptx`;
- tidak ada entry ZIP duplikat saat normalisasi;
- tidak ada placeholder `ph_*` atau teks contoh yang tersisa;
- tabel, picture, chart, notes, dan math cocok dengan IR.

Verifier tidak memeriksa path absolut di seluruh part PPTX. Yang diperiksa
adalah struktur dan isi output, bukan sanitasi path umum. Tidak ada klaim batas
jumlah entry atau rasio kompresi ZIP untuk output PPTX. Bila batas tersebut
dibutuhkan, itu perubahan kode dan kontrak tersendiri.

## Media

- Gambar hanya `.png`, `.jpg`, atau `.jpeg`; WebP, SVG, dan GIF ditolak.
- `autooffice.media.validate` memeriksa path di dalam root, berkas regular,
  struktur chunk PNG (CRC setiap chunk, minimal satu IDAT, dan IEND panjang 0
  tanpa data setelahnya) atau marker JPEG sampai EOI, ukuran maksimum 32 MiB,
  dan dimensi 1..20000 piksel.
- DOCX memanggil validator sebelum Pandoc; kegagalan menjadi `DOCX-ASSET`.
  Referensi gambar harus inline `![alt](path)`; reference-style
  `![alt][ref]`/`![alt][]`/`![alt]`, URL, dan `data:` ditolak.
- Validator DOCX memakai daftar `--resource-path` yang sama persis dengan
  Pandoc: workspace materialized, folder dokumen, lalu direktori aset format.
  Kandidat yang resolve-nya keluar dari root tempat ia ditemukan ditolak,
  termasuk symlink keluar; symlink yang tetap di dalam root yang sama boleh.
- Gambar di dalam code fence, indented code, code span backtick, HTML comment,
  dan blok `<pre>` bukan aset dokumen dan tidak divalidasi. Inline `<code>`
  mengikuti Pandoc: `![alt](path)` di dalamnya tetap dibaca sebagai gambar.
- Deck memvalidasi aset sebelum render; kegagalan menjadi `DECK-INPUT`.
- Fence `{.plantuml ...}` di `document.md` ditolak `DOCX-ASSET`; build tidak
  merender diagram.
- Tidak ada cache render gambar. Cache yang tersisa hanya cache math OMML.
- Cache OMML ditulis atomik dan hanya dipakai bila XML masih valid.

## Kredensial Google

- Token OAuth disimpan di luar repo dan tidak pernah ditulis ke state deck.
- State hanya memuat ID presentasi, ID spreadsheet, chart key, sheet/chart ID,
  dan hash data.
- State tidak boleh memuat path absolut.
- `.autooffice/` adalah artefak lokal dan tidak boleh di-commit.

## Verifikasi

- `tests/docx/test_package_roundtrip.py`
- `tests/docx/test_validate_stage.py`
- `tests/docx/test_image_assets.py`
- `tests/media/test_validate.py`
- `tests/deck/test_schema.py`
- `tests/deck/test_build.py`
- `tests/deck/test_verify_output_edges.py`
- `tests/deck/test_math.py`
- `tests/deck/slides/test_state.py`
