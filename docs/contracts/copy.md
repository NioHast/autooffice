# Kontrak Copy

Kontrak ini membekukan copy checker deterministik untuk deck dan transkrip.
Checker tidak memanggil LLM, jaringan, atau Office. Rule yang tidak dapat
diperiksa secara mekanis tetap menjadi checklist editorial di
[aturan menulis](../user/writing-rules.md#copy-checker-deck), bukan gate.

Status: aktif, schema `copy.yaml` versi 1.
Sumber: `src/autooffice/deck/copy/config.py`,
`src/autooffice/deck/copy/checker.py`, dan
`src/autooffice/deck/copy/diagnostics.py`.

## Daftar Isi

- [Tujuan](#tujuan)
- [Target dan urutan](#target-dan-urutan)
- [Rule aktif](#rule-aktif)
- [Rule yang tidak didukung](#rule-yang-tidak-didukung)
- [Diagnostic dan allow](#diagnostic-dan-allow)
- [Bentuk copy.yaml](#bentuk-copyyaml)
- [Invariant](#invariant)
- [Acceptance](#acceptance)

## Tujuan

Copy checker membaca `DeckIR`, transkrip opsional, dan `copy.yaml`. Output
berupa daftar `Diagnostic` dengan `rule`, `severity`, `slide_id`, `block_id`
opsional, dan pesan. Checker tidak mengubah IR dan tidak menulis berkas.

## Target dan urutan

- `targets.slides` default `true`: teks tampil pada slide dan block.
- `targets.notes` default `true`: speaker notes.
- `targets.transcript` default `true`: transkrip bila ada.
- Checker berjalan sebelum render. Error menghentikan build; warning dicetak
  dan build tetap jalan.
- `check` menjalankan checker yang sama dan keluar 1 bila ada error.
- Tidak ada flag untuk melewati checker. Pengecualian hanya `copy.yaml`.

Teks yang diperiksa pada slide: field teks, heading/text `point`/`step`,
`items` bullet, `value`/`label` metric, sel tabel, field kartu `title`,
`body`, `bullets`, `kicker`, `metric`, `metric_label`, dan `source`, serta
`title`, `unit`, `categories`, dan `legend` chart. `alt` gambar tidak
diperiksa oleh copy checker. Butir kartu memakai locator
`sXX.cards[i].bullets[j]` dan allow-key yang sama.

## Rule aktif

Hanya tiga rule yang benar-benar dijalankan:

- `banned_phrases` (default severity `error`): frasa literal dari daftar
  bawaan Indonesia/Inggris dan dari `rules.banned_phrases.extra`. Pencocokan
  tidak memakai regex. Apostrof tipografis dinormalisasi dan varian infleksi
  yang terdaftar eksplisit ikut diperiksa.
- `dash` (default `error`): menolak setiap em dash U+2014 atau en dash U+2013.
  Rule ini juga menangkap dash di judul, tabel, chart, notes, dan transkrip.
- `sentence_length` (default `warning`): kalimat lebih dari `max_words`
  (default 25) kata. Pemisahan kalimat memakai `.`, `!`, atau `?` yang diikuti
  whitespace; teks tanpa akhir kalimat dianggap satu kalimat.

`enabled: false` atau `severity: off` mematikan rule. `severity` boleh
`error`, `warning`, atau `off`. `max_words` hanya berlaku untuk
`sentence_length`; `extra` hanya berlaku untuk `banned_phrases`.

Bahasa deck diambil dari `meta.language`: nilai yang diawali `en` memakai rule
pack Inggris, selain itu Indonesia. Transkrip memilih bahasa per bagian
(`### Indonesia`/`### English`), bukan dari `meta.language`.

## Rule yang tidak didukung

Hanya tiga rule di atas yang didukung. Nama rule berikut tidak tersedia di
engine v2:

`title_case`, `negative_parallelism`, `contrast_pattern`, `forced_triad`,
`one_line_closer`, `paired_clause_label`.

Menulis salah satunya di `rules` atau `allow.rules` membuat pemuatan
`copy.yaml` gagal dengan error `DECK-COPY-UNSUPPORTED-RULE` sebelum build dimulai. Tidak ada
fallback yang mengabaikan rule tersebut. Aturan editorial di balik nama lama
tetap boleh dipakai sebagai checklist manusia, tetapi bukan gate mesin.

## Diagnostic dan allow

Diagnostic memakai locator stabil:

```text
s01.title [banned_phrases]: ...
s03.notes [sentence_length]: ...
s04.points.item2.text [dash]: ...
```

`block_id` `notes` dipakai untuk speaker notes; transkrip memakai locator
transkrip. `allow` menerima locator stabil `s03.notes` dan alias field baru
`s03.note` (beserta bentuk `.text` keduanya). `allow` dapat memakai:

- `slide_id` saja, misalnya `s03`;
- locator slide dan block, misalnya `s03.chart1`;
- locator field, misalnya `s03.title.text`;
- locator speaker notes, misalnya `s03.notes` atau `s03.note`;
- locator transkrip, misalnya `s03.transcript.id`.

`allow.rules` wajib daftar nama rule yang dikenal; bila tidak diisi, entri
berlaku untuk semua rule aktif. `allow.reason` wajib. `allow.key` tidak
dicocokkan dengan daftar key yang ada; ia hanya dibandingkan dengan locator
diagnostic saat checker berjalan. Entri yang tidak pernah cocok bukan error.

## Bentuk copy.yaml

```yaml
schema: 1

targets:
  slides: true
  notes: true
  transcript: true

rules:
  sentence_length:
    severity: warning
    max_words: 25
  dash:
    severity: error
  banned_phrases:
    severity: error
    extra:
      id:
        - "frasa yang dilarang"
      en:
        - "phrase to avoid"

allow:
  - key: "s03.chart1.alt"
    rules: [sentence_length]
    reason: "Label chart pendek"
```

Aturan schema:

- Top level hanya `schema`, `targets`, `rules`, dan `allow`.
- `schema` harus bilangan bulat 1.
- `targets` hanya `slides`, `notes`, dan `transcript`, semuanya boolean.
- Hanya `banned_phrases`, `dash`, dan `sentence_length` yang boleh muncul;
  nama rule lain ditolak dengan `DECK-COPY-UNSUPPORTED-RULE`.
- `extra` hanya berisi bahasa `id`/`en` dan daftar frasa literal; duplikat
  dinormalisasi.
- `allow` berupa daftar; setiap entri hanya `key`, `rules`, dan `reason`.
- Path `copy.yaml` harus berada di folder deck yang sama. Tanpa berkas,
  default dipakai.

## Invariant

- Checker deterministik dan tidak bergantung pada waktu, locale, atau jaringan.
- Teks yang tidak tampil tidak diperiksa; Markdown tidak diurai oleh checker.
- Hanya tiga rule aktif di atas yang dapat menghasilkan diagnostic. Nama rule
  lain ditolak saat memuat `copy.yaml`.
- Error menghentikan build sebelum render.
- Allow hanya menekan diagnostic yang cocok; bukan error schema atau
  kegagalan transkrip.
- Tidak ada flag bypass.
- DOCX tidak membaca `copy.yaml` dan tidak memakai copy checker deck.

## Acceptance

| Aturan | Bukti |
| --- | --- |
| Tiga rule aktif, severity default, dan `off`. | `tests/deck/test_copy_config_edges.py`, `tests/deck/test_copy_transcript.py` |
| Frasa terlarang, dash, dan panjang kalimat. | `tests/deck/test_copy_transcript.py` |
| Field kartu diperiksa dengan locator `sXX.cards[i].bullets[j]` dan allow-key per butir. | `tests/deck/test_copy_transcript.py` |
| `extra` per bahasa dan normalisasi. | `tests/deck/test_copy_config_edges.py` |
| `allow` dengan locator dan reason. | `tests/deck/test_copy_transcript.py` |
| Rule tidak didukung ditolak saat load. | `tests/deck/test_copy_config_edges.py` |
| Error menghentikan build, warning tetap jalan. | `tests/deck/test_build.py`, `tests/deck/test_build_edges.py` |
