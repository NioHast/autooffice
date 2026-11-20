# Kontrak Renderer PPTX

Kontrak ini membekukan input, output, dan larangan renderer PPTX. Renderer
menggambar `DeckIR` dan `LayoutPlan` menjadi presentasi native dengan
`python-pptx`; ia tidak membaca YAML, tidak membaca file token, dan tidak
menciptakan teks. Staging Google Slides memakai renderer yang sama.

Status: F0 contract, version 1; diamendemen [ADR 0017](../decisions/0017-remove-caption-and-source.md).
Sumber: AUTO_OFFICE_PLAN.md bagian 8.1 dan 8.3.

## Daftar Isi

- [Input dan output](#input-dan-output)
- [Aturan presentasi](#aturan-presentasi)
- [Teks, tabel, chart, dan gambar](#teks-tabel-chart-dan-gambar)
- [Alt text dan key](#alt-text-dan-key)
- [Font dan pengukuran](#font-dan-pengukuran)
- [Staging Slides](#staging-slides)
- [Catatan implementasi F1](#catatan-implementasi-f1)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Input dan output

```python
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol


class OutputTarget(StrEnum):
    PPTX = "pptx"
    SLIDES = "slides"


@dataclass(frozen=True, slots=True)
class CoverageReport:
    missing_keys: tuple[str, ...]
    duplicate_keys: tuple[str, ...]
    unkeyed_visible: tuple[str, ...]
    missing_alt: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not (
            self.missing_keys or self.duplicate_keys or self.unkeyed_visible or self.missing_alt
        )


@dataclass(frozen=True, slots=True)
class RenderRequest:
    deck: DeckIR
    layout: LayoutPlan
    theme: Theme
    target: OutputTarget
    workspace: Path


@dataclass(frozen=True, slots=True)
class RenderResult:
    artifact_path: Path
    coverage: CoverageReport
    warnings: tuple[str, ...]
    content_hash: str
    target_metadata: Mapping[str, str]


class DeckRenderer(Protocol):
    def render(self, request: RenderRequest) -> RenderResult: ...
```

- Input: `DeckIR`, `LayoutPlan`, `Theme`, `OutputTarget`, dan `workspace`.
- Output: artefak, `CoverageReport`, warning, hash konten, dan metadata target.
- `CoverageReport.ok` hanya `True` bila keempat daftar temuan kosong.
- `target_metadata` read-only; renderer tidak menerima path YAML.

## Aturan presentasi

- Ukuran 16:9, 13.333 x 7.5 inci.
- Dibangun dengan `python-pptx`; master, theme color/font, dan layout visual
  dihasilkan dari token.
- Tidak ada base `.pptx` di repo atau dari user; presentasi kosong library
  hanya container teknis.
- Slide background dari token; semua shape, table, chart, image, notes, dan
  alt text dibuat native.
- Tidak ada animasi, transisi, SmartArt, video, atau audio; tidak ada node
  timing atau transition di OOXML.
- Tidak ada placeholder layout yang tidak dipakai.

## Teks, tabel, chart, dan gambar

- Word wrap aktif; auto-size dimatikan; tidak ada shrink.
- Spasi paragraf dan line-height dari token; minimum 10 pt.
- Teks yang overflow gagal sebelum render atau saat verifikasi layout.
- Table memakai `shapes.add_table`, header baris pertama, tanpa merged cell;
  border dan fill dari token, angka rata kanan, teks rata kiri.
- Chart `bar`, `line`, dan `donut` native; data native, bukan shape; title,
  legend, gridline, axis, dan font dari token.
- Image crop native dan proporsional; WebP dinormalisasi ke PNG sebelum embed.
- Notes native hanya untuk slide yang punya `notes`; key `sNN.notes`.
- Table dan chart tidak boleh diubah menjadi gambar.

## Alt text dan key

- Shape teks berkey memiliki `name` yang memuat key dan `title` berisi key
  yang sama; `description` berisi teks manusia atau deskripsi aksesibilitas.
- Image dan diagram memiliki `descr` alt manusia; chart memiliki alt manusia
  di `descr` dan key chart di metadata.
- Chrome memakai nama `chrome:*` dan bukan key.
- Coverage memeriksa key shape, key table cell, chart, notes, dan alt.
- Key table cell dibaca dari XML table native, bukan dari shape terpisah.

## Font dan pengukuran

- Renderer memakai family `Arial`. Family berasal dari token typography dan
  tidak ditulis oleh author di YAML.
- PPTX tidak membawa font tertanam. Tidak ada pemanggilan Office atau COM
  untuk embedding.
- Dua TTF Liberation Sans (Regular dan Bold) dibundel di
  `src/autooffice/assets/fonts/liberation-sans/` hanya untuk pengukuran.
  Berkas itu tidak ditanam ke PPTX dan tidak menjadi family tampilan.
- Layout diukur dengan metrik Liberation Sans yang metrik-kompatibel Arial.
  Renderer menerima `LayoutPlan` yang sudah dihitung; renderer tidak mengukur
  ulang teks.
- Di Android, Linux, atau lingkungan tanpa Arial, aplikasi dapat mengganti
  Arial dengan Liberation Sans atau font substitusi. Tata letak umumnya tetap
  sama karena metrik kompatibel, tetapi bentuk glyph dapat berbeda.
- `RenderResult.content_hash` dihitung dari berkas PPTX final. Tidak ada pass
  embedding yang mengubah byte setelah render.
- PPTX harus bisa dibuka PowerPoint tanpa prompt repair.
- Test memeriksa nama family Arial, tidak adanya part `ppt/fonts/*.fntdata`,
  dan tidak adanya `p:embeddedFontLst`.

## Staging Slides

- `--target slides` membuat staging PPTX internal dengan layout dan teks yang
  sama.
- Hanya pada target `slides`, chart diganti placeholder shape, bukan native
  chart.
- Placeholder bernama dan beralt `autooffice:chart:<chart_id>`.
- Staging bukan deliverable dan tidak dipertahankan setelah push.
- Deliverable `pptx` tetap memakai chart native.

## Catatan implementasi F1

Status F1-PPTX: text, bullets, quote, metric, code, table, image, notes,
divider, spacer, diagram, chart native `bar`/`line`/`donut`, coverage, tema
OOXML, dan larangan timing/transition sudah diterapkan. Placeholder chart hanya
dipakai untuk staging target `slides`; target `pptx` memakai chart native, dan
warning placeholder hanya dikeluarkan untuk `slides`. Renderer memakai Arial
tanpa embedding; target Slides memakai family yang sama dan dapat melakukan
substitusi font.

| Area | Perilaku F1 | Batas kontrak |
| --- | --- | --- |
| Shape berkey | Nama `autooffice:key:<key>`, `title` sama dengan key, `descr` berisi teks manusia. | Kontrak shape berkey di atas tetap berlaku. |
| Chrome | Nama `chrome:<nama>`; tidak dihitung coverage. | Chrome terdaftar saja. |
| Table | Nama `autooffice:table:<slide>.<block>`; key sel disimpan di `a:tcPr/a:extLst/a:ext` namespace `urn:autooffice:key`. | Table native `shapes.add_table`; key dibaca dari XML tabel. |
| Image/diagram | Nama `autooffice:image:<slide>.<block>` atau `autooffice:diagram:<slide>.<block>`, alt manusia di `descr`. | Crop native `contain`/`cover`; WebP dinormalisasi ke PNG sebelum embed. Diagram dirender PlantUML menjadi PNG; lihat [plantuml.md](plantuml.md). |
| Chart | Chart native `bar`/`line`/`donut` untuk target `pptx`; staging `slides` memakai placeholder `autooffice:chart:<slide>.<block>` dengan key chart di extension `cNvPr`. | Chart native wajib untuk deliverable; placeholder hanya untuk staging Slides dan diganti linked chart Google. `RenderResult.warnings` menyebut placeholder hanya pada target `slides`. |
| Font | Token typography memakai `Arial`; layout diukur dengan Liberation Sans yang dibundel untuk pengukuran. | Tidak ada embedding font atau panggilan Office COM. Substitusi font di lingkungan tanpa Arial dapat mengubah bentuk glyph, bukan geometri layout. |
| Coverage | Key asing dilaporkan lewat `unkeyed_visible` karena `CoverageReport` F0 tidak punya field `extra`. | Bentuk `CoverageReport` tidak berubah. |
| Workspace | Path gambar relatif diselesaikan terhadap `RenderRequest.workspace`. | Tidak membaca YAML atau file token. |

Test perilaku F1 ada di `tests/deck/render/pptx/`. Artefak tetap ditulis
atomik setelah coverage lulus; bila coverage gagal, file final tidak dibuat.

## Invariant

- Satu renderer PPTX untuk PPTX dan staging Slides.
- Protokol `DeckRenderer` hanya punya
  `render(request: RenderRequest) -> RenderResult`; target dibaca dari
  `request.target`.
- Renderer tidak membaca YAML dan tidak membaca file token dari disk.
- Renderer tidak menciptakan teks; semua teks berasal dari IR atau chrome terdaftar.
- Renderer tidak membuat shape caption media atau catatan sumber slide. Field\n  block `caption` dan field slide `source` dihapus oleh ADR 0017; keterangan\n  ditulis sebagai block `text` dengan `role: caption`.
- Renderer tidak menulis output final sebelum coverage lulus.
- Renderer tidak menelan error, tidak memakai template eksternal, dan tidak
  melakukan fallback ke HTML, LibreOffice, atau screenshot.
- Output deterministik untuk input yang sama, kecuali timestamp yang dinormalisasi.
- Semua output ditulis atomik; file sementara bukan output final.
- Error menyebut input, slide ID, block ID, key, dan target bila relevan.
- Tidak ada shrink, animasi, transisi, SmartArt, video, atau audio.
- Tidak ada embedding font. Build tidak gagal karena font sistem tidak
  tersedia.

## Acceptance

Catatan F0: test bentuk ada di `tests/contract/test_contract_shapes.py` dan `tests/contract/test_f0_scaffold.py`. Test perilaku yang disebut di tabel ini ada di suite terkait.

| Aturan | Test kontrak |
| --- | --- |
| Tidak ada `<p:timing>` dan `<p:transition>` di PPTX. | `tests/deck/render/pptx/test_renderer.py::test_renderer_never_writes_timing_or_transition` |
| Font family Arial dan tidak ada part font tertanam. | `tests/deck/render/pptx/test_pptx_fonts.py`. |
| Build PPTX tidak memanggil Office atau COM. | `tests/cli/test_deck_build.py`; review import. |
| Table terdeteksi native, bukan gambar atau shape group. | `tests/deck/render/pptx/test_table.py` |
| Chart terdeteksi native dan data sama dengan IR. | `tests/deck/render/pptx/test_chart.py` |
| Shape teks berkey punya `name` dan `title` yang cocok. | `tests/deck/render/pptx/test_blocks.py` |
| Image dan diagram punya alt manusia di `descr`. | `tests/deck/render/pptx/test_image.py` |
| Notes hanya dibuat untuk slide yang punya `notes`. | `tests/deck/render/pptx/test_renderer.py` |
| Coverage gagal berarti tidak ada output final. | `tests/deck/render/pptx/test_renderer.py` |
| PPTX terbuka di PowerPoint tanpa repair. | Verifikasi manual pada gate final; `python-pptx` membuka hasil di tes. |
| Golden PPTX memeriksa struktur dan posisi slot. | Belum ada golden; struktur diuji di `tests/deck/render/pptx/test_blocks.py`. |

[Rencana AutoOffice](../../AUTO_OFFICE_PLAN.md)
