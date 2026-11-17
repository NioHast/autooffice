#!/usr/bin/env python3
"""Periksa ``reference.docx`` dengan membangun ulang lalu membandingkan part.

Perbandingan dilakukan per part:

- Part XML dibandingkan setelah C14N, sehingga perbedaan deklarasi, urutan
  atribut, dan spasi antar-elemen tidak dianggap beda.
- Part non-XML dibandingkan byte-per-byte.
- Timestamp ZIP tidak dibandingkan.

Kode keluar 0 bila identik, 1 bila ada perbedaan, dan 2 bila build ulang gagal.
"""

import argparse
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XML_NS = "http://www.w3.org/XML/1998/namespace"

HERE = Path(__file__).resolve().parent
BUILD_SCRIPT = HERE / "build.py"
DEFAULT_BASE = HERE / "base.docx"
DEFAULT_REFERENCE = HERE / "reference.docx"

MAX_DIFFERENCES = 50


@dataclass(frozen=True)
class Difference:
    """Satu perbedaan pada part, elemen, atau atribut tertentu."""

    part: str
    location: str
    expected: str
    actual: str


def _is_xml_part(name: str) -> bool:
    """True untuk part XML dan relationship."""

    return name.lower().endswith((".xml", ".rels"))


def _read_parts(path: Path) -> dict[str, bytes]:
    """Baca seluruh part DOCX sebagai peta nama ke byte."""

    with zipfile.ZipFile(path) as archive:
        return {
            info.filename: archive.read(info.filename)
            for info in archive.infolist()
            if not info.is_dir()
        }


def _canonical(name: str, data: bytes) -> bytes:
    """Kembalikan bentuk C14N untuk part XML, atau byte asli untuk part lain."""

    if not _is_xml_part(name):
        return data
    root = etree.fromstring(data)
    return etree.tostring(
        root,
        method="c14n",
        exclusive=False,
        with_comments=True,
    )


def _qualified_label(name: str) -> str:
    """Label atribut atau elemen dengan prefix namespace yang ringkas."""

    qname = etree.QName(name)
    if qname.namespace == W:
        return f"w:{qname.localname}"
    if qname.namespace == R:
        return f"r:{qname.localname}"
    if qname.namespace == XML_NS:
        return f"xml:{qname.localname}"
    return qname.localname


def _short(value: str | None) -> str:
    """Ringkas nilai panjang agar keluaran diff tetap terbaca."""

    if value is None:
        return "<tidak ada>"
    text = value.replace("\r", "\\r").replace("\n", "\\n")
    if len(text) > 120:
        return repr(text[:117] + "...")
    return repr(text)


def _append_difference(
    differences: list[Difference],
    part: str,
    location: str,
    expected: str | None,
    actual: str | None,
) -> bool:
    """Tambahkan satu perbedaan; kembalikan False bila batas sudah tercapai."""

    if len(differences) >= MAX_DIFFERENCES:
        return False
    differences.append(
        Difference(
            part=part,
            location=location,
            expected=_short(expected),
            actual=_short(actual),
        )
    )
    return len(differences) < MAX_DIFFERENCES


def _compare_xml_element(
    expected: etree._Element,
    actual: etree._Element,
    part: str,
    path: str,
    differences: list[Difference],
) -> bool:
    """Bandingkan satu elemen dan turunannya; kembalikan False bila penuh."""

    expected_tag = _qualified_label(expected.tag)
    actual_tag = _qualified_label(actual.tag)
    if expected_tag != actual_tag:
        return _append_difference(
            differences,
            part,
            path,
            expected_tag,
            actual_tag,
        )

    expected_attributes = {key: value for key, value in expected.attrib.items()}
    actual_attributes = {key: value for key, value in actual.attrib.items()}
    for key in sorted(set(expected_attributes) | set(actual_attributes)):
        expected_value = expected_attributes.get(key)
        actual_value = actual_attributes.get(key)
        if expected_value != actual_value and not _append_difference(
            differences,
            part,
            f"{path}@{_qualified_label(key)}",
            expected_value,
            actual_value,
        ):
            return False

    if expected.text != actual.text and not _append_difference(
        differences,
        part,
        f"{path}/text()",
        expected.text,
        actual.text,
    ):
        return False

    expected_children = list(expected)
    actual_children = list(actual)
    if len(expected_children) != len(actual_children) and not _append_difference(
        differences,
        part,
        f"{path}/children()",
        str(len(expected_children)),
        str(len(actual_children)),
    ):
        return False

    for expected_child, actual_child in zip(
        expected_children,
        actual_children,
        strict=False,
    ):
        child_path = f"{path}/{_qualified_label(expected_child.tag)}"
        if not _compare_xml_element(
            expected_child,
            actual_child,
            part,
            child_path,
            differences,
        ):
            return False

    return not (
        expected.tail != actual.tail
        and not _append_difference(
            differences,
            part,
            f"{path}/tail()",
            expected.tail,
            actual.tail,
        )
    )


def _compare_xml_part(
    part: str,
    expected: bytes,
    actual: bytes,
    differences: list[Difference],
) -> None:
    """Bandingkan dua part XML dan catat perbedaan per elemen."""

    expected_root = etree.fromstring(expected)
    actual_root = etree.fromstring(actual)
    _compare_xml_element(
        expected_root,
        actual_root,
        part,
        f"/{_qualified_label(expected_root.tag)}",
        differences,
    )


def compare_parts(
    expected: dict[str, bytes],
    actual: dict[str, bytes],
) -> list[Difference]:
    """Bandingkan seluruh part dan kembalikan daftar perbedaan."""

    differences: list[Difference] = []
    for name in sorted(set(expected) | set(actual)):
        if name not in expected:
            differences.append(Difference(name, "(part)", "<tidak ada>", "ada"))
            continue
        if name not in actual:
            differences.append(Difference(name, "(part)", "ada", "<tidak ada>"))
            continue

        expected_data = expected[name]
        actual_data = actual[name]
        try:
            expected_canonical = _canonical(name, expected_data)
            actual_canonical = _canonical(name, actual_data)
        except etree.XMLSyntaxError as error:
            differences.append(Difference(name, "(xml)", "valid", f"tidak valid: {error}"))
            continue
        if expected_canonical == actual_canonical:
            continue

        if _is_xml_part(name):
            _compare_xml_part(
                name,
                expected_data,
                actual_data,
                differences,
            )
        else:
            differences.append(
                Difference(
                    name,
                    "(byte)",
                    f"{len(expected_data)} byte",
                    f"{len(actual_data)} byte",
                )
            )
    return differences


def _run_build(base: Path, output: Path) -> subprocess.CompletedProcess[str]:
    """Jalankan build.py pada interpreter yang sama."""

    return subprocess.run(
        [
            sys.executable,
            str(BUILD_SCRIPT),
            "--base",
            str(base),
            "--out",
            str(output),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def check_reference(
    reference: Path,
    *,
    base: Path = DEFAULT_BASE,
) -> tuple[list[Difference], int]:
    """Bangun ulang reference lalu kembalikan perbedaan dan jumlah part."""

    with tempfile.TemporaryDirectory(prefix="reference-check-") as temporary:
        rebuilt = Path(temporary) / "reference.docx"
        completed = _run_build(base, rebuilt)
        if completed.returncode != 0:
            message = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(f"build ulang gagal: {message}")
        expected = _read_parts(rebuilt)
        actual = _read_parts(reference)
        return compare_parts(expected, actual), len(expected)


def main(argv: list[str] | None = None) -> int:
    """Titik masuk CLI; mengembalikan kode keluar proses."""

    parser = argparse.ArgumentParser(
        description=(
            "Bangun ulang reference lalu bandingkan per part dengan C14N; timestamp ZIP diabaikan."
        ),
    )
    parser.add_argument(
        "reference",
        nargs="?",
        type=Path,
        default=DEFAULT_REFERENCE,
        help="reference.docx yang diperiksa",
    )
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE)
    arguments = parser.parse_args(argv)

    if not arguments.reference.is_file():
        print(
            f"check_ref: reference tidak ditemukan: {arguments.reference}",
            file=sys.stderr,
        )
        return 2

    try:
        differences, part_count = check_reference(
            arguments.reference,
            base=arguments.base,
        )
    except RuntimeError as error:
        print(f"check_ref: {error}", file=sys.stderr)
        return 2

    if not differences:
        print(f"OK: {part_count} part identik (C14N); timestamp ZIP diabaikan.")
        return 0

    for difference in differences:
        print(
            f"BEDA {difference.part}: {difference.location}: "
            f"{difference.expected} -> {difference.actual}"
        )
    changed_parts = sorted({difference.part for difference in differences})
    print(f"BEDA: {len(changed_parts)} part, {len(differences)} elemen.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
