#!/usr/bin/env python3
"""Pemeriksa simetri kunci schema konfigurasi DOCX generasi baru.

Checker membaca field ``DocumentConfig`` dari ``config/schema.py`` lewat AST,
lalu membandingkannya dengan kunci yang benar-benar dibaca kode engine. Kunci
dianggap dibaca bila muncul pada salah satu bentuk berikut:

- atribut objek konfigurasi, misalnya ``config.captions``;
- ``.get("<kunci>")`` pada mapping front matter;
- ``meta.get(<metadata>, "<kunci>")`` pada helper metadata;
- subskrip ``["<kunci>"]`` pada mapping front matter.

Analisis sengaja konservatif: hanya nama yang jelas merujuk ke
``DocumentConfig`` atau mapping front matter yang dihitung, sehingga kunci
struktural Pandoc seperti ``t`` dan ``c`` tidak pernah dilaporkan. Kunci yang
sah tetapi tidak terdeteksi otomatis dapat dikecualikan lewat allowlist
eksplisit yang menyebut kunci, arah temuan, dan alasan. ``titles`` dikecualikan
karena hanya divalidasi untuk fail-fast; nilainya dibaca filter dari metadata
Pandoc, bukan dari ``DocumentConfig``.

Pemakaian:
    python tools/quality/check_schema_symmetry.py [akar-repo]
    python tools/quality/check_schema_symmetry.py --json

Kode keluar 0 bila simetris, 1 bila ada dead-key atau undeclared-key, dan 2
bila schema atau berkas engine tidak dapat dibaca. Skrip tidak mengakses
jaringan dan tidak menulis berkas.
"""

import argparse
import ast
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_FILE = Path("src/autooffice/docx_next/config/schema.py")
ENGINE_DIRECTORY = Path("src/autooffice/docx_next")
CONFIG_CLASS = "DocumentConfig"
CONFIG_FACTORIES = frozenset({"DocumentConfig", "validate_config", "validate_front_matter"})
CONFIG_NAMES = frozenset({"config"})
CONFIG_KEY_SETS = frozenset({"ALLOWED_FRONT_MATTER_KEYS", "CONFIG_KEYS", "METADATA_KEYS"})
FRONT_MATTER_NAMES = frozenset({"front_matter", "frontmatter"})
META_MODULE = "meta"
KEY_SET_CALLS = frozenset({"frozenset", "set"})
DEAD_KEY = "dead-key"
UNDECLARED_KEY = "undeclared-key"
ANY_KIND = "any"


class CheckError(Exception):
    """Schema atau berkas engine tidak dapat dibaca atau diparse."""


@dataclass(frozen=True)
class AllowEntry:
    """Pengecualian eksplisit untuk satu kunci dan arah temuan."""

    key: str
    kind: str
    reason: str


@dataclass(frozen=True)
class Reference:
    """Satu pembacaan kunci konfigurasi di kode engine."""

    key: str
    file: str
    line: int
    pattern: str


@dataclass(frozen=True)
class Finding:
    """Satu asimetri antara schema dan pembacaan kode engine."""

    kind: str
    key: str
    detail: str
    locations: tuple[str, ...] = ()

    def __str__(self) -> str:
        location = f" ({', '.join(self.locations)})" if self.locations else ""
        return f"[{self.kind}] {self.key}: {self.detail}{location}"


@dataclass(frozen=True)
class Result:
    """Ringkasan hasil pemeriksaan simetri schema."""

    schema_keys: tuple[str, ...]
    declared_keys: tuple[str, ...]
    read_keys: tuple[str, ...]
    file_count: int
    findings: tuple[Finding, ...]
    allowed: tuple[AllowEntry, ...] = ()

    @property
    def clean(self) -> bool:
        """True bila tidak ada temuan yang tersisa."""
        return not self.findings


DEFAULT_ALLOWLIST: tuple[AllowEntry, ...] = (
    AllowEntry(
        "titles",
        DEAD_KEY,
        "divalidasi untuk fail-fast; nilai lewat metadata Pandoc",
    ),
)


def _parse(path: Path, display: str) -> ast.Module:
    """Baca dan parse satu berkas Python dengan pesan error yang stabil."""
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CheckError(f"{display}: berkas tidak dapat dibaca: {exc}") from exc
    try:
        return ast.parse(source, filename=display)
    except SyntaxError as exc:
        raise CheckError(f"{display}: berkas tidak dapat diparse: {exc.msg}") from exc


def _terminal_name(node: ast.AST | None) -> str | None:
    """Kembalikan nama akhir Name, Attribute, atau annotation teks."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.rsplit(".", 1)[-1]
    return None


def _document_config_fields(tree: ast.Module) -> dict[str, int]:
    """Kumpulkan field ``DocumentConfig`` beserta nomor barisnya."""
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != CONFIG_CLASS:
            continue
        fields: dict[str, int] = {}
        for statement in node.body:
            if not isinstance(statement, ast.AnnAssign):
                continue
            if not isinstance(statement.target, ast.Name):
                continue
            fields[statement.target.id] = statement.lineno
        return fields
    raise CheckError(f"{SCHEMA_FILE.as_posix()}: kelas {CONFIG_CLASS} tidak ditemukan")


def _module_expressions(tree: ast.Module) -> dict[str, ast.expr]:
    """Peta nama level modul ke ekspresi nilai yang diberikan."""
    expressions: dict[str, ast.expr] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    expressions[target.id] = node.value
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.value is not None
        ):
            expressions[node.target.id] = node.value
    return expressions


def _constant_keys(node: ast.Constant) -> frozenset[str]:
    """Kunci dari satu konstanta string."""
    return frozenset({node.value}) if isinstance(node.value, str) else frozenset()


def _collection_keys(
    node: ast.Set | ast.Tuple | ast.List,
    expressions: dict[str, ast.expr],
    seen: frozenset[str],
) -> frozenset[str]:
    """Gabungkan kunci dari elemen koleksi literal."""
    keys: set[str] = set()
    for element in node.elts:
        keys.update(_literal_keys(element, expressions, seen))
    return frozenset(keys)


def _union_keys(
    node: ast.BinOp,
    expressions: dict[str, ast.expr],
    seen: frozenset[str],
) -> frozenset[str]:
    """Gabungkan dua ekspresi himpunan kunci."""
    left = _literal_keys(node.left, expressions, seen)
    right = _literal_keys(node.right, expressions, seen)
    return left | right


def _call_keys(
    node: ast.Call,
    expressions: dict[str, ast.expr],
    seen: frozenset[str],
) -> frozenset[str]:
    """Urai argumen pemanggilan ``frozenset`` atau ``set``."""
    if not isinstance(node.func, ast.Name) or node.func.id not in KEY_SET_CALLS:
        return frozenset()
    if not node.args:
        return frozenset()
    return _literal_keys(node.args[0], expressions, seen)


def _name_keys(
    node: ast.Name,
    expressions: dict[str, ast.expr],
    seen: frozenset[str],
) -> frozenset[str]:
    """Urai nama level modul yang merujuk ke himpunan kunci literal."""
    value = expressions.get(node.id) if node.id not in seen else None
    if value is None:
        return frozenset()
    return _literal_keys(value, expressions, seen | {node.id})


def _literal_keys(
    node: ast.expr | None,
    expressions: dict[str, ast.expr],
    seen: frozenset[str] = frozenset(),
) -> frozenset[str]:
    """Urai himpunan literal kunci dari ekspresi module-level secara konservatif."""
    if isinstance(node, ast.Constant):
        return _constant_keys(node)
    if isinstance(node, ast.Set | ast.Tuple | ast.List):
        return _collection_keys(node, expressions, seen)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _union_keys(node, expressions, seen)
    if isinstance(node, ast.Call):
        return _call_keys(node, expressions, seen)
    if isinstance(node, ast.Name):
        return _name_keys(node, expressions, seen)
    return frozenset()


def _declared_keys(tree: ast.Module, schema_keys: frozenset[str]) -> frozenset[str]:
    """Gabungkan field schema dengan himpunan kunci front matter yang dideklarasikan."""
    declared: set[str] = set(schema_keys)
    expressions = _module_expressions(tree)
    for name in CONFIG_KEY_SETS:
        expression = expressions.get(name)
        if expression is not None:
            declared.update(_literal_keys(expression, expressions, frozenset({name})))
    return frozenset(declared)


def _factory_call(node: ast.expr | None) -> bool:
    """True bila ekspresi memanggil konstruktor atau validator DocumentConfig."""
    return isinstance(node, ast.Call) and _terminal_name(node.func) in CONFIG_FACTORIES


def _argument_bindings(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    names: set[str],
    shadowed: set[str],
) -> None:
    """Catat nama parameter yang dianotasi DocumentConfig atau tipe lain."""
    arguments = (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)
    for argument in arguments:
        if argument.annotation is None:
            continue
        if _terminal_name(argument.annotation) == CONFIG_CLASS:
            names.add(argument.arg)
        else:
            shadowed.add(argument.arg)


def _annassign_binding(node: ast.AnnAssign, names: set[str], shadowed: set[str]) -> None:
    """Catat binding dari assignment beranotasi."""
    if not isinstance(node.target, ast.Name):
        return
    if _terminal_name(node.annotation) == CONFIG_CLASS:
        names.add(node.target.id)
    elif node.annotation is not None:
        shadowed.add(node.target.id)
    if _factory_call(node.value):
        names.add(node.target.id)
    elif node.value is not None:
        shadowed.add(node.target.id)


def _assign_binding(node: ast.Assign, names: set[str], shadowed: set[str]) -> None:
    """Catat binding dari assignment biasa."""
    targets = {target.id for target in node.targets if isinstance(target, ast.Name)}
    if _factory_call(node.value):
        names.update(targets)
    else:
        shadowed.update(targets)


def _config_bindings(tree: ast.Module) -> frozenset[str]:
    """Kumpulkan nama lokal yang jelas atau lazim terikat ke ``DocumentConfig``."""
    names: set[str] = set(CONFIG_NAMES)
    shadowed: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            _argument_bindings(node, names, shadowed)
        elif isinstance(node, ast.AnnAssign):
            _annassign_binding(node, names, shadowed)
        elif isinstance(node, ast.Assign):
            _assign_binding(node, names, shadowed)
    return frozenset(names - shadowed)


def _meta_names(tree: ast.Module) -> frozenset[str]:
    """Kumpulkan nama lokal yang merujuk ke modul helper ``meta``."""
    names = {META_MODULE}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == META_MODULE:
                    names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == META_MODULE or alias.name.endswith(f".{META_MODULE}"):
                    names.add(alias.asname or alias.name.rsplit(".", 1)[-1])
    return frozenset(names)


def _receiver_name(node: ast.expr) -> str | None:
    """Nama akhir penerima pemanggilan atau subskrip."""
    return _terminal_name(node)


def _literal_argument(call: ast.Call, position: int, keyword: str) -> str | None:
    """Ambil argumen string literal berdasarkan posisi atau nama keyword."""
    value: ast.expr | None = call.args[position] if len(call.args) > position else None
    for item in call.keywords:
        if item.arg == keyword:
            value = item.value
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return value.value
    return None


def _literal_slice(node: ast.expr) -> str | None:
    """Ambil kunci string literal dari slice subskrip."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


@dataclass(frozen=True)
class _ScanContext:
    """Nama dan node yang relevan selama satu berkas engine dipindai."""

    config_names: frozenset[str]
    mapping_names: frozenset[str]
    meta_names: frozenset[str]
    call_targets: frozenset[int]


def _call_reference(node: ast.Call, context: _ScanContext, display: str) -> Reference | None:
    """Baca kunci dari pemanggilan ``get`` pada mapping atau helper meta."""
    if not isinstance(node.func, ast.Attribute) or node.func.attr != "get":
        return None
    receiver = _receiver_name(node.func.value)
    if receiver in context.mapping_names:
        key = _literal_argument(node, 0, "key")
        return Reference(key, display, node.lineno, "get") if key is not None else None
    if receiver in context.meta_names:
        key = _literal_argument(node, 1, "key")
        return Reference(key, display, node.lineno, "meta-get") if key is not None else None
    return None


def _subscript_reference(
    node: ast.Subscript, context: _ScanContext, display: str
) -> Reference | None:
    """Baca kunci dari subskrip mapping front matter."""
    if not isinstance(node.ctx, ast.Load):
        return None
    if _receiver_name(node.value) not in context.mapping_names:
        return None
    key = _literal_slice(node.slice)
    return Reference(key, display, node.lineno, "subscript") if key is not None else None


def _attribute_reference(
    node: ast.Attribute, context: _ScanContext, display: str
) -> Reference | None:
    """Baca field dari objek yang terikat ke DocumentConfig."""
    if not isinstance(node.ctx, ast.Load):
        return None
    if id(node) in context.call_targets or node.attr.startswith("_"):
        return None
    if _receiver_name(node.value) not in context.config_names:
        return None
    return Reference(node.attr, display, node.lineno, "config-attribute")


def _node_reference(node: ast.AST, context: _ScanContext, display: str) -> Reference | None:
    """Kembalikan satu referensi kunci bila node cocok dengan pola yang dikenal."""
    if isinstance(node, ast.Call):
        return _call_reference(node, context, display)
    if isinstance(node, ast.Subscript):
        return _subscript_reference(node, context, display)
    if isinstance(node, ast.Attribute):
        return _attribute_reference(node, context, display)
    return None


def _scan_tree(tree: ast.Module, display: str) -> list[Reference]:
    """Kumpulkan seluruh pembacaan kunci konfigurasi pada satu berkas engine."""
    config_names = _config_bindings(tree)
    context = _ScanContext(
        config_names=config_names,
        mapping_names=FRONT_MATTER_NAMES | config_names,
        meta_names=_meta_names(tree),
        call_targets=frozenset(
            id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)
        ),
    )
    references: list[Reference] = []
    for node in ast.walk(tree):
        reference = _node_reference(node, context, display)
        if reference is not None:
            references.append(reference)
    return references


def _engine_files(root: Path, schema_path: Path) -> tuple[Path, ...]:
    """Berkas Python engine yang diperiksa, tanpa schema dan duplikat."""
    directory = root / ENGINE_DIRECTORY
    if not directory.is_dir():
        raise CheckError(f"direktori engine tidak ditemukan: {ENGINE_DIRECTORY.as_posix()}")
    schema_resolved = schema_path.resolve()
    return tuple(
        path
        for path in sorted(directory.rglob("*.py"), key=lambda item: item.as_posix())
        if path.is_file() and path.resolve() != schema_resolved
    )


def _deduplicate(references: Sequence[Reference]) -> tuple[Reference, ...]:
    """Buang referensi ganda tanpa mengubah urutan deterministik."""
    unique: dict[tuple[str, int, str, str], Reference] = {}
    for item in references:
        unique.setdefault((item.file, item.line, item.pattern, item.key), item)
    return tuple(unique.values())


def _allowed(allowlist: Sequence[AllowEntry], key: str, kind: str) -> AllowEntry | None:
    """Cari entri allowlist yang menutup satu temuan."""
    for entry in allowlist:
        if entry.key == key and entry.kind in {kind, ANY_KIND}:
            return entry
    return None


def _findings(
    fields: dict[str, int],
    declared: frozenset[str],
    references: Sequence[Reference],
    allowlist: Sequence[AllowEntry],
) -> tuple[tuple[Finding, ...], tuple[AllowEntry, ...]]:
    """Hitung dead-key dan undeclared-key, lalu terapkan allowlist."""
    grouped: dict[str, list[Reference]] = {}
    for item in references:
        grouped.setdefault(item.key, []).append(item)
    findings: list[Finding] = []
    allowed: list[AllowEntry] = []
    for key in sorted(fields):
        if key in grouped:
            continue
        entry = _allowed(allowlist, key, DEAD_KEY)
        if entry is not None:
            allowed.append(entry)
            continue
        findings.append(
            Finding(
                DEAD_KEY,
                key,
                "field DocumentConfig tidak dibaca kode engine",
                (f"{SCHEMA_FILE.as_posix()}:{fields[key]}",),
            )
        )
    for key in sorted(grouped):
        if key in declared:
            continue
        entry = _allowed(allowlist, key, UNDECLARED_KEY)
        if entry is not None:
            allowed.append(entry)
            continue
        locations = tuple(f"{item.file}:{item.line} ({item.pattern})" for item in grouped[key])
        findings.append(
            Finding(
                UNDECLARED_KEY,
                key,
                "dibaca kode engine tetapi tidak dideklarasikan di schema",
                locations,
            )
        )
    return tuple(findings), tuple(allowed)


def check(
    root: Path = REPO_ROOT,
    allowlist: Sequence[AllowEntry] = DEFAULT_ALLOWLIST,
) -> Result:
    """Periksa simetri schema dan pembacaan kunci engine di bawah akar repo."""
    root = root.resolve()
    schema_path = root / SCHEMA_FILE
    if not schema_path.is_file():
        raise CheckError(f"schema tidak ditemukan: {SCHEMA_FILE.as_posix()}")
    schema_tree = _parse(schema_path, SCHEMA_FILE.as_posix())
    fields = _document_config_fields(schema_tree)
    schema_keys = frozenset(fields)
    declared = _declared_keys(schema_tree, schema_keys)
    files = _engine_files(root, schema_path)
    references: list[Reference] = []
    for path in files:
        display = path.relative_to(root).as_posix()
        references.extend(_scan_tree(_parse(path, display), display))
    unique = _deduplicate(references)
    findings, allowed = _findings(fields, declared, unique, allowlist)
    return Result(
        schema_keys=tuple(sorted(schema_keys)),
        declared_keys=tuple(sorted(declared)),
        read_keys=tuple(sorted({item.key for item in unique})),
        file_count=len(files),
        findings=findings,
        allowed=allowed,
    )


def _payload(result: Result) -> dict[str, object]:
    """Susun hasil checker sebagai objek JSON."""
    return {
        "schema_file": SCHEMA_FILE.as_posix(),
        "engine_directory": ENGINE_DIRECTORY.as_posix(),
        "file_count": result.file_count,
        "schema_keys": list(result.schema_keys),
        "declared_keys": list(result.declared_keys),
        "read_keys": list(result.read_keys),
        "clean": result.clean,
        "findings": [
            {
                "kind": item.kind,
                "key": item.key,
                "detail": item.detail,
                "locations": list(item.locations),
            }
            for item in result.findings
        ],
        "allowlisted": [
            {"key": entry.key, "kind": entry.kind, "reason": entry.reason}
            for entry in result.allowed
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser pemeriksa simetri schema."""
    parser = argparse.ArgumentParser(
        prog="check_schema_symmetry.py",
        description="Periksa simetri kunci schema konfigurasi DOCX generasi baru.",
    )
    parser.add_argument("root", nargs="?", type=Path, default=REPO_ROOT, help="akar repo")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Cetak hasil sebagai JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan checker dan kembalikan kode keluar 0, 1, atau 2."""
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"akar repo tidak ditemukan: {root}", file=sys.stderr)
        return 2
    try:
        result = check(root)
    except CheckError as exc:
        print(f"check_schema_symmetry: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(_payload(result), ensure_ascii=False, sort_keys=True))
    else:
        print(f"Berkas engine: {result.file_count}")
        print(f"Kunci schema: {len(result.schema_keys)}")
        print(f"Kunci dideklarasikan: {len(result.declared_keys)}")
        print(f"Kunci terbaca: {len(result.read_keys)}")
        print(f"Temuan: {len(result.findings)}")
        for item in result.findings:
            print(f"- {item}")
    return 1 if result.findings else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(main(sys.argv[1:]))
