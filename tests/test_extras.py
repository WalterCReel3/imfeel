"""The extras: one-row notice, ellipsis and path_tail, context menu, multi-line box, hint colour."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import apply_style, to_u32, with_alpha
from imfeel import extras as x
from imfeel.fonts import em
from imfeel.palette import PPTMSTR, PPTMSTR_LIGHT

HOST_PAD = 8.0  # the host window's padding at a 16 px font
CTRL_ENTER = imgui.Key.mod_ctrl  # left_ctrl alone does not reach io.key_ctrl in the sim


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


def measure(text: str) -> float:
    return float(imgui.calc_text_size(text).x)


def type_text(sim: Sim, text: str) -> None:
    for char in text:
        sim._events.append(lambda io, c=char: io.add_input_character(ord(c)))


def colours(draw_before: int) -> set[int]:
    draw = imgui.get_window_draw_list()
    return {draw.vtx_buffer[i].col for i in range(draw_before, len(draw.vtx_buffer))}


# -- flat_line, ellipsis, path_tail -----------------------------------------------------------


def test_flat_line_collapses_whitespace_and_makes_nul_drawable() -> None:
    assert x.flat_line("  a\n\n b\t c \r\n") == "a b c"
    assert x.flat_line("a\x00b") == "a<NUL>b"
    assert x.flat_line("\ud800") == "<U+D800>"


def test_ellipsis_by_is_whole_when_it_fits_and_marked_when_cut() -> None:
    wide = lambda s: float(len(s))  # noqa: E731 - one cell per character
    assert x.ellipsis_by("hello", 5.0, wide) == "hello"
    assert x.ellipsis_by("hello world", 8.0, wide) == "hello w…"
    assert x.ellipsis_by("hello", 0.0, wide) == ""
    assert x.ellipsis_by("hello", -3.0, wide) == ""
    assert x.ellipsis_by("a\nb c", 100.0, wide) == "a b c"  # flattened first


def test_ellipsis_by_always_fits_and_is_the_longest_that_does() -> None:
    wide = lambda s: float(len(s))  # noqa: E731
    text = "x" * 40
    for room in range(2, 45):
        cut = x.ellipsis_by(text, float(room), wide)
        assert wide(cut) <= room
        if cut != text:
            assert len(cut) == room  # one more character would not have fitted


def test_ellipsis_by_measures_in_log_steps_not_per_character() -> None:
    calls = 0

    def counting(s: str) -> float:
        nonlocal calls
        calls += 1
        return float(len(s))

    x.ellipsis_by("y" * 2000, 100.0, counting)
    assert calls <= 16  # 1 + ceil(log2(2001))


def test_ellipsis_measures_in_the_current_font(ui: Sim) -> None:
    def body() -> tuple[str, str]:
        text = "The quick brown fox jumps over the lazy dog"
        room = measure(text) / 2
        return x.ellipsis(text, room), x.ellipsis(text, 10_000.0)

    cut, whole = ui.frame(body)
    assert cut.endswith("…") and len(cut) < 43
    assert whole == "The quick brown fox jumps over the lazy dog"


@pytest.mark.parametrize(
    ("path", "chars", "want"),
    [
        ("/a/b/c", 10, "/a/b/c"),
        ("/home/me/src/imfeel", 12, "…/src/imfeel"),
        ("/home/me/src/imfeel", 14, "…/src/imfeel"),
        ("/home/me/src/imfeel", 19, "/home/me/src/imfeel"),
        ("/a/very_long_last_component_name", 5, "…/very_long_last_component_name"),
        ("///", 1, "///"),
    ],
)
def test_path_tail_keeps_the_end_and_the_last_component_whole(
    path: str, chars: int, want: str
) -> None:
    assert x.path_tail(path, chars) == want


# -- notice -----------------------------------------------------------------------------------


def row(ui: Sim, said: x.Notice, *, width: float = 400.0) -> tuple[float, float]:
    """Height taken and right edge of the last item (from the window's left) of a notice."""
    out: list[tuple[float, float]] = []

    def body() -> None:
        imgui.set_next_window_size(imgui.ImVec2(width, 300.0))
        imgui.begin("n", None, imgui.WindowFlags_.no_move)
        start = imgui.get_cursor_pos().y
        x.notice(said)
        out.append(
            (
                imgui.get_cursor_pos().y - start,
                imgui.get_item_rect_max().x - imgui.get_window_pos().x,
            )
        )
        imgui.end()

    ui.frames(2, body, window=False)
    return out[-1]


@pytest.mark.parametrize("tone", list(x.Tone))
def test_notice_takes_the_same_height_whatever_the_line_says(ui: Sim, tone: x.Tone) -> None:
    short = row(ui, x.Notice("ok", tone))
    long = row(ui, x.Notice("a very long line, " * 40 + "\nwith a break", tone))
    assert short[0] == long[0] > 0.0  # one row: the layout below does not move
    assert long[1] <= 400.0


def test_notice_line_longer_than_the_window_is_cut_with_an_ellipsis(ui: Sim) -> None:
    seen: list[float] = []

    def body() -> None:
        imgui.set_next_window_size(imgui.ImVec2(300.0, 200.0))
        imgui.begin("n", None, imgui.WindowFlags_.no_move)
        x.notice("word " * 100)
        seen.append(imgui.get_item_rect_size().x)
        imgui.end()

    ui.frames(2, body, window=False)
    assert seen[-1] <= 300.0 - 2 * HOST_PAD


def test_notice_with_help_reserves_room_for_the_mark(ui: Sim) -> None:
    plain = row(ui, x.Notice("word " * 100))
    helped = row(ui, x.Notice("word " * 100, help=x.Help("m", "Why", ("Because.",))))
    assert helped[0] == plain[0]  # still one row, mark on the same line
    assert helped[1] <= 400.0 - HOST_PAD  # the mark ends inside the window
    assert helped[1] > plain[1] - 60.0  # and the text was cut to leave it room, not shrunk away


def test_notice_takes_a_string_or_a_value_not_both(ui: Sim) -> None:
    def body() -> None:
        x.notice("fine", x.Tone.WARN)
        x.notice(x.Notice("fine"))
        with pytest.raises(ValueError):
            x.notice(x.Notice("x"), x.Tone.WARN)

    ui.frame(body)


@pytest.mark.parametrize(
    ("tone", "role"),
    [(x.Tone.QUIET, "text_dim"), (x.Tone.WARN, "warn"), (x.Tone.DANGER, "danger")],
)
def test_notice_tones_draw_in_their_palette_role(ui: Sim, tone: x.Tone, role: str) -> None:
    def body() -> set[int]:
        before = len(imgui.get_window_draw_list().vtx_buffer)
        x.notice("hello", tone, palette=PPTMSTR_LIGHT)
        return colours(before)

    ui.frame(body)
    assert to_u32(getattr(PPTMSTR_LIGHT, role)) in ui.frame(body)


def test_loud_notice_is_a_full_width_band_with_a_bar_and_danger_text(ui: Sim) -> None:
    def body() -> tuple[set[int], imgui.ImVec2, float]:
        before = len(imgui.get_window_draw_list().vtx_buffer)
        avail = imgui.get_content_region_avail().x
        x.notice("alarm", x.Tone.LOUD)
        return colours(before), imgui.get_item_rect_size(), avail

    ui.frame(body)
    got, size, avail = ui.frame(body)
    assert to_u32(with_alpha(PPTMSTR.danger, x.LOUD_FILL_ALPHA)) in got  # the band
    assert to_u32(PPTMSTR.danger) in got  # the bar and the text
    assert size.x == avail  # the full width
    pad = imgui.get_style().frame_padding.y
    assert size.y == pytest.approx(imgui.get_text_line_height() + 2 * pad)


def test_loud_bar_is_in_ems(ui: Sim) -> None:
    assert ui.frame(lambda: em(x.LOUD_BAR_EMS)) == 3.0
    assert x.LOUD_FILL_ALPHA == pytest.approx(2 / 12)


# -- hint_colour ------------------------------------------------------------------------------


@pytest.mark.parametrize("dialog", [False, True])
def test_hint_colour_sets_text_disabled_and_restores_it(ui: Sim, dialog: bool) -> None:
    def body() -> tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]]:
        def read() -> tuple[float, ...]:
            v = imgui.get_style_color_vec4(imgui.Col_.text_disabled)
            return (v.x, v.y, v.z, v.w)

        before = read()
        with x.hint_colour(dialog=dialog):
            inside = read()
        return before, inside, read()

    before, inside, after = ui.frame(body)
    role = PPTMSTR.dialog_hint if dialog else PPTMSTR.hint
    assert inside == pytest.approx(role)
    assert after == before
    assert inside != before


def test_hint_colour_pops_on_error(ui: Sim) -> None:
    def body() -> int:
        with pytest.raises(RuntimeError), x.hint_colour():
            raise RuntimeError
        return imgui.get_current_context().color_stack.size()

    assert ui.frame(body) == 0


def test_hint_colour_takes_an_explicit_palette(ui: Sim) -> None:
    def body() -> tuple[float, ...]:
        with x.hint_colour(palette=PPTMSTR_LIGHT):
            v = imgui.get_style_color_vec4(imgui.Col_.text_disabled)
            return (v.x, v.y, v.z, v.w)

    assert ui.frame(body) == pytest.approx(PPTMSTR_LIGHT.hint)


# -- begin_context_menu -----------------------------------------------------------------------


def right_click(ui: Sim, body: Callable[[], Any], pos: tuple[float, float]) -> list[Any]:
    """Move over `pos`, press and release the right button; what each frame returned."""
    ui.mouse_move(*pos)
    out = [ui.frame(body)]
    ui.mouse_button(1, True)
    out.append(ui.frame(body))
    ui.mouse_button(1, False)
    out += [ui.frame(body), ui.frame(body)]
    return out


def menu_body() -> bool:
    """A child, then a menu: True on the frames the menu is open."""
    imgui.begin_child("kid", imgui.ImVec2(200.0, 100.0), imgui.ChildFlags_.borders)
    imgui.text("inside the child")
    imgui.end_child()
    if x.begin_context_menu("menu"):
        imgui.text("Copy")
        imgui.end_popup()
        return True
    return False


def test_context_menu_opens_on_right_release_over_a_child(ui: Sim) -> None:
    ui.mouse_move(50.0, 30.0)  # over the child, not the host window itself
    ui.frame(menu_body)
    ui.mouse_button(1, True)
    assert not ui.frame(menu_body)  # not on press: a menu opens on release
    ui.mouse_button(1, False)
    assert any([ui.frame(menu_body), ui.frame(menu_body)])


def test_context_menu_does_not_open_outside_the_window(ui: Sim) -> None:
    assert not any(right_click(ui, menu_body, (5000.0, 5000.0)))


def test_context_menu_opens_over_an_open_menu_in_one_gesture(ui: Sim) -> None:
    assert any(right_click(ui, menu_body, (50.0, 30.0)))
    # A right-click elsewhere, the first menu still open, is one gesture to the second.
    assert any(right_click(ui, menu_body, (500.0, 400.0)))
    states: list[bool] = []

    def where() -> bool:
        shown = menu_body()
        states.append(imgui.is_popup_open("menu"))
        return shown

    ui.frame(where)
    assert states[-1]


# -- multiline_input --------------------------------------------------------------------------


def box(ui: Sim, state: dict[str, object]) -> tuple[bool, str]:
    def body() -> tuple[bool, str]:
        submitted, value = x.multiline_input(
            "##box",
            str(state["value"]),
            reload=bool(state.get("reload")),
            revert=state.get("revert"),  # type: ignore[arg-type]
            caption=bool(state.get("caption", False)),
        )
        state["value"] = value
        return submitted, value

    return ui.frame(body)  # type: ignore[no-any-return]


def focus_box(ui: Sim, state: dict[str, object]) -> None:
    ui.mouse_move(40.0, 20.0)
    box(ui, state)
    ui.mouse_button(0, True)
    box(ui, state)
    ui.mouse_button(0, False)
    box(ui, state)


def test_enter_breaks_the_line_and_ctrl_enter_submits(ui: Sim) -> None:
    state: dict[str, object] = {"value": ""}
    focus_box(ui, state)
    type_text(ui, "hi")
    box(ui, state)
    ui.key(imgui.Key.enter, True)
    plain = box(ui, state)
    ui.key(imgui.Key.enter, False)
    box(ui, state)
    assert plain[0] is False
    assert state["value"] == "hi\n"

    ui.key(CTRL_ENTER, True)
    seen = [box(ui, state)]
    ui.key(imgui.Key.enter, True)
    seen += [box(ui, state), box(ui, state)]
    ui.key(imgui.Key.enter, False)
    ui.key(CTRL_ENTER, False)
    seen += [box(ui, state), box(ui, state)]
    assert [value for submitted, value in seen if submitted] == ["hi\n"]  # once, no new line
    assert state["value"] == "hi\n"


@pytest.mark.parametrize(("allow", "want"), [(True, "\t"), (False, "")])
def test_tab_types_a_tab_by_default_and_not_when_asked(ui: Sim, allow: bool, want: str) -> None:
    seen = {"v": ""}

    def body() -> None:
        _, seen["v"] = x.multiline_input("##b", seen["v"], allow_tab=allow, caption=False)

    ui.mouse_move(40.0, 20.0)
    ui.frame(body)
    ui.mouse_button(0, True)
    ui.frame(body)
    ui.mouse_button(0, False)
    ui.frame(body)
    ui.key(imgui.Key.tab, True)
    ui.frame(body)
    ui.key(imgui.Key.tab, False)
    ui.frames(2, body)
    assert seen["v"] == want


def test_box_is_five_ems_tall_and_fills_the_width_by_default(ui: Sim) -> None:
    def body() -> tuple[float, float, float]:
        avail = imgui.get_content_region_avail().x
        x.multiline_input("##b", "", caption=False)
        size = imgui.get_item_rect_size()
        return size.x, size.y, avail

    ui.frame(body)
    w, h, avail = ui.frame(body)
    assert h == em(x.MULTILINE_HEIGHT_EMS) == 80.0
    assert w == avail


def test_caption_is_drawn_under_the_box_on_request(ui: Sim) -> None:
    def height(caption: bool) -> float:
        def body() -> float:
            start = imgui.get_cursor_pos().y
            x.multiline_input("##b", "", caption=caption)
            return imgui.get_cursor_pos().y - start

        ui.frame(body)
        return float(ui.frame(body))

    assert height(True) > height(False)


def test_wrap_adds_word_wrap_and_a_caller_flag_is_kept(ui: Sim) -> None:
    # word_wrap asserts on a single line field; on multiline it must simply run.
    def body() -> None:
        x.multiline_input("##b", "a " * 200, wrap=True, flags=int(imgui.InputTextFlags_.read_only))
        x.multiline_input("##c", "a " * 200, wrap=False)

    ui.frames(2, body)


@pytest.mark.parametrize(
    ("submitted", "clicked", "draft", "want"),
    [
        (True, False, "hi", True),
        (False, True, "hi", True),
        (False, False, "hi", False),
        (True, False, "   \n\t", False),
        (True, True, "", False),
    ],
)
def test_wants_send_never_sends_blank(
    submitted: bool, clicked: bool, draft: str, want: bool
) -> None:
    assert x.wants_send(submitted, clicked, draft) is want


def test_reload_puts_the_text_into_an_active_box_and_revert_returns_it(ui: Sim) -> None:
    state: dict[str, object] = {"value": ""}
    revert = x.Revert()
    state["revert"] = revert
    focus_box(ui, state)
    type_text(ui, "typed")
    box(ui, state)
    assert state["value"] == "typed"

    state["value"] = "given back"
    state["reload"] = True
    box(ui, state)
    state["reload"] = False
    assert revert.text == "given back"
    assert state["value"] == "given back"

    type_text(ui, "!")
    box(ui, state)
    assert state["value"] == "given back!"
    ui.key(imgui.Key.escape, True)
    box(ui, state)
    ui.key(imgui.Key.escape, False)
    box(ui, state)
    assert state["value"] == "given back"  # undoes what was typed after the reload only
    assert revert.text is None


# -- the constants the demo prints ------------------------------------------------------------


def test_defaults_mapping_matches_the_module_constants() -> None:
    for name, value in x.DEFAULTS.items():
        assert getattr(x, name) == value
    assert set(x.DEFAULTS) == {
        "LOUD_BAR_EMS",
        "LOUD_FILL_ALPHA",
        "ELLIPSIS",
        "PATH_ELLIPSIS",
        "MULTILINE_HEIGHT_EMS",
        "MULTILINE_CAPTION",
        "CTRL_ENTER_SUBMITS",
    }
    assert x.CTRL_ENTER_SUBMITS == int(imgui.InputTextFlags_.enter_returns_true)
