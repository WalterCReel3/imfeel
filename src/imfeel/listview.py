"""
`list_view`: rows of one height, native multi-select, keyboard row movement.

pptmstr builds list rows two ways (a draw-list card on an `invisible_button`, and
`imgui.selectable`) and has no list component; its rows' keys are arrows in two places
and `j`/`k` in another (docs/DEFAULTS.md I1, I4). `list_view` is one answer:

- **Rows are `imgui.selectable`**, so Dear ImGui's own multi-select drives the mouse:
  click selects, Ctrl+click toggles, Shift+click selects a range, drag on empty row
  space **box-selects** (and the window scrolls past the edge while it does), Ctrl+A
  selects all, Escape clears. All of that is `begin_multi_select` with
  `MultiSelectFlags_.box_select1d | clear_on_escape`; imfeel applies the *requests*
  it returns to a `Selection` (the standard adapter, below) and does no click or
  range logic of its own for the mouse.
- **Keyboard row movement** is the one part imfeel does itself, because Dear ImGui's
  native key handling needs keyboard navigation, which stays off (pptmstr keeps it off
  on purpose: Space or Enter on a focused button would press Approve or Run). So
  Up/Down move the selection one row, PageUp/PageDown a page, Home/End to the ends,
  and **Shift extends** from the anchor; routed with `imfeel.shortcuts.shortcut` when
  the list is focused or hovered, applied to the same `Selection`.
- **Cheap**: `ImGuiListClipper` with a known row height, so a 10,000-row list submits
  only the rows in view (plus the range anchor, which must never be clipped).
- **One row height**: 1.75 em (28 px at 16, a button's frame), no gap between rows,
  hover `header_hovered`, selected `header` (the palette's `selection`) and a 3 px bar
  in `focus` at the leading edge, which is the channel that does not depend on hue.

The row's *content* is yours: a callback `row(index, selected)` called with the cursor
placed inside the row, so it may draw text, glyphs, a `small_button` (rows allow
overlap, so a button in a row is clickable). The selection is returned through the
`Selection` you hold, not through the callback.

**Why `list_view` and not `list`:** `imfeel.list` would shadow the builtin for anyone
who writes `from imfeel import *`, and the module is named for the same reason.
Decision recorded in docs/DECISIONS.md.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import MappingProxyType

from imgui_bundle import imgui

from .fonts import em
from .palette import Palette, to_u32
from .scroll import scroll_area, wheels_here
from .shortcuts import Scope, shortcut
from .theme import resolve_palette

# -- constants, in ems -------------------------------------------------------------------------

ROW_HEIGHT_EMS = 1.75
"""A row's height, 28 px at 16: a button's frame (font + 2 x 6) and pptmstr's inbox row."""

ROW_PADDING_X_EMS = 0.5
"""Where a row's content starts, from its leading edge, 8 px at 16."""

ROW_EDGE_BAR_EMS = 0.1875
"""The bar at the leading edge of a selected row, 3 px at 16 (pptmstr `rail.py`, `inbox.py`)."""

MULTI_SELECT_FLAGS = int(
    imgui.MultiSelectFlags_.box_select1d.value | imgui.MultiSelectFlags_.clear_on_escape.value
)
"""Dear ImGui's multi-select options: box-select down a list, Escape clears."""

# A selectable of width 0 takes the rest of the line; overlap lets a button in a row be pressed.
_SELECTABLE_FLAGS = int(imgui.SelectableFlags_.allow_overlap.value)

DEFAULTS: Mapping[str, float | int] = MappingProxyType(
    {
        "ROW_HEIGHT_EMS": ROW_HEIGHT_EMS,
        "ROW_PADDING_X_EMS": ROW_PADDING_X_EMS,
        "ROW_EDGE_BAR_EMS": ROW_EDGE_BAR_EMS,
    }
)
"""Every constant above by name: what the demo prints (the flags are in the docstring)."""

_NO_ITEM = -1  # Dear ImGui's "no item" for selection user data


# -- the selection model -----------------------------------------------------------------------


class Selection:
    """
    A set of selected row indices, with the two rows a keyboard needs: where a range starts
    (`anchor`) and where the keyboard is (`cursor`). Held by the caller, one per list.

    `apply_requests` is the standard adapter for Dear ImGui's multi-select: the requests
    `begin_multi_select` and `end_multi_select` return are "clear / select all" and "select
    or unselect this inclusive range", applied here to a Python set. Rows are indices; map
    them to your own ids if your rows move. (`imgui.SelectionBasicStorage` is the same
    adapter over an ImGui storage, but cannot be iterated from Python.)
    """

    __slots__ = ("_items", "anchor", "cursor")

    def __init__(self, items: object = ()) -> None:
        self._items: set[int] = {int(i) for i in items}  # type: ignore[attr-defined]
        self.anchor: int | None = None
        self.cursor: int | None = None

    def __contains__(self, index: object) -> bool:
        return index in self._items

    def __len__(self) -> int:
        return len(self._items)

    def __bool__(self) -> bool:
        return bool(self._items)

    def __repr__(self) -> str:
        return f"Selection({sorted(self._items)!r}, anchor={self.anchor}, cursor={self.cursor})"

    def indices(self) -> list[int]:
        """The selected rows, ascending."""
        return sorted(self._items)

    def clear(self) -> None:
        self._items.clear()

    def select(self, index: int, *, anchor: bool = True) -> None:
        """Add one row; with `anchor` it also becomes the anchor and the cursor."""
        self._items.add(index)
        if anchor:
            self.anchor = self.cursor = index

    def toggle(self, index: int) -> None:
        self._items.symmetric_difference_update((index,))
        self.anchor = self.cursor = index

    def set_only(self, index: int) -> None:
        """Select exactly this row, as a plain click does; it is the anchor and the cursor."""
        self._items = {index}
        self.anchor = self.cursor = index

    def set_range(self, first: int, last: int, selected: bool = True) -> None:
        """Select (or unselect) the inclusive range between two rows, either way round."""
        lo, hi = (first, last) if first <= last else (last, first)
        if selected:
            self._items.update(range(lo, hi + 1))
        else:
            self._items.difference_update(range(lo, hi + 1))

    def select_all(self, count: int) -> None:
        self._items = set(range(count))

    def retain_below(self, count: int) -> bool:
        """Forget rows at or past `count` (the list got shorter). True if any went."""
        before = len(self._items)
        self._items = {i for i in self._items if i < count}
        for name in ("anchor", "cursor"):
            value = getattr(self, name)
            if value is not None and value >= count:
                setattr(self, name, None)
        return len(self._items) != before

    def apply_requests(self, ms_io: imgui.MultiSelectIO) -> bool:
        """
        Apply what `begin_multi_select` / `end_multi_select` asked for. True if anything changed.

        `SetAll` clears (or fills, with `ms_io.items_count`); `SetRange` selects or unselects
        the inclusive range. The anchor and the cursor follow the ranges the user makes
        (`_moved_by_range`).
        """
        before = (len(self._items), self.anchor, self.cursor)
        changed = False
        for request in ms_io.requests:
            if request.type == imgui.SelectionRequestType.set_all:
                now = set(range(ms_io.items_count)) if request.selected else set()
                changed = changed or now != self._items
                self._items = now
            elif request.type == imgui.SelectionRequestType.set_range:
                first, last = int(request.range_first_item), int(request.range_last_item)
                lo, hi = (first, last) if first <= last else (last, first)
                span = range(lo, hi + 1)
                if request.selected:
                    changed = changed or not self._items.issuperset(span)
                    self._items.update(span)
                else:
                    changed = changed or not self._items.isdisjoint(span)
                    self._items.difference_update(span)
                self._moved_by_range(first, last)
        return changed or before != (len(self._items), self.anchor, self.cursor)

    def _moved_by_range(self, first: int, last: int) -> None:
        """
        Where a range the user just made leaves the anchor and the cursor.

        A single item (a click, or Ctrl+click) is both. A longer range keeps the anchor if it is
        one of its ends, and the cursor is the other end; a range that does not touch the old
        anchor (a box-select begun elsewhere) starts at its first item. Only when the user
        acted: between actions the keyboard's anchor is ours.
        """
        if first == last:
            self.anchor = self.cursor = first
        elif self.anchor == first:
            self.cursor = last
        elif self.anchor == last:
            self.cursor = first
        else:
            self.anchor, self.cursor = first, last


# -- keyboard ----------------------------------------------------------------------------------

_KEYS: tuple[tuple[imgui.Key, bool], ...] = (
    (imgui.Key.up_arrow, True),
    (imgui.Key.down_arrow, True),
    (imgui.Key.page_up, True),
    (imgui.Key.page_down, True),
    (imgui.Key.home, False),
    (imgui.Key.end, False),
)
_SHIFT = int(imgui.Key.mod_shift.value)


def _keyed_row(here: bool, cursor: int | None, count: int, page: int) -> tuple[int, bool] | None:
    """
    The row the keys pressed this frame move to, and whether Shift is held; `None` for no key.

    With no cursor yet (nothing has been selected) a downward key lands on the first row and
    an upward one on the last, as if the cursor were just outside the list.
    """
    for key, repeats in _KEYS:
        for shift in (False, True):
            chord = int(key.value) | (_SHIFT if shift else 0)
            if not shortcut(chord, scope=Scope.WINDOW, repeat=repeats, hovered=here):
                continue
            up, down = (count if cursor is None else cursor), (-1 if cursor is None else cursor)
            if key is imgui.Key.up_arrow:
                row = up - 1
            elif key is imgui.Key.down_arrow:
                row = down + 1
            elif key is imgui.Key.page_up:
                row = up - page
            elif key is imgui.Key.page_down:
                row = down + page
            elif key is imgui.Key.home:
                row = 0
            else:
                row = count - 1
            return min(max(row, 0), count - 1), shift
    return None


def _move(selection: Selection, row: int, extend: bool) -> None:
    """Put the selection where the keyboard went: just that row, or the range from the anchor."""
    anchor = selection.anchor if selection.anchor is not None else selection.cursor
    if extend and anchor is not None:
        selection.anchor = anchor
        selection.clear()
        selection.set_range(anchor, row)
        selection.cursor = row
    else:
        selection.set_only(row)


# -- the list ----------------------------------------------------------------------------------


def list_view(
    ident: str,
    count: int,
    row: Callable[[int, bool], None],
    selection: Selection,
    size: tuple[float, float] | imgui.ImVec2 = (0.0, 0.0),
    *,
    single: bool = False,
    keys: bool = True,
    native_edge_scroll: bool = False,
    border: bool = False,
    row_height: float = ROW_HEIGHT_EMS,
    palette: Palette | None = None,
) -> bool:
    """
    A scrolling list of `count` rows; `row(index, selected)` draws each one in view. True the
    frame the selection changed (by the mouse, the keyboard, or Escape).

        selection = Selection()                  # keep it between frames
        changed = list_view("##files", len(files), draw_row, selection, (0, 300))

    The list is a `scroll_area` (one scrollbar policy, drag-edge scrolling while a box-select
    is carried past the edge), so a 10,000-row list is a window of those rows, not 10,000
    items. `size` is `begin_child`'s, in pixels. `single=True` allows one selected row.
    `keys=False` turns the keyboard off. `row_height` is in ems. A box-select carried past the
    edge scrolls the list by imfeel's one rule (`scroll.edge_scroll`, the same as a document's
    drag-selection), not Dear ImGui's, which is about three times as fast and its own;
    `native_edge_scroll=True` gives that back.

    The cursor is inside the row when `row` is called, at its leading padding and centred on
    its height; whatever it draws is over the row's own highlight. Everything the row
    pushes it must pop. Rows have no gap between them. `selection` is also changed by you
    (`selection.set_only(3)`); the list shows it the same frame.

    Never turns keyboard navigation on. Selection requests are Dear ImGui's, applied to
    `selection`; the keys are imfeel's and move the same set.
    """
    p = resolve_palette(palette)
    height = em(row_height)
    pad = em(ROW_PADDING_X_EMS)
    bar = em(ROW_EDGE_BAR_EMS)
    changed = False
    # keys=False on the area: Up/Down move the *selection* here, not the scroll.
    with scroll_area(ident, size, keys=False, border=border, palette=p) as area:
        if not area.visible:
            return False
        storage = imgui.get_state_storage()
        last_count = imgui.get_id("##imfeel_list_count")
        if storage.get_int(last_count, -1) != count:
            changed = selection.retain_below(max(count, 0))
            storage.set_int(last_count, count)
        if count <= 0:
            return changed
        style = imgui.get_style()
        first_y = float(imgui.get_cursor_pos_y())
        inner = imgui.internal.get_current_window().inner_rect
        view_h = float(inner.max.y - inner.min.y)
        page = max(1, int(view_h // height) - 1)

        want_row: int | None = None
        sync_anchor = False
        if keys and not imgui.get_io().want_text_input:
            cursor = selection.cursor
            if cursor is None and selection:
                cursor = selection.indices()[0]
            moved = _keyed_row(wheels_here(), cursor, count, page)
            if moved is not None:
                row_to, extend = moved
                _move(selection, row_to, extend and not single)
                want_row = row_to
                sync_anchor = True
                changed = True

        flags = MULTI_SELECT_FLAGS
        if not native_edge_scroll:
            flags |= int(imgui.MultiSelectFlags_.box_select_no_scroll.value)
        if single:
            flags |= int(imgui.MultiSelectFlags_.single_select.value)
        ms_io = imgui.begin_multi_select(flags, len(selection), count)
        changed = selection.apply_requests(ms_io) or changed
        range_src = int(ms_io.range_src_item)
        if sync_anchor and selection.anchor is not None:
            # The keys moved the anchor; Dear ImGui's own range source (where a Shift+click
            # starts from) only follows the mouse, so tell it where the keys left it.
            imgui.get_current_context().current_multi_select.storage.range_src_item = (
                selection.anchor
            )
            range_src = selection.anchor

        imgui.push_style_var(imgui.StyleVar_.item_spacing, imgui.ImVec2(style.item_spacing.x, 0.0))
        line = float(imgui.get_text_line_height())
        focus = to_u32(p.focus)
        draw = imgui.get_window_draw_list()
        clipper = imgui.ListClipper()
        clipper.begin(count, height)
        if range_src != _NO_ITEM:
            clipper.include_item_by_index(range_src)  # never clip the anchor
        while clipper.step():
            for n in range(clipper.display_start, clipper.display_end):
                selected = n in selection
                imgui.push_id(n)
                at = imgui.get_cursor_pos()
                imgui.set_next_item_selection_user_data(n)
                imgui.selectable("##row", selected, _SELECTABLE_FLAGS, imgui.ImVec2(0.0, height))
                if selected:
                    low, high = imgui.get_item_rect_min(), imgui.get_item_rect_max()
                    draw.add_rect_filled(low, imgui.ImVec2(low.x + bar, high.y), focus)
                imgui.set_cursor_pos(imgui.ImVec2(at.x + pad, at.y + (height - line) / 2.0))
                row(n, selected)
                imgui.set_cursor_pos(imgui.ImVec2(at.x, at.y + height))
                imgui.dummy(imgui.ImVec2(0.0, 0.0))
                imgui.pop_id()
        imgui.pop_style_var()

        ms_io = imgui.end_multi_select()
        changed = selection.apply_requests(ms_io) or changed

        if want_row is not None:
            # Keep the keyboard's row in view. Rows are one height and touch, so where a row is
            # is arithmetic, and a row the clipper has not submitted needs no measuring.
            row_top = first_y + want_row * height
            now = float(imgui.get_scroll_y())
            if row_top < now:
                imgui.set_scroll_y(want_row * height)
            elif row_top + height > now + view_h:
                imgui.set_scroll_y(row_top + height - view_h)
    return changed


__all__ = [
    "DEFAULTS",
    "MULTI_SELECT_FLAGS",
    "ROW_EDGE_BAR_EMS",
    "ROW_HEIGHT_EMS",
    "ROW_PADDING_X_EMS",
    "Selection",
    "list_view",
]
