# imfeel

Consistent look and feel for Dear ImGui apps in Python: a small library of conventions (buttons, links, scroll areas, lists, shortcuts, a semantic palette) on imgui_bundle, with imscribe and imtypeset for all text. Not a framework: plain functions and begin/end context managers, small per-widget state keyed by ImGui ID, raw `imgui` always usable, adoption opt-in.

**The demo is the specification.** `python -m imfeel.demo` shows every default the library sets, labelled with the convention it follows; a default that is not in the demo is not a default (`tests/test_demo.py` checks this mechanically).

Status: rounds one and two (the foundation and first components; `scroll_window`, formulas on by default, value controls, combo colours, the full imscribe demo) are merged into `main` as `3b54529` (repository https://github.com/WalterCReel3/imfeel). Round three (`list_view` activation and ids, the popup guard, `apply_style(metrics=)` with orbital's metrics, `scale` that scales fonts, the imscribe floor at 0.3.0, version 0.2.0) is on branch `feat/round-3`, **not pushed**. Nothing here has been drawn on a real display or driven with a real pointer: screenshots are Xvfb under software GL, and interaction is exercised through simulated input in the tests and injected through `io` in the display checks. See `docs/DECISIONS.md` ("What was not verified" and, for rounds two and three, "What was not verified in round two" and "What was not verified in round three").

## What is in it

| module | provides |
| --- | --- |
| `imfeel.palette` | `Palette` (a frozen dataclass of named roles, RGBA), `THEMES` (`pptmstr` the default, `pptmstr_light`, `pptmstr_high_contrast`, orbital's `cyberpunk` and `plain`), `link_inks`, `button_colours`, `scrollbar_alphas`, `well_colours`, `header_colours` (the selected, hovered and held fills of a row or combo item, audited by `theme.combo_contrasts`) |
| `imfeel.theme` | `apply_style(palette, metrics=, scale=, scale_fonts=)` (once, never touches keyboard navigation; `scale` other than 1.0 also scales Dear ImGui's fonts, not typeset text, and `scale_fonts=True` / `False` forces it on or off; `apply_style(palette)` leaves a host's `font_scale_main` alone), `use_palette` / `current_palette` (a context variable, not a global), `StyleMetrics` (a frozen value in ems, with `with_`), `METRICS` (pptmstr's, the default), `ORBITAL_METRICS` and `METRIC_SETS` |
| `imfeel.fonts` | `em()`, `load_fonts()` (UI font, then imscribe's faces), imscribe's default rendering as data plus `imscribe_theme` / `imscribe_palette`, and formulas on by default: `read_markdown` (display, inline and `math` fences typeset), `FORMULA_SCALE` 2.0 / `FORMULA_LINES` 5.0 from pptmstr, `formula_scale`, `math_ready` |
| `imfeel.widgets` | `button`, `small_button`, `safe_button` (mouse release only, for dangerous actions), `link`, `section`, `help_mark`, `dialog_style` and helpers |
| `imfeel.extras` | `notice` (always one row), `ellipsis`, `path_tail`, `begin_context_menu`, `multiline_input`, `hint_colour` |
| `imfeel.scroll` | `scroll_area` (one scrollbar policy, keys when focused or hovered, follow-tail, drag-edge scroll that works with imscribe views, `padding=` in ems; a popup open above it owns its wheel, press and keys, a tooltip does not), **`scroll_window()`** (the same keys, drag-edge and follow-tail for any window, a docked pane included; called last in its body, with `SCROLL_WINDOW_FLAGS` at `begin`), `follow_tail`, `wheels_here`, `edge_scroll` |
| `imfeel.values` | `slider_float`, `slider_int`, `drag_float`, `drag_int`, `vslider_float`, `vslider_int`, `combo`: the arrow keys step a hovered or last-clicked control with keyboard navigation off (Shift coarse, Ctrl fine); `key_step`, the helper under them |
| `imfeel.listview` | `list_view` (rows of one height, Dear ImGui's native multi-select and box-select, keyboard rows, clipped 10,000-row lists; `on_activate=` for a double-click or Enter; `ids=` so the selection survives an insert or delete) and `Selection` (`ids()`) |
| `imfeel.shortcuts` | `shortcut` (focus-scoped routing), `escape_closes` (one Escape, one layer), `copy_shortcut` |
| `imfeel.demo` | the demo app (16 windows, including the imscribe features, every combo state per theme, and a metrics and scale chooser on the Theme page) and its `--screenshot` mode |

The main names above are exported from `imfeel` too (`imfeel.__all__`). Sizes are ems of the UI font (16 px at scale 1, which reproduces pptmstr's pixels). Keyboard navigation is never turned on: keys are routed with `imgui.shortcut`.

`docs/DEFAULTS.md` is the inventory of pptmstr's look-and-feel defaults (every value cites `file:function`) and the nine inconsistencies with the one default adopted for each. `docs/DECISIONS.md` records every decision with its reason and what was not verified. `docs/FOR-COORDINATOR.md` lists what the other repositories would need or gain; nothing in them was changed.

## Run the demo

```
make demo                                   # python -m imfeel.demo (needs a display)
make shot                                   # one PNG of the docked layout: build/demo.png
make shot ARGS="--window list --theme pptmstr_light"
make shots                                  # one PNG per window: build/shots/
make display-checks                         # real-runner checks in scripts/display/ (below)
.venv/bin/python -m imfeel.demo --list      # the window names
```

`--window KEY` shows one window full size, `--theme NAME` starts in a palette, `--frames N` sets how many frames run before the grab. The screenshot needs **no numpy**: the frame is read with `glReadPixels` through PyOpenGL and written as a PNG by hand. `scripts/with_display.sh` uses the real display where `xdpyinfo` answers and otherwise a private Xvfb in a user namespace (a sandbox where `DISPLAY` is set but unreachable, or where `xvfb-run` hangs, works with it). Output has to be under the repository.

## Setup (offline)

No editable install is possible without a network, so the venv reuses another project's site-packages. See `make bootstrap` for the recipe; in short, `python3 -m venv .venv`, then a `.pth` in it naming a site-packages that holds imgui-bundle 1.92.900, imscribe >= 0.3.0 (the floor in `pyproject.toml`; the venv here has 0.4.0), imtypeset, PyOpenGL and the dev tools, and a second `.pth` naming `./src`. With a network, `.venv/bin/pip install -e '.[dev]'` does it. `PYTHONPATH=src` (the Makefile exports it) and pytest's `pythonpath = ["src"]` make the `.pth` for `./src` optional.

## Make targets

| target | does |
| --- | --- |
| `make help` | list targets |
| `make bootstrap` | print the offline venv recipe (`RUN=1 SITE=...` to run it) |
| `make test` | pytest |
| `make lint` | ruff check + black --check |
| `make format` / `make format-file FILE=...` | black in place (prefer `format-file`) |
| `make typecheck` | mypy (strict) over `src/imfeel` |
| `make check` | lint + typecheck + test |
| `make demo` | `python -m imfeel.demo` |
| `make shot` | screenshot the demo to `build/demo.png` (`SHOT=`, `ARGS=`) |
| `make shots` | one screenshot per demo window into `build/shots/` |
| `make display-checks` | run every `scripts/display/[a-z]*.py` on the real hello_imgui runner under `scripts/with_display.sh` (`CHECK=name` for one); each injects input through `io`, measures, and exits non-zero on a failed check. Not part of `make check`: it needs a display or the private Xvfb |
| `make dist` | a wheel and an sdist of `HEAD` (the commit, not the working tree) into `dist/`, built twice and compared, held to what `pyproject.toml` describes; needs `build`, `hatchling` and `twine` in `.venv` |
| `make clean` | remove caches and `build/` |

`PY=` overrides the interpreter (default `./.venv/bin/python`).

## Tests

`make check` runs ruff, black, mypy (strict) and pytest. The suite is headless: `tests/harness.py` drives Dear ImGui with no window and no backend (simulated mouse, keys and wheel across frames; its docstring records exactly what works), and the scroll, list and shortcut tests drive real input through it, including a real imscribe `TypesetView` inside a `scroll_area`. `tests/test_demo.py` runs every demo page and checks that what each declares was drawn and that every default the library exports is declared by a page. One test opens a real window under a private Xvfb and is skipped unless `IMFEEL_TEST_SCREENSHOT=1`.

`scripts/display/` holds one standalone script per behaviour that needs the real runner (`keys_pane.py`, `keys_nested.py`, `keys_demo.py` (every demo window, docked), `drag_edge.py`, `slider_keys.py`, `formula.py`, `find.py`); `make display-checks` runs them. They use the real window, docking and frame clock, with input injected through `io` as a backend would send it. **They are not a substitute for a person at a real display and pointer**, which nobody has used on the round-two work.

## Releasing

`docs/RELEASING.md` is the route to PyPI (imscribe's, for a pure-Python wheel): `scripts/make_dist.py`, `.github/workflows/release.yml` (a pushed tag `v0.2.0`, the version in `pyproject.toml`, publishes by Trusted Publishing; a manual run with `testpypi` ticked goes to TestPyPI) and `.github/workflows/ci.yml`. Everything that publishes is the owner's; the workflows had not been run on GitHub when round two wrote this (0.1.0 is on PyPI since, relayed by the coordinator, not checked here). For 0.1.0 the wheel was built and installed into a fresh venv offline and carried the vendored font and its licence; no 0.2.0 wheel has been built by round three's builders (the final gate runs `make dist`). `README-pypi.md` is the page PyPI shows.

## Licence

MIT. `src/imfeel/assets/fonts/Inconsolata-Bold.ttf` is under the SIL Open Font License 1.1 (`OFL.txt` beside it).
