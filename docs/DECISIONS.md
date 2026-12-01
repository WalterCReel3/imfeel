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

---

## Review round (tasks `fix-review1`, `fix-review2`, `fix-review3`, and later findings on `demo-app`, `extras`)

*Appended by task `docs-round2` from the board results and from reading the code at commit `99c1b6a`. Commits: `b99964d` (fix-review1), `c22bd50` (fix-review2), `99c1b6a` (fix-review3). Each fix was written test-first by its builder, who reports that the test failed before and passed after, except where noted. Nothing here was run again by the author of this entry. Entries below overturn the earlier ones named in them: **the "Components" entry that says `help_mark` does not call `escape_closes()`, the "list_view" entry that calls the `include_item_by_index` call belt-and-braces, and the "Follow-ups" line in `docs/FOR-COORDINATOR.md` are superseded.***

### help_mark closes through `escape_closes()` (`b99964d`)

Reviewer finding, confirmed by a failing test. `help_mark` read Escape itself and never took the key, so in a modal dialog that calls `escape_closes()` after the help mark, one Escape closed the help and the dialog together. It now closes its popup through `escape_closes()` (imported from `.shortcuts`, which does not import `widgets`, so no cycle); the Close button still closes directly. Reason: I5, one Escape closes one layer. Test: a modal with a help mark, `escape_closes()` called after it; one Escape closes the help only, a second closes the dialog. **Caveat from the builder:** the final assertion checks that the popup stack is empty, not that the dialog's own `escape_closes` fired, because in the headless harness Dear ImGui's native nav-cancel handling appears to close a popup on Escape before app code sees the key (observed by printing per-frame key state, not investigated further). So "one layer" rests partly on that native behaviour as well as on the key lock. *Verified headless only.*

### Single-select lists ignore Shift (`b99964d`)

`list_view(single=True)` passed Shift through to the keyed move, so Shift+Down/Up/Home/End grew a range in a list that is meant to hold one row. The keyed move now passes `extend and not single`. Reason: the must-not-break of the task, a single-select list never holds more than one row. Test: Shift held with Down, Up, End and Home leaves exactly one row selected.

### Keys write Dear ImGui's range source through an internal struct (`c22bd50`)

Reviewer finding, confirmed. Click row 1, Down three times (row 4), Shift+click row 6 selected 1..6 where 4..6 is expected: Dear ImGui's range source (`MultiSelectState.range_src_item`) follows only the mouse. After `begin_multi_select`, when the keys moved the selection this frame, `list_view` writes `selection.anchor` into `imgui.get_current_context().current_multi_select.storage.range_src_item` and uses that anchor for `clipper.include_item_by_index`. This **supersedes** the earlier note that the include call is belt-and-braces: the anchor is now the keys' anchor, which the clipper would not otherwise know about. **Upgrade risk:** `get_current_context().current_multi_select.storage` is an internal Dear ImGui structure reached through the binding, not a public API. The pin `imgui-bundle==1.92.900` is what makes this safe to ship; a version bump must re-run `test_a_shift_click_after_arrow_keys_ranges_from_where_the_keys_left_the_row`. The task named other routes (the storage / `set_next_item_selection_user_data` route, or reconciling in `_moved_by_range`); the builder's result does not say why they were not taken. **Not tested** (builder): Ctrl+click or box-select after keys, and a clipped anchor far from the viewport after arrow keys.

### An emptied list drops its selection (`c22bd50`)

`list_view` returned early when `count <= 0`, before pruning, so a selection survived the list becoming empty and `changed` stayed False. It now prunes, reports the change, and clears anchor and cursor before that early return. **Side effect, chosen:** a `Selection` set while the list is empty is dropped too, because rows at or past `count` are forgotten (the same rule as when a list shrinks). The builder tried a test for the opposite and removed it.

### `follow_tail` leaves the tail at the scrollbar (`c22bd50`)

Reviewer finding, confirmed: dragging the thumb or clicking the track did not end following, and the area pinned the foot over it on release. **Choice: fix, because it was cheap.** In `scroll._service`, with `follow_tail` on, if the area's vertical scrollbar is Dear ImGui's active item (`get_active_id() == get_window_scrollbar_id(window, Axis.y)`) and the scroll is more than `FOOT_TOLERANCE_PX` off the foot, following ends; while the bar is held the area does not call `set_scroll_here_y`. pptmstr's `follow_tail` has the same defect (a faithful port had reproduced it); the standalone `follow_tail()` function is **unchanged** and still has it. **Limitation, stated by the builder and not fixed: dragging the thumb back to the foot resumes following only if the content is not growing that frame; while a log is growing the user must press End** (or wheel to the foot). Not tested: wheel and bar held together, a horizontal bar, a `follow_tail` area inside a `list_view`. The module docstring of `scroll.py` states the scrollbar rule; **it does not state the re-follow limitation**, so this entry is its only record.

### Nested `scroll_area`: an area with nothing to scroll does not take keys (`c22bd50`)

Reviewer finding, confirmed: a short area nested in a long one took Up/Down/PageDown while hovered and did nothing with them (first claim wins the route), so neither scrolled. `_service` now passes `hovered = wheels_here() and scroll_max_y > 0` to the key routes, so an area with no scroll range does not claim keys by hover and the area around it gets them. A lone short area still does nothing, as before. **Not tested:** the short area keyboard-**focused** rather than hovered (whether the long area then yields is not known).

### Links in the demo are inked because the view has a handler (`99c1b6a`)

The demo's long document said a link is inked by the palette, but `Demo.draw_document` built its `TypesetView` without a link handler and links drew plain. Read in imscribe's source by the builder: `TypesetView._link_color` is 0 (plain) unless `on_link` is set (or `style_links`). The demo now passes an `on_link` that records the target in `AppState.followed` and opens nothing; the scroll and rendering pages print "link followed". Screenshot confirmed by the builder. `docs/DEFAULTS.md` 6.7 carries an "As built" note: **a link is inked only because the view is given a handler, and imscribe does not link a bare URL** (pptmstr patches a private parser for that; imfeel does not). `math` and `mermaid` fences are set as code, since imfeel gives imscribe no formula reader or figure renderer; the demo's sample says so.

### Demo coverage now requires a label on screen (`99c1b6a`)

The previous test only compared declarations against what the same `shows()` calls had recorded, so a name could be declared and never printed. Now the `Col_` mapping (every slot `style_colours` gives, swatch and hex), the 26-row imscribe palette map (read off the real imscribe `Palette` built by `fonts.imscribe_palette`), `SIZE_STEPS` and `TEXT_SCALES` are printed, and `RENDERING_SAMPLE` has fenced code with and without a language, a bare URL, a `math` fence and a `mermaid` fence. `relative_luminance`, `mix`, `opaque8` and `shortcuts.KeyChord` are **not defaults** and moved to `NOT_A_DEFAULT` with reasons rather than being shown. `test_a_page_draws_everything_it_declares` additionally requires every declared name to appear (member name, case and underscore insensitive) in the text that page emitted through the labelled helpers. **Known weakness (the builder's):** a name matched by text is not proof of pixels; the modal's `begin_dialog_body`, `dialog_body_room` and `escape_closes` are recorded though the modal draws only when opened, and the labelled and computed live lines cover the names, not the modal's pixels.

### `scripts/with_display.sh` no longer makes a temp dir (`99c1b6a`)

The script made `HOME_DIR=$(mktemp -d ...)` with an EXIT trap and then `exec`ed `unshare`; `exec` replaces the shell, so the trap never ran, the directory was never used, and an empty directory was left in the host's `/tmp` on each run. The lines are removed (a grep found nothing else using `HOME_DIR`); a test asserts the script has no `mktemp`/`HOME_DIR`. The working-tree edit was made by `fix-review3`'s builder, not by `fix-review1`'s, which saw it uncommitted and left it alone.

### Button label ink follows the palette (`399831f`, recorded in "Components" above)

Restated here because it edited a finished task's file: `button` and `small_button` push `Col_.text = palette.text` with the three fills (four pushes, same helper), found by the demo's Theme page; test `test_a_button_label_is_in_the_palettes_text_ink`. Reported to the lead as a concern when made.

### Departures in `extras` (`e034cfb`), restated for the record

- **LOUD fill alpha is 2/12, not 0.18.** pptmstr's `faded()` quantises to twelfths, so 2/12 is what it has always drawn (DEFAULTS 3.4 and 5.6); the bar is 0.1875 em (3 px at 16, I9). (`extras` task result; the 0.18 it replaces is the figure the task text carried.)
- **`Revert`'s Escape check does not repeat** (`is_key_pressed(escape, repeat=False)`, I5); pptmstr used the default repeat. It matters only on the deactivation frame.
- **`multiline_input` width is the room left** (`content_region_avail.x`), not 0: a bare 0 gave ImGui's 65% item width (found by a failing test), whereas pptmstr's composer fills to the right edge.
- Not drawn in any real window: the LOUD band and bar, `ellipsis` against the real Inconsolata face (tests use ImGui's default font), DPI behaviour, a `begin_context_menu` over a scrolling child that has its own popup, and a click on a `help_mark` inside a `notice` (only its layout is tested).

### Still open, restated (see "Open decisions for the operator" above and in `docs/FOR-COORDINATOR.md`)

`allow_tab_input` default (`multiline_input` takes it as a switch, default tab allowed; unverified against what the operator wants) and `list_view`'s `native_edge_scroll=False` (a taste call). Both were open before this round and remain open. Added by this round: **8. `scroll_area(follow_tail=True)` cannot re-follow by dragging the thumb to the foot while content is growing**; accept (the user presses End), or ask for a fix; and **9. The range-source write uses an internal Dear ImGui structure**; accept under the exact pin, or drop Shift+click-after-keys parity.
