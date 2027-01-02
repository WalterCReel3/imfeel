"""
The imscribe pages: every block kind and formula, justified versus ragged, selection and copy,
every theme's imscribe palette; a streamed reply; a diff; find.

Each section names the imscribe API it draws and records it with `Demo.shows("imscribe", ...)`;
`tests/test_demo.py` checks each name was drawn and appears in a label, and that every name in
`imscribe.__all__` is either declared by a page here or listed with a reason in
`imscribe_docs.NOT_SHOWN`. Text is not imfeel's job: these pages only configure imscribe's views
(`fonts.imscribe_theme`, `fonts.imscribe_palette`, `fonts.read_markdown`) and draw them inside
`scroll_area`s, so selection, copy, drag-edge scrolling and the keys are the library's own.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import cache
from typing import Any

from imgui_bundle import imgui

from .. import fonts, scroll, widgets
from ..fonts import em
from ..palette import THEMES, to_imvec4, to_u32
from .imscribe_docs import (
    BLOCKS,
    DIFF_AFTER,
    DIFF_BEFORE,
    DIFF_FENCE,
    FIND_NEEDLES,
    JUSTIFY_SAMPLE,
    STREAM_SCRIPT,
)
from .state import Demo

# -- the markdown page ----------------------------------------------------------------------------


@dataclass
class MarkdownState:
    rects: dict[str, tuple[float, float, float, float]] = field(default_factory=dict)
    views: dict[Any, Any] = field(default_factory=dict)


def _no_imscribe(d: Demo) -> bool:
    if d.typeset_ready():
        return False
    d.line("imscribe is not drawing in this run (its fonts did not load): nothing to show here.")
    return True


def _themed_view(
    d: Demo, s: MarkdownState, name: str, source: str, config: Any, palette: Any
) -> Any:
    """A kept `TypesetView` of `source` set in `config` (a `RenderingConfig`) and `palette`."""
    from imscribe import TypesetView

    key = (config, id(palette))
    view = s.views.get((name, key))
    if view is None:
        theme = fonts.imscribe_theme(config)
        view = TypesetView(
            fonts.read_markdown(source, theme),
            theme=theme,
            palette=palette,
            math=True,
        )
        s.views[(name, key)] = view
    return view


def _rect(s: MarkdownState, name: str) -> None:
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    s.rects[name] = (float(lo.x), float(lo.y), float(hi.x), float(hi.y))


def markdown_page(d: Demo) -> None:
    s = d.store(MarkdownState)
    d.heading("imscribe markdown: every block kind")
    d.convention(
        "imscribe's TypesetView draws markdown read by parse_markdown (through "
        "fonts.read_markdown, with formulas on); the Theme is fonts.imscribe_theme and the "
        "Palette fonts.imscribe_palette. "
        "Headings, emphasis, nested and task lists, block quotes, tables with column alignment, "
        "fenced code with and without a language, links, rules and display and inline formulas are "
        "all in the document below. Select text and press Ctrl+C: the view copies it itself."
    )
    if _no_imscribe(d):
        return
    d.shows("imscribe", "TypesetView", "Theme", "Palette", "TypesetUnavailable")
    d.line(
        "A view that cannot draw raises TypesetUnavailable (imtypeset not found, or its fonts not "
        "loaded); this page is drawn, so it did not."
    )
    height = max(em(14.0), imgui.get_content_region_avail().y * 0.55)
    with scroll.scroll_area("##blocks", (0.0, height), border=True):
        d.draw_document("blocks", BLOCKS)
    _rect(s, "blocks")

    view = d.app.documents["blocks"]
    theme, _ = d.scribe()
    doc = fonts.read_markdown(BLOCKS, theme) if "doc" not in s.views else s.views["doc"]
    s.views["doc"] = doc
    kinds = Counter(type(b).__name__ for b in doc.blocks)
    d.line(
        "parse_markdown(source, theme, math=True) -> MarkdownDocument of "
        + ", ".join(f"{name} x{count}" for name, count in sorted(kinds.items()))
    )
    d.shows(
        "imscribe",
        "parse_markdown",
        "MarkdownDocument",
        "MarkdownText",
        "MarkdownCode",
        "MarkdownTable",
        "MarkdownRule",
    )
    tables = [b for b in doc.blocks if type(b).__name__ == "MarkdownTable"]
    for table in tables:
        d.line(
            "a MarkdownTable's aligns (ColumnAlign): "
            + ", ".join(str(a.name) for a in table.aligns)
            + "  (the header row of the table above reads left, centre, right)"
        )
    d.shows("imscribe", "ColumnAlign")
    d.heading("formulas: what the reader found")
    d.convention(
        "inline $...$, display $$...$$ and a math fence are all read as formulas; scale and line "
        "limit are pptmstr's (fonts.FORMULA_SCALE, FORMULA_LINES). Fractions, sums, integrals and "
        "roots are typeset; imscribe 0.2.0's builder refuses a matrix (pmatrix), an aligned "
        "environment and an unknown macro (MathRefused) and sets their source instead, as the "
        "document above shows. The reader calls all of them formulas (its state is `set` for "
        "each), so the table asks the library which it typeset and which it refused, and why."
    )
    d.constants(
        "fonts",
        (
            "FORMULA_SCALE",
            "FORMULA_LINES",
            "FORMULA_AIR",
            "FORMULA_AIR_PER_SCALE",
            "FORMULA_SCALE_STEPS",
        ),
    )
    tall = fonts.formula_scale((300.0, 40.0, 20.0)), fonts.formula_scale((300.0, 400.0, 20.0))
    d.line(
        f"formula_scale((width, height, line)) steps the scale down to FORMULA_LINES lines: a "
        f"formula 40 px tall at scale 1 in 20 px lines is set at {tall[0]:g}, one 400 px tall "
        f"(a stack of fractions) at {tall[1]:g}, never below 1"
    )
    fenced = fonts.math_fences_as_display("```math\nx^2\n```")
    d.line(
        f"math_fences_as_display rewrites a ```math fence to {fenced.strip()!r}; "
        f"read_markdown(source, theme) does that and parse_markdown(..., math=True) in one call "
        f"(measure= fits a formula to a pane width at read time: a resize later keeps the old "
        f"scale); math_ready() = {fonts.math_ready()}: the math face is in the atlas"
    )
    d.shows(
        "fonts",
        "FORMULA_SCALE",
        "FORMULA_LINES",
        "FORMULA_AIR",
        "FORMULA_AIR_PER_SCALE",
        "FORMULA_SCALE_STEPS",
        "formula_scale",
        "math_fences_as_display",
        "read_markdown",
        "math_ready",
    )
    formula_table(d, doc)
    d.line(
        f"mermaid: no imscribe or imtypeset renderer, so the fence is code "
        f"(replaced characters in the view: {view.replaced_characters})"
    )
    d.line(
        "This view was given blocks (fonts.read_markdown's MarkdownDocument), not the markdown "
        "text, so it has no source to copy from: its copy stays text, and the copy-as-Markdown "
        "box is on the stream and fenced-diff pages, whose views keep their source."
    )
    selection_and_copy(d, view, "blocks")
    justify_and_ragged(d, s)
    palettes_per_theme(d, s)
    d.shows("imscribe", "MarkdownConverter", "Description")
    from imscribe import MarkdownConverter

    described = MarkdownConverter(theme).describe(doc.blocks)
    d.line(
        f"MarkdownConverter(theme).describe(blocks) -> Description of {described.count} blocks "
        f"and {len(described.texts)} texts (the find page builds its index from it)"
    )
    survey_line(d)


@cache
def refusal(source: str, display: bool) -> str | None:
    """
    Why imtypeset's builder refuses this formula, `""` if it sets it, `None` if that is unknown.

    The reader's own `state` is "set" for every closed formula (imscribe leaves the decision to the
    library, and `formula_spans` answered nothing for a drawn view), so the table below asks the
    library the way a host can: a one-formula `imtypeset.Paragraph` is laid out and its
    `formulas()` say `refused` and the reason. The same sentence is what `Document.block_error`
    reports for the block once the view has drawn it (`scripts/display/formula.py` reads that).
    """
    try:
        import imtypeset

        flag = imtypeset.RunFlags.DisplayFormula if display else imtypeset.RunFlags.Formula
        run = imtypeset.Run(0, len(source), 0, 1.0, 0xFFFFFFFF, int(flag))
        paragraph = imtypeset.Paragraph(source, runs=[run], flags=imtypeset.TextFlags.Math)
        try:
            paragraph.layout(400.0)
            found = paragraph.formulas()
        finally:
            paragraph.close()
    except Exception:  # noqa: BLE001 -- the table says "unknown" rather than fail the page
        return None
    if not found:
        return None
    return str(found[0].reason) if found[0].refused else ""


def formula_table(d: Demo, doc: Any) -> None:
    """
    Each formula the reader found, with what the library did with it: **typeset**, or **refused**
    (set as its source in the code face). A column of its own, because the reader's `state` is
    "set" for both; the source is wrapped, not cut.
    """
    rows: list[tuple[str, str, str, str]] = []
    for block in doc.blocks:
        for f in getattr(block, "formulas", ()) or ():
            why = refusal(f.source, bool(f.display))
            if why is None:
                drawn, detail = "unknown", ""
            elif why:
                drawn, detail = "REFUSED: set as source", why
            else:
                drawn, detail = "typeset", ""
            rows.append(("display" if f.display else "inline", drawn, detail, f.source))
    flags = (
        imgui.TableFlags_.borders.value
        | imgui.TableFlags_.row_bg.value
        | imgui.TableFlags_.sizing_stretch_prop.value
    )
    for kind, drawn, detail, source in rows:
        d._emit(f"{kind}  {drawn}  {detail}  {source}")
    if imgui.begin_table("##formula_table", 4, flags):
        imgui.table_setup_column("kind", imgui.TableColumnFlags_.width_fixed.value)
        imgui.table_setup_column("drawn as", imgui.TableColumnFlags_.width_fixed.value)
        imgui.table_setup_column("source (and the library's reason, if refused)")
        imgui.table_setup_column("reader state", imgui.TableColumnFlags_.width_fixed.value)
        imgui.table_headers_row()
        for kind, drawn, detail, source in rows:
            refused = drawn.startswith("REFUSED")
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_unformatted(kind)
            imgui.table_next_column()
            ink = d.palette.warn if refused else d.palette.text
            imgui.text_colored(to_imvec4(ink), drawn)
            imgui.table_next_column()
            imgui.text_wrapped(source + (f"\n-> {detail}" if detail else ""))
            imgui.table_next_column()
            imgui.text_unformatted("set")
        imgui.end_table()
    d.line(
        f"{sum(1 for r in rows if r[1].startswith('REFUSED'))} of {len(rows)} formulas are refused "
        "by the library and drawn as their source; the reader's own state is `set` for all of "
        "them, which is why this table asks the library (imtypeset.Paragraph.formulas)."
    )


def selection_and_copy(d: Demo, view: Any, name: str) -> None:
    d.heading(f"selection and copy ({name})")
    d.convention(
        "drag to select, double-click for a word, triple-click for a line, Ctrl+A for the whole "
        "text of the view that last took the selection (owns_selection; not keyboard focus), "
        "Ctrl+C or the button to copy: that view puts selected_text on the clipboard itself. A "
        "drag carried past the edge scrolls the scroll_area around it (drag_scroll), with or "
        "without imscribe's own drag-edge scroll (imscribe 0.3.0 and later)."
    )
    if widgets.small_button(f"select_all##{name}"):
        view.select_all()
    imgui.same_line()
    if widgets.small_button(f"clear_selection##{name}"):
        view.clear_selection()
    imgui.same_line()
    if widgets.small_button(f"copy##{name}"):
        view.copy()
    text = view.selected_text
    text = text() if callable(text) else text
    d.line(
        f"owns_selection: {bool(view.owns_selection)}   selected_text: {len(text)} characters"
        + (f"  starting {text[:40]!r}" if text else "")
    )


def copy_as_markdown(d: Demo, view: Any, name: str, on: bool) -> bool:
    """
    A checkbox that sets `view.copy_format` to "markdown" (Ctrl+C and the copy button then write
    `selected_markdown`) or "text". Returns the box's state.

    `set_copy_format` is imscribe 0.4.0's: on 0.3.0 (the floor) the box is drawn disabled, with
    a label saying so, and the view keeps copying text. Only a view that has its Markdown source
    (a stream, or a view given a markdown string) is offered this: see `markdown_page`.
    """
    setter = getattr(view, "set_copy_format", None)
    if setter is None:
        imgui.begin_disabled()
    _, on = imgui.checkbox(f"copy as Markdown##{name}", on)
    if setter is None:
        imgui.end_disabled()
        d.line("copy_format needs imscribe 0.4.0 or later: this view copies text.")
        return False
    setter("markdown" if on else "text")
    d.line(f"copy_format: {view.copy_format}")
    return on


def justify_and_ragged(d: Demo, s: MarkdownState) -> None:
    from imscribe import Align, Spacing

    d.heading("justified versus ragged")
    d.convention(
        "the same paragraph in Align.JUSTIFY with Spacing.EXTRA_SPACE_ONLY (imscribe's own "
        "default) and in Align.LEFT with Spacing.FRENCH (imfeel's default, pptmstr's): "
        "RenderingConfig(align=..., spacing=...) names the members. Ragged breaking is imscribe's "
        "first-fit for non-justified blocks; PROSE_BREAKING_TOTAL_FIT_RAGGED, the old total-fit "
        "parameters, is not used (see the survey)."
    )
    d.line(
        f"Align members: {', '.join(a.name or '' for a in Align)}; Spacing: "
        f"{', '.join(m.name or '' for m in Spacing)}"
    )
    d.shows("imscribe", "Align", "Spacing")
    _, palette = d.scribe()
    base = d.app.rendering
    for label, cfg in (
        (
            "Align.JUSTIFY + Spacing.EXTRA_SPACE_ONLY",
            replace(base, align="JUSTIFY", spacing="EXTRA_SPACE_ONLY"),
        ),
        (
            "Align.LEFT + Spacing.FRENCH (the default)",
            replace(base, align="LEFT", spacing="FRENCH"),
        ),
    ):
        d.line(label)
        view = _themed_view(d, s, label, JUSTIFY_SAMPLE, cfg, palette)
        imgui.begin_child(
            f"##just{label[:12]}", imgui.ImVec2(0.0, em(7.0)), imgui.ChildFlags_.borders
        )
        view.draw(palette=palette)
        imgui.end_child()


def palettes_per_theme(d: Demo, s: MarkdownState) -> None:
    from imscribe import DARK_PALETTE, DEFAULT_PALETTE

    d.heading("every imfeel theme as an imscribe Palette")
    d.convention(
        "fonts.imscribe_palette(palette) maps imfeel's roles onto imscribe's Palette, role for "
        "role; the same short document below is drawn once per theme in that palette, on that "
        "theme's panel colour. imscribe's own DARK_PALETTE and DEFAULT_PALETTE are for a host "
        "that has no theme of its own."
    )
    d.line(
        f"imscribe.DARK_PALETTE (a {type(DARK_PALETTE).__name__}, dark ink for a dark window) and "
        f"imscribe.DEFAULT_PALETTE (a {type(DEFAULT_PALETTE).__name__}, ink for a light page) are "
        "what a host with no theme draws in"
    )
    d.shows("imscribe", "DARK_PALETTE", "DEFAULT_PALETTE")
    sample = (
        "### Heading\n\nProse with **bold**, `code` and a [link](https://example.com).\n\n"
        "> a quote\n"
    )
    for name, theme_palette in THEMES.items():
        scribe_palette = d.app.scribe_palettes.get(theme_palette)
        if scribe_palette is None:
            scribe_palette = d.app.scribe_palettes[theme_palette] = fonts.imscribe_palette(
                theme_palette
            )
        view = _themed_view(d, s, f"theme-{name}", sample, d.app.rendering, scribe_palette)
        imgui.push_style_color(imgui.Col_.child_bg, to_imvec4(theme_palette.panel))
        imgui.begin_child(f"##theme-{name}", imgui.ImVec2(0.0, em(7.5)), imgui.ChildFlags_.borders)
        imgui.text_colored(to_imvec4(theme_palette.text_dim), f"theme {name}")
        view.draw(palette=scribe_palette)
        imgui.end_child()
        imgui.pop_style_color()


# -- the stream page ------------------------------------------------------------------------------


@dataclass
class StreamState:
    stream: Any = None
    view: Any = None
    pos: int = 0
    rate: float = 60.0
    running: bool = True
    carry: float = 0.0
    follow: bool = True
    key: Any = None
    fed: int = 0
    copy_markdown: bool = False


def stream_page(d: Demo) -> None:
    from imscribe import MarkdownStream, TypesetStreamView

    s = d.store(StreamState)
    d.heading("TypesetStreamView: text that arrives a piece at a time")
    d.convention(
        "a MarkdownStream parses what is appended; a TypesetStreamView over it draws every frame "
        "and sets only what changed, so a paragraph still being written does not move the ones "
        "above. The scroll_area around it follows the tail (follow_tail): it stays at the foot "
        "while the reply grows, leaves on an upward wheel, Up/PageUp/Home or a drag upward, and "
        "resumes at the foot or on End."
    )
    d.shows("imscribe", "MarkdownStream", "TypesetStreamView")
    if _no_imscribe(d):
        return
    theme, palette = d.scribe()
    if s.view is None or s.key != (theme, palette):
        s.stream = MarkdownStream(theme, math=True)
        s.view = TypesetStreamView(s.stream, palette=palette, follow=False)
        s.key, s.pos, s.fed, s.carry = (theme, palette), 0, 0, 0.0
    _, s.running = imgui.checkbox("running", s.running)
    imgui.same_line()
    imgui.set_next_item_width(em(10.0))
    _, s.rate = imgui.slider_float("characters per second", s.rate, 5.0, 600.0, "%.0f")
    imgui.same_line()
    _, s.follow = imgui.checkbox("follow_tail", s.follow)
    imgui.same_line()
    if widgets.small_button("restart"):
        s.key = None
    if s.running and s.pos < len(STREAM_SCRIPT):
        s.carry += s.rate * float(imgui.get_io().delta_time)
        step = int(s.carry)
        if step:
            s.carry -= step
            piece = STREAM_SCRIPT[s.pos : s.pos + step]
            s.stream.append(piece)
            s.pos += len(piece)
            s.fed += 1
    height = em(14.0)  # short enough that the reply outgrows it and the tail is followed
    with scroll.scroll_area("##stream", (0.0, height), border=True, follow_tail=s.follow) as area:
        s.view.draw(palette=palette)
    d.line(
        f"fed {s.pos} of {len(STREAM_SCRIPT)} characters in {s.fed} appends; "
        f"area following: {area.following}  scrolled_by: {area.scrolled_by}  "
        f"scroll {area.scroll_y:.0f} / {area.scroll_max_y:.0f}"
    )
    s.copy_markdown = copy_as_markdown(d, s.view, "stream", s.copy_markdown)
    selection_and_copy(d, s.view, "stream")


# -- the diff page --------------------------------------------------------------------------------

_KEYWORDS = {"def", "for", "in", "return", "if", "else", "import", "from", "class", "print", "None"}
_TOKEN = re.compile(r'("[^"\n]*"|\'[^\'\n]*\'|#.*|\b\d+(?:\.\d+)?\b|\b[A-Za-z_]\w*\b)')


def python_syntax(lines: Any, language: str) -> list[list[tuple[int, int, int]]]:
    """
    A small highlighter in imscribe's `SyntaxColour` shape: `(lines, language)` to
    `(start, end, colour)` spans per line, coloured from the palette's `syntax_*` roles (which
    nothing else reads). A real app brings its own lexer; this one knows Python's keywords,
    strings, numbers and comments, and does nothing for another language.
    """
    from ..theme import current_palette

    p = current_palette()
    if language != "python":
        return [[] for _ in lines]
    out: list[list[tuple[int, int, int]]] = []
    for line in lines:
        spans: list[tuple[int, int, int]] = []
        for m in _TOKEN.finditer(line):
            tok = m.group(0)
            if tok[0] in "\"'":
                colour = p.syntax_string
            elif tok[0] == "#":
                colour = p.text_dim
            elif tok[0].isdigit():
                colour = p.syntax_number
            elif tok in _KEYWORDS:
                colour = p.syntax_keyword
            else:
                continue
            spans.append((m.start(), m.end(), to_u32(colour)))
        out.append(spans)
    return out


@dataclass
class DiffState:
    view: Any = None
    fenced: Any = None
    key: Any = None
    side_by_side: bool = False
    hunk: str = "-"
    copy_markdown: bool = False


def diff_page(d: Demo) -> None:
    from imscribe import (
        Diff,
        DiffLayout,
        RowKind,
        SyntaxColour,
        TypesetDiffFences,
        TypesetDiffView,
        TypesetView,
        language_for,
    )

    s = d.store(DiffState)
    d.heading("TypesetDiffView: a diff with syntax colouring")
    d.convention(
        "Diff.from_texts(before, after, label) is the model (pure: no window or font); "
        "TypesetDiffView(diff, theme, layout=..., syntax=...) draws it: unified or side by side "
        "(DiffLayout), with the palette's DiffPalette for the added and removed rows (the + and - "
        "in the gutter carry it when hue does not), a colour per token from a SyntaxColour "
        "callable the app supplies, and a click on a collapsed region to expand it. Selection "
        "copies the code and never the gutter."
    )
    d.shows("imscribe", "Diff", "TypesetDiffView", "DiffLayout", "DiffPalette", "SyntaxColour")
    if _no_imscribe(d):
        return
    theme, palette = d.scribe()
    d.line(
        f"language_for('totals.py') -> {language_for('totals.py')!r}; the highlighter "
        f"python_syntax is a SyntaxColour (lines, language) -> (start, end, colour) per line"
    )
    d.shows("imscribe", "language_for")
    key = (theme, palette)
    layout = DiffLayout.SIDE_BY_SIDE if s.side_by_side else DiffLayout.UNIFIED
    if s.view is None or s.key != key:
        diff = Diff.from_texts(DIFF_BEFORE, DIFF_AFTER, "totals.py")
        syntax: SyntaxColour = python_syntax
        s.view = TypesetDiffView(diff, theme, layout=layout, syntax=syntax, palette=palette)
        s.fenced = TypesetView(
            DIFF_FENCE,
            theme=theme,
            palette=palette,
            host_for=TypesetDiffFences(syntax=syntax),
            math=True,
        )
        s.key = key
    view = s.view
    _, s.side_by_side = imgui.checkbox("DiffLayout.SIDE_BY_SIDE", s.side_by_side)
    wanted = DiffLayout.SIDE_BY_SIDE if s.side_by_side else DiffLayout.UNIFIED
    if view.layout != wanted:
        view.set_layout(wanted)
    imgui.same_line()
    if widgets.small_button("next_hunk"):
        view.next_hunk()
    imgui.same_line()
    if widgets.small_button("previous_hunk"):
        view.previous_hunk()
    imgui.same_line()
    if widgets.small_button("select_all##diff"):
        view.select_all()
    imgui.same_line()
    if widgets.small_button("copy##diff"):
        view.copy()
    diff = view.diff
    rows = Counter(row.kind for _, _, row in diff.rows())
    d.line(
        f"{len(diff.files)} FileDiff, {sum(len(f.hunks) for f in diff.files)} Hunk, "
        + "DiffRow by RowKind: "
        + ", ".join(f"{kind.name} x{rows.get(kind, 0)}" for kind in RowKind)
        + f"; view: {view.row_count} rows, current_hunk {view.current_hunk}, "
        f"selected_text {len(view.selected_text())} characters"
    )
    d.shows("imscribe", "FileDiff", "Hunk", "DiffRow", "RowKind")
    pal = palette.diff
    d.line(
        f"Palette.diff is a {type(pal).__name__}: add {pal.add:#x}, remove {pal.remove:#x}, "
        f"add_fill {pal.add_fill:#x}, remove_fill {pal.remove_fill:#x}, gutter {pal.gutter:#x}"
    )
    with scroll.scroll_area("##diff", (0.0, em(15.0)), border=True, horizontal=True):
        view.draw(palette=palette)
    d.heading("a fenced diff inside markdown")
    d.convention(
        "TypesetView(host_for=TypesetDiffFences(syntax=...)) draws a fenced diff or patch block as "
        "a "
        "diff view in the block's place: a HostFor answers each block with a Hosted (here a "
        "HostedDiff around a TypesetDiffView) that has a height, a draw and the text a copy "
        "gives."
    )
    d.shows("imscribe", "TypesetDiffFences", "HostFor", "Hosted", "HostedDiff")
    imgui.begin_child("##fenced", imgui.ImVec2(0.0, em(13.0)), imgui.ChildFlags_.borders)
    s.fenced.draw(palette=palette)
    imgui.end_child()
    s.copy_markdown = copy_as_markdown(d, s.fenced, "fenced", s.copy_markdown)
    hosts = s.fenced.hosts
    d.line(f"hosts held by the view: {len(hosts)}  drawn last frame: {s.fenced.hosts_drawn}")


# -- the find page --------------------------------------------------------------------------------


@dataclass
class FindState:
    finder: Any = None
    needle: str = ""
    key: Any = None
    aligned: bool = True
    revealed: int = -1
    rects: dict[str, tuple[float, float, float, float]] = field(default_factory=dict)
    marked: int = -1
    found: int = 0
    scrolled_to: float = 0.0
    area_y: float = 0.0


def find_page(d: Demo) -> None:
    from imscribe import Finder, FindIndex, MarkdownConverter

    s = d.store(FindState)
    d.heading("Finder and FindIndex: search a document")
    d.convention(
        "FindIndex.of(description.blocks) is the searchable text of a document, built once; a "
        "Finder keeps a needle over it, the matches, the current one and the marks. The view "
        "paints the marks (set_marks), scroll_to brings the current Match into view inside the "
        "scroll_area, and next/previous step. Table cells are searched; formula source is not."
    )
    d.shows("imscribe", "Finder", "FindIndex", "Match")
    if _no_imscribe(d):
        return
    theme, palette = d.scribe()
    view = d.document_view("find", BLOCKS)
    key = (theme, palette)
    if s.finder is None or s.key != key:
        doc = fonts.read_markdown(BLOCKS, theme)
        described = MarkdownConverter(theme).describe(doc.blocks)
        s.finder = Finder(FindIndex.of(described.blocks))
        s.aligned = tuple(view.texts) == tuple(described.texts)
        s.key, s.marked, s.revealed = key, -1, -1
        if s.needle:
            s.found = len(s.finder.search(s.needle))
    finder = s.finder
    imgui.set_next_item_width(em(14.0))
    changed, text = imgui.input_text_with_hint("##needle", "find in the document", s.needle)
    s.rects["needle"] = _item(imgui)
    if changed and text != s.needle:
        s.needle = text
        s.found = len(finder.search(text))
        s.revealed = 0
    for needle in FIND_NEEDLES:
        imgui.same_line()
        if widgets.small_button(f"{needle}##n"):
            s.needle = needle
            s.found = len(finder.search(needle))
            s.revealed = 0
    imgui.same_line()
    if widgets.small_button("Previous"):
        if finder.previous() is not None:
            s.revealed = 0
    s.rects["previous"] = _item(imgui)
    imgui.same_line()
    if widgets.small_button("Next"):
        if finder.next() is not None:
            s.revealed = 0
    s.rects["next"] = _item(imgui)
    match = finder.match
    d.line(
        f"{s.found} found; status {finder.status() or '-'}; current "
        f"{'none' if match is None else f'block {match.block}, [{match.start}, {match.end})'}; "
        f"{len(finder.marks()) if s.aligned else 0} marks drawn; "
        f"view texts match the index: {s.aligned}"
    )
    if view.scrolled:
        s.scrolled_to = float(imgui.get_scroll_y())
    height = max(em(12.0), imgui.get_content_region_avail().y - em(2.0))
    with scroll.scroll_area("##find", (0.0, height), border=True) as area:
        revision = getattr(finder, "revision", 0)
        if s.marked != revision:
            s.marked = revision
            view.set_marks(finder.marks() if s.aligned else None)
        if s.revealed == 0 and match is not None:
            view.scroll_to(match.block, match.start, align=0.3)
            s.revealed = -1
        view.draw(palette=palette)
    s.area_y = float(area.scroll_y)
    d.line(
        f"scroll_y {area.scroll_y:.0f} / {area.scroll_max_y:.0f}  scrolled_by: {area.scrolled_by}"
    )


def _item(imgui_module: Any) -> tuple[float, float, float, float]:
    lo, hi = imgui_module.get_item_rect_min(), imgui_module.get_item_rect_max()
    return (float(lo.x), float(lo.y), float(hi.x), float(hi.y))


def survey_line(d: Demo) -> None:
    """How many of imscribe's public names the demo draws, and how many it lists with a reason."""
    import imscribe

    from .imscribe_docs import NOT_SHOWN

    total = len(imscribe.__all__)
    d.line(
        f"imscribe.__all__ has {total} names: {total - len(NOT_SHOWN)} are drawn by the imscribe "
        f"pages and {len(NOT_SHOWN)} are listed with the reason they are not "
        "(imscribe_docs.NOT_SHOWN; tests/test_demo.py keeps the two lists whole)"
    )
