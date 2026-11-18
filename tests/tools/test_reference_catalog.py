"""Tes katalog `reference.docx` dalam bentuk Markdown dan JSON."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG_SCRIPT = ROOT / "tools" / "reference" / "catalog.py"
REFERENCE_DOCX = (
    ROOT / "src" / "autooffice" / "docx" / "data" / "formats" / "undip-msi" / "reference.docx"
)
MARKDOWN_CATALOG = ROOT / "docs" / "format" / "reference-catalog.md"
JSON_CATALOG = ROOT / "tools" / "reference" / "reference-catalog.json"
BASE_DOCX = ROOT / "tools" / "reference" / "base.docx"
BASE_README = ROOT / "tools" / "reference" / "README.md"

BASE_SHA256 = "f7143208d970de644eecc88b5586b037d9769f285a7dd81165460daba0896ac0"
BASE_BYTES = 11031

REQUIRED_STYLE_IDS = frozenset(
    {
        "Normal",
        "Heading1",
        "TableCaption",
        "ImageCaption",
        "SourceCode",
        "ForeignTerm",
    }
)


def _run(*arguments: Path | str) -> subprocess.CompletedProcess[str]:
    """Jalankan katalog dengan interpreter tes yang sama."""

    return subprocess.run(
        [sys.executable, str(CATALOG_SCRIPT), *(str(item) for item in arguments)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _generate(destination: Path) -> tuple[Path, Path]:
    """Hasilkan katalog ke direktori tujuan dan kembalikan kedua path."""

    markdown = destination / "reference-catalog.md"
    catalog = destination / "reference-catalog.json"
    completed = _run("--markdown", markdown, "--json", catalog)
    assert completed.returncode == 0, completed.stderr
    return markdown, catalog


def _load(path: Path) -> dict[str, object]:
    """Baca katalog JSON."""

    return json.loads(path.read_text(encoding="utf-8"))


def test_catalog_contains_required_styles(tmp_path: Path) -> None:
    markdown, catalog = _generate(tmp_path)
    assert markdown.is_file()

    data = _load(catalog)
    styles = {style["styleId"]: style for style in data["styles"]}
    assert set(styles) >= REQUIRED_STYLE_IDS

    normal = styles["Normal"]
    assert normal["type"] == "paragraph"
    assert normal["font"]["ascii"] == "Times New Roman"
    assert normal["font"]["hAnsi"] == "Times New Roman"
    assert normal["font"]["cs"] == "Times New Roman"
    assert normal["size"] == 24
    assert normal["jc"] == "both"
    assert normal["spacing"]["line"] == 360

    heading = styles["Heading1"]
    assert heading["basedOn"] == "Normal"
    assert heading["bold"] is True
    assert heading["keepNext"] is True
    assert heading["keepLines"] is True
    assert heading["outlineLvl"] == 0
    assert heading["numPr"] == {"ilvl": 0, "numId": 1}

    assert styles["TableCaption"]["jc"] == "left"
    assert styles["TableCaption"]["keepNext"] is True
    assert styles["ImageCaption"]["jc"] == "center"
    assert styles["ImageCaption"]["keepNext"] is None
    assert styles["SourceCode"]["font"]["ascii"] == "Courier New"
    assert styles["SourceCode"]["size"] == 20
    assert styles["ForeignTerm"]["type"] == "character"
    assert styles["ForeignTerm"]["italic"] is True
    assert styles["ForeignTerm"]["basedOn"] == "DefaultParagraphFont"


def test_catalog_contains_heading_numbering(tmp_path: Path) -> None:
    _, catalog = _generate(tmp_path)
    data = _load(catalog)

    heading = next(
        record
        for record in data["numbering"]
        if any(level["lvlText"] == "BAB %1" for level in record["levels"])
    )
    assert heading["numIds"] == [1]
    levels = heading["levels"]
    assert [level["level"] for level in levels] == [0, 1, 2]
    assert levels[0]["numFmt"] == "upperRoman"
    assert levels[0]["suff"] == "nothing"
    assert levels[0]["ind"] == {"firstLine": 0, "left": 0}
    assert levels[0]["tabs"] == [{"pos": 0, "val": "num"}]
    assert levels[1]["lvlText"] == "%1.%2."
    assert levels[1]["isLgl"] is True
    assert levels[2]["lvlText"] == "%1.%2.%3."

    arabic = next(record for record in data["numbering"] if record["numIds"] == [2])
    assert arabic["levels"][0]["lvlText"] == "%1."
    assert arabic["levels"][0]["numFmt"] == "decimal"
    assert arabic["levels"][0]["suff"] == "space"
    assert arabic["levels"][1]["lvlText"] == "%1.%2."
    assert arabic["levels"][2]["lvlText"] == "%1.%2.%3."


def test_catalog_contains_footers_and_page_geometry(tmp_path: Path) -> None:
    _, catalog = _generate(tmp_path)
    data = _load(catalog)

    footers = {footer["type"]: footer for footer in data["footers"]}
    assert set(footers) == {"default", "first", "even"}
    assert footers["default"]["part"] == "word/footer-right.xml"
    assert footers["default"]["alignment"] == "right"
    assert footers["default"]["fields"] == ["PAGE"]
    assert footers["first"]["part"] == "word/footer-center.xml"
    assert footers["first"]["alignment"] == "center"
    assert footers["even"]["part"] == "word/footer-empty.xml"
    assert footers["even"]["alignment"] is None
    assert footers["even"]["fields"] == []

    section = data["sectPr"]
    assert section["titlePg"] is True
    assert (section["pgSz"]["w"], section["pgSz"]["h"]) == (11906, 16838)
    assert section["pgMar"]["left"] == 2268
    assert section["pgMar"]["right"] == 1701
    assert [reference["type"] for reference in section["footerReferences"]] == [
        "default",
        "first",
        "even",
    ]
    assert data["theme"]["major"]["latin"] == "Aptos Display"
    assert data["theme"]["minor"]["latin"] == "Aptos"


def test_catalog_orders_styles_and_levels(tmp_path: Path) -> None:
    markdown, catalog = _generate(tmp_path)
    data = _load(catalog)

    style_ids = [style["styleId"] for style in data["styles"]]
    assert style_ids == sorted(style_ids)
    for record in data["numbering"]:
        levels = [level["level"] for level in record["levels"]]
        assert levels == sorted(levels)
    assert markdown.read_text(encoding="utf-8").startswith("# Katalog reference.docx\n")


def test_catalog_generation_is_deterministic(tmp_path: Path) -> None:
    first_markdown, first_json = _generate(tmp_path / "pertama")
    second_markdown, second_json = _generate(tmp_path / "kedua")

    assert first_markdown.read_bytes() == second_markdown.read_bytes()
    assert first_json.read_bytes() == second_json.read_bytes()


def test_catalog_check_accepts_generated_files(tmp_path: Path) -> None:
    markdown, catalog = _generate(tmp_path)

    completed = _run("--markdown", markdown, "--json", catalog, "--check")

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "OK:" in completed.stdout


def test_catalog_check_detects_json_mutation(tmp_path: Path) -> None:
    markdown, catalog = _generate(tmp_path)
    source = catalog.read_text(encoding="utf-8")
    mutated = source.replace('"upperRoman"', '"decimal"', 1)
    assert mutated != source
    catalog.write_text(mutated, encoding="utf-8", newline="\n")

    completed = _run("--markdown", markdown, "--json", catalog, "--check")

    assert completed.returncode == 1, completed.stdout + completed.stderr
    assert "BEDA" in completed.stdout
    assert "reference-catalog.json" in completed.stdout


def test_catalog_check_detects_markdown_mutation(tmp_path: Path) -> None:
    markdown, catalog = _generate(tmp_path)
    source = markdown.read_text(encoding="utf-8")
    mutated = source.replace("| default | rId9 |", "| default | rId99 |", 1)
    assert mutated != source
    markdown.write_text(mutated, encoding="utf-8", newline="\n")

    completed = _run("--markdown", markdown, "--json", catalog, "--check")

    assert completed.returncode == 1, completed.stdout + completed.stderr
    assert "BEDA" in completed.stdout
    assert "reference-catalog.md" in completed.stdout


def test_catalog_missing_reference_returns_two(tmp_path: Path) -> None:
    markdown = tmp_path / "reference-catalog.md"
    catalog = tmp_path / "reference-catalog.json"

    completed = _run(
        "--reference",
        tmp_path / "tidak-ada.docx",
        "--markdown",
        markdown,
        "--json",
        catalog,
        "--check",
    )

    assert completed.returncode == 2
    assert "tidak ditemukan" in completed.stderr
    assert not markdown.exists()
    assert not catalog.exists()


def test_committed_catalog_is_up_to_date() -> None:
    completed = _run("--check")

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "OK:" in completed.stdout
    assert MARKDOWN_CATALOG.is_file()
    assert JSON_CATALOG.is_file()
    assert REFERENCE_DOCX.is_file()


def test_base_docx_provenance_matches_readme() -> None:
    data = BASE_DOCX.read_bytes()
    readme = BASE_README.read_text(encoding="utf-8")

    assert hashlib.sha256(data).hexdigest() == BASE_SHA256
    assert len(data) == BASE_BYTES
    assert BASE_SHA256 in readme
    assert "11.031 byte" in readme
