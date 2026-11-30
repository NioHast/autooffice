"""Deteksi deck yang terlalu monoton secara struktural.

Modul ini murni: menerima ``DeckIR`` dan mengembalikan temuan tanpa membaca
berkas, menulis output, atau menyentuh template. Empat aturan memakai ambang
yang sama seperti kontrak kualitas deck:

1. prosa lebih dari 30 persen slide isi pada deck minimal empat slide;
2. satu layout muncul lebih dari 50 persen slide isi pada deck minimal enam
   slide;
3. tidak ada layout visual sama sekali;
4. tiga slide prosa berurutan.

Slide isi adalah semua slide kecuali ``cover`` dan ``closing``. Rasio memakai
slide isi sebagai penyebut, sedangkan ambang jumlah slide memakai total slide.
``cover`` dan ``closing`` tetap dipindai aturan visual dan aturan urutan.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from ..errors import DECK_FLAT
from ..model.ir import DeckIR, SlideIR
from ..template.spec import LAYOUT_NAMES

PROSE_LAYOUT = "prose"
STRUCTURAL_LAYOUTS: frozenset[str] = frozenset({"cover", "closing"})
VISUAL_LAYOUT_NAMES: tuple[str, ...] = (
    "image-full",
    "image-split",
    "image-split-cards",
    "table",
    "chart",
    "chart-split",
    "diagram",
    "cards-3",
    "cards-2",
    "comparison",
    "matrix",
    "flow",
)
VISUAL_LAYOUTS: frozenset[str] = frozenset(VISUAL_LAYOUT_NAMES)
AVAILABLE_VISUAL_LAYOUT_NAMES: tuple[str, ...] = tuple(
    name for name in VISUAL_LAYOUT_NAMES if name in LAYOUT_NAMES
)
PROSE_RECOMMENDATION = (
    "Gunakan cards-2, cards-3, image-split, image-split-cards, table, chart, "
    "atau list untuk bagian ini."
)
NO_VISUAL_RECOMMENDATION = (
    "Gunakan image-split, image-split-cards, cards-2, cards-3, diagram, table, "
    "atau chart untuk bagian ini."
)

RULE_PROSE_RATIO = "prose-ratio"
RULE_LAYOUT_RATIO = "layout-ratio"
RULE_NO_VISUAL = "no-visual"
RULE_PROSE_RUN = "prose-run"

PROSE_RATIO_PERCENT = 30
PROSE_RATIO_MIN_SLIDES = 4
LAYOUT_RATIO_PERCENT = 50
LAYOUT_RATIO_MIN_SLIDES = 6
PROSE_RUN_LIMIT = 3


@dataclass(frozen=True, slots=True)
class FlatIssue:
    """Satu temuan monoton deck dengan aturan, kode, path slide, dan pesan."""

    rule: str
    path: str
    message: str
    code: str = DECK_FLAT


def is_prose_slide(slide: SlideIR) -> bool:
    """True bila slide dihitung sebagai prosa naratif untuk aturan rasio.

    Body ``code`` dan ``quote`` memakai layout ``prose`` tetapi bukan paragraf
    prosa, sehingga tidak dihitung dan memutus urutan. Slide prose tanpa blok
    body tetap dianggap prosa karena IR minimal tidak selalu membawa payload.
    """
    if slide.layout != PROSE_LAYOUT:
        return False
    body = next((block for block in slide.blocks if block.slot == "body"), None)
    return body is None or body.kind == "text"


def check_flat(deck: DeckIR) -> tuple[FlatIssue, ...]:
    """Kembalikan semua pelanggaran monoton deck dalam urutan aturan stabil."""
    slides = deck.slides
    total = len(slides)
    body = tuple(
        (index, slide)
        for index, slide in enumerate(slides)
        if slide.layout not in STRUCTURAL_LAYOUTS
    )
    issues: list[FlatIssue] = []
    issues.extend(_prose_ratio_issue(body, total))
    issues.extend(_layout_ratio_issue(body, total))
    issues.extend(_no_visual_issue(slides))
    issues.extend(_prose_run_issues(slides))
    return tuple(issues)


def _prose_ratio_issue(
    body: Sequence[tuple[int, SlideIR]],
    total: int,
) -> tuple[FlatIssue, ...]:
    """Terapkan aturan prosa lebih dari 30 persen slide isi."""
    if total < PROSE_RATIO_MIN_SLIDES or not body:
        return ()
    prose = tuple(index for index, slide in body if is_prose_slide(slide))
    if len(prose) * 100 <= PROSE_RATIO_PERCENT * len(body):
        return ()
    percent = len(prose) * 100 / len(body)
    message = (
        f"prose memakai {len(prose)} dari {len(body)} slide isi "
        f"({percent:.1f}%); batas {PROSE_RATIO_PERCENT}%. "
        f"Slide prose: {_slide_path(prose)}. {PROSE_RECOMMENDATION}"
    )
    return (FlatIssue(RULE_PROSE_RATIO, _slide_path(prose), message),)


def _layout_ratio_issue(
    body: Sequence[tuple[int, SlideIR]],
    total: int,
) -> tuple[FlatIssue, ...]:
    """Terapkan aturan satu layout lebih dari 50 persen slide isi."""
    if total < LAYOUT_RATIO_MIN_SLIDES or not body:
        return ()
    counts = Counter(slide.layout for _, slide in body)
    layout, count = counts.most_common(1)[0]
    if count * 100 <= LAYOUT_RATIO_PERCENT * len(body):
        return ()
    indices = tuple(index for index, slide in body if slide.layout == layout)
    percent = count * 100 / len(body)
    message = (
        f"layout {layout} muncul pada {count} dari {len(body)} slide isi "
        f"({percent:.1f}%); batas {LAYOUT_RATIO_PERCENT}%. "
        f"Slide layout ini: {_slide_path(indices)}. {PROSE_RECOMMENDATION}"
    )
    return (FlatIssue(RULE_LAYOUT_RATIO, _slide_path(indices), message),)


def _no_visual_issue(slides: Sequence[SlideIR]) -> tuple[FlatIssue, ...]:
    """Terapkan aturan deck tanpa satu pun layout visual."""
    if any(slide.layout in VISUAL_LAYOUTS for slide in slides):
        return ()
    names = ", ".join(AVAILABLE_VISUAL_LAYOUT_NAMES)
    message = (
        f"tidak ada layout visual ({names}) pada {len(slides)} slide. {NO_VISUAL_RECOMMENDATION}"
    )
    return (FlatIssue(RULE_NO_VISUAL, "slides", message),)


def _prose_run_issues(slides: Sequence[SlideIR]) -> tuple[FlatIssue, ...]:
    """Terapkan aturan tiga slide prosa berurutan pada setiap rangkaian."""
    issues: list[FlatIssue] = []
    run: list[int] = []
    for index, slide in enumerate(slides):
        if is_prose_slide(slide):
            run.append(index)
            continue
        issues.extend(_prose_run_issue(slides, tuple(run)))
        run.clear()
    issues.extend(_prose_run_issue(slides, tuple(run)))
    return tuple(issues)


def _prose_run_issue(
    slides: Sequence[SlideIR],
    run: tuple[int, ...],
) -> tuple[FlatIssue, ...]:
    """Bentuk satu issue bila panjang rangkaian prosa melewati batas."""
    if len(run) < PROSE_RUN_LIMIT:
        return ()
    ids = ", ".join(slides[index].slide_id for index in run)
    message = (
        f"{len(run)} slide prose berurutan pada {_slide_path(run)} "
        f"(urutan: {ids}). {PROSE_RECOMMENDATION}"
    )
    return (FlatIssue(RULE_PROSE_RUN, _slide_path(run), message),)


def _slide_path(indices: Sequence[int]) -> str:
    """Path field untuk satu atau beberapa indeks slide berbasis nol."""
    return "slides[" + ",".join(str(index) for index in indices) + "]"


__all__ = [
    "AVAILABLE_VISUAL_LAYOUT_NAMES",
    "LAYOUT_RATIO_MIN_SLIDES",
    "LAYOUT_RATIO_PERCENT",
    "NO_VISUAL_RECOMMENDATION",
    "PROSE_LAYOUT",
    "PROSE_RATIO_MIN_SLIDES",
    "PROSE_RATIO_PERCENT",
    "PROSE_RECOMMENDATION",
    "PROSE_RUN_LIMIT",
    "RULE_LAYOUT_RATIO",
    "RULE_NO_VISUAL",
    "RULE_PROSE_RATIO",
    "RULE_PROSE_RUN",
    "STRUCTURAL_LAYOUTS",
    "VISUAL_LAYOUTS",
    "VISUAL_LAYOUT_NAMES",
    "FlatIssue",
    "check_flat",
    "is_prose_slide",
]
