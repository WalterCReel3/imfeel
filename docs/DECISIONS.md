# imfeel decisions

Each entry: the decision, then the reason. Appended as work lands; later entries may overturn earlier ones and say so.

## Package skeleton

### Offline venv through `.pth` files, not an editable install

`./.venv` is made with `python3 -m venv`, plus one `.pth` pointing at pptmstr's `site-packages` (which holds imgui-bundle 1.92.900, imscribe 0.2.0, imtypeset and the dev tools) and a second pointing at `./src`. Reason: the sessions that built this have no network, so `pip install -e` cannot run. The `.pth` for `./src` is not load-bearing: the Makefile exports `PYTHONPATH=src` and pytest sets `pythonpath = ["src"]`, and the suite was run with the `.pth` removed to check. `make bootstrap` prints the recipe. Consequence: the venv depends on another project's tree existing; it is a development convenience, not a deployment story. With a network, `pip install -e '.[dev]'` replaces all of it.

### The tools are run as `python -m ruff|black|mypy`

The venv's `bin/` has no `ruff`, `black` or `mypy` launchers (only the borrowed site-packages is shared, not its scripts), so the Makefile calls them through the interpreter. Same effect, works with either venv shape.

### Pins

`imgui-bundle==1.92.900` is exact because pptmstr and imscribe pin the same version and a process holds one imgui_bundle: a different version in imfeel would be a different Dear ImGui under the same apps. `imscribe>=0.2.0` is a floor, as 0.2.0 is the first full release (imscribe's own `requires`). Dev extras mirror imscribe's, minus its release tooling (`build`, `twine`).

### Tooling configured like imscribe's

Line length 100, ruff `E F I UP B`, black py311, mypy strict with `ignore_missing_imports`, pytest `filterwarnings = ["error"]`. `filterwarnings=error` was tried and does not break imgui_bundle headless. Addition: ruff's isort treats `harness` (tests/harness.py, imported as a top-level module) as first-party so the import order is stable.

### Minimal Makefile

Targets: help, bootstrap, test, lint, format, format-file, typecheck, check, demo, shot, clean. imscribe's Makefile (725 lines) carries imtypeset-library selection, a pairing check, a dist build and per-page shots; imfeel only consumes imscribe and imtypeset as installed packages, so none of that applies. `format-file` is kept because several agents write in one tree and a tree-wide `make format` can reformat someone else's half-written file.

### `make shot` and the display

`make shot` runs the demo directly where `DISPLAY` is set, and under `xvfb-run` otherwise (or with `XVFB=1`). Measured in the build sandbox: `xvfb-run -a python -c ...` hangs and was killed by timeout, matching imscribe's note that Xvfb cannot create its lock file under `/tmp` there. So in a sandbox like this one the screenshot may need a reachable `DISPLAY`, or imscribe's Xvfb-in-user-namespace recipe (`scripts/mouse_probe.py::xvfb_command`); the demo task decides which. Not verified against a real display from this task, as the demo does not exist yet.

### Headless test harness: no render backend

`tests/harness.py` drives Dear ImGui in the pytest process with no window and no backend. Only `io.backend_flags |= renderer_has_textures` is needed (without it the first `new_frame` asserts the font atlas is not built); fonts then build lazily. Input is queued and applied at the start of the next frame; a click takes three frames (hover, press, release). A guard fixture closes a frame a test left open, as imscribe's conftest does, so one failing test does not cascade into every later one.

---

*Everything below was appended by task `if-docs2` from the board's task results and the code in this tree. Each decision is stated with its reason; what was not verified is said so. Commit SHAs are on branch `feat/foundation-and-demo`: skeleton `b5cee4f`, defaults `fb73631`, theme `1e0f28f`, widgets `09f3df7`, extras `e034cfb`, scroll `82754b4`, list `094e7cd`, demo `399831f`.*

## The nine inconsistencies: what imfeel adopted

The numbering and the evidence are in `docs/DEFAULTS.md` section 1. The coordinator's initiative file names five of the nine (rows I1 to I5) and three operator examples (I6 to I8); **I9 (px versus em) is the survey's own**, not the coordinator's.

| # | adopted | where | reason, and what differs from the proposal |
|---|---|---|---|
| I1 | Up/Down one row, PageUp/PageDown a page, Home/End, Shift extends; no `j`/`k` | `listview.list_view` | arrows are what the other two lists and every desktop list use; `j`/`k` collide with typing. A page is the visible rows less one |
| I2 | four controls with fixed roles: `button` (28 px), `small_button` (22 px), `link`, `safe_button`; form buttons use `BUTTON_WIDTH_PRIMARY_EMS` 6.875 and `BUTTON_WIDTH_SECONDARY_EMS` 5.625 | `widgets` | keeps pptmstr's two literal widths (110/90 px) as ems and names the four behaviours |
| I3 | vertical scrollbar always shown, horizontal only when asked, no negative-width inset | `scroll.scroll_area` | a view is measured against the child's width, so a bar that appears when content outgrows the pane re-breaks every paragraph (pptmstr's own reason, `detail.py:_begin_body`) |
| I4 | rows are `imgui.selectable`, 1.75 em (28 px at 16), touching, selected = `header` fill + 3 px `focus` bar | `listview.list_view` | native multi-select needs `selectable`; the edge bar is the channel both draw-list rows already shared and does not depend on hue. Row height is the DEFAULTS proposal (equals a button's frame and pptmstr's inbox row); no outline on the focused row |
| I5 | `escape_closes()`: topmost popup only, no key repeat, not while a text input wants the keyboard; takes the key for the rest of the frame | `shortcuts.escape_closes` | one Escape closes one layer. The key lock (`set_key_owner`, lock this frame) is what keeps it to one layer whichever popup asks first; the topmost check matters when the outer asks before the inner is drawn (both orders are tested, and each mutation fails a test) |
| I6 | keyboard scrolling when focused **or hovered** | `scroll.scroll_area` | see the scroll section below |
| I7 | drag-edge scroll by one rule, per second not per frame | `scroll.edge_scroll` | see the scroll section below |
| I8 | `notice`: always one row, ellipsis, explanation behind a `(?)` | `extras.notice` | the composer's state line shifting the box under it was the complaint; pptmstr already had the component, the composer did not use it |
| I9 | ems everywhere | all constants, `fonts.em` | one scale knob; the docstring of pptmstr's own `dialog_style` argues the same. `em()` is `round(n * font_px)` with Python's `round` (banker's at .5), reproducing pptmstr's `_px` exactly, not independently chosen |

## Package skeleton (task `skeleton`)

The skeleton's decisions are the entries above this line (offline venv by `.pth`, tools run as `python -m`, pins, tooling like imscribe's, a minimal Makefile, `make shot`, a backend-free harness). Two of them were later overturned by evidence, so they are corrected here rather than edited:

- **`make shot` and the display.** The skeleton wrote that `xvfb-run` hangs and that the demo task should decide the route. It was decided in `demo-app`: see the Demo section. `make shot` no longer calls `xvfb-run`.
- **numpy.** Dev extras list numpy (imscribe's convention) but it is not installed in this venv and nothing could be installed offline; nothing in the library or the demo needs it.

## Palette and theme (task `theme`)

- **A palette is data.** `palette.Palette` is a frozen, slotted, hashable dataclass of RGBA float tuples (not `ImVec4`, which is mutable and needs imgui); `to_imvec4` / `to_u32` convert. Hashable so the derived inks (`link_inks`, `scrollbar_alphas`) are memoised on the palette itself and a theme switch clears nothing.
- **No module-level current palette.** There is no `P`, no `set_theme`, no `set_palette` (tests assert none exists). The palette in force is a `ContextVar` (`theme.current_palette`, `theme.use_palette`); every component also takes `palette=`, which wins. Reason: the brief's must-not-break; pptmstr and orbital both had to build a proxy object so a switch reaches modules that already imported `P`. The context is per thread and per asyncio task (tested).
- **Theme names.** `pptmstr` (the default; pptmstr's `DARK` values exactly), `pptmstr_light`, `pptmstr_high_contrast` (the three pptmstr marks `REQUIRED_THEMES`), `cyberpunk` and `plain` (orbital's names). pptmstr's other six (ghost, xterm, cde, win311, kitty, turbo) are not ported: discretionary in pptmstr. The task said `pptmstr`; DEFAULTS recommended dark/light/high_contrast; this reconciles them.
- **`get_theme(name)` raises `KeyError`** for an unknown name, unlike pptmstr's `set_theme`, which falls back to dark because it is reachable from a hand-edited settings file. A library should not hide a typo; the app reading the file can catch it.
- **Roles.** 20 pptmstr roles + `syntax_keyword/string/number/function` + `button_tint` (a float) + `outlined` + `extras`. `outlined` replaces pptmstr's `name == "high_contrast"` check with data. The `syntax_*` roles hold the values of the state roles pptmstr borrows for code; **imfeel ships no lexer, so nothing reads them** (the demo shows them as swatches). They are reserved, not used: a candidate to drop.
- **orbital's palettes.** The eleven roles orbital has are exact. The rest orbital has no word for are the DEFAULTS 3.5 **proposal** (well = panel, dock_well = panel_alt, selection = mix(panel, focus, 0.28), hint = dialog_hint = text_dim, text_strong = text, danger = warn, ok = accent, diffs and syntax from its three accents, button_tint 0.10), not values from orbital's source. orbital's map colours are `extras`; its `effects` switch is app logic and is not carried. orbital's own metrics (frame padding 7 x 4, scrollbar 12, rounding 2) are **not** applied: `apply_style` takes only a palette and a scale.
- **Scrollbar surfaces** are `bg, panel, panel_alt, dock_well, well`: pptmstr's `terminal_bg` (its tool block) is dropped, so dark's alphas are 0.09 / 0.55 where pptmstr's are 0.11 / 0.57 (ghost differs too; the other themes are identical). Link inks, button tints and well mixes match pptmstr's own computed values for all three pptmstr themes (tested against values obtained by importing pptmstr's `theme.py` read-only).
- **`apply_style(palette, *, scale=1.0, style=None)`.** Metrics are ems at `BASE_FONT_PX` = 16 times `scale`, whole pixels half-up; at scale 1 they are pptmstr's pixels exactly (tested). `scale` is not the DPI factor (hello_imgui applies that to fonts). Borders are pixels (a hairline stays one). It sets 49 colours and the metrics and **never writes `io.config_flags`** (tested: untouched, and a host that turned keyboard navigation on is not turned off). `style=` targets another `ImGuiStyle`.
- **Fonts.** `load_ui_fonts` (hello_imgui: Inconsolata Medium 16 px with FontAwesome 6 first, so it is `Fonts[0]`; then bold without icons) then `load_typeset_fonts` (register the vendored bold monospace as `Face.CODE_BOLD`, then `imscribe.load_fonts()`) behind a body face that loaded. It never raises and returns a frozen `Fonts` value the caller holds: no module-level font registry (pptmstr's `_FACES` is not copied). pptmstr's `gate._reader` (six edits to imscribe's **private** `markdown_rules._parser`) is not copied: see `docs/FOR-COORDINATOR.md`.
- **Vendored bold.** `src/imfeel/assets/fonts/Inconsolata-Bold.ttf` + `OFL.txt` (hash identical to pptmstr's). imscribe backs bold code with a proportional bold unless a monospace one is registered, and bold code then loses its columns; the imgui-bundle wheel has Medium but no bold. OFL permits it and requires the licence file, which is beside it. Not verified: that the built wheel includes the assets.
- **imscribe rendering is data** (`fonts.RenderingConfig`, `HEADINGS`, `LEADING`, gaps, alphas; `LEFT` + `FRENCH`, overriding imscribe's `JUSTIFY` + `EXTRA_SPACE_ONLY`) plus `imscribe_theme` (a port of pptmstr's document theme only; its diff and literal themes are not ported) and `imscribe_palette`. Tested headless against DEFAULTS 6.2 and 6.3.

## Components (tasks `widgets`, `extras`)

- **Colours are pushed per call from `palette=` or the context**, not left to the style. Under `apply_style` of the same palette it is visually identical, and with `use_palette` or an explicit palette it is correct. Metrics stay the style's.
- **A button's label ink follows the palette** (found by the demo, fixed in commit `399831f`): `button` and `small_button` first pushed only the three button fills, so an explicit light `palette=` on a dark style drew the style's pale text on a pale fill. They now also push `Col_.text`. **Limit, stated in the demo:** an explicit `palette=` recolours that widget's own fills and inks, not ImGui's window chrome (popup and frame fills come from `apply_style`).
- **`safe_button` is pptmstr's `_clicked` exactly**: `button()` and a left-mouse release on the same frame. Tested with keyboard navigation ON and the button focused (Tab onto it): a plain `imgui.button` is pressed by Space and by Enter in that setup (the control), `safe_button` is not; dropping the release check makes the test fail. **Known edge, kept on purpose (the brief's semantics): a Space press on the same frame as an unrelated mouse release passes.** `ItemFlags_.no_nav` was not added because it would also stop keyboard users focusing the button at all, a behaviour change the brief did not ask for.
- **Widths in ems** through `fonts.em` against the live font size (tested at a 20 px font). `small_button`'s *text* size is a base size (0.875 x `UI_FONT_PX`, pushed with `push_font(None, ...)`), which hello_imgui's DPI factor multiplies; its padding and rounding use the live font. Using the already-scaled size for the text would double-scale under DPI. **Not verified under a real DPI factor.**
- **`small_button` baseline.** A straight port; with `small_button_line()` starting the line, a 14 px label and 16 px text share a baseline within 0.5 px, as does the text after it. In `_on_the_line` the `frame_padding.y` read is the **pushed** 4, not the dock's 6 (the earlier DEFAULTS sentence was wrong; corrected).
- **`help_mark`, `dialog_style` and the dialog helpers** are in `widgets` because `help_mark` cannot work without them and DEFAULTS adopts them. Escape closes with `is_key_pressed(Escape, False)`; it does not yet call `escape_closes()` (a possible follow-up). `printable` (NUL to `<NUL>`, a lone surrogate to `<U+D800>`) is public because the binding raises `TypeError` on a lone surrogate.
- **`extras`** (builder-3, from its result): LOUD fill alpha 2/12, not 0.18 (pptmstr's `faded` quantises to twelfths, so 2/12 is what it has always drawn); `notice` QUIET draws `text_dim` so it follows `palette=`; `notice` takes a string (+ tone, help) or a `Notice` value (a `Notice` with a non-default tone or help raises `ValueError`); `flat_line` uses `printable`; `over_window` is pptmstr's `log_hovered` renamed to say what it does; `multiline_input` defaults to `CTRL_ENTER_SUBMITS | allow_tab_input | word_wrap`, 5 em high, a caption line, width the room left (a bare 0 would be ImGui's 65%, found by a failing test); `allow_tab` is a switch because the tab default is unverified against the operator's intent; `Revert`'s Escape check has no key repeat (I5); `hint_colour(*, dialog=False)`.

## scroll_area and shortcuts (task `scroll`)

- **Keys are routed, not enabled.** `Up/Down` one text line (22 px at 16), `PageUp/PageDown` the inner height less one line (128 px in a 150 px area), `Home/End`; `imgui.shortcut` with `route_global | route_over_focused` when hovered and `route_focused` when focused; **hovered wins over focused**, as the wheel does. A text field being typed in keeps its keys. `io.config_flags` navigation bits are asserted off throughout.
- **Registration at the end of the area**, so a deeper `scroll_area` under the pointer registers first (first claim wins); hover is `wheels_here()` (an inner child that scrolls itself keeps its own keys), not plain `is_window_hovered`. Routing has one frame of latency (a route claimed on frame N answers from N+1), so tests rest the pointer or focus a few frames before pressing.
- **`follow_tail`** ports pptmstr's rule: disengage on an **upward wheel** (not on scroll position, because `set_scroll_here_y` re-pins every frame), also on Up/PageUp/Home and on a drag carried upward; resume at the foot (1 px) or on End. State is in ImGui's per-window storage under the area's ID; nothing is module-level. Turning the parameter off and on engages it afresh.
- **Drag-edge scroll.** A press must begin inside the area's inner rectangle (not on the scrollbar, not while a text field is typed in); while held, a pointer above or below scrolls at `120 + 10 x distance` px/s, at most 1500, times `min(delta_time, 0.1)`. Vertical only. The press check asks past an active item (`HoveredFlags_.allow_when_blocked_by_active_item`): found by running a real imscribe view, whose `invisible_button` takes the press and makes the window read as not hovered.
- **How it works with imscribe's `fix/drag-edge-autoscroll`.** The rule is copied from the branch's `imscribe/ui/autoscroll.py` on purpose (same distance if both ask). At the end of the block `scroll_area` reads `window.ScrollTarget`: if a scroll is already pending this frame (set by an imscribe view, or by Dear ImGui's own box-select) it leaves it alone, so nothing scrolls twice and a child with a different rule wins (tested with a 3 px/frame child). `drag_scroll=False` is the opt-out. Run with a real `TypesetView` inside `scroll_area`, headless, four ways: installed imscribe 0.2.0 + area (22 px/frame, `scrolled_by == "edge"`); installed, area off (0: the original bug); the branch's working tree + area (22 px/frame, area deferred); branch, area off (22 px/frame). A committed test works against whichever imscribe is installed. **The branch was uncommitted work in another session; only its working tree was run.** The constants are that session's "by feel, not measured".
- **`shortcuts`.** `Scope` FOCUSED / HOVERED / WINDOW / GLOBAL; `copy_shortcut` is Ctrl+C. A `Key` enum value cannot be OR-ed in these bindings (`Key.mod_ctrl | Key.c` raises), so chords are built from `.value` ints. For tests: `add_key_event(Key.left_ctrl)` alone does not set `io.key_ctrl` in this ImGui; a real backend also sends `Key.mod_ctrl`, so tests send both.
- **`size` is `begin_child`'s, in pixels** (0 fills, negative leaves room): a layout extent, not a style value, so I9 applies to styles only.

## list_view (task `list`)

- **Named `list_view`, not `list`, and not re-exported as `imfeel.list`**: it would shadow the builtin for `from imfeel import *` users.
- **`Selection` is a Python-set adapter** over Dear ImGui's requests (set-all, set-range), with `anchor` and `cursor`, not `imgui.SelectionBasicStorage`, which cannot be iterated from Python. Rows are indices; map them to your own ids if rows move. `retain_below(count)` runs when the list's count changes (last count in per-window storage).
- **The mouse is Dear ImGui's native multi-select** (`box_select1d | clear_on_escape`, optionally `single_select`): click, Ctrl+click, Shift+click, box-select, Ctrl+A, Escape, all driven headless with simulated input. **Keyboard row movement is imfeel's own** (about 25 lines): Dear ImGui's native key handling needs keyboard navigation, which stays off by design.
- **Anchor and cursor follow the ranges the user makes** (`_moved_by_range`). Found by test: `ms_io.range_src_item` is -1 in the `end_multi_select` answer after a click, so relying on it lost the anchor and Shift+Down did not extend.
- **`box_select_no_scroll` is on by default**, so a box-select carried past the edge scrolls by imfeel's one rule instead of Dear ImGui's, which measured about 36 px/frame at 60 px out against 12 for ours. **This is a taste call for the operator** (consistency with a document's drag-selection, DEFAULTS I7, over native feel); `native_edge_scroll=True` gives the native speed back (tested).
- **`clipper.include_item_by_index(range_src_item)` is called as the docs require, but in this build Dear ImGui's clipper already keeps the anchor** (removing my call changed no test), so the call is belt-and-braces; the test guards the behaviour.
- Selectable flags are only `allow_overlap` (this ImGui has no `span_all_width`; width 0 already takes the rest of the line). Each row ends with `set_cursor_pos` and a 0 x 0 dummy so Dear ImGui's check on `SetCursorPos`-extended bounds holds on the last row.

## Demo (task `demo-app`)

- **The demo declares what it shows and a test proves it was drawn.** Each `Page` declares `module.name` strings; `tests/test_demo.py` runs every page headless (real imscribe fonts loaded) and checks every declaration was drawn, that every name the library exports (from each module's `__all__`, 147 names after 20 allowlisted ones) is declared by some page or is in an explicit `NOT_A_DEFAULT` allowlist with a reason, and that the allowlist is not stale. Constants are read off the modules and printed with their px at the font in force, never typed in the demo.
- **States Dear ImGui cannot force** (hover, held) are shown live and as labelled **specimens** drawn with `button_colours` / `link_inks`. "Focused" is described honestly: keyboard navigation is off, so nothing has keyboard focus; a "Demo only" checkbox turns it on so a user can see a plain button pressed by Space while `safe_button` is not.
- **Ten dockable windows** (left: Buttons, Links, Sections and dialogs, Notices and fields; centre: Scroll area, List, Shortcuts; right: Palette, Theme, imscribe rendering). `--window KEY` shows one full-size; every window was photographed that way. Long lines are wrapped text rather than tables, so the docks stay readable when narrow.
- **No `scale` slider.** `apply_style(scale=)` multiplies the metrics but not the fonts, so a slider would show an inconsistent look; `scale` is not a default.
- **Screenshot without numpy or a reachable display.** `DISPLAY=:1` was set but unreachable, `xvfb-run` hangs, numpy is absent. `scripts/with_display.sh` runs the command on the real display if `xdpyinfo` answers, else on an Xvfb inside `unshare -rm` over TCP (imscribe's recipe; llvmpipe; its tmpfs `/tmp` shadows the caller's, so output must be under the repository). The grab is `glReadPixels` from the back buffer in `before_swap` (the one moment its contents are specified) through PyOpenGL, which is already in the venv, and a zlib PNG writer, as pptmstr's own screenshot does. About 4 s a shot. It ran here; no `request_command` was needed.
- **`ini_disable`**: the demo writes nothing to the user's config.

## Open decisions for the operator

Stated once so they are not buried; none blocks landing the branch.

1. **Native box-select edge scroll vs imfeel's rule** (list section): one rule chosen; reversible with a flag.
2. **`allow_tab_input` default** in `multiline_input`: the composer sets it, the other callers omit it without argument; adopted as a switch, unverified.
3. **`syntax_*` roles** exist but nothing reads them (no lexer): keep or drop.
4. **Dark scrollbar alphas differ from pptmstr's** (0.09 / 0.55 vs 0.11 / 0.57) because `terminal_bg` is not an imfeel role; keep a `terminal_bg` role for parity, or accept.
5. **orbital's fill-in roles** are a proposal, not orbital's values; orbital's density (7 x 4 padding, 12 px scrollbar) is not applied, so an orbital adoption needs a metrics choice.
6. **Row height 1.75 em** and the selected-row look are a proposal, now implemented.
7. **Whether the vendored bold font stays vendored** (OFL; licence beside it), versus accepting a proportional bold in code.

## What was not verified, in one place

Nothing in this tree has been drawn on a real display: every screenshot is Xvfb under llvmpipe, and interaction was exercised through the library tests' simulated input, not by driving the demo window with a pointer. Not verified: HiDPI and the DPI factor's effect on `small_button`'s text; the built wheel including the vendored assets; behaviour with the host's keyboard navigation ON (Dear ImGui's own row and scroll keys would double with imfeel's); `TypesetStreamView` with `follow_tail`; the imscribe branch as finally committed; ImGui multi-select inside a table; the `allow_tab_input` default; `help_mark`'s close button click (the Escape path was tested).
