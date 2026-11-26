# Kontrak Spesifikasi Layout

Kontrak ini membekukan layout deck v2 sebagai data template, bukan layout
engine runtime. Author memilih satu dari 16 layout dan mengisi slotnya; binder
meng-clone slide layout dari template dan mengisi placeholder pada rect yang
sudah ada. Tidak ada `LayoutPlan`, `rows` author, `span` author, atau
perhitungan posisi saat build.

Status: aktif, schema `autooffice.deck/v2`.
Sumber: [`src/autooffice/deck/data/template-spec.yaml`](../../src/autooffice/deck/data/template-spec.yaml),
`src/autooffice/deck/template/contract.py`,
`src/autooffice/deck/render/binder.py`, dan
`tools/deck_template/build.py`.

## Daftar Isi

- [Input dan output](#input-dan-output)
- [Bentuk spec](#bentuk-spec)
- [Otoritas slot dan row](#otoritas-slot-dan-row)
- [Placeholder](#placeholder)
- [Geometri dan token](#geometri-dan-token)
- [Komposisi vertikal dan alignment](#komposisi-vertikal-dan-alignment)
- [Overflow](#overflow)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Input dan output

- Input: `template-spec.yaml`, token design, dan dua theme.
- Output: dua template PPTX dengan satu slide per layout dan placeholder
  `ph_*`.
- Binder menerima `DeckIR`, template theme, dan `Theme`; ia tidak menerima
  `LayoutPlan`.
- Posisi shape berasal dari slide template. Binder hanya mempertahankan rect
  placeholder saat mengganti tabel, chart, gambar, atau diagram.

## Bentuk spec

`template-spec.yaml` berisi `version`, `layouts`, dan `slots`.

- Setiap layout punya `rows` berurutan. Satu row punya `weight` relatif dan
  daftar `slots`.
- Row dapat menimpa span global slot melalui `spans`, misalnya 7+5 pada
  `image-split`.
- Layout `cover` dan `closing` memakai `align: center`; layout lain default
  `left`.
- Slot global mendefinisikan `type`, `role`, `span`, dan `sample`; slot metric
  juga mendefinisikan `sample_label`.
- `weight` hanya menentukan tinggi relatif terhadap sisa area konten setelah
  row gap. Tidak ada tinggi absolut di spec.
- Urutan layout di spec wajib sama dengan `LAYOUT_NAMES` di schema dan
  `template/contract.py`.

Daftar 16 layout, row, dan slot tidak diulang di dokumen ini. Sumber
kebenarannya adalah spec di atas; checker
`tools/quality/check_deck_template.py` memastikan spec, template, dan schema
saling cocok.

## Otoritas slot dan row

- Nama slot author sama dengan ID slot di spec, tanpa prefix `ph_`.
- Tipe slot menentukan payload YAML: teks, bullet, metric, tabel, chart,
  diagram, atau gambar.
- Slot wajib harus ada. Slot opsional yang tidak hadir tidak menggeser slot
  lain; posisi shape sudah ditetapkan template.
- `toc` memakai minimal satu dari `group1` sampai `group3`.
- `kpi` memakai minimal satu dari `kpi1` sampai `kpi4`.
- Role teks adalah properti slot/template, bukan field YAML.
- Tidak ada layout custom, block ID bebas, atau `span` author.

## Placeholder

- Setiap slot teks, bullet, tabel, chart, diagram, atau gambar menjadi satu
  shape `ph_<slot>`.
- Slot metric menjadi dua shape: `ph_<slot>_value` dan `ph_<slot>_label`.
- Nama placeholder harus unik per slide dan sama persis dengan kontrak spec.
- Setelah diisi, binder mengganti nama shape menjadi nama slot tanpa prefix
  `ph_`; verifier menolak sisa shape `ph_*`.
- Shape `ph_legend` disediakan layout `chart` dan diisi hanya bila block chart
  punya `legend`; bila tidak, shape dihapus.
- Placeholder asing, placeholder duplikat, atau placeholder wajib yang hilang
  ditolak oleh `assert_template` dengan `DECK-TEMPLATE`.

## Geometri dan token

- Kanvas, margin, gutter, row gap, radius, padding, ukuran font, dan warna
  berasal dari `src/autooffice/design/data/tokens.yaml` serta
  `themes.yaml`.
- Generator template menghitung koordinat dari grid 12 kolom dan bobot row.
  Build tidak menghitung ulang koordinat.
- Dua theme hanya mengganti warna; geometri dan tipografi tidak berubah.
- Template di-commit bersama `templates.sha256`; perubahan desain dilakukan
  dengan mengubah spec/token lalu menjalankan generator, bukan mengedit PPTX
  manual.
- Binder memakai format teks dari template. Binder hanya menetapkan format
  tabel dari token (header, zebra, emphasis, border, padding, ukuran).

## Komposisi vertikal dan alignment

Alignment teks dan posisi row sudah ditetapkan saat template dibuat. `cover`
dan `closing` memakai teks rata tengah; layout lain rata kiri. Tidak ada field
YAML untuk alignment, `vertical_align`, atau offset.

Binder tidak menggeser row untuk menengahkan konten. Bila isi lebih panjang
dari rect, PowerPoint dapat menampilkan teks yang meluber; engine tidak
memperkecil font atau memotong teks secara diam-diam.

## Overflow

- Tidak ada pengukuran teks runtime untuk shape umum.
- Binder mengukur tinggi tabel memakai metrik Liberation Sans, lebar kolom
  proporsional, padding token, dan line-height token.
- Bila estimasi tinggi tabel melebihi tinggi rect, build menambahkan warning
  dan tetap menulis PPTX. Isi tabel tidak diperkecil otomatis.
- Di atas 12 kolom atau 30 baris data adalah error schema, bukan warning.
- Tidak ada autofit, shrink, ellipsis, atau pemotongan teks otomatis.
- Gambar dan diagram memakai contain; tidak ada crop atau regangan.

## Invariant

- Tepat 16 layout sesuai urutan kontrak.
- Setiap layout punya satu slide di setiap template theme.
- Slot dan tipe di spec cocok dengan `LAYOUT_RULES` di schema.
- Placeholder wajib ada dan unik; tidak ada placeholder asing.
- Semua geometri berasal dari spec/token/template, bukan YAML author.
- Binder tidak mengubah rect placeholder saat mengganti objek.
- Dua theme menghasilkan geometri yang sama kecuali warna.
- Template yang hash-nya berbeda dari manifest ditolak checker.
- Tidak ada `LayoutPlan`, `rows` author, `span`, atau `layout: custom`.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Spec memuat 16 layout dan slot wajib. | `tools/quality/check_deck_template.py`, `tests/deck/test_template_contract.py` |
| Template kedua theme memenuhi placeholder. | `tests/deck/test_template_contract.py`, `check_deck_template.py` |
| Placeholder asing atau duplikat ditolak. | `tests/deck/test_template_contract.py` |
| Hash template cocok dengan manifest. | `check_deck_template.py` |
| Judul memakai warna aksen theme. | `check_deck_template.py` |
| Rect placeholder dipertahankan saat objek diganti. | `tests/deck/test_build.py`, `tests/deck/test_binder_edges.py` |
| Overflow tabel menjadi warning. | `tests/deck/test_build.py` |
| Tidak ada sisa placeholder atau teks contoh. | `src/autooffice/deck/verify/output.py`, `tests/deck/test_verify_output_edges.py` |
