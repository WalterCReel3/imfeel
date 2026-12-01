"""`shortcut` scopes and `escape_closes`: one key, one owner, one layer."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import FRAME_TIME, Sim
from imfeel import apply_style
from imfeel.palette import PPTMSTR
from imfeel.shortcuts import Scope, copy_shortcut, escape_closes, shortcut

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value
INSIDE_A = (50.0, 50.0)  # area A is at (8, 8) .. (308, 158)
INSIDE_B = (50.0, 250.0)  # area B is at (8, 164) .. (308, 314)
AWAY = (600.0, 500.0)


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


def two_areas(chord: imgui.Key | int, *, scope: Scope, repeat: bool = False) -> Callable[[], Any]:
    """Two child windows each asking for `chord`; the hits per area, by name, in `.hits`."""
    hits: dict[str, int] = {"A": 0, "B": 0}

    def body() -> None:
        for name in ("A", "B"):
            imgui.begin_child(name, imgui.ImVec2(300.0, 150.0), imgui.ChildFlags_.borders)
            imgui.text(name)
            if shortcut(chord, scope=scope, repeat=repeat):
                hits[name] += 1
            imgui.end_child()

    body.hits = hits  # type: ignore[attr-defined]
    return body


def settle(
    ui: Sim, body: Callable[[], Any], *, hover: tuple[float, float], click: Any = None
) -> None:
    """Frames so that routes are resolved: optionally click, then rest the pointer at `hover`."""
    ui.frames(2, body)
    if click is not None:
        ui.click(click, body)
    ui.mouse_move(*hover)
    ui.frames(3, body)


def hold_modifier(ui: Sim, left: imgui.Key, mod: imgui.Key, down: bool = True) -> None:
    """A modifier as a backend sends it: the side's key and the `Mod_` key, before the chord."""
    ui.key(left, down)
    ui.key(mod, down)
    ui.frames(2)


# -- shortcut scopes ------------------------------------------------------------------------------


def test_the_window_scope_answers_to_hover_alone(ui: Sim) -> None:
    body = two_areas(imgui.Key.page_down, scope=Scope.WINDOW)
    settle(ui, body, hover=INSIDE_A)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 1, "B": 0}  # type: ignore[attr-defined]


def test_the_window_scope_answers_to_focus_alone(ui: Sim) -> None:
    body = two_areas(imgui.Key.page_down, scope=Scope.WINDOW)
    settle(ui, body, hover=AWAY, click=INSIDE_A)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 1, "B": 0}  # type: ignore[attr-defined]


def test_the_window_scope_answers_to_neither(ui: Sim) -> None:
    body = two_areas(imgui.Key.page_down, scope=Scope.WINDOW)
    settle(ui, body, hover=AWAY)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 0, "B": 0}  # type: ignore[attr-defined]


def test_hovered_wins_over_focused_as_the_wheel_does(ui: Sim) -> None:
    body = two_areas(imgui.Key.page_down, scope=Scope.WINDOW)
    settle(ui, body, hover=INSIDE_B, click=INSIDE_A)  # A focused, the pointer over B
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 0, "B": 1}  # type: ignore[attr-defined]


def test_the_focused_scope_ignores_hover(ui: Sim) -> None:
    body = two_areas(imgui.Key.page_down, scope=Scope.FOCUSED)
    settle(ui, body, hover=INSIDE_A)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 0, "B": 0}  # type: ignore[attr-defined]
    settle(ui, body, hover=AWAY, click=INSIDE_B)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 0, "B": 1}  # type: ignore[attr-defined]


def test_the_hovered_scope_ignores_focus(ui: Sim) -> None:
    body = two_areas(imgui.Key.page_down, scope=Scope.HOVERED)
    settle(ui, body, hover=AWAY, click=INSIDE_A)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 0, "B": 0}  # type: ignore[attr-defined]
    settle(ui, body, hover=INSIDE_B)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert body.hits == {"A": 0, "B": 1}  # type: ignore[attr-defined]


def test_the_global_scope_answers_anywhere(ui: Sim) -> None:
    hits: list[bool] = []

    def body() -> None:
        hits.append(shortcut(imgui.Key.f5, scope=Scope.GLOBAL))

    settle(ui, body, hover=AWAY)
    hits.clear()
    ui.tap(imgui.Key.f5, body, hold=2)
    assert sum(hits) == 1


def test_a_caller_can_say_what_hovered_means(ui: Sim) -> None:
    hits: list[bool] = []

    def body() -> None:
        hits.append(shortcut(imgui.Key.page_down, scope=Scope.HOVERED, hovered=True))

    settle(ui, body, hover=AWAY)
    hits.clear()
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert sum(hits) == 1


def test_repeat_only_when_asked(ui: Sim) -> None:
    def run(repeat: bool) -> int:
        body = two_areas(imgui.Key.down_arrow, scope=Scope.WINDOW, repeat=repeat)
        settle(ui, body, hover=INSIDE_A)
        ui.tap(imgui.Key.down_arrow, body, hold=40)  # 0.67 s held: past the repeat delay
        return int(body.hits["A"])  # type: ignore[attr-defined]

    assert run(False) == 1
    assert run(True) > 3


def test_modifiers_must_match(ui: Sim) -> None:
    hits: list[bool] = []

    def body() -> None:
        hits.append(shortcut(imgui.Key.page_down, scope=Scope.GLOBAL))

    settle(ui, body, hover=AWAY)
    hits.clear()
    hold_modifier(ui, imgui.Key.left_shift, imgui.Key.mod_shift)
    hits.clear()
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert sum(hits) == 0  # Shift+PageDown is not PageDown


def test_a_shortcut_does_not_turn_navigation_on(ui: Sim) -> None:
    body = two_areas(imgui.Key.page_down, scope=Scope.WINDOW)
    settle(ui, body, hover=INSIDE_A)
    ui.tap(imgui.Key.page_down, body, hold=2)
    assert ui.io.config_flags & NAV == 0


# -- copy -----------------------------------------------------------------------------------


def test_copy_is_ctrl_c_and_only_ctrl_c(ui: Sim) -> None:
    hits: list[bool] = []

    def body() -> None:
        hits.append(copy_shortcut())

    settle(ui, body, hover=AWAY, click=INSIDE_A)  # the host window is focused
    hits.clear()
    ui.tap(imgui.Key.c, body, hold=2)
    assert sum(hits) == 0  # a plain C is typing
    hold_modifier(ui, imgui.Key.left_ctrl, imgui.Key.mod_ctrl)
    ui.frames(2, body)
    hits.clear()
    ui.tap(imgui.Key.c, body, hold=2)
    assert sum(hits) == 1
    hold_modifier(ui, imgui.Key.left_shift, imgui.Key.mod_shift)
    ui.frames(2, body)
    hits.clear()
    ui.tap(imgui.Key.c, body, hold=2)
    assert sum(hits) == 0  # Ctrl+Shift+C is something else


# -- escape_closes --------------------------------------------------------------------------


def popup_frame(
    state: dict[str, Any], *, with_input: bool = False, ask_first: bool = False
) -> Callable[[], None]:
    """An outer popup holding an inner one; `state` counts what each one closed."""

    def body() -> None:
        if state.get("open_outer"):
            imgui.open_popup("outer")
            state["open_outer"] = False
        if imgui.begin_popup("outer"):
            imgui.text("outer")
            if ask_first and escape_closes():  # a dialog asking before it draws its help popup
                state["outer_closed"] = state.get("outer_closed", 0) + 1
            if state.get("open_inner"):  # inside the outer one, so the inner stacks over it
                imgui.open_popup("inner")
                state["open_inner"] = False
            if with_input:
                imgui.set_next_item_width(100.0)
                if state.get("focus_input"):
                    imgui.set_keyboard_focus_here()
                    state["focus_input"] = False
                _, state["text"] = imgui.input_text("##t", state.get("text", ""))
            # The inner popup is drawn from inside the outer one, as a dialog draws its help.
            if imgui.begin_popup("inner"):
                imgui.text("inner")
                if escape_closes():
                    state["inner_closed"] = state.get("inner_closed", 0) + 1
                imgui.end_popup()
            if not ask_first and escape_closes():  # asked *after* the inner one
                state["outer_closed"] = state.get("outer_closed", 0) + 1
            imgui.end_popup()

    return body


def test_escape_closes_a_popup_and_says_so(ui: Sim) -> None:
    state: dict[str, Any] = {"open_outer": True}
    body = popup_frame(state)
    ui.frames(3, body)
    assert imgui.get_current_context().open_popup_stack.size() == 1
    ui.tap(imgui.Key.escape, body)
    ui.frames(2, body)
    assert state["outer_closed"] == 1
    assert imgui.get_current_context().open_popup_stack.size() == 0


def test_escape_does_nothing_without_a_press(ui: Sim) -> None:
    state: dict[str, Any] = {"open_outer": True}
    body = popup_frame(state)
    ui.frames(10, body)
    assert "outer_closed" not in state
    assert imgui.get_current_context().open_popup_stack.size() == 1


def test_one_escape_closes_one_layer(ui: Sim) -> None:
    state: dict[str, Any] = {"open_outer": True}
    body = popup_frame(state)
    ui.frames(3, body)
    state["open_inner"] = True
    ui.frames(3, body)
    assert imgui.get_current_context().open_popup_stack.size() == 2
    ui.tap(imgui.Key.escape, body)
    ui.frames(2, body)
    assert state.get("inner_closed") == 1
    assert "outer_closed" not in state  # not on the same press, though it asks after the inner
    assert imgui.get_current_context().open_popup_stack.size() == 1
    ui.tap(imgui.Key.escape, body)
    ui.frames(2, body)
    assert state["outer_closed"] == 1
    assert imgui.get_current_context().open_popup_stack.size() == 0


def test_one_escape_closes_one_layer_whichever_asks_first(ui: Sim) -> None:
    state: dict[str, Any] = {"open_outer": True}
    body = popup_frame(state, ask_first=True)
    ui.frames(3, body)
    state["open_inner"] = True
    ui.frames(3, body)
    ui.tap(imgui.Key.escape, body)
    ui.frames(2, body)
    assert state.get("inner_closed") == 1
    assert "outer_closed" not in state  # the outer asked while the inner was above it
    assert imgui.get_current_context().open_popup_stack.size() == 1


def test_holding_escape_does_not_close_the_next_layer(ui: Sim) -> None:
    state: dict[str, Any] = {"open_outer": True}
    body = popup_frame(state)
    ui.frames(3, body)
    state["open_inner"] = True
    ui.frames(3, body)
    ui.tap(imgui.Key.escape, body, hold=int(1.0 / FRAME_TIME))  # a second: well past key repeat
    assert state.get("inner_closed") == 1
    assert "outer_closed" not in state
    assert imgui.get_current_context().open_popup_stack.size() == 1


def test_a_text_field_keeps_its_escape(ui: Sim) -> None:
    state: dict[str, Any] = {"open_outer": True, "focus_input": True}
    body = popup_frame(state, with_input=True)
    ui.frames(4, body)
    assert ui.io.want_text_input  # the field is being typed in
    ui.tap(imgui.Key.escape, body)
    ui.frames(2, body)
    assert "outer_closed" not in state


def test_in_a_window_it_answers_and_the_caller_closes(ui: Sim) -> None:
    answers: list[bool] = []

    def body() -> None:
        answers.append(escape_closes())

    ui.frames(3, body)  # the host window is focused
    answers.clear()
    ui.tap(imgui.Key.escape, body)
    assert answers == [True, False]  # on the press; and it closed nothing itself


def test_in_a_window_it_waits_for_the_popup_above_it(ui: Sim) -> None:
    state: dict[str, Any] = {"open_outer": True}
    answers: list[bool] = []
    popup = popup_frame(state)

    def body() -> None:
        popup()
        answers.append(escape_closes())  # the host window, with a popup open above it

    ui.frames(3, body)
    answers.clear()
    ui.tap(imgui.Key.escape, body)
    assert not any(answers)  # the popup took it
    assert state["outer_closed"] == 1


def test_an_unfocused_window_does_not_answer(ui: Sim) -> None:
    answers: list[bool] = []

    first = [True]

    def body() -> None:
        answers.append(escape_closes())
        imgui.set_next_window_pos(imgui.ImVec2(400.0, 300.0))
        imgui.begin("other", None, imgui.WindowFlags_.no_saved_settings)
        if first[0]:
            imgui.set_window_focus()
            first[0] = False
        imgui.end()

    ui.frames(4, body)
    answers.clear()
    ui.tap(imgui.Key.escape, body)
    assert not any(answers)
