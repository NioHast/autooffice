"""Tes checker baseline demo deck v2."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from tools.quality import check_deck_corpus


@dataclass(frozen=True)
class _FakeBuild:
    """Hasil build palsu dengan atribut yang dibaca checker."""

    output: Path
    warnings: tuple[str, ...] = ()
    slide_count: int = 26
    theme: str = "indigo"


def _builder(
    payloads: tuple[bytes, ...],
    *,
    slide_count: int = 26,
    slide_counts: tuple[int, ...] | None = None,
    theme: str = "indigo",
    warnings: tuple[str, ...] = (),
) -> tuple[check_deck_corpus.BuildCallable, list[Path]]:
    """Bangun callable build yang menulis payload sesuai urutan panggilan."""
    calls: list[Path] = []

    def build(source: Path, output: Path) -> _FakeBuild:
        del source
        index = len(calls)
        calls.append(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payloads[index])
        return _FakeBuild(
            output=output,
            warnings=warnings,
            slide_count=slide_count if slide_counts is None else slide_counts[index],
            theme=theme,
        )

    return build, calls


def _artifact(
    *,
    sha256: str,
    slides: int = 26,
    theme: str = "indigo",
    source: str = "examples/demo-deck/deck.yaml",
) -> dict[str, object]:
    """Entri baseline satu artefak."""
    return {"source": source, "sha256": sha256, "slides": slides, "theme": theme}


def _write_baseline(tmp_path: Path, artifacts: dict[str, object]) -> Path:
    """Tulis baseline bentuk daftar artefak."""
    path = tmp_path / "deck-baseline.json"
    path.write_text(json.dumps({"artifacts": artifacts}), encoding="utf-8")
    return path


def _baseline(
    tmp_path: Path,
    *,
    sha256: str,
    slides: int = 26,
    theme: str = "indigo",
    source: str = "examples/demo-deck/deck.yaml",
) -> Path:
    return _write_baseline(
        tmp_path,
        {
            "demo": _artifact(
                sha256=sha256,
                slides=slides,
                theme=theme,
                source=source,
            )
        },
    )


def _two_artifact_baseline(
    tmp_path: Path,
    *,
    demo_sha256: str,
    showcase_sha256: str,
) -> Path:
    """Baseline dua artefak dengan hash dan jumlah slide masing-masing."""
    return _write_baseline(
        tmp_path,
        {
            "demo": _artifact(sha256=demo_sha256, slides=26),
            "showcase": _artifact(
                sha256=showcase_sha256,
                slides=29,
                source="examples/showcase-deck/deck.yaml",
            ),
        },
    )


def _environ(tmp_path: Path) -> dict[str, str]:
    jar = tmp_path / "plantuml.jar"
    java = tmp_path / "java.exe"
    jar.write_bytes(b"jar")
    java.write_bytes(b"java")
    return {
        check_deck_corpus.PLANTUML_ENV_VAR: str(jar),
        check_deck_corpus.JAVA_ENV_VAR: str(java),
    }


def _clear_corpus_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pastikan test skip tidak mewarisi env ambient mesin."""
    for name in (
        check_deck_corpus.PLANTUML_ENV_VAR,
        check_deck_corpus.JAVA_ENV_VAR,
        check_deck_corpus.REQUIRE_CORPUS_ENV_VAR,
    ):
        monkeypatch.delenv(name, raising=False)


def test_matching_hash_passes_and_cleans_workspace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = b"deck-bytes"
    digest = hashlib.sha256(payload).hexdigest()
    baseline = _baseline(tmp_path, sha256=digest)
    build, calls = _builder((payload, payload))
    workspace = tmp_path / "workspace"
    monkeypatch.setattr(
        check_deck_corpus.tempfile,
        "mkdtemp",
        lambda **kwargs: str(workspace),
    )

    result = check_deck_corpus.check(
        baseline,
        build=build,
        environ=_environ(tmp_path),
    )

    assert result.exit_code == 0
    assert result.skipped is False
    assert len(calls) == 2
    assert calls[0].parent != calls[1].parent
    assert digest in result.messages[0]
    assert not workspace.exists()


def test_two_artifacts_build_twice_and_report_time(tmp_path: Path) -> None:
    demo = b"demo-bytes"
    showcase = b"showcase-bytes"
    build, calls = _builder(
        (demo, demo, showcase, showcase),
        slide_counts=(26, 26, 29, 29),
    )

    result = check_deck_corpus.check(
        _two_artifact_baseline(
            tmp_path,
            demo_sha256=hashlib.sha256(demo).hexdigest(),
            showcase_sha256=hashlib.sha256(showcase).hexdigest(),
        ),
        build=build,
        environ=_environ(tmp_path),
    )

    text = "\n".join(result.messages)
    assert result.exit_code == 0
    assert len(calls) == 4
    assert calls[0].parent != calls[1].parent
    assert calls[2].parent != calls[3].parent
    assert calls[0].parent != calls[2].parent
    assert hashlib.sha256(demo).hexdigest() in text
    assert hashlib.sha256(showcase).hexdigest() in text
    assert "[OK] deck-corpus demo" in text
    assert "[OK] deck-corpus showcase" in text
    assert "29 slide" in text
    assert "detik" in text


def test_wrong_hash_names_the_failing_artifact(tmp_path: Path) -> None:
    demo = b"demo-bytes"
    showcase = b"showcase-bytes"
    expected = "0" * 64
    build, calls = _builder(
        (demo, demo, showcase, showcase),
        slide_counts=(26, 26, 29, 29),
    )

    result = check_deck_corpus.check(
        _two_artifact_baseline(
            tmp_path,
            demo_sha256=hashlib.sha256(demo).hexdigest(),
            showcase_sha256=expected,
        ),
        build=build,
        environ=_environ(tmp_path),
    )

    text = "\n".join(result.messages)
    assert result.exit_code == 1
    assert len(calls) == 4
    assert "[OK] deck-corpus demo" in text
    failures = [
        message for message in result.messages if message.startswith("[GAGAL] deck-corpus showcase")
    ]
    assert failures
    assert not any(message.startswith("[GAGAL] deck-corpus demo") for message in result.messages)
    assert hashlib.sha256(showcase).hexdigest() in text
    assert expected in text


def test_builds_use_separate_temp_copies_and_leave_repo_cache_absent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = tmp_path / "repo"
    demo = repo / "examples/demo-deck"
    demo.mkdir(parents=True)
    (demo / "deck.yaml").write_text("schema: autooffice.deck/v2\n", encoding="utf-8")
    monkeypatch.setattr(check_deck_corpus, "REPO_ROOT", repo)
    payload = b"deck"
    sources: list[Path] = []
    caches: list[Path] = []

    def build(source: Path, output: Path) -> _FakeBuild:
        sources.append(source)
        cache = source.parent / ".autooffice" / "cache" / "plantuml"
        cache.mkdir(parents=True)
        (cache / "diagram.yaml").write_text("cache", encoding="utf-8")
        caches.append(cache)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payload)
        return _FakeBuild(output=output)

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=_environ(tmp_path),
    )

    assert result.exit_code == 0
    assert len(sources) == 2
    assert sources[0] != sources[1]
    assert all(source != demo / "deck.yaml" for source in sources)
    assert all(repo not in source.parents for source in sources)
    assert caches[0] != caches[1]
    assert not (demo / ".autooffice").exists()


def test_second_build_uses_separate_cache_directory(tmp_path: Path) -> None:
    payload = b"deck"
    caches: list[Path] = []

    def build(source: Path, output: Path) -> _FakeBuild:
        cache = source.parent / ".autooffice" / "cache" / "plantuml"
        cache.mkdir(parents=True)
        caches.append(cache)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payload)
        return _FakeBuild(output=output)

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=_environ(tmp_path),
    )

    assert result.exit_code == 0
    assert len(caches) == 2
    assert caches[0] != caches[1]


def test_hash_mismatch_fails_with_both_values(tmp_path: Path) -> None:
    payload = b"deck-bytes"
    digest = hashlib.sha256(payload).hexdigest()
    expected = "0" * 64
    build, _calls = _builder((payload, payload))

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=expected),
        build=build,
        environ=_environ(tmp_path),
    )

    text = "\n".join(result.messages)
    assert result.exit_code == 1
    assert digest in text
    assert expected in text


def test_two_different_builds_fail(tmp_path: Path) -> None:
    first = b"first"
    second = b"second"
    build, calls = _builder((first, second))

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(first).hexdigest()),
        build=build,
        environ=_environ(tmp_path),
    )

    text = "\n".join(result.messages)
    assert result.exit_code == 1
    assert len(calls) == 2
    assert hashlib.sha256(first).hexdigest() in text
    assert hashlib.sha256(second).hexdigest() in text
    assert "deterministik" in text


def test_slide_count_mismatch_fails(tmp_path: Path) -> None:
    payload = b"deck"
    build, _calls = _builder((payload, payload), slide_count=27)

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=_environ(tmp_path),
    )

    assert result.exit_code == 1
    assert "27" in "\n".join(result.messages)
    assert "26" in "\n".join(result.messages)


def test_warning_fails(tmp_path: Path) -> None:
    payload = b"deck"
    build, _calls = _builder((payload, payload), warnings=("font hilang",))

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=_environ(tmp_path),
    )

    assert result.exit_code == 1
    assert "font hilang" in "\n".join(result.messages)


def test_build_error_fails(tmp_path: Path) -> None:
    def build(source: Path, output: Path) -> _FakeBuild:
        del source, output
        raise RuntimeError("renderer rusak")

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256="0" * 64),
        build=build,
        environ=_environ(tmp_path),
    )

    assert result.exit_code == 1
    assert "renderer rusak" in "\n".join(result.messages)


def test_missing_source_fails_before_skip(tmp_path: Path) -> None:
    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256="0" * 64, source="tidak/ada/deck.yaml"),
        build=None,
        environ={},
    )

    assert result.exit_code == 1
    assert result.skipped is False
    assert "sumber tidak ditemukan" in result.messages[0]
    assert "[LEWATI]" not in result.messages[0]


@pytest.mark.parametrize(
    ("payload", "fragment"),
    [
        ("{", "tidak dapat dibaca"),
        ("[]", "wajib berupa mapping"),
        ('{"artifacts": []}', "artifacts wajib"),
        ('{"artifacts": {}}', "minimal satu"),
        ('{"artifacts": {"demo": []}}', "demo wajib"),
        (
            '{"artifacts": {"demo": {"source": "examples/demo-deck/deck.yaml", '
            '"sha256": "abc", "slides": 26, "theme": "indigo"}}}',
            "sha256",
        ),
        (
            '{"artifacts": {"demo": {"source": "examples/demo-deck/deck.yaml", '
            '"sha256": "' + "0" * 64 + '", "slides": "26", "theme": "indigo"}}}',
            "slides",
        ),
        (
            '{"artifacts": {"demo": {"source": "examples/demo-deck/deck.yaml", '
            '"sha256": "' + "0" * 64 + '", "slides": 26}}}',
            "theme",
        ),
        (
            '{"demo": {"source": "examples/demo-deck/deck.yaml", '
            '"sha256": "' + "0" * 64 + '", "slides": 26, "theme": "indigo"}}',
            "bentuk lama",
        ),
    ],
    ids=[
        "json-rusak",
        "bukan-mapping",
        "artifacts-bukan-mapping",
        "artifacts-kosong",
        "demo-bukan-mapping",
        "sha-bukan-hex",
        "slides-bukan-int",
        "theme-hilang",
        "bentuk-lama",
    ],
)
def test_invalid_baseline_fails(tmp_path: Path, payload: str, fragment: str) -> None:
    path = tmp_path / "baseline.json"
    path.write_text(payload, encoding="utf-8")

    result = check_deck_corpus.check(path, build=None, environ={})

    assert result.exit_code == 1
    assert fragment in result.messages[0]


def test_theme_mismatch_fails(tmp_path: Path) -> None:
    payload = b"deck"
    build, _calls = _builder((payload, payload), theme="hitam")

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=_environ(tmp_path),
    )

    assert result.exit_code == 1
    assert "tema" in result.messages[0]
    assert "hitam" in result.messages[0]


def test_default_baseline_path_is_resolved_at_call_time(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    custom = tmp_path / "custom-baseline.json"
    custom.write_text("{", encoding="utf-8")
    monkeypatch.setattr(check_deck_corpus, "BASELINE_PATH", custom)

    result = check_deck_corpus.check(build=None, environ={})

    assert result.exit_code == 1
    assert str(custom) in result.messages[0]


def test_missing_environment_is_skipped(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_corpus_environment(monkeypatch)
    payload = b"deck"
    build, calls = _builder((payload, payload, payload, payload))

    result = check_deck_corpus.check(
        _two_artifact_baseline(
            tmp_path,
            demo_sha256=hashlib.sha256(payload).hexdigest(),
            showcase_sha256=hashlib.sha256(payload).hexdigest(),
        ),
        build=build,
        environ={},
    )

    assert result.exit_code == 0
    assert result.skipped is True
    assert calls == []
    assert len(result.messages) == 1
    assert "[LEWATI]" in result.messages[0]
    assert "2 artefak dilewati" in result.messages[0]
    assert "AUTOOFFICE_PLANTUML belum diset" in result.messages[0]


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes", "Yes"])
def test_require_corpus_enabled_values_fail_without_tools(
    tmp_path: Path,
    value: str,
) -> None:
    payload = b"deck"
    build, calls = _builder((payload, payload, payload, payload))

    result = check_deck_corpus.check(
        _two_artifact_baseline(
            tmp_path,
            demo_sha256=hashlib.sha256(payload).hexdigest(),
            showcase_sha256=hashlib.sha256(payload).hexdigest(),
        ),
        build=build,
        environ={check_deck_corpus.REQUIRE_CORPUS_ENV_VAR: value},
    )

    text = "\n".join(result.messages)
    assert result.exit_code == 1
    assert result.skipped is False
    assert calls == []
    assert len(result.messages) == 1
    assert "2 artefak" in text
    assert "AUTOOFFICE_PLANTUML" in text
    assert "AUTOOFFICE_JAVA" in text
    assert "AUTOOFFICE_REQUIRE_CORPUS" in text
    assert "pasang PlantUML/Java" in text


@pytest.mark.parametrize("value", [None, "0", "false", "no", "ya", "on", ""])
def test_require_corpus_unset_or_unknown_value_still_skips(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
) -> None:
    _clear_corpus_environment(monkeypatch)
    payload = b"deck"
    build, calls = _builder((payload, payload))
    environ: dict[str, str] = {}
    if value is not None:
        environ[check_deck_corpus.REQUIRE_CORPUS_ENV_VAR] = value

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=environ,
    )

    assert result.exit_code == 0
    assert result.skipped is True
    assert calls == []
    assert "[LEWATI]" in result.messages[0]


def test_require_corpus_true_with_tools_runs_build(tmp_path: Path) -> None:
    payload = b"deck"
    build, calls = _builder((payload, payload))
    environ = _environ(tmp_path)
    environ[check_deck_corpus.REQUIRE_CORPUS_ENV_VAR] = "true"

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=environ,
    )

    assert result.exit_code == 0
    assert result.skipped is False
    assert len(calls) == 2


def test_missing_plantuml_jar_is_skipped(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_corpus_environment(monkeypatch)
    payload = b"deck"
    build, calls = _builder((payload, payload))
    environ = _environ(tmp_path)
    environ[check_deck_corpus.PLANTUML_ENV_VAR] = str(tmp_path / "tidak-ada.jar")

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
        environ=environ,
    )

    assert result.exit_code == 0
    assert result.skipped is True
    assert calls == []
    assert "tidak ditemukan" in result.messages[0]


def test_main_without_require_prints_skip_note(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _clear_corpus_environment(monkeypatch)
    baseline = _baseline(tmp_path, sha256="0" * 64)
    monkeypatch.setattr(check_deck_corpus, "BASELINE_PATH", baseline)

    code = check_deck_corpus.main()
    output = capsys.readouterr().out

    assert code == 0
    assert "[LEWATI]" in output


def test_main_strict_ambient_without_tools_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _clear_corpus_environment(monkeypatch)
    monkeypatch.setenv(check_deck_corpus.REQUIRE_CORPUS_ENV_VAR, "1")
    baseline = _baseline(tmp_path, sha256="0" * 64)
    monkeypatch.setattr(check_deck_corpus, "BASELINE_PATH", baseline)

    code = check_deck_corpus.main()
    error = capsys.readouterr().err

    assert code == 1
    assert "[GAGAL]" in error
    assert "AUTOOFFICE_PLANTUML" in error
    assert "AUTOOFFICE_JAVA" in error


def test_main_accepts_injected_environ(capsys: pytest.CaptureFixture[str]) -> None:
    code = check_deck_corpus.main(environ={check_deck_corpus.REQUIRE_CORPUS_ENV_VAR: "1"})
    error = capsys.readouterr().err

    assert code == 1
    assert "AUTOOFFICE_PLANTUML" in error
    assert "AUTOOFFICE_JAVA" in error


def test_repository_baseline_is_valid_and_source_exists() -> None:
    payload = json.loads(
        (check_deck_corpus.REPO_ROOT / "docs" / "dev" / "deck-baseline.json").read_text(
            encoding="utf-8"
        )
    )
    artifacts = payload["artifacts"]

    assert set(artifacts) == {"demo", "showcase"}
    demo = artifacts["demo"]
    assert demo["source"] == "examples/demo-deck/deck.yaml"
    assert (check_deck_corpus.REPO_ROOT / demo["source"]).is_file()
    assert demo["sha256"] == "6ea9dc0158e185dde50e9b3e374d50c45fc329cc2d12c67326c5a5f77a3ae16d"
    assert demo["slides"] == 26
    assert demo["theme"] == "indigo"
    showcase = artifacts["showcase"]
    assert showcase["source"] == "examples/showcase-deck/deck.yaml"
    assert (check_deck_corpus.REPO_ROOT / showcase["source"]).is_file()
    assert showcase["sha256"] == "d2ddd4b4bfe4a660e2146a69dcd05fe73adecd8f0a219093a578eaecedcb0593"
    assert showcase["slides"] == 29
    assert showcase["theme"] == "indigo"
