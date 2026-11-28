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
    forced_theme: str = "indigo",
    warnings: tuple[str, ...] = (),
) -> tuple[check_deck_corpus.BuildCallable, list[Path]]:
    """Bangun callable build yang menulis payload sesuai urutan panggilan."""
    calls: list[Path] = []

    def build(
        source: Path,
        output: Path,
        *,
        theme: str | None = None,
    ) -> _FakeBuild:
        del source
        index = len(calls)
        calls.append(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payloads[index])
        return _FakeBuild(
            output=output,
            warnings=warnings,
            slide_count=slide_count if slide_counts is None else slide_counts[index],
            theme=forced_theme,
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
    )

    assert result.exit_code == 0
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

    def build(
        source: Path,
        output: Path,
        *,
        theme: str | None = None,
    ) -> _FakeBuild:
        del theme
        sources.append(source)
        cache = source.parent / ".autooffice" / "cache" / "omml"
        cache.mkdir(parents=True)
        (cache / "entry.yaml").write_text("cache", encoding="utf-8")
        caches.append(cache)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payload)
        return _FakeBuild(output=output)

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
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

    def build(
        source: Path,
        output: Path,
        *,
        theme: str | None = None,
    ) -> _FakeBuild:
        del theme
        cache = source.parent / ".autooffice" / "cache" / "omml"
        cache.mkdir(parents=True)
        caches.append(cache)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payload)
        return _FakeBuild(output=output)

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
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
    )

    assert result.exit_code == 1
    assert "font hilang" in "\n".join(result.messages)


def test_build_error_fails(tmp_path: Path) -> None:
    def build(
        source: Path,
        output: Path,
        *,
        theme: str | None = None,
    ) -> _FakeBuild:
        del source, output, theme
        raise RuntimeError("renderer rusak")

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256="0" * 64),
        build=build,
    )

    assert result.exit_code == 1
    assert "renderer rusak" in "\n".join(result.messages)


def test_missing_source_fails(tmp_path: Path) -> None:
    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256="0" * 64, source="tidak/ada/deck.yaml"),
        build=None,
    )

    assert result.exit_code == 1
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

    result = check_deck_corpus.check(path, build=None)

    assert result.exit_code == 1
    assert fragment in result.messages[0]


def test_theme_mismatch_fails(tmp_path: Path) -> None:
    payload = b"deck"
    build, _calls = _builder((payload, payload), forced_theme="hitam")

    result = check_deck_corpus.check(
        _baseline(tmp_path, sha256=hashlib.sha256(payload).hexdigest()),
        build=build,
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

    result = check_deck_corpus.check(build=None)

    assert result.exit_code == 1
    assert str(custom) in result.messages[0]


def test_corpus_builds_without_tool_environment(tmp_path: Path) -> None:
    payload = b"deck"
    build, calls = _builder(
        (payload, payload, payload, payload),
        slide_counts=(26, 26, 29, 29),
    )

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
    assert len(calls) == 4
    assert all("[LEWATI]" not in message for message in result.messages)


def test_main_reports_missing_source_without_skip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    baseline = _baseline(tmp_path, sha256="0" * 64, source="tidak/ada/deck.yaml")
    monkeypatch.setattr(check_deck_corpus, "BASELINE_PATH", baseline)

    code = check_deck_corpus.main()
    error = capsys.readouterr().err

    assert code == 1
    assert "sumber tidak ditemukan" in error
    assert "[LEWATI]" not in error


def test_repository_baseline_is_valid_and_source_exists() -> None:
    payload = json.loads(
        (check_deck_corpus.REPO_ROOT / "docs" / "dev" / "deck-baseline.json").read_text(
            encoding="utf-8"
        )
    )
    artifacts = payload["artifacts"]

    assert set(artifacts) == {"demo", "showcase", "showcase-hitam"}
    demo = artifacts["demo"]
    assert demo["source"] == "examples/demo-deck/deck.yaml"
    assert (check_deck_corpus.REPO_ROOT / demo["source"]).is_file()
    assert demo["sha256"] == "656c3a2c2a96abe0dd33be76781065a2bfbdf38231f38c0d022ac30107b386f6"
    assert demo["slides"] == 26
    assert demo["theme"] == "indigo"
    showcase = artifacts["showcase"]
    assert showcase["source"] == "examples/showcase-deck/deck.yaml"
    assert (check_deck_corpus.REPO_ROOT / showcase["source"]).is_file()
    assert showcase["sha256"] == "82ca4d586b1e31ef7527d74f483fd4d44f6b63762d644346a2ecbd449eadaaec"
    assert showcase["slides"] == 29
    assert showcase["theme"] == "indigo"
    showcase_hitam = artifacts["showcase-hitam"]
    assert showcase_hitam["source"] == "examples/showcase-deck/deck.yaml"
    assert (check_deck_corpus.REPO_ROOT / showcase_hitam["source"]).is_file()
    assert (
        showcase_hitam["sha256"]
        == "6835d069872bb8b83bd178647b0d839b7163bc74224192c1e875e54fc1bd5801"
    )
    assert showcase_hitam["slides"] == 29
    assert showcase_hitam["theme"] == "hitam"
