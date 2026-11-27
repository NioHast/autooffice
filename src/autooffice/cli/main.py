"""Titik masuk CLI ``autooffice``."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from autooffice import __version__
from autooffice.docx.errors import DocxNextError
from autooffice.errors import AutoOfficeError

from . import CliError
from .build import BuildOutcome, build_markdown
from .check import CheckResult, check_markdown
from .doctor import doctor_report, render_doctor
from .outputs import resolve_output_directory, validate_deck_outputs
from .report import (
    BuildReport,
    CheckReport,
    CliIssue,
    build_summary,
    emit_json,
    issue_from_exception,
)
from .targets import (
    InputKind,
    default_check_targets,
    detect_input_kind,
    parse_doctor_targets,
    parse_targets,
)

DESCRIPTION = "Pipeline dokumen dan deck AutoOffice dari Markdown atau YAML."

_THEMES = ("indigo", "hitam")
_SYNC_MODES = ("push", "pull", "diff", "apply")
_JSON_COMMANDS = frozenset({"build", "check"})
_SUFFIX_KIND = {".md": "docx", ".yaml": "deck"}


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser dengan satu permukaan perintah AutoOffice v1."""
    parser = argparse.ArgumentParser(prog="autooffice", description=DESCRIPTION)
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="PERINTAH")

    build_parser_ = subparsers.add_parser(
        "build",
        help="Bangun DOCX dari Markdown atau PPTX/Slides dari YAML.",
    )
    build_parser_.add_argument("input", type=Path, help="Berkas .md atau .yaml.")
    build_parser_.add_argument(
        "--target",
        help="Target dipisah koma: docx (md) atau pptx,slides (yaml).",
    )
    build_parser_.add_argument("--out", type=Path, help="Direktori output final.")
    build_parser_.add_argument(
        "--theme",
        help="Theme deck: indigo atau hitam (hanya .yaml).",
    )
    build_parser_.add_argument(
        "--dry-run",
        action="store_true",
        help="Validasi dan cetak rencana tanpa menulis output atau memanggil Google.",
    )
    build_parser_.add_argument(
        "--keep",
        action="store_true",
        help="Pertahankan intermediate: DOCX/workspace .md atau workspace deck .yaml.",
    )
    build_parser_.add_argument(
        "--sync",
        help="Mode sinkronisasi lama; tidak didukung deck v2 dan selalu ditolak.",
    )
    _add_json_flag(build_parser_)

    check_parser = subparsers.add_parser(
        "check",
        help="Validasi Markdown atau deck tanpa menulis output.",
    )
    check_parser.add_argument("input", type=Path, help="Berkas .md atau .yaml.")
    check_parser.add_argument(
        "--target",
        help="Target opsional; bawaannya semua target valid untuk input.",
    )
    check_parser.add_argument(
        "--theme",
        help="Theme deck: indigo atau hitam (hanya .yaml).",
    )
    _add_json_flag(check_parser)

    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Periksa Python, Pandoc, font, Google, dan workspace tanpa jaringan.",
    )
    doctor_parser.add_argument(
        "--target",
        help="Target opsional: docx,pptx,slides.",
    )
    doctor_parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Cetak hasil sebagai JSON deterministik.",
    )
    return parser


def _add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Cetak hasil sebagai JSON deterministik; log manusia ditekan.",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Jalankan CLI dan kembalikan kode keluar kontrak (0/1/2)."""
    parser = build_parser()
    arguments = list(sys.argv[1:] if argv is None else argv)
    try:
        args = parser.parse_args(arguments)
    except SystemExit as exc:
        if _wants_json(arguments) and exc.code not in (0, None):
            command = _command_name(arguments)
            if command in _JSON_COMMANDS:
                report = _argument_report(
                    command,
                    _input_argument(arguments),
                    int(exc.code),
                    dry_run="--dry-run" in arguments,
                )
                emit_json(report)
                return int(exc.code)
        raise
    if args.command is None:
        parser.print_help()
        return 0
    try:
        if args.command == "build":
            return _run_build(args)
        if args.command == "check":
            return _run_check(args)
        if args.command == "doctor":
            return _run_doctor(args)
        raise CliError(
            f"perintah tidak dikenal: {args.command}",
            code="CLI-COMMAND",
            exit_code=2,
        )
    except CliError as exc:
        return _handle_error(args, exc, exc.exit_code)
    except DocxNextError as exc:
        return _handle_error(args, exc, 1)
    except AutoOfficeError as exc:
        return _handle_error(args, exc, 1)
    except OSError as exc:
        return _handle_error(args, exc, 1)
    except KeyboardInterrupt:
        print("[ERROR] Dibatalkan oleh pengguna.", file=sys.stderr)
        return 130


def _run_build(args: argparse.Namespace) -> int:
    json_output = _json_output(args)
    source = _require_input(cast("Path", args.input))
    kind = detect_input_kind(source)
    theme = cast("str | None", args.theme)
    sync = cast("str | None", args.sync)
    dry_run = bool(args.dry_run)
    keep = bool(args.keep)
    out = cast("Path | None", args.out)

    if kind is InputKind.DECK:
        return _run_build_deck(
            source,
            out,
            theme,
            keep,
            raw_target=cast("str | None", args.target),
            dry_run=dry_run,
            sync=sync,
            json_output=json_output,
        )

    _validate_theme(theme, kind)
    _validate_sync(sync, kind)
    if out is not None:
        resolve_output_directory(source, out)
    targets = parse_targets(cast("str | None", args.target), kind, required=True)
    if sync is not None and "slides" not in targets:
        raise CliError(
            "--sync hanya valid bila target berisi slides",
            code="CLI-SYNC-TARGET",
            exit_code=2,
        )

    outcome = build_markdown(
        source,
        targets,
        out,
        keep=keep,
        dry_run=dry_run,
    )
    report = _docx_report(outcome)
    if json_output:
        emit_json(report)
        return 0 if report.ok else 1
    _print_outcome(outcome)
    return 0


def _run_check(args: argparse.Namespace) -> int:
    json_output = _json_output(args)
    source = _require_input(cast("Path", args.input))
    kind = detect_input_kind(source)
    theme = cast("str | None", args.theme)
    _validate_theme(theme, kind)
    raw_target = cast("str | None", args.target)
    if kind is InputKind.DECK:
        if raw_target is not None:
            parse_targets(raw_target, kind, required=False)
        from .deck_build import check_deck_command

        report = check_deck_command(source, theme)
        if json_output:
            emit_json(report)
        else:
            _print_deck_check(report)
        return _report_exit_code(report)
    targets = (
        default_check_targets(kind)
        if raw_target is None
        else parse_targets(raw_target, kind, required=False)
    )
    result = check_markdown(source, targets)
    if json_output:
        report = _check_report(result)
        emit_json(report)
        return _report_exit_code(report)
    return _print_check(result)


def _run_doctor(args: argparse.Namespace) -> int:
    targets = parse_doctor_targets(cast("str | None", args.target))
    report = doctor_report(targets)
    return render_doctor(report, json_output=bool(args.json_output))


def _run_build_deck(
    source: Path,
    out: Path | None,
    theme: str | None,
    keep: bool,
    *,
    raw_target: str | None,
    dry_run: bool,
    sync: str | None,
    json_output: bool,
) -> int:
    """Validasi flag build lalu jalankan engine deck untuk target yang didukung."""
    _validate_theme(theme, InputKind.DECK)
    _validate_sync(sync, InputKind.DECK)
    targets = parse_targets(raw_target, InputKind.DECK, required=True)
    from .deck_build import build_deck_command, build_slides_command, dry_run_deck_command

    if dry_run:
        report = dry_run_deck_command(source, out, theme, targets)
        return _finish_deck(report, json_output)
    # Preflight semua target sebelum menulis apa pun agar --target pptx,slides
    # tidak menulis PPTX lalu gagal pada state Slides.
    validate_deck_outputs(
        source,
        out,
        require_writable_state="slides" in targets,
    )
    reports: list[BuildReport] = []
    if "pptx" in targets:
        reports.append(build_deck_command(source, out, theme, keep))
        if not reports[-1].ok:
            return _finish_deck(reports[-1], json_output)
    if "slides" in targets:
        reports.append(build_slides_command(source, out, theme, keep))
    return _finish_deck(_merge_build_reports(reports), json_output)


def _finish_deck(report: BuildReport, json_output: bool) -> int:
    if json_output:
        emit_json(report)
    else:
        _print_deck_build(report)
    return _report_exit_code(report)


def _merge_build_reports(reports: list[BuildReport]) -> BuildReport:
    """Gabungkan hasil beberapa target deck tanpa menggandakan warning/issue."""
    if not reports:
        return BuildReport(kind="deck")
    last = reports[-1]
    return BuildReport(
        kind=last.kind,
        output=next((report.output for report in reports if report.output), None),
        presentation_url=next(
            (report.presentation_url for report in reports if report.presentation_url),
            None,
        ),
        manifest=next((report.manifest for report in reports if report.manifest), None),
        slides=next(
            (report.slides for report in reversed(reports) if report.slides is not None),
            None,
        ),
        pages=next(
            (report.pages for report in reversed(reports) if report.pages is not None),
            None,
        ),
        warnings=tuple(dict.fromkeys(warning for report in reports for warning in report.warnings)),
        issues=tuple(issue for report in reports for issue in report.issues),
        exit_code=max((report.exit_code for report in reports), default=0),
        source=last.source,
        targets=tuple(dict.fromkeys(target for report in reports for target in report.targets)),
        notes=tuple(dict.fromkeys(note for report in reports for note in report.notes)),
        dry_run=last.dry_run,
        charts=next((report.charts for report in reports if report.charts is not None), None),
        tables=next((report.tables for report in reports if report.tables is not None), None),
        images=next((report.images for report in reports if report.images is not None), None),
    )


def _print_outcome(outcome: BuildOutcome) -> None:
    for warning in outcome.warnings:
        print(f"[PERINGATAN] {warning}", file=sys.stderr)
    if outcome.dry_run:
        print(f"[RENCANA] input: {outcome.source}")
        print(f"[RENCANA] target: {', '.join(outcome.targets)}")
        for path in outcome.files:
            print(f"[RENCANA] tulis: {path}")
        for note in outcome.notes:
            print(f"[RENCANA] {note}")
        return
    for line in build_summary(_docx_report(outcome)):
        print(line)
    for path in outcome.files:
        print(f"[OK] Keluaran: {path}")
    for note in outcome.notes:
        print(f"[INFO] {note}")


def _print_deck_build(report: BuildReport) -> None:
    if report.dry_run and report.ok:
        for warning in report.warnings:
            print(f"[PERINGATAN] {warning}", file=sys.stdout)
        for note in report.notes:
            print(f"[INFO] {note}")
        print(f"[OK] dry-run {report.source}: valid")
        if report.slides is not None:
            print(f"[INFO] slide: {report.slides}")
        print(f"[INFO] target: {', '.join(report.targets)}")
        return
    for warning in report.warnings:
        print(f"[PERINGATAN] {warning}", file=sys.stderr)
    if report.ok:
        for line in build_summary(report):
            print(line)
    else:
        _print_report_issues(report)
    _print_deck_artifacts(report)
    for note in report.notes:
        print(f"[INFO] {note}")


def _print_deck_artifacts(report: BuildReport) -> None:
    """Cetak artefak yang sudah selesai, termasuk pada build parsial."""
    if report.output is not None:
        print(f"[OK] Keluaran: {report.output}")
    if report.presentation_url is not None:
        print(f"[OK] Presentasi: {report.presentation_url}")
    if report.manifest is not None:
        print(f"[INFO] manifest: {report.manifest}")


def _print_deck_check(report: CheckReport) -> None:
    _print_report_issues(report)
    for warning in report.warnings:
        print(f"[PERINGATAN] {warning}", file=sys.stderr)
    if report.ok:
        for note in report.notes:
            print(f"[INFO] {note}")
        print(f"[OK] check {report.source}: bersih")


def _print_report_issues(report: CheckReport | BuildReport) -> None:
    fallback = report.source or "<input>"
    for issue in report.issues:
        print(
            f"[ERROR] {issue.code}: {issue.path or fallback}: {issue.message}",
            file=sys.stderr,
        )


def _print_check(result: CheckResult) -> int:
    for note in result.notes:
        print(f"[INFO] {note}", file=sys.stderr)
    for finding in result.findings:
        marker = "[ERROR]" if finding.severity == "error" else "[PERINGATAN]"
        print(f"{marker} {finding.format()}", file=sys.stderr)
    if result.ok:
        print(f"[OK] check {result.source}: bersih")
        return 0
    print(
        f"[ERROR] {len(result.findings)} temuan ({result.error_count} error) pada {result.source}",
        file=sys.stderr,
    )
    return 1


def _docx_report(outcome: BuildOutcome) -> BuildReport:
    output = None if outcome.dry_run else (str(outcome.files[0]) if outcome.files else None)
    manifest = (
        None if outcome.dry_run else (str(outcome.files[1]) if len(outcome.files) > 1 else None)
    )
    return BuildReport(
        kind="docx",
        source=str(outcome.source),
        output=output,
        manifest=manifest,
        warnings=outcome.warnings,
        targets=outcome.targets,
        notes=outcome.notes,
        dry_run=outcome.dry_run,
    )


def _check_report(result: CheckResult) -> CheckReport:
    issues = []
    for finding in result.findings:
        location = finding.file or str(result.source)
        if finding.line is not None:
            location = f"{location}:{finding.line}"
        issues.append(
            CliIssue(
                code=finding.rule,
                path=location,
                severity=finding.severity,
                message=finding.message,
            )
        )
    return CheckReport(
        kind="docx",
        source=str(result.source),
        issues=tuple(issues),
        warnings=result.notes,
    )


def _report_exit_code(report: CheckReport | BuildReport) -> int:
    if report.exit_code:
        return report.exit_code
    return 0 if report.ok else 1


def _handle_error(args: argparse.Namespace, error: BaseException, exit_code: int) -> int:
    if _json_output(args) and args.command in _JSON_COMMANDS:
        kind = _kind_from_input(cast("Path | None", getattr(args, "input", None)))
        issue = issue_from_exception(
            error,
            default_code="CLI-IO" if isinstance(error, OSError) else "CLI-ERROR",
        )
        if issue.path is None and getattr(args, "input", None) is not None:
            issue = CliIssue(
                code=issue.code,
                path=str(args.input),
                severity=issue.severity,
                message=issue.message,
            )
        if args.command == "build":
            report: CheckReport | BuildReport = BuildReport(
                kind=kind,
                issues=(issue,),
                exit_code=exit_code,
                dry_run=bool(getattr(args, "dry_run", False)),
            )
        else:
            report = CheckReport(kind=kind, issues=(issue,), exit_code=exit_code)
        emit_json(report)
        return exit_code
    print(f"[ERROR] {error}", file=sys.stderr)
    return exit_code


def _argument_report(
    command: str,
    input_path: str | None,
    exit_code: int,
    *,
    dry_run: bool = False,
) -> CheckReport | BuildReport:
    issue = CliIssue(
        code="CLI-ARGS",
        path=input_path,
        severity="error",
        message="argumen CLI tidak valid",
    )
    kind = _kind_from_input(Path(input_path) if input_path else None)
    if command == "build":
        return BuildReport(kind=kind, issues=(issue,), exit_code=exit_code, dry_run=dry_run)
    return CheckReport(kind=kind, issues=(issue,), exit_code=exit_code)


def _kind_from_input(path: Path | None) -> str | None:
    if path is None:
        return None
    return _SUFFIX_KIND.get(path.suffix.lower())


def _json_output(args: argparse.Namespace) -> bool:
    return bool(getattr(args, "json_output", False))


def _wants_json(arguments: Sequence[str]) -> bool:
    return "--json" in arguments


def _command_name(arguments: Sequence[str]) -> str | None:
    for token in arguments:
        if token in _JSON_COMMANDS or token == "doctor":
            return token
    return None


def _input_argument(arguments: Sequence[str]) -> str | None:
    command_index = next(
        (index for index, token in enumerate(arguments) if token in {"build", "check", "doctor"}),
        None,
    )
    if command_index is None:
        return None
    skip_value = False
    for token in arguments[command_index + 1 :]:
        if skip_value:
            skip_value = False
            continue
        if token in {"--target", "--out", "--theme", "--sync"}:
            skip_value = True
            continue
        if not token.startswith("-"):
            return token
    return None


def _require_input(path: Path) -> Path:
    source = path.expanduser()
    if not source.exists():
        raise CliError(
            f"input tidak ditemukan: {source}",
            code="CLI-INPUT-MISSING",
            exit_code=2,
            path=str(source),
        )
    if not source.is_file():
        raise CliError(
            f"input harus berupa berkas, bukan direktori: {source}",
            code="CLI-INPUT-TYPE",
            exit_code=2,
            path=str(source),
        )
    return source


def _validate_theme(theme: str | None, kind: InputKind) -> None:
    if theme is None:
        return
    if kind is not InputKind.DECK:
        raise CliError(
            "--theme hanya valid untuk input .yaml",
            code="CLI-THEME-TARGET",
            exit_code=2,
        )
    if theme not in _THEMES:
        raise CliError(
            f"theme tidak valid: {theme}; pilihan: {', '.join(_THEMES)}",
            code="CLI-THEME",
            exit_code=2,
        )


def _validate_sync(sync: str | None, kind: InputKind) -> None:
    """Tolak ``--sync`` karena permukaan CLI tidak memiliki jalur sinkronisasi."""
    if sync is None:
        return
    if sync not in _SYNC_MODES:
        raise CliError(
            f"mode sync tidak valid: {sync}; pilihan: {', '.join(_SYNC_MODES)}",
            code="CLI-SYNC-MODE",
            exit_code=2,
        )
    target = "deck" if kind is InputKind.DECK else "Markdown"
    raise CliError(
        f"--sync tidak didukung untuk input {target}",
        code="CLI-SYNC-TARGET",
        exit_code=2,
    )


if __name__ == "__main__":
    raise SystemExit(main())
