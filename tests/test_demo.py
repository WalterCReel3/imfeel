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

import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import extras, fonts, listview, palette, scroll, shortcuts, theme, widgets
from imfeel.demo import PAGES, PAGES_BY_KEY, AppState, Demo, all_declared, build_runner
from imfeel.demo import app as demo_app
from imfeel.demo.docs import RENDERING_SAMPLE, long_document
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
