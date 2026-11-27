"""Tes entry point filter, registry, dan penanganan error JSON."""

import json
from io import StringIO
from typing import Any

import pytest

from autooffice.docx.errors import FilterError
from autooffice.docx.filter import TRANSFORMS, run_transforms
from autooffice.docx.filter import __main__ as filter_main


class _Recorder:
    """Transformasi yang mencatat urutan pemanggilan."""

    def __init__(self, name: str, calls: list[str]) -> None:
        self.name = name
        self.calls = calls

    def apply(self, document: dict[str, Any], context: object) -> dict[str, Any]:
        """Catat nama transformasi lalu teruskan dokumen."""
        self.calls.append(self.name)
        return document


def _process(
    text: str,
    *,
    environ: dict[str, str] | None = None,
) -> tuple[int, str, str]:
    """Jalankan entry point filter pada teks masukan dalam memori."""
    output = StringIO()
    error = StringIO()
    status = filter_main.main(
        [],
        stdin=StringIO(text),
        stdout=output,
        stderr=error,
        environ=environ,
    )
    return status, output.getvalue(), error.getvalue()


def test_empty_ast_writes_single_json_document() -> None:
    status, output, error = _process("{}")

    assert status == 0
    assert error == ""
    assert json.loads(output) == {}


def test_pandoc_document_roundtrips_unchanged() -> None:
    document = {
        "pandoc-api-version": [1, 23, 1],
        "meta": {
            "title": {"t": "MetaString", "c": "Contoh"},
            "autooffice-toc": {"t": "MetaBool", "c": False},
        },
        "blocks": [{"t": "Para", "c": [{"t": "Str", "c": "Halo"}]}],
    }

    status, output, error = _process(json.dumps(document))

    assert status == 0
    assert error == ""
    assert json.loads(output) == document


def test_malformed_json_exits_two_and_reports_code() -> None:
    status, output, error = _process("{bukan json")

    assert status == 2
    assert output == ""
    assert "FILTER-INPUT" in error


def test_failure_paths_exit_two_and_leave_stdout_empty() -> None:
    cases = (("{bukan json", "FILTER-INPUT"), ("[]", "FILTER-NODE"))

    for payload, code in cases:
        status, output, error = _process(payload)

        assert status == 2
        assert output == ""
        assert code in error


class _UnreadableInput:
    """Stdin yang gagal dibaca."""

    def read(self) -> str:
        raise OSError("pipe putus")


def test_unreadable_stdin_exits_two() -> None:
    output = StringIO()
    error = StringIO()

    status = filter_main.main([], stdin=_UnreadableInput(), stdout=output, stderr=error)

    assert status == 2
    assert output.getvalue() == ""
    assert "FILTER-INPUT" in error.getvalue()


def test_transform_error_exits_two(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(document: dict[str, Any], context: object) -> dict[str, Any]:
        raise FilterError("CAPTION-CONFIG", "label caption wajib diisi")

    monkeypatch.setattr(filter_main, "run_transforms", fail)

    status, output, error = _process("{}")

    assert status == 2
    assert output == ""
    assert "CAPTION-CONFIG" in error


def test_non_object_root_is_rejected_as_node_error() -> None:
    status, output, error = _process("[]")

    assert status == 2
    assert output == ""
    assert "FILTER-NODE" in error


def test_load_document_reuses_filter_error_codes() -> None:
    with pytest.raises(FilterError, match="FILTER-INPUT"):
        filter_main.load_document("{")
    with pytest.raises(FilterError, match="FILTER-NODE"):
        filter_main.load_document("3")


def test_registry_runs_transforms_in_declared_order() -> None:
    calls: list[str] = []
    transforms = (_Recorder("captions", calls), _Recorder("toc", calls))

    run_transforms({"blocks": []}, {}, transforms=transforms)

    assert calls == ["captions", "toc"]


def test_default_transforms_keep_canonical_order() -> None:
    assert [transform.name for transform in TRANSFORMS] == [
        "captions",
        "tables",
        "toc",
        "equations",
        "lists",
        "terms",
        "frontmatter",
    ]


def test_context_contains_metadata_and_prefixed_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_run(document: dict[str, Any], context: object) -> dict[str, Any]:
        captured.update(context if isinstance(context, dict) else {})
        return document

    monkeypatch.setattr(filter_main, "run_transforms", fake_run)
    status, _, error = _process(
        json.dumps({"meta": {"title": "Contoh"}}),
        environ={"AUTOOFFICE_MODE": "test", "OTHER": "abaikan"},
    )

    assert status == 0
    assert error == ""
    assert captured["metadata"] == {"title": "Contoh"}
    assert captured["environment"] == {"AUTOOFFICE_MODE": "test"}
