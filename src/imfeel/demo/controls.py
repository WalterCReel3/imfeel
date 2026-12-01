"""Pages for buttons, links, sections, help marks and dialogs."""

from __future__ import annotations

from dataclasses import dataclass

from imgui_bundle import imgui

from .. import fonts, palette, shortcuts, widgets
from ..fonts import em
from ..palette import contrast_ratio, link_inks, to_imvec4, well_colours
from .state import Demo, hex_label

Colour = tuple[float, float, float, float]


@dataclass
class ButtonsState:
    plain: int = 0
    safe: int = 0
    primary: int = 0
    small: int = 0
    nav_on: bool = False


@dataclass
class LinksState:
    clicks: int = 0
    ident_clicks: int = 0


@dataclass
class SectionsState:
    opened: int = 0
    form_text: str = "a draft"
    form_pick: int = 0
    last_modal_result: str = "never opened"


def _states_row(d: Demo, key: str, rest: Colour, hover: Colour, held: Colour) -> None:
    """Specimens of a button's states, each drawn with the fill the library derives for it."""
    d.line("States (live: point at it and press; specimens: forced fills):")
    for label, fill in (("rest", rest), ("hover", hover), ("held", held)):
        for slot in (imgui.Col_.button, imgui.Col_.button_hovered, imgui.Col_.button_active):
            imgui.push_style_color(slot, to_imvec4(fill))
        imgui.push_id(f"{key}-{label}")
        # raw ImGui with the derived fill: the library's own call would push its own colours
        if key == "small":
            _raw_small(label)
        else:
            imgui.button(label)
        imgui.pop_id()
        imgui.pop_style_color(3)
        imgui.same_line()
    imgui.new_line()


def _raw_small(label: str) -> None:
    pad = widgets.SMALL_BUTTON_PADDING_EMS
    imgui.push_font(None, widgets.SMALL_BUTTON_TEXT_EMS * fonts.UI_FONT_PX)
    imgui.push_style_var(imgui.StyleVar_.frame_padding, imgui.ImVec2(em(pad[0]), em(pad[1])))
    imgui.button(label)
    imgui.pop_style_var()
    imgui.pop_font()


def buttons(d: Demo) -> None:
    s = d.store(ButtonsState)
    p = d.palette
    b = palette.button_colours(p)

    d.heading("button")
    d.convention(
        "an opaque fill tinted toward the accent by the palette's button_tint, no outline; hover "
        "and held are each BUTTON_STEP further. 28 px tall at a 16 px font (font + 2 x 0.375 em). "
        "A form's buttons use the two named widths, primary first. Disable with begin_disabled."
    )
    if widgets.button("Auto width"):
        s.primary += 1
    imgui.same_line()
    if widgets.button("Primary", width=widgets.BUTTON_WIDTH_PRIMARY_EMS):
        s.primary += 1
    imgui.same_line()
    if widgets.button("Secondary", width=widgets.BUTTON_WIDTH_SECONDARY_EMS):
        s.primary += 1
    imgui.same_line()
    imgui.text(f"clicks: {s.primary}")
    d.shows("widgets", "button")
    _states_row(d, "button", b.rest, b.hovered, b.active)
    d.line(
        f"button_colours(palette): rest {hex_label(b.rest)}  hover {hex_label(b.hovered)}  "
        f"held {hex_label(b.active)}"
    )
    imgui.begin_disabled()
    widgets.button("Disabled")
    imgui.end_disabled()
    imgui.same_line()
    imgui.text_colored(to_imvec4(p.text_dim), "begin_disabled")
    d.constants("widgets", ("BUTTON_WIDTH_PRIMARY_EMS", "BUTTON_WIDTH_SECONDARY_EMS"))
    d.constants("palette", ("BUTTON_STEP",))
    d.line(f"button_tint of this palette: {p.button_tint:g}")
    d.shows("palette", "button_colours")

    d.heading("small_button")
    d.convention(
        "the pane-row button (a copy, 'N earlier lines', a filter chip): text 0.875 em, padding "
        "(0.5, 0.25) em, rounding 0.3125 em, so 22 px tall at 16; its label sits on the baseline "
        "of the text it shares a line with, and a line that begins with text starts with "
        "small_button_line."
    )
    widgets.small_button_line()
    imgui.text("Text, then a small button:")
    imgui.same_line()
    if widgets.small_button("copy"):
        s.small += 1
    imgui.same_line()
    imgui.text(f"text after it ({s.small})")
    d.shows("widgets", "small_button", "small_button_line")
    d.line(
        f"small_button_width('N earlier lines') = "
        f"{widgets.small_button_width('N earlier lines'):g} px"
    )
    d.shows("widgets", "small_button_width")
    _states_row(d, "small", b.rest, b.hovered, b.active)
    imgui.begin_disabled()
    widgets.small_button("disabled")
    imgui.end_disabled()
    d.constants(
        "widgets",
        ("SMALL_BUTTON_TEXT_EMS", "SMALL_BUTTON_PADDING_EMS", "SMALL_BUTTON_ROUNDING_EMS"),
    )

    d.heading("safe_button")
    d.convention(
        "for an action that cannot be undone: true only when the mouse button was released on it "
        "(pptmstr command_view._clicked). Keyboard navigation is off in imfeel, so Space and Enter "
        "never press a button; turn it on below to see the difference. Looks exactly like button."
    )
    if widgets.safe_button("safe_button", width=widgets.BUTTON_WIDTH_PRIMARY_EMS):
        s.safe += 1
    imgui.same_line()
    if imgui.button("imgui.button"):
        s.plain += 1
    d.line(f"safe_button presses: {s.safe}    plain imgui.button presses: {s.plain}")
    d.shows("widgets", "safe_button")
    io = imgui.get_io()
    changed, s.nav_on = imgui.checkbox(
        "Demo only: keyboard navigation on (imfeel never does)", s.nav_on
    )
    if changed:
        flag = imgui.ConfigFlags_.nav_enable_keyboard.value
        io.config_flags = (io.config_flags | flag) if s.nav_on else (io.config_flags & ~flag)
    if s.nav_on:
        d.note(
            "Tab until a button is focused, then Space or Enter: the plain one counts, not safe."
        )
    else:
        d.note(
            "Keyboard navigation is off, as in pptmstr: no button has keyboard focus, so none is "
            "ever 'focused' and Space and Enter do nothing."
        )


def links(d: Demo) -> None:
    s = d.store(LinksState)
    p = d.palette
    inks = link_inks(p)
    d.heading("link")
    d.convention(
        "underlined text in four inks, each at least 4.5:1 on every surface a link stands on and "
        "moving away from the surface (lighter on hover on a dark theme, darker on a light one: "
        "never toward the ground, as the stock link does). Disabled: its own ink, no underline. "
        "A link sits on its line's baseline and is one text line tall."
    )
    if widgets.link("A live link (click me)"):
        s.clicks += 1
    imgui.same_line()
    imgui.text(f"clicks: {s.clicks}")
    d.shows("widgets", "link")
    imgui.begin_disabled()
    widgets.link("A disabled link")
    imgui.end_disabled()
    imgui.same_line()
    imgui.text_colored(to_imvec4(p.text_dim), "own ink, no underline")
    d.text("link_inks(palette), a specimen of each state:")
    for label, ink in (
        ("rest", inks.rest),
        ("hovered", inks.hovered),
        ("pressed", inks.pressed),
        ("disabled", inks.disabled),
    ):
        d.swatch(ink, f"{label:<9}{hex_label(ink)}  {contrast_ratio(ink, p.panel):.2f}:1 on panel")
    d.shows("palette", "link_inks")
    d.line(
        f"link_width('A live link (click me)') = "
        f"{widgets.link_width('A live link (click me)'):g} px"
    )
    d.shows("widgets", "link_width")
    if widgets.link("same label##first", ident="shared-id"):
        s.ident_clicks += 1
    imgui.same_line()
    imgui.text(f"id from ident=, only the text before '##' drawn ({s.ident_clicks})")
    d.constants("widgets", ("LINK_UNDERLINE_DESCENT",))
    d.constants("palette", ("LINK_FLOOR", "LINK_RISE"))


def sections(d: Demo) -> None:
    s = d.store(SectionsState)
    d.heading("section")
    d.convention(
        "a dim heading with a rule above it: spacing, separator, the label in text_dim, spacing. "
        "Every pane divides itself the same way, so a difference of one spacing reads as a bug."
    )
    imgui.text("The heading above this paragraph is a section; here is another:")
    widgets.section("Another section")
    d.shows("widgets", "section")

    d.heading("help_mark")
    d.convention(
        "the one way an explanation is drawn: a (?) link beside the item, opening a modal whose "
        "title says what it explains, 35 em wide, centred, with one close button; Escape closes "
        "it. Nothing but a press puts a paragraph of explanation in front of the user."
    )
    imgui.text("Approval gate")
    widgets.help_mark(
        "gate",
        "What the gate does",
        [
            "Every tool call is held for review unless the rung in force admits it.",
            "The explanation is behind a question mark, so the line it explains stays one row.",
        ],
    )
    d.shows("widgets", "help_mark", "help_showing", "help_mark_width")
    d.line(
        f"help_mark_width() = {widgets.help_mark_width():g} px; "
        f"help_showing(): {widgets.help_showing()}"
    )
    d.constants("widgets", ("HELP_MARK", "HELP_WIDTH_EMS", "HELP_FLOOR_EMS", "NUL_SHOWN"))

    d.heading("dialog_style")
    d.convention(
        "the style a modal form is drawn under: looser spacing, an edge in proportion, one "
        "surface, "
        "and every field a 'well' that moves toward the accent when hovered. The preview below is "
        "drawn under it inside a child; the button opens a real modal whose body is "
        "begin_dialog_body."
    )
    imgui.begin_child("##dialog-preview", imgui.ImVec2(0.0, em(13.0)), imgui.ChildFlags_.borders)
    with widgets.dialog_style():
        imgui.text("Name")
        widgets.dialog_caption()
        imgui.text_disabled("caption, 3 px under its control")
        widgets.dialog_field()
        imgui.set_next_item_width(em(widgets.DIALOG_FIELD_WIDTH_EMS))
        _, s.form_text = imgui.input_text("##name", s.form_text)
        widgets.dialog_field()
        imgui.set_next_item_width(em(widgets.DIALOG_FIELD_WIDTH_EMS))
        _, s.form_pick = imgui.combo("##pick", s.form_pick, ["first", "second"])
        widgets.dialog_group()
        widgets.button("Save", width=widgets.BUTTON_WIDTH_PRIMARY_EMS)
        imgui.same_line()
        widgets.button("Cancel", width=widgets.BUTTON_WIDTH_SECONDARY_EMS)
    imgui.end_child()
    d.shows(
        "widgets",
        "dialog_style",
        "dialog_caption",
        "dialog_field",
        "dialog_group",
        "begin_dialog_body",
        "dialog_body_room",
        "printable",
    )
    if widgets.button("Open the modal"):
        imgui.open_popup("Demo dialog")
        s.opened += 1
    imgui.same_line()
    imgui.text(s.last_modal_result)
    _modal(d, s)
    d.constants(
        "widgets",
        (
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
        ),
    )
    w = well_colours(d.palette)
    d.line(
        f"wells (well_colours): rest {hex_label(w.rest)}  hover {hex_label(w.hovered)}  "
        f"held {hex_label(w.active)}"
    )
    d.shows("palette", "well_colours")
    d.line(
        "dialog_body_room(work_height=700, top=40, padding=8, footer=34, floor=80) = "
        f"{widgets.dialog_body_room(700.0, 40.0, 8.0, 34.0, 80.0):g} px: what a modal's "
        "begin_dialog_body may be tall, so its buttons stay on the display"
    )
    d.line(
        f"printable('a\\x00b') = {widgets.printable(chr(97) + chr(0) + chr(98))!r}  (U+0000 shown)"
    )
    d.constants("palette", ("WELL_HOVERED", "WELL_ACTIVE"))


def _modal(d: Demo, s: SectionsState) -> None:
    """The real modal under dialog_style; Escape closes it through `escape_closes`."""
    with widgets.dialog_style():
        viewport = imgui.get_main_viewport()
        imgui.set_next_window_pos(
            imgui.ImVec2(
                viewport.work_pos.x + viewport.work_size.x / 2.0,
                viewport.work_pos.y + viewport.work_size.y / 2.0,
            ),
            imgui.Cond_.always,
            imgui.ImVec2(0.5, 0.5),
        )
        opened, _ = imgui.begin_popup_modal(
            "Demo dialog", None, imgui.WindowFlags_.always_auto_resize
        )
        if not opened:
            return
        imgui.text("A modal under dialog_style")
        widgets.begin_dialog_body("##body", 0.0, em(widgets.HELP_FLOOR_EMS))
        imgui.text("Its body is a child that scrolls past the room the display has.")
        imgui.end_child()
        widgets.dialog_group()
        if widgets.button("Close", width=widgets.BUTTON_WIDTH_SECONDARY_EMS):
            imgui.close_current_popup()
            s.last_modal_result = "closed by the button"
        if shortcuts.escape_closes():
            s.last_modal_result = "closed by Escape"
        imgui.end_popup()
    d.shows("shortcuts", "escape_closes")
