# Kontrak Transcript

Kontrak ini membekukan `transcripts.md` sebagai berkas pendamping opsional
untuk naskah pembicara. Transkrip bukan teks slide, bukan notes, dan bukan
sumber teks untuk sinkronisasi.

Status: aktif, schema `autooffice.deck/v2`.
Sumber: `src/autooffice/deck/transcript/parser.py`,
`src/autooffice/deck/transcript/model.py`, dan
`src/autooffice/deck/transcript/writer.py`.

## Tujuan

Transkrip memisahkan naskah pembicara dari isi slide. Parser memetakan setiap
bagian ke `slide_id` dan membentuk `TranscriptIR`; writer menyalin berkas
sumber apa adanya ke output PPTX.

## Invariant

1. Berkas bernama `transcripts.md`, berada di folder deck yang sama dengan
   `deck.yaml`. Keberadaannya opsional.
2. Encoding UTF-8 (BOM diizinkan) dan newline boleh CRLF; parser menormalkan
   ke LF saat membaca.
3. H1 bebas dan tidak dipakai sebagai identitas. H1 hanya diizinkan sebelum
   bagian pertama.
4. Satu bagian per slide memakai heading `## <slide_id>. <judul>`.
   `<slide_id>` harus cocok dengan slide di YAML, tidak boleh duplikat, dan
   tidak boleh merujuk slide asing.
5. Bila `transcripts.md` ada, semua slide harus punya tepat satu bagian.
   Urutan bagian bebas.
6. Heading memakai titik setelah slide ID. Judul bagian tidak dicocokkan
   dengan judul slide atau `meta.title`.
7. `### Indonesia` wajib dan tidak boleh kosong. `### English` opsional, harus
   muncul setelah Indonesia, dan tidak boleh kosong bila ada.
8. Heading bahasa lain ditolak.
9. `**Perkiraan durasi:** <detik> detik` opsional. Bila ada, nilainya bilangan
   bulat positif dan hanya boleh muncul sekali per bagian.
10. Isi bagian adalah prosa Markdown biasa. Parser tidak memproses sintaks
    Markdown; teks disimpan apa adanya setelah trim baris kosong di awal/akhir.
11. Transkrip tidak masuk PPTX notes dan tidak disinkronkan ke Google Slides.
12. Saat build PPTX berhasil, transkrip disalin byte demi byte ke
    `<stem>.transcript.md` di direktori output. `--out` memindahkan salinan
    ini juga.
13. Copy checker memeriksa transkrip bila `targets.transcript` bernilai true
    (default). Tanpa `transcripts.md`, target tersebut tidak menghasilkan
    error.
14. Locator diagnostic transkrip adalah `sNN.transcript.id` atau
    `sNN.transcript.en`. Diagnostic copy tidak membawa nomor baris; error
    parser membawa path dan nomor baris.
15. Parser menolak heading duplikat, slide hilang, slide asing, bagian bahasa
    kosong, dan durasi tidak valid. Pesan parser menyebut slide ID dan line
    bila tersedia.

## Bentuk berkas

```markdown
# Transkrip Demo Deck

## s01. Pembuka

### Indonesia

Selamat pagi. Hari ini kita membahas tiga prioritas utama.

### English

Good morning. Today we discuss three main priorities.

**Perkiraan durasi:** 45 detik

## s02. Konteks

### Indonesia

Latar keputusan ini dimulai dari kebutuhan pengguna.
```

Urutan `s02` sebelum `s01` tetap sah karena mapping memakai ID. Semua slide
wajib muncul tepat satu kali.

## Model

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TranscriptProse:
    text: str
    line: int


@dataclass(frozen=True, slots=True)
class TranscriptSection:
    slide_id: str
    title: str
    indonesian: TranscriptProse
    english: TranscriptProse | None = None
    duration_seconds: int | None = None
    heading_line: int = 0
```

`TranscriptIR` menyimpan tuple section, mapping `by_slide_id`, dan source.
Tidak ada key YAML atau binding teks.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Cakupan tepat satu bagian per slide, duplikat, dan slide asing. | `tests/deck/test_transcript_parser_edges.py`, `tests/deck/test_copy_transcript.py` |
| Heading Indonesia wajib, English opsional, urutan bahasa. | `tests/deck/test_transcript_parser_edges.py` |
| Durasi positif dan format tepat. | `tests/deck/test_transcript_parser_edges.py` |
| Copy transkrip ke output dan `--out`. | `tests/deck/test_copy_transcript.py` |
| Diagnostic memakai locator slide/transcript. | `tests/deck/test_copy_transcript.py` |
