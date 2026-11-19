# Engine DOCX

Halaman ini menjelaskan jaminan output engine baru
`autooffice.docx.engine.pipeline`: urutan commit DOCX/manifest dan penanganan
path aset sitasi. Urutan stage ada di [pipeline/stages.md](pipeline/stages.md);
kontrak publik ada di [../contracts/docx.md](../contracts/docx.md).

## Urutan commit output

DOCX dan `build.json` diperlakukan sebagai satu pasangan output:

1. Package menyimpan DOCX ke berkas sementara di direktori output.
2. Manifest dihitung dari byte DOCX sementara, tetapi mencatat path final.
3. Manifest ditulis ke berkas sementara, dibaca ulang, lalu divalidasi
   terhadap hash DOCX sementara.
4. Manifest di-commit dengan `os.replace` lebih dulu, baru DOCX.
5. Kegagalan manifest menghapus DOCX sementara dan tidak menyentuh output
   lama.
6. Kegagalan commit DOCX memulihkan manifest lama byte-identik atau menghapus
   manifest baru. DOCX lama tidak disentuh.

Jaminan lengkap dan jendela crash ada di
[Urutan commit dan jaminan output](pipeline/overview.md#urutan-commit-dan-jaminan-output).

## Path aset sitasi dan custom properties

Pandoc menulis nilai metadata `csl` ke `docProps/custom.xml`; properti
`bibliography` di sana tercatat kosong, hanya `csl` yang membawa nama. Pipeline
tetap meresolusi `csl` dan `bibliography` untuk memeriksa keberadaannya, lalu
menyalin aset lokal ke workspace dengan nama tetap `citation.csl` dan
`references.bib`. Workspace berada di urutan depan `--resource-path`; direktori
asal aset tidak ditambahkan ke resource path. URL `http`/`https` tidak
disalin dan dikirim apa adanya. Dengan nama yang dikendalikan pipeline,
`custom.xml` tidak memuat lokasi checkout dan package pass tidak menulis ulang
part itu.

Sebagai jaring pengaman, `verify_package` memeriksa `docProps/custom.xml` dan
`docProps/core.xml`. Nilai yang tampak seperti path absolut (`C:\...`,
`\\host\...`, `/home/...`) menggagalkan build dengan kode
`PACKAGE-ABSOLUTE-PATH` beserta nama properti dan nilainya. Verifikasi ini
tidak memperbaiki nilai secara diam-diam.

## Error engine

`PipelineError` adalah turunan `DocxNextError`, bukan `AutoOfficeError`.
Pemanggil API engine harus menangkap `DocxNextError`, termasuk `PipelineError`,
`ConfigError`, dan `FilterError`; menangkap `AutoOfficeError` saja tidak cukup.
Kegagalan `PackageError` seperti `PackageVerifyError` dan `PackageSaveError`
dibungkus menjadi `PipelineError` dengan kode aslinya di batas pipeline, dan
kegagalan aset sitasi memakai `PIPELINE-ASSET`.

## Halaman terkait

- [pipeline/overview.md](pipeline/overview.md) untuk urutan commit dan
  jaminan output.
- [docx/package.md](docx/package.md) untuk model package dan save.
- [pipeline/artifacts.md](pipeline/artifacts.md) untuk workspace build.
