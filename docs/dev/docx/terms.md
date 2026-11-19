# Istilah Asing

Istilah asing dimiringkan dari glosarium, bukan dari penanda di naskah. Daftar
istilah dibaca dari `terms.txt` di samping `document.md`; kunci front matter
`glossary` dapat menunjuk berkas lain. Format berkas: satu istilah per baris,
UTF-8, komentar `#`, baris kosong diabaikan, spasi tepi dipangkas, dan duplikat
casefold ditolak dengan `TERMS-DUPLICATE`.

Pipeline membaca glosarium, memvalidasinya, lalu meneruskannya ke filter
sebagai metadata `foreign_terms`. Filter `terms` membungkus istilah dengan style
`ForeignTerm` hanya pada section berperan `body` dan `back`; di dalamnya,
prosa dan catatan kaki diproses, sedangkan sel tabel dilewati. Div daftar
pustaka citeproc (`id="refs"`, class `csl-bib-body`) dilewati. Cover, front
matter, dan TOC dilewati. Code span, blok kode, math, link, heading, caption, dan span
`ForeignTerm` yang sudah ada juga dilewati, sehingga transformasi idempoten.
Tidak ada marker istilah, review file, atau flag CLI khusus.

Referensi lengkap: [Engine DOCX](../docx-engine.md). Kontrak:
[contracts/docx.md](../../contracts/docx.md).
