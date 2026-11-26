# Kontrak State Google

Kontrak ini membekukan state lokal adapter Google Slides dan hubungannya
dengan workbook, tab, linked chart, serta presentasi remote. State bukan
sumber kebenaran konten; ia hanya mencatat objek remote yang dimiliki satu
deck.

Status: aktif, schema `autooffice.deck-slides-state/v1`.
Sumber: [`src/autooffice/deck/slides/state.py`](../../src/autooffice/deck/slides/state.py),
`src/autooffice/deck/slides/charts.py`,
`src/autooffice/deck/slides/publish.py`, dan
`src/autooffice/deck/slides/variant.py`.

## Daftar Isi

- [Tujuan](#tujuan)
- [Lokasi dan bentuk state](#lokasi-dan-bentuk-state)
- [Identitas remote](#identitas-remote)
- [Layout tab](#layout-tab)
- [Linked chart dan placeholder](#linked-chart-dan-placeholder)
- [Urutan publish dan kegagalan](#urutan-publish-dan-kegagalan)
- [Keamanan](#keamanan)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Tujuan

State menyimpan ID presentasi, ID spreadsheet, dan status chart remote untuk
satu deck. State tidak menyimpan token OAuth, URL, data chart, atau path
absolut. State ditulis hanya setelah seluruh operasi publish berhasil.

Tidak ada state teks, key teks, pull, diff, atau apply. Target Slides adalah
push satu arah.

## Lokasi dan bentuk state

Path default: `.autooffice/state/<stem>.json` di samping `deck.yaml`. State
dibaca dan ditulis dengan JSON UTF-8, field strict, dan penulisan atomik
(`fsync` lalu `os.replace`).

Bentuk state:

```json
{
  "schema": "autooffice.deck-slides-state/v1",
  "deck_sha256": "<64 karakter heksadesimal>",
  "presentation_id": "<id atau null>",
  "spreadsheet_id": "<id atau null>",
  "charts": {
    "s09.chart1": {
      "tab": "s09.chart1",
      "sheet_id": 0,
      "chart_id": 12,
      "data_sha256": "<64 karakter heksadesimal>",
      "spec_sha256": "<64 karakter heksadesimal>"
    }
  }
}
```

Aturan field:

- `schema` wajib persis `autooffice.deck-slides-state/v1`.
- `deck_sha256` wajib SHA-256 heksadesimal lowercase dari isi `deck.yaml`.
- `presentation_id` dan `spreadsheet_id` boleh `null` atau teks non-kosong
  yang bukan path absolut.
- `charts` wajib mapping; key chart adalah `<slide_id>.<slot>`.
- Setiap chart wajib memuat `tab`, `sheet_id`, `chart_id`, dan `data_sha256`;
  `spec_sha256` opsional untuk kompatibilitas state lama dan selalu ditulis
  saat state disimpan.
- Field tambahan selain lima field tersebut ditolak.
- `tab` harus sama dengan key chart.
- `sheet_id` integer minimal 0; `chart_id` integer minimal 1.
- `data_sha256` adalah hash data tab yang ditulis pada publish terakhir.
- `spec_sha256` adalah hash spec chart Sheets, dipakai untuk memutuskan
  `updateChartSpec` tanpa membuat chart baru.
- Key dan nilai state tidak boleh berupa path absolut.

State menyimpan `presentation_id`, tetapi setiap push mengunggah PPTX baru dan
membuat presentasi baru dengan nama `meta.title`. State tidak mengubah
presentasi lama secara in-place. Workbook dan chart ID dari state dapat dipakai
ulang selama `spreadsheet_id` masih sama.

## Identitas remote

1. Presentasi hasil upload memakai nama `meta.title`. `meta.title` wajib
   non-kosong; publisher menolak deck tanpa judul sebelum upload.
2. Satu spreadsheet per deck; namanya `AutoOffice Charts - <meta.title>`.
3. Satu tab per chart; nama tab adalah chart key.
4. Satu chart object per tab.
5. Chart key unik per deck dan dibentuk dari `<slide_id>.<slot>`.
6. Nama tab maksimal 100 karakter dan tidak boleh memuat `'`, `[`, `]`, `:`,
   `*`, `?`, `/`, atau `\`.
7. Presentasi dan spreadsheet adalah objek remote; tidak ada URL di state.

## Layout tab

Baris 1 adalah header. Kolom A berisi kategori. Kolom B dan seterusnya berisi
seri. Untuk donut, kolom A berisi label dan kolom B berisi nilai.

```text
A1: Category      B1: Seri 1      C1: Seri 2
A2: Q1            B2: 12          C2: 20
A3: Q2            B3: 18          C3: 29
```

- Tidak ada formula atau data dua arah.
- Chart object diletakkan di area yang tidak menutupi data, mulai baris 8.
- Satu tab hanya berisi satu chart.
- Data hanya ditulis ulang bila `data_sha256` berubah; spec chart hanya
  diperbarui bila `spec_sha256` berubah. Data remote tidak dibaca balik menjadi
  YAML.

## Linked chart dan placeholder

1. Variant Slides mengganti chart native dengan rectangle pada rect yang sama.
   Nama shape `autooffice-chart:<slide_id>.<slot>`, alt dari `chart.alt`.
2. Publisher mengambil snapshot dan mem-preflight semua placeholder sebelum
   menghapus satu pun. Placeholder hilang, ganda, atau berada di slide index
   yang salah menggagalkan push.
3. Publisher membuat atau memakai spreadsheet, menulis data tab, lalu membuat
   chart Sheets.
4. Linked chart dibuat dengan `createSheetsChart` dan `linkingMode: LINKED`
   pada rect placeholder.
5. Placeholder dihapus setelah linked chart berhasil. Adapter Google mencatat
   shape yang sudah ikut terhapus agar pemanggilan delete berikutnya tidak
   gagal.
6. Bila salah satu langkah gagal, state tidak ditulis.

## Urutan publish dan kegagalan

```text
build PPTX native
  -> variant Slides
  -> upload Drive
  -> snapshot presentasi
  -> preflight placeholder
  -> spreadsheet + tab + nilai + chart Sheets
  -> linked chart di Slides
  -> hapus placeholder
  -> tulis state atomik
```

- Kegagalan upload, snapshot, preflight, Sheets, atau Slides tidak menulis
  state baru.
- State lama tetap berlaku bila publish gagal.
- Tidak ada rollback presentasi remote yang sudah terlanjur dibuat.
- Pengguna dapat menghapus presentasi/spreadsheet manual lewat Google Drive.
- Tidak ada mode pull, diff, atau apply untuk memulihkan state.

## Keamanan

- State tidak memuat token, client secret, atau refresh token.
- State tidak boleh memuat path absolut.
- Jangan commit `.autooffice/`; direktori tersebut berisi state lokal.
- ID presentasi dan spreadsheet bukan rahasia, tetapi tetap perlakukan sebagai
  metadata internal.

## Invariant

- Satu state per deck di `.autooffice/state/<stem>.json`.
- Field strict; field asing atau field hilang ditolak.
- Chart key sama dengan nama tab.
- `data_sha256` cocok dengan data yang ditulis pada publish terakhir.
- `spec_sha256` cocok dengan spec chart Sheets terakhir; state lama tanpa field
  ini tetap dapat dibaca dan akan diisi pada publish berikutnya.
- State hanya ditulis setelah semua panggilan API berhasil.
- State tidak menyimpan konten, URL, token, atau path absolut.
- Preflight tidak menghapus placeholder bila ada placeholder yang hilang atau
  ganda.
- Tidak ada sinkronisasi dua arah.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Bentuk state, field strict, dan path absolut. | `tests/deck/slides/test_state.py`, `src/autooffice/deck/contracts/state.py` |
| Chart key, tab, sheet, hash data, dan hash spec. | `tests/deck/slides/test_charts.py`, `tests/deck/slides/test_charts_edges.py`, `tests/deck/slides/test_state.py` |
| Preflight dan urutan kegagalan. | `tests/deck/slides/test_publish.py`, `tests/deck/slides/test_publish_edges.py` |
| Placeholder variant dan linked chart. | `tests/deck/slides/test_variant.py`, `tests/deck/slides/test_google_clients.py` |
| State hanya ditulis setelah publish sukses. | `tests/deck/slides/test_build_slides.py`, `tests/deck/slides/test_publish.py` |
