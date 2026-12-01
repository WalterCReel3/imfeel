"""
Display check: formulas are typeset by default, in a real hello_imgui runner (real GL context).

    scripts/with_display.sh .venv/bin/python scripts/display/formula.py

Draws one source (a display formula, an inline formula and a ```math fence) three ways in
the same window and compares what each drew:

- `off`:    imscribe's own `parse_markdown(source, theme)`: formulas are off, the dollars are text
            and the math fence is a code block.
- `plain`:  `parse_markdown(..., math=True)`: formulas on, scale 1 (what imscribe does alone).
- `on`:     `imfeel.fonts.read_markdown`: formulas on, math fence read as display, scale 2.

Asserts, then exits non-zero if any fails:

1. `Fonts.math` is True after `load_fonts` (the math face is in the atlas);
2. the formulas of `on` are all "set" (none refused: a refusal is the source shown as code);
3. the library replaced no character with a stand-in while drawing `on` (no tofu in the formulas);
4. the formula block is taller than the same text with math off, and taller again at the
   imfeel scale than at scale 1 (a measured height, not a flag);
5. drawing `on` emits a different vertex count to `off` (the glyphs are really drawn).

Written from the approach of the coordinator's `scratch/imfeel_real_keys.py` (the real runner,
a pre_new_frame / gui hook counting frames), not importing it.
"""

from __future__ import annotations

import sys
from typing import Any

from imgui_bundle import hello_imgui, imgui

from imfeel import fonts
from imfeel.palette import DEFAULT_PALETTE

SOURCE = """\
Inline $x^2 + y^2 = z^2$ in a sentence.

$$
\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}
$$

```math
\\int_0^1 x^2 \\, dx = \\tfrac{1}{3}
```
"""

FRAMES = 12
"""Frames to run: the first ones lay the documents out; the numbers are read on the last."""

results: dict[str, Any] = {}
failures: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def main() -> int:
    from imscribe import MarkdownDocument, TypesetView, parse_markdown

    state: dict[str, Any] = {"frame": 0}

    def load() -> None:
        state["fonts"] = fonts.load_fonts()

    def gui() -> None:
        state["frame"] += 1
        loaded = state["fonts"]
        if not loaded.typeset:
            return
        if "views" not in state:
            theme = fonts.imscribe_theme()
            documents: dict[str, MarkdownDocument] = {
                "off": parse_markdown(SOURCE, theme),
                "plain": parse_markdown(fonts.math_fences_as_display(SOURCE), theme, math=True),
                "on": fonts.read_markdown(SOURCE, theme),
            }
            palette = fonts.imscribe_palette(DEFAULT_PALETTE)
            state["documents"] = documents
            state["palette"] = palette
            state["views"] = {
                name: TypesetView(document, theme=theme, palette=palette)
                for name, document in documents.items()
            }
        imgui.begin("formulas")
        for name, view in state["views"].items():
            imgui.text(name)
            draw_list = imgui.get_window_draw_list()
            before = draw_list.vtx_buffer.size()
            view.draw(palette=state["palette"])
            if state["frame"] == FRAMES:
                results[name] = {
                    "height": view.height,
                    "vertices": draw_list.vtx_buffer.size() - before,
                    "replaced": view.replaced_characters,
                }
            imgui.separator()
        imgui.end()
        if state["frame"] >= FRAMES:
            hello_imgui.get_runner_params().app_shall_exit = True

    runner = hello_imgui.RunnerParams()
    runner.app_window_params.window_title = "imfeel formula check"
    runner.app_window_params.window_geometry.size = (900, 900)
    runner.imgui_window_params.show_menu_bar = False
    runner.ini_disable = True
    runner.fps_idling.enable_idling = False
    runner.callbacks.load_additional_fonts = load
    runner.callbacks.show_gui = gui
    hello_imgui.run(runner)

    loaded = state.get("fonts")
    check(loaded is not None and loaded.typeset, "imscribe's faces loaded (Fonts.typeset)")
    if loaded is None or not loaded.typeset or "on" not in results:
        print("FAIL no frame drew the documents; nothing more can be checked")
        return 1
    check(loaded.math, "the math face is in the atlas (Fonts.math)")

    spans = [s for b in state["documents"]["on"].blocks for s in getattr(b, "formulas", ())]
    print("formulas:", [(s.source, s.display, s.state) for s in spans], flush=True)
    check(len(spans) == 3, "three formulas read (inline, $$ display, math fence)")
    check(all(s.state == "set" for s in spans), "every formula was set, none refused")
    check(
        sum(1 for s in spans if s.display) == 2 and sum(1 for s in spans if not s.display) == 1,
        "two display and one inline",
    )
    print("measured:", results, flush=True)
    off, plain, on = results["off"], results["plain"], results["on"]
    check(on["replaced"] == 0, "no character replaced by a stand-in while drawing the formulas")
    # Two display formulas, each set twice as large: more than two lines of the theme's
    # paragraphs taller than the same document at scale 1.
    extra = on["height"] - plain["height"]
    line = fonts.role_pitch(fonts.Role.PROSE)
    check(
        extra > 2 * line,
        f"on (scale {fonts.FORMULA_SCALE}) is taller than plain (scale 1) by more than two lines "
        f"({on['height']:.1f} - {plain['height']:.1f} = {extra:.1f} > {2 * line:.1f})",
    )
    check(
        plain["height"] < off["height"],
        "formulas on set the source as formulas: plain (no code block, no raw LaTeX) is "
        f"shorter than off ({plain['height']:.1f} < {off['height']:.1f})",
    )
    check(on["vertices"] != off["vertices"], "drawing on emits other vertices than off")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
