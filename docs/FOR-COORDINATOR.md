# For the coordinator

What imfeel needs from, and offers to, the other repositories. **Nothing here was changed in imscribe, imtypeset, pptmstr or orbital**; each is a request or a finding. Statements are from code that was read or run in this tree; the basis is given where it is not. See `docs/DECISIONS.md` for imfeel's own decisions and `docs/DEFAULTS.md` for the inventory the library implements.

Branches: `feat/foundation-and-demo` (round one, pushed to GitHub) and `feat/scroll-window-and-full-demo` (round two, from `ef21180`; commits `77b1e13`, `2364e87`, `50c3278` scroll_window and display checks, `8207649` demo panes, `514c782` formulas, `fbfecd0` value controls, `e96fd3a` combo, `c94013f` exports, `df3ccfc` imscribe pages, `4cc0858` value and combo pages; not pushed). Round one's commits: `b5cee4f` skeleton, `fb73631` defaults, `1e0f28f` theme, `09f3df7` widgets, `e034cfb` extras, `82754b4` scroll, `094e7cd` list, `399831f` demo, `007c42f` docs, `b99964d`, `c22bd50` and `99c1b6a` review fixes. Round two's changes are summarised below and recorded in `docs/DECISIONS.md` ("Round two") and `docs/DEFAULTS.md` section 11.

## imscribe

1. **Drag-edge scroll (`fix/drag-edge-autoscroll`).** `scroll_area` already works with it and without it (run four ways with a real `TypesetView`, DECISIONS "scroll_area and shortcuts"). Mechanism: `scroll_area` yields to a scroll already pending on its window (`window.ScrollTarget`), which is what the branch's view creates with `set_scroll_y`. Requests that would make the pair cleaner, none required:
   - make `edge_scroll` and its constants (`BASE_SPEED` 120, `GAIN` 10, `MAX_SPEED` 1500, `MAX_FRAME_S` 0.1) public (`imscribe.__all__` or a documented `imscribe.ui.autoscroll`), so imfeel imports them instead of keeping an identical copy in `imfeel/scroll.py`; if they change, imfeel must change too;
   - expose read-only `view.dragging` / `view.autoscrolled` so a host can tell a drag is the view's;
   - the branch scrolls both axes in a window that scrolls sideways; `scroll_area` scrolls only vertically, so a horizontal drag-edge is the view's alone;
   - a view must be drawn **directly in the `scroll_area` child**, not in a nested child: the branch scrolls the window it is drawn in and uses that window's inner rectangle as the edge.
   *Basis: read and run; the branch was uncommitted work in `~/.pptmstr/worktrees/imscribe/fix-drag-edge-autoscroll` and only its working tree was run.*
2. **Two follow-tail mechanisms.** `TypesetStreamView` has its own `follow_tail()`; `scroll_area(follow_tail=True)` is separate. They are independent; if both are used on one window they will contend. *Basis: read (`imscribe/ui/typeset_stream_view.py`); not run together.*
3. **Reader rules.** pptmstr's `ui/typeset/gate.py:_reader` patches imscribe's **private** `markdown_rules._parser` (six edits: raw HTML, entities and images shown as written, bare addresses as links, destinations written after link text, stars of a glob, backslash escapes). pptmstr's own documents call the supported hook "request P7 of `HANDOFF-advtext.md`, accepted and not built". imfeel did **not** copy it; an app that adopts `imfeel.fonts.imscribe_theme` still needs a supported way to configure the reader. *Basis: read in pptmstr.*
4. **Fonts.** imfeel loads faces with `imscribe.register_font` + `imscribe.load_fonts()` as pptmstr does, not `imscribe.ui.fonts.load_faces`. `imscribe.ready()` is per ImGui context and `typesetter.unload()` should precede destroying one (imfeel's tests do this). `Face.CODE_BOLD` has no file of its own in the bundle: imfeel vendors Inconsolata Bold (OFL) to keep bold code monospace; if imscribe shipped a monospace bold, the vendored copy could go.

5. **Round two findings (run in this tree, imscribe 0.2.0).** None needs a change to ship imfeel; each is a request or a finding.
   - `formula_spans(block)` answered an empty tuple for every block of a view with formulas drawn, so a host cannot list which formulas the builder refused. A public way to read the refusals (`MathRefused` reason and position per formula) would let a host say why a formula is code.
   - The builder refuses `\begin{pmatrix}`, `\begin{aligned}` and unknown macros; they draw as source at display scale. Matrices and aligned equations are common in pptmstr's formulas; support, or a documented list of what the builder knows, would help.
   - `parse_markdown(math=True)` reads only `$...$` and `$$...$$`; a ```` ```math ```` fence stays a code block, so every host (pptmstr's `gate._formula`, imfeel's `fonts.math_fences_as_display`) maps it itself. A `ReaderOptions` switch for math fences would remove two copies.
   - Task-list markers draw as text, `~~strike~~` is not read, a bare address is not linked (pptmstr patches the private parser for the last).
   - `TypesetView.selected_text` and `TypesetDiffView.selected_text` are methods; `TypesetDiffFences` takes no theme or palette (the hosting view's are used).
   - `TypesetStreamView` has its own `follow` and `follow_tail()`; imfeel's stream demo passes `follow=False` and lets `scroll_area(follow_tail=True)` own the tail. Whether the two should compose is imscribe's call.
   *Basis: run and read in this tree; the formula findings are visible in the demo's `imscribe markdown` and `imscribe find` windows (a screenshot of the latter was viewed).*

## imtypeset

Nothing is needed. imfeel reaches it only through imscribe. *Basis: no imtypeset import in `src/imfeel`.*

## pptmstr

Adoption is opt-in and can be done one component at a time; raw `imgui` stays usable. imfeel's values are pptmstr's (DEFAULTS cites `file:function` for each).

| pptmstr today | imfeel | notes |
|---|---|---|
| `theme.P` / `set_theme` / `apply_style()` | `Palette`, `use_palette`, `apply_style(palette)` | imfeel's `Palette` has no agent-state, pressure or terminal roles. pptmstr can carry them as `Palette.extras` (`("state_thinking", rgba), ...`) on `PPTMSTR.with_(extras=...)`, or keep its own table beside imfeel's |
| `widgets.small_button`, `small_button_width`, `small_button_line` | same names in `imfeel.widgets` | sizes are ems of the font; at 16 px they equal pptmstr's pixels |
| `command_view._clicked` | `widgets.safe_button` | same semantics, including the Space-with-unrelated-release edge |
| `widgets.link`, `section`, `help_mark`, `dialog_style`, `dialog_*`, `notice`, `ellipsis`, `path_tail`, `begin_context_menu`, `multiline_input`, `follow_tail`, `wheels_here` | same names (`widgets`, `extras`, `scroll`) | `palette=` is a keyword added to each |
| ~26 `is_key_pressed(Key.escape ...)` sites in 16 files | `shortcuts.escape_closes()` | no repeat, topmost popup only, not while typing |
| `rail.py` / `inbox.py` draw-list rows, `selectable` lists | `listview.list_view` | native multi-select; the rail card's own outline/fill look is not reproduced |
| each pane's `begin_child` | `scroll.scroll_area` | the transcript's `window_padding = (margin, 0)` and `always_use_window_padding` is now `scroll_area(padding=(margin_ems, 0))` (**in ems**; pptmstr's `margin_px(text_px)` converts); closed in round two |
| a docked or plain window with no key scrolling (the transcript, board, digest, detail panes are `begin_child`s of one) | `scroll.scroll_window()` at the end of the window's body, plus `SCROLL_WINDOW_FLAGS` at `begin` | Up/Down/PageUp/PageDown/Home/End, drag-edge, optional follow-tail, never navigation; a nested `scroll_area` or imscribe view keeps its keys while it can scroll. A function, not a context manager. See below |
| `imgui.slider_*` / `drag_*` / `combo` | `values.slider_float`, `slider_int`, `drag_float`, `drag_int`, `vslider_*`, `combo` | arrow keys step a hovered or last-clicked control with navigation off; Shift coarse, Ctrl fine; `combo` returns `changed` only for a different item |
| `ui/typeset/gate.py` formula handling | `fonts.read_markdown`, `FORMULA_*`, `formula_scale` | imfeel adopts pptmstr's scale and line limit and reads `$...$` inline too (pptmstr leaves it text); pptmstr's private-parser patches are not copied |
| selected row / combo item fill (`Col_.header`) | `palette.header_colours` | pptmstr dark, high contrast and cyberpunk unchanged; light's selected fill goes `D3E2F7` to `C1D8EF` (toward `accent`, the operator's choice `dq-e965b5a8f8d3`), plain's `5C4D3A` to `695C4A` (see DEFAULTS 11.5) |

**What pptmstr needs to adopt `scroll_window` and the value controls** (each a read of this tree, not a change to pptmstr):

- `scroll_window()`: call it last in the body of every pane that scrolls (`imgui.begin(...)` or the dock's `gui_function`), and pass `SCROLL_WINDOW_FLAGS` with the window flags. Panes that are a `begin_child` already (`board_pane`, `digest_pane`, `detail`, `transcript_pane`) should become `scroll_area` and get the same keys; the transcript uses `padding=`. pptmstr's own `follow_tail` and `wheels_here` have the same names in `imfeel.scroll`. It never turns keyboard navigation on, which pptmstr keeps off on purpose.
- Keys must not be read a second time by the pane (`is_key_pressed(page_down)` and the like) or they scroll twice; a pane with its own list or rail keeps those keys by being a nested `scroll_area` or `list_view`, or by handing the keys over (`keys=False`).
- Value controls: replace `imgui.slider_*`, `drag_*` and `combo` with the `imfeel.values` wrappers where arrow keys should work (the settings dialog's sliders and combos). `values.combo` changes the popup (outlined) and the selected item (a 3 px bar), and `changed` means a different item, which is the settings dialog's convention already.
- A vertical slider or combo inside a `scroll_area` or `scroll_window` takes Up/Down and the area does not also scroll.

Differences pptmstr would see on adoption, all stated in DECISIONS: dark's scrollbar alphas 0.09 / 0.55 instead of 0.11 / 0.57 (imfeel has no `terminal_bg`); form buttons' 110 / 90 px become 6.875 / 5.625 em; `small_button` text is a base size (DPI behaviour unverified); `button` and `small_button` now take their label ink from the palette; Escape no longer repeats. Out of scope and staying in pptmstr: agent states, the approval gate, activity rain, the tool block, `author` bars, tabs, `Hold` and review keys.

## orbital

- The initiative file (written earlier on 2026-11-30) says orbital is **not a git repository** and that a lead cannot be requested for it until the operator initialises it. **That has changed:** `~/Source/orbital/.git` now exists (one commit, `ed8b760 Import orbital`, created 18:06 the same day), so the blocker the file names looks lifted. *Basis: read-only `git log` and `ls`; the file's statement is relayed.*
- Its palettes ship as imfeel themes `cyberpunk` and `plain` (eleven roles exact; the rest are a documented proposal; its map colours are `extras`; its `effects` flag is not carried). Adopting them means replacing `orbital.theme.P` with `use_palette`.
- **Gap in imfeel, not orbital:** `apply_style` applies pptmstr's metrics (frame padding 9 x 6, scrollbar 16, frame rounding 5). orbital's are 7 x 4, 12, 2 and 1 px frame borders, so an orbital adoption needs a metrics parameter that does not exist yet (`StyleMetrics` is a frozen value; `apply_style` takes only a palette and a scale).
- orbital pins imgui_bundle 1.92.801 (relayed from the initiative file); imfeel pins `==1.92.900`, as pptmstr and imscribe do. A process holds one imgui_bundle, so orbital would have to move.
- Round two: `scroll_window()` and the value controls adopt the same way as for pptmstr (`SCROLL_WINDOW_FLAGS` at `begin`, the call last in the body; `values.*` for sliders and combos). If orbital's dock panes are plain windows (not checked in this round) they have the same missing keys the demo's panes had. `palette._orbital`'s `dock_well` changed in round two (stepped toward `text` for a visible field: cyberpunk `0F1720` to `151E27`); orbital's own value is unknown to imfeel and was a round-one proposal. *Basis: read; orbital was not run.*
- Pieces the initiative file calls worth sharing and imfeel does **not** have: the clipped sortable table, the log console, the key/value row.

## Follow-ups inside imfeel (not for another repository)

Listed so they are not mistaken for done: `scroll_window` cannot apply window padding (a window reads it in `begin`; hello_imgui has no per-window field) and neither it nor `scroll_area` has a horizontal drag-edge; the wheel opt-in on a value control (`wheel=True`) also scrolls the enclosing window; there is no checkbox wrapper (nothing to step); `Selection` is index-based (no stable ids across insert and delete); `list_view` has no row activation (double-click or Enter); `scale` in `apply_style` multiplies metrics but not fonts; the standalone `follow_tail()` function still lets the scrollbar fight it (only `scroll_area(follow_tail=True)` was fixed). Not driven with a real pointer, keyboard or display in round two: see `docs/DECISIONS.md` ("What was not verified in round two"). (`help_mark` now closes through `escape_closes()`, commit `b99964d`; this file earlier listed it as a follow-up.)

**Known, untested gap (from `r2-fix-popup`):** `scroll._service` still computes `here` for the wheel in follow-tail while a popup is open, so a wheel over an open popup may disengage follow-tail. The key guard (`_popup_above`, private) does not cover it, and no test does. Also, the guard is exercised only with a combo popup, not a context menu, modal or tooltip.

**The real cause of the popup bug** (found by `r2-fix-popup`; the gate's guess was wrong): the window took the keys and scrolled, which clipped the combo out of view, so `begin_combo` returned false and the popup closed. It was not `wheels_here` counting the popup as part of the window's hierarchy.

**False green in round two's first formula check:** `r2-fix-demo` (`df77973`) found that the demo's math fence and `scripts/display/formula.py` used `\tfrac`, which imtypeset refuses, so round two's first formula check was a false green; both now use `\frac`.

## Open decisions for the operator

None blocks landing either branch; each has a default already in the code, named here. Detail and reasons are in `docs/DECISIONS.md`. 

**Settled (the operator answered):**

- **`multiline_input`'s `allow_tab_input`** (decision `dq-f95b809fbb42`: "Keeping both is fine."): Tab allowed (`allow_tab=True`), as built.
- **`list_view(native_edge_scroll=False)`** (same decision): a box-select carried past the edge scrolls by imfeel's one rule, as built.
- **The mouse wheel on a hovered slider** (decision `dq-a6ee29d8595b`: "Keep it as built."): `wheel=False` by default; `wheel=True` opts in per control and the enclosing window also scrolls.

(The two answers are recorded as the task specification of `r2-docs` gave them.)

**Still open:**

1. **`follow_tail` re-follow while content grows.** After the user drags the thumb off the foot, dragging back to the foot does not resume following if content is arriving that frame; the user presses End. Accept, or ask for a fix.
2. **Range-source write through an internal Dear ImGui struct.** `list_view` keeps Shift+click correct after arrow keys by writing `current_multi_select.storage.range_src_item`. Safe only under `imgui-bundle==1.92.900`; accept that pin, or drop the parity.
3. **`syntax_*` roles**: nothing in the library reads them (no lexer), the demo's diff highlighter does. Keep or drop.
4. **Dark scrollbar alphas** are 0.09 / 0.55, pptmstr's 0.11 / 0.57, because `terminal_bg` is not an imfeel role: add the role for parity, or accept.
5. **orbital**: its fill-in roles are a proposal; its metrics (7 x 4 padding, 12 px scrollbar) are not applied, so adoption needs a metrics parameter.
6. **Row height 1.75 em and the selected-row look** are a proposal, implemented.
7. **Vendored Inconsolata Bold** (OFL, licence beside it) versus a proportional bold in code.
8. **The light and plain selected fills** (`C1D8EF`, `695C4A`) changed so a selected combo item and row are visible; they are measured, not judged by eye. Light's was `A5B1C3` for a while (toward `text`, 1.85:1 on the popup, darker than the hover); the operator answered `dq-e965b5a8f8d3` "Let's go with the lighter fill" and it is now `C1D8EF` (toward `accent`).
   - **Light themes no longer have the selected-versus-hovered contrast floor.** A fill lighter than the hover cannot be at least 1.25 from the surfaces and also 1.25 from the hover (that needs 1.56:1; a light hover is about 1.5). `theme.combo_contrasts` floors that pair only where `is_dark`. Selected versus hovered is now 1.03 to 1.18 in pptmstr light, told apart by hue and by the selected row's focus bar. Its DEFAULTS 11.5 entry, quoted: "**Not floored for a light theme: selected against hovered is 1.03 to 1.18, not `APART_FLOOR` 1.25.** A light hover is only about 1.5:1 off its surfaces, and a fill that is 1.25 off them and 1.25 off the hover and lighter than the hover would need 1.56:1, so the three cannot all hold; the lighter fill was chosen and the third floor dropped for light themes." Accept, or restore the floor and give up "lighter than hover".
9. **The combo floors** are "no worse than pptmstr", not a comfort guarantee.
10. **The wheel opt-in also scrolls the window**: accepted with the decision above; a fix needs a way to cancel Dear ImGui's wheel scroll at `NewFrame`.

## Release (round two, `r2-release`)

imfeel is made releasable to PyPI the way imscribe is; **nothing was pushed, tagged or published**. `docs/RELEASING.md` is the owner's steps in order (pending trusted publishers on PyPI and TestPyPI, the GitHub environments `pypi` and `testpypi`, the TestPyPI rehearsal, merge, tag `v0.1.0`), how to verify afterwards, and the decisions. Settled here: the wheel packaging of `assets/` (the vendored Inconsolata Bold and `OFL.txt` are in the wheel, and `imfeel.fonts` found them from a wheel installed into a fresh venv outside the tree). *Basis: run, with the real builder (build 1.6.1, hatchling 1.33.0, twine 7.0.0), on Linux with CPython 3.11; the install used no index.* Not run: either workflow on GitHub, the upload, `pip install imfeel` from an index.

- **Your decision:** `imscribe>=0.2.0` must be on PyPI for the workflows' install step and for any user's install; imscribe's notes say it was published on 2026-10-14, which nobody here could check. imfeel pins `imgui-bundle==1.92.900` exactly, as imscribe does, so it cannot be installed beside anything that needs another `imgui-bundle`.
- **The name** `imfeel` returned 404 from the PyPI JSON API on 2026-11-30 (relayed); the owner should confirm in a browser before creating the pending publisher.
- **A manual run (the TestPyPI rehearsal) may need `release.yml` on the default branch first** (GitHub's rule as remembered, not checked): if so the order is merge, rehearse, tag. Merging publishes nothing.
