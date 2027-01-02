"""The demo is the specification: every default is drawn by a page, labelled, and the pages work."""

from __future__ import annotations

import inspect
import os
import shutil
import struct
import subprocess
import sys
import zlib
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import imscribe
import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import extras, fonts, listview, palette, scroll, shortcuts, theme, values, widgets
from imfeel.demo import PAGES, PAGES_BY_KEY, AppState, Demo, all_declared, build_runner
from imfeel.demo import app as demo_app
from imfeel.demo.docs import RENDERING_SAMPLE, long_document
from imfeel.demo.imscribe_docs import NOT_SHOWN
from imfeel.demo.state import MODULES, is_labelled
from imfeel.demo.theming import scribe_palette_map
from imfeel.fonts import load_typeset_fonts
from imfeel.palette import THEMES
from imfeel.theme import apply_style, use_palette

ROOT = Path(__file__).resolve().parent.parent

# Exported names that are plumbing, not a look-and-feel default, each with the reason. Everything
# else a module exports must be shown by a page: add the page, or add it here and say why.
NOT_A_DEFAULT: dict[str, str] = {
    "palette.RGBA": "a type alias",
    "shortcuts.KeyChord": "a type alias (an ImGui key chord int)",
    "palette.ButtonColours": "the value button_colours returns (shown through it)",
    "palette.LinkInks": "the value link_inks returns (shown through it)",
    "palette.WellColours": "the value well_colours returns (shown through it)",
    "palette.role_names": "an alias of COLOUR_ROLES",
    "palette.scrollbar_surfaces": "an input of scrollbar_alphas, shown through it",
    "palette.PPTMSTR": "a theme: shown through THEMES",
    "palette.PPTMSTR_LIGHT": "a theme: shown through THEMES",
    "palette.PPTMSTR_HIGH_CONTRAST": "a theme: shown through THEMES",
    "palette.CYBERPUNK": "a theme: shown through THEMES",
    "palette.PLAIN": "a theme: shown through THEMES",
    "fonts.RGBA": "a re-exported type alias",
    "fonts.ASSETS_DIR": "a path: where BOLD_FILE lives",
    "fonts.UI_FONT_ASSET": "an asset path, not a style value",
    "fonts.BOLD_FONT_ASSET": "an asset path, not a style value",
    "widgets.LinkInks": "re-exported from palette",
    "widgets.DEFAULTS": "the mapping of the constants listed individually",
    "extras.DEFAULTS": "the mapping of the constants listed individually",
    "listview.DEFAULTS": "the mapping of the constants listed individually",
    "theme.mix": "re-exported from palette",
    "palette.relative_luminance": "an input of contrast_ratio, shown through it",
    "palette.mix": "a helper the derived inks are built with; shown through them",
    "palette.opaque8": "a helper the derived inks are built with; shown through them",
}


# imscribe's own public names the demo does not draw, each with its reason, kept beside the pages
# (imscribe_docs.NOT_SHOWN) so the demo can print them: every other `imscribe.__all__` name is
# declared and drawn by a page.
NOT_A_DEFAULT.update(NOT_SHOWN)


def exported(module: ModuleType, short: str) -> set[str]:
    """What a module offers as its public surface: `__all__`, or its own public names."""
    names = getattr(module, "__all__", None)
    if names is None:
        names = [
            n
            for n, obj in vars(module).items()
            if not n.startswith("_")
            and (n.isupper() or getattr(obj, "__module__", None) == module.__name__)
            and not isinstance(obj, ModuleType)
        ]
    return {f"{short}.{n}" for n in names if n not in {"__version__", "TYPE_CHECKING"}}


def expected_defaults() -> set[str]:
    out: set[str] = set()
    for short, module in MODULES.items():
        out |= exported(module, short)
    return out - set(NOT_A_DEFAULT)


@pytest.fixture
def app(sim: Sim) -> Iterator[AppState]:
    """An app state with imscribe's faces loaded in the sim's context, as `load_fonts` would."""
    import imscribe
    from imscribe import Face, typesetter, unregister_font

    imgui.get_style().font_size_base = 16.0
    held = imscribe.registered_fonts().get(Face.CODE_BOLD)
    state = AppState()
    state.fonts = fonts.Fonts(body=None, bold=None, typeset=load_typeset_fonts())
    apply_style(state.palette)
    try:
        yield state
    finally:
        typesetter.unload()
        if held is None:
            unregister_font(Face.CODE_BOLD)


def draw(sim: Sim, state: AppState, key: str, frames: int = 4) -> None:
    page = PAGES_BY_KEY[key]

    def body() -> None:
        with use_palette(state.palette):
            page.draw(Demo(state, key))

    sim.frames(frames, body)


# -- the registry -----------------------------------------------------------------------------


def test_the_pages_are_listed_once_each_and_dock_somewhere_sensible() -> None:
    keys = [p.key for p in PAGES]
    assert len(keys) == len(set(keys)) and len(keys) >= 10
    assert {p.dock for p in PAGES} == {"left", "center", "right"}
    for wanted in (
        "buttons", "links", "sections", "text", "scroll", "list", "shortcuts",
        "palette", "theme", "rendering",
    ):  # fmt: skip
        assert wanted in PAGES_BY_KEY


def test_every_library_default_is_declared_by_a_page() -> None:
    missing = sorted(expected_defaults() - all_declared())
    assert (
        not missing
    ), f"no demo page declares these defaults (show them, or say why not): {missing}"


def test_the_allowlist_is_not_stale() -> None:
    surface = set()
    for short, module in MODULES.items():
        surface |= exported(module, short)
    gone = sorted(set(NOT_A_DEFAULT) - surface)
    assert not gone, f"NOT_A_DEFAULT names things that are no longer exported: {gone}"
    shown = sorted(set(NOT_A_DEFAULT) & all_declared())
    assert not shown, f"these are both allowlisted and declared: {shown}"


def test_declarations_name_real_things() -> None:
    for name in sorted(all_declared()):
        short, _, member = name.partition(".")
        module = MODULES[short]
        known = hasattr(module, member) or (
            short == "palette" and member in {"with_", "extras"}
        )  # a method and a field
        assert known, f"{name} is declared by a page but is not in {short}"


@pytest.mark.parametrize("key", [p.key for p in PAGES])
def test_a_page_draws_everything_it_declares(sim: Sim, app: AppState, key: str) -> None:
    draw(sim, app, key)
    page = PAGES_BY_KEY[key]
    drawn = app.seen[key]
    assert page.shows <= drawn, f"{key} declares but did not draw: {sorted(page.shows - drawn)}"
    unnamed = sorted(n for n in page.shows if not is_labelled(n, app.labels[key]))
    assert not unnamed, f"{key} draws these but no label on its window names them: {unnamed}"


def test_is_labelled_wants_the_name_on_screen() -> None:
    texts = ["the ellipsis_by call", "Palette.with_ is frozen"]
    assert is_labelled("extras.ellipsis_by", texts)
    assert is_labelled("palette.with_", texts)  # a trailing underscore is dropped
    assert not is_labelled("extras.wants_send", texts)


def test_the_theme_page_prints_every_col_slot_apply_style_sets(sim: Sim, app: AppState) -> None:
    draw(sim, app, "theme")
    lines = app.labels["theme"]
    for col, colour in theme.style_colours(app.palette):
        assert any(col.name in line and palette.hex_of(colour) in line for line in lines), col


def test_the_rendering_page_prints_the_palette_map_read_off_imscribe(
    sim: Sim, app: AppState
) -> None:
    draw(sim, app, "rendering")
    lines = app.labels["rendering"]
    rows = scribe_palette_map(app.palette)
    assert len(rows) == 26  # page, ink, rule, highlight, link; 6 headings; quote, code; 13 diff
    for name, _, _colour in rows:
        assert any(line.startswith(name) for line in lines), name
    by_name = {name: colour for name, _, colour in rows}
    assert by_name["page"][:3] == pytest.approx(app.palette.panel[:3], abs=1 / 255)
    assert by_name["link"][:3] == pytest.approx(app.palette.accent[:3], abs=1 / 255)
    assert by_name["QUOTE ink"][:3] == pytest.approx(app.palette.text_dim[:3], abs=1 / 255)


def test_the_rendering_sample_has_every_block_DEFAULTS_6_7_lists() -> None:
    for wanted in (
        "# ", "## ", "### ", "#### ", "##### ", "###### ",  # h1..h6
        "```python", "```math", "```mermaid", "https://example.com/bare", "[link](",
        "> ", "- bullet", "1. ordered", "| column |", "`inline code`", "**bold**", "*italic*",
    ):  # fmt: skip
        assert wanted in RENDERING_SAMPLE, wanted
    assert "\n```\na fenced block" in RENDERING_SAMPLE  # a fence without a language


def test_document_views_have_a_link_handler_so_imscribe_inks_the_links(
    sim: Sim, app: AppState
) -> None:
    """Without `on_link` imscribe draws a link as plain text (`TypesetView._link_color`)."""
    draw(sim, app, "scroll")
    view = app.documents["long"]
    assert view.on_link is not None
    view.on_link("https://example.com/x")
    assert app.followed == "https://example.com/x"
    assert "palette's link ink" in long_document()


def test_with_display_script_leaves_no_temp_directory_behind() -> None:
    script = (ROOT / "scripts" / "with_display.sh").read_text()
    assert "mktemp" not in script and "HOME_DIR" not in script


@pytest.mark.parametrize("key", [p.key for p in PAGES])
@pytest.mark.parametrize("theme_name", list(THEMES))
def test_a_page_draws_in_every_theme(sim: Sim, app: AppState, key: str, theme_name: str) -> None:
    app.palette = THEMES[theme_name]
    apply_style(app.palette)
    draw(sim, app, key, frames=3)  # an unbalanced push or begin asserts at the frame's end


def test_a_page_draws_without_imscribe(sim: Sim) -> None:
    """With no typeset fonts the pages say so and carry on (they do not raise)."""
    imgui.get_style().font_size_base = 16.0
    state = AppState()
    apply_style(state.palette)
    for key in ("scroll", "rendering"):
        draw(sim, state, key, frames=2)


def test_the_theme_switcher_changes_the_palette_and_asks_for_the_style(
    sim: Sim, app: AppState
) -> None:
    app.dirty = False
    draw(sim, app, "theme")
    names = list(THEMES)
    # the combo is the first widget under the heading and convention; set what it would set
    app.palette = THEMES[names[1]]
    app.dirty = True
    draw(sim, app, "theme")
    assert app.palette.name == names[1]
    apply_style(app.palette)
    assert imgui.get_style().color_(imgui.Col_.window_bg).x == pytest.approx(
        app.palette.bg[0], abs=1 / 255
    )


def test_every_page_labels_its_convention(sim: Sim, app: AppState) -> None:
    """Each window states 'Convention: ...' at least once."""
    seen: list[str] = []
    original = Demo.convention

    def spy(self: Demo, text: str) -> None:
        seen.append(self.page)
        original(self, text)

    Demo.convention = spy  # type: ignore[method-assign]
    try:
        for page in PAGES:
            draw(sim, app, page.key, frames=2)
    finally:
        Demo.convention = original  # type: ignore[method-assign]
    assert set(seen) == {p.key for p in PAGES}


# -- the app --------------------------------------------------------------------------------------


def test_the_runner_has_a_dockable_window_per_page() -> None:
    state = AppState()
    runner = build_runner(state)
    labels = [w.label for w in runner.docking_params.dockable_windows]
    assert labels == [p.title for p in PAGES]
    assert all(w.is_visible for w in runner.docking_params.dockable_windows)
    assert len(runner.docking_params.docking_splits) == 2


def test_one_window_mode_shows_only_that_window_in_the_main_dock() -> None:
    runner = build_runner(AppState(), window="list")
    shown = [w for w in runner.docking_params.dockable_windows if w.is_visible]
    assert [w.label for w in shown] == [PAGES_BY_KEY["list"].title]
    assert shown[0].dock_space_name == "MainDockSpace"
    assert not runner.docking_params.docking_splits


def _draw_windows_like_the_runner(
    sim: Sim, state: AppState, runner: object, monkeypatch: pytest.MonkeyPatch
) -> dict[str, int]:
    """
    Draw every visible dockable window as hello_imgui would (`begin` with its flags, its
    `gui_function`, `end`), and count how many times each one's own window was serviced by the
    scroll machinery (`scroll._service`, which `scroll_window` and `scroll_area` both run).

    A nested `scroll_area` is a child window with another name, so only a service of the page's
    own window counts: a page window drawn without `scroll_window` scores 0.
    """
    from imgui_bundle import hello_imgui

    serviced: dict[str, int] = {}
    original = scroll._service

    def spy(area: scroll.ScrollArea, **kw: object) -> None:
        name = imgui.internal.get_current_window().name
        serviced[name] = serviced.get(name, 0) + 1
        original(area, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(scroll, "_service", spy)
    assert isinstance(runner, hello_imgui.RunnerParams)
    windows = [w for w in runner.docking_params.dockable_windows if w.is_visible]
    assert windows

    def frame() -> None:
        for n, win in enumerate(windows):
            imgui.set_next_window_pos(imgui.ImVec2(10.0 + 20.0 * n, 10.0 + 20.0 * n))
            imgui.set_next_window_size(imgui.ImVec2(600.0, 400.0))
            imgui.begin(win.label, None, win.imgui_window_flags)
            win.gui_function()
            imgui.end()

    sim.frames(3, frame, window=False)
    serviced.clear()
    sim.frame(frame, window=False)
    return serviced


def test_every_docked_page_window_is_drawn_with_scroll_window(
    sim: Sim, app: AppState, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The operator's report: the panes did not scroll from the arrow and Page keys."""
    runner = build_runner(app)
    counts = _draw_windows_like_the_runner(sim, app, runner, monkeypatch)
    for page in PAGES:
        assert counts.get(page.title) == 1, f"{page.title!r} is drawn without scroll_window()"


@pytest.mark.parametrize("key", [p.key for p in PAGES])
def test_a_page_shown_alone_is_drawn_with_scroll_window(
    sim: Sim, app: AppState, monkeypatch: pytest.MonkeyPatch, key: str
) -> None:
    """`--window KEY` builds the same window; its keys must work there too."""
    runner = build_runner(app, window=key)
    counts = _draw_windows_like_the_runner(sim, app, runner, monkeypatch)
    assert counts.get(PAGES_BY_KEY[key].title) == 1


def test_a_window_drawn_without_scroll_window_is_caught(
    sim: Sim, app: AppState, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The test above is not vacuous: with the call taken out of `draw_page`, a page scores 0."""

    def bare(app_: AppState, page: object) -> None:
        with use_palette(app_.palette):
            page.draw(Demo(app_, page.key))  # type: ignore[attr-defined]

    monkeypatch.setattr(demo_app, "draw_page", bare)
    runner = build_runner(app, window="buttons")
    counts = _draw_windows_like_the_runner(sim, app, runner, monkeypatch)
    assert counts.get(PAGES_BY_KEY["buttons"].title) is None


def test_the_page_windows_carry_the_scroll_window_flags() -> None:
    from imfeel.scroll import SCROLL_WINDOW_FLAGS

    for window in (None, "list"):
        runner = build_runner(AppState(), window=window)
        for win in runner.docking_params.dockable_windows:
            assert win.imgui_window_flags & SCROLL_WINDOW_FLAGS == SCROLL_WINDOW_FLAGS


def test_the_arrow_and_page_keys_scroll_a_page_window(
    sim: Sim, app: AppState, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through the demo's own `draw_page`: the pointer over a page window, PageDown moves it."""
    page = PAGES_BY_KEY["theme"]
    scrolled: list[float] = []

    def body() -> None:
        imgui.set_next_window_pos(imgui.ImVec2(0.0, 0.0))
        imgui.set_next_window_size(imgui.ImVec2(500.0, 300.0))
        imgui.begin(page.title, None, scroll.SCROLL_WINDOW_FLAGS)
        demo_app.draw_page(app, page)
        scrolled.append(float(imgui.get_scroll_y()))
        imgui.end()

    sim.frames(3, body, window=False)
    sim.mouse_move(3.0, 150.0)  # in the window's own margin, over no nested area
    sim.frames(4, body, window=False)
    sim.key(imgui.Key.page_down, True)
    sim.frames(3, body, window=False)
    sim.key(imgui.Key.page_down, False)
    sim.frames(3, body, window=False)
    assert scrolled[-1] > 100.0
    assert not sim.io.config_flags & imgui.ConfigFlags_.nav_enable_keyboard.value


def test_list_prints_the_window_names(capsys: pytest.CaptureFixture[str]) -> None:
    assert demo_app.main(["--list"]) == 0
    assert capsys.readouterr().out.split() == [p.key for p in PAGES]


def test_bad_arguments_are_refused() -> None:
    with pytest.raises(SystemExit):
        demo_app.main(["--theme", "nope"])
    with pytest.raises(SystemExit):
        demo_app.main(["--window", "nope"])
    with pytest.raises(SystemExit):
        demo_app.main(["--frames", "0"])


def test_the_png_writer_writes_a_valid_png(tmp_path: Path) -> None:
    rows = [bytes([10, 20, 30] * 4), bytes([200, 100, 50] * 4)]
    out = tmp_path / "x.png"
    demo_app.write_png(out, 4, 2, rows)
    data = out.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    pos, chunks = 8, {}
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tag = data[pos + 4 : pos + 8]
        body = data[pos + 8 : pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length : pos + 12 + length])
        assert crc == zlib.crc32(tag + body) & 0xFFFFFFFF
        chunks[tag] = body
        pos += 12 + length
    assert struct.unpack(">IIBBBBB", chunks[b"IHDR"]) == (4, 2, 8, 2, 0, 0, 0)
    raw = zlib.decompress(chunks[b"IDAT"])
    assert raw == b"\x00" + rows[0] + b"\x00" + rows[1]


def test_the_demo_does_not_hold_state_in_module_globals() -> None:
    allowed = {"MODULES", "PAGES_BY_KEY"}
    for module in (demo_app, sys.modules["imfeel.demo.pages"], sys.modules["imfeel.demo.state"]):
        for name, value in vars(module).items():
            if name.startswith("_") or name in allowed:
                continue
            mutable = isinstance(value, (list, dict, set))
            assert not mutable, f"{module.__name__}.{name} is mutable module state"


def test_the_modules_the_pages_draw_are_the_library_modules() -> None:
    assert MODULES == {
        "widgets": widgets, "extras": extras, "scroll": scroll, "listview": listview,
        "shortcuts": shortcuts, "theme": theme, "palette": palette, "fonts": fonts,
        "values": values, "imscribe": imscribe,
    }  # fmt: skip
    assert inspect.isfunction(widgets.button)


@pytest.mark.skipif(
    os.environ.get("IMFEEL_TEST_SCREENSHOT") != "1",
    reason="opens a real window under a private Xvfb: set IMFEEL_TEST_SCREENSHOT=1",
)
def test_a_screenshot_of_one_window_is_taken(tmp_path: Path) -> None:
    if shutil.which("unshare") is None or shutil.which("Xvfb") is None:
        pytest.skip("no unshare/Xvfb")
    out = ROOT / "build" / "test-shot.png"
    out.unlink(missing_ok=True)
    done = subprocess.run(
        [
            str(ROOT / "scripts" / "with_display.sh"),
            sys.executable, "-m", "imfeel.demo",
            "--window", "list", "--frames", "40", "--screenshot", str(out),
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
        timeout=120,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout + done.stderr
    assert out.read_bytes().startswith(b"\x89PNG")


# -- the imscribe pages (round two, item 4) -------------------------------------------------------


def test_every_public_imscribe_name_is_drawn_by_a_page_or_listed_with_a_reason() -> None:
    declared = {n for p in PAGES for n in p.shows if n.startswith("imscribe.")}
    listed = set(NOT_SHOWN)
    everything = {f"imscribe.{n}" for n in imscribe.__all__}
    assert everything == declared | listed
    assert not declared & listed, "a name is both shown and listed as not shown"
    assert all(len(reason) > 20 for reason in NOT_SHOWN.values())


def _frame_page(
    sim: Sim, app: AppState, key: str, frames: int = 1, mouse: tuple[float, float] | None = None
) -> None:
    page = PAGES_BY_KEY[key]

    def body() -> None:
        imgui.set_next_window_pos(imgui.ImVec2(0.0, 0.0))
        imgui.set_next_window_size(imgui.ImVec2(800.0, 600.0))
        imgui.begin(page.title, None, scroll.SCROLL_WINDOW_FLAGS)
        demo_app.draw_page(app, page)
        imgui.end()

    if mouse is not None:
        sim.mouse_move(*mouse)
    sim.frames(frames, body, window=False)


def test_the_stream_page_feeds_text_and_the_area_follows_the_tail(sim: Sim, app: AppState) -> None:
    _frame_page(sim, app, "stream", 2)
    state = app.pages["stream"]
    state.rate = 6000.0  # the whole reply in a few frames
    _frame_page(sim, app, "stream", 30)
    assert state.pos > 300
    labels = " ".join(app.labels["stream"][-12:])
    assert "area following: True" in labels
    scrolled = [t for t in app.labels["stream"] if t.startswith("fed ")][-1]
    y, _, most = scrolled.split("scroll ")[1].partition(" / ")
    assert float(y) == pytest.approx(float(most), abs=2.0) and float(most) > 0.0


def test_the_stream_restarts(sim: Sim, app: AppState) -> None:
    _frame_page(sim, app, "stream", 5)
    state = app.pages["stream"]
    state.rate = 6000.0
    _frame_page(sim, app, "stream", 10)
    assert state.pos > 0
    state.rate = 1.0
    state.key = None  # what the restart button sets
    _frame_page(sim, app, "stream", 1)
    assert state.pos < 100


def test_the_diff_page_highlights_python_and_leaves_other_languages_plain(
    sim: Sim, app: AppState
) -> None:
    from imfeel.demo.imscribe_features import python_syntax
    from imfeel.palette import PPTMSTR, to_u32

    with use_palette(PPTMSTR):
        spans = python_syntax(["def f(x):  # note", '    return "s" + 12'], "python")
        assert (0, 3, to_u32(PPTMSTR.syntax_keyword)) in spans[0]
        assert any(c == to_u32(PPTMSTR.text_dim) for _, _, c in spans[0])  # the comment
        kinds = {c for _, _, c in spans[1]}
        assert {to_u32(PPTMSTR.syntax_string), to_u32(PPTMSTR.syntax_number)} <= kinds
        assert python_syntax(["def f(x): pass"], "text") == [[]]
    _frame_page(sim, app, "diff", 3)
    state = app.pages["diff"]
    assert state.view.row_count > 5
    assert len(state.fenced.hosts) >= 1  # the fenced diff is held as a diff view (a Hosted)
    state.side_by_side = True
    _frame_page(sim, app, "diff", 3)
    assert state.view.layout.name == "SIDE_BY_SIDE"


def _find_state(sim: Sim, app: AppState) -> object:
    _frame_page(sim, app, "find", 4)
    return app.pages["find"]


def test_find_matches_marks_and_scrolls_to_the_match(sim: Sim, app: AppState) -> None:
    state = _find_state(sim, app)
    assert state.aligned  # the view's texts are the ones the index was built from
    # Type into the needle field, as a person does: click it, then the characters arrive.
    x0, y0, x1, y1 = state.rects["needle"]
    sim.mouse_move((x0 + x1) / 2, (y0 + y1) / 2)
    _frame_page(sim, app, "find", 3)
    sim.mouse_button(0, True)
    _frame_page(sim, app, "find", 2)
    sim.mouse_button(0, False)
    _frame_page(sim, app, "find", 2)
    sim.io.add_input_characters_utf8("the")
    _frame_page(sim, app, "find", 4)
    assert state.needle == "the"
    assert state.found >= 2
    assert len(state.finder.marks()) >= 2
    first = state.finder.match
    assert first is not None
    # Next steps to the following match.
    x0, y0, x1, y1 = state.rects["next"]
    sim.mouse_move((x0 + x1) / 2, (y0 + y1) / 2)
    _frame_page(sim, app, "find", 3)
    sim.mouse_button(0, True)
    _frame_page(sim, app, "find", 2)
    sim.mouse_button(0, False)
    _frame_page(sim, app, "find", 6)
    second = state.finder.match
    assert second is not None and (second.block, second.start) != (first.block, first.start)
    assert state.scrolled_to >= 0.0


def test_the_markdown_page_names_every_block_kind_the_document_holds(
    sim: Sim, app: AppState
) -> None:
    _frame_page(sim, app, "markdown", 4)
    text = " ".join(app.labels["markdown"])
    for kind in ("MarkdownText", "MarkdownCode", "MarkdownTable", "MarkdownRule"):
        assert kind in text
    for formula in ("inline", "display"):
        assert f"{formula}  typeset" in text


@pytest.mark.parametrize(("key", "attr"), [("stream", "view"), ("diff", "fenced")])
def test_the_copy_as_markdown_box_sets_the_views_copy_format(
    sim: Sim, app: AppState, key: str, attr: str
) -> None:
    from imscribe import TypesetView

    if not hasattr(TypesetView, "set_copy_format"):
        pytest.skip("imscribe 0.3.0 has no copy_format (0.4.0 added it)")
    _frame_page(sim, app, key, 3)
    state = app.pages[key]
    assert getattr(state, attr).copy_format == "text"
    state.copy_markdown = True
    _frame_page(sim, app, key, 2)
    assert getattr(state, attr).copy_format == "markdown"
    assert "copy_format: markdown" in app.labels[key]
    state.copy_markdown = False
    _frame_page(sim, app, key, 2)
    assert getattr(state, attr).copy_format == "text"
    assert "copy_format: text" in app.labels[key]


@pytest.mark.parametrize("key", ["stream", "diff"])
def test_the_copy_as_markdown_box_is_off_without_set_copy_format(
    sim: Sim, app: AppState, key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """imscribe 0.3.0 (the floor) has no `set_copy_format`: the page still draws, the box is off."""
    from imscribe import TypesetView

    monkeypatch.delattr(TypesetView, "set_copy_format", raising=False)
    _frame_page(sim, app, key, 3)
    app.pages[key].copy_markdown = True
    _frame_page(sim, app, key, 2)
    assert app.pages[key].copy_markdown is False
    assert any(t.startswith("copy_format needs imscribe 0.4.0") for t in app.labels[key])


def test_the_markdown_page_says_its_view_was_given_blocks(sim: Sim, app: AppState) -> None:
    _frame_page(sim, app, "markdown", 3)
    line = next(t for t in app.labels["markdown"] if t.startswith("This view was given blocks"))
    assert "no source to copy from" in line and "stream and fenced-diff" in line


def test_the_formula_table_tells_a_refused_formula_from_a_typeset_one(
    sim: Sim, app: AppState
) -> None:
    """The reader's `state` is "set" for a refused formula too: the table asks the library."""
    from imfeel.demo.imscribe_features import refusal

    _frame_page(sim, app, "markdown", 4)
    assert refusal(r"\frac{a}{b}", True) == ""
    assert "pmatrix" in (refusal(r"A = \begin{pmatrix} a \end{pmatrix}", True) or "")
    assert refusal(r"\unsupportedmacro{x}", False) == r"\unsupportedmacro is not in the subset"
    rows = sorted({t for t in app.labels["markdown"] if "  REFUSED: set as source  " in t})
    assert len(rows) == 3, rows  # the matrix, the aligned environment and the unknown macro
    for row in rows:
        kind, _, rest = row.partition("  REFUSED: set as source  ")
        reason, _, source = rest.rpartition("  ")
        assert reason, row  # the library's sentence, so a reader can see why
        assert source, row
    # the source is not cut off: the aligned equation's whole text is in its row
    aligned = next(r for r in rows if "aligned" in r)
    assert r"(a-b)^2 &= a^2 - 2ab + b^2 \end{aligned}" in aligned


def test_no_page_calls_a_settled_decision_open() -> None:
    """The wheel default was decided (keep as built, dq-a6ee29d8595b)."""
    text = (ROOT / "src" / "imfeel" / "demo" / "values_page.py").read_text()
    assert "Open decision for the operator" not in text
    assert "dq-a6ee29d8595b" in text and "keep as built" in text
