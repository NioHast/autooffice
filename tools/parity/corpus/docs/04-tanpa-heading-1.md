---
title: "Dokumen tanpa Heading 1"
author: "Nama Mahasiswa"
nim: "30000000000000"
lang: "id-ID"
report_name: "04-tanpa-heading-1"
structure: assignment
format: undip-msi
toc: false
captions:
  enabled: true
  table:
    label: "Tabel"
  figure:
    label: "Gambar"
  separator: " "
titles:
  toc: "DAFTAR ISI"
  tables: "DAFTAR TABEL"
  figures: "DAFTAR GAMBAR"
  equations: "DAFTAR PERSAMAAN"
  appendices: "DAFTAR LAMPIRAN"
  bibliography: "DAFTAR PUSTAKA"
bibliography: references.bib
---

<!-- Fixture negatif: dokumen ini sengaja tidak memiliki Heading 1. -->

Dokumen ini hanya berisi paragraf body. Tidak ada Heading 1 yang menandai bab,
sehingga `check_body_order` di `validate/body_order.py` melaporkan body tanpa
Heading 1.

Paragraf kedua memastikan body tetap dapat diparse sebelum validasi urutan
heading dijalankan. Build diharapkan berhenti dengan kode `CFG-BODY-ORDER` dan
tidak menghasilkan DOCX.
