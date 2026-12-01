"""Combo: audited colours in every theme, the selected item like a list row, arrow keys."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from imgui_bundle import imgui

from harness import Sim
from imfeel import apply_style
from imfeel import palette as pal
from imfeel.fonts import em
from imfeel.listview import ROW_EDGE_BAR_EMS
from imfeel.palette import (
    CYBERPUNK,
    PLAIN,
    PPTMSTR,
    PPTMSTR_HIGH_CONTRAST,
    PPTMSTR_LIGHT,
    THEMES,
    Palette,
    composite,
    contrast_ratio,
    header_colours,
    mix,
    to_u32,
)
from imfeel.scroll import scroll_area
from imfeel.theme import Contrast, combo_contrasts, style_colours
from imfeel.values import combo

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value
ITEMS = ["alpha", "beta", "gamma", "delta", "epsilon"]
AWAY = (700.0, 500.0)
SHIFT = (imgui.Key.left_shift, imgui.Key.mod_shift)


def colours(palette: Palette) -> dict[str, tuple[float, float, float, float]]:
    return {slot.name: colour for slot, colour in style_colours(palette)}


# -- the audit: every pair, every theme -----------------------------------------------------------


@pytest.mark.parametrize("name", list(THEMES))
def test_every_audited_pair_clears_its_floor_in_every_theme(name: str) -> None:
    rows = combo_contrasts(THEMES[name])
    short = [f"{c.name}: {c.ratio:.2f} < {c.floor}" for c in rows if not c.ok]
    assert not short, f"{name}: {short}"


@pytest.mark.parametrize("name", list(THEMES))
def test_selected_hovered_and_the_popup_tell_apart_by_measured_contrast(name: str) -> None:
    p = THEMES[name]
    c = colours(p)
    for ground in (p.panel_alt, p.panel):  # a popup's fill and a pane's
        selected = c["header"]
        hovered = composite(c["header_hovered"], ground)
        assert contrast_ratio(selected, ground) >= pal.SELECTED_FLOOR
        assert contrast_ratio(hovered, ground) >= pal.HOVERED_FLOOR
        if p.is_dark:
            assert contrast_ratio(selected, hovered) >= pal.APART_FLOOR
        else:  # a light hover is ~1.5:1, so it cannot be 1.25 apart and lighter: it is stronger
            assert contrast_ratio(selected, ground) < contrast_ratio(hovered, ground)
        assert contrast_ratio(p.text, selected) >= pal.TEXT_FLOOR
        assert contrast_ratio(p.text, hovered) >= pal.TEXT_FLOOR


def test_the_audit_reports_what_is_not_floored_and_says_why() -> None:
    rows = combo_contrasts(PPTMSTR)
    unfloored = [c for c in rows if c.floor is None]
    assert unfloored and all("(" in c.name for c in unfloored)  # each says why in its name
    assert all(isinstance(c, Contrast) and c.ratio >= 1.0 for c in rows)


def test_the_floors_catch_a_theme_that_fails() -> None:
    # Pptmstr's light `selection` on its popup: the defect the audit found (1.12:1).
    raw = contrast_ratio(PPTMSTR_LIGHT.selection, PPTMSTR_LIGHT.panel_alt)
    assert raw < pal.SELECTED_FLOOR
    # And the same palette with the step taken off would fail the audit's pair.
    bad = PPTMSTR_LIGHT.with_(selection=PPTMSTR_LIGHT.panel_alt)
    assert contrast_ratio(header_colours(bad).selected, bad.panel_alt) >= pal.SELECTED_FLOOR


# -- header_colours: pptmstr's values where they read, the least step where they do not -----------


@pytest.mark.parametrize("p", [PPTMSTR, PPTMSTR_HIGH_CONTRAST, CYBERPUNK])
def test_a_selection_that_reads_is_left_exactly_as_it_is(p: Palette) -> None:
    assert header_colours(p).selected == p.selection


def test_pptmstr_lights_selected_fill_is_the_lighter_bluer_one_the_operator_chose() -> None:
    # dq-e965b5a8f8d3: "Let's go with the lighter fill" (not A5B1C3, 1.85:1 on the popup).
    p = PPTMSTR_LIGHT
    got = header_colours(p).selected
    assert pal.hex_of(got) == "C1D8EF"
    popup, pane = (contrast_ratio(got, g) for g in (p.panel_alt, p.panel))
    assert pal.SELECTED_FLOOR <= popup < 1.3 and 1.4 <= pane < 1.5
    for g in pal.header_surfaces(p):  # lighter than the hover, which is the stronger state
        assert contrast_ratio(got, g) < contrast_ratio(composite(header_colours(p).hovered, g), g)
    # toward `accent`: bluer, each channel on the line from `selection` to `accent`
    for k in range(3):
        lo, hi = sorted((p.selection[k], p.accent[k]))
        assert lo - 0.005 <= got[k] <= hi + 0.005
    assert got[2] - got[0] > p.selection[2] - p.selection[0]


def test_pptmstr_lights_selected_fill_is_the_least_step_toward_accent() -> None:
    p = PPTMSTR_LIGHT
    got = header_colours(p).selected
    t = max(abs(got[k] - p.selection[k]) / abs(p.accent[k] - p.selection[k]) for k in range(3))
    less = pal.opaque8(mix(p.selection, p.accent, max(t - 0.004, 0.0)))
    assert any(contrast_ratio(less, g) < pal.SELECTED_FLOOR for g in pal.header_surfaces(p))


@pytest.mark.parametrize("p", [PLAIN])
def test_a_selection_that_does_not_read_is_stepped_toward_text_and_by_the_least(p: Palette) -> None:
    got = header_colours(p).selected
    assert got != p.selection
    # toward text: the step is along the line from selection to text
    for k in range(3):
        lo, hi = sorted((p.selection[k], p.text[k]))
        assert lo - 0.005 <= got[k] <= hi + 0.005
    # least: one step (0.1%) less does not read
    steps = max(
        abs(got[k] - p.selection[k]) / max(abs(p.text[k] - p.selection[k]), 1e-9) for k in range(3)
    )
    less = pal.opaque8(mix(p.selection, p.text, max(steps - 0.004, 0.0)))
    reads = all(
        contrast_ratio(less, g) >= pal.SELECTED_FLOOR
        and contrast_ratio(less, composite(header_colours(p).hovered, g)) >= pal.APART_FLOOR
        for g in pal.header_surfaces(p)
    )
    assert not reads


def test_hovered_and_held_are_pptmstrs_accent_and_focus_translucents() -> None:
    h = header_colours(PPTMSTR)
    assert h.hovered == (*PPTMSTR.accent[:3], 0.28)
    assert h.active == (*PPTMSTR.focus[:3], 0.35)


def test_apply_style_sets_the_header_slots_from_header_colours(sim: Sim) -> None:
    imgui.get_style().font_size_base = 16.0
    for p in THEMES.values():
        apply_style(p)
        s = imgui.get_style()
        h = header_colours(p)
        got = s.color_(imgui.Col_.header)
        assert (got.x, got.y, got.z) == pytest.approx(h.selected[:3], abs=1e-6)
        assert s.color_(imgui.Col_.header_hovered).w == pytest.approx(0.28)
        assert s.color_(imgui.Col_.header_active).w == pytest.approx(0.35)


def test_orbital_fields_read_on_their_panes_and_pptmstr_ones_are_unchanged() -> None:
    assert (PPTMSTR.dock_well, PPTMSTR_LIGHT.dock_well) == (
        pal.rgb(0x26282F),
        pal.rgb(0xE3E4E8),
    )
    for p in (CYBERPUNK, PLAIN):
        assert contrast_ratio(p.dock_well, p.bg) >= pal.FRAME_FLOOR
        assert contrast_ratio(p.dock_well, p.panel) >= pal.FRAME_FLOOR


# -- the wrapper ----------------------------------------------------------------------------------


@pytest.fixture
def ui(sim: Sim) -> Iterator[Sim]:
    imgui.get_style().font_size_base = 16.0
    apply_style(PPTMSTR)
    yield sim


class Rig:
    """One combo in the host window: its index, its changes, and where its items were drawn."""

    def __init__(self, current: int = 1, **kw: Any) -> None:
        self.current = current
        self.kw = kw
        self.changes: list[bool] = []
        self.at = (0.0, 0.0)
        self.items: dict[str, tuple[float, float]] = {}
        self.colours: dict[str, set[int]] = {}
        self.extra: Callable[[], None] | None = None

    def __call__(self) -> None:
        imgui.set_next_item_width(200.0)
        changed, self.current = combo("##c", self.current, ITEMS, **self.kw)
        self.changes.append(changed)
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        if lo.x < 400:  # the combo's own frame, not the last item of an open popup
            self.at = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)
        if self.extra is not None:
            self.extra()


def spy_items(monkeypatch: pytest.MonkeyPatch, rig: Rig) -> None:
    real = imgui.selectable

    def wrapped(label: str, selected: bool = False, *args: Any, **kw: Any) -> Any:
        out = real(label, selected, *args, **kw)
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        rig.items[label] = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)
        draw = imgui.get_window_draw_list()
        rig.colours[label] = {draw.vtx_buffer[k].col for k in range(len(draw.vtx_buffer))}
        return out

    monkeypatch.setattr(imgui, "selectable", wrapped)


def hover(ui: Sim, rig: Rig) -> None:
    ui.frames(2, rig)
    ui.mouse_move(*rig.at)
    ui.frames(3, rig)


def press(ui: Sim, rig: Rig, key: imgui.Key, *, shift: bool = False) -> None:
    held = SHIFT if shift else ()
    for k in held:
        ui.key(k, True)
    ui.frame(rig)
    ui.tap(key, rig, hold=1)
    ui.frames(2, rig)
    for k in held:
        ui.key(k, False)
    ui.frames(2, rig)


def test_down_and_up_step_a_hovered_combo_to_the_next_and_previous_item(ui: Sim) -> None:
    rig = Rig(current=1)
    hover(ui, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.current == 2
    press(ui, rig, imgui.Key.up_arrow)
    press(ui, rig, imgui.Key.up_arrow)
    assert rig.current == 0
    assert True in rig.changes
    assert ui.io.config_flags & NAV == 0


def test_it_never_wraps_and_shift_goes_ten_at_a_time_to_the_end(ui: Sim) -> None:
    rig = Rig(current=0)
    hover(ui, rig)
    press(ui, rig, imgui.Key.up_arrow)
    assert rig.current == 0
    press(ui, rig, imgui.Key.down_arrow, shift=True)
    assert rig.current == len(ITEMS) - 1
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.current == len(ITEMS) - 1


def test_left_and_right_do_nothing_to_a_combo(ui: Sim) -> None:
    rig = Rig(current=2)
    hover(ui, rig)
    press(ui, rig, imgui.Key.right_arrow)
    press(ui, rig, imgui.Key.left_arrow)
    assert rig.current == 2


def test_nothing_steps_a_combo_that_is_neither_hovered_nor_clicked(ui: Sim) -> None:
    rig = Rig(current=1)
    ui.frames(2, rig)
    ui.mouse_move(*AWAY)
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.current == 1


def test_opening_it_makes_it_the_last_clicked_and_a_click_elsewhere_ends_that(
    ui: Sim, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(current=1)
    spy_items(monkeypatch, rig)
    ui.frames(2, rig)
    ui.click(rig.at, rig)  # opens the list
    ui.frames(3, rig)
    assert "gamma" in rig.items
    ui.click(rig.items["gamma"], rig)  # chooses
    ui.frames(3, rig)
    assert rig.current == 2
    ui.mouse_move(*AWAY)
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.current == 3  # the pointer is away and it still answers
    ui.click(AWAY, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.current == 3


def test_the_keys_do_nothing_while_the_list_is_open(
    ui: Sim, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(current=1)
    spy_items(monkeypatch, rig)
    ui.frames(2, rig)
    ui.click(rig.at, rig)
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.current == 1
    assert ui.io.config_flags & NAV == 0


def test_a_click_on_the_item_in_force_is_not_a_change(
    ui: Sim, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(current=1)
    spy_items(monkeypatch, rig)
    ui.frames(2, rig)
    ui.click(rig.at, rig)
    ui.frames(3, rig)
    rig.changes.clear()
    ui.click(rig.items["beta"], rig)
    ui.frames(3, rig)
    assert rig.current == 1 and not any(rig.changes)


def test_a_text_field_being_typed_in_keeps_the_keys(ui: Sim) -> None:
    rig = Rig(current=1)
    text = ["abc"]

    def field() -> None:
        _, text[0] = imgui.input_text("##field", text[0])
        lo = imgui.get_item_rect_min()
        rig.items["field"] = (lo.x + 20.0, lo.y + 8.0)

    rig.extra = field
    ui.frames(2, rig)
    ui.click(rig.items["field"], rig)
    ui.frames(2, rig)
    assert ui.io.want_text_input
    ui.mouse_move(*rig.at)
    ui.frames(3, rig)
    press(ui, rig, imgui.Key.down_arrow)
    assert rig.current == 1


def test_in_a_scroll_area_the_combo_takes_up_and_down_and_the_area_does_not_scroll(
    ui: Sim,
) -> None:
    seen: dict[str, Any] = {"i": 1, "y": 0.0}

    def body() -> None:
        with scroll_area("A", (300.0, 150.0)) as area:
            imgui.set_next_item_width(150.0)
            _, seen["i"] = combo("##c", seen["i"], ITEMS)
            lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
            seen["at"] = ((lo.x + hi.x) / 2.0, (lo.y + hi.y) / 2.0)
            for n in range(60):
                imgui.text(f"row {n}")
        seen["y"] = area.scroll_y

    ui.frames(2, body)
    ui.mouse_move(*seen["at"])
    ui.frames(3, body)
    ui.tap(imgui.Key.down_arrow, body, hold=1)
    ui.frames(2, body)
    assert seen["i"] == 2
    assert seen["y"] == 0.0


def test_a_selected_item_has_the_focus_edge_bar_like_a_list_row(
    ui: Sim, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(current=2)
    spy_items(monkeypatch, rig)
    ui.frames(2, rig)
    ui.click(rig.at, rig)
    ui.frames(3, rig)
    focus = to_u32(PPTMSTR.focus)
    # The spy records as each item is submitted, so a bar drawn for an item shows up in the next.
    assert focus not in rig.colours["gamma"]  # not yet: the bar follows its selectable
    assert focus in rig.colours["delta"]
    assert abs(em(ROW_EDGE_BAR_EMS) - 3.0) < 1e-9
    # and the bar survives the pointer being on that item (ImGui paints it as hovered only)
    ui.mouse_move(*rig.items["gamma"])
    ui.frames(3, rig)
    assert focus in rig.colours["delta"]


def test_the_bar_takes_the_palette_given(ui: Sim, monkeypatch: pytest.MonkeyPatch) -> None:
    rig = Rig(current=2, palette=PPTMSTR_LIGHT)
    spy_items(monkeypatch, rig)
    ui.frames(2, rig)
    ui.click(rig.at, rig)
    ui.frames(3, rig)
    assert to_u32(PPTMSTR_LIGHT.focus) in rig.colours["delta"]
    assert to_u32(PPTMSTR.focus) not in rig.colours["delta"]


def test_the_popup_is_outlined_whatever_the_theme_and_the_style_is_put_back(
    ui: Sim, monkeypatch: pytest.MonkeyPatch
) -> None:
    sizes: list[float] = []
    real = imgui.selectable

    def wrapped(label: str, selected: bool = False, *args: Any, **kw: Any) -> Any:
        sizes.append(float(imgui.internal.get_current_window().window_border_size))
        return real(label, selected, *args, **kw)

    monkeypatch.setattr(imgui, "selectable", wrapped)
    rig = Rig(current=1)
    assert imgui.get_style().popup_border_size == 0.0  # pptmstr's default
    ui.frames(2, rig)
    ui.click(rig.at, rig)
    ui.frames(3, rig)
    assert sizes and sizes[-1] == 1.0
    assert imgui.get_style().popup_border_size == 0.0
