# Katalog reference.docx

Berkas ini dihasilkan oleh `tools/reference/catalog.py` dari
`src/autooffice/docx/data/formats/undip-msi/reference.docx`.
Jangan sunting manual: ubah `build.py` lalu jalankan ulang katalog.
Katalog memuat seluruh isi reference, termasuk style bawaan
`base.docx` yang tidak ditulis di `build.py`.

| Ringkasan | Nilai |
| --- | --- |
| Sumber | `src/autooffice/docx/data/formats/undip-msi/reference.docx` |
| SHA-256 | `2940daabad23b746e26fdec33538ef852dff2f9b2801ae1e2aec2cebf4bad503` |
| Ukuran | 13325 byte (19 part) |
| Style | 76 |
| Numbering | 3 abstractNum, 3 num, 15 level |
| Footer | 3 |
| Tema | major `Aptos Display`, minor `Aptos` |

## Daftar isi

- [Tema](#tema)
- [Halaman (sectPr)](#halaman-sectpr)
- [Footer](#footer)
- [Style](#style)
- [Numbering](#numbering)
- [Catatan](#catatan)

## Tema

| Peran | latin | eastAsia | complexScript |
| --- | --- | --- | --- |
| major | Aptos Display | — | — |
| minor | Aptos | — | — |

## Halaman (sectPr)

| Properti | Nilai |
| --- | --- |
| pgSz | w=11906 h=16838 |
| pgMar | top=2268 right=1701 bottom=1701 left=2268 header=720 footer=720 gutter=0 |
| titlePg | ya |

Referensi footer:

| Tipe | r:id | Part |
| --- | --- | --- |
| default | rId9 | word/footer-right.xml |
| first | rId10 | word/footer-center.xml |
| even | rId11 | word/footer-empty.xml |

## Footer

| Part | Tipe | Perataan | Field |
| --- | --- | --- | --- |
| `word/footer-right.xml` | default | right | PAGE |
| `word/footer-center.xml` | first | center | PAGE |
| `word/footer-empty.xml` | even | — | — |

## Style

`styleId` diurutkan menaik. Nilai — berarti properti tidak ditulis pada
style tersebut dan dapat diwarisi dari `basedOn`. Ukuran memakai
setengah poin apa adanya (`w:sz`).

### Identitas dan font

| styleId | Nama | Tipe | basedOn | Font | Ukuran | Bold | Italic | Warna |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Abstract | Abstract | paragraph | Normal | — | 20 | — | — | — |
| AbstractBody | AbstractBody | paragraph | Normal | Times New Roman | 20 | — | — | 000000 |
| AbstractBodyEn | AbstractBodyEn | paragraph | AbstractBody | — | — | — | ya | — |
| AbstractKeywordText | AbstractKeywordText | character | DefaultParagraphFont | — | — | — | ya | — |
| AbstractKeywords | AbstractKeywords | paragraph | Normal | Times New Roman | 20 | — | — | 000000 |
| AbstractTitle | Abstract Title | paragraph | Normal | — | 20 | ya | — | — |
| Author | Author | paragraph | Title | — | 24 | — | — | — |
| Bibliography | Bibliography | paragraph | Normal | Times New Roman | 24 | — | — | — |
| BlockText | Block Text | paragraph | BodyText | — | — | — | — | — |
| BodyText | Body Text | paragraph | Normal | Times New Roman | 24 | — | — | — |
| BodyTextChar | Body Text Char | character | DefaultParagraphFont | — | — | — | — | — |
| Caption | Caption | paragraph | Normal | — | — | — | ya | — |
| CaptionedFigure | Captioned Figure | paragraph | Figure | — | — | — | — | — |
| Compact | Compact | paragraph | BodyText | — | — | — | — | — |
| CoverCourse | CoverCourse | paragraph | CoverLine | — | — | — | — | — |
| CoverImage | CoverImage | paragraph | Normal | — | — | — | — | — |
| CoverInstitution | CoverInstitution | paragraph | Normal | Times New Roman | 28 | ya | — | 000000 |
| CoverLecturer | CoverLecturer | paragraph | CoverLine | — | — | — | — | — |
| CoverLine | CoverLine | paragraph | Normal | Times New Roman | 24 | — | — | 000000 |
| CoverName | CoverName | paragraph | CoverLine | — | — | — | — | — |
| CoverSubtitle | CoverSubtitle | paragraph | Normal | Times New Roman | 28 | ya | — | 000000 |
| CoverTitle | CoverTitle | paragraph | Normal | Times New Roman | 28 | ya | — | 000000 |
| Date | Date | paragraph | Title | — | 24 | — | — | — |
| DefaultParagraphFont | Default Paragraph Font | character | — | — | — | — | — | — |
| Definition | Definition | paragraph | Normal | — | — | — | — | — |
| DefinitionTerm | Definition Term | paragraph | Normal | — | — | ya | — | — |
| Equation | Equation | paragraph | Normal | Times New Roman | 24 | — | — | 000000 |
| Figure | Figure | paragraph | Normal | — | — | — | — | — |
| FigureTable | FigureTable | table | Table | — | — | — | — | — |
| FirstParagraph | First Paragraph | paragraph | BodyText | — | — | — | — | — |
| FootnoteBlockText | Footnote Block Text | paragraph | FootnoteText | — | — | — | — | — |
| FootnoteReference | Footnote Reference | character | BodyTextChar | — | — | — | — | — |
| FootnoteText | Footnote Text | paragraph | Normal | — | — | — | — | — |
| ForeignTerm | Foreign Term | character | DefaultParagraphFont | — | — | — | ya | — |
| Heading1 | heading 1 | paragraph | Normal | Times New Roman | 24 | ya | — | 000000 |
| Heading1Char | Heading 1 Char | character | DefaultParagraphFont | tema majorHAnsi/majorBidi/majorEastAsia | 40 | — | — | 0F4761 |
| Heading2 | heading 2 | paragraph | Normal | Times New Roman | 24 | ya | — | 000000 |
| Heading2Char | Heading 2 Char | character | DefaultParagraphFont | tema majorHAnsi/majorBidi/majorEastAsia | 32 | — | — | 0F4761 |
| Heading3 | heading 3 | paragraph | Normal | Times New Roman | 24 | ya | — | 000000 |
| Heading3Char | Heading 3 Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | 28 | — | — | 0F4761 |
| Heading4 | heading 4 | paragraph | Normal | tema majorBidi/majorEastAsia | — | — | ya | 0F4761 |
| Heading4Char | Heading 4 Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | — | — | ya | 0F4761 |
| Heading5 | heading 5 | paragraph | Normal | tema majorBidi/majorEastAsia | — | — | — | 0F4761 |
| Heading5Char | Heading 5 Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | — | — | — | 0F4761 |
| Heading6 | heading 6 | paragraph | Normal | tema majorBidi/majorEastAsia | — | — | ya | 595959 |
| Heading6Char | Heading 6 Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | — | — | ya | 595959 |
| Heading7 | heading 7 | paragraph | Normal | tema majorBidi/majorEastAsia | — | — | — | 595959 |
| Heading7Char | Heading 7 Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | — | — | — | 595959 |
| Heading8 | heading 8 | paragraph | Normal | tema majorBidi/majorEastAsia | — | — | ya | 272727 |
| Heading8Char | Heading 8 Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | — | — | ya | 272727 |
| Heading9 | heading 9 | paragraph | Normal | tema majorBidi/majorEastAsia | — | — | — | 272727 |
| Heading9Char | Heading 9 Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | — | — | — | 272727 |
| Hyperlink | Hyperlink | character | DefaultParagraphFont | — | — | — | — | 000000 |
| ImageCaption | Image Caption | paragraph | Normal | Times New Roman | 24 | — | — | — |
| ListHeading | List Heading | paragraph | TOCHeading | Times New Roman | 24 | ya | — | 000000 |
| ListParagraph | List Paragraph | paragraph | Normal | — | — | — | — | — |
| Normal | Normal | paragraph | — | Times New Roman | 24 | — | — | — |
| SectionNumber | Section Number | character | BodyTextChar | — | — | — | — | — |
| SourceCode | Source Code | paragraph | Normal | Courier New | 20 | — | — | 000000 |
| Subtitle | Subtitle | paragraph | Title | tema majorBidi/majorEastAsia | 28 | — | — | — |
| SubtitleChar | Subtitle Char | character | DefaultParagraphFont | tema majorBidi/majorEastAsia | 28 | — | — | 595959 |
| TOC1 | toc 1 | paragraph | Normal | Times New Roman | 24 | — | — | 000000 |
| TOC2 | toc 2 | paragraph | TOC1 | Times New Roman | 24 | — | — | 000000 |
| TOC3 | toc 3 | paragraph | TOC2 | Times New Roman | 24 | — | — | 000000 |
| TOCHeading | TOC Heading | paragraph | Normal | Times New Roman | 24 | ya | — | 000000 |
| Table | Table | table | TableNormal | — | — | — | — | — |
| TableCaption | Table Caption | paragraph | Normal | Times New Roman | 24 | — | — | — |
| TableCell | TableCell | paragraph | Normal | — | — | — | — | — |
| TableCellCenter | TableCellCenter | paragraph | Normal | — | — | — | — | — |
| TableCellRight | TableCellRight | paragraph | Normal | — | — | — | — | — |
| TableHeader | TableHeader | paragraph | Normal | — | — | ya | — | — |
| TableLayout | TableLayout | table | TableNormal | — | — | — | — | — |
| TableofFigures | table of figures | paragraph | Normal | Times New Roman | 24 | — | — | 000000 |
| Title | Title | paragraph | Normal | tema majorHAnsi/majorBidi/majorEastAsia | 56 | — | — | — |
| TitleChar | Title Char | character | DefaultParagraphFont | tema majorHAnsi/majorBidi/majorEastAsia | 56 | — | — | — |
| VerbatimChar | Verbatim Char | character | BodyTextChar | Courier New | 20 | — | — | 000000 |

### Properti paragraf

| styleId | Spacing | Ind | jc | keepNext | keepLines | outlineLvl | numPr | Tabs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Abstract | before=100 after=300 | — | — | ya | ya | — | — | — |
| AbstractBody | before=0 after=0 line=240 lineRule=auto | left=0 right=0 firstLine=709 | both | — | — | — | — | — |
| AbstractBodyEn | — | — | — | — | — | — | — | — |
| AbstractKeywordText | — | — | — | — | — | — | — | — |
| AbstractKeywords | before=0 after=0 line=240 lineRule=auto | left=0 right=0 firstLine=0 | both | — | — | — | — | — |
| AbstractTitle | before=300 after=0 | — | center | ya | ya | — | — | — |
| Author | — | — | — | ya | ya | — | — | — |
| Bibliography | before=0 after=120 line=360 lineRule=auto | left=709 hanging=709 | both | — | — | — | — | — |
| BlockText | before=100 after=100 | left=480 right=480 firstLine=0 | — | — | — | — | — | — |
| BodyText | before=0 after=0 line=360 lineRule=auto | firstLine=709 | both | — | — | — | — | — |
| BodyTextChar | — | — | — | — | — | — | — | — |
| Caption | before=0 after=120 | — | — | — | — | — | — | — |
| CaptionedFigure | — | — | — | ya | — | — | — | — |
| Compact | before=36 after=36 | — | — | — | — | — | — | — |
| CoverCourse | before=454 after=0 line=300 lineRule=auto | — | center | — | — | — | — | — |
| CoverImage | after=0 | — | center | — | — | — | — | — |
| CoverInstitution | after=0 line=300 lineRule=auto | — | center | — | — | — | — | — |
| CoverLecturer | before=227 after=0 line=300 lineRule=auto | — | center | — | — | — | — | — |
| CoverLine | after=0 line=300 lineRule=auto | — | center | — | — | — | — | — |
| CoverName | before=170 after=0 line=300 lineRule=auto | — | center | — | — | — | — | — |
| CoverSubtitle | before=170 after=0 line=300 lineRule=auto | — | center | — | — | — | — | — |
| CoverTitle | before=567 after=0 line=300 lineRule=auto | — | center | — | — | — | — | — |
| Date | — | — | — | ya | ya | — | — | — |
| DefaultParagraphFont | — | — | — | — | — | — | — | — |
| Definition | — | — | — | — | — | — | — | — |
| DefinitionTerm | after=0 | — | — | ya | ya | — | — | — |
| Equation | before=0 after=0 line=360 lineRule=auto | left=1440 right=0 firstLine=0 | left | — | — | — | — | right@7937 |
| Figure | — | — | — | — | — | — | — | — |
| FigureTable | — | — | — | — | — | — | — | — |
| FirstParagraph | — | — | — | — | — | — | — | — |
| FootnoteBlockText | before=100 after=100 | left=480 right=480 firstLine=0 | — | — | — | — | — | — |
| FootnoteReference | — | — | — | — | — | — | — | — |
| FootnoteText | — | — | — | — | — | — | — | — |
| ForeignTerm | — | — | — | — | — | — | — | — |
| Heading1 | before=0 after=0 line=360 lineRule=auto | firstLine=0 | center | ya | ya | 0 | numId=1, ilvl=0 | — |
| Heading1Char | — | — | — | — | — | — | — | — |
| Heading2 | before=240 after=0 line=360 lineRule=auto | — | left | ya | ya | 1 | numId=1, ilvl=1 | — |
| Heading2Char | — | — | — | — | — | — | — | — |
| Heading3 | before=240 after=0 line=360 lineRule=auto | — | left | ya | ya | 2 | numId=1, ilvl=2 | — |
| Heading3Char | — | — | — | — | — | — | — | — |
| Heading4 | before=80 after=40 | — | — | ya | ya | 3 | — | — |
| Heading4Char | — | — | — | — | — | — | — | — |
| Heading5 | before=80 after=40 | — | — | ya | ya | 4 | — | — |
| Heading5Char | — | — | — | — | — | — | — | — |
| Heading6 | before=40 after=0 | — | — | ya | ya | 5 | — | — |
| Heading6Char | — | — | — | — | — | — | — | — |
| Heading7 | before=40 after=0 | — | — | ya | ya | 6 | — | — |
| Heading7Char | — | — | — | — | — | — | — | — |
| Heading8 | after=0 | — | — | ya | ya | 7 | — | — |
| Heading8Char | — | — | — | — | — | — | — | — |
| Heading9 | after=0 | — | — | ya | ya | 8 | — | — |
| Heading9Char | — | — | — | — | — | — | — | — |
| Hyperlink | — | — | — | — | — | — | — | — |
| ImageCaption | before=0 after=0 line=240 lineRule=auto | left=0 right=0 firstLine=0 | center | — | — | — | — | — |
| ListHeading | before=0 after=0 line=360 lineRule=auto | firstLine=0 | center | — | — | 9 | numId=0 | — |
| ListParagraph | — | left=720 | — | — | — | — | — | — |
| Normal | before=0 after=0 line=360 lineRule=auto | — | both | — | — | — | — | — |
| SectionNumber | — | — | — | — | — | — | — | — |
| SourceCode | before=0 after=0 line=240 lineRule=auto | left=0 right=0 firstLine=0 | left | — | — | — | — | — |
| Subtitle | — | — | — | — | — | — | ilvl=1 | — |
| SubtitleChar | — | — | — | — | — | — | — | — |
| TOC1 | before=0 after=0 line=240 lineRule=auto | left=0 right=0 firstLine=0 | left | — | — | — | — | right@7937 leader=dot |
| TOC2 | before=0 after=0 line=240 lineRule=auto | left=240 right=0 firstLine=0 | left | — | — | — | — | left@240, right@7937 leader=dot |
| TOC3 | before=0 after=0 line=240 lineRule=auto | left=480 right=0 firstLine=0 | left | — | — | — | — | left@480, right@7937 leader=dot |
| TOCHeading | before=0 after=0 line=360 lineRule=auto | firstLine=0 | center | — | — | 9 | numId=0 | — |
| Table | — | — | — | — | — | — | — | — |
| TableCaption | before=0 after=0 line=240 lineRule=auto | left=0 right=0 firstLine=0 | left | ya | — | — | — | — |
| TableCell | before=36 after=36 line=360 lineRule=auto | left=0 right=0 firstLine=0 | left | — | — | — | — | — |
| TableCellCenter | before=36 after=36 line=360 lineRule=auto | left=0 right=0 firstLine=0 | center | — | — | — | — | — |
| TableCellRight | before=36 after=36 line=360 lineRule=auto | left=0 right=0 firstLine=0 | right | — | — | — | — | — |
| TableHeader | before=36 after=36 line=360 lineRule=auto | left=0 right=0 firstLine=0 | center | — | — | — | — | — |
| TableLayout | — | — | — | — | — | — | — | — |
| TableofFigures | before=0 after=0 line=360 lineRule=auto | left=0 right=0 firstLine=0 | left | — | — | — | — | right@7937 leader=dot |
| Title | after=80 line=240 lineRule=auto | — | center | — | — | — | — | — |
| TitleChar | — | — | — | — | — | — | — | — |
| VerbatimChar | — | — | — | — | — | — | — | — |

## Numbering

Setiap baris mewakili satu level `w:lvl`; level diurutkan menaik.

| abstractNumId | numId | Level | numFmt | lvlText | suff | pStyle | isLgl | Ind | Tabs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | 0 | upperRoman | "BAB %1" | nothing | Heading1 | — | left=0 firstLine=0 | num@0 |
| 1 | 1 | 1 | decimal | "%1.%2." | tab | Heading2 | ya | left=709 hanging=709 | num@720 |
| 1 | 1 | 2 | decimal | "%1.%2.%3." | tab | Heading3 | ya | left=709 hanging=709 | num@720 |
| 2 | 2 | 0 | decimal | "%1." | space | Heading1 | — | left=0 firstLine=0 | num@0 |
| 2 | 2 | 1 | decimal | "%1.%2." | tab | Heading2 | ya | left=709 hanging=709 | num@720 |
| 2 | 2 | 2 | decimal | "%1.%2.%3." | tab | Heading3 | ya | left=709 hanging=709 | num@720 |
| 990 | 1000 | 0 | bullet | " " | — | — | — | left=480 hanging=480 | num@0 |
| 990 | 1000 | 1 | bullet | " " | — | — | — | left=1200 hanging=480 | num@720 |
| 990 | 1000 | 2 | bullet | " " | — | — | — | left=1920 hanging=480 | num@1440 |
| 990 | 1000 | 3 | bullet | " " | — | — | — | left=2640 hanging=480 | num@2160 |
| 990 | 1000 | 4 | bullet | " " | — | — | — | left=3360 hanging=480 | num@2880 |
| 990 | 1000 | 5 | bullet | " " | — | — | — | left=4080 hanging=480 | num@3600 |
| 990 | 1000 | 6 | bullet | " " | — | — | — | left=4800 hanging=480 | num@4320 |
| 990 | 1000 | 7 | bullet | " " | — | — | — | left=5520 hanging=480 | num@5040 |
| 990 | 1000 | 8 | bullet | " " | — | — | — | left=6240 hanging=480 | num@5760 |

## Catatan

- Jalankan `python tools/reference/catalog.py` setelah `build.py` atau
  `reference.docx` berubah.
- `python tools/reference/catalog.py --check` keluar 1 bila katalog
  berbeda dari hasil pembacaan `reference.docx` dan 2 bila reference
  tidak ditemukan.
