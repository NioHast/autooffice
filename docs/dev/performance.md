# Performance

Halaman ini menjelaskan tes performa deck besar dan benchmark indeks marker
DOCX di `tests/performance/`, serta optimasi cache dan indeks yang sudah
diterapkan. Tes deck menjaga agar kompilasi, pembentukan key manifest, dan
layout plan tetap selesai dalam waktu wajar saat jumlah slide bertambah.
Benchmark marker DOCX menjaga skala lookup anchor terhadap jumlah blok
Markdown dan paragraf. Benchmark waktu tidak masuk suite default; suite
default menjaga bentuk indeksnya secara deterministik.

## Cakupan

`test_large_deck.py` membangun deck YAML sintetis di `tmp_path`. Setiap slide
memakai layout custom dengan campuran konten yang sama:

- teks judul dan lead;
- bullets;
- tabel;
- chart batang;
- referensi gambar PNG kecil;
- notes pembicara.

Test default (100 slide) melakukan kompilasi ke `DeckIR` dan `KeyManifest`,
lalu membuat `LayoutPlan` untuk seluruh slide. Assertion utamanya:

- compile dan plan selesai di bawah 15 detik pada mesin pengembangan;
- jumlah key kira-kira 100 kali deck satu slide (toleransi 5 persen);
- tidak ada key duplikat;
- dua run compile dan plan menghasilkan output yang identik.

Test default tidak merender PPTX. Render 100 slide terlalu mahal untuk suite
rutin.

## Marker DOCX

`test_docx_marker_index.py` mengukur satu pemanggilan `_toc_list_anchors`
untuk 50, 100, 200, dan 400 pasangan blok Markdown/paragraf. Fixture
`lists`: N paragraf body + N blok Markdown yang tidak cocok, dengan empat
marker daftar sehingga lookup menempuh seluruh blok. Fixture `toc`: pasangan
yang sama dengan satu marker `daftar-isi`. Keduanya memakai builder
`_MarkerAnchorIndex` yang sama. Test ini `@pytest.mark.slow`; angkanya adalah
benchmark mesin pengembangan, bukan jaminan lintas-mesin.

Yang dijaga suite default bukan waktu, melainkan bentuk indeks:
`tests/docx/test_lists.py::test_list_marker_anchors_build_index_once`
memastikan `_MarkerAnchorIndex` dibangun tepat sekali untuk empat marker dan
dipakai satu kali per marker, sedangkan
`tests/docx/test_toc.py::test_marker_anchor_builds_paragraph_index_once`
memastikan `marker_anchor` membangun indeks paragraf sekali, bukan memindai
body per blok. Stage `toc` dan `lists` memakai builder yang sama di
`stages/toc.py`.

## Marker slow

Test berat memakai `@pytest.mark.slow`:

| Test | Beban |
| --- | --- |
| `test_500_slide_deck_compiles_within_budget` | Kompilasi 500 slide tanpa plan atau render. |
| `test_ten_slide_deck_renders_to_pptx` | Render 10 slide ke PPTX dan cek coverage. |
| `test_list_marker_anchor_lookup_scales_linearly` | Lookup empat marker lists pada 50/100/200/400 pasangan; batas eksponen < 1,2 dan 200 pasangan < 0,5 detik. |
| `test_toc_marker_anchor_lookup_scales_linearly` | Lookup marker `daftar-isi` pada 50/100/200/400 pasangan; batas eksponen < 1,2 dan 200 pasangan < 0,5 detik. |

`pytest.ini` menambahkan marker `slow` dan `addopts = -m "not slow"`. Artinya
run default melewati test berat secara otomatis tanpa perlu flag tambahan.

## Menjalankan

Jalankan test default dari akar repo:

```bash
uv run pytest tests/performance -q
```

Jalankan hanya test berat:

```bash
uv run pytest tests/performance -q -m slow
```

Jalankan eksplisit tanpa test berat bila `addopts` diubah di masa depan:

```bash
uv run pytest tests/performance -q -m "not slow"
```

Jalankan satu test tertentu:

```bash
uv run pytest tests/performance/test_large_deck.py -q -k deterministic
uv run pytest tests/performance/test_docx_marker_index.py -q -m slow
```

## Cache dan indeks

Beberapa optimasi sudah diterapkan dan dijaga test perilaku, bukan hanya
benchmark:

| Area | Mekanisme | Efek terukur |
| --- | --- | --- |
| PlantUML DOCX | Cache persisten `.laporan/cache/plantuml` dengan kunci hash render + opsi + fingerprint executable, plus sidecar untuk fallback tanpa engine. | 4x cold, 2,4x warm |
| Pengukuran deck | `lru_cache` 8.192 entri untuk `measure_text` dan `measure_code_text`; kunci memakai nilai tipografi yang sudah diresolusi. | 2,62x cold, 19,3x warm |
| Coverage deck | Indeks binding per key dan per slide sehingga plan dan report tidak memindai seluruh binding berulang kali. | 16x dan 7,86x |
| Perubahan pohon DOCX | `tree_digest` menghitung SHA-256 serialisasi langsung, menggantikan C14N pada pohon yang sama. | sekitar 12x |
| Versi PlantUML | `Implementation-Version` dibaca dari manifest jar tanpa JVM; subprocess `--version` hanya fallback. | 11,5x |
| Marker DOCX lists | Fixture empat marker daftar; `_MarkerAnchorIndex` membangun peta paragraf, tabel, dan kemunculan blok sekali. | 200 pasangan 4,15 s → 0,05 s (eksponen 1,99 → 1,04) |
| Marker DOCX toc | Fixture satu marker `daftar-isi`; builder dan resolver yang sama dipakai `marker_anchor`. | 200 pasangan 1,10 s → 0,03 s (eksponen 2,02 → 1,06) |

Angka efek terukur di atas berasal dari pengukuran mesin pengembangan dan
bukan ambang test, sehingga boleh berubah antar-mesin. Benchmark slow memakai
batas longgar untuk menangkap regresi eksponen, bukan target kinerja. Yang
dijaga suite adalah perilaku: cache tidak memanggil engine saat hit, invalidasi
cache benar, hasil pengukuran cache sama dengan jalur non-cache, plan coverage
tetap cocok dengan referensi, dan indeks marker dibangun sekali.
Rincian kontrak cache PlantUML ada di
[contracts/plantuml.md](../contracts/plantuml.md#cache).

## Batas dan interpretasi

- Ambang 15 detik untuk 100 slide sengaja longgar; mesin lambat atau cold start
  font masih punya ruang. Jangan mengubahnya menjadi ambang mikrodetik.
- Rasio key memakai toleransi karena perubahan konten suatu saat boleh mengubah
  jumlah key per slide. Yang dijaga adalah skalanya, bukan angka absolut.
- Batas 30 detik untuk kompilasi 500 slide adalah smoke, bukan target perf.
- Kegagalan determinisme berarti urutan slide, binding, atau geometri plan
  berubah antar-run. Periksa sumber non-deterministik seperti iterasi `set`
  atau path/working directory, bukan menaikkan toleransi.
- Tes tidak memakai jaringan atau Office. Render PPTX memakai `python-pptx`
  murni.

## Terkait

- [testing.md](testing.md): marker, golden baseline, dan perintah suite.
- [test-quality.md](test-quality.md): kriteria memilih kasus test.
- [quality-gates.md](quality-gates.md): urutan gate lokal.
