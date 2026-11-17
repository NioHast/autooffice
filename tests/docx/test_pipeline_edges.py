"""Tes edge case pipeline: validasi stage, workspace, dan run bercabang."""

import logging
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import autooffice.docx.adeu.manifest as manifest_module
import autooffice.docx.pipeline as pipeline_module
from autooffice.docx.adeu.paragraph_ids import AdeuOptions
from autooffice.docx.errors import ManifestError, OutputError, StageError, StageOrderError
from autooffice.docx.package import DocumentPackage, SaveError
from autooffice.docx.package.bookmarks import PARAGRAPH_ID_RE
from autooffice.docx.pipeline import (
    CANONICAL_ORDER,
    CANONICAL_STAGES,
    ArtifactStore,
    BaseStage,
    BuildOptions,
    BuildReport,
    Pipeline,
    StageContext,
    StageName,
    StageResult,
    StageSpec,
    Workspace,
    _specs_for_classes,
    _validate_declared_order,
    validate_stage_order,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "docx" / "minimal"
GOLDEN = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "golden" / "laporan-baseline.docx"
)
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _result(
    name: StageName,
    *,
    changed: bool = False,
    warnings: tuple[str, ...] = (),
) -> StageResult:
    return StageResult(
        stage=name.value,
        status="ok",
        changed=changed,
        duration_ms=0,
        warnings=warnings,
    )


def _make_stage(
    spec: StageSpec,
    *,
    name: StageName | str | None = None,
    order: int | None = None,
    requires: tuple[StageName, ...] | None = None,
    mutates: frozenset[str] | None = None,
    idempotent: bool | None = None,
    runner: object = None,
    enabled: object = None,
) -> type[BaseStage]:
    stage_name = spec.name if name is None else name
    stage_order = spec.order if order is None else order
    stage_requires = spec.requires if requires is None else requires
    stage_mutates = spec.mutates if mutates is None else mutates
    stage_idempotent = spec.idempotent if idempotent is None else idempotent

    def run(self: BaseStage, ctx: StageContext) -> StageResult:
        if runner is not None:
            return runner(ctx)  # type: ignore[operator, no-any-return]
        return _result(stage_name)  # type: ignore[arg-type]

    def is_enabled(self: BaseStage, ctx: StageContext) -> bool:
        if enabled is not None:
            return enabled(ctx)  # type: ignore[operator, no-any-return]
        return True

    class_name = f"Fake{str(getattr(stage_name, 'value', stage_name)).title()}"
    return type(
        class_name,
        (BaseStage,),
        {
            "name": stage_name,
            "order": stage_order,
            "requires": stage_requires,
            "mutates": stage_mutates,
            "idempotent": stage_idempotent,
            "run": run,
            "enabled": is_enabled,
        },
    )


def _stage_classes() -> list[type[BaseStage]]:
    return [_make_stage(spec) for spec in CANONICAL_STAGES]


def _pipeline(
    *,
    runners: dict[StageName, object] | None = None,
    disabled: set[StageName] | None = None,
) -> Pipeline:
    known_runners = runners or {}
    disabled_names = disabled or set()
    classes: list[type[BaseStage]] = []
    for spec in CANONICAL_STAGES:
        classes.append(
            _make_stage(
                spec,
                runner=known_runners.get(spec.name),
                enabled=(lambda ctx: False) if spec.name in disabled_names else None,
            )
        )
    return Pipeline(stages=classes)


def _project(tmp_path: Path) -> Path:
    target = tmp_path / "project"
    shutil.copytree(FIXTURE, target)
    return target / "document.md"


def _pandoc_loads_golden(ctx: StageContext) -> StageResult:
    ctx.package = DocumentPackage.load(GOLDEN)
    return _result(StageName.PANDOC, changed=True)


def _mark_workspace(ctx: StageContext) -> StageResult:
    workspace = ctx.workspace.ensure()
    (workspace / "plantuml.marker").write_text("ok", encoding="utf-8")
    return _result(StageName.PLANTUML, changed=True)


def _raise_runtime(ctx: StageContext) -> StageResult:
    raise RuntimeError("boom")


def _raise_stage_error(ctx: StageContext) -> StageResult:
    raise StageError("custom", "gagal", code="CUSTOM-ERROR")


# ---------------------------------------------------------------------------
# validate_stage_order
# ---------------------------------------------------------------------------


def test_validate_stage_order_rejects_duplicate_names() -> None:
    specs = [*CANONICAL_STAGES, CANONICAL_STAGES[0]]

    with pytest.raises(StageOrderError, match="nama stage duplikat"):
        validate_stage_order(specs)


def test_validate_stage_order_reports_missing_and_extra_names() -> None:
    with pytest.raises(StageOrderError, match="hilang:"):
        validate_stage_order(CANONICAL_STAGES[:-1])

    extra = StageSpec(
        name="extra",  # type: ignore[arg-type]
        order=999,
        module="stages/extra.py",
        mutates=frozenset(),
        idempotent=True,
    )
    with pytest.raises(StageOrderError, match="tambahan: extra"):
        validate_stage_order([*CANONICAL_STAGES, extra])


def test_validate_stage_order_reports_swapped_order() -> None:
    specs = list(CANONICAL_STAGES)
    specs[4], specs[5] = specs[5], specs[4]

    with pytest.raises(StageOrderError, match="urutan tidak sama dengan kontrak"):
        validate_stage_order(specs)


def test_validate_stage_order_rejects_non_increasing_orders() -> None:
    specs = list(CANONICAL_STAGES)
    specs[-1] = StageSpec(
        name=specs[-1].name,
        order=specs[-2].order,
        module=specs[-1].module,
        mutates=specs[-1].mutates,
        idempotent=specs[-1].idempotent,
        requires=specs[-1].requires,
    )

    with pytest.raises(StageOrderError, match="nilai order stage harus unik dan naik"):
        validate_stage_order(specs)


def test_validate_stage_order_rejects_unknown_part_and_bad_idempotent() -> None:
    unknown = list(CANONICAL_STAGES)
    unknown[0] = StageSpec(
        name=unknown[0].name,
        order=unknown[0].order,
        module=unknown[0].module,
        mutates=frozenset({"bogus"}),
        idempotent=True,
        requires=(),
    )
    with pytest.raises(StageOrderError, match="memutasi part tidak dikenal: bogus"):
        validate_stage_order(unknown)

    non_idempotent = list(CANONICAL_STAGES)
    non_idempotent[0] = StageSpec(
        name=non_idempotent[0].name,
        order=non_idempotent[0].order,
        module=non_idempotent[0].module,
        mutates=frozenset(),
        idempotent=False,
        requires=(),
    )
    with pytest.raises(StageOrderError, match="tidak boleh mendeklarasikan idempotent=False"):
        validate_stage_order(non_idempotent)


def test_validate_stage_order_rejects_inverted_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    new_order = list(CANONICAL_ORDER)
    first = new_order.index(StageName.TOC)
    second = new_order.index(StageName.PAGE_NUMBERS)
    new_order[first], new_order[second] = new_order[second], new_order[first]
    by_name = {spec.name: spec for spec in CANONICAL_STAGES}
    specs: list[StageSpec] = []
    for index, name in enumerate(new_order):
        original = by_name[name]
        specs.append(
            StageSpec(
                name=name,
                order=(index + 1) * 10,
                module=original.module,
                mutates=original.mutates,
                idempotent=original.idempotent,
                requires=tuple(new_order[:index]),
            )
        )
    monkeypatch.setattr(pipeline_module, "CANONICAL_ORDER", tuple(new_order))

    with pytest.raises(StageOrderError, match="urutan guard gagal"):
        validate_stage_order(specs)


# ---------------------------------------------------------------------------
# _specs_for_classes
# ---------------------------------------------------------------------------


def test_specs_for_classes_rejects_empty_pipeline() -> None:
    with pytest.raises(StageOrderError, match="tidak memiliki stage"):
        _specs_for_classes([])


def test_specs_for_classes_rejects_unknown_and_duplicate_names() -> None:
    classes = _stage_classes()
    unknown = _make_stage(CANONICAL_STAGES[0], name="bogus")

    with pytest.raises(StageOrderError, match="nama stage tidak dikenal"):
        _specs_for_classes([unknown, *classes[1:]])
    with pytest.raises(StageOrderError, match="terdaftar lebih dari sekali"):
        _specs_for_classes([*classes, classes[0]])


def test_specs_for_classes_rejects_missing_stage() -> None:
    classes = _stage_classes()
    classes.pop(4)

    with pytest.raises(StageOrderError, match="seluruh stage kanonik; hilang: pandoc"):
        _specs_for_classes(classes)


def test_specs_for_classes_rejects_wrong_order_requires_mutates_and_idempotent() -> None:
    wrong_order = _stage_classes()
    wrong_order[0] = _make_stage(CANONICAL_STAGES[0], order=11)
    with pytest.raises(StageOrderError, match="memakai order 11, harus 10"):
        _specs_for_classes(wrong_order)

    wrong_requires = _stage_classes()
    wrong_requires[5] = _make_stage(CANONICAL_STAGES[5], requires=())
    with pytest.raises(StageOrderError, match="requires stage 'sections' bukan prefix"):
        _specs_for_classes(wrong_requires)

    wrong_mutates = _stage_classes()
    wrong_mutates[0] = _make_stage(CANONICAL_STAGES[0], mutates=frozenset({"bogus"}))
    with pytest.raises(StageOrderError, match="memutasi part tidak dikenal: bogus"):
        _specs_for_classes(wrong_mutates)

    wrong_idempotent = _stage_classes()
    wrong_idempotent[0] = _make_stage(CANONICAL_STAGES[0], idempotent=False)
    with pytest.raises(StageOrderError, match="salah mendeklarasikan idempotent"):
        _specs_for_classes(wrong_idempotent)


def test_pipeline_rejects_reversed_stage_classes() -> None:
    classes = list(reversed(_stage_classes()))

    with pytest.raises(StageOrderError, match="urutan stage tidak kanonik"):
        Pipeline(stages=classes)


def test_declared_order_accepts_full_set_and_rejects_permutation() -> None:
    _validate_declared_order(CANONICAL_ORDER)
    with pytest.raises(StageOrderError, match="urutan stage tidak kanonik"):
        _validate_declared_order(tuple(reversed(CANONICAL_ORDER)))


def test_pipeline_rejects_stage_subset() -> None:
    classes = _stage_classes()

    with pytest.raises(StageOrderError, match="seluruh stage kanonik; hilang: validate"):
        Pipeline(stages=classes[1:])


def test_base_stage_run_is_abstract_contract() -> None:
    with pytest.raises(NotImplementedError):
        BaseStage.run(object(), object())  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Workspace, artifact, report
# ---------------------------------------------------------------------------


def test_workspace_ensure_rejects_file(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.write_text("bukan direktori", encoding="utf-8")
    workspace = Workspace(root=root, keep=False)

    with pytest.raises(OutputError, match="workspace bukan direktori") as excinfo:
        workspace.ensure()

    assert excinfo.value.code == "OUTPUT-WORKSPACE"


def test_workspace_path_and_intermediate_guard_escape(tmp_path: Path) -> None:
    workspace = Workspace(root=tmp_path / "workspace", keep=False)
    workspace.ensure()

    assert workspace.exists is True
    assert workspace.intermediate("sub/file.txt") == workspace.root / "sub" / "file.txt"

    with pytest.raises(OutputError, match="workspace") as excinfo:
        workspace.path("../keluar.txt")

    assert excinfo.value.code == "OUTPUT-WORKSPACE"


def test_workspace_cleanup_handles_file_and_missing_root(tmp_path: Path) -> None:
    file_root = tmp_path / "workspace-file"
    file_root.write_text("x", encoding="utf-8")
    Workspace(root=file_root, keep=False).cleanup()
    assert not file_root.exists()

    missing = Workspace(root=tmp_path / "tidak-ada", keep=False)
    missing.cleanup()
    assert missing.exists is False


def test_workspace_ensure_wraps_mkdir_oserror(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("berkas", encoding="utf-8")
    workspace = Workspace(root=blocker / "workspace", keep=False)

    with pytest.raises(OutputError, match="workspace tidak dapat dibuat") as excinfo:
        workspace.ensure()

    assert excinfo.value.code == "OUTPUT-WORKSPACE"


def test_workspace_cleanup_wraps_oserror(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    workspace = Workspace(root=root, keep=False)

    def fail_rmtree(path: Path) -> None:
        raise OSError("akses ditolak")

    monkeypatch.setattr(pipeline_module.shutil, "rmtree", fail_rmtree)

    with pytest.raises(OutputError, match="gagal membersihkan workspace") as excinfo:
        workspace.cleanup()

    assert excinfo.value.code == "OUTPUT-WORKSPACE"


def _junction_or_skip(link: Path, target: Path) -> None:
    """Buat junction Windows atau lewati tes bila tidak tersedia."""

    if sys.platform != "win32":
        pytest.skip("junction hanya tersedia di Windows")
    try:
        import _winapi

        _winapi.CreateJunction(str(target.resolve()), str(link))
    except (AttributeError, ImportError, OSError) as exc:  # pragma: no cover - platform
        pytest.skip(f"junction tidak tersedia: {exc}")


def _dir_link_or_skip(link: Path, target: Path) -> None:
    """Buat junction di Windows, symlink direktori di platform lain."""

    if sys.platform == "win32":
        _junction_or_skip(link, target)
        return
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as exc:  # pragma: no cover - izin symlink
        pytest.skip(f"symlink tidak tersedia: {exc}")


def _remove_dir_link(link: Path) -> None:
    if not link.exists() and not link.is_symlink():
        return
    try:
        link.unlink()
    except OSError:  # pragma: no cover - junction Windows lama
        link.rmdir()


@pytest.mark.parametrize("target_name", [".git", "assets", "."])
def test_workspace_ensure_rejects_report_build_link_to_other_target(
    tmp_path: Path,
    target_name: str,
) -> None:
    document = tmp_path / "document"
    document.mkdir()
    source = document / "document.md"
    source.write_text("sumber", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("sentinel luar", encoding="utf-8")
    if target_name == ".":
        target = document
    else:
        target = document / target_name
        target.mkdir()
    sentinel = target / "sentinel.txt"
    sentinel.write_text("jangan hilang", encoding="utf-8")
    link = document / ".laporan-build"
    _dir_link_or_skip(link, target)
    workspace = Workspace(root=link, keep=False)
    try:
        with pytest.raises(OutputError, match="workspace symlink/junction") as excinfo:
            workspace.ensure()

        assert excinfo.value.code == "OUTPUT-WORKSPACE"
        assert source.read_text(encoding="utf-8") == "sumber"
        assert outside.read_text(encoding="utf-8") == "sentinel luar"
        assert sentinel.read_text(encoding="utf-8") == "jangan hilang"
        workspace.cleanup()
        assert sentinel.read_text(encoding="utf-8") == "jangan hilang"
    finally:
        _remove_dir_link(link)


def test_workspace_cleanup_unlinks_junction_without_deleting_target(tmp_path: Path) -> None:
    document = tmp_path / "document"
    document.mkdir()
    target = document / ".git"
    target.mkdir()
    sentinel = target / "config"
    sentinel.write_text("jangan hilang", encoding="utf-8")
    link = document / ".laporan-build"
    _dir_link_or_skip(link, target)

    Workspace(root=link, keep=False).cleanup()

    assert sentinel.read_text(encoding="utf-8") == "jangan hilang"
    assert target.is_dir()
    assert not link.exists()


@pytest.mark.skipif(sys.platform != "win32", reason="junction hanya tersedia di Windows")
def test_workspace_ensure_rejects_windows_junction_report_build(tmp_path: Path) -> None:
    document = tmp_path / "document"
    document.mkdir()
    target = document / ".git"
    target.mkdir()
    sentinel = target / "config"
    sentinel.write_text("jangan hilang", encoding="utf-8")
    link = document / ".laporan-build"
    _junction_or_skip(link, target)
    workspace = Workspace(root=link, keep=False)
    try:
        assert link.is_junction()
        with pytest.raises(OutputError, match="workspace symlink/junction") as excinfo:
            workspace.ensure()

        assert excinfo.value.code == "OUTPUT-WORKSPACE"
        assert sentinel.read_text(encoding="utf-8") == "jangan hilang"
    finally:
        _remove_dir_link(link)


def test_artifact_store_rejects_duplicate_and_missing_key() -> None:
    artifacts = ArtifactStore()
    artifacts.put("docx", Path("a.docx"))

    with pytest.raises(OutputError, match="sudah ada") as duplicate:
        artifacts.put("docx", Path("b.docx"))
    with pytest.raises(OutputError, match="tidak ditemukan") as missing:
        artifacts.get("terms_review")

    assert duplicate.value.code == "OUTPUT-ARTIFACT"
    assert missing.value.code == "OUTPUT-ARTIFACT"
    assert artifacts.keys() == ("docx",)


def test_build_report_records_warnings_and_changed_count() -> None:
    report = BuildReport()
    report.record(_result(StageName.VALIDATE, changed=True, warnings=("satu",)))
    report.record(_result(StageName.PLANTUML))
    report.add_warning("dua")

    assert report.changed == 1
    assert report.warnings == ["satu", "dua"]


# ---------------------------------------------------------------------------
# _run_batch
# ---------------------------------------------------------------------------


def _batch_context() -> SimpleNamespace:
    return SimpleNamespace(
        report=BuildReport(),
        logger=logging.getLogger("tests.pipeline"),
        document=SimpleNamespace(path=Path("document.md")),
    )


def test_run_batch_records_skipped_stage_without_running_it() -> None:
    stage_class = _make_stage(
        CANONICAL_STAGES[0],
        runner=_raise_runtime,
        enabled=lambda ctx: False,
    )
    pipeline = Pipeline(stages=_stage_classes())
    ctx = _batch_context()

    pipeline._run_batch([stage_class()], ctx)

    assert len(ctx.report.stages) == 1
    result = ctx.report.stages[0]
    assert result.status == "skipped"
    assert result.changed is False
    assert result.warnings == ("stage 'validate' dinonaktifkan oleh opsi build.",)


def test_run_batch_passes_domain_errors_and_wraps_unknown_errors() -> None:
    pipeline = Pipeline(stages=_stage_classes())

    with pytest.raises(StageError) as custom:
        pipeline._run_batch(
            [_make_stage(CANONICAL_STAGES[0], runner=_raise_stage_error)()],
            _batch_context(),
        )
    assert custom.value.code == "CUSTOM-ERROR"

    with pytest.raises(StageError, match="stage 'validate' gagal: boom") as wrapped:
        pipeline._run_batch(
            [_make_stage(CANONICAL_STAGES[0], runner=_raise_runtime)()],
            _batch_context(),
        )
    assert wrapped.value.code == "STAGE-UNHANDLED"
    assert isinstance(wrapped.value.cause, RuntimeError)


# ---------------------------------------------------------------------------
# Pipeline.run
# ---------------------------------------------------------------------------


def test_pipeline_run_writes_docx_and_manifest_then_cleans_workspace(
    tmp_path: Path,
) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    result = pipeline.run(document, BuildOptions())

    expected_docx = document.parent / "Paritas.docx"
    expected_manifest = document.parent / ".laporan" / "manifest.json"
    assert result.docx == expected_docx
    assert expected_docx.is_file()
    assert result.manifest == expected_manifest
    assert expected_manifest.is_file()
    assert result.kept_workspace is None
    assert not (document.parent / ".laporan-build").exists()
    assert [stage.stage for stage in result.stages] == [name.value for name in CANONICAL_ORDER]


def test_pipeline_run_manifest_failure_leaves_no_final_docx(tmp_path: Path) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    (document.parent / ".laporan").write_text("bukan direktori", encoding="utf-8")
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    final_manifest = document.parent / ".laporan" / "manifest.json"
    with pytest.raises(ManifestError) as excinfo:
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    rendered = excinfo.value.format()
    assert excinfo.value.code == "MANIFEST-WRITE"
    assert excinfo.value.path == final_manifest
    assert rendered.startswith(str(final_manifest))
    assert ".manifest.json." not in rendered
    assert not (output_dir / "Paritas.docx").exists()
    assert list(output_dir.iterdir()) == []
    assert not (document.parent / ".laporan-build").exists()


def test_pipeline_run_missing_docx_does_not_publish_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    def skip_save(self: DocumentPackage, path: str | Path, *, atomic: bool = True) -> None:
        del self, path, atomic

    monkeypatch.setattr(DocumentPackage, "save", skip_save)

    with pytest.raises(OutputError) as excinfo:
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    assert excinfo.value.code == "OUTPUT-DOCX"
    assert excinfo.value.path == output_dir / "Paritas.docx"
    assert not (output_dir / "Paritas.docx").exists()
    assert list(output_dir.iterdir()) == []
    assert not (document.parent / ".laporan").exists()


def test_pipeline_run_save_error_message_uses_final_docx_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    final_docx = output_dir / "Paritas.docx"
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    def fail_save(self: DocumentPackage, path: str | Path, *, atomic: bool = True) -> None:
        del self, atomic
        temporary = Path(path)
        raise SaveError(f"Gagal menyimpan DOCX: {temporary}: simulasi")

    monkeypatch.setattr(DocumentPackage, "save", fail_save)

    with pytest.raises(SaveError) as excinfo:
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    rendered = str(excinfo.value)
    assert excinfo.value.path == final_docx
    assert rendered.startswith(str(final_docx))
    assert ".Paritas.docx." not in rendered
    assert ".tmp" not in rendered


def test_pipeline_run_validates_manifest_before_final_commit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    final_manifest = document.parent / ".laporan" / "manifest.json"
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})
    calls: list[tuple[Path, bool, bool]] = []
    real_load = manifest_module.load_manifest

    def spy(path: str | Path) -> manifest_module.Manifest:
        temporary = Path(path)
        calls.append((temporary, temporary.is_file(), final_manifest.exists()))
        return real_load(path)

    monkeypatch.setattr(manifest_module, "load_manifest", spy)

    result = pipeline.run(document, BuildOptions())

    assert result.manifest == final_manifest
    assert len(calls) == 1
    temporary, temporary_exists, final_existed = calls[0]
    assert temporary.parent == final_manifest.parent
    assert temporary != final_manifest
    assert temporary.name.startswith(".manifest.json.")
    assert temporary.name.endswith(".tmp")
    assert temporary_exists is True
    assert final_existed is False
    assert final_manifest.is_file()


def test_pipeline_run_docx_commit_failure_rolls_back_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    final_docx = output_dir / "Paritas.docx"
    final_manifest = document.parent / ".laporan" / "manifest.json"
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})
    real_replace = pipeline_module.os.replace

    def fail_docx_commit(source: str | Path, destination: str | Path) -> None:
        if Path(destination) == final_docx:
            raise OSError("DOCX tujuan terkunci")
        real_replace(source, destination)

    monkeypatch.setattr(pipeline_module.os, "replace", fail_docx_commit)

    with pytest.raises(OutputError) as excinfo:
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    assert excinfo.value.code == "OUTPUT-COMMIT"
    assert excinfo.value.path == final_docx
    assert not final_docx.exists()
    assert not final_manifest.exists()
    assert list(output_dir.iterdir()) == []
    assert list(final_manifest.parent.iterdir()) == []


def test_pipeline_run_docx_commit_failure_restores_previous_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    final_docx = output_dir / "Paritas.docx"
    final_manifest = document.parent / ".laporan" / "manifest.json"
    final_manifest.parent.mkdir()
    previous_docx = b"DOCX lama"
    previous_manifest = b'{"manifest": "lama"}\n'
    final_docx.write_bytes(previous_docx)
    final_manifest.write_bytes(previous_manifest)
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})
    real_replace = pipeline_module.os.replace

    def fail_docx_commit(source: str | Path, destination: str | Path) -> None:
        if Path(destination) == final_docx:
            raise OSError("DOCX tujuan terkunci")
        real_replace(source, destination)

    monkeypatch.setattr(pipeline_module.os, "replace", fail_docx_commit)

    with pytest.raises(OutputError) as excinfo:
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    assert excinfo.value.code == "OUTPUT-COMMIT"
    assert excinfo.value.path == final_docx
    assert final_docx.read_bytes() == previous_docx
    assert final_manifest.read_bytes() == previous_manifest
    assert [path.name for path in output_dir.iterdir()] == [final_docx.name]
    assert [path.name for path in final_manifest.parent.iterdir()] == [final_manifest.name]


def test_pipeline_run_restore_failure_reports_inconsistent_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    final_docx = output_dir / "Paritas.docx"
    previous_docx = b"DOCX lama"
    final_docx.write_bytes(previous_docx)
    final_manifest = document.parent / ".laporan" / "manifest.json"
    final_manifest.parent.mkdir()
    previous_manifest = b'{"manifest": "lama"}\n'
    final_manifest.write_bytes(previous_manifest)
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})
    real_replace = pipeline_module.os.replace
    manifest_final_replaces = 0

    def fail_docx_and_restore(source: str | Path, destination: str | Path) -> None:
        nonlocal manifest_final_replaces
        target = Path(destination)
        if target == final_manifest:
            manifest_final_replaces += 1
            if manifest_final_replaces == 2:
                raise OSError("restore manifest gagal")
        if target == final_docx:
            raise OSError("DOCX tujuan terkunci")
        real_replace(source, destination)

    monkeypatch.setattr(pipeline_module.os, "replace", fail_docx_and_restore)

    with (
        caplog.at_level(logging.WARNING, logger="autooffice.docx.pipeline"),
        pytest.raises(OutputError) as excinfo,
    ):
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    notes = getattr(excinfo.value, "__notes__", [])
    assert any(
        "state output tidak konsisten" in note and str(final_manifest) in note for note in notes
    )
    assert any("state output tidak konsisten" in record.getMessage() for record in caplog.records)
    assert manifest_final_replaces == 2
    assert final_docx.read_bytes() == previous_docx
    assert final_manifest.read_bytes() != previous_manifest
    assert [path.name for path in output_dir.iterdir()] == [final_docx.name]
    assert [path.name for path in final_manifest.parent.iterdir()] == [final_manifest.name]


def test_pipeline_run_manifest_commit_failure_reports_manifest_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    final_docx = output_dir / "Paritas.docx"
    previous_docx = b"DOCX lama"
    final_docx.write_bytes(previous_docx)
    final_manifest = document.parent / ".laporan" / "manifest.json"
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})
    real_replace = pipeline_module.os.replace

    def fail_manifest_commit(source: str | Path, destination: str | Path) -> None:
        if Path(destination) == final_manifest:
            raise OSError("manifest tujuan terkunci")
        real_replace(source, destination)

    monkeypatch.setattr(pipeline_module.os, "replace", fail_manifest_commit)

    with pytest.raises(OutputError) as excinfo:
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    assert excinfo.value.code == "OUTPUT-COMMIT"
    assert excinfo.value.path == final_manifest
    assert final_docx.read_bytes() == previous_docx
    assert not final_manifest.exists()
    assert [path.name for path in output_dir.iterdir()] == [final_docx.name]
    assert list(final_manifest.parent.iterdir()) == []


def test_pipeline_run_manifest_validation_failure_leaves_no_final_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    manifest_dir = document.parent / ".laporan"
    final_manifest = manifest_dir / "manifest.json"
    seen: list[Path] = []
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    def fail_after_write(path: str | Path) -> manifest_module.Manifest:
        temporary = Path(path)
        seen.append(temporary)
        assert temporary != final_manifest
        assert temporary.is_file()
        raise ManifestError(
            f"manifest tidak valid setelah ditulis: {temporary}",
            code="MANIFEST-SCHEMA",
            path=temporary,
        )

    monkeypatch.setattr(manifest_module, "load_manifest", fail_after_write)

    with pytest.raises(ManifestError, match="tidak valid setelah ditulis") as excinfo:
        pipeline.run(document, BuildOptions(), output_dir=output_dir)

    rendered = excinfo.value.format()
    assert excinfo.value.path == final_manifest
    assert rendered.startswith(str(final_manifest))
    assert len(seen) == 1
    assert str(seen[0]) not in rendered
    assert ".manifest.json." not in rendered
    assert not (output_dir / "Paritas.docx").exists()
    assert list(output_dir.iterdir()) == []
    assert not (manifest_dir / "manifest.json").exists()
    assert list(manifest_dir.iterdir()) == []


def test_pipeline_run_keeps_workspace_and_records_disabled_stage(tmp_path: Path) -> None:
    document = _project(tmp_path)
    output_dir = tmp_path / "out"
    pipeline = _pipeline(
        runners={
            StageName.PLANTUML: _mark_workspace,
            StageName.PANDOC: _pandoc_loads_golden,
        },
        disabled={StageName.TERMS},
    )

    result = pipeline.run(
        document,
        BuildOptions(keep=True, adeu=False),
        output_dir=output_dir,
    )

    workspace = document.parent / ".laporan-build"
    assert result.docx == output_dir / "Paritas.docx"
    assert result.docx is not None
    assert result.docx.is_file()
    assert result.manifest is None
    assert result.kept_workspace == workspace
    assert (workspace / "plantuml.marker").read_text(encoding="utf-8") == "ok"
    assert any("dinonaktifkan" in warning for warning in result.warnings)


def test_pipeline_run_rejects_output_dir_inside_workspace(tmp_path: Path) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})
    workspace = document.parent / ".laporan-build"

    with pytest.raises(OutputError, match="tidak boleh berada di dalam workspace") as excinfo:
        pipeline.run(
            document,
            BuildOptions(keep=False, adeu=False),
            output_dir=workspace,
        )

    assert excinfo.value.code == "OUTPUT-WORKSPACE"
    assert not workspace.exists()


def test_pipeline_run_allows_output_dir_inside_kept_workspace(tmp_path: Path) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})
    workspace = document.parent / ".laporan-build"

    result = pipeline.run(
        document,
        BuildOptions(keep=True, adeu=False),
        output_dir=workspace,
    )

    expected_docx = workspace / "Paritas.docx"
    assert result.docx == expected_docx
    assert result.docx is not None
    assert result.docx.is_file()
    assert result.kept_workspace == workspace
    assert workspace.is_dir()


def test_pipeline_run_wraps_output_directory_mkdir_failure(tmp_path: Path) -> None:
    document = _project(tmp_path)
    blocker = tmp_path / "blocked"
    blocker.write_text("berkas", encoding="utf-8")
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    with pytest.raises(OutputError, match="direktori output tidak dapat dibuat") as excinfo:
        pipeline.run(
            document,
            BuildOptions(adeu=False),
            output_dir=blocker,
        )

    assert excinfo.value.code == "OUTPUT-DIRECTORY"
    assert not (document.parent / ".laporan-build").exists()


def test_pipeline_cleanup_failure_does_not_mask_original_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(runners={StageName.PANDOC: _raise_runtime})

    def fail_cleanup(self: Workspace) -> None:
        raise OutputError("gagal membersihkan workspace uji", code="OUTPUT-WORKSPACE")

    monkeypatch.setattr(Workspace, "cleanup", fail_cleanup)

    with pytest.raises(StageError, match="stage 'pandoc' gagal: boom") as excinfo:
        pipeline.run(document, BuildOptions(adeu=False))

    assert excinfo.value.code == "STAGE-UNHANDLED"
    assert any("gagal membersihkan" in note for note in excinfo.value.__notes__)


def test_pipeline_cleanup_failure_raises_without_original_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    def fail_cleanup(self: Workspace) -> None:
        raise OutputError("gagal membersihkan workspace uji", code="OUTPUT-WORKSPACE")

    monkeypatch.setattr(Workspace, "cleanup", fail_cleanup)

    with pytest.raises(OutputError, match="gagal membersihkan workspace uji") as excinfo:
        pipeline.run(document, BuildOptions(adeu=False))

    assert excinfo.value.code == "OUTPUT-WORKSPACE"


def test_pipeline_run_requires_package_before_save(tmp_path: Path) -> None:
    document = _project(tmp_path)

    with pytest.raises(StageError, match="package DOCX tidak terbentuk") as excinfo:
        _pipeline().run(document, BuildOptions(adeu=False))

    assert excinfo.value.code == "STAGE-PACKAGE"
    assert not (document.parent / ".laporan-build").exists()


@pytest.mark.parametrize("keep", [False, True])
def test_pipeline_run_wraps_stage_failure_and_respects_keep(
    tmp_path: Path,
    keep: bool,
) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(
        runners={
            StageName.PLANTUML: _mark_workspace,
            StageName.PANDOC: _raise_runtime,
        }
    )

    with pytest.raises(StageError, match="stage 'pandoc' gagal: boom") as excinfo:
        pipeline.run(document, BuildOptions(keep=keep, adeu=False))

    workspace = document.parent / ".laporan-build"
    assert excinfo.value.code == "STAGE-UNHANDLED"
    assert workspace.exists() is keep


def test_pipeline_run_does_not_swallow_domain_stage_error(tmp_path: Path) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(
        runners={
            StageName.PLANTUML: _mark_workspace,
            StageName.PANDOC: _raise_stage_error,
        }
    )

    with pytest.raises(StageError, match="gagal") as excinfo:
        pipeline.run(document, BuildOptions(adeu=False))

    assert excinfo.value.code == "CUSTOM-ERROR"
    assert not (document.parent / ".laporan-build").exists()


def test_pipeline_run_without_adeu_removes_bookmarks(tmp_path: Path) -> None:
    document = _project(tmp_path)
    pipeline = _pipeline(runners={StageName.PANDOC: _pandoc_loads_golden})

    result = pipeline.run(
        document,
        BuildOptions(adeu=False),
        output_dir=tmp_path / "out",
    )

    assert result.manifest is None
    assert result.docx is not None
    package = DocumentPackage.load(result.docx)
    bookmark_names = [
        element.get(f"{{{W_NS}}}name") or ""
        for element in package.xml("word/document.xml").iter(f"{{{W_NS}}}bookmarkStart")
    ]
    assert [name for name in bookmark_names if PARAGRAPH_ID_RE.fullmatch(name)] == []


def test_adeu_options_are_not_constructed_for_missing_manifest_support() -> None:
    options = AdeuOptions(bookmarks=False, manifest=False, source_scan=False)

    assert options.bookmarks is False
    assert options.manifest is False
    assert options.source_scan is False
