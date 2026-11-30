"""`apply_style`, the palette context, em sizes and the imscribe default rendering. Headless."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Iterator

import pytest
from imgui_bundle import imgui

import imfeel
from harness import Sim
from imfeel import fonts
from imfeel.fonts import (
    BOLD_FILE,
    DEFAULT_RENDERING,
    HEADINGS,
    Role,
    RoleStyle,
    Slot,
    em,
    heading_px,
    imscribe_palette,
    imscribe_theme,
    load_typeset_fonts,
    role_pitch,
    role_px,
)
from imfeel.palette import (
    CYBERPUNK,
    PPTMSTR,
    PPTMSTR_HIGH_CONTRAST,
    PPTMSTR_LIGHT,
    THEMES,
    button_colours,
    hex_of,
    to_imvec4,
)
from imfeel.theme import (
    METRICS,
    MODAL_DIM,
    apply_style,
    current_palette,
    resolve_palette,
    style_colours,
    use_palette,
)

NAV = imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value


def v2(v: imgui.ImVec2) -> tuple[float, float]:
    return (v.x, v.y)


def hex_of_vec(v: imgui.ImVec4) -> str:
    return "".join(f"{round(c * 255):02X}" for c in (v.x, v.y, v.z))


# -- apply_style ------------------------------------------------------------------------------


def test_apply_style_sets_pptmstrs_pixels_at_scale_one(sim: Sim) -> None:
    apply_style(PPTMSTR)
    s = imgui.get_style()
    assert (s.window_rounding, s.child_rounding) == (0.0, 0.0)
    assert (s.frame_rounding, s.grab_rounding, s.tab_rounding) == (5.0, 5.0, 5.0)
    assert (s.popup_rounding, s.scrollbar_rounding) == (4.0, 8.0)
    assert s.window_border_size == 1.0
    assert (s.popup_border_size, s.frame_border_size, s.child_border_size) == (0.0, 0.0, 1.0)
    assert v2(s.window_padding) == (8.0, 8.0)
    assert v2(s.frame_padding) == (9.0, 6.0)
    assert v2(s.item_spacing) == (8.0, 6.0)
    assert v2(s.cell_padding) == (6.0, 3.0)
    assert (s.scrollbar_size, s.scrollbar_padding, s.grab_min_size) == (16.0, 3.0, 10.0)


def test_an_outlined_palette_keeps_frame_and_popup_outlines(sim: Sim) -> None:
    apply_style(PPTMSTR_HIGH_CONTRAST)
    s = imgui.get_style()
    assert (s.popup_border_size, s.frame_border_size, s.child_border_size) == (1.0, 1.0, 2.0)
    apply_style(PPTMSTR)  # and back: nothing is left over from the other theme
    assert (s.popup_border_size, s.frame_border_size, s.child_border_size) == (0.0, 0.0, 1.0)


def test_scale_multiplies_every_em_value(sim: Sim) -> None:
    apply_style(PPTMSTR, scale=2.0)
    s = imgui.get_style()
    assert v2(s.frame_padding) == (18.0, 12.0)
    assert s.scrollbar_size == 32.0
    assert s.frame_rounding == 10.0
    assert s.window_border_size == 1.0  # a hairline stays one
    with pytest.raises(ValueError):
        apply_style(PPTMSTR, scale=0.0)


def test_apply_style_sets_the_palette_colours(sim: Sim) -> None:
    apply_style(PPTMSTR)
    s = imgui.get_style()
    c = imgui.Col_
    assert hex_of_vec(s.color_(c.text)) == "C9CEDC"
    assert hex_of_vec(s.color_(c.window_bg)) == "14161C"
    assert hex_of_vec(s.color_(c.child_bg)) == "1A1D26"
    assert hex_of_vec(s.color_(c.popup_bg)) == "21242F"
    assert hex_of_vec(s.color_(c.frame_bg)) == "26282F"  # dock_well
    assert hex_of_vec(s.color_(c.header)) == "2B3550"  # selection
    # buttons: the tinted opaque fills (computed from pptmstr's own theme.py)
    assert [hex_of_vec(s.color_(x)) for x in (c.button, c.button_hovered, c.button_active)] == [
        "2A4354",
        "325D72",
        "397690",
    ]
    assert hex_of_vec(s.color_(c.text_link)) == "4FC1E9"
    dim = s.color_(c.modal_window_dim_bg)
    assert (dim.x, dim.y, dim.z, round(dim.w, 2)) == (0.0, 0.0, 0.0, 0.45)
    assert tuple(MODAL_DIM) == (0.0, 0.0, 0.0, 0.45)
    assert round(s.color_(c.frame_bg_hovered).w, 2) == 0.18
    assert round(s.color_(c.header_hovered).w, 2) == 0.28


def test_every_style_colour_slot_round_trips_through_the_style(sim: Sim) -> None:
    for palette in THEMES.values():
        apply_style(palette)
        s = imgui.get_style()
        for slot, colour in style_colours(palette):
            want, got = to_imvec4(colour), s.color_(slot)
            assert (got.x, got.y, got.z, got.w) == pytest.approx((want.x, want.y, want.z, want.w))


def test_style_colours_are_complete_and_unique() -> None:
    slots = [slot for slot, _ in style_colours(PPTMSTR)]
    assert len(slots) == len(set(slots)) == 49  # pptmstr apply_style has 49 s(c.x, ...) calls


def test_buttons_come_from_button_tint() -> None:
    for palette in (PPTMSTR, PPTMSTR_LIGHT, CYBERPUNK):
        table = dict(style_colours(palette))
        b = button_colours(palette)
        assert table[imgui.Col_.button] == b.rest
        assert table[imgui.Col_.button_hovered] == b.hovered
        assert table[imgui.Col_.button_active] == b.active
        assert hex_of(b.rest) != hex_of(b.hovered) != hex_of(b.active)


def test_apply_style_is_idempotent_and_can_target_another_style(sim: Sim) -> None:
    apply_style(PPTMSTR)
    before = [v2(imgui.get_style().color_(slot)) for slot, _ in style_colours(PPTMSTR)]
    first = [(imgui.get_style().color_(slot).w) for slot, _ in style_colours(PPTMSTR)]
    apply_style(PPTMSTR)
    assert [v2(imgui.get_style().color_(slot)) for slot, _ in style_colours(PPTMSTR)] == before
    assert [imgui.get_style().color_(slot).w for slot, _ in style_colours(PPTMSTR)] == first
    other = imgui.Style()
    apply_style(PPTMSTR_LIGHT, style=other)
    assert hex_of_vec(other.color_(imgui.Col_.window_bg)) == "F4F5F8"
    assert hex_of_vec(imgui.get_style().color_(imgui.Col_.window_bg)) == "14161C"  # untouched


def test_apply_style_leaves_keyboard_navigation_alone(sim: Sim) -> None:
    io = imgui.get_io()
    assert io.config_flags & NAV == 0  # Dear ImGui's default, and pptmstr's on purpose
    before = io.config_flags
    for palette in THEMES.values():
        apply_style(palette)
    assert io.config_flags == before
    assert io.config_flags & NAV == 0
    # a host that did turn it on is not turned off either
    io.config_flags |= imgui.ConfigFlags_.nav_enable_keyboard.value
    apply_style(PPTMSTR)
    assert io.config_flags & imgui.ConfigFlags_.nav_enable_keyboard.value


def test_a_frame_runs_under_the_applied_style(sim: Sim) -> None:
    apply_style(PPTMSTR)
    sim.frame(lambda: imgui.button("Go"))
    assert imgui.get_style().frame_padding.y == 6.0


# -- the palette in force -----------------------------------------------------------------------


def test_current_palette_defaults_to_pptmstrs() -> None:
    assert current_palette() is PPTMSTR
    assert resolve_palette(None) is PPTMSTR


def test_use_palette_nests_and_restores() -> None:
    with use_palette(PPTMSTR_LIGHT) as outer:
        assert outer is PPTMSTR_LIGHT
        assert current_palette() is PPTMSTR_LIGHT
        with use_palette(CYBERPUNK):
            assert current_palette() is CYBERPUNK
        assert current_palette() is PPTMSTR_LIGHT
    assert current_palette() is PPTMSTR


def test_use_palette_restores_after_an_exception() -> None:
    with pytest.raises(RuntimeError):
        with use_palette(CYBERPUNK):
            raise RuntimeError("boom")
    assert current_palette() is PPTMSTR


def test_an_explicit_palette_wins_over_the_context() -> None:
    with use_palette(CYBERPUNK):
        assert resolve_palette(PPTMSTR_LIGHT) is PPTMSTR_LIGHT
        assert resolve_palette(None) is CYBERPUNK


def test_the_context_is_per_thread_and_per_task() -> None:
    seen: list[str] = []

    def worker() -> None:
        seen.append(current_palette().name)

    with use_palette(CYBERPUNK):
        t = threading.Thread(target=worker)
        t.start()
        t.join()
        assert current_palette() is CYBERPUNK

        async def task() -> str:
            with use_palette(PPTMSTR_LIGHT):
                await asyncio.sleep(0)
                return current_palette().name

        assert asyncio.run(task()) == "pptmstr_light"
        assert current_palette() is CYBERPUNK
    assert seen == ["pptmstr"]  # a fresh thread starts from the default, not from this one's scope


# -- em and the default rendering ---------------------------------------------------------------


def test_em_is_whole_pixels_of_the_font() -> None:
    assert em(0.5625, 16.0) == 9.0
    assert em(1.75, 16.0) == 28.0
    assert em(0.1875, 16.0) == 3.0
    assert em(1.0, 20.0) == 20.0
    assert em(0.3, 15.0) == 4.0  # 4.5 rounds as Python rounds, to even: pptmstr's `_px`


def test_em_reads_the_font_in_force_inside_a_frame(sim: Sim) -> None:
    sizes: list[float] = []
    sim.frame(lambda: sizes.append(em(2.0)))
    assert sizes == [2.0 * imgui.get_font_size()]


def test_metrics_in_ems_are_pptmstrs_pixels_at_sixteen() -> None:
    px = fonts.BASE_FONT_PX
    assert px == fonts.UI_FONT_PX == 16.0
    assert tuple(e * px for e in METRICS.frame_padding) == (9.0, 6.0)
    assert tuple(e * px for e in METRICS.item_spacing) == (8.0, 6.0)
    assert tuple(e * px for e in METRICS.window_padding) == (8.0, 8.0)
    assert METRICS.frame_rounding * px == 5.0
    assert METRICS.scrollbar_size * px == 16.0


def test_role_sizes_and_pitches_are_pptmstrs() -> None:
    # docs/DEFAULTS.md 6.2: every role at the body size; pitch = round-half-up(px * LEADING)
    for role in Role:
        assert role_px(role) == 16.0
    assert role_pitch(Role.PROSE) == 17.0
    assert role_pitch(Role.CODE_BLOCK) == 17.0
    assert role_pitch(Role.DIFF) == 18.0
    assert role_pitch(Role.TABLE) == 17.0
    assert [heading_px(h) for h in HEADINGS] == [22.0, 19.0, 17.0, 16.0, 16.0, 16.0]
    assert [role_pitch(Role.HEADING, tall=heading_px(h)) for h in HEADINGS] == [
        22.0, 19.0, 17.0, 16.0, 16.0, 16.0
    ]  # fmt: skip
    assert [(h.above, h.below) for h in HEADINGS][:3] == [(0.7, 0.3), (0.7, 0.3), (0.6, 0.25)]
    assert [h.face for h in HEADINGS] == [
        "PROSE_BOLD", "PROSE_BOLD", "PROSE_BOLD", "PROSE_BOLD", "PROSE_BOLD_ITALIC", "PROSE_ITALIC"
    ]  # fmt: skip
    assert DEFAULT_RENDERING.align == "LEFT" and DEFAULT_RENDERING.spacing == "FRENCH"
    assert DEFAULT_RENDERING.style(Role.PROSE) == RoleStyle(Slot.PROPORTIONAL)
    assert DEFAULT_RENDERING.style(Role.CODE_BLOCK) == RoleStyle(Slot.MONOSPACE)
    assert DEFAULT_RENDERING.style(Role.INLINE_CODE).slot is Slot.MONOSPACE


def test_a_scaled_and_stepped_rendering() -> None:
    big = fonts.RenderingConfig(
        scale=1.125,
        roles=((Role.PROSE, RoleStyle(Slot.PROPORTIONAL, 2)),),
    )
    assert big.live_body_px == 18.0  # 16 * 1.125
    assert role_px(Role.PROSE, big) == 20.0
    assert role_px(Role.CODE_BLOCK, big) == 18.0  # not named: the default's step 0
    assert role_pitch(Role.PROSE, big) == 21.0  # half_up(20 * 17/16 = 21.25)


def test_imscribe_palette_maps_the_roles() -> None:
    from imscribe import BlockKind

    scribe = imscribe_palette(PPTMSTR)
    assert scribe.page == PPTMSTR.u32("panel")
    assert scribe.ink == PPTMSTR.u32("text")
    assert scribe.rule == PPTMSTR.u32("border")
    assert scribe.link == PPTMSTR.u32("accent")
    assert scribe.highlight >> 24 == round(0.35 * 255)
    assert scribe.highlight & 0xFFFFFF == PPTMSTR.u32("focus") & 0xFFFFFF
    d = scribe.diff
    assert (d.add, d.remove, d.context, d.meta) == (
        PPTMSTR.u32("diff_add"),
        PPTMSTR.u32("diff_remove"),
        PPTMSTR.u32("diff_context"),
        PPTMSTR.u32("text"),
    )
    assert d.add_fill >> 24 == round(0.10 * 255) and d.add_emphasis >> 24 == round(0.20 * 255)
    assert d.gutter == PPTMSTR.u32("text")
    assert d.header == d.current == PPTMSTR.u32("accent")
    assert d.warning == PPTMSTR.u32("warn")
    roles = dict(scribe.roles)
    assert roles[BlockKind.HEADING_1] == roles[BlockKind.HEADING_6] == PPTMSTR.u32("accent")
    assert roles[BlockKind.QUOTE] == PPTMSTR.u32("text_dim")
    assert roles[BlockKind.CODE] == PPTMSTR.u32("diff_context")
    single = imscribe_palette(PPTMSTR, ink=(1.0, 0.0, 0.0, 1.0))
    assert single.ink == 0xFF0000FF and single.roles == () and single.link == scribe.link


@pytest.fixture
def typeset_fonts(sim: Sim) -> Iterator[bool]:
    """imscribe's faces loaded in the sim's context, and its process-wide state put back."""
    import imscribe
    from imscribe import Face, typesetter, unregister_font

    had = imscribe.registered_fonts().get(Face.CODE_BOLD)
    try:
        yield load_typeset_fonts()
    finally:
        typesetter.unload()
        if had is None:
            unregister_font(Face.CODE_BOLD)


def test_load_typeset_fonts_registers_the_vendored_bold(typeset_fonts: bool) -> None:
    import imscribe
    from imscribe import Face

    assert BOLD_FILE.is_file()
    assert typeset_fonts is True
    assert imscribe.ready()
    assert imscribe.registered_fonts()[Face.CODE_BOLD] == BOLD_FILE.resolve()


def test_imscribe_theme_sets_the_default_rendering(typeset_fonts: bool) -> None:
    from imscribe import BlockKind, Face, px_from_sp

    theme = imscribe_theme()
    b = theme.blocks
    assert px_from_sp(b[BlockKind.PARAGRAPH].leading) == pytest.approx(17.0, abs=0.01)
    assert px_from_sp(b[BlockKind.CODE].leading) == pytest.approx(17.0, abs=0.01)
    assert b[BlockKind.CODE].font.face is Face.CODE
    assert b[BlockKind.HEADING_1].font.face is Face.PROSE_BOLD
    assert b[BlockKind.HEADING_5].font.face is Face.PROSE_BOLD_ITALIC
    assert b[BlockKind.HEADING_6].font.face is Face.PROSE_ITALIC
    # heading leading is the pitch of its own size: 22, 19, 17, 16
    assert [px_from_sp(b[BlockKind[f"HEADING_{n}"]].leading) for n in (1, 2, 3, 4)] == [
        pytest.approx(x, abs=0.01) for x in (22.0, 19.0, 17.0, 16.0)
    ]
    assert b[BlockKind.HEADING_1].space_above > b[BlockKind.HEADING_4].space_above
    assert theme.faces.code_bold is Face.CODE_BOLD  # the registered monospace bold is used


def test_imscribe_theme_honours_a_monospace_prose_slot(typeset_fonts: bool) -> None:
    from imscribe import BlockKind, Face

    mono = fonts.RenderingConfig(
        roles=(
            (Role.PROSE, RoleStyle(Slot.MONOSPACE)),
            (Role.HEADING, RoleStyle(Slot.MONOSPACE)),
        )
    )
    theme = imscribe_theme(mono)
    assert theme.blocks[BlockKind.HEADING_1].font.face is Face.CODE_BOLD
    assert theme.blocks[BlockKind.HEADING_6].font.face is Face.CODE


def test_the_public_api_exports_the_theme_surface() -> None:
    for name in (
        "Palette", "THEMES", "apply_style", "use_palette", "current_palette", "em",
        "load_fonts", "DEFAULT_RENDERING", "imscribe_theme", "imscribe_palette",
    ):  # fmt: skip
        assert name in imfeel.__all__ and hasattr(imfeel, name)
