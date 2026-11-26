"""Schema dan pembaca ``copy.yaml`` opsional untuk deck v2.

Bentuk berkas mengikuti schema ``1`` engine lama: ``schema``, ``targets``,
``rules``, dan ``allow``. Hanya tiga rule yang benar-benar dijalankan
(``banned_phrases``, ``dash``, ``sentence_length``). Nama rule heuristic lama
dikenali hanya untuk ditolak dengan ``DECK-COPY-UNSUPPORTED-RULE``; konfigurasi
rule tersebut tidak pernah menjadi no-op diam-diam.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Literal, Never, cast

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from ..errors import DECK_COPY_RULE, DECK_INPUT, DeckError

Severity = Literal["error", "warning"]
SeveritySetting = Literal["error", "warning", "off"]
Language = Literal["id", "en"]

COPY_SCHEMA_VERSION = 1
DEFAULT_MAX_WORDS = 25
RULE_NAMES: tuple[str, ...] = ("banned_phrases", "dash", "sentence_length")
UNPORTED_RULE_NAMES: tuple[str, ...] = (
    "title_case",
    "negative_parallelism",
    "contrast_pattern",
    "forced_triad",
    "one_line_closer",
    "paired_clause_label",
)
ACCEPTED_RULE_NAMES: tuple[str, ...] = RULE_NAMES
DEFAULT_SEVERITIES: Mapping[str, Severity] = MappingProxyType(
    {
        "banned_phrases": "error",
        "dash": "error",
        "sentence_length": "warning",
    }
)
_VALID_SEVERITIES = frozenset({"error", "warning", "off"})
_ROOT_FIELDS = ("schema", "targets", "rules", "allow")
_TARGET_FIELDS = ("slides", "notes", "transcript")
_EXTRA_FIELDS = ("id", "en")
_ALLOW_FIELDS = ("key", "rules", "reason")


def _unsupported_rule_message(name: str) -> str:
    """Pesan tunggal untuk rule lama yang tidak dijalankan engine v2."""
    supported = ", ".join(RULE_NAMES[:-1]) + f", dan {RULE_NAMES[-1]}"
    return f"Rule '{name}' tidak didukung engine deck v2; hanya {supported} yang didukung."


class CopyConfigError(DeckError):
    """``copy.yaml`` melanggar kontrak schema 1 atau memakai rule tak didukung."""

    def __init__(
        self,
        message: str,
        *,
        path: str = "copy.yaml",
        code: str = DECK_INPUT,
    ) -> None:
        self.message = message
        self.path = path
        super().__init__(code, message, path=path)


@dataclass(frozen=True, slots=True)
class RuleConfig:
    """Konfigurasi efektif satu rule setelah merge dengan default."""

    name: str
    severity: SeveritySetting
    enabled: bool = True
    max_words: int | None = None
    extra: Mapping[Language, tuple[str, ...]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.name in UNPORTED_RULE_NAMES:
            raise CopyConfigError(
                _unsupported_rule_message(self.name),
                path=f"rules.{self.name}",
                code=DECK_COPY_RULE,
            )
        if self.name not in ACCEPTED_RULE_NAMES:
            raise CopyConfigError(f"Rule '{self.name}' tidak dikenal.")
        if self.severity not in _VALID_SEVERITIES:
            raise CopyConfigError(f"Severity '{self.severity}' tidak valid.")
        if not isinstance(self.enabled, bool):
            raise CopyConfigError("Field 'enabled' harus boolean.")
        if self.max_words is not None and (
            isinstance(self.max_words, bool)
            or not isinstance(self.max_words, int)
            or self.max_words <= 0
        ):
            raise CopyConfigError("Field 'max_words' harus bilangan bulat positif.")
        extra = {language: tuple(phrases) for language, phrases in self.extra.items()}
        object.__setattr__(self, "extra", MappingProxyType(extra))

    @property
    def active(self) -> bool:
        """True bila rule tidak dimatikan lewat ``enabled`` atau ``severity``."""
        return self.enabled and self.severity != "off"

    @property
    def diagnostic_severity(self) -> Severity | None:
        """Severity efektif untuk diagnostic, atau None bila rule mati."""
        if not self.active:
            return None
        return cast(Severity, self.severity)

    def extra_for(self, language: Language) -> tuple[str, ...]:
        """Frasa literal tambahan untuk satu bahasa."""
        return self.extra.get(language, ())


@dataclass(frozen=True, slots=True)
class CopyTargets:
    """Target teks yang diperiksa copy checker."""

    slides: bool = True
    notes: bool = True
    transcript: bool = True


@dataclass(frozen=True, slots=True)
class AllowEntry:
    """Satu pengecualian diagnostic dengan alasan eksplisit."""

    key: str
    rules: tuple[str, ...]
    reason: str

    def __post_init__(self) -> None:
        if not isinstance(self.key, str) or not self.key.strip():
            raise CopyConfigError("Field 'allow.key' harus string tidak kosong.")
        if not self.rules:
            raise CopyConfigError(f"Allow key '{self.key}' wajib memuat minimal satu rule.")
        for rule in self.rules:
            if rule in UNPORTED_RULE_NAMES:
                raise CopyConfigError(
                    f"Allow key '{self.key}': {_unsupported_rule_message(rule)}",
                    path=f"allow.{self.key}.rules",
                    code=DECK_COPY_RULE,
                )
            if rule not in ACCEPTED_RULE_NAMES:
                raise CopyConfigError(
                    f"Allow key '{self.key}' memakai rule '{rule}' yang tidak dikenal."
                )
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise CopyConfigError(f"Allow key '{self.key}' wajib memiliki reason.")
        object.__setattr__(self, "rules", tuple(self.rules))


def _default_rule_map() -> dict[str, RuleConfig]:
    rules: dict[str, RuleConfig] = {}
    for name in ACCEPTED_RULE_NAMES:
        max_words = DEFAULT_MAX_WORDS if name == "sentence_length" else None
        rules[name] = RuleConfig(
            name=name,
            severity=DEFAULT_SEVERITIES[name],
            max_words=max_words,
        )
    return rules


DEFAULT_RULES: Mapping[str, RuleConfig] = MappingProxyType(_default_rule_map())


@dataclass(frozen=True, slots=True)
class CopyConfig:
    """Konfigurasi copy checker yang sudah di-merge dengan default."""

    schema: int = COPY_SCHEMA_VERSION
    targets: CopyTargets = field(default_factory=CopyTargets)
    rules: Mapping[str, RuleConfig] = field(default_factory=_default_rule_map)
    allow: tuple[AllowEntry, ...] = ()

    def __post_init__(self) -> None:
        if (
            isinstance(self.schema, bool)
            or not isinstance(self.schema, int)
            or self.schema != COPY_SCHEMA_VERSION
        ):
            raise CopyConfigError(
                f"Schema copy '{self.schema}' tidak didukung; gunakan {COPY_SCHEMA_VERSION}."
            )
        merged = dict(DEFAULT_RULES)
        for name, rule in self.rules.items():
            if name not in DEFAULT_RULES:
                raise CopyConfigError(f"Rule '{name}' tidak dikenal.")
            if rule.name != name:
                raise CopyConfigError(f"Rule '{name}' memiliki nama internal '{rule.name}'.")
            merged[name] = rule
        object.__setattr__(self, "rules", MappingProxyType(merged))
        object.__setattr__(self, "allow", tuple(self.allow))

    def rule(self, name: str) -> RuleConfig:
        """Ambil konfigurasi satu rule yang sudah pasti ada."""
        try:
            return self.rules[name]
        except KeyError as error:
            raise CopyConfigError(f"Rule '{name}' tidak dikenal.") from error

    def active_rule(self, name: str) -> RuleConfig | None:
        """Ambil rule bila aktif, atau None bila dimatikan."""
        rule = self.rule(name)
        return rule if rule.active else None

    def allowed(self, key: str, rule: str) -> bool:
        """True bila allowlist menekan pasangan key dan rule ini."""
        return any(entry.key == key and rule in entry.rules for entry in self.allow)


DEFAULT_COPY_CONFIG = CopyConfig()


def normalize_language(value: object) -> Language:
    """Normalisasi BCP 47 sederhana ke ``id`` atau ``en``."""
    if not isinstance(value, str):
        raise CopyConfigError("Bahasa harus string BCP 47 sederhana.")
    primary = value.strip().replace("_", "-").split("-", 1)[0].casefold()
    if primary == "id":
        return "id"
    if primary == "en":
        return "en"
    raise CopyConfigError(f"Bahasa '{value}' tidak didukung; gunakan id atau en.")


def copy_config_path(deck_path: str | Path) -> Path:
    """Path ``copy.yaml`` di samping berkas deck."""
    return Path(deck_path).parent / "copy.yaml"


def load_copy_config_for_deck(deck_path: str | Path) -> CopyConfig:
    """Baca ``copy.yaml`` di samping deck bila ada, atau pakai default."""
    path = copy_config_path(deck_path)
    if not path.exists():
        return DEFAULT_COPY_CONFIG
    return load_copy_config(path)


def load_copy_config(
    path: str | Path | None = None,
    *,
    deck_dir: str | Path | None = None,
) -> CopyConfig:
    """Baca ``copy.yaml`` UTF-8, atau kembalikan default bila path None."""
    if path is None:
        return DEFAULT_COPY_CONFIG
    source = Path(path)
    try:
        resolved = source.resolve()
    except (OSError, RuntimeError) as error:
        raise CopyConfigError(
            f"Path copy tidak dapat di-resolve: {error}", path=str(source)
        ) from error
    if deck_dir is not None:
        root = Path(deck_dir).resolve()
        if not resolved.is_relative_to(root):
            raise CopyConfigError(
                f"Path copy harus berada di folder deck yang sama; traversal ditolak: {source}",
                path=str(source),
            )
    if not resolved.is_file():
        raise CopyConfigError(f"Berkas copy tidak ditemukan: {source}", path=str(source))
    try:
        raw = resolved.read_bytes()
    except OSError as error:
        raise CopyConfigError(
            f"Berkas copy tidak dapat dibaca: {error}", path=str(source)
        ) from error
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise CopyConfigError(f"Berkas copy harus UTF-8: {error}", path=str(source)) from error
    return loads_copy_config(text, source_name=str(source))


def loads_copy_config(text: str, *, source_name: str = "copy.yaml") -> CopyConfig:
    """Parse dan validasi satu dokumen ``copy.yaml`` dari string."""
    if not isinstance(text, str):
        raise CopyConfigError("Input copy.yaml harus string.", path=source_name)
    yaml = YAML(typ="safe")
    yaml.allow_duplicate_keys = False
    try:
        documents = list(yaml.load_all(text))
    except YAMLError as error:
        raise CopyConfigError(f"YAML tidak valid: {error}", path=source_name) from error
    if not documents:
        raise CopyConfigError("copy.yaml tidak boleh kosong.", path=source_name)
    if len(documents) != 1:
        raise CopyConfigError(
            f"copy.yaml harus berisi tepat satu dokumen YAML, bukan {len(documents)}.",
            path=source_name,
        )
    document = documents[0]
    if document is None:
        raise CopyConfigError("copy.yaml tidak boleh kosong.", path=source_name)
    mapping = _require_mapping(document, path="", context="copy.yaml", source=source_name)
    _check_fields(mapping, _ROOT_FIELDS, path="", context="copy.yaml", source=source_name)

    schema = mapping.get("schema", COPY_SCHEMA_VERSION)
    if isinstance(schema, bool) or not isinstance(schema, int):
        _fail("Field 'schema' harus bilangan bulat 1.", source=source_name, field="schema")
    if schema != COPY_SCHEMA_VERSION:
        _fail(
            f"Schema copy '{schema}' tidak didukung; gunakan {COPY_SCHEMA_VERSION}.",
            source=source_name,
            field="schema",
        )

    targets = _parse_targets(mapping.get("targets"), source=source_name)
    rules = _parse_rules(mapping.get("rules"), source=source_name)
    allow = _parse_allow(mapping.get("allow"), source=source_name)
    return CopyConfig(schema=schema, targets=targets, rules=rules, allow=allow)


def _parse_targets(value: object, *, source: str) -> CopyTargets:
    if value is None:
        return CopyTargets()
    mapping = _require_mapping(value, path="targets", context="targets", source=source)
    _check_fields(mapping, _TARGET_FIELDS, path="targets", context="targets", source=source)
    values: dict[str, bool] = {}
    for name in _TARGET_FIELDS:
        raw = mapping.get(name, True)
        if not isinstance(raw, bool):
            _fail(
                f"Field 'targets.{name}' harus boolean.",
                source=source,
                field=f"targets.{name}",
            )
        values[name] = raw
    return CopyTargets(**values)


def _parse_rules(value: object, *, source: str) -> dict[str, RuleConfig]:
    rules = _default_rule_map()
    if value is None:
        return rules
    mapping = _require_mapping(value, path="rules", context="rules", source=source)
    for name, raw in mapping.items():
        if isinstance(name, str) and name in UNPORTED_RULE_NAMES:
            _fail(
                _unsupported_rule_message(name),
                source=source,
                field=f"rules.{name}",
                code=DECK_COPY_RULE,
            )
        if not isinstance(name, str) or name not in ACCEPTED_RULE_NAMES:
            _fail(f"Rule '{name}' tidak dikenal.", source=source, field=f"rules.{name}")
        rules[name] = _parse_rule(name, raw, source=source)
    return rules


def _parse_rule(name: str, value: object, *, source: str) -> RuleConfig:
    default = DEFAULT_RULES[name]
    if value is None:
        return default
    path = ("rules", name)
    mapping = _require_mapping(
        value,
        path=_join_path(path),
        context=f"rule {name}",
        source=source,
    )
    allowed = {"severity", "enabled"}
    if name == "sentence_length":
        allowed.add("max_words")
    if name == "banned_phrases":
        allowed.add("extra")
    unknown = sorted(str(key) for key in set(mapping) - allowed)
    if unknown:
        _fail(
            f"Key {_format_keys(unknown)} tidak dikenal pada rule '{name}'.",
            source=source,
            field=_join_path(path),
        )
    return RuleConfig(
        name=name,
        severity=_rule_severity(mapping, default, source=source, path=path),
        enabled=_rule_enabled(mapping, source=source, path=path),
        max_words=_rule_max_words(mapping, name=name, source=source, path=path),
        extra=(
            _parse_extra(mapping.get("extra"), source=source) if name == "banned_phrases" else {}
        ),
    )


def _rule_severity(
    mapping: Mapping[object, object],
    default: RuleConfig,
    *,
    source: str,
    path: tuple[str, str],
) -> SeveritySetting:
    severity = mapping.get("severity", default.severity)
    if not isinstance(severity, str) or severity not in _VALID_SEVERITIES:
        _fail(
            "Field 'severity' harus error, warning, atau off.",
            source=source,
            field=_join_path((*path, "severity")),
        )
    return cast(SeveritySetting, severity)


def _rule_enabled(
    mapping: Mapping[object, object],
    *,
    source: str,
    path: tuple[str, str],
) -> bool:
    enabled = mapping.get("enabled", True)
    if not isinstance(enabled, bool):
        _fail(
            "Field 'enabled' harus boolean.",
            source=source,
            field=_join_path((*path, "enabled")),
        )
    return enabled


def _rule_max_words(
    mapping: Mapping[object, object],
    *,
    name: str,
    source: str,
    path: tuple[str, str],
) -> int | None:
    if name != "sentence_length":
        return None
    raw_max_words = mapping.get("max_words", DEFAULT_MAX_WORDS)
    if isinstance(raw_max_words, bool) or not isinstance(raw_max_words, int) or raw_max_words <= 0:
        _fail(
            "Field 'max_words' harus bilangan bulat positif.",
            source=source,
            field=_join_path((*path, "max_words")),
        )
    return raw_max_words


def _parse_extra(value: object, *, source: str) -> Mapping[Language, tuple[str, ...]]:
    if value is None:
        return {}
    path = ("rules", "banned_phrases", "extra")
    mapping = _require_mapping(value, path=_join_path(path), context="extra", source=source)
    _check_fields(mapping, _EXTRA_FIELDS, path=_join_path(path), context="extra", source=source)
    extra: dict[Language, tuple[str, ...]] = {}
    for language in _EXTRA_FIELDS:
        if language not in mapping:
            continue
        raw = mapping[language]
        if not isinstance(raw, list):
            _fail(
                f"Field 'extra.{language}' harus daftar frasa literal.",
                source=source,
                field=_join_path((*path, language)),
            )
        seen: set[str] = set()
        phrases: list[str] = []
        for index, phrase in enumerate(raw):
            if not isinstance(phrase, str) or not phrase.strip():
                _fail(
                    f"Frasa pada 'extra.{language}[{index}]' harus string tidak kosong.",
                    source=source,
                    field=_join_path((*path, language, index)),
                )
            normalized = phrase.strip()
            folded = normalized.casefold()
            if folded in seen:
                continue
            seen.add(folded)
            phrases.append(normalized)
        extra[cast(Language, language)] = tuple(phrases)
    return extra


def _parse_allow(value: object, *, source: str) -> tuple[AllowEntry, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        _fail("Field 'allow' harus daftar entri.", source=source, field="allow")
    return tuple(
        _parse_allow_entry(raw, index=index, source=source) for index, raw in enumerate(value)
    )


def _parse_allow_entry(raw: object, *, index: int, source: str) -> AllowEntry:
    path = ("allow", index)
    mapping = _require_mapping(
        raw,
        path=_join_path(path),
        context="allow",
        source=source,
    )
    _check_fields(
        mapping,
        _ALLOW_FIELDS,
        path=_join_path(path),
        context="allow",
        source=source,
    )
    key = mapping.get("key")
    if not isinstance(key, str) or not key.strip():
        _fail(
            "Field 'allow.key' harus string tidak kosong.",
            source=source,
            field=_join_path((*path, "key")),
        )
    reason = mapping.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        _fail(
            "Field 'allow.reason' wajib diisi.",
            source=source,
            field=_join_path((*path, "reason")),
        )
    return AllowEntry(
        key=key.strip(),
        rules=_allow_rules(mapping.get("rules"), path=path, source=source),
        reason=reason.strip(),
    )


def _allow_rules(
    value: object,
    *,
    path: tuple[str, int],
    source: str,
) -> tuple[str, ...]:
    if value is None:
        return tuple(RULE_NAMES)
    if not isinstance(value, list):
        _fail(
            "Field 'allow.rules' harus daftar nama rule.",
            source=source,
            field=_join_path((*path, "rules")),
        )
    rules: list[str] = []
    for rule_index, rule in enumerate(value):
        if isinstance(rule, str) and rule in UNPORTED_RULE_NAMES:
            _fail(
                _unsupported_rule_message(rule),
                source=source,
                field=_join_path((*path, "rules", rule_index)),
                code=DECK_COPY_RULE,
            )
        if not isinstance(rule, str) or rule not in ACCEPTED_RULE_NAMES:
            _fail(
                f"Rule allow '{rule}' tidak dikenal.",
                source=source,
                field=_join_path((*path, "rules", rule_index)),
            )
        if rule in rules:
            _fail(
                f"Rule allow '{rule}' duplikat.",
                source=source,
                field=_join_path((*path, "rules", rule_index)),
            )
        rules.append(rule)
    if not rules:
        _fail(
            "Field 'allow.rules' wajib memuat minimal satu rule.",
            source=source,
            field=_join_path((*path, "rules")),
        )
    return tuple(rules)


def _require_mapping(
    value: object,
    *,
    path: str,
    context: str,
    source: str,
) -> Mapping[object, object]:
    if not isinstance(value, Mapping):
        _fail(f"{context} harus mapping.", source=source, field=path)
    return value


def _check_fields(
    mapping: Mapping[object, object],
    allowed: Iterable[str],
    *,
    path: str,
    context: str,
    source: str,
) -> None:
    allowed_set = set(allowed)
    unknown = sorted(str(key) for key in mapping if key not in allowed_set)
    if unknown:
        _fail(
            f"Key {_format_keys(unknown)} tidak dikenal pada {context}.",
            source=source,
            field=path,
        )


def _join_path(parts: tuple[str | int, ...]) -> str:
    rendered = ""
    for part in parts:
        if isinstance(part, int):
            rendered += f"[{part}]"
        elif rendered:
            rendered += f".{part}"
        else:
            rendered = part
    return rendered


def _format_keys(keys: Iterable[str]) -> str:
    return ", ".join(f"'{key}'" for key in keys)


def _fail(
    message: str,
    *,
    source: str,
    field: str = "",
    code: str = DECK_INPUT,
) -> Never:
    location = source if not field else f"{source}: {field}"
    raise CopyConfigError(message, path=location, code=code)


__all__ = [
    "ACCEPTED_RULE_NAMES",
    "COPY_SCHEMA_VERSION",
    "DEFAULT_COPY_CONFIG",
    "DEFAULT_MAX_WORDS",
    "DEFAULT_RULES",
    "DEFAULT_SEVERITIES",
    "RULE_NAMES",
    "UNPORTED_RULE_NAMES",
    "AllowEntry",
    "CopyConfig",
    "CopyConfigError",
    "CopyTargets",
    "Language",
    "RuleConfig",
    "Severity",
    "SeveritySetting",
    "copy_config_path",
    "load_copy_config",
    "load_copy_config_for_deck",
    "loads_copy_config",
    "normalize_language",
]
