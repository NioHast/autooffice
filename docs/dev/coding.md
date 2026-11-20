# Gaya Kode

Halaman ini adalah acuan menulis kode Python untuk `autooffice`. Isinya
menjelaskan aturan yang tidak dapat dibaca langsung dari konfigurasi, alasan
batas yang dipilih, dan pola yang dilarang. Gaya penulisan dokumen Markdown
diatur di [contributing.md](contributing.md). Perilaku test dan pemilihan kasus
test diatur di [testing.md](testing.md).

## Daftar Isi

- [Sumber kebenaran konfigurasi](#sumber-kebenaran-konfigurasi)
- [Prinsip umum](#prinsip-umum)
- [Nama](#nama)
- [Format](#format)
- [Docstring](#docstring)
- [Tipe dan mypy](#tipe-dan-mypy)
- [Import dan batas modul](#import-dan-batas-modul)
- [Error](#error)
- [Kompleksitas](#kompleksitas)
- [XML](#xml)
- [Pengecualian dan noqa](#pengecualian-dan-noqa)
- [Python 3.15](#python-315)
  - [Anotasi future import](#anotasi-future-import)
  - [Alias typing yang digantikan](#alias-typing-yang-digantikan)
  - [API stdlib yang deprecated](#api-stdlib-yang-deprecated)
  - [Fitur yang dipakai repo](#fitur-yang-dipakai-repo)
  - [Checker gaya Python](#checker-gaya-python)
- [Verifikasi sebelum commit](#verifikasi-sebelum-commit)
- [Rujukan](#rujukan)

## Sumber kebenaran konfigurasi

`pyproject.toml` adalah sumber kebenaran untuk semua aturan yang dapat
dijalankan mesin. Ruff memakai `line-length = 100`, `target-version = "py315"`,
`extend-exclude = ["docs"]`, kelompok `E`, `F`, `W`, `I`, `UP`, `B`, `SIM`,
`RUF`, `BLE`, `D`, dan subaturan `PT` terpilih, serta `ignore` untuk `D101`,
`D102`, `D103`, `D105`, `D107`, `D202`, dan `D401`. Mypy memakai
`python_version = "3.15"`, `files = ["src/autooffice"]`, override `strict`
untuk `autooffice.*`, dan `ignore_missing_imports` untuk stub pihak ketiga.
Import-linter memuat kontrak modul yang dijelaskan di bagian
[Import dan batas modul](#import-dan-batas-modul). Jangan menyalin nilai atau
tabel dari berkas itu ke halaman ini; baca `pyproject.toml` sebelum mengubah
aturan. Ruff memeriksa `src`, `tests`, dan `tools`; `docs` dikecualikan karena
code fence dokumentasi berisi snippet ilustratif yang tidak selalu mengikuti
format kode. Mypy hanya memeriksa `src/autooffice`.

## Prinsip umum

- Target bahasa adalah Python 3.15. Anotasi memakai sintaks modern dan tidak
  memerlukan `from __future__ import annotations` karena PEP 649 sudah menjadi
  perilaku default. Detailnya ada di [Anotasi future import](#anotasi-future-import).
- Satu modul memiliki satu alasan perubahan. Jangan menambah abstraksi untuk
  kebutuhan yang belum ada.
- Komentar dan docstring menjelaskan perilaku sekarang dan alasan teknis yang
  masih berlaku. Jangan menulis komentar historis, nama fase, nomor tiket,
  penanda TODO, workaround, monkey patch, atau kode mati.
- Perubahan gaya harus terpisah dari perubahan perilaku. Jangan mencampur
  reformat seluruh berkas dengan perbaikan logika di satu commit.
- Ruff dan mypy dipasang dari `[project.optional-dependencies].dev` dengan pin
  eksak. Jalankan lewat `uv run --extra dev`; jangan bergantung pada tool
  global.
- Bila halaman ini dan konfigurasi berbeda, `pyproject.toml` menang dan
  halaman ini harus diperbaiki.

## Nama

- Identifier untuk variabel, fungsi, kelas, parameter, field, dan nama test
  ditulis dalam bahasa Inggris. Komentar, docstring, output CLI, dan prosa
  fixture boleh memakai bahasa Indonesia.
- Modul, fungsi, variabel, dan parameter memakai `snake_case`. Kelas memakai
  `PascalCase`. Konstanta tingkat modul memakai `UPPER_SNAKE_CASE`. Awalan
  garis bawah dipakai untuk helper privat modul atau kelas.
- Nama test menyatakan perilaku yang diharapkan, bukan nama fungsi internal.
  Contoh: `test_caption_prefix_is_rejected`, bukan `test_filter_captions_2`.
- `tools/quality/check_identifiers.py` menolak token Indonesia pada definisi
  dan referensi identifier. Pengecualian per baris memakai komentar
  `# identifier-ok` dengan alasan yang dapat diperiksa ulang.

## Format

Ruff formatter adalah satu-satunya penentu format. Jangan merapikan spasi,
indentasi, atau pemenggalan baris secara manual bila formatter dapat
melakukannya.

- Indentasi empat spasi, tanpa tab. String memakai tanda kutip ganda kecuali
  kutip tunggal lebih jelas karena isi string memuat kutip ganda.
- Baris yang melewati 100 kolom dipenggal oleh formatter. Jangan menambah
  `# fmt: off` kecuali ada alasan struktural yang sempit, misalnya tabel data
  yang keterbacaannya rusak bila dipenggal.
- Dua baris kosong memisahkan definisi top-level. Satu baris kosong memisahkan
  method di dalam class. Formatter menangani keduanya.
- Trailing comma dipertahankan pada koleksi multi-baris agar diff tetap kecil.
  Akhir berkas selalu memakai satu newline.
- `docs/` dikecualikan dari Ruff. File docs yang disebut eksplisit tetap
  diperiksa, tetapi itu bukan gate utama.

## Docstring

Docstring ditulis dalam bahasa Indonesia yang jelas, ringkas, dan berfungsi
sebagai kontrak. Docstring menjelaskan input, output, invariant, efek samping,
dan error utama; docstring bukan narasi riwayat perubahan.

- Ringkasan satu baris diakhiri titik (`D400` dan `D415`).
- Jika docstring lebih dari satu baris, sisipkan satu baris kosong setelah
  ringkasan (`D205`).
- Ringkasan multi-baris dimulai pada baris pertama setelah `"""` (`D212`).
  Jangan menaruh ringkasan pada baris kedua (`D213`).
- Docstring class langsung menempel pada `class` tanpa baris kosong (`D211`).
  Jangan menambah baris kosong sebelum docstring class (`D203`).
- Ruff mencetak peringatan konflik `D203` dengan `D211` dan `D213` dengan
  `D212` setiap kali dijalankan. Peringatan itu normal, bukan kegagalan, dan
  `D203` serta `D213` tidak ditulis di `ignore` karena Ruff sudah memilih
  aturannya.
- Gunakan tanda kutip tiga ganda (`D300`). Tanda kutip penutup docstring
  multi-baris berada pada baris terpisah (`D209`).
- Jangan mengulang nama fungsi pada baris pertama (`D402`) dan jangan memulai
  dengan kata "This" (`D404`).
- Modul kunci wajib punya module docstring: `src/autooffice/docx/engine/pipeline.py`,
  `src/autooffice/docx/config/schema.py`, `src/autooffice/docx/errors.py`, dan
  `src/autooffice/docx/document.py`.
- Fungsi lebih dari 40 baris wajib punya docstring yang menjelaskan input,
  output, invariant, dan error utama. Fungsi yang melewati batas kompleksitas
  dipecah, bukan hanya diberi docstring.
- Docstring publik tidak wajib untuk setiap class, method, dan fungsi kecil.
  `D101`, `D102`, `D103`, `D105`, dan `D107` diabaikan agar penambahan
  docstring mengikuti nilai dan risiko modul, bukan jumlah simbol.
- `D401` diabaikan karena imperative mood Inggris tidak berlaku untuk docstring
  berbahasa Indonesia. `D202` diabaikan karena baris kosong setelah docstring
  tidak dipakai secara konsisten.
- Jika memakai section docstring, ikuti aturan `D405` sampai `D416` (nama
  section, garis bawah, dan jarak). Section tidak diwajibkan untuk semua
  fungsi.

Contoh gaya yang benar:

```python
def render_toc(package: DocxPackage, *, keep_existing: bool) -> TocReport:
    """Sisipkan field TOC ke package dan kembalikan ringkasan hasilnya.

    ``keep_existing`` mempertahankan TOC lama bila bernilai benar. Fungsi
    mengubah part dokumen dan mengembalikan jumlah entri yang diperbarui.
    Jika part dokumen tidak dapat ditulis, fungsi melempar ``PackageError``.
    """
```

## Tipe dan mypy

Mypy memeriksa `src/autooffice`. Konfigurasi berasal dari `[tool.mypy]` di
`pyproject.toml`; halaman ini hanya mencatat aturan yang memerlukan keputusan
manusia.

- Gunakan tipe bawaan: `list[str]`, `dict[str, int]`, `tuple[int, ...]`.
- Gunakan `X | None`, bukan `Optional[X]`. Gunakan `X | Y`, bukan
  `Union[X, Y]`.
- Anotasi parameter dan return untuk fungsi publik, method publik, dan fungsi
  yang dipanggil lintas modul.
- Hindari `Any`. Bila tipe pihak ketiga tidak diketahui, isolasi di satu
  adapter dan beri komentar singkat tentang batasnya.
- Gunakan `Protocol` atau `dataclass` bila bentuk data perlu bernama. Jangan
  memakai `dict[str, Any]` sebagai pengganti model.
- `# type: ignore` wajib sempit, menyebut kode kesalahan, dan menyebut alasan:
  `# type: ignore[attr-defined]  # package adapter belum punya stub`.
  `warn_unused_ignores` menandai ignore yang sudah tidak diperlukan.
- `cast` hanya dipakai setelah ada pemeriksaan runtime yang membenarkan tipe
  hasil cast. `warn_redundant_casts` menandai cast yang tidak perlu.
- Parameter opsional tidak boleh memiliki default `None` tanpa anotasi
  `X | None`; `no_implicit_optional` menegakkan aturan ini.
- Override `autooffice.*` memakai `strict = true`. Modul baru di
  `src/autooffice` wajib lolos strict sejak dibuat; jangan menambah
  `ignore_errors` per modul. Strict total belum menjadi gate dan tidak boleh
  diturunkan dengan `ignore_errors` global.

## Import dan batas modul

Ruff dengan aturan `I` mengurutkan dan mengelompokkan import: standard library,
pihak ketiga, lalu paket internal `autooffice`. Setiap kelompok dipisahkan satu
baris kosong.

- Satu nama per baris untuk import langsung. Jangan memakai `import *`;
  `src/autooffice/docx/package/__init__.py` mengekspor nama secara eksplisit.
- Import internal di dalam paket memakai bentuk relatif yang sudah dipakai
  modul sekitarnya, misalnya `from ..errors import DocxNextError`.
- Import pihak ketiga tidak boleh bergantung pada urutan efek samping.
- Import yang hanya dipakai untuk anotasi tetap import biasa bila tidak
  menimbulkan siklus. Bila ada siklus nyata, gunakan `TYPE_CHECKING` secara
  sempit dan jangan memindahkan seluruh import ke blok itu.
- Jangan menambah alias import untuk nama yang sudah jelas. Alias hanya dipakai
  bila nama bentrok atau modul diimpor dengan makna berbeda.
- Import mati dihapus, bukan diberi `# noqa: F401`.
- Import setelah kode hanya boleh untuk alasan struktural yang sempit:
  menghindari siklus inisialisasi, menambah `sys.path` sebelum import tool,
  atau memasang marker modul. Setiap baris memakai `# noqa: E402` dan blok
  diberi alasan tepat di atasnya. Pola yang sudah ada ada di
  `src/autooffice/docx/package/__init__.py`.

Kontrak import-linter menjaga arah dependensi antarpaket. `autooffice.design`
dan `autooffice.common` tidak boleh mengimpor domain deck, DOCX, Google, atau
CLI. `autooffice.deck.model`, `layout`, `charts`, `copy`, dan `transcript`
tidak boleh mengimpor renderer, Google, DOCX, atau CLI. `autooffice.google`
tidak boleh mengimpor renderer PPTX, DOCX, atau CLI. `autooffice.docx` tidak
boleh mengimpor deck, Google, atau CLI. Domain tidak boleh mengimpor CLI.
Pengecualian sempit ada untuk harness kontrak `autooffice.docx.contracts.cli`
yang sengaja memanggil permukaan CLI. Daftar kontrak lengkap ada di
`[tool.importlinter]`; jalankan `uv run lint-imports` setelah mengubah import
antarpaket.

## Error

- Semua error domain mewarisi `DocxNextError`. Error yang lebih spesifik
  memakai subclass yang sudah ada, misalnya `ConfigError`, `PackageError`,
  `FilterError`, atau `ValidationError`.
- Jangan menelan error menjadi warning kecuali kontrak filter atau package
  menyatakan bahwa kegagalan tersebut memang dapat dipulihkan.
- Jangan memakai `except Exception: pass` atau `except:` tanpa re-raise.
  Ruff `BLE` menandai blind except. Bila pemulihan luas memang diperlukan,
  tangkap tipe yang relevan, catat konteks, lalu re-raise atau ubah menjadi
  error domain.
- `BLE001` hanya dikecualikan pada boundary opsional dengan alasan tertulis.
  Contoh saat ini: `src/autooffice/docx/filter/__main__.py` untuk membungkus
  kegagalan tak terduga menjadi `FILTER-OUTPUT` dan
  `src/autooffice/docx/contracts/__init__.py` untuk menjalankan kasus kontrak.
- Pertahankan rantai error dengan `raise NewError(...) from exc` agar penyebab
  asli tidak hilang.
- Pesan error untuk pengguna ditulis dalam bahasa Indonesia, menyebut path,
  key, atau bagian pipeline yang bermasalah, dan memberi tindakan yang dapat
  dilakukan.
- Traceback hanya untuk pengembang. Jangan mencetak stack trace langsung ke
  output pengguna.

Contoh penanganan error yang benar:

```python
# Benar: tangkap tipe yang relevan dan pertahankan rantai error.
try:
    relationships = package.relationships(DOCUMENT_PART)
except OSError as exc:
    raise PackageError("relationships tidak dapat dibaca") from exc

# Dikecualikan: boundary opsional, alasan wajib pada baris yang sama.
try:
    relationships = package.relationships(DOCUMENT_PART)
except Exception:  # noqa: BLE001 - package tanpa rels adalah boundary opsional
    relationships = {}
```

`SIM118` hanya berlaku untuk objek yang benar-benar `Mapping`. Mapping memakai
pemeriksaan kunci langsung, misalnya `if "docx" in artifacts:`. Bila objek
adalah adapter non-Mapping, tulis `# noqa: SIM118` dengan alasan.

## Kompleksitas

`tools/quality/check_complexity.py` mengukur fungsi dan method `src/autooffice`.
Ambangnya dipilih agar fungsi tetap dapat ditinjau, diuji per perilaku, dan
tidak menumpuk jalur error.

| Metrik | Ambang | Plafon keras | Alasan |
| --- | ---: | ---: | --- |
| `statements` | 50 | 80 | Fungsi dengan lebih dari 50 statement biasanya punya beberapa tanggung jawab. Plafon 80 menandai fungsi yang wajib dipecah, bukan diberi pengecualian. |
| `effective_lines` | 80 | - | Batas ini menjaga satu fungsi dapat dibaca dalam satu kali tinjauan tanpa kehilangan invariant. |
| `branches` | 10 | 12 | Setiap cabang menambah kombinasi perilaku yang harus diuji. Di atas 10 cabang, jalur error biasanya tidak teruji semuanya. |
| `depth` | 4 | - | Blok bersarang menyembunyikan invariant dan menyulitkan early return. |
| `params` | 5 | - | Parameter yang terlalu banyak biasanya menandakan data yang seharusnya menjadi satu objek bernama. |

Angka `statements`, `effective_lines`, `branches`, `depth`, dan `params` dihitung
per fungsi, bukan per modul. `elif` tidak menambah kedalaman. Fungsi yang
melewati ambang dipecah menjadi fungsi dengan satu alasan perubahan; jangan
menurunkan ambang atau menghapus pemeriksaan.

## XML

- Namespace dan nama elemen OOXML diambil dari konstanta di
  `src/autooffice/docx/package/docx.py`. Jangan menulis prefix namespace sebagai
  string lepas di filter atau modul domain.
- Parsing dan serialisasi memakai helper di `package/docx.py`, misalnya
  `parse_xml` dan `serialize_xml`.
- Jangan memakai regex atau penggantian string pada XML yang sudah diserialkan
  bila operasi pohon XML dapat dilakukan. Regex pada XML rapuh terhadap
  namespace, atribut, dan urutan child.
- Urutan child yang sudah ditetapkan, seperti `STYLE_ORDER`, wajib
  dipertahankan. Jangan mengandalkan urutan dict atau urutan atribut.
- Jangan menambah komentar XML, pretty-print, atau deklarasi baru kecuali
  package memang mengubah part tersebut. Perubahan format XML dapat mengubah
  hash golden.
- Jangan mengaktifkan entity resolution, DTD, atau akses jaringan saat parsing.
  XML dari pengguna diperlakukan sebagai data tidak tepercaya.
- Perubahan pada helper XML harus disertai test yang membandingkan hasil c14n
  atau memeriksa elemen target secara eksplisit.

## Pengecualian dan noqa

Pengecualian hanya dipakai bila aturan lint salah mendeteksi kode yang sah
secara domain atau bila ada boundary opsional yang tidak dapat dipersempit.
Perbaiki kode lebih dulu; `# noqa` adalah pilihan terakhir.

- Wajib menyebut kode aturan dan alasan pada baris yang sama. Formatnya
  `# noqa: KODE - alasan`.
- Beberapa kode dipisahkan koma, misalnya
  `# noqa: E402, F403 - import re-export setelah definisi error`.
- Jangan memakai `# noqa` tanpa kode, `# ruff: noqa` untuk seluruh berkas, atau
  `# noqa` untuk menutupi import mati dan kode mati.
- Jangan memakai `# noqa: E501` untuk panjang baris. Jalankan formatter atau
  pindahkan ekspresi ke variabel yang lebih jelas.
- Bila satu blok import berurutan memerlukan kode yang sama, alasan blok boleh
  ditulis sekali pada komentar tepat di atas blok. Setiap baris tetap menyebut
  kodenya. Pola blok ini tidak dipakai saat ini.
- `# type: ignore` mengikuti aturan tersendiri: kode sempit dan alasan singkat,
  misalnya `# type: ignore[attr-defined]  # package adapter belum punya stub`.
  Jangan memakai `# type: ignore` tanpa kode.
- `# fmt: off` dan `# fmt: on` hanya untuk alasan struktural yang sempit, bukan
  untuk menghindari format yang tidak disukai.
- `pyproject.toml` tidak memuat `per-file-ignores`; semua pengecualian saat ini
  ditulis inline pada baris kode. Jangan menambah `per-file-ignores`.

## Python 3.15

Target proyek adalah Python 3.15 tanpa jalur kompatibilitas ke versi lama.
Kode baru wajib memakai sintaks yang tersedia di 3.15 dan tidak boleh menulis
shim untuk 3.14 atau lebih lama. Checker `tools/quality/check_python.py`
memeriksa `src/autooffice/**/*.py` dan `tests/**/*.py`. Pengecualian hanya boleh
lewat komentar `# python-style: allow <rule>` pada baris yang sama, dengan
alasan tertulis. Pengecualian bukan cara untuk menunda migrasi kode baru.

### Anotasi future import

Jangan menulis `from __future__ import annotations` di `src/autooffice` atau
`tests`. Python 3.14 mengimplementasikan PEP 649 dan PEP 749 sehingga anotasi
dievaluasi secara lazy secara default. Future import itu mendeprekasi perilaku
tersebut dan mengubah modul kembali ke semantik string annotation PEP 563.

- Dua semantik anotasi dalam satu codebase menyulitkan pemeriksaan tipe dan
  membuat `__annotations__` tidak konsisten.
- Forward reference tetap didukung tanpa tanda kutip. Contoh berikut valid tanpa
  future import karena anotasi baru dievaluasi saat diakses:

  ```python
  class Node:
      parent: Node | None = None
  ```

- Anotasi string dapat menyembunyikan nama yang salah sampai
  `typing.get_type_hints` dipanggil. Anotasi lazy tetap menunda evaluasi, tetapi
  tidak memaksa setiap anotasi menjadi string.
- Future import adalah kandidat penghapusan di masa depan. Menghapusnya sekarang
  menghindari migrasi tambahan.

Tidak ada baris pengganti. Hapus future import dan biarkan anotasi menjadi lazy
secara default.

- Untuk membaca anotasi saat runtime, gunakan `typing.get_type_hints` atau
  `annotationlib`. Jangan mem-parse `__annotations__` sebagai string.
- Untuk serialisasi skema atau validasi, tentukan apakah data yang dibutuhkan
  adalah tipe hasil resolusi, bukan representasi string. Jika ya, gunakan
  helper resolusi resmi, bukan `eval`.
- Jika sebuah modul sengaja membutuhkan string annotation untuk kompatibilitas
  eksternal, pertahankan future import dengan komentar allow dan alasan yang
  spesifik. Kode internal tidak membutuhkannya.
- Future import sudah dibersihkan dari seluruh `src/autooffice` dan `tests`;
  jangan menambahkannya kembali. Hapus per area yang koheren dan jalankan test
  area tersebut. Periksa kode yang menginspeksi `__annotations__`,
  `inspect.signature`, atau `typing.get_type_hints`. Temuan
  `future-annotations` harus turun, bukan berpindah ke aturan lain.

### Alias typing yang digantikan

Alias di kolom kiri tidak boleh diimpor dari `typing`. Gunakan pengganti di
kolom kanan. Sebagian besar pengganti sudah tersedia sejak Python 3.9 sampai
3.12, sehingga tidak ada alasan mempertahankan alias lama pada target 3.15.

| Alias lama | Pengganti |
| --- | --- |
| `typing.List`, `typing.Dict`, `typing.Tuple`, `typing.Set`, `typing.FrozenSet`, `typing.Type` | `list`, `dict`, `tuple`, `set`, `frozenset`, `type` |
| `typing.Optional[X]` | `X \| None` |
| `typing.Union[X, Y]` | `X \| Y` |
| `typing.Callable`, `typing.Iterable`, `typing.Iterator`, `typing.Mapping`, `typing.MutableMapping`, `typing.Sequence`, `typing.Hashable`, `typing.Sized` | nama yang sama dari `collections.abc` |
| `typing.Text` | `str` |
| `typing.NoReturn` | `typing.Never` |
| `typing.ByteString` | `bytes \| bytearray \| memoryview` atau `collections.abc.Buffer` |
| `typing.AnyStr` | parameter tipe dengan constraint PEP 695 |
| `typing.TypeAlias` | `type` statement |
| `typing.TypeGuard` | `typing.TypeIs` bila narrowing dua arah dibutuhkan |

Catatan:

- Proyek sudah memakai `collections.abc.Callable`, `Iterable`, `Mapping`, dan
  `Sequence` secara langsung. Itu bukan pelanggaran; yang dilarang adalah
  impor nama yang sama dari `typing`.
- `Never`, `Required`, `NotRequired`, `Unpack`, `TypeIs`, `ReadOnly`, `IO`,
  `BinaryIO`, `Any`, `cast`, `Literal`, `Protocol`, `TypedDict`, `NamedTuple`,
  `ClassVar`, `TYPE_CHECKING`, dan `override` tetap diizinkan dari `typing`.
- `TypeGuard` masih valid, tetapi `TypeIs` lebih tepat untuk predikat yang
  mempersempit kedua cabang. Migrasikan hanya bila semantiknya cocok.
- `from typing import *` tidak dipakai di proyek. Jangan menambahkannya.
- Satu `TypedDict` fungsional dipertahankan karena `from` adalah keyword Python
  dan tidak dapat ditulis sebagai nama field pada class syntax:
  `CoverData` di `src/autooffice/design/tokens.py`. Jangan mengonversinya
  secara mekanis.

### API stdlib yang deprecated

| API lama | Pengganti | Alasan |
| --- | --- | --- |
| `datetime.utcnow()` | `datetime.now(UTC)` | Mengembalikan naive datetime; pengganti membuat timezone eksplisit dan menghindari bug perbandingan. |
| `datetime.utcfromtimestamp()` | `datetime.fromtimestamp(ts, UTC)` | Sama dengan `utcnow`: hasil naif dan rawan salah zona waktu. |
| `asyncio.get_event_loop()` | `asyncio.run` atau `asyncio.Runner` | Sistem policy asyncio deprecated di 3.14; jangan memasang policy global baru. |
| `asyncio.get_event_loop_policy()` | `asyncio.run` atau `asyncio.Runner` | Sama dengan `get_event_loop`. |
| `codecs.open()` | `open()` bawaan | `codecs.open` deprecated; `open` sudah menangani encoding teks. |
| `re.match()` | `re.prefixmatch()` | Soft-deprecated di 3.15. Periksa per panggilan karena `.match(` pada objek pattern bukan `re.match`. |
| `pkg_resources` | `importlib.resources` | API pihak ketiga yang deprecated. |

Catatan:

- Panggilan `.match(` yang tersisa di repo umumnya memakai objek pattern hasil
  kompilasi, bukan fungsi modul `re.match`. Periksa konteks sebelum mengganti
  ke `re.prefixmatch` atau `fullmatch`.
- Tidak ada penggunaan `datetime.utcnow`, `asyncio.get_event_loop`,
  `pkg_resources`, atau `codecs.open` di repo saat ini. Jangan menambahkannya.

### Fitur yang dipakai repo

Fitur berikut sudah dipakai dan menjadi gaya default:

- Anotasi lazy PEP 649/749. Tidak ada future import dan forward reference
  ditulis tanpa tanda kutip.
- Sintaks parameter tipe PEP 695 untuk alias dan generic baru. Alias memakai
  `type Nama = ...`, misalnya `type ZipSource = str | os.PathLike[str] | BinaryIO`
  di `src/autooffice/common/zip.py`. Jangan memakai `TypeVar` atau `Generic`
  eksplisit untuk kode baru.
- Builtin generik dan `X | None` untuk semua anotasi baru.
- PEP 758 mengizinkan `except` tanpa tanda kurung untuk beberapa tipe
  exception. Repo memakai bentuk ini:

  ```python
  try:
      value = parse()
  except OSError, ValueError:
      value = None
  ```

  Tanda kurung tetap wajib bila exception ditangkap dengan `as`, misalnya
  `except (OSError, ValueError) as exc:`.

Fitur Python 3.13 sampai 3.15 lain hanya dipakai bila kebutuhannya nyata:
`@override` untuk method yang mengganti method induk, `typing.TypeIs` untuk
predikat dua arah, `typing.ReadOnly` untuk key `TypedDict` yang tidak boleh
diubah, `warnings.deprecated` untuk API yang akan dihapus, `Path.walk` untuk
traversal direktori, dan `itertools.batched` untuk pemrosesan batch.
`frozendict`, `sentinel`, explicit lazy imports, unpacking in comprehensions,
dan `TypedDict` extra items belum dipakai repo; jangan menambah abstraksi hanya
karena fitur tersedia.

### Checker gaya Python

`tools/quality/check_python.py` adalah checker AST dan tokenize yang read-only.
Ia tidak mengimpor kode yang diperiksa, tidak mengakses jaringan, dan tidak
menulis berkas. Aturan yang ditolak:

| Rule | Menolak | Pengganti |
| --- | --- | --- |
| `future-annotations` | `from __future__ import annotations` | Hapus baris; anotasi lazy default. |
| `legacy-typing` | Alias typing lama | Builtin generik, `X \| None`, atau `collections.abc`. |
| `datetime-utcnow` | `datetime.utcnow` dan `utcfromtimestamp` | `datetime.now(UTC)` dan `datetime.fromtimestamp(ts, UTC)`. |
| `asyncio-loop` | `get_event_loop` dan `get_event_loop_policy` | `asyncio.run` atau `asyncio.Runner`. |
| `pkg-resources` | Import atau penggunaan `pkg_resources` | `importlib.resources`. |
| `codecs-open` | `codecs.open` | `open()` bawaan. |

Perintah pemeriksaan:

```bash
uv run python tools/quality/check_python.py
uv run python tools/quality/check_python.py --list
uv run python tools/quality/check_python.py --format json src/autooffice tests
```

Kode keluar 0 bila bersih, 1 bila ada temuan, dan 2 bila path tidak ditemukan.
`--list` mencetak nama aturan yang dapat dipakai di komentar allow.

Pengecualian ditulis pada baris yang sama dengan temuan:

```python
nilai = modul.utcnow()  # python-style: allow datetime-utcnow - data lama tanpa timezone
```

Komentar pada baris sebelumnya tidak berlaku. Allow comment untuk aturan lain
juga tidak berlaku. Pengecualian harus menyebut alasan yang dapat diperiksa
ulang, bukan sekadar menonaktifkan checker. Langkah gate `python-style`
bersifat blocking: temuan checker menghentikan gate pada pelanggaran pertama.

## Verifikasi sebelum commit

`uv run python tools/quality/gate.py` adalah pemeriksaan utama. Untuk loop
lokal yang lebih cepat, jalankan perintah berikut dari akar repo:

```bash
uv run --extra dev ruff format .
uv run --extra dev ruff format --check .
uv run --extra dev ruff check .
uv run --extra dev mypy
uv run --extra dev pytest
uv run python tools/quality/check_docs.py
git diff --check
```

Ekspektasi:

- `ruff format --check .` dan `ruff check .` exit 0. Dua warning konflik
  `D203`/`D211` dan `D212`/`D213` adalah normal.
- `mypy` exit 0 dengan `Success: no issues found in ... source files`.
- `pytest` melaporkan seluruh tes lulus. Skip yang sudah ada tidak boleh
  bertambah; jangan mengganti kegagalan dengan skip.
- `check_docs.py` melaporkan `Broken: 0` dan jumlah entri registry yang valid.
- `git diff --check` tidak melaporkan whitespace error, dan `git status
  --short` hanya menampilkan file yang memang diubah.

## Rujukan

Label yang dipakai halaman ini terdaftar di
[registry referensi](references.md#registry): Python 3.15 language reference,
Python 3.15 typing, PEP 649, Ruff configuration, Ruff rules, Ruff formatter,
mypy configuration, mypy error codes, pytest documentation, dan uv documentation.
