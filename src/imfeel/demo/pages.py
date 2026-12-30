"""
The demo's windows, one per component family, and the registry that lists them.

Each page (in `controls`, `text`, `scrolling`, `theming`) draws a window's content: the default,
its states, and a `Convention: ...` label naming the rule. Numbers come from the library's own
constants (`Demo.constants`), never typed here. A `Page` also **declares** what it shows
(`module.name`); `tests/test_demo.py` runs every page and checks each declaration against what
was drawn, and the library's exported defaults against the declarations: a default no page shows
is not a default.

A state that cannot be forced in Dear ImGui (hover, held) is shown two ways: live, under the
pointer, and as a **specimen** drawn with the colours the library derives for it
(`button_colours`, `link_inks`), labelled as one.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .controls import buttons, links, sections
from .imscribe_features import diff_page, find_page, markdown_page, stream_page
from .scrolling import list_page, scroll_page, shortcuts_page
from .state import Demo
from .text import text_and_fields
from .theming import palette_page, rendering_page, theme_page
from .values_page import combo_page, values_page


@dataclass(frozen=True)
class Page:
    """One dockable window: its key, title, dock, how it is drawn, and what it declares."""

    key: str
    title: str
    dock: str
    draw: Callable[[Demo], None]
    shows: frozenset[str]


def _shows(module: str, *names: str) -> frozenset[str]:
    return frozenset(f"{module}.{name}" for name in names)


PAGES: tuple[Page, ...] = (
    Page(
        "buttons",
        "Buttons",
        "left",
        buttons,
        _shows(
            "widgets",
            "button",
            "small_button",
            "safe_button",
            "small_button_line",
            "small_button_width",
            "BUTTON_WIDTH_PRIMARY_EMS",
            "BUTTON_WIDTH_SECONDARY_EMS",
            "SMALL_BUTTON_TEXT_EMS",
            "SMALL_BUTTON_PADDING_EMS",
            "SMALL_BUTTON_ROUNDING_EMS",
        )
        | _shows("palette", "button_colours", "BUTTON_STEP"),
    ),
    Page(
        "links",
        "Links",
        "left",
        links,
        _shows("widgets", "link", "link_width", "LINK_UNDERLINE_DESCENT")
        | _shows("palette", "link_inks", "LINK_FLOOR", "LINK_RISE"),
    ),
    Page(
        "sections",
        "Sections and dialogs",
        "left",
        sections,
        _shows(
            "widgets",
            "section",
            "help_mark",
            "help_showing",
            "help_mark_width",
            "printable",
            "dialog_style",
            "dialog_caption",
            "dialog_field",
            "dialog_group",
            "begin_dialog_body",
            "dialog_body_room",
            "HELP_MARK",
            "HELP_WIDTH_EMS",
            "HELP_FLOOR_EMS",
            "NUL_SHOWN",
            "DIALOG_ITEM_SPACING_EMS",
            "DIALOG_FRAME_PADDING_EMS",
            "DIALOG_INNER_SPACING_EMS",
            "DIALOG_WINDOW_PADDING_EMS",
            "DIALOG_CAPTION_EMS",
            "DIALOG_FIELD_EMS",
            "DIALOG_GROUP_EMS",
            "DIALOG_WIDTH_EMS",
            "DIALOG_FIELD_WIDTH_EMS",
            "DIALOG_LABEL_COLUMN_EMS",
        )
        | _shows("palette", "well_colours", "WELL_HOVERED", "WELL_ACTIVE"),
    ),
    Page(
        "text",
        "Notices and fields",
        "left",
        text_and_fields,
        _shows(
            "extras",
            "notice",
            "Notice",
            "Tone",
            "Help",
            "over_window",
            "ellipsis",
            "ellipsis_by",
            "flat_line",
            "path_tail",
            "hint_colour",
            "multiline_input",
            "Revert",
            "wants_send",
            "begin_context_menu",
            "LOUD_BAR_EMS",
            "LOUD_FILL_ALPHA",
            "ELLIPSIS",
            "PATH_ELLIPSIS",
            "MULTILINE_HEIGHT_EMS",
            "MULTILINE_CAPTION",
            "CTRL_ENTER_SUBMITS",
        ),
    ),
    Page(
        "scroll",
        "Scroll area",
        "center",
        scroll_page,
        _shows(
            "scroll",
            "scroll_area",
            "ScrollArea",
            "scroll_area_keys",
            "scroll_window",
            "SCROLL_WINDOW_FLAGS",
            "edge_scroll",
            "follow_tail",
            "wheels_here",
            "FOOT_TOLERANCE_PX",
            "PAGE_OVERLAP_LINES",
            "EDGE_BASE_SPEED",
            "EDGE_GAIN",
            "EDGE_MAX_SPEED",
            "EDGE_MAX_FRAME_S",
        )
        | _shows("palette", "scrollbar_alphas", "SCROLLBAR_TRACK_FLOOR", "SCROLLBAR_GRAB_FLOOR"),
    ),
    Page(
        "list",
        "List",
        "center",
        list_page,
        _shows(
            "listview",
            "list_view",
            "Selection",
            "MULTI_SELECT_FLAGS",
            "ROW_HEIGHT_EMS",
            "ROW_PADDING_X_EMS",
            "ROW_EDGE_BAR_EMS",
        ),
    ),
    Page(
        "shortcuts",
        "Shortcuts",
        "center",
        shortcuts_page,
        _shows("shortcuts", "shortcut", "Scope", "copy_shortcut", "escape_closes"),
    ),
    Page(
        "palette",
        "Palette",
        "right",
        palette_page,
        _shows(
            "palette",
            "Palette",
            "COLOUR_ROLES",
            "rgb",
            "rgba8",
            "to_u32",
            "to_imvec4",
            "hex_of",
            "with_",
            "extras",
            "contrast_ratio",
            "THEMES",
            "DEFAULT_THEME",
            "DEFAULT_PALETTE",
            "get_theme",
        ),
    ),
    Page(
        "theme",
        "Theme",
        "right",
        theme_page,
        _shows(
            "theme",
            "apply_style",
            "style_colours",
            "current_palette",
            "use_palette",
            "resolve_palette",
            "METRICS",
            "METRIC_SETS",
            "ORBITAL_METRICS",
            "StyleMetrics",
            "MODAL_DIM",
        )
        | _shows("palette", "with_alpha"),
    ),
    Page(
        "rendering",
        "imscribe rendering",
        "right",
        rendering_page,
        _shows(
            "fonts",
            "DEFAULT_RENDERING",
            "RenderingConfig",
            "load_fonts",
            "load_ui_fonts",
            "load_typeset_fonts",
            "Fonts",
            "PROSE_FAMILY",
            "Role",
            "RoleStyle",
            "Slot",
            "ROLE_DEFAULTS",
            "LEADING",
            "role_px",
            "role_pitch",
            "SIZE_STEPS",
            "TEXT_SCALES",
            "HEADINGS",
            "Heading",
            "heading_px",
            "PARAGRAPH_GAP_EM",
            "CODE_GAP_EM",
            "SELECTION_ALPHA",
            "FILL_ALPHA",
            "EMPHASIS_ALPHA",
            "UI_FONT_PX",
            "BASE_FONT_PX",
            "em",
            "imscribe_theme",
            "imscribe_palette",
            "BOLD_FILE",
        ),
    ),
    Page(
        "markdown",
        "imscribe markdown",
        "center",
        markdown_page,
        _shows(
            "imscribe",
            "TypesetView",
            "Theme",
            "Palette",
            "TypesetUnavailable",
            "parse_markdown",
            "MarkdownDocument",
            "MarkdownText",
            "MarkdownCode",
            "MarkdownTable",
            "MarkdownRule",
            "MarkdownConverter",
            "Description",
            "ColumnAlign",
            "Align",
            "Spacing",
            "DARK_PALETTE",
            "DEFAULT_PALETTE",
        )
        | _shows(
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
        ),
    ),
    Page(
        "stream",
        "imscribe stream",
        "center",
        stream_page,
        _shows("imscribe", "MarkdownStream", "TypesetStreamView"),
    ),
    Page(
        "diff",
        "imscribe diff",
        "center",
        diff_page,
        _shows(
            "imscribe",
            "Diff",
            "TypesetDiffView",
            "DiffLayout",
            "DiffPalette",
            "SyntaxColour",
            "language_for",
            "FileDiff",
            "Hunk",
            "DiffRow",
            "RowKind",
            "TypesetDiffFences",
            "HostFor",
            "Hosted",
            "HostedDiff",
        ),
    ),
    Page(
        "find",
        "imscribe find",
        "center",
        find_page,
        _shows("imscribe", "Finder", "FindIndex", "Match"),
    ),
    Page(
        "values",
        "Value controls",
        "left",
        values_page,
        _shows(
            "values",
            "COARSE",
            "FINE",
            "SLIDER_STEPS",
            "slider_float",
            "slider_int",
            "drag_float",
            "drag_int",
            "vslider_float",
            "vslider_int",
            "combo",
            "key_step",
            "Axis",
        ),
    ),
    Page(
        "combo",
        "Combo colours",
        "right",
        combo_page,
        _shows(
            "palette",
            "header_colours",
            "HeaderColours",
            "header_surfaces",
            "composite",
            "FRAME_FLOOR",
            "SELECTED_FLOOR",
            "HOVERED_FLOOR",
            "APART_FLOOR",
            "TEXT_FLOOR",
            "BAR_FLOOR",
            "BAR_ON_FILL_FLOOR",
        )
        | _shows("theme", "combo_contrasts", "Contrast"),
    ),
)

PAGES_BY_KEY: dict[str, Page] = {page.key: page for page in PAGES}


def all_declared() -> frozenset[str]:
    """Everything the pages declare they show."""
    out: set[str] = set()
    for page in PAGES:
        out |= page.shows
    return frozenset(out)
