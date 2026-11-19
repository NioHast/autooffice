# Performance

Halaman ini menjelaskan tes performa deck di `tests/performance/` dan cache
PlantUML DOCX. Benchmark waktu bukan bagian suite default; suite default hanya
menjaga perilaku deterministik.

## Deck besar

`test_large_deck.py` membangun deck YAML sintetis di `tmp_path`. Setiap slide
memakai layout custom dengan campuran teks, bullets, tabel, chart, gambar PNG
kecil, dan notes. Test default melakukan kompilasi ke DeckIR dan KeyManifest,
lalu membangun LayoutPlan untuk seluruh slide.

Assertion utama:

- compile dan plan selesai di bawah batas waktu pada mesin pengembangan;
- jumlah key kira-kira linear terhadap jumlah slide;
- tidak ada key duplikat;
- dua run compile dan plan menghasilkan output yang identik.

Test default tidak merender PPTX. Render 10 slide dan kompilasi 500 slide
memakai marker `slow`.

## Marker slow

`@pytest.mark.slow` dipakai untuk beban berat:

| Test | Beban |
| --- | --- |
| `test_large_deck_compile_and_plan_stays_within_wall_clock_budget` | Compile dan plan 100 slide. |
| `test_500_slide_deck_compiles_within_budget` | Kompilasi 500 slide tanpa plan atau render. |
| `test_ten_slide_deck_renders_to_pptx` | Render 10 slide ke PPTX dan cek coverage. |

`pytest.ini` memakai `addopts = -m "not slow"`, sehingga test berat dilewati
secara otomatis pada run default.

## Menjalankan

```bash
uv run pytest tests/performance -q
uv run pytest tests/performance -q -m slow
uv run pytest tests/performance/test_large_deck.py -q -k deterministic
```

## Cache PlantUML DOCX

Cache persisten berada di `.laporan/cache/plantuml/` di samping
`document.md`. Kunci cache memuat hash render, opsi render, fingerprint
executable, dan `SOURCE_DATE_EPOCH`; PNG divalidasi sebelum dipakai. Symlink,
entri rusak, dan metadata yang tidak cocok ditolak, sehingga render lama tidak
dipakai secara keliru. Detail kontrak ada di
[contracts/plantuml.md](../contracts/plantuml.md#cache).

Cache hanya menghindari render ulang. Cache tidak mengubah hasil dan tidak
menggantikan verifikasi PNG oleh pipeline.

## Interpretasi

- Ambang waktu sengaja longgar dan bergantung mesin; yang dijaga adalah skala
  dan determinisme, bukan angka absolut.
- Kegagalan determinisme biasanya berasal dari iterasi `set`, path kerja, atau
  state global. Perbaiki sumbernya, bukan menaikkan toleransi.
- Tes tidak memakai jaringan atau Office. Render PPTX memakai `python-pptx`
  murni.

## Terkait

- [testing.md](testing.md): cara menjalankan tes.
- [test-quality.md](test-quality.md): kriteria memilih kasus test.
- [quality-gates.md](quality-gates.md): urutan gate lokal.
