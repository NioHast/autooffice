# Batas Keamanan Resource

Dokumen ini mencatat batas resource dan parser aman untuk input yang tidak
sepenuhnya tepercaya: paket DOCX, output PPTX, berkas `deck.yaml`, media, dan
diagram PlantUML. Tidak ada proses Office, COM, atau `pywin32` pada build.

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
`..` ditolak schema. Build meresolusi path gambar/diagram dan menolak berkas
yang keluar dari direktori deck.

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

- Gambar hanya `.png`, `.jpg`, `.jpeg`, atau `.webp`.
- Diagram hanya `.puml`.
- WebP dinormalisasi ke PNG oleh binder.
- PlantUML membaca sumber dari stdin dan menulis PNG ke stdout (`-pipe`);
  tidak ada shell dan tidak ada akses berkas dari diagram karena `-secure`.
- Batas sumber PlantUML 1.000.000 byte.
- Batas PNG PlantUML 32 MiB.
- Timeout render 180 detik.
- Output bukan PNG valid, kosong, atau melewati batas adalah error keras.
- Cache PlantUML dan math ditulis atomik dan hanya dipakai bila valid.

## PlantUML

Renderer memakai `AUTOOFFICE_PLANTUML` (wajib menunjuk `plantuml.jar`) dan
`AUTOOFFICE_JAVA` (wajib menunjuk executable Java). Tidak ada fallback `PATH`.
Proses dijalankan tanpa shell, dengan `-Djava.awt.headless=true`, `-pipe`,
`-tpng`, `-charset UTF-8`, dan `-secure`.

## Kredensial Google

- Token OAuth disimpan di luar repo dan tidak pernah ditulis ke state deck.
- State hanya memuat ID presentasi, ID spreadsheet, chart key, sheet/chart ID,
  dan hash data.
- State tidak boleh memuat path absolut.
- `.autooffice/` adalah artefak lokal dan tidak boleh di-commit.

## Verifikasi

- `tests/docx/test_package_roundtrip.py`
- `tests/docx/test_validate_stage.py`
- `tests/deck/test_schema.py`
- `tests/deck/test_build.py`
- `tests/deck/test_verify_output_edges.py`
- `tests/deck/test_plantuml.py`
- `tests/deck/test_math.py`
- `tests/deck/slides/test_state.py`
