"""
What a demo page is handed: the app's state, and the labelled-drawing helpers.

**The demo is the specification** (the operator's requirement): every default imfeel
sets appears in it, labelled, and nothing appears that the library does not do. So a
page does not hard-code a number: `Demo.constant` reads it off the module, and every
call a page makes that stands for a default is recorded (`Demo.shows`). `tests/test_demo.py`
runs every page and checks that what each *declares* it shows was *drawn*, and that
what the library exports as a default is declared by some page.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, TypeVar

import imscribe
from imgui_bundle import imgui

from .. import extras, fonts, listview, palette, scroll, shortcuts, theme, values, widgets
from ..fonts import DEFAULT_RENDERING, Fonts, RenderingConfig, em
from ..palette import DEFAULT_PALETTE, Palette, hex_of, to_imvec4

T = TypeVar("T")

MODULES: dict[str, Any] = {
    "widgets": widgets,
    "extras": extras,
    "scroll": scroll,
    "listview": listview,
    "shortcuts": shortcuts,
    "theme": theme,
    "palette": palette,
    "fonts": fonts,
    "values": values,
    "imscribe": imscribe,
}
"""The library's modules by the short name a page declares what it shows with."""


@dataclass
class AppState:
    """Everything the demo keeps between frames. One per run; no module-level state."""

    palette: Palette = DEFAULT_PALETTE
    dirty: bool = True
    """`apply_style` is due: set by the theme switcher, cleared before the next frame."""
    metrics_name: str = "pptmstr"
    """Which `theme.METRIC_SETS` entry `apply_style` is given (the Theme page's chooser)."""
    scale: float = 1.0
    """The `scale` `apply_style` is given (the Theme page's chooser); 1.0 is pptmstr's pixels."""
    fonts: Fonts | None = None
    rendering: RenderingConfig = DEFAULT_RENDERING
    pages: dict[str, Any] = field(default_factory=dict)
    """Per-page state, by page key (made on first use)."""
    seen: dict[str, set[str]] = field(default_factory=dict)
    """What each page has drawn so far, by page key: `module.name` strings."""
    labels: dict[str, list[str]] = field(default_factory=dict)
    """The text each page has emitted through the labelled-drawing helpers, by page key."""
    followed: str = ""
    """The last link a document view had clicked (the demo follows nothing; it says so)."""
    documents: dict[str, Any] = field(default_factory=dict)
    scribe_theme: Any = None
    scribe_theme_for: RenderingConfig | None = None
    scribe_palettes: dict[Palette, Any] = field(default_factory=dict)


class Demo:
    """The context one page is drawn with: the palette, its state, and the drawing helpers."""

    def __init__(self, app: AppState, page: str) -> None:
        self.app = app
        self.page = page
        app.seen.setdefault(page, set())
        app.labels.setdefault(page, [])

    # -- state and records -------------------------------------------------------------

    @property
    def palette(self) -> Palette:
        return self.app.palette

    def store(self, factory: Callable[[], T]) -> T:
        """This page's state, made by `factory` on first use."""
        if self.page not in self.app.pages:
            self.app.pages[self.page] = factory()
        found: T = self.app.pages[self.page]
        return found

    def shows(self, module: str, *names: str) -> None:
        """
        Record that the page just drew these defaults of `module` (`module.name`).

        A claim, not proof: `tests/test_demo.py` also requires each name to appear in the text the
        page emitted through the helpers below (`is_labelled`), so a default is shown only if it
        is named on screen.
        """
        self.app.seen[self.page].update(f"{module}.{name}" for name in names)

    def _emit(self, text: str) -> None:
        self.app.labels[self.page].append(text)

    # -- labelled drawing --------------------------------------------------------------

    def heading(self, title: str) -> None:
        self._emit(title)
        widgets.section(title, palette=self.palette)
        self.shows("widgets", "section")

    def convention(self, text: str) -> None:
        """The convention a block of the page demonstrates, in the dim ink, wrapped."""
        self._emit(text)
        imgui.push_text_wrap_pos(0.0)
        imgui.text_colored(to_imvec4(self.palette.text_dim), f"Convention: {text}")
        imgui.pop_text_wrap_pos()

    def note(self, text: str) -> None:
        self._emit(text)
        imgui.push_text_wrap_pos(0.0)
        imgui.text_colored(to_imvec4(self.palette.text_dim), text)
        imgui.pop_text_wrap_pos()

    def line(self, text: str) -> None:
        """One line of text, wrapped at the window's edge."""
        self._emit(text)
        imgui.push_text_wrap_pos(0.0)
        imgui.text_unformatted(text)
        imgui.pop_text_wrap_pos()

    def constants(self, module: str, names: Sequence[str], *, ident: str = "") -> None:
        """
        Constants read off `module`, one wrapped line each: `module.NAME = value  [px at the font
        in force, for an ems value]`. Recording them as shown. `ident` is unused: it keeps
        calls readable where one page lists several groups.
        """
        del ident
        mod = MODULES[module]
        for name in names:
            value = getattr(mod, name)
            tail = f"   [{_px(value)}]" if name.endswith("_EMS") else ""
            self.line(f"{module}.{name} = {_show(value)}{tail}")
        self.shows(module, *names)

    def swatch(self, colour: tuple[float, float, float, float], label: str) -> None:
        """A filled square the height of a line, then `label`."""
        self._emit(label)
        size = imgui.get_text_line_height()
        origin = imgui.get_cursor_screen_pos()
        draw = imgui.get_window_draw_list()
        low, high = origin, imgui.ImVec2(origin.x + 2.0 * size, origin.y + size)
        draw.add_rect_filled(low, high, palette.to_u32(colour))
        draw.add_rect(low, high, palette.to_u32(self.palette.border))
        imgui.dummy(imgui.ImVec2(2.0 * size, size))
        imgui.same_line()
        imgui.text(label)

    def text(self, text: str) -> None:
        """One unwrapped line of text, which the page's labels count."""
        self._emit(text)
        imgui.text(text)

    # -- imscribe documents ------------------------------------------------------------

    def typeset_ready(self) -> bool:
        return bool(self.app.fonts is not None and self.app.fonts.typeset)

    def draw_document(self, key: str, source: str) -> bool:
        """
        `source` as an imscribe markdown view in imfeel's default rendering. False when
        imscribe cannot draw (its fonts did not load): the page says so instead.

        The view has a link handler, which is what makes imscribe ink a link in the palette's
        `link` ink (accent): without one a link is drawn as plain text. The handler follows
        nothing (a demo opens no browser); it records the target in `AppState.followed`.
        """
        if not self.typeset_ready():
            imgui.text_colored(
                to_imvec4(self.palette.warn),
                "imscribe is not drawing in this run (its fonts did not load), so text "
                "set by imtypeset is not shown.",
            )
            return False
        view = self.document_view(key, source)
        assert view is not None
        view.draw(palette=self.scribe()[1])
        return True

    def scribe(self) -> tuple[Any, Any]:
        """imscribe's `Theme` for the rendering switch in force, and `Palette` for this palette."""
        app = self.app
        if app.scribe_theme is None or app.scribe_theme_for != app.rendering:
            app.scribe_theme = fonts.imscribe_theme(app.rendering)
            app.scribe_theme_for = app.rendering
            app.documents.clear()
        palette = app.scribe_palettes.get(self.palette)
        if palette is None:
            palette = app.scribe_palettes[self.palette] = fonts.imscribe_palette(self.palette)
        return app.scribe_theme, palette

    def document_view(self, key: str, source: str) -> Any:
        """
        The kept `TypesetView` of `source` under `key` (made on first use, with formulas on and a
        link handler), or None when imscribe is not drawing in this run.
        """
        if not self.typeset_ready():
            return None
        from imscribe import TypesetView

        app = self.app
        theme, palette = self.scribe()
        view = app.documents.get(key)
        if view is None:
            view = TypesetView(
                fonts.read_markdown(source, theme),
                theme=theme,
                palette=palette,
                math=True,
                on_link=lambda target: setattr(app, "followed", target),
            )
            app.documents[key] = view
        return view


def is_labelled(name: str, texts: Sequence[str]) -> bool:
    """
    Whether `module.name` is named in `texts`: its member name, case and `_`-vs-space aside
    (a trailing `_` is a Python spelling of a keyword and is dropped).
    """
    member = _norm(name.partition(".")[2].rstrip("_"))
    return any(member in _norm(text) for text in texts)


def _norm(text: str) -> str:
    return text.lower().replace("_", " ")


def _show(value: object) -> str:
    if isinstance(value, float):
        return f"{value:g}"
    if isinstance(value, tuple):
        return "(" + ", ".join(_show(v) for v in value) + ")"
    return str(value)


def _px(value: object) -> str:
    if isinstance(value, (int, float)):
        return f"{em(float(value)):g} px"
    if isinstance(value, tuple):
        return "(" + ", ".join(f"{em(float(v)):g}" for v in value) + ") px"
    return ""


def hex_label(colour: tuple[float, float, float, float]) -> str:
    """`#RRGGBB`, with the alpha when it is not 1."""
    text = "#" + hex_of(colour)
    return text if colour[3] == 1.0 else f"{text} @ {colour[3]:g}"
