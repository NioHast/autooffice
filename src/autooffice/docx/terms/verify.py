"""Verifikasi invariant istilah pada DOCX.

Modul ini memuat :func:`verify_terms` beserta helper status istilah. Modul
hanya bergantung pada :mod:`autooffice.docx.terms.model` dan helper DOCX kanonis;
tidak ada impor balik ke ``apply`` atau package induk ``terms``.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from lxml import etree

from ..package import names
from ..package.paragraphs import paragraph_style_id, paragraph_text
from .glossary import Glossary
from .model import (
    FOREIGN_TERM_STYLE,
    REVIEW_TERM_STYLE,
    MarkerError,
    ParagraphModel,
    StyleResolver,
    TermMatch,
    TextChar,
    _iter_all_paragraphs,
    build_paragraph_model,
    direct_en_us,
    direct_italic,
    direct_style_id,
    iter_ignored_markers,
    iter_markers,
    match_prose_terms,
    styled_spans,
)


@dataclass(frozen=True)
class TermsVerifyReport:
    violations: tuple[str, ...]
    warnings: tuple[str, ...] = ()


def _unique_runs(chars: Sequence[TextChar | None]) -> list[etree._Element]:
    runs: list[etree._Element] = []
    seen: set[int] = set()
    for char in chars:
        if char is None or id(char.run) in seen:
            continue
        seen.add(id(char.run))
        runs.append(char.run)
    return runs


def _run_italic(run: etree._Element, resolver: StyleResolver) -> bool:
    """True bila run memakai italic langsung atau style karakter italic."""

    if direct_italic(run):
        return True
    style_id = direct_style_id(run)
    return style_id is not None and resolver.resolve(style_id).italic is True


def _non_prose_violations(
    label: str,
    model: ParagraphModel,
    glossary: Glossary,
    resolver: StyleResolver,
    *,
    allow_uniform_italic: bool,
) -> list[str]:
    """Pelanggaran styling istilah di luar paragraf prosa.

    Hanya paragraf caption yang seragam italic yang dilewati untuk
    pemeriksaan italic manual, karena italic tersebut berasal dari spec
    caption. Heading, sel tabel, cover, dan TOC tetap diperiksa.
    """

    violations: list[str] = []
    runs = _unique_runs(model.chars)
    term_styled_runs: set[int] = set()
    for run in runs:
        style_id = direct_style_id(run)
        if style_id not in {FOREIGN_TERM_STYLE, REVIEW_TERM_STYLE}:
            continue
        term_styled_runs.add(id(run))
        text = paragraph_text(run).strip()
        violations.append(
            f"{label}: run berstyle {style_id} {text!r} berada di paragraf "
            "non-prosa; styling istilah hanya untuk paragraf prosa body dan catatan kaki."
        )

    if allow_uniform_italic and runs and all(_run_italic(run, resolver) for run in runs):
        return violations

    for match in match_prose_terms(model.text, glossary):
        if not match.entry.italic:
            continue
        chars = model.chars[match.start : match.end]
        if any(char is not None and id(char.run) in term_styled_runs for char in chars):
            continue
        if any(char is not None and _run_italic(char.run, resolver) for char in chars):
            violations.append(
                f"{label}: istilah {match.entry.term!r} di paragraf non-prosa "
                "memakai italic manual, bukan teks biasa."
            )
    return violations


def _term_status(
    model: ParagraphModel,
    match: TermMatch,
    resolver: StyleResolver,
) -> str:
    chars = model.chars[match.start : match.end]
    if not chars or any(char is None for char in chars):
        return "plain"
    styles = [direct_style_id(char.run) for char in chars]  # type: ignore[union-attr]
    if all(style == FOREIGN_TERM_STYLE for style in styles):
        return "styled"
    if all(style in {FOREIGN_TERM_STYLE, REVIEW_TERM_STYLE} for style in styles):
        return "review"
    if all(
        style == FOREIGN_TERM_STYLE or resolver.effective_italic(char.run)  # type: ignore[union-attr]
        for style, char in zip(styles, chars, strict=True)
    ):
        return "direct"
    return "plain"


def verify_terms(
    package: object,
    glossary: Glossary,
    *,
    detect_styles: Sequence[str] | None = None,
) -> TermsVerifyReport:
    """Periksa seluruh invariant istilah pada package di luar teks kode."""

    resolver = StyleResolver(package)
    violations: list[str] = []
    warnings: list[str] = []
    known_terms = {entry.term.casefold() for entry in glossary.entries.values()}
    language_failures: set[int] = set()

    for entry in _iter_all_paragraphs(package, detect_styles=detect_styles):
        if entry.skipped or entry.code:
            continue
        model = build_paragraph_model(
            entry.paragraph,
            entry.relations,
            detect_styles=detect_styles,
        )
        if not model.text and not model.ignored_texts:
            continue

        try:
            markers = list(iter_markers(model.text))
        except MarkerError as exc:
            violations.append(f"{entry.label}: {exc}")
            markers = []
        for marker in markers:
            violations.append(
                f"{entry.label}: masih ada penanda {marker.raw} "
                "(belum di-apply atau belum diputuskan)."
            )

        try:
            ignored_markers = list(iter_ignored_markers(model))
        except MarkerError as exc:
            violations.append(f"{entry.label}: {exc}")
            ignored_markers = []
        for marker in ignored_markers:
            violations.append(
                f"{entry.label}: penanda {marker.raw} berada di "
                "field/hyperlink eksternal dan tidak diubah."
            )

        if entry.non_body:
            violations.extend(
                _non_prose_violations(
                    entry.label,
                    model,
                    glossary,
                    resolver,
                    allow_uniform_italic=names.is_caption_style(
                        paragraph_style_id(entry.paragraph)
                    ),
                )
            )
            continue

        for match in match_prose_terms(model.text, glossary):
            if not match.entry.italic:
                continue
            chars = model.chars[match.start : match.end]
            status = _term_status(model, match, resolver)
            if status == "plain":
                violations.append(
                    f"{entry.label}: istilah {match.entry.term!r} muncul "
                    "sebagai teks biasa tanpa style IstilahAsing."
                )
            elif status == "direct":
                warnings.append(
                    f"direct formatting: istilah {match.entry.term!r} "
                    f"({entry.label.lower()}) memakai italic manual tanpa style "
                    "IstilahAsing."
                )

            for run in _unique_runs(chars):
                if id(run) in language_failures:
                    continue
                if direct_style_id(run) in {FOREIGN_TERM_STYLE, REVIEW_TERM_STYLE}:
                    continue
                if direct_en_us(run):
                    language_failures.add(id(run))
                    text = paragraph_text(run).strip()
                    violations.append(
                        f"{entry.label}: run {text!r} memuat istilah "
                        f"italic=yes {match.entry.term!r} dan memakai direct "
                        "w:lang en-US tanpa style IstilahAsing."
                    )

        for span in styled_spans(model, FOREIGN_TERM_STYLE):
            if span.casefold() not in known_terms:
                violations.append(
                    f"{entry.label}: run IstilahAsing berisi {span!r}, bukan istilah di glosarium."
                )

        seen_foreign_term_runs: set[int] = set()
        for char in model.chars:
            if char is None or id(char.run) in seen_foreign_term_runs:
                continue
            if direct_style_id(char.run) != FOREIGN_TERM_STYLE:
                continue
            seen_foreign_term_runs.add(id(char.run))
            text = paragraph_text(char.run).strip()
            if not resolver.effective_italic(char.run, entry.paragraph):
                violations.append(
                    f"{entry.label}: run IstilahAsing {text!r} tidak "
                    "efektif italic (w:i dimatikan atau style tidak punya w:i)."
                )
            lang = resolver.effective_lang(char.run, entry.paragraph)
            if not lang or lang.casefold() != "en-us":
                violations.append(
                    f"{entry.label}: run IstilahAsing {text!r} memakai "
                    f"w:lang {lang!r}, bukan en-US."
                )

    return TermsVerifyReport(
        violations=tuple(violations),
        warnings=tuple(warnings),
    )


__all__ = [
    "TermsVerifyReport",
    "verify_terms",
]
