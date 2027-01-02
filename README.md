# imfeel

Consistent look and feel for Dear ImGui apps in Python: a small library of conventions (buttons, links, scroll areas, lists, shortcuts, a semantic palette) on imgui_bundle, with imscribe and imtypeset for all text. Not a framework: plain functions and begin/end context managers, small per-widget state keyed by ImGui ID, raw `imgui` always usable, adoption opt-in.

**The demo is the specification.** `python -m imfeel.demo` shows every default the library sets, labelled with the convention it follows; a default that is not in the demo is not a default (`tests/test_demo.py` checks this mechanically).

Status: rounds one and two (the foundation and first components; `scroll_window`, formulas on by default, value controls, combo colours, the full imscribe demo) are merged into `main` as `3b54529` (repository https://github.com/WalterCReel3/imfeel). Round three (`list_view` activation and ids, the popup guard, `apply_style(metrics=)` with orbital's metrics, `scale` that scales fonts, the imscribe floor at 0.3.0, version 0.2.0) is merged into `main` (PR #2, `471585c`); the CI lock followed in PR #3 (`2fdea66`). Nothing here has been drawn on a real display or driven with a real pointer: screenshots are Xvfb under software GL, and interaction is exercised through simulated input in the tests and injected through `io` in the display checks. See `docs/DECISIONS.md` ("What was not verified" and, for rounds two and three, "What was not verified in round two" and "What was not verified in round three").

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

**A view the body does not draw.** An imscribe view answers Ctrl+A and Ctrl+C from its `draw()`. When a body skips `view.draw()` on a frame (a hidden tab, a collapsed header), call `view.handle_keys()` in its place, once per frame and never as well as `draw()`: both in one frame would copy twice. Guard it with `getattr(view, "handle_keys", None)` so an older imscribe still works: `TypesetView.handle_keys` is in imscribe 0.4.0 and later (`TypesetDiffView.handle_keys` is in 0.3.0). `scroll_area` and `scroll_window` do not call it for you, because they cannot tell whether the body drew the view.

**Selection ownership.** `list_view` takes a turn on imscribe's selection ownership (`imscribe.ui.ownership.SELECTION_OWNERSHIP.take()`) when the user selects rows, by pointer or keys, so an older text selection in an imscribe view stops answering Ctrl+C and Ctrl+A. It does nothing on a frame without a user selection, and nothing if the imscribe in use has no such module (`SELECTION_OWNERSHIP` is in 0.3.0, the floor, and later).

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

No editable install is possible without a network, so the venv reuses another project's site-packages. See `make bootstrap` for the recipe; in short, `python3 -m venv .venv`, then a `.pth` in it naming a site-packages that holds imgui-bundle 1.92.900, imscribe >= 0.3.0 (the floor in `pyproject.toml`; the venv here has 0.4.0), imtypeset, PyOpenGL and the dev tools, and a second `.pth` naming `./src`. With a network, `make bootstrap RUN=1 NET=1` installs what CI installs: the versions named in `requirements-dev.lock`, each file checked against its hash (`pip install --require-hashes`), then imfeel editable with no dependencies; see "Dependency versions" below. `.venv/bin/pip install -e '.[dev]'` still works and installs the newest versions `pyproject.toml`'s ranges allow (`make bootstrap RUN=1 NET=1 UNLOCKED=1` does the same, and is what happens when there is no lock file). `PYTHONPATH=src` (the Makefile exports it) and pytest's `pythonpath = ["src"]` make the `.pth` for `./src` optional.

## Make targets

| target | does |
| --- | --- |
| `make help` | list targets |
| `make bootstrap` | print the venv recipes (`RUN=1 SITE=...` runs the offline one; `RUN=1 NET=1` installs from `requirements-dev.lock` with hashes, or from `pyproject.toml`'s ranges with `UNLOCKED=1` or when there is no lock) |
| `make lock` | resolve `requirements-dev.lock` and `requirements.lock` with uv. **Needs the network and uv 0.14.0** (`UV=/path/to/uv` if it is not on `PATH`); `UPGRADE=1` takes the newest versions the ranges allow, otherwise every version the lock already holds is kept |
| `make lock-check` | offline: both lock files exist and agree with `pyproject.toml` (part of `make check`) |
| `make test` | pytest |
| `make lint` | ruff check + black --check (both always run; fails if either did) |
| `make format` / `make format-file FILE=...` | black in place (prefer `format-file`) |
| `make typecheck` | mypy (strict) over `src/imfeel` |
| `make check` | lint + typecheck + lock-check + test, in that order; it stops at the first target that fails (`make -k check` runs every target anyway and reports each failure) |
| `make demo` | `python -m imfeel.demo` |
| `make shot` | screenshot the demo to `build/demo.png` (`SHOT=`, `ARGS=`) |
| `make shots` | one screenshot per demo window into `build/shots/` |
| `make display-checks` | run every `scripts/display/[a-z]*.py` on the real hello_imgui runner under `scripts/with_display.sh` (`CHECK=name` for one); each injects input through `io`, measures, and exits non-zero on a failed check. Not part of `make check`: it needs a display or the private Xvfb |
| `make dist` | a wheel and an sdist of `HEAD` (the commit, not the working tree) into `dist/`, built twice and compared, held to what `pyproject.toml` describes; needs `build`, `hatchling` and `twine` in `.venv` |
| `make clean` | remove caches and `build/` |

`PY=` overrides the interpreter (default `./.venv/bin/python`).

## Tests

`make check` runs ruff, black, mypy (strict), the lock check and pytest; CI runs the same checks as separate steps, so one failure does not hide another (below). The suite is headless: `tests/harness.py` drives Dear ImGui with no window and no backend (simulated mouse, keys and wheel across frames; its docstring records exactly what works), and the scroll, list and shortcut tests drive real input through it, including a real imscribe `TypesetView` inside a `scroll_area`. `tests/test_demo.py` runs every demo page and checks that what each declares was drawn and that every default the library exports is declared by a page. One test opens a real window under a private Xvfb and is skipped unless `IMFEEL_TEST_SCREENSHOT=1`.

`scripts/display/` holds one standalone script per behaviour that needs the real runner (`keys_pane.py`, `keys_nested.py`, `keys_demo.py` (every demo window, docked), `drag_edge.py`, `slider_keys.py`, `formula.py`, `find.py`, `popup_keys.py` (a popup open over a `scroll_window()` pane owns the keys: PageDown, Down and End leave the pane at 0 and the popup open, and the pane scrolls again once the popup closes)); `make display-checks` runs them. They use the real window, docking and frame clock, with input injected through `io` as a backend would send it. **They are not a substitute for a person at a real display and pointer**, which nobody has used on the round-two work.

## Dependency versions

`pyproject.toml` declares ranges (`imgui-bundle==1.92.900`, `imscribe>=0.3.0`, the `dev` extra's minimums), and they stay ranges: someone running `pip install imfeel` from PyPI is not pinned. Only CI and development are. Two files at the root, written by `make lock` and committed, pin them:

- `requirements-dev.lock`: the dependencies, the `dev` extra and the build backend (hatchling), every file with its hash. CI, the release build (`.github/workflows/release.yml`) and `make bootstrap RUN=1 NET=1` install it with `pip install --require-hashes`, so the release's `build`, `hatchling` and `twine` are the pinned, hashed versions development uses.
- `requirements.lock`: the dependencies only, resolved with the dev lock's versions as constraints, so it is a subset of it.

The lock covers CPython 3.11 to 3.14 on Linux x86_64 (the `[tool.uv]` table in `pyproject.toml` says so and changes nothing for a PyPI install); `scripts/lock.py covers` says whether this machine is one of them. `scripts/lock.py` is pptmstr's, vendored and adapted (its header says from which commit and what changed). `make lock` is the only step that needs the network and uv, and it refuses any uv but the version `scripts/lock.py` names (`UV_VERSION`, 0.14.0; `pip install uv==0.14.0` into any venv and pass it as `make lock UV=...`). `make lock-check` is offline and is part of `make check`, so a `pyproject.toml` edit that the lock does not match fails the gate until `make lock` is run again. Without `UPGRADE=1`, `make lock` keeps every version the lock already holds that still satisfies the ranges.

### What CI runs

`.github/workflows/ci.yml` (push to `main`, pull requests) installs from `requirements-dev.lock` and then runs `pip check`, `make lint`, `make typecheck`, `make test` and `make lock-check` as five separate steps, each of which runs even when an earlier one failed (but not when the venv step failed or the run was cancelled); the job is red if any of them was, so one run names every failure. It is no longer `make check` in one step. A `dist` job builds the wheel and sdist with the tools from the same lock.

`.github/workflows/newest.yml` is the weekly heads-up (Mondays 06:00 UTC, and by hand from the Actions tab): it installs **without** the lock (`pip install -e '.[dev]'`, the newest versions the ranges allow), prints `pip freeze`, and runs the same checks except `make lock-check`. It has no `push` or `pull_request` trigger, so it blocks no pull request, and it is not in branch protection. Its red or green is the whole signal.

**When the weekly run goes red,** open a small pull request: run `make lock UPGRADE=1` (network and uv, so the operator runs it), fix what the newer versions broke, or, if one release is simply wrong, cap it in `pyproject.toml`'s range with a comment saying why, and commit the new lock files. That pull request's own CI run, on the new lock, is the proof. A red run caused by the index or a runner needs no pull request: run it again by hand.

The workflows have not run on GitHub: they were written and their YAML read offline, and `tests/test_dist.py` holds their shape. The lock files are generated by `make lock` on a machine with the network and are committed afterwards; nothing here says they resolve and install on all four Pythons until the first CI run.

## Releasing

`docs/RELEASING.md` is the route to PyPI (imscribe's, for a pure-Python wheel): `scripts/make_dist.py`, `.github/workflows/release.yml` (a pushed tag `v0.2.0`, the version in `pyproject.toml`, publishes by Trusted Publishing; a manual run with `testpypi` ticked goes to TestPyPI) and `.github/workflows/ci.yml` (with `newest.yml`, the weekly run; see "Dependency versions"). Everything that publishes is the owner's; the workflows had not been run on GitHub when round two wrote this (0.1.0 is on PyPI since, relayed by the coordinator, not checked here). For 0.1.0 the wheel was built and installed into a fresh venv offline and carried the vendored font and its licence; no 0.2.0 wheel has been built by round three's builders (the final gate runs `make dist`). `README-pypi.md` is the page PyPI shows.

## Licence

MIT. `src/imfeel/assets/fonts/Inconsolata-Bold.ttf` is under the SIL Open Font License 1.1 (`OFL.txt` beside it).
