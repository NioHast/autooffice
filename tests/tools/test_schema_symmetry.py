"""Tes checker simetri kunci schema konfigurasi DOCX generasi baru."""

import json
from pathlib import Path

import pytest

from tools.quality import check_schema_symmetry

SCHEMA_SOURCE = """from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentConfig:
    alpha: str = "a"
    beta: str = "b"
"""

METADATA_SCHEMA_SOURCE = """from dataclasses import dataclass

CONFIG_KEYS = frozenset({"alpha", "beta"})
METADATA_KEYS = frozenset({"format"})
ALLOWED_FRONT_MATTER_KEYS = CONFIG_KEYS | METADATA_KEYS


@dataclass(frozen=True)
class DocumentConfig:
    alpha: str = "a"
    beta: str = "b"
"""


def _write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _repo(root: Path, source: str, schema: str = SCHEMA_SOURCE) -> Path:
    _write(root, "src/autooffice/docx_next/config/schema.py", schema)
    _write(root, "src/autooffice/docx_next/engine/pipeline.py", source)
    return root


def _pairs(result: check_schema_symmetry.Result) -> list[tuple[str, str]]:
    return [(item.kind, item.key) for item in result.findings]


def test_dead_key_is_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(
        tmp_path,
        "from .config.schema import DocumentConfig, validate_front_matter\n\n\n"
        "def load(front_matter: dict[str, object]) -> str:\n"
        "    config: DocumentConfig = validate_front_matter(front_matter)\n"
        "    return config.alpha\n",
    )

    result = check_schema_symmetry.check(root)
    code = check_schema_symmetry.main([str(root)])

    assert result.schema_keys == ("alpha", "beta")
    assert result.read_keys == ("alpha",)
    assert _pairs(result) == [("dead-key", "beta")]
    assert code == 1
    assert "[dead-key] beta" in capsys.readouterr().out


def test_undeclared_key_is_reported(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "from .config.schema import DocumentConfig, validate_front_matter\n\n\n"
        "def load(front_matter: dict[str, object]) -> tuple[str, str]:\n"
        "    config: DocumentConfig = validate_front_matter(front_matter)\n"
        "    return config.alpha, str(front_matter.get('gamma', ''))\n\n\n"
        "def extra(front_matter: dict[str, object]) -> str:\n"
        "    return str(front_matter['beta'])\n",
    )

    result = check_schema_symmetry.check(root)

    assert result.read_keys == ("alpha", "beta", "gamma")
    assert _pairs(result) == [("undeclared-key", "gamma")]
    assert result.findings[0].locations == ("src/autooffice/docx_next/engine/pipeline.py:6 (get)",)


def test_allowlist_suppresses_findings(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "from .config.schema import DocumentConfig, validate_front_matter\n\n\n"
        "def load(front_matter: dict[str, object]) -> str:\n"
        "    config: DocumentConfig = validate_front_matter(front_matter)\n"
        "    return str(front_matter.get('gamma', config.alpha))\n",
    )
    allowlist = (
        check_schema_symmetry.AllowEntry("beta", "dead-key", "dibaca lewat helper"),
        check_schema_symmetry.AllowEntry("gamma", "undeclared-key", "kunci turunan"),
    )

    result = check_schema_symmetry.check(root, allowlist=allowlist)

    assert result.clean is True
    assert result.findings == ()
    assert result.allowed == allowlist


def test_allowlist_only_matches_same_direction(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "from .config.schema import DocumentConfig, validate_front_matter\n\n\n"
        "def load(front_matter: dict[str, object]) -> str:\n"
        "    config: DocumentConfig = validate_front_matter(front_matter)\n"
        "    return str(front_matter.get('gamma', config.alpha))\n",
    )
    allowlist = (check_schema_symmetry.AllowEntry("beta", "undeclared-key", "arah salah"),)

    result = check_schema_symmetry.check(root, allowlist=allowlist)

    assert result.allowed == ()
    assert _pairs(result) == [("dead-key", "beta"), ("undeclared-key", "gamma")]


def test_symmetric_schema_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(
        tmp_path,
        "from .config.schema import DocumentConfig, validate_front_matter\n\n\n"
        "def load(front_matter: dict[str, object]) -> tuple[str, str]:\n"
        "    config: DocumentConfig = validate_front_matter(front_matter)\n"
        "    return config.alpha, str(front_matter.get('beta', ''))\n",
    )

    result = check_schema_symmetry.check(root)
    code = check_schema_symmetry.main([str(root)])

    assert result.clean is True
    assert result.findings == ()
    assert code == 0
    assert "Temuan: 0" in capsys.readouterr().out


def test_all_read_patterns_are_recognized(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "src/autooffice/docx_next/config/schema.py",
        """from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentConfig:
    alpha: str = "a"
    beta: str = "b"
    gamma: str = "g"
    delta: str = "d"
""",
    )
    _write(
        tmp_path,
        "src/autooffice/docx_next/engine/pipeline.py",
        "from .config.schema import DocumentConfig, validate_front_matter\n"
        "from .filter import meta\n\n\n"
        "def load(front_matter: dict[str, object]) -> tuple[object, object, object, object]:\n"
        "    config = validate_front_matter(front_matter)\n"
        "    return (\n"
        "        config.alpha,\n"
        "        front_matter.get('beta'),\n"
        "        meta.get(front_matter, 'gamma'),\n"
        "        front_matter['delta'],\n"
        "    )\n",
    )

    result = check_schema_symmetry.check(tmp_path)

    assert result.read_keys == ("alpha", "beta", "delta", "gamma")
    assert result.findings == ()


def test_declared_metadata_key_is_not_undeclared(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "from .config.schema import DocumentConfig, validate_front_matter\n\n\n"
        "def load(front_matter: dict[str, object]) -> tuple[str, str, str]:\n"
        "    config: DocumentConfig = validate_front_matter(front_matter)\n"
        "    return config.alpha, config.beta, str(front_matter.get('format', ''))\n",
        schema=METADATA_SCHEMA_SOURCE,
    )

    result = check_schema_symmetry.check(root)

    assert result.read_keys == ("alpha", "beta", "format")
    assert result.findings == ()


def test_plain_config_argument_is_recognized_and_shadowing_is_ignored(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "def read(config) -> str:\n    return config.alpha\n",
    )
    _write(
        root,
        "src/autooffice/docx_next/engine/other.py",
        "class OtherConfig:\n"
        "    unknown = 'x'\n\n\n"
        "def unrelated(config: OtherConfig) -> str:\n"
        "    return config.unknown\n",
    )

    result = check_schema_symmetry.check(root)

    assert result.read_keys == ("alpha",)
    assert _pairs(result) == [("dead-key", "beta")]


def test_json_payload_lists_findings(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(
        tmp_path,
        "from .config.schema import DocumentConfig, validate_front_matter\n\n\n"
        "def load(front_matter: dict[str, object]) -> str:\n"
        "    config: DocumentConfig = validate_front_matter(front_matter)\n"
        "    return config.alpha\n",
    )

    code = check_schema_symmetry.main([str(root), "--json"])
    payload = json.loads(capsys.readouterr().out)

    assert code == 1
    assert payload["clean"] is False
    assert payload["schema_keys"] == ["alpha", "beta"]
    assert payload["findings"] == [
        {
            "kind": "dead-key",
            "key": "beta",
            "detail": "field DocumentConfig tidak dibaca kode engine",
            "locations": ["src/autooffice/docx_next/config/schema.py:7"],
        }
    ]


def test_missing_schema_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = check_schema_symmetry.main([str(tmp_path)])

    assert code == 2
    assert "schema tidak ditemukan" in capsys.readouterr().err
