"""
The first components: `button`, `small_button`, `safe_button`, `link`, `section`, `help_mark`.

Plain functions over raw ImGui, each calling it the same way every time, each
with its convention in its docstring, none owning state beyond what ImGui keys
by ID. Raw `imgui` stays usable beside them: they push what they need and pop
it before returning, and say nothing about anything else on the line.

Colours come from a palette: the `palette=` argument if given, else the one in
force (`imfeel.theme.current_palette`, which `use_palette` sets). Sizes are in
ems of the UI font (`imfeel.fonts.em`); every one is a module constant so the
demo can print what is applied. `DEFAULTS` lists them all.

**Four controls, four jobs** (docs/DEFAULTS.md I2): `button` (a 28 px frame),
`small_button` (a 22 px pane-row button), `link` (underlined text), and
`safe_button` (a button for dangerous actions that answers the mouse and
nothing else).

Values are lifted from pptmstr's `ui/widgets.py` and `ui/command_view.py`
(docs/DEFAULTS.md sections 4 and 5).
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from types import MappingProxyType

from imgui_bundle import imgui

from .fonts import UI_FONT_PX, em
from .palette import (
    LinkInks,
    Palette,
    button_colours,
    link_inks,
    to_imvec4,
    to_u32,
    well_colours,
)
from .shortcuts import escape_closes
from .theme import resolve_palette

# -- constants, in ems ---------------------------------------------------------------------

BUTTON_WIDTH_PRIMARY_EMS = 6.875
"""A form's main button ("launch", "save"): 110 px at a 16 px font. Put it first."""

BUTTON_WIDTH_SECONDARY_EMS = 5.625
"""A form's "cancel" / "close": 90 px at a 16 px font."""

SMALL_BUTTON_PADDING_EMS = (0.5, 0.25)
"""`small_button`'s frame padding, (8, 4) px at 16: the operator's "variant D"."""

SMALL_BUTTON_ROUNDING_EMS = 0.3125
"""`small_button`'s frame rounding, 5 px at 16 (the same as a button's)."""

SMALL_BUTTON_TEXT_EMS = 0.875
"""`small_button`'s text size, 14 px at 16: so its height is 14 + 2 x 4 = 22 px."""

LINK_UNDERLINE_DESCENT = 0.2
"""Where a link's underline is drawn: this much of the face's descent above the foot of its box."""

HELP_MARK = "(?)"
"""What the help button reads. The visible half of its label, so a test finds every one by it."""

HELP_WIDTH_EMS = 35.0
"""The explanation window's width, 560 px at 16 (less if the work area is narrower)."""

HELP_FLOOR_EMS = 7.5
"""The least an explanation's scrolling body is given, 120 px at 16."""

DIALOG_ITEM_SPACING_EMS = (0.625, 0.5)
"""A modal's item spacing, (10, 8) px at 16: looser than a pane's (8, 6)."""

DIALOG_FRAME_PADDING_EMS = (0.625, 0.375)
"""A modal's frame padding, (10, 6) px at 16."""

DIALOG_INNER_SPACING_EMS = (0.5, 0.375)
"""A modal's space between a control and its label, (8, 6) px at 16."""

DIALOG_WINDOW_PADDING_EMS = (1.0, 0.75)
"""A modal's edge, (16, 12) px at 16: of the order of the gaps inside it."""

DIALOG_CAPTION_EMS = 0.1875
"""The gap between a control and the dim caption under it, 3 px at 16."""

DIALOG_FIELD_EMS = 0.75
"""The gap between two fields of one group, 12 px at 16."""

DIALOG_GROUP_EMS = 0.75
"""The gap on each side of the rule between two groups, 12 px at 16."""

DIALOG_WIDTH_EMS = 38.75
"""One width for every modal form, 620 px at 16."""

DIALOG_FIELD_WIDTH_EMS = 15.0
"""A combo or spinner with its label beside it, 240 px at 16."""

DIALOG_LABEL_COLUMN_EMS = 5.75
"""The column a fact's name is drawn in, 92 px at 16."""

NUL_SHOWN = "<NUL>"
"""What U+0000 is drawn as: ImGui takes C strings, so the rest would silently not be drawn."""

DEFAULTS: Mapping[str, float | tuple[float, float] | str] = MappingProxyType(
    {
        "BUTTON_WIDTH_PRIMARY_EMS": BUTTON_WIDTH_PRIMARY_EMS,
        "BUTTON_WIDTH_SECONDARY_EMS": BUTTON_WIDTH_SECONDARY_EMS,
        "SMALL_BUTTON_PADDING_EMS": SMALL_BUTTON_PADDING_EMS,
        "SMALL_BUTTON_ROUNDING_EMS": SMALL_BUTTON_ROUNDING_EMS,
        "SMALL_BUTTON_TEXT_EMS": SMALL_BUTTON_TEXT_EMS,
        "LINK_UNDERLINE_DESCENT": LINK_UNDERLINE_DESCENT,
        "HELP_MARK": HELP_MARK,
        "HELP_WIDTH_EMS": HELP_WIDTH_EMS,
        "HELP_FLOOR_EMS": HELP_FLOOR_EMS,
        "DIALOG_ITEM_SPACING_EMS": DIALOG_ITEM_SPACING_EMS,
        "DIALOG_FRAME_PADDING_EMS": DIALOG_FRAME_PADDING_EMS,
        "DIALOG_INNER_SPACING_EMS": DIALOG_INNER_SPACING_EMS,
        "DIALOG_WINDOW_PADDING_EMS": DIALOG_WINDOW_PADDING_EMS,
        "DIALOG_CAPTION_EMS": DIALOG_CAPTION_EMS,
        "DIALOG_FIELD_EMS": DIALOG_FIELD_EMS,
        "DIALOG_GROUP_EMS": DIALOG_GROUP_EMS,
        "DIALOG_WIDTH_EMS": DIALOG_WIDTH_EMS,
        "DIALOG_FIELD_WIDTH_EMS": DIALOG_FIELD_WIDTH_EMS,
        "DIALOG_LABEL_COLUMN_EMS": DIALOG_LABEL_COLUMN_EMS,
    }
)
"""Every constant above by name: what the demo prints, and what its coverage check reads."""


# -- button, safe_button ----------------------------------------------------------------------


_BUTTON_COLOURS = 4


def _push_button_colours(p: Palette) -> None:
    """
    The fills a button is drawn in, and its label's ink: the palette's, so a button drawn with an
    explicit `palette=` is readable in it (a light palette's fill under a dark style's text is
    not). `_BUTTON_COLOURS` of them.
    """
    colours = button_colours(p)
    imgui.push_style_color(imgui.Col_.button, to_imvec4(colours.rest))
    imgui.push_style_color(imgui.Col_.button_hovered, to_imvec4(colours.hovered))
    imgui.push_style_color(imgui.Col_.button_active, to_imvec4(colours.active))
    imgui.push_style_color(imgui.Col_.text, to_imvec4(p.text))


def button(label: str, *, width: float | None = None, palette: Palette | None = None) -> bool:
    """
    A regular button: `imgui.button` in the palette's tinted fills. True the frame it is clicked.

    Convention: the frame is the style's (28 px tall at 16: font + 2 x 6 padding, rounding
    5, set by `apply_style`); the fills are opaque and tinted toward `accent` by the
    palette's `button_tint`, so a button reads as one with no outline; hover and held are
    each 0.16 further, and its label is the palette's `text`. `width` is in ems, or `None` for
    the label's own; the two named widths (`BUTTON_WIDTH_PRIMARY_EMS`,
    `BUTTON_WIDTH_SECONDARY_EMS`) are what a form's buttons use, primary first. Disable with
    `imgui.begin_disabled()`, as any button. Everything pushed is popped before it returns.
    """
    p = resolve_palette(palette)
    _push_button_colours(p)
    try:
        size = imgui.ImVec2(0.0 if width is None else em(width), 0.0)
        return bool(imgui.button(label, size))
    finally:
        imgui.pop_style_color(_BUTTON_COLOURS)


def safe_button(label: str, *, width: float | None = None, palette: Palette | None = None) -> bool:
    """
    A `button` that answers the mouse and nothing else: for an action that cannot be undone.

    Convention (pptmstr `command_view._clicked`): `imgui.button` is also true on the frame
    keyboard navigation activates it, which is Space or Enter with the button focused;
    the mouse was not released on that frame. So this is true only when the button
    reports a press **and** the left mouse button was released this frame, which is the
    one thing keyboard activation never does. Looks exactly like `button`. Pair it with
    a caption saying so (pptmstr shows "mouse only"); arming delays and confirm timeouts
    are the app's policy, not this component's.
    """
    return button(label, width=width, palette=palette) and bool(
        imgui.is_mouse_released(imgui.MouseButton_.left)
    )


# -- small_button -------------------------------------------------------------------------------


def _small_padding() -> imgui.ImVec2:
    return imgui.ImVec2(em(SMALL_BUTTON_PADDING_EMS[0]), em(SMALL_BUTTON_PADDING_EMS[1]))


def _small_text_px() -> float:
    """The pushed text size, a *base* size like every `push_font` size, so DPI multiplies it."""
    return SMALL_BUTTON_TEXT_EMS * UI_FONT_PX


def small_button(label: str, *, palette: Palette | None = None) -> bool:
    """
    `imgui.small_button`'s replacement: the pane-row button (a copy, "N earlier lines", a
    filter chip, a card's action). Same label, same id, true the frame it is clicked.

    Convention: `imgui.small_button` forces `frame_padding.y` to 0, so no style value can
    give it room; this draws `imgui.button` under its own text size (0.875 em, a 14 px
    bake drawn one to one), padding (0.5, 0.25) em and rounding 0.3125 em: 22 px tall at
    16. Its label sits on the baseline of the text it shares a line with. Fills as
    `button`. `begin_disabled` reaches it as any button. Everything pushed is popped.
    """
    line_ascent = imgui.get_font_baked().ascent
    imgui.push_font(None, _small_text_px())
    imgui.push_style_var(imgui.StyleVar_.frame_padding, _small_padding())
    imgui.push_style_var(imgui.StyleVar_.frame_rounding, em(SMALL_BUTTON_ROUNDING_EMS))
    _push_button_colours(resolve_palette(palette))
    try:
        return _on_the_line(label, line_ascent)
    finally:
        imgui.pop_style_color(_BUTTON_COLOURS)
        imgui.pop_style_var(2)
        imgui.pop_font()


def _on_the_line(label: str, line_ascent: float) -> bool:
    """
    The button, moved down so its label's baseline is the line's text baseline.

    `align_text_base_line` lowers a button until its label's top meets the line's text top
    (the window's `curr_line_text_base_offset`). That is meeting baselines only for one
    face size; the label here is smaller than the text beside it, whose ascent is `lift`
    larger, so the offset the flag reads is raised by `lift` for this one button. `ItemSize`
    then ends the line and keeps its offset in `prev_line_text_base_offset`, where
    `same_line` takes it back for the next item; that is set to where a line-face text top
    lands on the label's baseline, so text after the button meets the label too. The flag
    only moves a button down: a line that begins with text drawn at its very top begins
    with `small_button_line` instead.
    """
    dc = imgui.internal.get_current_window().dc
    held = float(dc.curr_line_text_base_offset)
    lift = float(line_ascent) - float(imgui.get_font_baked().ascent)
    dc.curr_line_text_base_offset = held + lift
    try:
        return bool(
            imgui.internal.button_ex(
                label,
                imgui.ImVec2(0.0, 0.0),
                imgui.internal.ButtonFlagsPrivate_.align_text_base_line,
            )
        )
    finally:
        dc.prev_line_text_base_offset = max(held, float(imgui.get_style().frame_padding.y) - lift)


def small_button_width(text: str) -> float:
    """The width `small_button` draws `text` at, at its own text size and padding."""
    imgui.push_font(None, _small_text_px())
    try:
        return float(imgui.calc_text_size(text).x) + 2.0 * em(SMALL_BUTTON_PADDING_EMS[0])
    finally:
        imgui.pop_font()


def small_button_line() -> float:
    """
    Begin a line of text that a `small_button` will end: the text is set down by the room
    between a button's top and its label's baseline, less the text's larger ascent, so the
    button can stay at the line's top and still meet it. What `align_text_to_frame_padding`
    is to a framed widget, at this button's padding and not the pane's, so the line stays
    one button tall. Answers how far the text is set down, for a caller placing the line.
    """
    line_ascent = float(imgui.get_font_baked().ascent)
    imgui.push_font(None, _small_text_px())
    try:
        lift = line_ascent - float(imgui.get_font_baked().ascent)
    finally:
        imgui.pop_font()
    down = max(0.0, em(SMALL_BUTTON_PADDING_EMS[1]) - lift)
    dc = imgui.internal.get_current_window().dc
    dc.curr_line_text_base_offset = max(float(dc.curr_line_text_base_offset), down)
    return down


# -- link ---------------------------------------------------------------------------------------


def link(
    label: str,
    *,
    inks: LinkInks | None = None,
    ident: str | None = None,
    palette: Palette | None = None,
) -> bool:
    """
    A text link: `label` underlined, true on the frame it is clicked. `ident` is the string
    its id is made from where that is not `label`, so a control that was a button keeps
    the button's id; the part of `label` after `##` is not drawn.

    Convention: `imgui.text_link` line for line through `imgui.internal` (the box is the
    label's size at the line's text baseline offset, `ItemSize(size, 0)`, `ButtonBehavior`,
    the hand cursor, the underline, the label) with inks of its own: `link_inks(palette)`,
    each state at least 4.5:1 on every surface a link stands on and moving **away** from
    the surface (the stock link brightens toward it on a light theme). The underline is the
    text's own ink, 1 px, 0.2 of the descent above the box's foot. On the line's baseline
    wherever text is, one text line tall.

    Under `begin_disabled` it answers false, is drawn in `inks.disabled` with no underline
    and no hand cursor, in that ink and not at the style's alpha (`text_link` applies the
    alpha twice and nothing of it reads).
    """
    window = imgui.internal.get_current_window()
    if window.skip_items:
        return False
    used = link_inks(resolve_palette(palette)) if inks is None else inks
    shown = label.split("##", 1)[0]
    item = imgui.get_id(label if ident is None else ident)
    dc = window.dc
    pos = imgui.ImVec2(dc.cursor_pos.x, dc.cursor_pos.y + dc.curr_line_text_base_offset)
    size = imgui.calc_text_size(label, None, True)
    box = imgui.internal.ImRect(pos, imgui.ImVec2(pos.x + size.x, pos.y + size.y))
    imgui.internal.item_size(size, 0.0)
    if not imgui.internal.item_add(box, item):
        return False
    context = imgui.get_current_context()
    disabled = bool(context.current_item_flags & imgui.ItemFlags_.disabled.value)
    pressed, hovered, held = imgui.internal.button_behavior(box, item, False, False)
    imgui.internal.render_nav_cursor(box, item)
    if disabled:
        ink = used.disabled
    else:
        if hovered:
            imgui.set_mouse_cursor(imgui.MouseCursor_.hand)
        ink = used.pressed if held else used.hovered if hovered else used.rest
        descent = imgui.get_font_baked().descent * context.font_baked_scale
        y = box.max.y + float(math.floor(descent * LINK_UNDERLINE_DESCENT))
        window.draw_list.add_line(
            imgui.ImVec2(box.min.x, y), imgui.ImVec2(box.max.x, y), to_u32(ink)
        )
    window.draw_list.add_text(box.min, to_u32(ink), shown)
    return bool(pressed) and not disabled


def link_width(label: str) -> float:
    """The width `link` draws `label` at: its text's, there being no padding."""
    return float(imgui.calc_text_size(label, None, True).x)


# -- section ------------------------------------------------------------------------------------


def section(label: str, *, palette: Palette | None = None) -> None:
    """
    A dim heading with a rule above it: `spacing()`, `separator()`, `label` in `text_dim`,
    `spacing()`.

    Convention: shared so two panes that are tab-mates divide themselves identically; a
    difference of one `spacing()` between them reads as one of the two being broken. The
    rule is the style's `separator` colour (`border`).
    """
    imgui.spacing()
    imgui.separator()
    imgui.text_colored(to_imvec4(resolve_palette(palette).text_dim), label)
    imgui.spacing()


# -- dialogs, and help_mark -----------------------------------------------------------------------


@contextmanager
def dialog_style(palette: Palette | None = None) -> Iterator[None]:
    """
    The style every modal form is drawn under: room between items, room inside frames,
    room between a control and its label, an edge in proportion to those
    (`DIALOG_*_EMS`), and its colours: one surface, with a child window and a scrollbar
    track showing the popup's own, and every frame a *well* in a second colour that moves
    toward `accent` when hovered or held (`well_colours`).

    Enter it **before** `begin_popup_modal` (a window reads its padding when it begins)
    and leave it after `end_popup`. A context manager so every way out of a draw pops what
    was pushed: a push left on the stack is an assertion in Dear ImGui, and until it fires
    it is every pane drawn at a modal's density. Ems and not pixels, so the proportions
    hold at whatever size the font is. Buttons are left as `apply_style` set them.
    """
    wells = well_colours(resolve_palette(palette))
    transparent = imgui.ImVec4(0.0, 0.0, 0.0, 0.0)
    pushed = 0
    coloured = 0
    try:
        for var, (x, y) in (
            (imgui.StyleVar_.item_spacing, DIALOG_ITEM_SPACING_EMS),
            (imgui.StyleVar_.frame_padding, DIALOG_FRAME_PADDING_EMS),
            (imgui.StyleVar_.item_inner_spacing, DIALOG_INNER_SPACING_EMS),
            (imgui.StyleVar_.window_padding, DIALOG_WINDOW_PADDING_EMS),
        ):
            imgui.push_style_var(var, imgui.ImVec2(em(x), em(y)))
            pushed += 1
        for slot, colour in (
            (imgui.Col_.child_bg, transparent),
            (imgui.Col_.scrollbar_bg, transparent),
            (imgui.Col_.frame_bg, to_imvec4(wells.rest)),
            (imgui.Col_.frame_bg_hovered, to_imvec4(wells.hovered)),
            (imgui.Col_.frame_bg_active, to_imvec4(wells.active)),
        ):
            imgui.push_style_color(slot, colour)
            coloured += 1
        yield
    finally:
        imgui.pop_style_color(coloured)
        imgui.pop_style_var(pushed)


def _advance_to(gap: float) -> None:
    """
    Leave `gap` pixels between the last item and the next, where the style would leave
    `item_spacing.y`. Wider is an item of the difference, so the window's content bounds
    follow it; narrower moves the cursor back over spacing already added.
    """
    spacing = imgui.get_style().item_spacing
    extra = gap - spacing.y
    if extra > 0.0:
        imgui.push_style_var(imgui.StyleVar_.item_spacing, imgui.ImVec2(spacing.x, 0.0))
        imgui.dummy(imgui.ImVec2(0.0, extra))
        imgui.pop_style_var()
    elif extra < 0.0:
        imgui.set_cursor_pos_y(imgui.get_cursor_pos_y() + extra)


def dialog_caption() -> None:
    """Before the dim line that describes the control above it, so the line belongs to it."""
    _advance_to(em(DIALOG_CAPTION_EMS))


def dialog_field() -> None:
    """Before a control that starts a new field within a group."""
    _advance_to(em(DIALOG_FIELD_EMS))


def dialog_group(*, rule: bool = True) -> None:
    """Between two groups of controls: the same room on each side of a rule, or that room once."""
    gap = em(DIALOG_GROUP_EMS)
    _advance_to(gap)
    if not rule:
        return
    spacing = imgui.get_style().item_spacing
    imgui.push_style_var(imgui.StyleVar_.item_spacing, imgui.ImVec2(spacing.x, 0.0))
    imgui.separator()
    imgui.dummy(imgui.ImVec2(0.0, gap))
    imgui.pop_style_var()


def dialog_body_room(
    work_height: float, top: float, padding: float, footer: float, floor: float
) -> float:
    """
    How tall a dialog's scrolling body may be for the buttons under it to be on the display:
    what is left of `work_height` after the `top` of the window, the `padding` at its bottom
    and the `footer` the buttons take. Never less than `floor`.
    """
    return max(floor, work_height - top - padding - footer)


def begin_dialog_body(
    body_id: str, footer: float, floor: float, area_height: float | None = None
) -> None:
    """
    Begin the child a dialog's fields are drawn in: as tall as what is drawn in it, up to
    `dialog_body_room`, scrolling past that. The buttons are items of the window itself,
    drawn after `imgui.end_child`, so they stay where they are and on the display.

    `footer` is how tall the buttons were last frame, or zero before the first (one row).
    The height to fit in is the one auto-resize fits the window to: the work area less the
    style's safe-area margin at each end (measured on Dear ImGui 1.92.8: 694 of a
    700-pixel area); bounded to the whole area, the window is that margin short of its
    content and scrolls by it, buttons included. `area_height` bounds it to less.
    """
    style = imgui.get_style()
    viewport = imgui.get_main_viewport()
    height = viewport.work_size.y if area_height is None else area_height
    room = dialog_body_room(
        height - 2.0 * style.display_safe_area_padding.y,
        imgui.get_cursor_pos().y,
        style.window_padding.y,
        footer or imgui.get_frame_height_with_spacing() + style.item_spacing.y,
        floor,
    )
    imgui.set_next_window_size_constraints(
        imgui.ImVec2(0.0, 0.0), imgui.ImVec2(imgui.FLT_MAX, room)
    )
    imgui.begin_child(body_id, imgui.ImVec2(0.0, 0.0), imgui.ChildFlags_.auto_resize_y)


_HELP_TAG = "help:"
_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def printable(text: str) -> str:
    """
    `text` as it can be drawn whole: every U+0000 replaced by `NUL_SHOWN` and every lone
    surrogate by its code point spelled out (`<U+D800>`). Dear ImGui's binding refuses a
    string holding a lone surrogate with `TypeError`, and a row that raises while it draws
    can be neither read nor answered.
    """
    return _LONE_SURROGATE.sub(
        lambda found: f"<U+{ord(found.group()):04X}>", text.replace("\x00", NUL_SHOWN)
    )


def help_showing() -> bool:
    """
    Whether an explanation opened by `help_mark` is up, as Dear ImGui's popup stack has it.

    For the dialog under it, asked before it draws anything: with keyboard navigation off
    a key is read by whoever asks `is_key_pressed`, and the Escape that closes an
    explanation would close the dialog under it on the same frame.
    """
    stack = imgui.get_current_context().open_popup_stack
    for at in range(stack.size()):
        window = stack[at].window
        if window is not None and f"###{_HELP_TAG}" in window.name:
            return True
    return False


def help_mark_width() -> float:
    """The room a `(?)` takes on a line, the gap before it included."""
    return link_width(HELP_MARK) + imgui.get_style().item_spacing.x


def help_mark(
    mark: str, title: str, paragraphs: Sequence[str], *, palette: Palette | None = None
) -> bool:
    """
    A small `(?)` beside the item drawn before it, and behind it a modal whose title is what
    it explains, whose body is `paragraphs` and whose one button closes it. Escape closes it
    too (no key repeat). True while the modal is up.

    Convention: **the one way an explanation is drawn**, so each looks and behaves as the
    others do, and so that nothing but a press of this button puts a paragraph of
    explanation in front of the user. The mark is a `link`. The modal is `dialog_style`,
    `HELP_WIDTH_EMS` wide (less if the work area is narrower), centred in the work area on
    every frame and not only the first (it is fitted to its text a frame after it appears,
    and one that grew from where it first stood would grow off the display with its
    button), and no taller than the area. It is opened from where the button is, which
    inside a dialog is inside that dialog's popup: Dear ImGui stacks it over that one and
    closing it returns to it, so the dialog keeps what it held. What the dialog has to do
    for itself is not read Escape meanwhile (`help_showing`). `mark` is unique among the
    marks of the window it is drawn in.
    """
    p = resolve_palette(palette)
    name = f"{title}###{_HELP_TAG}{mark}"
    imgui.same_line()
    if link(f"{HELP_MARK}##{mark}", palette=p):
        imgui.open_popup(name)
    if not imgui.is_popup_open(name):
        return False
    viewport = imgui.get_main_viewport()
    width = min(em(HELP_WIDTH_EMS), viewport.work_size.x)
    # Its own scope, for a mark drawn outside any dialog; inside one the values pushed
    # are the ones already in force.
    with dialog_style(p):
        imgui.set_next_window_pos(
            imgui.ImVec2(
                viewport.work_pos.x + viewport.work_size.x / 2.0,
                viewport.work_pos.y + viewport.work_size.y / 2.0,
            ),
            imgui.Cond_.always,
            imgui.ImVec2(0.5, 0.5),
        )
        imgui.set_next_window_size_constraints(
            imgui.ImVec2(width, 0.0), imgui.ImVec2(width, viewport.work_size.y)
        )
        opened, _ = imgui.begin_popup_modal(
            name,
            None,
            imgui.WindowFlags_.always_auto_resize | imgui.WindowFlags_.no_move,
        )
        if not opened:
            return False
        # The footer is the gap `dialog_group` leaves, with its rule, and one row of buttons.
        style = imgui.get_style()
        footer = (
            2.0 * em(DIALOG_GROUP_EMS)
            + style.separator_size
            + imgui.get_frame_height_with_spacing()
        )
        begin_dialog_body("##explanation", footer, em(HELP_FLOOR_EMS))
        imgui.push_text_wrap_pos(0.0)
        for at, paragraph in enumerate(paragraphs):
            if at:
                dialog_field()
            imgui.text_colored(to_imvec4(p.text), printable(paragraph))
        imgui.pop_text_wrap_pos()
        imgui.end_child()
        dialog_group()
        closed = button("close", width=BUTTON_WIDTH_SECONDARY_EMS, palette=p)
        if closed:
            imgui.close_current_popup()
        else:
            escape_closes()  # one Escape, one layer: the dialog under this asks after
        imgui.end_popup()
    return True


__all__ = [
    "BUTTON_WIDTH_PRIMARY_EMS",
    "BUTTON_WIDTH_SECONDARY_EMS",
    "DEFAULTS",
    "DIALOG_CAPTION_EMS",
    "DIALOG_FIELD_EMS",
    "DIALOG_FIELD_WIDTH_EMS",
    "DIALOG_FRAME_PADDING_EMS",
    "DIALOG_GROUP_EMS",
    "DIALOG_INNER_SPACING_EMS",
    "DIALOG_ITEM_SPACING_EMS",
    "DIALOG_LABEL_COLUMN_EMS",
    "DIALOG_WIDTH_EMS",
    "DIALOG_WINDOW_PADDING_EMS",
    "HELP_FLOOR_EMS",
    "HELP_MARK",
    "HELP_WIDTH_EMS",
    "LINK_UNDERLINE_DESCENT",
    "NUL_SHOWN",
    "SMALL_BUTTON_PADDING_EMS",
    "SMALL_BUTTON_ROUNDING_EMS",
    "SMALL_BUTTON_TEXT_EMS",
    "LinkInks",
    "begin_dialog_body",
    "button",
    "dialog_body_room",
    "dialog_caption",
    "dialog_field",
    "dialog_group",
    "dialog_style",
    "help_mark",
    "help_mark_width",
    "help_showing",
    "link",
    "link_width",
    "printable",
    "safe_button",
    "section",
    "small_button",
    "small_button_line",
    "small_button_width",
]
