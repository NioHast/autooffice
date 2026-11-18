#!/usr/bin/env python3
"""Bangun korpus DOCX lalu tulis snapshot struktur paket Office Open XML.

Snapshot diambil dari DOCX hasil build pipeline yang sedang berjalan. Setiap
snapshot memuat hash SHA-256 DOCX, paragraf body, section, jumlah tabel,
caption, dan catatan kaki. Tidak ada pembacaan jumlah halaman dan tidak ada
pemakaian COM atau Microsoft Word.

Pemakaian:
    uv run python tools/parity/corpus/snapshot.py
    uv run python tools/parity/corpus/snapshot.py --check

``--check`` membangun ulang snapshot di direktori sementara lalu membandingkan
hasilnya dengan berkas di ``snapshots/`` tanpa menulis apa pun. Kode keluar 0
bila semua snapshot mutakhir, 1 bila ada perbedaan, dan 2 bila build gagal di
luar kegagalan yang diharapkan.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

REPO_ROOT = Path(__file__).resolve().parents[3]
CORPUS_ROOT = Path(__file__).resolve().parent
DOCS_DIR = CORPUS_ROOT / "docs"
ERRORS_DIR = CORPUS_ROOT / "errors"
SNAPSHOTS_DIR = CORPUS_ROOT / "snapshots"
REAL_FILE = CORPUS_ROOT / "real.json"

SCHEMA_VERSION = 1

DOCUMENT_PART = "word/document.xml"
FOOTNOTES_PART = "word/footnotes.xml"
RELATIONSHIPS_PART = "word/_rels/document.xml.rels"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _w(local: str) -> str:
    return f"{{{W}}}{local}"


W_BODY = _w("body")
W_BR = _w("br")
W_CR = _w("cr")
W_FLD_CHAR = _w("fldChar")
W_FLD_CHAR_TYPE = _w("fldCharType")
W_FLD_SIMPLE = _w("fldSimple")
W_FOOTNOTE = _w("footnote")
W_FOOTNOTE_ID = _w("id")
W_IND = _w("ind")
W_INSTR = _w("instr")
W_INSTR_TEXT = _w("instrText")
W_JC = _w("jc")
W_P = _w("p")
W_PG_MAR = _w("pgMar")
W_PG_NUM_TYPE = _w("pgNumType")
W_PG_SZ = _w("pgSz")
W_PPR = _w("pPr")
W_P_STYLE = _w("pStyle")
W_SECT_PR = _w("sectPr")
W_R = _w("r")
W_SPACING = _w("spacing")
W_T = _w("t")
W_TAB = _w("tab")
W_TBL = _w("tbl")
W_TITLE_PG = _w("titlePg")
W_VAL = _w("val")
W_TYPE = _w("type")
M_T = f"{{{M}}}t"
R_ID = f"{{{R}}}id"

CAPTION_STYLES = frozenset({"tablecaption", "imagecaption"})

EXPECTED_FAILURES = {
    "docs/04-tanpa-heading-1.md": "CFG-BODY-ORDER",
    "errors/caption-prefix.md": "CAPTION-TEXT-PREFIX",
    "errors/table-prefix-english.md": "CAPTION-PREFIX-UNKNOWN",
}

ERROR_ENGINES = {
    "errors/caption-prefix.md": "next",
}

ERROR_CODE_PATTERN = re.compile(r"\b([A-Z][A-Z0-9]+(?:-[A-Z0-9]+)+)\b")


class SnapshotError(RuntimeError):
    """Kegagalan build atau struktur DOCX yang tidak sesuai ekspektasi."""


@dataclass(frozen=True)
class CorpusCase:
    """Satu dokumen yang dibangun menjadi snapshot."""

    display_path: str
    stage_source: Path
    document_name: str
    snapshot_name: str
    expected_error: str | None = None
    engine: str | None = None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _attributes(element: etree._Element | None) -> dict[str, str] | None:
    if element is None:
        return None
    return {etree.QName(name).localname: value for name, value in element.attrib.items()}


def _visible_text(element: etree._Element) -> str:
    parts: list[str] = []
    for node in element.iter():
        if node.tag in (W_T, M_T):
            parts.append(node.text or "")
        elif node.tag in (W_BR, W_CR):
            parts.append("\n")
        elif node.tag == W_TAB and node.getparent() is not None and node.getparent().tag == W_R:
            parts.append("\t")
    return "".join(parts)


def _paragraph_style(paragraph: etree._Element) -> str | None:
    properties = paragraph.find(W_PPR)
    if properties is None:
        return None
    style = properties.find(W_P_STYLE)
    if style is None:
        return None
    return style.get(W_VAL)


def _field_instructions(paragraph: etree._Element) -> list[str]:
    instructions: list[str] = []
    buffer: list[str] = []

    def append_buffer() -> None:
        text = " ".join("".join(buffer).split())
        if text:
            instructions.append(text)

    for node in paragraph.iter():
        if node.tag == W_INSTR_TEXT:
            buffer.append(node.text or "")
        elif node.tag == W_FLD_CHAR:
            kind = node.get(W_FLD_CHAR_TYPE)
            if kind == "begin":
                buffer.clear()
            elif kind == "end":
                append_buffer()
                buffer.clear()
        elif node.tag == W_FLD_SIMPLE:
            instruction = " ".join((node.get(W_INSTR) or "").split())
            if instruction:
                instructions.append(instruction)
    append_buffer()
    return instructions


def _is_in_table(paragraph: etree._Element) -> bool:
    parent = paragraph.getparent()
    while parent is not None:
        if parent.tag == W_TBL:
            return True
        if parent.tag == W_BODY:
            return False
        parent = parent.getparent()
    return False


def _describe_paragraph(index: int, paragraph: etree._Element) -> dict[str, object]:
    properties = paragraph.find(W_PPR)
    alignment = properties.find(W_JC) if properties is not None else None
    spacing = properties.find(W_SPACING) if properties is not None else None
    indent = properties.find(W_IND) if properties is not None else None
    return {
        "index": index,
        "style": _paragraph_style(paragraph),
        "text": _visible_text(paragraph),
        "jc": alignment.get(W_VAL) if alignment is not None else None,
        "spacing": _attributes(spacing),
        "ind": _attributes(indent),
        "fields": _field_instructions(paragraph),
        "in_table": _is_in_table(paragraph),
    }


def _relationships(archive: zipfile.ZipFile) -> dict[str, str]:
    if RELATIONSHIPS_PART not in archive.namelist():
        return {}
    root = etree.fromstring(archive.read(RELATIONSHIPS_PART))
    relationships: dict[str, str] = {}
    for relationship in root:
        rel_id = relationship.get("Id")
        target = relationship.get("Target")
        if rel_id and target:
            relationships[rel_id] = target
    return relationships


def _footer_reference(
    reference: etree._Element,
    relationships: dict[str, str],
) -> dict[str, object]:
    rel_id = reference.get(R_ID)
    target = relationships.get(rel_id) if rel_id else None
    if target is not None and not target.startswith("/"):
        target = f"word/{target}"
    return {
        "type": reference.get(W_TYPE),
        "id": rel_id,
        "target": target,
    }


def _describe_section(
    index: int,
    section: etree._Element,
    relationships: dict[str, str],
) -> dict[str, object]:
    footer_references = [
        _footer_reference(reference, relationships)
        for reference in section.findall(_w("footerReference"))
    ]
    return {
        "index": index,
        "pgSz": _attributes(section.find(W_PG_SZ)),
        "pgMar": _attributes(section.find(W_PG_MAR)),
        "pgNumType": _attributes(section.find(W_PG_NUM_TYPE)),
        "titlePg": section.find(W_TITLE_PG) is not None,
        "footer_references": footer_references,
    }


def _caption_texts(body: etree._Element) -> list[str]:
    captions: list[str] = []
    for paragraph in body.iter(W_P):
        style = _paragraph_style(paragraph)
        if style is None or style.replace(" ", "").casefold() not in CAPTION_STYLES:
            continue
        text = _visible_text(paragraph).strip()
        if text:
            captions.append(text)
    return captions


def _describe_footnotes(archive: zipfile.ZipFile) -> list[dict[str, object]]:
    if FOOTNOTES_PART not in archive.namelist():
        return []
    root = etree.fromstring(archive.read(FOOTNOTES_PART))
    footnotes: list[dict[str, object]] = []
    for footnote in root.iter(W_FOOTNOTE):
        raw_id = footnote.get(W_FOOTNOTE_ID)
        if raw_id in (None, "-1", "0"):
            continue
        text = _visible_text(footnote).strip()
        if not text:
            continue
        paragraphs = list(footnote.iter(W_P))
        style = _paragraph_style(paragraphs[0]) if paragraphs else None
        footnotes.append(
            {
                "id": int(raw_id),
                "style": style,
                "text": text,
            }
        )
    return footnotes


def _describe_docx(path: Path) -> dict[str, object]:
    with zipfile.ZipFile(path) as archive:
        document = etree.fromstring(archive.read(DOCUMENT_PART))
        body = document.find(W_BODY)
        if body is None:
            raise SnapshotError(f"{path.name}: part document.xml tidak memuat body")
        relationships = _relationships(archive)
        footnotes = _describe_footnotes(archive)

    paragraphs = [
        _describe_paragraph(index, paragraph)
        for index, paragraph in enumerate(body.iter(W_P), start=1)
    ]
    sections = [
        _describe_section(index, section, relationships)
        for index, section in enumerate(document.iter(W_SECT_PR), start=1)
    ]
    captions = _caption_texts(body)
    return {
        "docx_file": path.name,
        "paragraph_count": len(paragraphs),
        "table_count": sum(1 for _ in body.iter(W_TBL)),
        "caption_count": len(captions),
        "captions": captions,
        "paragraphs": paragraphs,
        "sections": sections,
        "footnotes": footnotes,
    }


def _scrub(text: str, root: Path) -> str:
    scrubbed = text.replace(str(root), "<stage>")
    scrubbed = scrubbed.replace(root.as_posix(), "<stage>")
    return scrubbed.replace("\\", "/")


def _build(
    source: Path,
    out_dir: Path,
    stage_root: Path,
    engine: str | None = None,
) -> subprocess.CompletedProcess[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "autooffice",
        "build",
        str(source),
        "--target",
        "docx",
        "--out",
        str(out_dir),
    ]
    if engine is not None:
        command.extend(("--engine", engine))
    return subprocess.run(
        command,
        cwd=source.parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _failure_snapshot(
    case: CorpusCase,
    source_sha256: str,
    completed: subprocess.CompletedProcess[str],
    stage_root: Path,
) -> dict[str, object]:
    output = f"{completed.stdout}\n{completed.stderr}"
    codes = [code for code in ERROR_CODE_PATTERN.findall(output) if code != "CLI-ENGINE"]
    code = codes[-1] if codes else None
    if case.expected_error is None:
        message = _scrub(output.strip().splitlines()[-1], stage_root)
        raise SnapshotError(f"{case.display_path}: build gagal: {message}")
    if code != case.expected_error:
        raise SnapshotError(
            f"{case.display_path}: kode gagal {code!r}, diharapkan {case.expected_error!r}"
        )
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    error_lines = [line for line in lines if case.expected_error in line]
    message_line = error_lines[-1] if error_lines else lines[-1] if lines else ""
    return {
        "schema_version": SCHEMA_VERSION,
        "document": case.display_path,
        "source_sha256": source_sha256,
        "build": {
            "status": "error",
            "exit_code": completed.returncode,
            "error_code": code,
            "message": _scrub(message_line, stage_root),
        },
        "docx_sha256": None,
        "docx_file": None,
        "paragraph_count": 0,
        "table_count": 0,
        "caption_count": 0,
        "captions": [],
        "paragraphs": [],
        "sections": [],
        "footnotes": [],
    }


def _snapshot(case: CorpusCase, temp_root: Path) -> dict[str, object]:
    stage_root = temp_root / "sources" / case.snapshot_name
    shutil.copytree(
        case.stage_source,
        stage_root,
        ignore=shutil.ignore_patterns(".laporan", "__pycache__", ".git", "snapshots"),
    )
    source = stage_root / case.document_name
    if not source.is_file():
        raise SnapshotError(f"{case.display_path}: dokumen hasil salin tidak ditemukan")
    source_sha256 = _sha256(source)
    out_dir = temp_root / "out" / case.snapshot_name
    completed = _build(source, out_dir, stage_root, case.engine)
    if completed.returncode != 0:
        return _failure_snapshot(case, source_sha256, completed, stage_root)
    if case.expected_error is not None:
        raise SnapshotError(
            f"{case.display_path}: build berhasil, diharapkan gagal dengan {case.expected_error}"
        )
    docx_files = sorted(out_dir.glob("*.docx"))
    if len(docx_files) != 1:
        raise SnapshotError(
            f"{case.display_path}: jumlah DOCX {len(docx_files)}, diharapkan tepat satu"
        )
    docx_path = docx_files[0]
    description = _describe_docx(docx_path)
    return {
        "schema_version": SCHEMA_VERSION,
        "document": case.display_path,
        "source_sha256": source_sha256,
        "build": {"status": "ok"},
        "docx_sha256": _sha256(docx_path),
        **description,
    }


def _corpus_cases() -> list[CorpusCase]:
    cases: list[CorpusCase] = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        relative = path.relative_to(CORPUS_ROOT).as_posix()
        cases.append(
            CorpusCase(
                display_path=relative,
                stage_source=DOCS_DIR,
                document_name=path.name,
                snapshot_name=path.stem,
                expected_error=EXPECTED_FAILURES.get(relative),
            )
        )
    for path in sorted(ERRORS_DIR.glob("*.md")):
        relative = path.relative_to(CORPUS_ROOT).as_posix()
        cases.append(
            CorpusCase(
                display_path=relative,
                stage_source=ERRORS_DIR,
                document_name=path.name,
                snapshot_name=f"error-{path.stem}",
                expected_error=EXPECTED_FAILURES.get(relative),
                engine=ERROR_ENGINES.get(relative),
            )
        )
    return cases


def _real_cases() -> list[CorpusCase]:
    raw = json.loads(REAL_FILE.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise SnapshotError("real.json harus berisi daftar contoh yang tidak kosong")
    cases: list[CorpusCase] = []
    for item in raw:
        if not isinstance(item, dict):
            raise SnapshotError("setiap entri real.json harus berupa objek")
        example_id = item.get("id")
        document = item.get("document")
        if not isinstance(example_id, str) or not example_id:
            raise SnapshotError("real.json: kunci 'id' wajib berupa teks tidak kosong")
        if not isinstance(document, str) or not document:
            raise SnapshotError("real.json: kunci 'document' wajib berupa teks tidak kosong")
        source = REPO_ROOT / document
        if not source.is_file():
            raise SnapshotError(f"real.json: dokumen tidak ditemukan: {document}")
        if source.name != "document.md":
            raise SnapshotError(f"real.json: dokumen harus bernama document.md: {document}")
        cases.append(
            CorpusCase(
                display_path=Path(document).as_posix(),
                stage_source=source.parent,
                document_name=source.name,
                snapshot_name=f"example-{example_id}",
            )
        )
    return cases


def _serialize(snapshot: dict[str, object]) -> str:
    return json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"


def _write_snapshots(snapshots: dict[str, dict[str, object]]) -> None:
    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    for name, snapshot in snapshots.items():
        path = SNAPSHOTS_DIR / f"{name}.json"
        path.write_text(_serialize(snapshot), encoding="utf-8", newline="\n")


def _check_snapshots(snapshots: dict[str, dict[str, object]]) -> int:
    stale: list[str] = []
    for name, snapshot in snapshots.items():
        path = SNAPSHOTS_DIR / f"{name}.json"
        expected = _serialize(snapshot)
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            stale.append(f"{name}.json")
    if stale:
        for name in stale:
            print(f"[BEDA] {name}", file=sys.stderr)
        return 1
    print(f"Snapshot mutakhir: {len(snapshots)} berkas")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="snapshot.py",
        description="Bangun korpus DOCX dan tulis snapshot struktur Office Open XML.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="bangun ulang snapshot dan bandingkan tanpa menulis berkas",
    )
    args = parser.parse_args(argv)

    try:
        cases = _corpus_cases() + _real_cases()
        snapshots: dict[str, dict[str, object]] = {}
        with tempfile.TemporaryDirectory(prefix="autooffice-corpus-") as raw_temp:
            temp_root = Path(raw_temp)
            for case in cases:
                snapshot = _snapshot(case, temp_root)
                snapshots[case.snapshot_name] = snapshot
                status = snapshot["build"]
                assert isinstance(status, dict)
                print(f"[{status['status'].upper()}] {case.display_path}")
    except SnapshotError as error:
        print(f"[GAGAL] {error}", file=sys.stderr)
        return 2

    if args.check:
        return _check_snapshots(snapshots)
    _write_snapshots(snapshots)
    print(f"Snapshot ditulis: {len(snapshots)} berkas di {SNAPSHOTS_DIR.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
