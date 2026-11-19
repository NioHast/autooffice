# Engine DOCX

Halaman ini menjelaskan jaminan output engine baru
`autooffice.docx.engine.pipeline`: urutan commit DOCX/manifest dan sanitasi
custom properties. Urutan stage ada di [pipeline/stages.md](pipeline/stages.md);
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

## Sanitasi custom properties

Pandoc menulis nilai metadata seperti `csl` dan `bibliography` ke
`docProps/custom.xml` apa adanya. Pipeline mengirim path absolut agar Pandoc
menemukan aset format, sehingga tanpa sanitasi byte DOCX memuat lokasi
checkout dan hash berbeda antar-worktree.

`DocumentPackage.save` memanggil `sanitize_custom_properties` sebelum
verifikasi dan serialisasi. Aturannya:

- nilai properti yang seluruhnya berupa path absolut diganti basename, misalnya
  `csl` menjadi `citation.csl` dan `bibliography` menjadi `references.bib`;
- properti yang tidak menyisakan basename dihapus;
- nama, urutan, `pid`, `fmtid`, tipe nilai, dan properti non-path tidak diubah.

Pengecualian yang sengaja tidak diubah: UNC/protocol-relative
(`//host/share`), URI (`file:///...`), dan path drive-relative (`C:foo`).
Nilai di dalam `vt:vector` juga tidak disentuh.

Dengan begitu dua checkout di path berbeda menghasilkan DOCX identik untuk
input yang sama. Nilai properti itu hanya metadata; pipeline tidak membacanya
kembali untuk menemukan aset.

Test yang menjaga perilaku ini ada di
[../../tests/docx/test_package_custom.py](../../tests/docx/test_package_custom.py).

## Halaman terkait

- [pipeline/overview.md](pipeline/overview.md) untuk urutan commit dan
  jaminan output.
- [docx/package.md](docx/package.md) untuk model package dan save.
- [pipeline/artifacts.md](pipeline/artifacts.md) untuk workspace build.
