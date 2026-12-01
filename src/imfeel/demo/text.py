"""The page for notices, one-line text, hint colours, multi-line input and context menus."""

from __future__ import annotations

from dataclasses import dataclass, field

from imgui_bundle import imgui

from .. import extras, widgets
from ..fonts import em
from ..palette import to_imvec4
from .state import Demo, hex_label


@dataclass
class TextState:
    width_ems: float = 14.0
    chars: int = 22
    menu_picks: list[str] = field(default_factory=list)
    hint_text: str = ""
    hint_text_modal: str = ""
    draft: str = "Ctrl+Enter sends; Enter breaks the line."
    sent: list[str] = field(default_factory=list)
    revert: extras.Revert = field(default_factory=extras.Revert)


def text_and_fields(d: Demo) -> None:
    s = d.store(TextState)
    p = d.palette
    why = extras.Help(
        "demo-notice",
        "Why this line is cut",
        ("A notice is always one row. What does not fit is behind the question mark.",),
    )
    d.heading("notice")
    d.convention(
        "always one row, whatever the line holds: cut with an ellipsis to the room left, less "
        "a (?) "
        "when it has help, so the layout below never depends on the text (the composer's "
        "state line "
        "used to shift the box under it while typing). Tone.QUIET text_dim, WARN warn, DANGER "
        "danger; "
        "LOUD is a band of danger with a bar at its leading edge, for one alarm and nothing else."
    )
    extras.notice("QUIET: a caption in the dim ink.")
    extras.notice("WARN: not as the control above would lead you to expect.", extras.Tone.WARN)
    extras.notice("DANGER: something did not happen, or cannot.", extras.Tone.DANGER)
    extras.notice("LOUD: this session will act without asking.", extras.Tone.LOUD)
    extras.notice(
        "A long line that will not fit this window at any width you are likely to give it, "
        "so it is cut and its whole text kept behind the mark at its end",
        extras.Tone.QUIET,
        why,
    )
    imgui.text("This line is under the notices and does not move.")
    d.shows("extras", "notice", "Notice", "Tone", "Help", "over_window")
    d.constants("extras", ("LOUD_BAR_EMS", "LOUD_FILL_ALPHA"))

    d.heading("ellipsis and path_tail")
    d.convention(
        "a cut is always marked with U+2026 (a clipped cell and a short one must not look alike), "
        "found by binary search; path_tail keeps the END of a path, because two directories to "
        "tell apart share everything but that."
    )
    _, s.width_ems = imgui.slider_float("room (em)", s.width_ems, 2.0, 30.0)
    room = em(s.width_ems)
    text = "A task that is a whole paragraph, with\nline breaks in it, flattened to one row."
    imgui.text(extras.ellipsis(text, room))
    d.line(
        f"ellipsis(text, {room:g} px) = ellipsis_by(flat_line(text), {room:g}, measure); "
        f"flat_line(text) = {extras.flat_line(text)!r}"
    )
    d.shows("extras", "ellipsis", "ellipsis_by", "flat_line")
    _, s.chars = imgui.slider_int("path chars", s.chars, 10, 60)
    imgui.text(extras.path_tail("/home/wreel/.pptmstr/worktrees/imfeel/feat-foundation", s.chars))
    d.shows("extras", "path_tail")
    d.constants("extras", ("ELLIPSIS", "PATH_ELLIPSIS"))

    d.heading("hint_colour")
    d.convention(
        "Dear ImGui has no placeholder colour: input_text_with_hint draws it in text_disabled. So "
        "the field is drawn inside hint_colour: the palette's hint on a pane, dialog_hint in a "
        "modal (each stepped from text_dim until it reads 4.5:1 in its own well)."
    )
    with extras.hint_colour():
        _, s.hint_text = imgui.input_text_with_hint("##hint", "a pane field's hint", s.hint_text)
    with widgets.dialog_style(), extras.hint_colour(dialog=True):
        _, s.hint_text_modal = imgui.input_text_with_hint(
            "##hintm", "a modal field's hint", s.hint_text_modal
        )
    d.shows("extras", "hint_colour")
    d.line(f"hint {hex_label(p.hint)}   dialog_hint {hex_label(p.dialog_hint)}")

    d.heading("multiline_input")
    d.convention(
        "the one place a multi-line box is drawn: Ctrl+Enter sends and Enter breaks the line "
        "(CTRL_ENTER_SUBMITS), Tab types a tab, long lines wrap, 5 em tall, and a caption says so. "
        "Escape reverts what was typed after a reload (Revert). Never send a blank draft."
    )
    submitted, s.draft = extras.multiline_input("##draft", s.draft, revert=s.revert)
    if extras.wants_send(submitted, False, s.draft):
        s.sent.append(s.draft)
        s.draft = ""
    last = extras.ellipsis(s.sent[-1], em(18.0)) if s.sent else "-"
    d.line(
        f"sent: {len(s.sent)}   last: {last}   wants_send(submitted, clicked, draft) is false "
        f"for a blank draft: {extras.wants_send(True, False, '  ')}"
    )
    d.shows("extras", "multiline_input", "Revert", "wants_send")
    d.constants("extras", ("MULTILINE_HEIGHT_EMS", "MULTILINE_CAPTION", "CTRL_ENTER_SUBMITS"))

    d.heading("begin_context_menu")
    d.convention(
        "a right-click menu over the whole of the window, children included (Dear ImGui's own "
        "opens only over the window itself); opens on release; a second menu opens in one gesture."
    )
    imgui.begin_child("##menu-area", imgui.ImVec2(0.0, em(4.0)), imgui.ChildFlags_.borders)
    imgui.text("Right-click anywhere in here (a child of this window).")
    imgui.end_child()
    if extras.begin_context_menu("demo-menu"):
        for item in ("Copy", "Select all", "Clear"):
            if imgui.menu_item(item, "", False)[0]:
                s.menu_picks.append(item)
        imgui.end_popup()
    d.shows("extras", "begin_context_menu")
    d.line(
        f"picked: {', '.join(s.menu_picks[-4:]) or '-'}   over_window() (the pointer is over "
        f"this window or a child): {extras.over_window()}"
    )
    imgui.text_colored(to_imvec4(p.text_dim), "")
