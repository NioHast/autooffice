# Kontrak Chart

Kontrak ini membekukan hubungan antara chart di YAML, chart native di PPTX,
dan linked chart di Google Slides. Chart adalah objek data, bukan gambar.
Data mengalir satu arah dari YAML ke PPTX/Sheets; tidak ada pull data chart.

Status: aktif, schema `autooffice.deck/v2`.
Sumber: `src/autooffice/deck/config/schema.py`,
`src/autooffice/deck/render/binder.py`,
`src/autooffice/deck/slides/charts.py`,
`src/autooffice/deck/slides/variant.py`, dan
`src/autooffice/deck/verify/output.py`.

## Daftar Isi

- [Bentuk data](#bentuk-data)
- [Empat tampilan chart](#empat-tampilan-chart)
- [Batas data](#batas-data)
- [Render PPTX](#render-pptx)
- [Render dan linked chart Slides](#render-dan-linked-chart-slides)
- [State dan identitas](#state-dan-identitas)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Bentuk data

Chart hanya mengisi slot `chart1` pada layout `chart` atau `chart-split`.
Field wajib: `kind`, `alt`, `categories`, dan `series`. Field opsional:
`orientation`, `unit`, dan `legend`.

- `kind`: `bar`, `line`, atau `donut`.
- `orientation`: `vertical` atau `horizontal`; hanya `bar` yang membedakan
  hasilnya.
- `alt`: teks tidak kosong. `alt` adalah deskripsi manusia, bukan pengulangan
  judul atau nama placeholder.
- `categories`: minimal dua string.
- `series`: minimal satu; setiap item punya `name` dan `values`.
- `values`: angka finite; panjangnya sama dengan `categories`.
- `unit`: teks opsional; dirender sebagai teks 10 pt muted di area `unit`
  tepat di bawah plot, bukan sebagai judul sumbu.
- `legend`: daftar string opsional; mengisi shape `ph_legend` bila layout
  menyediakannya. Bila kosong, legend dihasilkan dari nama seri untuk `bar`
  dan `line`, atau nama kategori untuk `donut`.

Chart tidak memuat judul, warna, ukuran font, posisi, atau caption. Judul
slide sudah representatif; field `title`, `caption`, dan `source` tidak ada.

## Empat tampilan chart

Demo deck memakai empat tampilan:

- `bar` dengan `orientation: vertical`;
- `bar` dengan `orientation: horizontal`;
- `line`;
- `donut`.

Ketiganya adalah `kind` yang sah. "Empat varian" mengacu pada tampilan demo,
bukan empat nilai `kind`.

`line` memakai marker. `donut` adalah doughnut chart dengan satu seri. Chart
tidak pernah dirender sebagai gambar, screenshot, atau kumpulan shape.

## Batas data

- `bar` dan `line`: 1 sampai 4 seri, minimal 2 kategori.
- `donut`: tepat 1 seri dan 2 sampai 4 kategori.
- Lima seri pada `bar`/`line` atau lima kategori pada `donut` ditolak schema,
  bukan dipotong.
- `categories` tidak dibatasi maksimum untuk `bar`/`line` oleh schema, tetapi
  tampilan dapat menjadi padat dan tidak dijamin terbaca.
- Nilai boolean, string, NaN, atau infinity ditolak.

Batas ini hanya menjaga bentuk data. Engine tidak memotong seri, kategori,
atau nilai agar muat.

## Render PPTX

Binder memilih tipe native Aspose dari `kind` dan `orientation`:

- `bar` vertikal menjadi clustered column;
- `bar` horizontal menjadi clustered bar;
- `line` menjadi line with markers;
- `donut` menjadi doughnut.

Data kategori, nama seri, dan nilai ditulis ke chart data workbook yang
ditanam Aspose. Alt chart ditulis ke `descr` shape chart. Judul chart native
selalu dimatikan; judul slide menjadi satu-satunya judul. Judul sumbu juga
dimatikan dan `unit` ditulis pada shape teks `ph_unit` di bawah plot.

Legend native selalu dimatikan. Bila `legend` diisi, binder memakai daftar itu;
bila kosong, binder menghasilkan legend dari nama seri (`bar`/`line`) atau nama
kategori (`donut`). Layout `chart` mengisi shape teks `ph_legend`; layout
`chart-split` tidak memiliki area legend sehingga tidak menampilkan legend.

Binder tidak menetapkan warna per seri. Chart memakai color scheme theme
bawaan PowerPoint/Aspose; generator template mem-patch scheme itu dari token,
termasuk `chart.series` di `src/autooffice/design/data/themes.yaml`. Pemetaan
seri ke warna akhir belum diverifikasi secara visual dan bukan bagian gate.

## Render dan linked chart Slides

Variant Slides mengganti setiap chart native dengan rectangle transparan pada
rect yang sama:

- Nama shape: `autooffice-chart:<slide_id>.<slot>`.
- Alt shape: `chart.alt`.
- Part chart dan workbook tertanam dilepas dari staging agar tidak ikut upload.

Publisher lalu:

1. Meng-upload PPTX dan mengonversinya menjadi Google Slides.
2. Mengambil snapshot dan mem-preflight semua placeholder sebelum menghapus
   satu pun.
3. Membuat atau memakai satu spreadsheet per deck; nama spreadsheet
   `AutoOffice Charts - <meta.title>`.
4. Menulis data ke satu tab per chart. Nama tab adalah chart key
   `<slide_id>.<slot>`, maksimal 100 karakter dan tanpa karakter terlarang.
5. Membuat chart Sheets dan linked chart `LINKED` pada rect placeholder.
6. Menghapus placeholder setelah linked chart berhasil.

Baris 1 tab adalah header. Kolom A berisi kategori; kolom B dan seterusnya
berisi seri. Untuk donut, kolom A berisi label dan kolom B berisi nilai.
Tidak ada formula atau data dua arah. Chart object diletakkan di bawah tabel
data agar tidak menutupi data.

Spec chart Sheets memakai `legendPosition: NO_LEGEND` untuk seluruh kind. Teks
legend tetap berasal dari shape `ph_legend` pada PPTX; chart-split tidak punya
shape itu sehingga tidak menampilkan legend. `unit` juga tidak menjadi judul
sumbu di Sheets karena sudah dirender sebagai teks `ph_unit` pada slide.

Tidak ada pull, diff, atau apply untuk chart atau teks.

## State dan identitas

Identitas chart adalah `<slide_id>.<slot>`, misalnya `s09.chart1`. Identitas ini
dipakai untuk nama tab, placeholder, diagnostik, dan state. Ini bukan key teks
dan tidak dipakai untuk sinkronisasi dua arah.

State chart menyimpan `tab`, `sheet_id`, `chart_id`, `data_sha256`, dan
`spec_sha256`. Hash data dipakai untuk melewati penulisan nilai yang tidak
berubah; hash spec dipakai untuk `updateChartSpec` tanpa mengganti chart ID.
State tidak menyimpan URL, token, path absolut, atau data chart. Detail bentuk
state ada di [google-state.md](google-state.md).

## Invariant

- Chart wajib native di PPTX dan linked chart di Slides.
- Chart tidak boleh menjadi gambar.
- `alt` wajib non-kosong dan sama dengan `descr` objek.
- Jumlah kategori, seri, nama, dan nilai di output sama dengan IR.
- Batas seri dan kategori ditegakkan schema.
- Satu spreadsheet per deck, satu tab per chart, satu chart object per tab.
- Preflight gagal tidak menghapus placeholder.
- Rerun memakai kembali chart ID untuk chart key yang sama; data hanya ditulis
  ulang bila hash data berubah, dan spec diperbarui tanpa membuat chart baru.
- Data chart tidak pernah ditulis balik ke YAML.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Batas kind, seri, kategori, dan panjang nilai. | `tests/deck/test_schema.py`, `src/autooffice/deck/contracts/chart.py` |
| Chart native dan alt pada PPTX. | `tests/deck/test_build.py`, `tests/deck/test_chart.py`, `tests/deck/test_verify_output_edges.py` |
| Placeholder Slides dan linked chart. | `tests/deck/slides/test_variant.py`, `tests/deck/slides/test_publish.py` |
| Data tab, nama tab, dan hash data. | `tests/deck/slides/test_charts.py` |
| State chart strict. | `tests/deck/slides/test_state.py`, `src/autooffice/deck/contracts/state.py` |
| Adapter Google memakai linked mode. | `tests/deck/slides/test_google_clients.py` |
