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
- **Activation**: a double-click on a row, or Enter on the cursor row, calls `on_activate`.
- **Ids**: pass `ids` and the selection follows items through inserts and deletes above it.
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

from collections.abc import Callable, Hashable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from types import MappingProxyType

from imgui_bundle import imgui

from .fonts import em
from .palette import Palette, to_u32
from .scroll import _popup_above, scroll_area, wheels_here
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


def _take_turn() -> None:
    """
    Take a turn on imscribe's selection ownership, if this imscribe has one. Else nothing.

    `imscribe.ui.ownership.SELECTION_OWNERSHIP.take()` is in every imscribe the floor admits
    (read in the sources of v0.3.0, v0.4.0 and v0.5.1), so on a supported install this always
    takes a turn. The guard is for an install outside the floor, or without imscribe at all
    (imscribe is imported nowhere else at import time): there it is a no-op. Imported here,
    not at the top, so that `imfeel.listview` imports where imscribe cannot.
    """
    try:
        from imscribe.ui.ownership import SELECTION_OWNERSHIP
    except ImportError:
        return
    take = getattr(SELECTION_OWNERSHIP, "take", None)
    if callable(take):
        take()


# -- the selection model -----------------------------------------------------------------------


class Selection:
    """
    A set of selected row indices, with the two rows a keyboard needs: where a range starts
    (`anchor`) and where the keyboard is (`cursor`). Held by the caller, one per list.

    **Ids.** Rows are indices, so inserting or deleting a row above the selection would move
    it onto the wrong rows. Give `list_view` an `ids` sequence (one hashable per row) and the
    selection, the anchor and the cursor follow the *ids*: the list renumbers them each frame
    the ids change, and forgets a row whose id is gone; `ids()` names the selected rows by id.
    With no `ids` nothing changes: indices.

    **One rule for indices.** An index you *read* (`indices()`, `in`, `anchor`, `cursor`) means
    the list as `list_view` last drew it. An index you *write* (`select`, `set_only`, `toggle`,
    `set_range`, `select_all`, `clear`, or assigning `anchor` or `cursor`) means the list as it
    is **now**, after your own inserts and deletes: after `del rows[i]`, `selection.set_only(i)`
    is the row that took its place, and after `rows.append(x)`, `selection.set_only(len(rows) - 1)`
    is the new row. So a selection the app wrote since the last `list_view` (from its code, from
    a `row` or `on_activate` callback, or between frames; even a write that changes nothing) is
    not renumbered at the next draw, and its anchor is where the next Shift+click ranges from.
    A selection the app did not touch (the mouse and the keys changed it) is renumbered by id.
    Mixing the two in one frame is the app's: its write wins, and the rest is not renumbered.
    `retain_below` is bookkeeping ("the list got shorter"), not a write: with `ids` the rows
    that stay are still renumbered by id. Without `ids` there is nothing to renumber, and Dear
    ImGui's own range source follows only the mouse and the keys, not the app's writes.

    `apply_requests` is the standard adapter for Dear ImGui's multi-select: the requests
    `begin_multi_select` and `end_multi_select` return are "clear / select all" and "select
    or unselect this inclusive range", applied here to a Python set. Rows are indices; map
    them to your own ids if your rows move. (`imgui.SelectionBasicStorage` is the same
    adapter over an ImGui storage, but cannot be iterated from Python.)
    """

    __slots__ = (
        "_anchor",
        "_cursor",
        "_drawing",
        "_ids",
        "_items",
        "_resync",
        "_written",
    )

    def __init__(self, items: object = ()) -> None:
        self._items: set[int] = {int(i) for i in items}  # type: ignore[attr-defined]
        self._anchor: int | None = None
        self._cursor: int | None = None
        # The ids the indices refer to: a list or tuple of its own (a copy of what was given).
        self._ids: Sequence[Hashable] | None = None
        self._written = False  # the app changed it since `list_view` last looked
        self._drawing = False  # `list_view` is changing it: not the app's write
        self._resync = False  # rows moved under Dear ImGui's range source; write it when drawn

    def _wrote(self) -> None:
        """The app changed the selection (a change by `list_view` itself, drawing, is not)."""
        if not self._drawing:
            self._written = True

    @property
    def anchor(self) -> int | None:
        """Where a Shift range starts."""
        return self._anchor

    @anchor.setter
    def anchor(self, value: int | None) -> None:
        self._wrote()
        self._anchor = value

    @property
    def cursor(self) -> int | None:
        """Where the keyboard is."""
        return self._cursor

    @cursor.setter
    def cursor(self, value: int | None) -> None:
        self._wrote()
        self._cursor = value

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

    def ids(self) -> list[Hashable]:
        """
        The selected rows' ids, in row order: the ids `list_view` last saw. Without `ids` (or
        before the first frame) a row's id is its index, so this is `indices()`.
        """
        rows = self.indices()
        known = self._ids
        if known is None:
            return list(rows)
        return [known[i] for i in rows if i < len(known)]

    def clear(self) -> None:
        self._wrote()
        self._items.clear()

    def select(self, index: int, *, anchor: bool = True) -> None:
        """Add one row; with `anchor` it also becomes the anchor and the cursor."""
        self._wrote()
        self._items.add(index)
        if anchor:
            self.anchor = self.cursor = index

    def toggle(self, index: int) -> None:
        self._wrote()
        self._items.symmetric_difference_update((index,))
        self.anchor = self.cursor = index

    def set_only(self, index: int) -> None:
        """Select exactly this row, as a plain click does; it is the anchor and the cursor."""
        self._wrote()
        self._items = {index}
        self.anchor = self.cursor = index

    def set_range(self, first: int, last: int, selected: bool = True) -> None:
        """Select (or unselect) the inclusive range between two rows, either way round."""
        self._wrote()
        lo, hi = (first, last) if first <= last else (last, first)
        if selected:
            self._items.update(range(lo, hi + 1))
        else:
            self._items.difference_update(range(lo, hi + 1))

    def select_all(self, count: int) -> None:
        self._wrote()
        self._items = set(range(count))

    def retain_below(self, count: int) -> bool:
        """
        Forget rows at or past `count` (the list got shorter). True if any went. This is
        bookkeeping, not a statement of which rows are selected, so it is not "the app's write"
        (see `Selection`): with `ids`, the rows that stay are still renumbered by id.
        """
        before = len(self._items)
        self._items = {i for i in self._items if i < count}
        if self._anchor is not None and self._anchor >= count:
            self._anchor = None
        if self._cursor is not None and self._cursor >= count:
            self._cursor = None
        return len(self._items) != before

    def _follow(self, ids: Sequence[Hashable]) -> tuple[bool, bool]:
        """
        Renumber to a list whose rows are now `ids`. Returns `(changed, moved)`: a selected row
        was forgotten (its id is gone), and any index (selected, anchor or cursor) moved.

        The first call only adopts `ids` (the indices were made against that list). So does a
        call after the app wrote the selection: its indices already mean this list. Ids that
        are unchanged since the last call cost one comparison (in C, no copy, no allocation),
        not a rebuild; a list changed in place is still seen, because the snapshot is a copy.
        """
        written, self._written = self._written, False
        if written:
            self._resync = True  # the app's indices are for this list; Dear ImGui's are not
        old = self._ids
        new: Sequence[Hashable]
        if isinstance(ids, tuple):
            new = ids
            if isinstance(old, tuple) and (old is new or old == new):
                return False, False
        elif isinstance(ids, list):
            if isinstance(old, list) and old == ids:
                return False, False
            new = list(ids)  # a copy: the caller may change its own list in place
        else:
            new = tuple(ids)
            if isinstance(old, tuple) and old == new:
                return False, False
        where = {key: i for i, key in enumerate(new)}
        if len(where) != len(new):
            raise ValueError("list_view: ids must not repeat")
        self._ids = new
        if old is None:
            return False, False
        if written:
            return False, False
        known = len(old)

        def moved_to(index: int | None) -> int | None:
            return where.get(old[index]) if index is not None and 0 <= index < known else None

        items = {n for n in map(moved_to, self._items) if n is not None}
        changed = len(items) != len(self._items)
        anchor, cursor = moved_to(self._anchor), moved_to(self._cursor)
        moved = (items, anchor, cursor) != (self._items, self._anchor, self._cursor)
        self._items, self._anchor, self._cursor = items, anchor, cursor
        self._resync = self._resync or moved
        return changed, moved

    def apply_requests(self, ms_io: imgui.MultiSelectIO) -> bool:
        """
        Apply what `begin_multi_select` / `end_multi_select` asked for. True if anything changed.

        `SetAll` clears (or fills, with `ms_io.items_count`); `SetRange` selects or unselects
        the inclusive range. The anchor and the cursor follow the ranges the user makes
        (`_moved_by_range`).
        """
        self._wrote()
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
_ENTER = (int(imgui.Key.enter.value), int(imgui.Key.keypad_enter.value))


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


@contextmanager
def _drawing(selection: Selection) -> Iterator[None]:
    """While `list_view` draws, what changes the selection is the list's, not the app's."""
    selection._drawing = True
    try:
        yield
    finally:
        selection._drawing = False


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
    ids: Sequence[Hashable] | None = None,
    on_activate: Callable[[int], None] | None = None,
) -> bool:
    """
    A scrolling list of `count` rows; `row(index, selected)` draws each one in view. True the
    frame the selection changed (by the mouse, the keyboard, or Escape).

        selection = Selection()                  # keep it between frames
        changed = list_view("##files", len(files), draw_row, selection, (0, 300))

    The list is a `scroll_area` (one scrollbar policy, drag-edge scrolling while a box-select
    is carried past the edge), so a 10,000-row list is a window of those rows, not 10,000
    items. `size` is `begin_child`'s, in pixels. `single=True` allows one selected row.
    `keys=False` turns the keyboard off, and so does a popup open above the list (a combo's
    list, a context menu, a modal): its keys and Enter are the popup's. `row_height` is in ems.
    A box-select carried past the edge scrolls the list by imfeel's one rule
    (`scroll.edge_scroll`, the same as a document's drag-selection), not Dear ImGui's, which
    is about three times as fast and its own; `native_edge_scroll=True` gives that back.

    The cursor is inside the row when `row` is called, at its leading padding and centred on
    its height; whatever it draws is over the row's own highlight. Everything the row
    pushes it must pop. Rows have no gap between them. `selection` is also changed by you
    (`selection.set_only(3)`); the list shows it the same frame.

    **Activation.** A double-click on a row, or Enter (or the keypad's) with the list hovered or
    focused, calls `on_activate(index)` with that row: the clicked one, or the cursor row
    (nothing, if the cursor is not on a selected row). It is a call, not a change of the
    selection, so it does not make the return value True. Enter does not repeat, and does
    nothing while a text field is being typed in. `keys=False` turns Enter off with the other
    keys (the keyboard is off; a caller who wants Enter for something else can have it), and
    leaves the double-click.

    **Ids.** `ids` is one hashable per row (`len(ids) == count`, no repeats). With it the
    `selection`, its anchor and its cursor follow the ids when rows are inserted or deleted,
    so a selection stays on the same items; `on_activate` still gets an index (`ids[index]`
    is the item). Rows whose id is gone leave the selection and that frame returns True.
    Cost: while the ids are unchanged, one comparison of the list with the copy `list_view`
    keeps (O(count) at C speed, nothing allocated); when they change, one O(count) rebuild.
    A selection you changed yourself since the last frame is not renumbered (see `Selection`).
    Without `ids`, rows are indices, as before.

    **Selection ownership.** imscribe's views answer Ctrl+C and Ctrl+A only while their own
    selection is the current one in the process (`imscribe.ui.ownership.SELECTION_OWNERSHIP`, a
    counter that a view takes a turn on when the user selects in it). So that an older text
    selection (a `TypesetView`'s, say) stops answering once the user selects list rows,
    `list_view` takes a turn on that counter on a frame where the *user* acted on the list and
    rows are selected: a click, Ctrl+click, Shift+click, box-select or Ctrl+A (each a selection
    request from Dear ImGui), or a row key that moved the selection. Not on a frame without such an
    action, so a list that is merely drawn does not take the turn from a text selection made after
    it; not when the action leaves nothing selected (Escape, a click on empty space); and not for
    a change made in code (`selection.set_only(3)`) or by rows leaving an `ids` list. It copies
    nothing itself and does not use imscribe's `CopySource`; it only stops two selections both
    looking live. The call is to `imscribe.ui.ownership`, which every imscribe from 0.3.0 has; where
    that module or its `take` is missing (no imscribe, or one below the floor) it is a no-op.

    Never turns keyboard navigation on. Selection requests are Dear ImGui's, applied to
    `selection`; the keys are imfeel's and move the same set.
    """
    p = resolve_palette(palette)
    height = em(row_height)
    pad = em(ROW_PADDING_X_EMS)
    bar = em(ROW_EDGE_BAR_EMS)
    changed = False
    if ids is not None:
        if len(ids) != max(count, 0):
            raise ValueError(f"list_view: {len(ids)} ids for count={count}")
        changed = selection._follow(ids)[0]
    else:
        selection._ids = None
        selection._written = selection._resync = False
    # keys=False on the area: Up/Down move the *selection* here, not the scroll.
    with (
        _drawing(selection),
        scroll_area(ident, size, keys=False, border=border, palette=p) as area,
    ):
        if not area.visible:
            return changed  # ids that changed while the list is clipped still count
        storage = imgui.get_state_storage()
        last_count = imgui.get_id("##imfeel_list_count")
        pending = imgui.get_id("##imfeel_list_activate")  # a Ctrl+double-clicked row, until release
        if storage.get_int(last_count, -1) != count:
            changed = selection.retain_below(max(count, 0)) or changed
            storage.set_int(last_count, count)
        if count <= 0:
            return changed
        style = imgui.get_style()
        first_y = float(imgui.get_cursor_pos_y())
        inner = imgui.internal.get_current_window().inner_rect
        view_h = float(inner.max.y - inner.min.y)
        page = max(1, int(view_h // height) - 1)

        want_row: int | None = None
        activate: int | None = None
        acted = False  # the user did something to the selection this frame
        sync_anchor = selection._resync  # the rows moved under Dear ImGui's own range source
        # A popup open above the list (a combo's list, a context menu, a modal) owns the keys,
        # wherever the pointer is: `wheels_here()` is true over a popup opened from a row, so it
        # cannot tell. A tooltip is not a popup and owns nothing.
        if keys and not imgui.get_io().want_text_input and not _popup_above():
            cursor = selection.cursor
            if cursor is None and selection:
                cursor = selection.indices()[0]
            here = wheels_here()
            moved = _keyed_row(here, cursor, count, page)
            if moved is not None:
                row_to, extend = moved
                _move(selection, row_to, extend and not single)
                want_row = row_to
                sync_anchor = True
                changed = True
                acted = True
            elif on_activate is not None and cursor is not None and cursor in selection:
                if any(shortcut(key, scope=Scope.WINDOW, hovered=here) for key in _ENTER):
                    activate = cursor

        flags = MULTI_SELECT_FLAGS
        if not native_edge_scroll:
            flags |= int(imgui.MultiSelectFlags_.box_select_no_scroll.value)
        if single:
            flags |= int(imgui.MultiSelectFlags_.single_select.value)
        ms_io = imgui.begin_multi_select(flags, len(selection), count)
        changed = selection.apply_requests(ms_io) or changed
        acted = acted or bool(ms_io.requests)
        range_src = int(ms_io.range_src_item)
        if sync_anchor:
            # The keys (or an insert or delete above) moved the anchor; Dear ImGui's own range
            # source (where a Shift+click starts from) only follows the mouse, so tell it where
            # the anchor is now: a row, or no row when the anchor's row is gone. Its own begin-of-
            # frame copy is set too (`ms_io`): `end_multi_select` wipes the storage when that copy
            # names a row that was not submitted (the old source, clipped away or past the end);
            # now it names the anchor, which the clipper always submits.
            range_src = _NO_ITEM if selection.anchor is None else selection.anchor
            imgui.get_current_context().current_multi_select.storage.range_src_item = range_src
            ms_io.range_src_item = range_src
            selection._resync = False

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
                row_id = imgui.get_item_id()
                imgui.set_cursor_pos(imgui.ImVec2(at.x + pad, at.y + (height - line) / 2.0))
                selection._drawing = False  # what `row` does to the selection is the app's
                row(n, selected)
                selection._drawing = True
                # Only when the pointer is on the row itself, not on a button the row drew.
                if (
                    on_activate is not None
                    and imgui.is_mouse_double_clicked(imgui.MouseButton_.left)
                    and imgui.get_current_context().hovered_id == row_id
                ):
                    if imgui.get_io().key_ctrl:
                        # Ctrl+click toggles, and a selected row is toggled off on the release:
                        # whether the row is still selected is known only then.
                        storage.set_int(pending, n)
                    else:
                        activate = n
                imgui.set_cursor_pos(imgui.ImVec2(at.x, at.y + height))
                imgui.dummy(imgui.ImVec2(0.0, 0.0))
                imgui.pop_id()
        imgui.pop_style_var()

        ms_io = imgui.end_multi_select()
        changed = selection.apply_requests(ms_io) or changed
        if (acted or bool(ms_io.requests)) and selection:
            _take_turn()

        waiting = storage.get_int(pending, _NO_ITEM)
        if waiting != _NO_ITEM and not imgui.is_mouse_down(imgui.MouseButton_.left):
            storage.set_int(pending, _NO_ITEM)
            activate = waiting
        # Not a row the same click deselected (a Ctrl+double-click toggles it off).
        if activate is not None and on_activate is not None and activate in selection:
            selection._drawing = False
            on_activate(activate)
            selection._drawing = True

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
