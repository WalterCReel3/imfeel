# For the coordinator

What imfeel needs from, and offers to, the other repositories. **Nothing here was changed in imscribe, imtypeset, pptmstr or orbital**; each is a request or a finding. Statements are from code that was read or run in this tree; the basis is given where it is not. See `docs/DECISIONS.md` for imfeel's own decisions and `docs/DEFAULTS.md` for the inventory the library implements.

Branch: `feat/foundation-and-demo` (commits `b5cee4f` skeleton, `fb73631` defaults, `1e0f28f` theme, `09f3df7` widgets, `e034cfb` extras, `82754b4` scroll, `094e7cd` list, `399831f` demo, `007c42f` docs, `b99964d`, `c22bd50` and `99c1b6a` review fixes). Not pushed; there is no remote.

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
| each pane's `begin_child` | `scroll.scroll_area` | **gap:** the transcript pushes `window_padding = (margin, 0)` and `always_use_window_padding`; `scroll_area` has no such parameter yet |

Differences pptmstr would see on adoption, all stated in DECISIONS: dark's scrollbar alphas 0.09 / 0.55 instead of 0.11 / 0.57 (imfeel has no `terminal_bg`); form buttons' 110 / 90 px become 6.875 / 5.625 em; `small_button` text is a base size (DPI behaviour unverified); `button` and `small_button` now take their label ink from the palette; Escape no longer repeats. Out of scope and staying in pptmstr: agent states, the approval gate, activity rain, the tool block, `author` bars, tabs, `Hold` and review keys.

## orbital

- The initiative file (written earlier on 2026-11-30) says orbital is **not a git repository** and that a lead cannot be requested for it until the operator initialises it. **That has changed:** `~/Source/orbital/.git` now exists (one commit, `ed8b760 Import orbital`, created 18:06 the same day), so the blocker the file names looks lifted. *Basis: read-only `git log` and `ls`; the file's statement is relayed.*
- Its palettes ship as imfeel themes `cyberpunk` and `plain` (eleven roles exact; the rest are a documented proposal; its map colours are `extras`; its `effects` flag is not carried). Adopting them means replacing `orbital.theme.P` with `use_palette`.
- **Gap in imfeel, not orbital:** `apply_style` applies pptmstr's metrics (frame padding 9 x 6, scrollbar 16, frame rounding 5). orbital's are 7 x 4, 12, 2 and 1 px frame borders, so an orbital adoption needs a metrics parameter that does not exist yet (`StyleMetrics` is a frozen value; `apply_style` takes only a palette and a scale).
- orbital pins imgui_bundle 1.92.801 (relayed from the initiative file); imfeel pins `==1.92.900`, as pptmstr and imscribe do. A process holds one imgui_bundle, so orbital would have to move.
- Pieces the initiative file calls worth sharing and imfeel does **not** have: the clipped sortable table, the log console, the key/value row.

## Follow-ups inside imfeel (not for another repository)

Listed so they are not mistaken for done: `scroll_area` has no window-padding parameter and no horizontal drag-edge; `Selection` is index-based (no stable ids across insert and delete); `list_view` has no row activation (double-click or Enter); `scale` in `apply_style` multiplies metrics but not fonts; the wheel packaging of `assets/` is untried; the standalone `follow_tail()` function still lets the scrollbar fight it (only `scroll_area(follow_tail=True)` was fixed). (`help_mark` now closes through `escape_closes()`, commit `b99964d`; this file earlier listed it as a follow-up.)

## Open decisions for the operator

None blocks landing the branch; each has a default already in the code, named here. Detail and reasons are in `docs/DECISIONS.md` ("Open decisions for the operator" and "Review round"). Nothing here has been put to the operator on the board; this is the list.

1. **`multiline_input`'s `allow_tab_input` default.** Built as a switch, default Tab allowed (`allow_tab=True`); pptmstr's composer sets it and its other callers omit it. Unverified against what the operator wants (DEFAULTS 9.4). Choose: tab allowed, or tab moves focus.
2. **`list_view(native_edge_scroll=False)`.** A box-select carried past the edge scrolls by imfeel's one rule (consistency with a document's drag-select, I7) and not at Dear ImGui's faster native speed (about 36 px/frame at 60 px out against 12 for imfeel's, measured headless). A taste call; `native_edge_scroll=True` restores native.
3. **`follow_tail` re-follow while content grows.** After the user drags the thumb off the foot, dragging back to the foot does not resume following if content is arriving that frame; the user presses End. Accept, or ask for a fix.
4. **Range-source write through an internal Dear ImGui struct.** `list_view` keeps Shift+click correct after arrow keys by writing `current_multi_select.storage.range_src_item`. Safe only under `imgui-bundle==1.92.900`; accept that pin, or drop the parity.
5. **`syntax_*` roles** exist but nothing reads them (imfeel ships no lexer): keep or drop.
6. **Dark scrollbar alphas** are 0.09 / 0.55, pptmstr's 0.11 / 0.57, because `terminal_bg` is not an imfeel role: add the role for parity, or accept.
7. **orbital**: its fill-in roles are a proposal; its metrics (7 x 4 padding, 12 px scrollbar) are not applied, so adoption needs a metrics parameter.
8. **Row height 1.75 em and the selected-row look** are a proposal, implemented.
9. **Vendored Inconsolata Bold** (OFL, licence beside it) versus a proportional bold in code.
