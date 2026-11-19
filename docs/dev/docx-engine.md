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

Pandoc menulis nilai metadata seperti `csl` dan `bibliography` ke
`docProps/custom.xml`. Pipeline tetap meresolusi aset untuk memeriksa
keberadaannya, tetapi yang dikirim ke Pandoc adalah nama berkas
(`citation.csl`, `references.bib`); direktori induk keduanya ditambahkan di
urutan depan `--resource-path`. CSL berupa URL `http`/`https` dikirim apa
adanya. Dengan path relatif sejak awal, `custom.xml` tidak memuat lokasi
checkout dan package pass tidak menulis ulang part itu.

Sebagai jaring pengaman, `verify_package` memeriksa `docProps/custom.xml` dan
`docProps/core.xml`. Nilai yang tampak seperti path absolut (`C:\...`,
`\\host\...`, `/home/...`) menggagalkan build dengan kode
`PACKAGE-ABSOLUTE-PATH` beserta nama properti dan nilainya. Verifikasi ini
tidak memperbaiki nilai secara diam-diam.

## Halaman terkait

- [pipeline/overview.md](pipeline/overview.md) untuk urutan commit dan
  jaminan output.
- [docx/package.md](docx/package.md) untuk model package dan save.
- [pipeline/artifacts.md](pipeline/artifacts.md) untuk workspace build.
