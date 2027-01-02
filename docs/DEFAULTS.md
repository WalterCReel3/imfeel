# imfeel: the look-and-feel defaults inventory

Task `defaults`. Research only. This file is the input to every other imfeel task:
a builder lifts the values below into code, and the demo shows each one, labelled.
**If a default is not in the demo it is not a default.**

## How this was made, and how far to trust it

- **Read from source, not remembered.** Every default cites `file:function` (or
  `file:CONSTANT`) in pptmstr at
  `~/.pptmstr/worktrees/pptmstr/feat-coordinator-and-bug-fixes/pptmstr/`
  (git HEAD `27f07bb`; its source files are clean, only some `planning/*.md` are
  modified). Paths below are relative to that `pptmstr/` package directory
  unless they start with `orbital/`, `imscribe/` or `coordinator/`.
- **Computed values.** Colours that pptmstr *derives at run time* (link inks,
  scrollbar alphas, button tints) are tabulated by **importing pptmstr's own
  `theme.py` read-only** and calling its functions (`link_inks`, `scrollbar_alphas`,
  `mixed`, `tab_ink`), not by re-deriving them by hand. Those rows are marked
  *computed*. The throwaway scripts lived in `$TMPDIR` and are not committed;
  re-running them needs the pptmstr tree and the venv's `.pth`.
- **Nothing here was run in a window.** No pixel was looked at. Sizes in px are
  arithmetic from the source's px or em values at a 16 px UI font.
- **Units.** `em` = the UI font's pixel size (`imgui.get_font_size()`), 16 px at
  scale 1.0 (`theme.py:_FONT_SIZE`). "px@16" means that em at 16 px. pptmstr mixes
  px and ems (that is inconsistency **I9** below); imfeel's own values are
  given in ems with the px@16 column for checking.
- **Proposals are labelled.** Anything the tree does not contain, where this file
  proposes a value, says *proposal*.

---

## 0. Scope

| In scope (imfeel sets a default, demo shows it) | Out of scope (pptmstr-specific, do not port) |
|---|---|
| buttons, `small_button`, `safe_button`, `link`, `section`, `help_mark`, `notice`, dialog style and helpers, palette, `apply_style`, scrollbar policy, `follow_tail`, `wheels_here`, `begin_context_menu`, `multiline_input`, list rows, Escape/shortcut conventions, imscribe default rendering | agent states (`state_*` roles as *states*, `STATE_GLYPH`, `STATE_LABEL`, `OBLIGATION_GLYPH`, `_STATE_ROLE`), context pressure (`pressure_*`, `ring_track`, `context_ring`), the approval **gate** (`ui/typeset/gate.py` is the *imscribe seam*, not the pptmstr gate; see section 6), **activity rain** (`widgets.activity_rain`, `rain_cells`, `_RAIN_*`), tool block (`ui/tool_block.py`, `terminal_*`), `author`/`author_inline`/`author_document` bar (agent-quote framing), `short_model`, `elapsed_cell`, tab drawing (`ui/tabs.py`), `Hold`/review letter keys (`ui/review.py`) |

Four `state_*` colours *are* needed, not as states but because pptmstr borrows
them for syntax inks (section 6.5). imfeel names them `syntax_*`.

---

## 1. The nine inconsistencies and the one default imfeel adopts for each

`coordinator/initiatives/imgui-component-library.md` says there are 9 and names
only **five** (rows 1 to 5 here: "arrows in two lists but j/k elsewhere; 3 kinds
of button; differing scrollbar policies and insets; list rows built two ways;
Escape handled in about 15 places") and, separately, **three operator examples**
(rows 6 to 8: no keyboard scrolling, no drag-edge auto-scroll, the composer's
state line). The ninth is not named in that file. **Row 9 is this survey's
finding** (px vs em), not the coordinator's; swap it if the survey's own list is
found. Each row was checked against the tree.

| # | Inconsistency (evidence) | THE default imfeel adopts | Why |
|---|---|---|---|
| **I1** | **Row movement keys.** Arrow keys in `ui/settings_dialog.py:` nav list (`is_key_pressed(up_arrow/down_arrow)`, ~l.1050) and `ui/session_menu.py` (~l.1360); `j`/`k` in `ui/review.py:handle_keys` (`letter(imgui.Key.j)` -> `focus.move(snap, 1)`), which is the inbox/approval cursor. No PageUp/PageDown/Home/End anywhere. | `list` moves by **Up/Down** one row, **PageUp/PageDown** one page, **Home/End** first/last, **Shift+** extends (native multi-select). `j`/`k` are **not** a default; an app may add them as an alias through `shortcut()`. | Arrows are what the other two lists and every desktop list use; `j`/`k` are letters, collide with typing, and pptmstr's `review.py` has to guard them with `Hold`/`want_text_input`. |
| **I2** | **Three kinds of button.** (a) `imgui.button(label)` auto-sized (~20 call sites in `inbox.py`, `health.py`, `compose.py`, ...). (b) `imgui.button(label, ImVec2(110.0, 0.0))` primary and `ImVec2(90.0, 0.0)` secondary in the forms (`launcher.py`, `resume_form.py`, `charter_form.py`, `pause_form.py`, `link_form.py`, `brief_pane.py`; `settings_dialog.py`, `widgets.py:help_mark` use 90). (c) `widgets.small_button` (14 px text). Plus the mouse-only `command_view._clicked`, and `link` standing in as a button for `(?)`. | Exactly **four** controls with fixed roles: `button` (28 px frame, auto width), `small_button`, `link`, `safe_button`. Form buttons use named widths `BUTTON_WIDTH_PRIMARY = 6.875 em` (110 px@16) and `BUTTON_WIDTH_SECONDARY = 5.625 em` (90 px@16), primary first, in that order, `same_line`. | Keeps pptmstr's two literal widths but as ems, and names the four behaviours instead of letting each pane pick. |
| **I3** | **Scrollbar policy and insets.** Plain `begin_child(label)` (`board_pane.py`, `digest_pane.py`, `detail.py` non-typeset); `always_vertical_scrollbar | horizontal_scrollbar` for typeset bodies (`detail.py:_begin_body`); `always_vertical_scrollbar` only when a bar was held on (`transcript_pane.py` ~l.1964, `holds_bar`); `horizontal_scrollbar` alone (`brief_pane.py`, `views.py:_capped`, `inbox.py`); child widths `ImVec2(-8.0, ...)` as a magic right inset (`inbox.py`, `command_view.py`); window padding pushed per pane (`transcript_pane.py`: `(margin_px, 0)`; `tool_block.py`: its own `_PADDING`). | `scroll_area`: **vertical scrollbar always shown** (`always_vertical_scrollbar`), **horizontal scrollbar allowed** (`horizontal_scrollbar`) only when the caller passes `horizontal=True`, scrollbar size/rounding/colours exactly as section 3, **no negative-width inset**: width is `0` (fill) or an explicit em value. | pptmstr's own reason, `detail.py:_begin_body`: a view is measured against the child's width, so a bar that appears when content outgrows the pane re-breaks every paragraph on that frame; "always" removes the reflow. Everything else is one rule instead of five. |
| **I4** | **List rows built two ways.** Draw-list rows: `rail.py:1154` and `inbox.py:1310` use `invisible_button` + `add_rect_filled` (hover fill `panel_alt`, selected = 2 px `focus` outline + 3 px `focus` edge bar). Selectables: `launcher.py:3442`, `link_form.py:608`, `session_menu.py:1391`, `settings_dialog.py:900,1056` use `imgui.selectable`. | `list` rows are **`imgui.selectable`** (so Dear ImGui's native multi-select works), row height **1.75 em** (28 px@16, = a button's frame height), no gap between rows, hover = `header_hovered` (accent @ 0.28 alpha, from `apply_style`), selected = `header` (`selection` role) plus the **3 px `focus` edge bar** pptmstr already draws on a selected row. *Row height is a proposal*: `inbox.py` rows are `line_h + 6.0` = 28 px, which is also 1.75 em. | Native multi-select requires `selectable`; the 3 px edge bar is the one visual both draw-list rows already share and is the non-hue channel for "selected". |
| **I5** | **Escape handled in ~15 places** (26 `is_key_pressed(...escape...)` call sites in 16 files: `compose.py`, `settings_dialog.py`, `app.py`, `link_form.py`, `review.py`, `resume_form.py`, `pause_form.py`, `command_view.py`, `session_menu.py`, `charter_form.py`, `decision_view.py`, `session_details.py`, `fleet_find.py`, `widgets.py`, `transcript_pane.py`, `launcher.py`). They differ on **repeat**: `is_key_pressed(escape)` repeats while held, `is_key_pressed(escape, False)` does not; and on **who yields**: `help_showing()` (widgets.py), `state._list_was_open` (settings_dialog.py:1142), `escape_spent` (review.py). | `escape_closes()`: **no key repeat** (`is_key_pressed(Key.escape, repeat=False)`); acts **only on the topmost open popup/modal** (read from ImGui's popup stack, as `widgets.help_showing` does); **does nothing while a text field is active** (`io.want_text_input`, which owns Escape: revert); returns bool and calls `close_current_popup()`. | One Escape closes one layer. The repeat difference is a real bug source (hold Escape and several layers close); the yield rules are exactly the three ad-hoc guards above made one. |
| **I6** | **No keyboard scrolling** in scrollable windows (operator example; coordinator survey: "Keyboard nav is off on purpose: Space or Enter on a focused button would press Approve or Run"). Nothing in `ui/` reads PageUp/PageDown/Home/End. | `scroll_area` scrolls on **Up/Down (one text line = `get_text_line_height_with_spacing()`), PageUp/PageDown (visible height minus one line), Home/End**, when the area is **focused or hovered**, via `imgui.shortcut` focus-scoped routes. **Global keyboard nav stays off.** | Gives desktop feel without the thing pptmstr turned off on purpose. Spec of the `scroll` task. |
| **I7** | **Drag past the edge does not auto-scroll** (operator example). imscribe's typeset view `_handle_mouse` never scrolls on a drag; imscribe's diff view does, horizontally only: `imscribe/ui/typeset_diff_view.py` ~l.2978, a drag past either edge of the code adds `step = ceil(2 * cell)` px **per frame** (frame-count-based, x only). | `scroll_area` drives vertical auto-scroll itself while the left mouse button is held and the pointer is beyond the top or bottom edge: speed **proportional to the distance past the edge, dt-based** (not per frame), clamped. Must not double-scroll when the child also does (opt-out flag). *Numbers are the scroll task's to choose and write in DECISIONS.md; nothing in pptmstr to lift.* | Per-frame steps change speed with the frame rate (orbital's DEVLOG says the same of animations: `theme.sweep`, "driven by elapsed seconds, never by a frame counter"). |
| **I8** | **The composer's state line shifts the input box while typing** (operator example, `ui/compose.py:draw_conversation`: one of 7 branches of `imgui.text_disabled(...)`/`text_colored` of *different lengths*, some very long and wrapped at `push_text_wrap_pos`, drawn above `reply_box`). Operator: the line is fine, the fix is *shorter, one-line text*. | `notice(line, tone, help=)`: **always one row**, cut with an ellipsis to the available width (`widgets.ellipsis`), the full explanation behind a `(?)` `help_mark`. See 5.6. pptmstr already has this component (`widgets.notice`); the composer just does not use it. | A one-row component makes the layout below it independent of the text. |
| **I9** | **px vs em.** `small_button` is px (`SMALL_BUTTON_PADDING=(8,4)`, `SMALL_BUTTON_ROUNDING=5`, `SMALL_BUTTON_TEXT_PX=14`); `apply_style` is px; dialogs are ems (`DIALOG_*_EMS`, `_px(ems)=round(ems*font_size)`); magic px elsewhere: `-8.0`, `110.0`, `90.0`, `3.0` (edge bar), `+ 6.0` (row), `indent(10.0)`, `_LOUD_BAR=3.0`. Also a stale comment: `widgets.py` above `DIALOG_ITEM_SPACING_EMS` says docks are "item spacing (8, 5), frame padding (7, 4)" while `theme.apply_style` sets **(8, 6)** and **(9, 6)**; `(8,5)`/`(7,4)` are orbital's values. | **Ems everywhere** (`em(n) = round(n * font_size)` whole pixels, as `_px`), constants named and exported so the demo can print them. | One scale knob; DPI and text-scale changes then keep proportions (the docstring of `dialog_style` already argues this). |

Other disagreements found, not among the nine, each resolved in the section named:

- `multiline_input` flags differ by caller: only `compose.py:reply_box` passes
  `allow_tab_input`; others pass only `CTRL_ENTER_SUBMITS` or nothing (5.9).
- Three "hint" inks (`hint`, `dialog_hint`, `text_disabled`=`text_dim`) (3.2).
- orbital's density differs from pptmstr's (frame padding `(7,4)` vs `(9,6)`,
  scrollbar 12 vs 16, frame rounding 2 vs 5) (3.6).

---

## 2. Units and the base font

| Constant | Value | px@16 | Source |
|---|---|---|---|
| UI font size | 16 px | 16 | `theme.py:_FONT_SIZE = 16.0` |
| UI font face | `fonts/Inconsolata-Medium.ttf` (from the imgui-bundle wheel) with FontAwesome 6 icons merged (`DefaultIconFont.font_awesome6`) | | `theme.py:load_fonts`, `_load_face(..., icons=True)` |
| Bold face | `Inconsolata-Bold.ttf`, **vendored** in pptmstr at `pptmstr/assets/fonts/` (106,008 bytes, with `OFL.txt`); no icons merged | | `theme.py:BOLD_FILE`, `load_fonts` |
| `Face` enum | `BODY`, `BOLD` only; **no italic exists** for Inconsolata, emphasis is a colour shift | | `theme.py:Face` |
| whole-pixel rule | ems rounded to whole px: `float(round(ems * imgui.get_font_size()))` | | `widgets.py:_px` |
| Fonts[0] rule | Inconsolata Medium must be loaded **first**; anything loaded before it silently becomes the UI font | | `theme.py:load_fonts` comment |

**For the fonts task:** imfeel has no `assets/`. imscribe backs `Face.CODE_BOLD`
with Roboto bold unless a host registers a monospace bold
(`imscribe.register_font(Face.CODE_BOLD, path)`; `ui/typeset/gate.py:_register`).
Without the bold file, bold code stops being monospace (`themes._bold_monospace`).
Options: copy `Inconsolata-Bold.ttf` + `OFL.txt` into `src/imfeel/assets/fonts/`
(OFL permits it; **a decision for DECISIONS.md**), or accept proportional bold
code. Failure of any font load is non-fatal in pptmstr (`face()` returns `None`,
`push_font(None, size)` keeps the current face).

---

## 3. Palette and `apply_style`

### 3.1 The role table (pptmstr `Palette`, `theme.py:Palette`, 38 colour roles)

pptmstr's palette is `Color(vec4, u32)` pairs built by `col(0xRRGGBB, alpha=1.0)`;
every colour is **opaque** except where noted. The generic roles imfeel ports
(rest are out of scope, section 0). Hex are `RRGGBB`. Full matrix across all nine
pptmstr themes (`theme.py:THEMES`, order `dark, light, high_contrast, ghost,
xterm, cde, win311, kitty, turbo`); `dark` is the default
(`theme.py:_CURRENT = DARK`, `set_theme` falls back to `DARK`):

| role | dark | light | high_contrast | ghost | xterm | cde | win311 | kitty | turbo |
|---|---|---|---|---|---|---|---|---|---|
| `bg` | 14161C | F4F5F8 | 000000 | 0B1216 | E8E6DC | 8F94AB | 74A0A0 | FBDCE8 | 000078 |
| `panel` | 1A1D26 | FFFFFF | 000000 | 0F1A20 | F2F0E6 | AEB2C3 | C0C0C0 | FFF4F8 | 0000A8 |
| `panel_alt` | 21242F | EBEDF2 | 101010 | 14242C | DCD9CC | C2C6D4 | CFCFCF | FFE7F1 | 0000C8 |
| `well` | 1A1D26 | FFFFFF | 000000 | 0F1A20 | F2F0E6 | AEB2C3 | FFFFFF | FFF4F8 | 0000A8 |
| `dock_well` | 26282F | E3E4E8 | 1A1A1A | 1B2629 | D4D2C8 | 9A9FB3 | 83AAAA | E8CAD6 | 303071 |
| `border` | 323848 | C4C9D4 | FFFFFF | 1F3E49 | 9A9686 | 4E5065 | 808080 | F2A8C4 | 00A8A8 |
| `selection` | 2B3550 | D3E2F7 | 0050B3 | 12333D | C8C4B0 | 8892AD | A8B4D8 | FFD0E2 | 00728C |
| `text` | C9CEDC | 1F232C | FFFFFF | A8D8D0 | 1C1B18 | 0B0C12 | 000000 | 3A2A33 | FFFF54 |
| `text_dim` | 7C8397 | 5E6675 | C0C0C0 | 5A8079 | 56534A | 33364A | 44444A | 8A5E72 | A8A8A8 |
| `hint` | 888EA1 | 5E6675 | C0C0C0 | 6A938B | 56534A | 33364A | 39393F | 755061 | A8A8A8 |
| `dialog_hint` | 7D8497 | 5E6675 | C0C0C0 | 628981 | 56534A | 33364A | 44444A | 8A5E72 | A8A8A8 |
| `text_strong` | F0F3FA | 0A0D14 | FFFFFF | E4FFFA | 000000 | 000000 | 000000 | 1F1219 | FFFFFF |
| `accent` | 4FC1E9 | 0C6E9E | 00E5FF | 22D3B8 | 0000C4 | 1F4E8C | 000080 | E0407A | 54FCFC |
| `focus` | C77DFF | 7A28C4 | FF66FF | FF4FA3 | 8B008B | 5C2D91 | 800080 | 9B4DCA | FF54FF |
| `warn` | E8B339 | 8A5A00 | FFD400 | E8C547 | 8A6D00 | 6E4A00 | 5E5E00 | B07A00 | FFFF54 |
| `danger` | E5484D | B3211F | FF6B6B | FF5470 | CD0000 | A32020 | 900000 | D62246 | FF5454 |
| `ok` | 4EC97E | 1A6E3C | 4CFF88 | 22D3B8 | 006B00 | 165C33 | 006B00 | 1E8F5E | 54FC54 |
| `diff_add` | 4EC97E | 1A6E3C | 4CFF88 | 22D3B8 | 006B00 | 165C33 | 006B00 | 1E8F5E | 54FC54 |
| `diff_remove` | E5484D | B3211F | FF6B6B | FF5470 | CD0000 | A32020 | 900000 | D62246 | FF5454 |
| `diff_context` | 7C8397 | 5E6675 | C0C0C0 | 5A8079 | 56534A | 3E4152 | 4A4A4A | 8A5E72 | A8A8A8 |
| `state_supervising` | B39DFF | 5B3FBF | D7A0FF | B89CFF | 5C2D91 | 3B2A63 | 4B0082 | 7A3FBF | D79FFF |
| `state_running` | 4EC97E | 1A6E3C | 4CFF88 | 5BE8A0 | 006B00 | 165C33 | 006B00 | 1E8F5E | 54FC54 |
| `state_rate_limited` | E07B39 | 9A4A0A | FFA23E | FF9E5E | A34B00 | 8A3A00 | 8A3D00 | C85A1E | FFA854 |
| `state_calling_tool` | 8AB4F8 | 2A4FA8 | 8FB8FF | 4FD6FF | 005F87 | 1F5490 | 1A32A8 | 5B6FD6 | 54A8FC |
| `button_tint` (float) | 0.20 | 0.36 | 0.20 | 0.20 | 0.20 | 0.20 | 0.20 | 0.20 | 0.20 |
| `is_dark` | True | False | True | True | False | False | False | False | True |
| `display_name` | Dark | Light | High contrast | Ghost | Xterm | CDE | Windows 3.11 | Greetingz Kat | Turbo Pascal |

(Matrix generated by importing `pptmstr.theme` and printing `THEMES`; the first
three columns were also read against the source literals `DARK`, `LIGHT`,
`HIGH_CONTRAST` at `theme.py:350/396/446`.) Roles **not** in the matrix and out of
scope: `state_spawning/thinking/awaiting/awaiting_input/done/failed/cancelled`, `pressure_*`, `ring_track`, `terminal_*`.

**Recommendation for the theme task:** ship `dark`, `light`, `high_contrast` from
pptmstr as the required three (`theme.py:REQUIRED_THEMES`), `dark` the default.
The other six are discretionary in pptmstr ("held to the same role table"); port
them only if cheap. imfeel's `THEMES` also carries orbital's two (3.5).

**Role meanings that matter** (`theme.py:Palette` comments):

- Accent jobs: `accent` is structure and live values; `focus` is selection only;
  `warn` is attention only. "If everything glows, nothing reads as important."
- `well` = fill of an input *in a modal* (stands on `panel_alt`); `dock_well` =
  fill of an input *on a pane* (stands on `bg`). `frame_bg` in `apply_style` is
  `dock_well`; `dialog_style` swaps in `well` (3.3, 5.5).
- `text_dim` is also ImGui's `text_disabled` (about a hundred call sites use
  `imgui.text_disabled`), held to read apart from `text`, not raised to a field's
  contrast floor. `hint`/`dialog_hint` are the placeholder inks (3.2).
- `text_strong` equals `text` on two themes (`widgets.author` docstring).
- `button_tint`: how far a resting button sits from `panel_alt` toward `accent`;
  0.20, and **0.36 on light** (0.20 gives 1.41:1 on the pane vs 1.75 on dark).
- `ok` equals `diff_add`, and `danger` equals `diff_remove`, on **all nine**
  themes (checked in the matrix above); imfeel may keep both names or alias.

### 3.2 `hint_colour` and placeholder text

Source: `theme.py:hint_colour(gui, *, dialog)`. Dear ImGui 1.92 has no hint slot:
`input_text_with_hint` draws its placeholder in `Col_.text_disabled`. So a field
with a hint is drawn inside `push_style_color(Col_.text_disabled, hint)` /
`pop_style_color()` with `hint = P.dialog_hint if dialog else P.hint`. `dialog`
is said by the caller (which well the field stands in). Values per theme are the
`hint` / `dialog_hint` rows above (dark `888EA1` / `7D8497`; light, high_contrast
equal `text_dim`). **imfeel default:** one `hint_colour(palette, *, dialog)`
context manager, same rule. Constraint they were derived to meet
(`Palette` comments, `tests/test_theme.py`): hint reads at **4.5:1 in its well**
and ~1.5:1 off typed text.

### 3.3 `apply_style` (set once; never per frame)

Source: `theme.py:apply_style`. Sizes are px in pptmstr (no scaling applied here);
imfeel converts to ems. **Keyboard navigation is not touched**: no `ConfigFlags_`
is set anywhere in `pptmstr/`, so ImGui's default (off) holds, and `nav_cursor`
is still coloured (`focus`).

**Metrics**

| ImGuiStyle field | value (px) | em | note |
|---|---|---|---|
| `window_rounding` | 0.0 | 0 | |
| `child_rounding` | 0.0 | 0 | |
| `frame_rounding` | 5.0 | 0.3125 | buttons, inputs |
| `grab_rounding` | 5.0 | 0.3125 | |
| `tab_rounding` | 5.0 | 0.3125 | |
| `popup_rounding` | 4.0 | 0.25 | |
| `scrollbar_rounding` | 8.0 | 0.5 | |
| `window_border_size` | 1.0 | | |
| `popup_border_size` | 1.0 if `high_contrast` else 0.0 | | high_contrast only |
| `frame_border_size` | 1.0 if `high_contrast` else 0.0 | | high_contrast only |
| `child_border_size` | 2.0 if `high_contrast` else 1.0 | | |
| `window_padding` | (8, 8) | (0.5, 0.5) | |
| `frame_padding` | (9, 6) | (0.5625, 0.375) | button height = 16 + 12 = 28 px |
| `item_spacing` | (8, 6) | (0.5, 0.375) | |
| `cell_padding` | (6, 3) | (0.375, 0.1875) | |
| `scrollbar_size` | 16.0 | 1.0 | |
| `scrollbar_padding` | 3.0 | 0.1875 | |
| `grab_min_size` | 10.0 | 0.625 | |

(`item_spacing` y=6: the stale comment in `widgets.py` says 5; the code wins.)

*Round three: these are pptmstr's metrics, `theme.METRICS`, still what `apply_style(palette)` applies. An app can apply others with `apply_style(palette, metrics=...)`; both shipped sets are in 12.3.*

**Colours** (`P.x` = palette role; `dim(c, a)` = same RGB with alpha `a`;
`mixed(base, over, a)` = `over` at alpha `a` drawn on opaque `base`, result opaque,
`theme.py:mixed`: `base + (over - base) * a` per channel):

| ImGui `Col_` | value |
|---|---|
| `text` | `P.text` |
| `text_disabled` | `P.text_dim` |
| `window_bg` | `P.bg` |
| `child_bg` | `P.panel` |
| `popup_bg` | `P.panel_alt` |
| `modal_window_dim_bg` | `(0, 0, 0, 0.45)` **literal black** (a dim must darken in every theme; the one non-palette colour) |
| `border` | `P.border` |
| `border_shadow` | `(0, 0, 0, 0)` |
| `frame_bg` | `P.dock_well` |
| `frame_bg_hovered` | `dim(P.accent, 0.18)` |
| `frame_bg_active` | `dim(P.accent, 0.28)` |
| `title_bg` / `title_bg_collapsed` / `menu_bar_bg` | `P.panel` |
| `title_bg_active` | `P.panel_alt` |
| `scrollbar_bg` | `dim(P.text, track_alpha)` (3.4) |
| `scrollbar_grab` | `dim(P.text_dim, grab_alpha)` (3.4) |
| `scrollbar_grab_hovered` | `dim(P.accent, 0.5)` |
| `scrollbar_grab_active` | `P.accent` |
| `check_mark` / `slider_grab` | `P.accent` |
| `slider_grab_active` | `P.focus` |
| `text_link` | `link_inks().rest` (3.4) |
| `button` | `mixed(P.panel_alt, P.accent, tint)` |
| `button_hovered` | `mixed(P.panel_alt, P.accent, tint + 0.16)` |
| `button_active` | `mixed(P.panel_alt, P.accent, tint + 0.32)` |
| `header` | `P.selection` |
| `header_hovered` | `dim(P.accent, 0.28)` |
| `header_active` | `dim(P.focus, 0.35)` |
| `separator` | `P.border` |
| `separator_hovered` | `P.accent` |
| `separator_active` | `P.focus` |
| `resize_grip` | `dim(P.border, 0.6)` |
| `resize_grip_hovered` | `P.accent` |
| `resize_grip_active` | `P.focus` |
| `tab` / `tab_dimmed` | `P.panel` |
| `tab_hovered` | `dim(P.accent, 0.3)` |
| `tab_selected` / `tab_dimmed_selected` | `P.panel_alt` |
| `table_header_bg` | `P.panel_alt` |
| `table_border_strong` | `P.border` |
| `table_border_light` | `dim(P.border, 0.5)` |
| `table_row_bg` | `(0, 0, 0, 0)` |
| `table_row_bg_alt` | `dim(P.panel_alt, 0.35)` |
| `text_selected_bg` | `dim(P.focus, 0.35)` |
| `nav_cursor` | `P.focus` |
| `docking_preview` | `dim(P.accent, 0.5)` |
| `docking_empty_bg` | `P.bg` |

`tint` = `P.button_tint`; `_BUTTON_STEP = 0.16` (`theme.py`).
Constants beside these: `_WELL_HOVERED = 0.18`, `_WELL_ACTIVE = 0.28`.

**Computed button colours** (opaque, `mixed(panel_alt, accent, ...)`), *computed*:

| theme | rest | hovered | active |
|---|---|---|---|
| dark | 2A4354 | 325D72 | 397690 |
| light | 9BBFD4 | 77ABC6 | 5397B9 |
| high_contrast | 0D3B40 | 0A5D66 | 087F8C |
| ghost | 174748 | 19635E | 1B7F75 |
| xterm | B0AECA | 8D8BC9 | 6A68C8 |
| cde | A1AEC6 | 879BBA | 6D88AF |
| win311 | A6A6BF | 8484B3 | 6363A6 |
| kitty | F9C6D9 | F4ABC6 | EF90B3 |
| turbo | 1132D2 | 1E5BDB | 2C83E3 |

Palette-independent (not in `apply_style`): `theme.py` module state `P` is a
**module-level proxy** (`_PaletteProxy.__getattr__` forwards to `_CURRENT`);
`set_theme(name)` falls back to `DARK` for unknown names. imfeel replaces this by
explicit `palette=` / contextvar (task `theme`), as the brief requires.

### 3.4 Derived inks (algorithms to port, with *computed* check values)

Common helpers: `relative_luminance` (WCAG 2.1: `c/12.92` if `c <= 0.04045` else
`((c+0.055)/1.055)^2.4`; `0.2126 R + 0.7152 G + 0.0722 B`), `contrast_ratio`
(`(Lmax+0.05)/(Lmin+0.05)`), `mixed` (above), `_opaque8` (round each channel to
8 bits), all in `theme.py`.

**Link inks** (`theme.py:link_inks`, `LinkInks(rest, hovered, pressed, disabled)`,
`_toward_text`). Constants: `LINK_FLOOR = 4.5`, `_LINK_RISE = 1.15`,
`_LINK_STEPS = 1000`. Default `ink = accent`, `grounds = (bg, panel, panel_alt)`,
`text = P.text`, `dim = P.text_dim`.

- `rest`: `ink`, or the least step (of 1000) of it toward `text` that reads
  >= 4.5:1 on **every** ground.
- `hovered`: the least further step from `rest` toward `text` that is `1.15 x`
  `rest`'s worst contrast; `pressed` likewise from `hovered`. Where `text` is
  reached first, the state is `text`. States move **away** from the ground,
  never toward it (stock `text_link` brightens toward the ground on light themes:
  5.15:1 -> 3.32 -> 2.85).
- `disabled`: `dim`, or least step toward `text` at the floor. Told apart by ink
  and by **no underline**.
- Underline = the text's own ink, drawn at `box.max.y + floor(descent * 0.2)`
  (`widgets.py:_LINK_UNDERLINE_DESCENT = 0.2`, `descent` negative), 1 px.

*Computed* values:

| theme | rest | hovered | pressed | disabled |
|---|---|---|---|---|
| dark | 4FC1E9 | 95C9E1 | C9CEDC | 848B9E |
| light | 0C6E9E | 0E6490 | 105A81 | 5E6675 |
| high_contrast | 00E5FF | 71F1FF | BDF9FF | C0C0C0 |
| ghost | 22D3B8 | 8FD7CB | A8D8D0 | 689088 |
| xterm | 0000C4 | 0505A3 | 0B0B7C | 56534A |
| cde | 152E52 | 12233E | 0E1626 | 2B2D3F |
| win311 | 000080 | 000057 | 000000 | 303035 |
| kitty | B13A66 | 9E385E | 8C3556 | 845A6D |
| turbo | 54FCFC | F1FF62 | FFFF54 | A8A8A8 |

**Scrollbar alphas** (`theme.py:scrollbar_alphas`, memoised by palette name).
Constants: `SCROLLBAR_TRACK_FLOOR = 1.2`, `SCROLLBAR_GRAB_FLOOR = 1.9`,
`_SCROLLBAR_STEPS = 100`. Track = `text` at alpha `a` over each surface, the
smallest `a` (step 0.01) with contrast >= 1.2 against **every** surface; grab =
`text_dim` over the track (or over the bare surface where there is no track)
>= 1.9. Surfaces (`scrollbar_surfaces`): `bg, panel, panel_alt, dock_well, well,
terminal_bg`. Translucent because "no one opaque track is a step off all six".
*Computed* `(track, grab)`:

| theme | with `terminal_bg` (pptmstr) | without it (imfeel, 5 surfaces) |
|---|---|---|
| dark | 0.11, 0.57 | 0.09, 0.55 |
| light | 0.10, 0.54 | 0.10, 0.54 |
| high_contrast | 0.10, 0.31 | 0.10, 0.31 |
| ghost | 0.12, 0.65 | 0.10, 0.62 |
| xterm | 0.10, 0.50 | same |
| cde | 0.11, 0.57 | same |
| win311 | 0.10, 0.66 | same |
| kitty | 0.11, 0.64 | same |
| turbo | 0.20, 0.58 | same |

`terminal_bg` is out of scope (tool block). **Decision for the theme task:** drop
it from the surface list (dark/ghost then differ by 0.02/0.03 alpha), or keep a
`terminal_bg` role for parity. Record in DECISIONS.md which.

**Other derivations in `theme.py`** (named for completeness; only `tab_ink` is
pptmstr tab-specific and out of scope): `tab_ink` (`TAB_INK_FLOOR=4.5`),
`terminal_ink` (`TERMINAL_FLOOR=4.5`), `faded(colour, alpha)` (quantises alpha to
`_FADE_STEPS = 12` and memoises: **`faded(x, 0.18)` is effectively `2/12 = 0.1667`**,
which matters for `notice` LOUD).

### 3.5 orbital's two palettes (to ship as extra themes)

Source: `orbital/theme.py:Palette`, `CYBERPUNK`, `PLAIN`, `THEMES`.
`Palette` is a frozen dataclass of **`ImVec4` colours** built with
`rgba(r, g, b, a=1.0)` (0..255 ints -> floats); `P` is the same module-level
proxy (`_PaletteProxy`, `set_palette(name)` falls back to `CYBERPUNK`;
`current_palette()`), default **`cyberpunk`**.

Fields: `name, bg, panel, panel_alt, border, text, text_dim, accent, focus, warn,
grid, land, land_fill, night` (all `ImVec4`), `effects: bool = True`.

| role | `cyberpunk` (r,g,b) | hex | `plain` (r,g,b) | hex |
|---|---|---|---|---|
| `bg` | 6, 9, 14 | 06090E | 32, 34, 37 | 202225 |
| `panel` | 11, 17, 24 | 0B1118 | 42, 45, 49 | 2A2D31 |
| `panel_alt` | 15, 23, 32 | 0F1720 | 48, 51, 56 | 303338 |
| `border` | 24, 54, 66 | 183642 | 70, 74, 80 | 464A50 |
| `text` | 198, 224, 232 | C6E0E8 | 226, 228, 232 | E2E4E8 |
| `text_dim` | 104, 136, 150 | 688896 | 150, 154, 160 | 969AA0 |
| `accent` (cyan: structure, live data) | 34, 224, 240 | 22E0F0 | 94, 156, 220 | 5E9CDC |
| `focus` (magenta: selection only) | 255, 61, 154 | FF3D9A | 220, 160, 80 | DCA050 |
| `warn` (amber: staleness/errors only) | 255, 176, 32 | FFB020 | 214, 118, 92 | D6765C |
| `grid` | 24, 58, 70 | 183A46 | 70, 74, 80 | 464A50 |
| `land` | 38, 110, 124 | 266E7C | 120, 128, 136 | 788088 |
| `land_fill` | 13, 32, 40 | 0D2028 | 56, 60, 66 | 383C42 |
| `night` | 0, 0, 0 | 000000 | 0, 0, 0 | 000000 |
| `effects` | True | | False | |

orbital has **no** `well`, `dock_well`, `selection`, `hint`, `dialog_hint`,
`text_strong`, `danger`, `ok`, `diff_*`, or `button_tint`. For imfeel to ship
them as themes the theme task must fill these. *Proposal* (not in any source; label
it in DECISIONS.md): `well = panel`, `dock_well = panel_alt`,
`selection = mix(panel, focus, 0.28)` (orbital's own `header` is `focus @ 0.28`),
`hint = dialog_hint = text_dim`, `text_strong = text`, `danger = warn` (orbital:
"amber -> warnings, staleness... and errors only"), `ok = accent`,
`diff_* = ` n/a (take `ok`/`danger`/`text_dim`), `button_tint = 0.10` (orbital's
resting button is `mix(panel_alt, accent, 0.10)`). The map fields (`grid, land,
land_fill, night`) and `effects` are orbital-specific: carry them only as an
`extra` mapping, not as roles.

orbital's `apply_style` (for the "orbital could adopt later" theme-metrics note):

| field | orbital | pptmstr |
|---|---|---|
| `frame_rounding` / `grab_rounding` | 2.0 / 2.0 | 5.0 / 5.0 |
| `tab_rounding`, `scrollbar_rounding` | 0.0, 0.0 | 5.0, 8.0 |
| `window_border_size`, `frame_border_size` | 1.0, **1.0** | 1.0, 0.0 (1.0 on high_contrast) |
| `frame_padding` | (7, 4) | (9, 6) |
| `item_spacing` | (8, 5) | (8, 6) |
| `scrollbar_size` | 12.0 | 16.0 |
| `button` / `hovered` / `active` | `mix(panel_alt, accent, 0.10 / 0.28 / 0.45)` | `tint`, `tint+0.16`, `tint+0.32` (tint 0.20) |
| `frame_bg` | `panel_alt` | `dock_well` |
| `child_bg` | transparent | `panel` |
| `header` / hovered / active | `focus @ 0.28 / 0.42 / 0.58` | `selection`, `accent @ 0.28`, `focus @ 0.35` |

orbital also has fonts: `FONT_MONO` 16 px, `FONT_MONO_SMALL` 13 px, `FONT_TITLE`
22 px (all Inconsolata-Medium + FA icons) vs pptmstr's one 16 px face with sizes
pushed (`push_font(None, px)`), which is the ImGui 1.92 way.

orbital pieces the coordinator doc lists as worth sharing (**not in this task**):
key/value row `orbital/ui/detail.py:_row(label, value, colour=None)`; log console
`orbital/ui/log_panel.py`; clipped sortable table `orbital/ui/tracker_list.py`.

### 3.6 The proposed imfeel `Palette` roles (*proposal*, for the theme task)

`name, display_name, is_dark, bg, panel, panel_alt, well, dock_well, border,
selection, text, text_dim, hint, dialog_hint, text_strong, accent, focus, warn,
danger, ok, diff_add, diff_remove, diff_context, syntax_keyword (= pptmstr
state_supervising), syntax_string (= state_running), syntax_number (=
state_rate_limited), syntax_function (= state_calling_tool), button_tint`.
Colours as RGBA float tuples with `to_imvec4()` / `to_u32()` helpers (pptmstr's
`Color` precomputes both and says why: lookups are on the per-frame path).

### 3.7 `STATE_LABEL` (listed because the task names it; **out of scope**)

`theme.py:STATE_LABEL`: spawning "spawning", thinking "thinking", calling_tool
"calling", awaiting_approval "REVIEW", running_tool "running", awaiting_input
"YOUR TURN", supervising "supervising", done "done", failed "failed", cancelled
"cancelled", rate_limited "limited". The **principle** is in scope, not the table:
"hue is never the only channel" (`theme.py` module docstring, design 6.1): a
signal carries a glyph and a label beside its colour, because `high_contrast`
collapses hues and colour-deficient operators lose them. Reflect this in `notice`
(its `LOUD` tone adds a band and bar) and in the list's selected row (edge bar).

---

## 4. Buttons

### 4.1 `button` (regular)

Source: there is no pptmstr `button` function; it is `imgui.button` under
`apply_style` (colours/metrics in 3.3).

| property | value |
|---|---|
| height | font 16 + `2 x frame_padding.y` 6 = **28 px** (1.75 em) |
| width | label width + `2 x frame_padding.x` 9 = + 18 px, or an explicit width |
| padding / rounding | (9, 6) = (0.5625, 0.375) em; 5 px = 0.3125 em |
| colours | `button` / `button_hovered` / `button_active` from `button_tint` (3.3); no border except `high_contrast` (`frame_border_size` 1) |
| disabled | `imgui.begin_disabled()` (style alpha); same call everywhere (`command_view._first_press`) |
| focus ring | `nav_cursor` = `focus` (only drawn with nav on; not enabled) |
| form widths | primary **110 px** (`launcher.py:4560`, `resume_form.py:1505`, `charter_form.py:252`, `pause_form.py:302`, `link_form.py:456`, `brief_pane.py:247`), secondary **90 px** (`cancel`, `close`: `launcher.py`, `resume_form.py`, `charter_form.py`, `pause_form.py`, `link_form.py`, `settings_dialog.py:1137`, `widgets.py:help_mark`) |
| imfeel | `BUTTON_WIDTH_PRIMARY_EMS = 6.875`, `BUTTON_WIDTH_SECONDARY_EMS = 5.625`, `BUTTON_FRAME_PADDING_EMS = (0.5625, 0.375)`, `BUTTON_ROUNDING_EMS = 0.3125` |

### 4.2 `small_button`, `small_button_width`, `small_button_line`

Source: `ui/widgets.py:small_button`, `_on_the_line`, `small_button_width`,
`small_button_line`. "The pane-row button: a copy, 'N earlier lines', a filter
chip, a card's action." (49 call sites). The operator's variant D
(`planning/2026-10-15-ui-style-probe.md`, per the source comment; file not read).

| property | value | em | source |
|---|---|---|---|
| text size | **14 px** pushed (`push_font(None, 14.0)`) | 0.875 | `SMALL_BUTTON_TEXT_PX` |
| `frame_padding` | **(8, 4)** | (0.5, 0.25) | `SMALL_BUTTON_PADDING` |
| `frame_rounding` | **5.0** | 0.3125 | `SMALL_BUTTON_ROUNDING` |
| height @16 | 14 + 2x4 = **22 px** | 1.375 | `widgets.py` comment |
| width | `calc_text_size(text, 14 px).x + 2 x 8` | | `small_button_width` |
| colours | same `button*` as `button` | | |

Why a replacement: `imgui.small_button` forces `frame_padding.y = 0`, so no style
value can give it room. Behaviour (all of it is convention, keep):

- Drawn as `button_ex(label, ImVec2(0,0), ButtonFlagsPrivate_.align_text_base_line)`
  under pushed font size, `frame_padding`, `frame_rounding`; everything popped
  before return (`pop_style_var(2)`, `pop_font()`). Same label => same id; returns
  true the frame it is clicked; `begin_disabled` applies as to any button.
- **Baseline alignment** (`_on_the_line`): `lift = line_ascent - small_ascent`
  (the 16 px face's ascent minus the 14 px face's); `dc.curr_line_text_base_offset
  += lift` for this one button, then
  `dc.prev_line_text_base_offset = max(held, frame_padding.y - lift)` afterwards
  so text after the button meets its label. **`frame_padding.y` there is the
  *pushed* one, 4 px, not the dock's 6**: `_on_the_line` runs inside
  `small_button`'s `try`, before `pop_style_var(2)` (`ui/widgets.py`: the
  `finally` of `_on_the_line` is called from the `try` of `small_button`), so
  `imgui.get_style().frame_padding.y` still reads `SMALL_BUTTON_PADDING[1]`.
  Measured in imfeel's port: text after a `small_button` lands 3.02 px down =
  4 - lift (an earlier version of this sentence said 6; corrected by task
  `if-docs2`, which verified it against the source). The flag only moves a
  button *down*.
- `small_button_line()`: begins a text line a `small_button` will end:
  `down = max(0, SMALL_BUTTON_PADDING[1] - lift)` (`4 - lift`), sets
  `dc.curr_line_text_base_offset = max(current, down)`, returns `down`. "What
  `align_text_to_frame_padding` is to a framed widget, at this button's padding."

### 4.3 `safe_button` (activates only on mouse release)

Source: `ui/command_view.py:_clicked`:

```python
def _clicked(label: str) -> bool:
    return bool(imgui.button(label)) and bool(imgui.is_mouse_released(imgui.MouseButton_.left))
```

Convention (`command_view` module docstring, "No key acts"): "Dear ImGui's keyboard
navigation activates a focused button on Space and on Enter, so every button here
answers a mouse release only." `imgui.button` is also true on the frame nav
activates it, "the mouse was not released on that frame". Used for every
dangerous action (Approve/Run, Edit, Cancel edit, second-press confirms).
Around it pptmstr adds `command_view` arming rules that are **not** the component:
`ARM_DELAY_S` (double-click guard), `CONFIRM_FOR_S` (second press expires),
`begin_disabled` until ready (`_first_press`, `_second_press`). *imfeel's
`safe_button` is exactly `_clicked` plus `palette=`/`disabled=`.* The arming
timers are an app-level policy (out of scope; mention in a docstring).
Same look as `button` (it *is* `imgui.button`); `MOUSE_ONLY` caption text
accompanies them in pptmstr (`imgui.text_colored(P.text_dim.vec4, MOUSE_ONLY)`,
`command_view.py:~1792`; string not read).

---

## 5. Other components

### 5.1 `link`

Source: `ui/widgets.py:link`, `link_width`, `_LINK_UNDERLINE_DESCENT`;
`theme.py:LinkInks`, `link_inks` (3.4).

| property | value |
|---|---|
| signature | `link(label, *, inks=None, ident=None) -> bool` (`ident` = id string where it is not the label) |
| ink | `inks.rest` / `hovered` / `pressed` / `disabled` (3.4) |
| underline | own ink, 1 px, at `box.max.y + floor(descent * 0.2)`; **none when disabled** |
| hover cursor | `MouseCursor_.hand`, not when disabled |
| box | `calc_text_size(label, hide_after_double_hash=True)`; at `cursor_pos + curr_line_text_base_offset`; `item_size(size, 0.0)`; no padding |
| id | `get_id(label if ident is None else ident)`; shown text = `label.split("##", 1)[0]` |
| disabled | under `begin_disabled`: returns **False**, drawn in `inks.disabled`, no underline, no hand; drawn in that ink *not* at the style alpha ("`text_link` has the alpha applied twice, 0.36, and nothing of it reads") |
| returns | `pressed and not disabled` |
| width | `link_width(label) = calc_text_size(label, None, True).x` |
| internals | `imgui.internal` (`item_size`, `item_add`, `button_behavior`, `render_nav_cursor`) |

### 5.2 `section`

Source: `ui/widgets.py:section(label)`. "A dim heading with a rule above it." Shared
so DETAIL and BOARD divide themselves identically.

| step | call |
|---|---|
| 1 | `imgui.spacing()` |
| 2 | `imgui.separator()` (colour `P.border`) |
| 3 | `imgui.text_colored(P.text_dim.vec4, label)` |
| 4 | `imgui.spacing()` |

At px@16 each `spacing()` is `item_spacing.y` = 6 px (the call `dummy(0,0)` after
an item spacing). No other metric.

### 5.3 `help_mark` and the explanation popup

Source: `ui/widgets.py:help_mark`, `help_mark_width`, `help_showing`, `Help`,
`HELP_MARK`, `_HELP_TAG`, `_HELP_WIDTH`, `_HELP_FLOOR`.

| property | value |
|---|---|
| mark text | `HELP_MARK = "(?)"`, drawn with `link(f"(?)##{mark}")` after `same_line()` |
| signature | `help_mark(mark, title, paragraphs) -> bool` (True while the modal is up); `mark` unique within the window |
| popup id | `f"{title}###help:{mark}"` (`###` keeps id apart from title) |
| opened by | a press on the mark only ("nothing but a press of this button puts a paragraph in front of an operator") |
| window | `begin_popup_modal(name, None, WindowFlags_.always_auto_resize | WindowFlags_.no_move)` |
| width | `min(_HELP_WIDTH = 560.0, work_size.x)` set with `set_next_window_size_constraints((w,0),(w, work_size.y))` |
| position | centre of the work area **every frame**, pivot `(0.5, 0.5)`, `Cond_.always` (the window is fitted a frame after it appears) |
| style | `with dialog_style():` (5.5) |
| body | `begin_dialog_body("##explanation", footer, _HELP_FLOOR = 120.0)`; `push_text_wrap_pos(0.0)`; paragraphs through `author_text(paragraph)` in `P.text`, `dialog_field()` (0.75 em) between; `pop_text_wrap_pos`; `end_child` |
| footer | `2 * _px(_DIALOG_GROUP_EMS) + style.separator_size + frame_height_with_spacing` |
| button | `dialog_group()` then `imgui.button("close", ImVec2(90.0, 0.0))` |
| Escape | `is_key_pressed(Key.escape, False)` closes (`close_current_popup`) |
| nested | opened inside a dialog's popup: ImGui stacks it; closing returns to the dialog |
| caller rule | `help_showing()` (walks `open_popup_stack`, finds a window whose name contains `###help:`) so the dialog under it does **not** also read Escape on the same frame |
| width of mark | `help_mark_width() = link_width("(?)") + item_spacing.x` |
| `author_text(text)` | replaces U+0000 with `"<NUL>"` and lone surrogates with a visible escape, because the binding raises `TypeError` on a lone surrogate |

### 5.4 `begin_context_menu`

Source: `ui/widgets.py:begin_context_menu`, `log_hovered`.

```python
def begin_context_menu(ident: str) -> bool:
    if imgui.is_mouse_released(imgui.MouseButton_.right) and log_hovered():
        imgui.open_popup(ident, imgui.PopupFlags_.mouse_button_right)
    return imgui.begin_popup(ident)
```

`log_hovered()` = `is_window_hovered(HoveredFlags_.child_windows | HoveredFlags_.allow_when_blocked_by_popup)`.
Convention: **right-click anywhere over the current window, children included**
(ImGui's own `begin_popup_context_window` opens only over the window itself),
opens on **release** (as ImGui's do), and **a second menu opens in one gesture**
over an open menu. Caller calls `imgui.end_popup()` when it returns True.

### 5.5 Dialog style and helpers

Source: `ui/widgets.py:dialog_style`, `dialog_caption`, `dialog_field`,
`dialog_group`, `_advance_to`, `dialog_body_room`, `begin_dialog_body`, `_px`;
`theme.py:dialog_colors`.

`dialog_style()` is a context manager (so every way out pops what it pushed;
"a push left on the stack is an assertion"), entered **before**
`begin_popup_modal` (a window reads its padding when it begins), left after
`end_popup`.

| style var | ems (x, y) | px@16 | source |
|---|---|---|---|
| `item_spacing` | (0.625, 0.5) | (10, 8) | `DIALOG_ITEM_SPACING_EMS` |
| `frame_padding` | (0.625, 0.375) | (10, 6) | `DIALOG_FRAME_PADDING_EMS` |
| `item_inner_spacing` | (0.5, 0.375) | (8, 6) | `DIALOG_INNER_SPACING_EMS` |
| `window_padding` | (1.0, 0.75) | (16, 12) | `DIALOG_WINDOW_PADDING_EMS` |

Each pushed as `ImVec2(_px(x), _px(y))`, `_px(e) = round(e * font_size)`. Vertical
gaps (`_advance_to(gap)`; wider = a `dummy` of the difference, narrower = move the
cursor back):

| helper | ems | px@16 |
|---|---|---|
| `dialog_caption()` (line under the control it describes) | 0.1875 | 3 |
| `dialog_field()` (new field in a group) | 0.75 | 12 |
| `dialog_group(rule=True)` (rule between groups): gap, then `separator()` with `item_spacing.y` pushed to 0, then `dummy(0, gap)` | 0.75 each side | 12 |
| `dialog_group(rule=False)` | 0.75 once | 12 |

Widths (px, **not** ems in pptmstr; I9): `DIALOG_WIDTH = 620.0`,
`DIALOG_FIELD_WIDTH = 240.0`, `DIALOG_LABEL_COLUMN = 92.0`. *imfeel proposal in
ems:* 38.75, 15.0, 5.75.

`dialog_colors()` (built once per palette, pushed after the style vars):

| slot | colour |
|---|---|
| `child_bg` | `(0,0,0,0)` (a scrolling body is not a second surface) |
| `scrollbar_bg` | `(0,0,0,0)` (no track in a modal) |
| `frame_bg` | `P.well` |
| `frame_bg_hovered` | `mixed(well, accent, 0.18)` (opaque) |
| `frame_bg_active` | `mixed(well, accent, 0.28)` (opaque) |

Buttons are left as the docks draw them. *Computed* dark: hovered `243B49`, active
`294B5D`; light `D3E5EE` / `BBD6E4`; high_contrast `00292E` / `004047`.

`dialog_body_room(work_height, top, padding, footer, floor) = max(floor, work_height - top - padding - footer)`.

`begin_dialog_body(body_id, footer, floor, area_height=None)`: a child
`ChildFlags_.auto_resize_y`, `ImVec2(0,0)`, with
`set_next_window_size_constraints((0,0), (FLT_MAX, room))` where
`room = dialog_body_room(height - 2*display_safe_area_padding.y, cursor_pos.y,
window_padding.y, footer or (frame_height_with_spacing + item_spacing.y), floor)`
and `height = viewport.work_size.y` (or `area_height`). "Measured on Dear ImGui
1.92.8: 694 of a 700-pixel area": bound to the whole area, the window scrolls by
the safe-area margin. Buttons are items of the window, drawn after `end_child`, so
they stay on screen.

### 5.6 `notice`

Source: `ui/widgets.py:notice`, `_loud`, `Notice`, `Tone`, `Help`,
`_LOUD_BAR`, `_LOUD_FILL`, `ellipsis`, `ellipsis_by`, `path_tail`.

`Notice(line, tone=Tone.QUIET, help=None)` frozen value. **One row whatever the
line holds**: cut with an ellipsis to `room = content_region_avail.x -
help_mark_width()` (when it has help); what does not fit is behind the mark.

| `Tone` | draw |
|---|---|
| `QUIET` ("a caption: dim") | `imgui.text_disabled(text)` (`text_dim`) |
| `WARN` ("not as the control above would lead an operator to expect") | `text_colored(P.warn, text)` |
| `DANGER` ("something did not happen, or cannot") | `text_colored(P.danger, text)` |
| `LOUD` ("the one line that is an alarm... for a session that will act without asking, and for nothing else") | see below |

`LOUD`: band the full window width, height = `get_text_line_height() +
2 x frame_padding.y`, filled `faded(P.danger, _LOUD_FILL = 0.18)` (**effectively
2/12 = 0.167**, section 3.4), a bar `_LOUD_BAR = 3.0` px wide at the leading edge in
`P.danger`, text `danger` at `origin + (3 + frame_padding.x, frame_padding.y)`, cut
to `room - inset - frame_padding.x`; mark on the text's baseline; cursor then
reset and a `dummy(width, height)` so the next item starts under the band.
Hue is not the only channel: the band is there on palettes whose alarm colour is
near their text colour.

`ellipsis(text, width_px)`: `flat_line(text)` (line breaks -> spaces) then, if wider
than `width_px`, **binary search** the longest prefix such that `prefix + "…"`
fits (glyph advances are non-negative so width is monotonic); returns `""` for
`width_px <= 0`. `path_tail(path, chars)`: keep the **end** (`"…/" + last
components`; the last component is kept whole).

### 5.7 `follow_tail` and `wheels_here`

Source: `ui/widgets.py:follow_tail(following) -> bool`, `wheels_here() -> bool`
(call sites: `detail.py:1248,1278`, `transcript_pane.py:2498,2506`).

`wheels_here()`: whether a vertical wheel now would scroll the **current window**.

1. `is_window_hovered(HoveredFlags_.child_windows)` else False.
2. Walk from `context.hovered_window` up `parent_window` until reaching the current
   window id. If any window on the way has `scroll_max.y > 0.0` and does **not**
   have `WindowFlags_.no_scroll_with_mouse`, return False (that child keeps the
   wheel). Else True. A child that cannot scroll hands the wheel to its parent
   (ImGui `FindBestWheelingWindow`).

`follow_tail(following)`: call **inside the scrolling window, after its content**;
caller owns the flag.

- `hovered = wheels_here(); wheel = io.mouse_wheel`.
- If `following`: if `hovered and wheel > 0.0` return **False** (disengage on an
  **upward wheel, not on scroll position**: `set_scroll_here_y` re-pins every
  frame, so no position test could notice the user leaving); else
  `imgui.set_scroll_here_y(1.0)` and return True.
- If not following: `most = get_scroll_max_y()`; return `most <= 0.0 or
  get_scroll_y() >= most - 1.0` (re-engage at the foot with **1 px tolerance**;
  a window with nothing to scroll counts as at its foot).

imscribe's own streaming views have a separate `follow_tail()` method
(`ui/typeset/views.py:892`, `Stream`); the two are independent.

### 5.8 Wheel and scrolling-related fixed values

- Transcript side margin: `transcript_pane.py:margin_px(text_px) = round(text_px / 2)`
  = 8 px@16 (about an en dash), pushed as `window_padding = (side, 0)`.
- `ChildFlags_.always_use_window_padding` for padded children
  (`transcript_pane.py`, `tool_block.py`).
- `views.py:_inner(wide) = max(80.0, wide - scrollbar_size)`; `_MIN_WIDTH_PX = 80.0`:
  a view's measure leaves room for a scrollbar whether or not one shows, "so the
  text is not broken again on the frame one appears" (supports I3).

### 5.9 `multiline_input`

Source: `ui/widgets.py:multiline_input`, `CTRL_ENTER_SUBMITS`, `Revert`.

| property | value |
|---|---|
| signature | `multiline_input(label, value, size, *, wrap, flags=0, reload=False, revert=None) -> (submitted, value)` |
| wrap | `wrap=True` adds `InputTextFlags_.word_wrap`. ImGui asserts `word_wrap` is multiline-only |
| submit | `CTRL_ENTER_SUBMITS = int(InputTextFlags_.enter_returns_true)`: **Ctrl+Enter sends, Enter breaks the line** ("one flag, not two": ImGui already treats Ctrl+Enter as the validation chord; `ctrl_enter_for_new_line` would *invert* it). Result[0] is then true on Ctrl+Enter only; callers store the returned value **unconditionally** |
| reload | `reload=True` puts `value` into the active state's buffer (`get_input_text_state(id).reload_user_buf_and_move_to_end()`), caret at end, box stays active |
| revert | with a `Revert` object, Escape returns the reloaded text instead of ImGui's own revert text (measured on 1.92.9); baseline dropped on every inactive frame and on the frame of activation |
| box size | session composer `ImVec2(right - cursor_screen_x, 80)` (**80 px = 5 em**; `compose.py:draw_conversation`) |
| hint line | `imgui.text_disabled("Ctrl+Enter sends, Enter for a new line")` under the box (`compose.py`) |
| tab | **`allow_tab_input` only in `compose.py:reply_box`**; other callers do not pass it (inconsistency, section 1 note) |
| hint colour | wrap in `hint_colour` (3.2) when `input_text_with_hint` is used |

*imfeel default (proposal):* `flags = allow_tab_input | enter_returns_true`,
`wrap=True`, height 5 em, the same caption. `allow_tab_input` adopted because the
only caller that decides the question (`reply_box`) sets it and the omission
elsewhere is not argued in the source; **unverified**, flag it for the operator.

`wants_send(submitted, clicked, draft) = (submitted or clicked) and bool(draft.strip())`
(`compose.py`): never send whitespace-only.

---

## 6. imscribe default rendering as pptmstr configures it

Source: package `ui/typeset/` ("the one place pptmstr meets imscribe"): `roles.py`
(policy, **no library import**), `themes.py` (role -> imscribe `Theme` and
`Palette`), `gate.py` (fonts, availability, reader rules), `views.py` (views,
links, formulas), `syntax.py` (token inks).

### 6.1 Faces, fonts, load order

| item | value | source |
|---|---|---|
| UI font | Inconsolata Medium 16 px + FontAwesome 6, `Fonts[0]` | `theme.py:load_fonts` |
| text library fonts | loaded **after** the UI font, at the end of `hello_imgui`'s `load_additional_fonts`, only behind a body face that loaded | `gate.py:load_application_fonts`, `load_fonts` |
| proportional family (the `PROPORTIONAL` slot) | **Roboto** (imscribe's four: regular, bold, italic, bold italic); alternative `droid` = `DroidSans.ttf` from the bundle for upright text only | `roles.py:DEFAULT_PROPORTIONAL = "roboto"`, `PROPORTIONALS` |
| monospace family (the `MONOSPACE` slot) | **Inconsolata** (the only monospace shipped); bold = the vendored `Inconsolata-Bold.ttf` registered as `Face.CODE_BOLD` | `gate.py:_register` |
| imscribe `Face` members used | `PROSE`, `PROSE_BOLD`, `PROSE_ITALIC`, `PROSE_BOLD_ITALIC`, `CODE`, `CODE_BOLD` (+ `MATH`, loaded only if asked) | `views.py:_WEIGHT_FACE`, `_MONO_FACE` |
| loaded regardless of the setting | yes (paid at launch: 21 ms measured under Xvfb+llvmpipe) | `gate.py` module docstring |
| call order inside the callback | `theme.load_fonts()` then `typeset.load_fonts(bold)` | `load_application_fonts` |
| imscribe API | `imscribe.register_font(face, path)`, `registered_fonts()`, `imscribe.typesetter.load_fonts()`, `ready()`, `font(face)`; `imscribe.ui.fonts.load_faces()` is imscribe's own host helper (not what pptmstr calls) | `gate.py`, `imscribe/ui/fonts.py` |

### 6.2 Sizes and leading

| role | default slot | step (px over body) | `LEADING` (multiple of the role's px height) | pitch @16 |
|---|---|---|---|---|
| `PROSE` | proportional | 0 | 17/16 = 1.0625 | 17 |
| `HEADING` | proportional | 0 | 1.0 (of each heading level's own size) | per level |
| `INLINE_CODE` | monospace | 0 | none (no line of its own) | |
| `CODE_BLOCK` | monospace | 0 | 17/16 | 17 |
| `DIFF` | monospace | 0 | 18/16 = 1.125 | 18 |
| `LITERAL` | monospace | 0 | 17/16 (set a line of the role's px height: `literal_line`) | 16 (17 if `tall % 4 == 2`) |
| `ARGUMENT` | monospace | 0 | 17/16 | |
| `TABLE` | proportional | 0 | 17/16 | 17 |
| `LABEL` | proportional | 0 | none (ImGui's line) | |

Source: `roles.py:DEFAULTS`, `SLOTS`, `LEADING`, `STEPS = (-2,-1,0,1,2,3,4)`,
`SCALES = (0.875, 1.0, 1.125, 1.25)` (14, 16, 18, 20 px at 16), `BODY_PX = 16.0`.
`px(role) = max(1, body_px + step)`; `pitch(role) = max(1, half_up(px * LEADING))`;
`body_px = live UI font size x scale` (half-up). `half_up = floor(x + 0.5)` (ImGui's
`IM_ROUND`, not Python's `round`). "Inline code at step 0 is Inconsolata at the
chrome's own pixel height inside prose of the same height."

Role meanings (`roles.py:Role`): PROSE = paragraphs, lists, quotes; HEADING = six
levels; INLINE_CODE; CODE_BLOCK = fenced; DIFF; LITERAL = non-markdown tool
text; ARGUMENT; TABLE; LABEL = a native ImGui line in a typeset face
(`views.label`, `views.font`). `ROLE_LABELS` give the settings names
("Prose", "Headings", "Inline code", "Code blocks", "Diffs", "Tool output",
"Arguments", "Tables", "Row titles"). Operators can pick slot (where offered,
`SLOTS`) and a step per role; imfeel's default is the table above.

### 6.3 Heading scale (`themes.py:HEADINGS`)

`(level, size as multiple of the heading role px, space above in ems of its own
size, space below)`; sizes are whole pixel heights at a 16 px body ("ImGui bakes at
a whole pixel"). Below level 3 the size is the body's; levels are told apart by face.

| level | multiple | px@16 | above | below | face (proportional heading) |
|---|---|---|---|---|---|
| 1 | 22/16 = 1.375 | 22 | 0.70 | 0.30 | `PROSE_BOLD` |
| 2 | 19/16 = 1.1875 | 19 | 0.70 | 0.30 | `PROSE_BOLD` |
| 3 | 17/16 = 1.0625 | 17 | 0.60 | 0.25 | `PROSE_BOLD` |
| 4 | 1.00 | 16 | 0.50 | 0.20 | `PROSE_BOLD` |
| 5 | 1.00 | 16 | 0.50 | 0.20 | `PROSE_BOLD_ITALIC` |
| 6 | 1.00 | 16 | 0.50 | 0.20 | `PROSE_ITALIC` |

(`themes.py:_HEADING_FACES = {5: "PROSE_BOLD_ITALIC", 6: "PROSE_ITALIC"}`; a
monospace heading uses `CODE_BOLD` for levels < 6, else `CODE`.) The library's own
scale is 1.25 a level (31 px over 16), "a title page in a pane 400 px wide": pptmstr
overrides it. Heading pitch = `pitch(HEADING, tall)` = `half_up(tall * 1.0)`.
Block gaps: `_PARAGRAPH_GAP_EM = 0.45` (paragraph `space_below = round(em x 0.45)`),
`_CODE_GAP_EM = 0.40` (code block above and below; table above 0.40, below 0.45),
where `em` = the paragraph's `font.size`.

### 6.4 The theme build (`themes.py:_build`)

- `Theme.at_pixel_height(px(PROSE), faces=_faces(prose.slot), align=Align.LEFT,
  spacing=Spacing.FRENCH)`. (imscribe's defaults are `Align.JUSTIFY` and
  `Spacing.EXTRA_SPACE_ONLY`: **pptmstr overrides both**; so must imfeel.)
- Paragraph, bullet item, ordered item, quote, rule: `_sized(..., px(PROSE), pitch(PROSE))`.
- Fenced code at **its own role's px** (`px(CODE_BLOCK)`, face `Face.CODE`) "sized in
  ems of proportional prose it would come out shorter than the chrome beside it".
- Table cell face `CODE` if the TABLE slot is monospace else `PROSE`, at
  `px(TABLE)`/`pitch(TABLE)`.
- Final theme face table is the **proportional** one whatever prose is set in
  ("a code span in a proportional block is then the monospace"):
  `Faces(code_bold=CODE_BOLD if bold file registered else CODE)`;
  all-mono: `Faces.mono(bold=...)`. Without a bold monospace, "the weight is given
  up and the columns kept".
- `_sized(style, face, tall, pitch)`: `size = sp_from_px(em_size_for_pixel_height(face, tall))`,
  `leading = sp_from_px(pitch)`.
- Not taken from a role: inline code size (request P11), a taller glyph makes a
  taller line (P13). Diffs and literal text have their own builders
  (`diff_theme`, `literal_style`); **imfeel needs `document_theme` only**.

### 6.5 Palette mapping (`themes.py:build_palette`, `syntax.py` / `build_syntax_inks`)

`imscribe.Palette` fields from pptmstr roles. Constants:
`_SELECTION_ALPHA = 0.35`, `_FILL_ALPHA = 0.10`, `_EMPHASIS_ALPHA = 0.20`,
`_HEADER_FILL_ALPHA = 0.10`; `_alpha(colour, a) = (u32 & 0x00FFFFFF) | (round(a*255) << 24)`.

| imscribe `Palette` | value |
|---|---|
| `page` | `P.panel` |
| `ink` | `P.text` |
| `rule` | `P.border` |
| `highlight` (selection) | `P.focus` at alpha 0.35 |
| `link` | `P.accent` (only in a view that has a handler when made) |
| role inks: `HEADING_1..6` | `P.accent` |
| `QUOTE` | `P.text_dim` |
| `CODE` | `P.diff_context` |
| `DiffPalette.add / remove / context / meta` | `diff_add / diff_remove / diff_context / text` |
| `add_fill`, `remove_fill` | `diff_add`, `diff_remove` at 0.10 |
| `add_emphasis`, `remove_emphasis` | same at 0.20 |
| `gutter` | `P.text` (a `+`/`-` that tells add from remove without hue) |
| `header`, `current` | `P.accent` |
| `header_fill` | `P.accent` at 0.10 |
| `warning` | `P.warn` |

`ink=` override (`themes.palette(ink)`): every block in one colour; links, rules
and diff colours stay.

Syntax inks (`themes.py:build_syntax_inks`, `SyntaxInks`):
`keyword = state_supervising`, `string = state_running`, `comment = text_dim`,
`number = state_rate_limited`, `function = state_calling_tool`,
`operator = text_strong`, `default = text`; `add`, `remove`, `heading` =
`_reading(diff_add / diff_remove / state_supervising)` i.e. the role colour or the
least 50-step move toward `text` that reaches `DIFF_TOKEN_FLOOR = 4.5`:1 on
`panel`. imfeel names the four borrowed roles `syntax_*` (3.6) so the *state*
roles stay out of scope.

### 6.6 Links, selection and rest (views.py)

- **A click on a link is followed** by `on_link` or the process handler
  `follow_links(handler, refusal=)`. A link is inked in the palette link ink
  only in a view that has a handler when the view is made (changing handler moves
  the epoch and views are rebuilt). A refusal shows its reason in a tooltip.
- Bare `http(s)://` addresses become links; a link's destination is written after
  its text; HTML/entities/images are shown as written (the markdown reader is told
  to hide nothing: `gate.py:_reader`, six parser changes on imscribe's *private*
  `markdown_rules._parser`). **Not for imfeel to copy**: it patches a private
  parser object because imscribe has no supported hook (request P7 of
  `HANDOFF-advtext.md`, "accepted and not built"). Put in FOR-COORDINATOR.
- Selection + copy, find, wrapping are the library's; each run of consecutive
  markdown parts is one `imscribe.TypesetView`. Text that is not markdown is
  drawn by ImGui in the chrome's font at the role's px. A selection stops at a
  native part's edge.
- Document measure: `_width = max(80.0, int(avail.x))` whole pixels.
  `height_cap` puts an over-tall document in a child of that height with
  `WindowFlags_.horizontal_scrollbar` (`views._capped`), measure
  `wide - scrollbar_size`.
- Formulas (```` ```math ````): `FORMULA_SCALE = 2.0`, `FORMULA_LINES = 5.0`,
  `FORMULA_AIR = 0.5`, `FORMULA_AIR_PER_SCALE = 0.25`; `$...$` in prose is **text**.
  A ```` ```mermaid ```` fence is a figure once settled (`figure_host.py`, needs
  a render process): **out of scope for imfeel's first cut** (note only).
  **Round two supersedes this for imfeel** (section 11.3): imfeel adopts those four numbers
  and reads `$...$` as an inline formula too, because the operator asked for formulas to
  render (it reported that the LaTeX did not seem to be rendering). Mermaid stays code.
- Label helpers: `views.label(text, *, weight=Weight.BOLD, colour=None, size=None)`;
  `views.font(weight, size)` context pushes `imfont(weight)` at
  `pushed(px(LABEL) if size is None else size)`. "A native line has one font and
  no fallback": keep characters the prose face lacks out of such a line.

### 6.7 What imfeel's `imscribe default rendering` page must print

Faces (`PROSE`=Roboto, `CODE`=Inconsolata, `CODE_BOLD`=Inconsolata Bold), body px
(16), the role table (6.2), heading table (6.3), `Align.LEFT` + `Spacing.FRENCH`,
the palette map (6.5), plus one sample document containing: h1..h6, paragraph,
bullet and ordered list, quote, inline code, fenced code with and without a
language, table, a link, a bare URL, a `math` fence (if `ui` can draw it), a
`mermaid` fence (shown as code if no renderer).

*As built in round one (verified in a screenshot of the demo's `rendering` window; **the
`math` part is superseded by round two, section 11.3: the `math` fence is now typeset**):* imscribe, which
imfeel gave no formula reader or figure renderer in round one, set the `math` and `mermaid`
fences as code blocks, and does **not** link a bare `http(s)://` address (pptmstr patches
a private parser for that; imfeel does not copy it). The sample prints both as such and
says so. A link is inked in the palette's link ink only because the view is made with an
`on_link` handler (the demo's records the target and opens nothing).

---

## 7. Lists and rows (*proposal built on I4*)

No pptmstr `list` exists; there are two row styles (I4). Values to lift:

| property | value | source |
|---|---|---|
| row height | **1.75 em** (28 px@16) | `inbox.py` row = `line_h + 6.0` where `line_h = get_text_line_height_with_spacing()` = 22; equals button height |
| hover | `header_hovered` = accent @ 0.28 (from `apply_style`) *(pptmstr draw-list rows use `P.panel_alt`)* | `rail.py:1180`, `inbox.py:1321` |
| selected fill | `header` = `P.selection` | `apply_style` |
| selected mark | **3 px edge bar** in `P.focus` at the leading edge | `rail.py:1186`, `inbox.py:893,1324` |
| selected outline | 2 px `P.focus` rect (draw-list rows; `1 px P.border` when not selected on the rail card) | `rail.py:1181-1185`; **not adopted** for list rows (fill + bar suffice) |
| "focus is an outline and an edge bar, never a fill" | rail comment: a fill `selection` makes the colours that sit on it lose figure/ground in `high_contrast` | `rail.py:1160-1175` |
| text indent | glyph column `_X_GLYPH` then `indent(10.0)` (`inbox.py`) | not adopted |
| keyboard | Up/Down/PageUp/PageDown/Home/End, Shift extends (I1) | proposal |
| selection model | `imgui.begin_multi_select` + `MultiSelectFlags_.box_select1d` | spec task `list` |
| activation (round three) | double-click on a row, or Enter on the cursor row, calls `on_activate(index)` | imfeel's own; see 12.1 |

**Conflict to resolve in `list`:** the rail comment says a *fill* on the focused
row hurts legibility in `high_contrast` because rows carry saturated state
colours. imfeel's list rows carry no state colours, so the fill is safe; if a
consumer puts colour on rows, the edge bar remains the focus channel. Record it.

---

## 8. Escape and shortcuts (*proposal built on I5; sources are the 26 sites*)

Existing conventions to keep, each argued in its source:

- Escape closes a popup **or reverts a text field**, not both: ImGui reverts an
  active input; `compose.py:reply_box` and `widgets.multiline_input` handle the
  reload case (5.9).
- **Keyboard navigation is off, so a key is read by whoever asks
  `is_key_pressed`**, and the Escape that closes an explanation would close the
  dialog under it the same frame (`widgets.help_showing` docstring). imfeel's
  `escape_closes()` must therefore resolve **topmost popup only** (I5).
- Copy: Ctrl+C (and Ctrl+A) are the imscribe view's, "for the view that owns the
  selection and no text input" (`imscribe typeset_diff_view._handle_keys`:
  `io.want_text_input` false and `io.key_ctrl`). `shortcut()` must not steal them
  from a focused view.

No pptmstr numeric defaults here beyond `repeat=False` and the guards in I5.

---

## 9. Items the next tasks must settle (so no builder guesses)

1. Whether to vendor `Inconsolata-Bold.ttf` + `OFL.txt` (section 2).
2. Surfaces for `scrollbar_alphas` with/without `terminal_bg` (3.4).
3. orbital palette fill-ins (3.5): *proposal* only.
4. `allow_tab_input` default (5.9): unverified.
5. Row height 1.75 em and the fill-vs-bar rule (section 7): proposals.
6. Drag-edge numbers (I7): nothing to lift; choose and document.
7. `BUTTON_WIDTH_*` and dialog widths as ems (I2, 5.5): px-to-em conversions.
8. The coordinator doc names 5 of the "9" inconsistencies; row I9 is this survey's
   (section 1).
9. Not read in full: `planning/2026-10-15-ui-style-probe.md` (cited by comments
   as the origin of "variant D" and the 9x6/5 frame style), `ui/tool_block.py`,
   `ui/typeset/figure_host.py`, `diffs.py`, `find.py`, `syntax.py` beyond what
   `themes.py` imports of it. Values there are not in this file.

---

## 10. Status after implementation

Added by task `if-docs2`; states what the code and the board results show, nothing more.
The proposals in this file were implemented as follows (all in `src/imfeel/`, shown in the
demo); where imfeel differs from this document, the code is right and this says how.

| item here | what landed | difference from this text |
|---|---|---|
| I1 row keys (arrows, Page, Home/End, Shift) | `listview.list_view` | none; `j`/`k` not provided |
| I2 four button roles, ems widths | `widgets.button/small_button/link/safe_button`, `BUTTON_WIDTH_*_EMS` | `button`/`small_button` now also push `Col_.text` = `palette.text` (found by the demo: an explicit light `palette=` drew dark-style text on a light fill) |
| I3 scrollbar policy | `scroll.scroll_area` | size is `begin_child`'s px (0 fills), a layout extent, not a style value |
| I4 selectable rows, 1.75 em, bar | `listview.list_view` | no outline on the focused row; hover/selected fills are the style's `header_hovered` / `header` |
| I5 `escape_closes` | `shortcuts.escape_closes` | also takes the key for the rest of the frame (`set_key_owner`, lock this frame); `widgets.help_mark` still reads `is_key_pressed(Escape, False)` itself |
| I6 keyboard scrolling | `scroll.scroll_area` | Scope.WINDOW: hovered wins over focused |
| I7 drag-edge scroll | `scroll.edge_scroll` | the rule is imscribe's drag-edge rule copied (120 + 10 x distance px/s, max 1500, dt clamp 0.1), vertical only (*round two called its source the unmerged `fix/drag-edge-autoscroll` branch: it shipped in imscribe 0.3.0 as `imscribe.ui.autoscroll`, and imfeel still keeps its own copy*); `list_view` turns off Dear ImGui's own faster box-select scroll by default |
| I8 `notice` | `extras.notice` | LOUD fill is 2/12 (pptmstr's `faded` quantisation), not 0.18 |
| I9 ems | all constants in ems | `em()` rounds with Python's `round` (banker's at .5), as pptmstr's `_px` |
| section 3.4 scrollbar surfaces | `palette.scrollbar_surfaces` | `terminal_bg` dropped: dark is 0.09 / 0.55 (pptmstr 0.11 / 0.57) |
| section 3.5 orbital fill-ins | `palette._orbital` | exactly the proposal; `effects` not carried |
| section 5.9 `allow_tab_input` | `extras.multiline_input(allow_tab=True)` | adopted as a switch; still unverified against the operator's intent |
| section 9 item 1 vendor the bold font | `src/imfeel/assets/fonts/Inconsolata-Bold.ttf` + `OFL.txt` | vendored |

---

## 11. Round two: additions

Added by task `r2-docs` from the code at commit `4cc0858` and the board results of `r2-scroll-window`,
`r2-demo-panes`, `r2-math2`, `r2-values2`, `r2-combo`, `r2-exports`, `r2-demo-imscribe` and
`r2-demo-controls`. Where a value is imfeel's own choice and not pptmstr's it says so; nothing here
was looked at on a real display (every screenshot and display check is Xvfb under llvmpipe, input
injected through `io`).

### 11.1 `scroll_window()` (imfeel's, no pptmstr source)

`scroll.scroll_window(*, follow_tail=False, keys=True, drag_scroll=True) -> ScrollArea`, called **once at
the end of the body** of any window (a docked hello_imgui pane, a plain `imgui.begin` window). It runs the
same `_service` that `scroll_area` runs, on the current window, so the two cannot drift: Up/Down one text
line (`get_text_line_height_with_spacing`), PageUp/PageDown the inner height less
`PAGE_OVERLAP_LINES` (1) line, Home/End the ends, routed with `imgui.shortcut` when the window is hovered
(`wheels_here`) or focused, hovered winning; never navigation; a text field being typed in keeps its keys;
drag past the edge at `edge_scroll`'s rate (`EDGE_BASE_SPEED` 120 + `EDGE_GAIN` 10 per px, at most
`EDGE_MAX_SPEED` 1500, times `min(delta_time, EDGE_MAX_FRAME_S)` 0.1); optional follow-tail.
A nested `scroll_area` or imscribe view under the pointer that can scroll keeps its keys; one with nothing
to scroll hands them to the window. A vertical slider or combo (`values`) keeps Up/Down against the
window (the item owns the route).

- **A function, not a context manager** (DECISIONS, round two): a docked pane's `begin`/`end` belong to
  hello_imgui, and the work is all after the content.
- **`SCROLL_WINDOW_FLAGS`** (`WindowFlags_.always_vertical_scrollbar`, 16384) is the scrollbar policy of I3
  for a window. A window reads its flags in `begin`, before `scroll_window` can run, so the caller passes it
  (`DockableWindow.imgui_window_flags = SCROLL_WINDOW_FLAGS`, or `imgui.begin(name, None, flags | ...)`).
- A collapsed or clipped window (`skip_items`) is left alone and the returned `ScrollArea` has
  `visible == False`.
- The demo's every page window gets it from one place, `demo.app.draw_page`, and the flag from
  `build_runner`; `tests/test_demo.py` fails if a page window is drawn without it, docked or `--window`.

### 11.2 Window padding for `scroll_area` (closes the gap in FOR-COORDINATOR)

`scroll_area(..., padding=(x, y))`, **in ems** (I9; whole pixels through `fonts.em`), pushes
`StyleVar_.window_padding` around `begin_child` and sets `ChildFlags_.always_use_window_padding`, so a
borderless child has a margin either side of its content. Source: pptmstr `ui/transcript_pane.py:_begin_log`
pushes `window_padding = (margin_px(text_px), 0.0)` and passes `ChildFlags_.always_use_window_padding`
(`margin_px` is at `ui/transcript_pane.py:margin_px`); the scrollbar sits outside the padding, so with the
bar shown the right margin is between the text and the bar. `None` (default) is `begin_child` as it was.
**Does not fit `scroll_window`:** a window reads its padding in `begin`, before the body runs, and hello_imgui
has no per-window padding field on `DockableWindow`; a plain window can push `window_padding` around its
`begin`. Documented in `scroll_window`'s docstring.

### 11.3 Formulas on by default (supersedes 6.6's "`$...$` is text" and 6.7's "math as code")

Cited: pptmstr `ui/typeset/views.py` `FORMULA_SCALE = 2.0` (l.1533), `FORMULA_LINES = 5.0` (l.1541),
`FORMULA_AIR = 0.5` (l.1551), `FORMULA_AIR_PER_SCALE = 0.25` (l.1558), `_SCALE_STEPS = 8` (l.1583),
`formula_scale(size, measure)` (l.1591, same arithmetic) and `formula_style` (l.1566); read in this tree, the
numbers also in 6.6 above.

| imfeel | value | what |
|---|---|---|
| `fonts.FORMULA_SCALE` | 2.0 | a display formula's scale over its text |
| `fonts.FORMULA_LINES` | 5.0 | the most lines of its paragraph style a display formula may be tall; a taller one is stepped down |
| `fonts.FORMULA_AIR` | 0.5 | space above and below at scale 1, in lines |
| `fonts.FORMULA_AIR_PER_SCALE` | 0.25 | lines gained for each step of scale over 1 |
| `fonts.FORMULA_SCALE_STEPS` | 8 | the scale is rounded down to eighths, never below 1 |

`fonts.formula_scale((width, height, line), measure=None)` is pptmstr's arithmetic. `fonts.read_markdown(
source, theme, *, measure=None, reader=None, references=True)` is `parse_markdown(..., math=True)` on
`math_fences_as_display(source)` (a top-level ```` ```math ```` fence rewritten to a `$$` block line for line,
because imscribe's reader leaves a math fence as a code block), then each display formula's run scale and
style air set as pptmstr does. `$...$` **inline is on**, unlike pptmstr, where it is text (operator's request;
DECISIONS). `fonts.math_ready()` says the math face is in the atlas; `Fonts.math` records it. **Not copied:**
pptmstr's private-parser reader patches (FOR-COORDINATOR). Mermaid: **code**, neither imscribe nor imtypeset
has a renderer (pptmstr's is an optional extra and a render process). The formula scale is fixed when
`read_markdown` is called: a pane resized later keeps it (not demonstrated by a resize).
Measured (`scripts/display/formula.py`, real runner, Xvfb; figures from the `r2-math2` result, the script re-run by later tasks without a FAIL): a three-formula document is 135 px tall with
formulas read at scale 1 and 245 px at imfeel's scale 2 (110 px more than two lines), with 0 replaced
characters; set as code with the reader off it is 256 px.

### 11.4 Value controls (imfeel's choices; not pptmstr's)

`values.slider_float`, `slider_int`, `drag_float`, `drag_int`, `vslider_float`, `vslider_int` (imgui's
signature plus keyword-only `step=` and `wheel=`, returning `(changed, value)`), `combo`, and
`key_step(axis, *, wheel=False)`, the helper they call. The cause was verified: a hovered plain
`imgui.slider_float` ignores Left/Right with navigation off
(`tests/test_values.py::test_plain_imgui_slider_ignores_arrows_with_nav_off`; the real-runner script fails 6
of 8 checks with plain sliders).

| default | value | note |
|---|---|---|
| who gets the keys | the hovered control, else the last one clicked in the window (until a click elsewhere); hover wins; the window must be focused | state in the root window's storage, keyed by the item id |
| keys | Left/Right (Up/Down for a vertical slider or a combo; Right and Up raise; a combo's Down is the next item) | routed with `imgui.internal.shortcut` **owned by the item**, `route_global | route_over_focused`, repeat |
| slider step | `SLIDER_STEPS` = 100 per range (int: rounded, at least 1) | chosen: about a hundred taps end to end; imgui's own nav step would be 1000 |
| drag step | its `v_speed` (int: rounded, at least 1) | one pixel of dragging |
| Shift | `COARSE` = 10 steps | |
| Ctrl | `FINE` = 0.1 step (an int never below 1) | |
| clamp | to the range; an unbounded drag (`min >= max`) has no ends | |
| nothing steps | while a text field wants the keyboard, while the control is being dragged, while disabled | |
| wheel | `wheel=False`: a hovered control does not take the wheel; `wheel=True` steps by it (Shift x10, Ctrl x0.1) and **the enclosing window also scrolls** (Dear ImGui applies the wheel at `NewFrame`) | settled by the operator, DECISIONS |
| checkbox | not wrapped: a hovered checkbox ignores Space, Enter and the arrows with navigation off (measured) | Space not activating is `safe_button`'s policy |

The route is item-owned, not window-owned as `shortcuts.shortcut` is: a vertical slider in a `scroll_area` or
`scroll_window` takes Up/Down and the area does not also scroll
(`tests/test_values.py`, `tests/test_scroll_window.py`). Held-key repeat needs the route and not
`set_key_owner` (which persists on a held key). *Basis: measured headless and on the real runner under Xvfb;
the wheel limit is stated from Dear ImGui's frame order, only the headless wheel test ran.*

### 11.5 Combo colours: the audit and what changed (imfeel's, compared with pptmstr's)

The operator asked for the combo's colour selection to be looked at, without saying what was wrong. The audit measures every
pair with `palette.contrast_ratio` from what `apply_style` sets (`theme.combo_contrasts(palette)`, which
composites a translucent fill on the surface behind as Dear ImGui draws it); `scripts/combo_audit.py` prints
this table and exits non-zero on a pair under its floor. pptmstr's combos (settings dialog `begin_combo` +
`selectable`, launcher `imgui.combo`) use `Col_.header` / `header_hovered` with no bar and no popup border
(read, by the `r2-combo` builder; not run).

**Found (before the fixes):** a selected item against its popup was 1.12:1 in pptmstr light, 1.27 dark, 1.36
cyberpunk, 1.56 plain, 2.54 high contrast; selected against hovered was 1.01:1 in plain (orbital's derived
selection and the accent hover share a luminance), 1.31 light, 1.29 HC, 1.41 dark; Dear ImGui draws a
hovered selected item as hovered only, so the selected fill vanished under the pointer (a `list_view` row
survives that through its focus bar; a combo item had none); orbital's field fill (`dock_well = panel_alt`,
imfeel's round-one proposal) was 1.05:1 on a cyberpunk pane; the popup against its pane was 1.05 to 1.17
everywhere with no border. Informational, **not** fixed (pptmstr's own values): a held item against a hovered
one is 1.03 dark and 1.00 HC, told apart by hue only. Text on every fill is at least 4.5:1 (5.1 worst).

**Changed:** `palette.header_colours(p) -> HeaderColours(selected, hovered, active)`, used by
`theme.style_colours` for `Col_.header` / `_hovered` / `_active`: hovered `accent` at 0.28 and held `focus`
at 0.35 (pptmstr's, unchanged); selected is the palette's `selection` unchanged where it clears the floors,
otherwise the least 0.1% step of it toward `text` that does. So pptmstr dark, high contrast and cyberpunk are
byte-identical to before; **plain's selected fill goes `5C4D3A` to `695C4A`** (toward `text`). **pptmstr light's
goes `D3E2F7` to `C1D8EF`**: in a light theme (`is_dark` False) the step is toward `accent`, not `text`, for
the least fill that clears `SELECTED_FLOOR` and is still weaker than the hover on every surface (the
operator's answer to `dq-e965b5a8f8d3`, below; round two's first light value, `A5B1C3` toward `text`, was
judged too heavy). Because
it is the same `Col_.header`, a `list_view` selected row changes with it, which is what makes a selected combo
item and a selected row the same thing. `palette._orbital`: `dock_well` is `panel_alt` stepped toward `text`
until `FRAME_FLOOR` on `bg` and `panel` (cyberpunk `0F1720` to `151E27`). `values.combo(label, current, items,
flags=0, *, wheel=False, palette=None) -> (changed, index)` outlines its popup 1 px in `border` in every theme
(a style var around `begin_combo` only; the global `popup_border_size` stays 0, pptmstr's) and draws the 3 px
(`ROW_EDGE_BAR_EMS`) `focus` bar on the selected item, which survives the hover; `changed` is True only for a
**different** item (the settings dialog's convention; `imgui.combo` also reports a click on the current one).

Floors (imfeel's choice; **calibrated so pptmstr's dark theme passes, so "no worse than pptmstr" and not a
comfort guarantee**): `FRAME_FLOOR` 1.12, `SELECTED_FLOOR` 1.25, `HOVERED_FLOOR` 1.40, `APART_FLOOR` 1.25,
`TEXT_FLOOR` 4.5, `BAR_FLOOR` 3.0 (bar on the popup), `BAR_ON_FILL_FLOOR` 2.5 (bar on the selected fill; 2.5
and not 3 because plain's amber focus cannot reach 3 on a fill that must also stay off the blue hover: 2.84),
frame hovered 1.25, arrow button 1.1, popup border 1.3.

Audit (floor, then each theme; `-` is reported only):

| pair | floor | pptmstr | pptmstr_light | pptmstr_high_contrast | cyberpunk | plain |
|---|---|---|---|---|---|---|
| frame rest / window | 1.12 | 1.23 | 1.17 | 1.21 | 1.18 | 1.30 |
| frame rest / pane | 1.12 | 1.14 | 1.27 | 1.21 | 1.13 | 1.12 |
| frame hovered / worst surface | 1.25 | 1.41 | 1.28 | 1.36 | 1.41 | 1.33 |
| frame hovered / frame rest (not floored: its hue differs) | - | 1.15 | 1.02 | 1.13 | 1.19 | 1.03 |
| arrow button / frame | 1.10 | 1.43 | 1.53 | 1.42 | 1.14 | 1.13 |
| text / arrow button | 4.50 | 6.54 | 8.10 | 12.30 | 10.71 | 8.58 |
| text / frame | 4.50 | 9.35 | 12.38 | 17.40 | 12.21 | 9.67 |
| text / frame hovered | 4.50 | 7.47 | 11.23 | 15.45 | 9.37 | 8.19 |
| popup / window (the combo outlines its popup) | - | 1.17 | 1.07 | 1.10 | 1.10 | 1.26 |
| popup / pane (the combo outlines its popup) | - | 1.09 | 1.17 | 1.10 | 1.05 | 1.09 |
| popup border / popup | 1.30 | 1.32 | 1.42 | 19.03 | 1.41 | 1.42 |
| selected item / worst surface | 1.25 | 1.27 | 1.25 | 2.54 | 1.36 | 1.95 |
| hovered item / worst surface | 1.40 | 1.80 | 1.47 | 1.83 | 1.95 | 1.54 |
| held item / worst surface | 1.40 | 1.86 | 1.79 | 1.82 | 1.62 | 1.90 |
| selected item / hovered item (light: not floored, hover is the stronger) | 1.25 | 1.30 | 1.03 | 1.29 | 1.37 | 1.27 |
| held item / hovered item (not floored: its hue differs) | - | 1.03 | 1.21 | 1.00 | 1.20 | 1.24 |
| text / selected item | 4.50 | 7.72 | 10.74 | 7.50 | 9.64 | 5.11 |
| text / hovered item | 4.50 | 5.46 | 9.12 | 9.71 | 6.61 | 6.47 |
| text / held item | 4.50 | 5.29 | 7.52 | 9.94 | 8.07 | 5.24 |
| edge bar (focus) / popup | 3.00 | 5.75 | 6.12 | 7.79 | 5.49 | 5.55 |
| edge bar (focus) / selected item | 2.50 | 4.52 | 4.90 | 3.07 | 4.04 | 2.84 |

| selected fill | pptmstr | pptmstr_light | pptmstr_high_contrast | cyberpunk | plain |
|---|---|---|---|---|---|
| palette `selection` | `2B3550` | `D3E2F7` | `0050B3` | `4F1D3C` | `5C4D3A` |
| `header` after `header_colours` | `2B3550` | `C1D8EF` | `0050B3` | `4F1D3C` | `695C4A` |
| `selection` on the popup, before | 1.27 | 1.12 | 2.54 | 1.36 | 1.56 |
| a `list_view` selected row on its pane (same fill, same bar) | 1.38 | 1.46 | 2.80 | 1.43 | 2.13 |
| a hovered `list_view` row on its pane | 1.81 | 1.51 | 1.83 | 1.95 | 1.57 |

**pptmstr light's selected fill, `C1D8EF`** (`dq-e965b5a8f8d3`: take the lighter fill): 1.25:1 on a popup
(`EBEDF2`) and 1.46:1 on a pane (`FFFFFF`), text on it 10.7:1, the focus bar on it 4.9:1 (the audit rows above);
it is lighter than the hover (1.47 / 1.51 on the same grounds), so hover is the stronger state as in the dark
theme. **Not floored for a light theme: selected against hovered is 1.03 to 1.18, not `APART_FLOOR` 1.25.**
A light hover is only about 1.5:1 off its surfaces, and a fill that is 1.25 off them and 1.25 off the hover
and lighter than the hover would need 1.56:1, so the three cannot all hold; the lighter fill was chosen and the
third floor dropped for light themes (`theme.combo_contrasts` floors that pair only where `is_dark`). The two
are told apart by the hover's teal against the fill's lavender-blue hue, and a selected row by its focus bar.
The 1.4 to 1.5 asked for is met on the pane and not on the popup, where `SELECTED_FLOOR` 1.25 is the binding
limit (the least fill that clears it; a lighter one is below the floor).

*Basis: computed by `scripts/combo_audit.py`, table copied from its output; asserted in `tests/test_combo.py`
for all five themes. The light and plain selected fills were measured and viewed only in the demo's `combo`
window; whether `C1D8EF` and plain's `695C4A` read well is for the operator's eye.*

### 11.6 imscribe: what the demo uses, and what it cannot show

imscribe 0.2.0 has 102 public names (`imscribe.__all__`; round three: 0.4.0's is unchanged at 102 names per the lead's read, and 0.4's new members are methods and `COPY_FORMATS` that this count and the demo's coverage test cannot see). The demo (windows `imscribe markdown`, `imscribe
stream`, `imscribe diff`, `imscribe find`) draws **36** of them; the other **66** are listed in
`imfeel.demo.imscribe_docs.NOT_SHOWN` with a reason, and `tests/test_demo.py` fails if a name is neither
(it also fails if a name is both, or a listed name leaves `__all__`). Each shown name is declared by a page,
drawn, and appears in the text that page labels.

Shown (page: names): **markdown**: `TypesetView`, `Theme`, `Palette`, `TypesetUnavailable`, `parse_markdown`,
`MarkdownDocument`, `MarkdownText`, `MarkdownCode`, `MarkdownTable`, `MarkdownRule`, `MarkdownConverter`,
`Description`, `ColumnAlign`, `Align`, `Spacing`, `DARK_PALETTE`, `DEFAULT_PALETTE`; **stream**: `MarkdownStream`,
`TypesetStreamView`; **diff**: `Diff`, `TypesetDiffView`, `DiffLayout`, `DiffPalette`, `SyntaxColour`,
`language_for`, `FileDiff`, `Hunk`, `DiffRow`, `RowKind`, `TypesetDiffFences`, `HostFor`, `Hosted`,
`HostedDiff`; **find**: `Finder`, `FindIndex`, `Match`. Every imfeel theme drawn as an imscribe `Palette`
(`fonts.imscribe_palette`) on the markdown page; justified (`Align.JUSTIFY` + `Spacing.EXTRA_SPACE_ONLY`)
against ragged (`LEFT` + `FRENCH`, imfeel's default) side by side; selection, select-all and copy buttons
per view (drag-edge scroll over the area comes from `scroll_area`); the markdown document holds every block
imscribe sets (headings, bold, italic, bold-italic, inline code, links, a hard break, nested bullet and
ordered lists, task items, nested block quotes, a table with left, centre and right columns, fences with and
without a language, a rule, inline and display formulas, a math fence, a mermaid fence).

Not shown, with the reason (also printed by the demo's source, `imscribe_docs.NOT_SHOWN`):

| names | reason |
|---|---|
| `Block`, `BlockKind`, `BlockSource`, `CodeBlock`, `TextBlock`, `TableBlock`, `RuleBlock`, `HostBlock`, `Document`, `Kind`, `Emphasis`, `Point`, `Scaled`, `SetLine`, `SizedTable`, `SourceSpan`, `MarkdownCell`, `BlockDescription`, `ColumnLimits`, `table_column_limits`, `table_columns`, `with_columns`, `text_block`, `code_block`, `build_document`, `compose`, `compose_blocks`, `ComposeParams`, `PROSE_BREAKING_TOTAL_FIT_RAGGED` | internal layout vocabulary: the shapes composition and the views pass each other; an app that draws markdown never builds one. Justified versus ragged **is** shown (by `Align` and `Spacing` through `RenderingConfig`); `PROSE_BREAKING_TOTAL_FIT_RAGGED` is the old total-fit parameter set for ragged blocks (78 to 339 times slower on a long paragraph, by imscribe's own docstring) and imfeel does not use it |
| `ALL_FACES`, `TEXT_FACES`, `Face`, `Faces`, `LoadedFaces`, `load_faces`, `load_fonts`, `register_font`, `registered_fonts`, `unregister_font`, `char_measure`, `em_size_for_pixel_height`, `fontlib_metrics`, `MetricsResolver`, `px_from_sp`, `sp_from_px`, `pairing`, `ship` | font and measurement plumbing: `imfeel.fonts` loads the faces (the rendering window shows it) and an app does not register or measure them itself |
| `DrawCmd`, `DrawStats`, `ContextUnavailable`, `kind`, `reason`, `ready`, `reset`, `verdict` | diagnostics and library state, printed by imscribe's own tools |
| `ReaderOptions`, `MathBuilder` | imfeel passes no reader options (pptmstr's private-parser patches are not copied); a custom math builder is an app's own |
| `DiffApplyError`, `DiffHeader`, `FileStatus`, `DEFAULT_DIFF_PALETTE`, `DARK_DIFF_PALETTE` | the diff's data model, reached through `Diff` and the view |
| `UnifiedDiffStream` | a transport for diffs that arrive as one stream of unified-diff text; the demo builds a diff from two texts (the common case) and shows a fenced diff |
| `formula_spans`, `FormulaSpan`, `MathRefused` | see finding 1 |

Findings about imscribe 0.2.0 made while building the demo (each seen in a run or a screenshot; none changes
imscribe):

1. `formula_spans(block)` answered an empty tuple for every block of the demo's own document (tried on a
   view's blocks, formulas drawn), so a refusal cannot be listed through it. The demo prints the reader's own
   `FormulaRange` (source, display, state; `state` says "set" even for a refused formula).
2. The builder **refuses** `\begin{pmatrix}`, `\begin{aligned}` and an unknown macro: they draw as their
   source at display scale. Fractions, sums with limits, integrals, roots, scripts and inline math typeset. So
   matrices and aligned equations cannot be shown typeset in this build; the demo shows them as refused and
   says so.
3. Task markers `- [x]` draw as text (no checkbox), `~~strike~~` is not read, a bare address is not linked.
4. `TypesetView.selected_text` and `TypesetDiffView.selected_text` are methods here.
5. A fenced diff is drawn as a diff view only through `TypesetDiffFences(syntax=...)` (it takes no theme or
   palette: the hosting view's are used).

### 11.7 Status after round two (what landed where)

| item | where | difference from the text above or the brief |
|---|---|---|
| `scroll_window`, `SCROLL_WINDOW_FLAGS` | `scroll.py` | function at the end of the body; padding not applicable (11.2) |
| `scroll_area(padding=)` | `scroll.py` | ems |
| formulas on by default | `fonts.py` (`read_markdown` etc.) | inline `$...$` on, unlike pptmstr |
| value controls, `combo`, `key_step` | `values.py` | wheel opt-in; no checkbox wrapper |
| combo colours | `palette.header_colours`, `theme.combo_contrasts`, `values.combo` | light and plain selected fills change |
| demo | `demo/app.py` (`draw_page`), `imscribe_features.py`, `values_page.py` | 16 windows |
| real-display checks | `scripts/display/*.py`, `make display-checks` | Xvfb only; injected input |

---

## 12. Round three: additions

Added by task `r3-docs2` from the code at the tip of `feat/round-3` and the board results of `r3-list`, `r3-popup-wheel`, `r3-metrics`, `r3-list-popup` and `r3-imscribe04`. Every default below is shown, labelled, in the demo (`python -m imfeel.demo`: the List, Scroll area and Theme windows). **Nothing here was looked at on a real display**; the tests drive simulated input. Revised after the round-three review (`cfec4fa`, `d364a0b`, `9ac99bf`): 12.2 to 12.5 say where the first text was corrected.

### 12.1 `list_view` activation (imfeel's, no pptmstr source)

| input | does | when |
|---|---|---|
| double-click on a row | `on_activate(index)` of the clicked row | the pointer is on the row itself (the row's selectable is Dear ImGui's hovered item), not on a button the row drew; always on, **also with `keys=False`**; with Ctrl held it activates on the release, and only if the row is still selected (12.5) |
| Enter or keypad Enter | `on_activate(cursor)` | the list is focused or hovered (`shortcut(Scope.WINDOW, hovered=wheels_here())`, as the other keys); the cursor row is selected (with no cursor yet, the first selected row); not while a text field wants the keyboard; **off with `keys=False`**; one call per press, no repeat |
| a popup open above the list | neither Enter nor the row keys act | see 12.2 |

Activation is a call, not a change of the selection, so `list_view`'s return value (the selection changed) is not True for it. Keyboard navigation is never turned on. Demo: the List window's `Convention:` labels and its "last activated: row N   activations: K" line.

### 12.2 The popup rule

A popup open above a window (a combo's list, a context menu, a modal) owns that window's **keys** wherever the pointer is, and its **wheel and press** when the pointer is over the popup (a press beside it is not recorded, below):

| | with a popup open above | source |
|---|---|---|
| `scroll_area` / `scroll_window` keys | none claimed | `scroll._service` (round two, `_popup_above()`) |
| wheel: ends follow-tail | **no** (an upward wheel over the popup is the popup's) | round three |
| press: begins a drag-edge scroll | **no** if the press is on the popup (`HoveredFlags_.no_popup_hierarchy`); **a press beside it is not recorded either** (the area is not hovered while a popup has the focus, and `allow_when_blocked_by_active_item` does not get past a popup), so a drag from there does not scroll (corrected: the first text said it "still is the area's"; `test_a_press_beside_a_popup_is_not_recorded_so_a_drag_below_does_not_scroll`, which passes at the old code too) | round three |
| `list_view` row keys and Enter | none | round three (`listview` imports `scroll._popup_above`) |
| a **tooltip** | **does not block**: it is not on the popup stack, so wheel and keys reach the area | tested |

**A popup entry with no window counts only for two frames.** `_popup_above()` treats a top entry with no window as a popup while `get_frame_count() - open_frame_count <= 1`: the frame it opened (its window is not begun yet) plus **one frame of slack** for a popup whose begin comes after the area in the code. An id opened and never begun stays on Dear ImGui's popup stack without a window, and before this rule it blocked every area's keys and wheel for good (`test_a_popup_opened_and_never_begun_does_not_silence_the_area_for_good`). **No test reaches this branch at all, so the +1 is not the only thing unpinned:** every popup test opens and begins on adjacent lines (a combo or context menu opens and begins in one call), so no check ever sees a window-less entry within two frames of its opening. *Relayed* from upstream Dear ImGui master (not run): `BeginCombo` opens and begins its popup in one call, so the round-two combo bug is not reopened by this rule. **Known limits, unfixed:** a popup the app **reopens every frame** in an ID scope it never begins keeps blocking scroll and list keys for good (upstream's `OpenPopupEx` refreshes the frame count of an id that is already open, so the two-frame rule never expires it); and `shortcuts.escape_closes` still treats any window-less top popup entry as an open popup, so such an orphan stops Escape closing a dialog or a dockable window beneath it.

Not covered: Dear ImGui's own wheel beside a non-modal combo's list scrolls the window and closes the combo (follow-up (h), `docs/FOR-COORDINATOR.md`). *Demo: a `Convention:` label states the rule on the Scroll page (`scroll_page`) and on the List page (`list_page`), both in `src/imfeel/demo/scrolling.py` (they claim the keys wherever the pointer is, and the wheel and press only over the popup; the List page adds that `list_view` has no follow-tail); it is also stated in the `scroll` and `list_view` docstrings and tested (`tests/test_scroll_popup.py`, `tests/test_list_popup.py`). The demo has no live popup demonstration, only the label.*

### 12.3 Metrics sets (`StyleMetrics`, `METRIC_SETS`)

`apply_style(palette, metrics=METRICS | ORBITAL_METRICS | a with_ copy, scale=1.0)`. Ems at the 16 px UI font; px = ems x 16 x `scale` (whole pixels, half up). The pptmstr column is 3.3's table (source `pptmstr theme.py:apply_style`). The orbital column's source is `orbital/theme.py: apply_style` where a value is given; **"default" means orbital sets nothing and what it gets is hello_imgui's default tweaked theme, `darcula_darker`** (`orbital/app.py` never sets `tweaked_theme`), measured headless on imgui-bundle 1.92.900 with `hello_imgui.apply_tweaked_theme(RunnerParams().imgui_window_params.tweaked_theme)` on a fresh context. For `scrollbar_padding`, `popup_border_size` and `child_border_size` that equals Dear ImGui's own default; **`popup_rounding` does not (3 px there, 0 in the stock style)**. orbital itself was not run, and that hello_imgui applies the theme before orbital's `post_init` styles over it is read, not run.

| `StyleMetrics` field | pptmstr em (px) | orbital em (px) | orbital's source |
|---|---|---|---|
| `window_padding` | (0.5, 0.5) (8, 8) | (0.5, 0.5) (8, 8) | `window_padding ImVec2(8, 8)` |
| `frame_padding` | (0.5625, 0.375) (9, 6) | (0.4375, 0.25) (7, 4) | `frame_padding ImVec2(7, 4)` |
| `item_spacing` | (0.5, 0.375) (8, 6) | (0.5, 0.3125) (8, 5) | `item_spacing ImVec2(8, 5)` |
| `cell_padding` | (0.375, 0.1875) (6, 3) | (0.375, 0.1875) (6, 3) | `cell_padding ImVec2(6, 3)` |
| `frame_rounding` | 0.3125 (5) | 0.125 (2) | `frame_rounding 2.0` |
| `grab_rounding` | 0.3125 (5) | 0.125 (2) | `grab_rounding 2.0` |
| `tab_rounding` | 0.3125 (5) | 0 (0) | `tab_rounding 0.0` |
| `popup_rounding` | 0.25 (4) | 0.1875 (3) | default (hello_imgui's theme: 3; stock Dear ImGui: 0) |
| `scrollbar_rounding` | 0.5 (8) | 0 (0) | `scrollbar_rounding 0.0` |
| `scrollbar_size` | 1.0 (16) | 0.75 (12) | `scrollbar_size 12.0` |
| `scrollbar_padding` | 0.1875 (3) | 0.125 (2) | default (the same, 2) |
| `grab_min_size` | 0.625 (10) | 0.625 (10) | `grab_min_size 10.0` |
| `window_border_size` (px) | 1 | 1 | `window_border_size 1.0` |
| `frame_border_size` (px) | 0 (an `outlined` palette: 1) | 1 | `frame_border_size 1.0` |
| `popup_border_size` (px) | 0 (an `outlined` palette: 1) | 1 | default (the same, 1) |
| `child_border_size` (px) | 1 (`outlined`: 2) | 1 | default (the same, 1) |
| `child_border_size_outlined` (px) | 2 | 2 | (the field's default) |
| `outline_size` (px) | 1 | 1 | (the field's default) |

Also set, in both and not a `StyleMetrics` field: `window_rounding` 0 and `child_rounding` 0 (orbital sets both to 0.0 too). An `outlined` palette uses the **larger** of the metrics' frame or popup border and `outline_size`. Not carried from orbital: ImPlot padding (`orbital/ui/telemetry.py: style_implot`, not `ImGuiStyle`). The 14 0.1.0-era fields are first and in 0.1.0 order; **`grab_rounding`, `tab_rounding`, `frame_border_size` and `popup_border_size` are the last four fields of `StyleMetrics`**, so a positional `StyleMetrics(...)` written against 0.1.0 keeps its meaning (tested against the 14 0.1.0 field names, a literal list in `tests/test_theme.py` taken from `git show 3b54529:src/imfeel/theme.py`, so the test runs everywhere). orbital's pixels are exact at `scale=1.0` whatever font the text uses (ems of the constant `BASE_FONT_PX`). *Basis: orbital's file read and its values grepped by this author, and `ORBITAL_METRICS` read in `src/imfeel/theme.py`; the test `tests/test_theme.py` asserts the pixels at scale 1 (the builder's run). Demo: the Theme window's `metrics` combo, its px table beside the ems, and the `Convention:` label naming `orbital/theme.py apply_style`.*

### 12.4 `scale` and fonts

| `apply_style` argument | default | effect |
|---|---|---|
| `scale` | 1.0 | multiplies every em value |
| `scale_fonts` | **None** | `None`: sets `style.font_scale_main = scale` only when `scale != 1.0`, so `apply_style(palette)` leaves a host's `font_scale_main` alone and is byte-identical to `3b54529`; `True`: always sets it (how an app goes from 2.0 back to 1.0; the demo's `before_frame` passes it); `False`: never sets it |

At scale 2 (headless, imgui-bundle 1.92.900, the builder's run): font 13 to 26 px, `fonts.em(1)` 13 to 26, `small_button`'s pushed 14 px text to 28, its height 22 to 42. **Typeset text does not follow**: an app rebuilds `imscribe_theme(RenderingConfig(scale=...))`. hello_imgui's `font_scale_dpi` is separate and multiplies; hello_imgui's stub says it sets `font_scale_dpi` and calls `ScaleAllSizes(dpi)`, not `font_scale_main` (*read*, not run against a real runner). **`apply_style(p, scale=1.25)`, a 0.1.0 call shape, now scales text as well** (deliberate, the brief's B4; `scale_fonts=False` restores sizes only). **HiDPI (pre-existing, not fixed):** `apply_style` overwrites the sizes `ScaleAllSizes(dpi)` set with unscaled pixels, so on a HiDPI display sizes lose the factor while fonts keep it; to keep them in step call `apply_style(p, scale=dpi, scale_fonts=False)` (sizes follow the DPI, fonts are left to hello_imgui). **Not `scale=dpi` alone:** under the default `scale_fonts=None` that also sets `font_scale_main = dpi`, which Dear ImGui multiplies with hello_imgui's `font_scale_dpi` (`imgui/__init__.pyi`: `FontSizeBase * FontScaleMain * FontScaleDpi`), so text is at the DPI squared (2.25x at 1.5). *Read* from the stubs, not verified on a real HiDPI display. (The first version of this section had `scale_fonts` default `True`; that was changed after review, `docs/DECISIONS.md` (a).) Demo: the Theme window's `scale` combo (1, 1.25, 1.5, 2) and the line "style.font_scale_main ... font ... px".

### 12.5 `list_view` ids

`list_view(..., ids=)`: the selection, anchor and cursor follow the ids across an insert or delete; an id that is gone leaves the selection and returns True; duplicate ids or `len(ids) != count` raise `ValueError`; `Selection.ids()` lists the selected ids. Without `ids`, rows are indices. **Who wrote it:** a selection the app changed since the last `list_view` (any public mutation except `retain_below`, assigning `anchor` or `cursor`, or a write from a `row` or `on_activate` callback; **a write that changes nothing counts**, because `set_only(5)` says which row the app means in the list as it is now) is read against the list as drawn now, with no renumbering, so `del rows[i]; selection.set_only(i)` selects the row that took its place and `rows.append(x); selection.set_only(len(rows) - 1)` the new one; a selection the app did not touch is renumbered by id; if both happen in one frame, the app's write wins. **`retain_below` is not a write** (it is bookkeeping: "the list got shorter"), so after `del rows[0]; selection.retain_below(len(rows))` a selection on r5 stays on r5. An index you read means the list as last drawn; an index you write, the list as it is now (the `Selection` docstring's one rule). **Resync:** in id mode an app write also moves Dear ImGui's range source to the app's anchor, **whether or not the ids changed** (so Shift+click ranges from where the app put the anchor); in index mode an app write does not (as at `3b54529`). (This replaces the first text, "indices a caller reads and writes mean the list as last drawn", which made both of those cases empty the selection.) `Selection.anchor` and `Selection.cursor` are properties of the same names. **Cost:** unchanged ids are one C-speed list comparison per frame with nothing allocated, still O(count) (the first text said "one tuple comparison"); a list changed in place is seen. **A clipped frame** (the list scrolled out of its parent's view) returns True when ids changed, and the range-source write waits for the next visible frame. **The range source:** on a frame where `list_view` writes Dear ImGui's range source it writes the anchor to two places, the storage (`current_multi_select.storage.range_src_item`) and the begin-of-frame `MultiSelectIO` that `begin_multi_select` returned (`ms_io.range_src_item`), and the clipper always submits the anchor. Dear ImGui resets the write when the row it began the frame with is not submitted; now that row *is* the anchor, so the write holds whether the old source was clipped away or is past the end of a shortened list (id mode, 50 rows, End, delete r0, Shift+click row 44: reproduced and fixed on imgui-bundle 1.92.900, *run*). The first fix (`d364a0b`) submitted the old source's row as well, which cost one extra off-screen `row()` call on key frames and missed a source past the end; `7e52878` replaced it. The early defect **predates round three** (index mode, checked at `3b54529`). The `ms_io` write is a **third reliance on Dear ImGui internals** under the `imgui-bundle==1.92.900` pin (a live view of Dear ImGui's `BeginIO` that upstream does not intend user code to write; `docs/DECISIONS.md` (j)). **Ctrl+double-click** activates on the mouse release, and only if the row is still selected (Dear ImGui toggles a selected row off on the release); plain and Shift double-clicks still activate on the press. **Known limit, unfixed:** the pending Ctrl+double-click holds a raw row index in Dear ImGui's storage that ids do not renumber, so rows streamed in above while the click is held can make the release activate a different item (an edge case, untested). Demo: the List window's "insert a row above the selection" and "delete the row above the selection" buttons, and the "first selected: rows ... (at positions ...)" line, and its `Convention:` labels for the Ctrl+double-click rule (activates on the release, never a row it deselected; plain and Shift on the press) and for the who-wrote-it rule (a write through `Selection` means the list as it is now, a read the list as last drawn, untouched selections renumbered by id, `retain_below` not a write; the demo states both rules by label only, and no control shows the who-wrote-it rule's effect)
