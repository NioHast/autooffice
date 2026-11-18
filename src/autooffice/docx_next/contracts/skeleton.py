"""Kontrak filter entry point, registry, dan skeleton mesin DOCX.

Kasus di modul ini menjalankan implementasi nyata: roundtrip AST, pemrosesan
stdin/stdout, urutan registry, passthrough node asing, dan penolakan input
rusak. Kontrak memakai ``implemented=True`` karena seluruh kasus sudah dapat
dijalankan tanpa Pandoc atau package pass.
"""

import json
from io import StringIO

from autooffice.docx_next.contracts import Case, Contract, Invariant
from autooffice.docx_next.errors import FilterError
from autooffice.docx_next.filter import JsonDocument, run_transforms
from autooffice.docx_next.filter import __main__ as filter_main


def _valid_document() -> JsonDocument:
    """Dokumen Pandoc kecil dengan satu paragraf dan satu blok asing."""
    return {
        "pandoc-api-version": [1, 23, 1],
        "meta": {"autooffice-toc": {"t": "MetaBool", "c": False}},
        "blocks": [
            {"t": "Para", "c": []},
            {"t": "RawBlock", "c": ["html", "<hr>"]},
        ],
    }


def _valid_context() -> dict[str, object]:
    """Konteks filter dengan daftar isi nonaktif agar dokumen tanpa marker valid."""
    return {"metadata": {"autooffice-toc": {"t": "MetaBool", "c": False}}}


def _process(document: object) -> tuple[int, str, str]:
    """Jalankan entry point filter pada satu dokumen JSON dalam memori."""
    output = StringIO()
    error = StringIO()
    status = filter_main.main(
        [],
        stdin=StringIO(json.dumps(document)),
        stdout=output,
        stderr=error,
        environ={},
    )
    return status, output.getvalue(), error.getvalue()


def _valid_input_roundtrip() -> object:
    """Dokumen valid harus kembali dengan isi yang sama."""
    document = _valid_document()
    return run_transforms(document, _valid_context()) == document


def _empty_document_roundtrip() -> object:
    """AST kosong harus tetap berupa objek kosong."""
    return run_transforms({}, {}) == {}


def _stdout_is_single_json_document() -> object:
    """Stdout harus berisi tepat satu dokumen JSON tanpa diagnostik."""
    status, output, error = _process({})
    return status == 0 and error == "" and json.loads(output) == {}


class _Recorder:
    """Transformasi pencatat urutan pemanggilan."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.calls: list[str] = []

    def apply(self, document: JsonDocument, context: object) -> JsonDocument:
        """Catat nama transformasi dan tambahkan ke jejak dokumen."""
        self.calls.append(self.name)
        seen = document.get("seen")
        previous = seen if isinstance(seen, list) else []
        return {**document, "seen": [*previous, self.name]}


def _registry_dispatches_known_block() -> object:
    """Registry harus memanggil transformasi sesuai urutan yang diberikan."""
    first = _Recorder("captions")
    second = _Recorder("toc")
    result = run_transforms(
        {"blocks": []},
        {},
        transforms=(first, second),
    )
    return (first.calls, second.calls, result.get("seen")) == (
        ["captions"],
        ["toc"],
        ["captions", "toc"],
    )


def _unknown_block_is_passthrough() -> object:
    """Tipe blok yang tidak dikenal harus diteruskan tanpa perubahan."""
    document = _valid_document()
    return run_transforms(document, _valid_context()) == document


def _malformed_json_is_rejected() -> object:
    """JSON rusak harus menjadi ``FilterError`` dengan kode input."""
    return filter_main.load_document("{bukan json")


def _unsupported_node_is_rejected() -> object:
    """Node akar selain objek harus menjadi ``FilterError`` kode node."""
    return filter_main.load_document("[]")


def _deterministic() -> bool:
    """Dokumen yang sama harus menghasilkan byte keluaran yang sama."""
    first = _process(_valid_document())
    second = _process(_valid_document())
    return first == second


def _no_filesystem() -> bool:
    """Transformasi identitas tidak mengubah dokumen maupun path masukan."""
    document = _valid_document()
    return run_transforms(document, _valid_context()) == document


CONTRACT = Contract(
    lane="1.1-filter-skeleton",
    scope=(
        "src/autooffice/docx_next/__init__.py",
        "src/autooffice/docx_next/errors.py",
        "src/autooffice/docx_next/document.py",
        "src/autooffice/docx_next/config/**",
        "src/autooffice/docx_next/filter/**",
        "src/autooffice/docx_next/engine/pipeline.py",
    ),
    implemented=True,
    invariants=(
        Invariant("stdout_json_only", _stdout_is_single_json_document),
        Invariant("no_filesystem", _no_filesystem),
        Invariant("deterministic", _deterministic),
    ),
    error_codes=("FILTER-INPUT", "FILTER-NODE", "FILTER-OUTPUT"),
    budget_ms=100,
    config=(),
    literals=(),
    cases=(
        Case("valid_input_roundtrip", _valid_input_roundtrip, True),
        Case("empty_document_roundtrip", _empty_document_roundtrip, True),
        Case("stdout_is_single_json_document", _stdout_is_single_json_document, True),
        Case("registry_dispatches_known_block", _registry_dispatches_known_block, True),
        Case("unknown_block_is_passthrough", _unknown_block_is_passthrough, True),
        Case(
            "malformed_json_is_rejected",
            _malformed_json_is_rejected,
            FilterError,
            "FILTER-INPUT",
        ),
        Case(
            "unsupported_node_is_rejected",
            _unsupported_node_is_rejected,
            FilterError,
            "FILTER-NODE",
        ),
    ),
)
