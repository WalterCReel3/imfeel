"""The palette as data: frozen, complete, distinct, and pptmstr's/orbital's values exactly."""

from __future__ import annotations

import dataclasses
import threading

import pytest

import imfeel
from imfeel import palette as palette_module
from imfeel.palette import (
    COLOUR_ROLES,
    CYBERPUNK,
    DEFAULT_PALETTE,
    DEFAULT_THEME,
    PLAIN,
    PPTMSTR,
    PPTMSTR_HIGH_CONTRAST,
    PPTMSTR_LIGHT,
    THEMES,
    Palette,
    button_colours,
    contrast_ratio,
    get_theme,
    hex_of,
    link_inks,
    mix,
    opaque8,
    rgb,
    rgba8,
    scrollbar_alphas,
    to_imvec4,
    to_u32,
    well_colours,
    with_alpha,
)

# Hex per role, lifted from pptmstr/theme.py DARK / LIGHT / HIGH_CONTRAST (docs/DEFAULTS.md 3.1).
# The `syntax_*` roles hold the values of the state roles pptmstr borrows for code.
PPTMSTR_HEX = {
    "pptmstr": {
        "bg": "14161C",
        "panel": "1A1D26",
        "panel_alt": "21242F",
        "well": "1A1D26",
        "dock_well": "26282F",
        "border": "323848",
        "selection": "2B3550",
        "text": "C9CEDC",
        "text_dim": "7C8397",
        "hint": "888EA1",
        "dialog_hint": "7D8497",
        "text_strong": "F0F3FA",
        "accent": "4FC1E9",
        "focus": "C77DFF",
        "warn": "E8B339",
        "danger": "E5484D",
        "ok": "4EC97E",
        "diff_add": "4EC97E",
        "diff_remove": "E5484D",
        "diff_context": "7C8397",
        "syntax_keyword": "B39DFF",
        "syntax_string": "4EC97E",
        "syntax_number": "E07B39",
        "syntax_function": "8AB4F8",
    },
    "pptmstr_light": {
        "bg": "F4F5F8",
        "panel": "FFFFFF",
        "panel_alt": "EBEDF2",
        "well": "FFFFFF",
        "dock_well": "E3E4E8",
        "border": "C4C9D4",
        "selection": "D3E2F7",
        "text": "1F232C",
        "text_dim": "5E6675",
        "hint": "5E6675",
        "dialog_hint": "5E6675",
        "text_strong": "0A0D14",
        "accent": "0C6E9E",
        "focus": "7A28C4",
        "warn": "8A5A00",
        "danger": "B3211F",
        "ok": "1A6E3C",
        "diff_add": "1A6E3C",
        "diff_remove": "B3211F",
        "diff_context": "5E6675",
        "syntax_keyword": "5B3FBF",
        "syntax_string": "1A6E3C",
        "syntax_number": "9A4A0A",
        "syntax_function": "2A4FA8",
    },
    "pptmstr_high_contrast": {
        "bg": "000000",
        "panel": "000000",
        "panel_alt": "101010",
        "well": "000000",
        "dock_well": "1A1A1A",
        "border": "FFFFFF",
        "selection": "0050B3",
        "text": "FFFFFF",
        "text_dim": "C0C0C0",
        "hint": "C0C0C0",
        "dialog_hint": "C0C0C0",
        "text_strong": "FFFFFF",
        "accent": "00E5FF",
        "focus": "FF66FF",
        "warn": "FFD400",
        "danger": "FF6B6B",
        "ok": "4CFF88",
        "diff_add": "4CFF88",
        "diff_remove": "FF6B6B",
        "diff_context": "C0C0C0",
        "syntax_keyword": "D7A0FF",
        "syntax_string": "4CFF88",
        "syntax_number": "FFA23E",
        "syntax_function": "8FB8FF",
    },
}


def test_roles_are_the_declared_colour_fields() -> None:
    declared = [f.name for f in dataclasses.fields(Palette) if f.type == "RGBA"]
    assert list(COLOUR_ROLES) == declared
    assert len(COLOUR_ROLES) == len(set(COLOUR_ROLES)) == 24
    for needed in (
        "bg",
        "panel",
        "panel_alt",
        "well",
        "dock_well",
        "border",
        "selection",
        "text",
        "text_dim",
        "hint",
        "dialog_hint",
        "text_strong",
        "accent",
        "focus",
        "warn",
        "danger",
        "ok",
        "diff_add",
        "diff_remove",
        "diff_context",
    ):
        assert needed in COLOUR_ROLES


@pytest.mark.parametrize("name", list(THEMES))
def test_every_theme_defines_every_role(name: str) -> None:
    p = THEMES[name]
    for role in COLOUR_ROLES:
        value = p.colour(role)
        assert len(value) == 4 and all(0.0 <= c <= 1.0 for c in value), (name, role)
    assert 0.0 <= p.button_tint <= 1.0


def test_palette_is_frozen_and_hashable() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        PPTMSTR.accent = (1.0, 0.0, 0.0, 1.0)  # type: ignore[misc]
    assert hash(PPTMSTR) == hash(PPTMSTR.with_())
    assert {PPTMSTR: 1}[PPTMSTR.with_()] == 1


def test_themes_are_distinct_and_named_by_key() -> None:
    assert list(THEMES) == [
        "pptmstr",
        "pptmstr_light",
        "pptmstr_high_contrast",
        "cyberpunk",
        "plain",
    ]
    assert all(key == p.name for key, p in THEMES.items())
    palettes = list(THEMES.values())
    for i, a in enumerate(palettes):
        for b in palettes[i + 1 :]:
            assert a != b
            differing = [r for r in COLOUR_ROLES if a.colour(r) != b.colour(r)]
            assert len(differing) > 10, (a.name, b.name)


def test_the_registry_is_read_only_and_the_default_is_pptmstr() -> None:
    with pytest.raises(TypeError):
        THEMES["mine"] = PPTMSTR  # type: ignore[index]
    assert DEFAULT_THEME == "pptmstr"
    assert DEFAULT_PALETTE is PPTMSTR
    assert get_theme("plain") is PLAIN
    with pytest.raises(KeyError):
        get_theme("nope")


def test_there_is_no_module_level_current_palette() -> None:
    """The brief: palette data is passed or contextual, never a global panels import."""
    for module in (palette_module, imfeel):
        assert not hasattr(module, "P")
        assert not hasattr(module, "set_theme")
        assert not hasattr(module, "set_palette")


@pytest.mark.parametrize("name", list(PPTMSTR_HEX))
def test_pptmstr_values_are_exact(name: str) -> None:
    p = THEMES[name]
    assert set(PPTMSTR_HEX[name]) == set(COLOUR_ROLES)
    for role, hex_value in PPTMSTR_HEX[name].items():
        assert hex_of(p.colour(role)) == hex_value, (name, role)
        assert p.colour(role)[3] == 1.0
    assert PPTMSTR.button_tint == 0.20
    assert PPTMSTR_LIGHT.button_tint == 0.36
    assert PPTMSTR_HIGH_CONTRAST.button_tint == 0.20
    assert (PPTMSTR.is_dark, PPTMSTR_LIGHT.is_dark, PPTMSTR_HIGH_CONTRAST.is_dark) == (
        True,
        False,
        True,
    )
    assert [p.outlined for p in (PPTMSTR, PPTMSTR_LIGHT, PPTMSTR_HIGH_CONTRAST)] == [
        False,
        False,
        True,
    ]


def test_orbital_values_are_exact_and_the_gaps_follow_the_stated_rule() -> None:
    assert CYBERPUNK.bg == rgba8(6, 9, 14)
    assert hex_of(CYBERPUNK.accent) == "22E0F0"
    assert hex_of(CYBERPUNK.focus) == "FF3D9A"
    assert hex_of(CYBERPUNK.warn) == "FFB020"
    assert hex_of(CYBERPUNK.text_dim) == "688896"
    assert hex_of(PLAIN.bg) == "202225"
    assert hex_of(PLAIN.accent) == "5E9CDC"
    assert hex_of(PLAIN.focus) == "DCA050"
    assert hex_of(PLAIN.warn) == "D6765C"
    assert CYBERPUNK.extra("grid") == rgba8(24, 58, 70)
    assert PLAIN.extra("land_fill") == rgba8(56, 60, 66)
    with pytest.raises(KeyError):
        PPTMSTR.extra("grid")
    # the proposal of docs/DEFAULTS.md 3.5
    for p in (CYBERPUNK, PLAIN):
        assert p.well == p.panel
        # panel_alt stepped toward text until a field reads at FRAME_FLOOR on bg and panel
        # (it was panel_alt itself: 1.05:1 on a cyberpunk pane; docs/DECISIONS.md, round two)
        assert p.dock_well != p.panel_alt
        assert contrast_ratio(p.dock_well, p.bg) >= palette_module.FRAME_FLOOR
        assert contrast_ratio(p.dock_well, p.panel) >= palette_module.FRAME_FLOOR
        assert p.selection == mix(p.panel, p.focus, 0.28)
        assert p.hint == p.dialog_hint == p.text_dim
        assert p.text_strong == p.text
        assert p.danger == p.warn
        assert p.button_tint == 0.10


def test_with_derives_a_variant_and_checks_it() -> None:
    red = (1.0, 0.0, 0.0, 1.0)
    variant = PPTMSTR.with_(accent=red, name="pptmstr_red")
    assert variant.accent == red and variant.name == "pptmstr_red"
    assert variant.panel == PPTMSTR.panel
    assert PPTMSTR.accent != red  # the original is untouched
    with pytest.raises(TypeError):
        PPTMSTR.with_(no_such_role=red)
    with pytest.raises(ValueError):
        PPTMSTR.with_(accent=(2.0, 0.0, 0.0, 1.0))
    with pytest.raises(ValueError):
        PPTMSTR.with_(accent=(1.0, 0.0, 0.0))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        PPTMSTR.with_(button_tint=1.5)
    with pytest.raises(KeyError):
        PPTMSTR.colour("button_tint")  # not a colour role


def test_colour_conversions() -> None:
    assert rgb(0x4FC1E9) == (0x4F / 255.0, 0xC1 / 255.0, 0xE9 / 255.0, 1.0)
    assert to_u32((1.0, 0.0, 0.0, 1.0)) == 0xFF0000FF  # ImU32 is ABGR
    assert to_u32((0.0, 1.0, 0.0, 0.5)) == (128 << 24) | (255 << 8)
    assert PPTMSTR.u32("accent") == (0xFF << 24) | (0xE9 << 16) | (0xC1 << 8) | 0x4F
    v = to_imvec4(with_alpha(PPTMSTR.accent, 0.25))
    assert (round(v.x * 255), round(v.y * 255), round(v.z * 255), v.w) == (0x4F, 0xC1, 0xE9, 0.25)
    assert PPTMSTR.vec4("text").x == pytest.approx(0xC9 / 255.0)
    assert mix((0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0, 0.1), 0.25) == (0.25, 0.25, 0.25, 1.0)
    assert opaque8((0.5, 0.5, 0.5, 0.2))[3] == 1.0
    assert contrast_ratio((0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0, 1.0)) == pytest.approx(21.0)


# Computed by importing pptmstr's own theme.py and calling link_inks / mixed
# (docs/DEFAULTS.md 3.3, 3.4).
LINKS = {
    "pptmstr": ("4FC1E9", "95C9E1", "C9CEDC", "848B9E"),
    "pptmstr_light": ("0C6E9E", "0E6490", "105A81", "5E6675"),
    "pptmstr_high_contrast": ("00E5FF", "71F1FF", "BDF9FF", "C0C0C0"),
}
BUTTONS = {
    "pptmstr": ("2A4354", "325D72", "397690"),
    "pptmstr_light": ("9BBFD4", "77ABC6", "5397B9"),
    "pptmstr_high_contrast": ("0D3B40", "0A5D66", "087F8C"),
}
WELLS_HOVER_ACTIVE = {
    "pptmstr": ("243B49", "294B5D"),
    "pptmstr_light": ("D3E5EE", "BBD6E4"),
    "pptmstr_high_contrast": ("00292E", "004047"),
}
# The scrollbar column of docs/DEFAULTS.md 3.4 *without* terminal_bg (imfeel has no terminal).
SCROLLBAR = {
    "pptmstr": (0.09, 0.55),
    "pptmstr_light": (0.10, 0.54),
    "pptmstr_high_contrast": (0.10, 0.31),
}


@pytest.mark.parametrize("name", list(LINKS))
def test_link_inks_match_pptmstr(name: str) -> None:
    inks = link_inks(THEMES[name])
    got = tuple(hex_of(c) for c in (inks.rest, inks.hovered, inks.pressed, inks.disabled))
    assert got == LINKS[name]


@pytest.mark.parametrize("name", list(LINKS))
def test_button_and_well_colours_match_pptmstr(name: str) -> None:
    b = button_colours(THEMES[name])
    assert tuple(hex_of(c) for c in (b.rest, b.hovered, b.active)) == BUTTONS[name]
    w = well_colours(THEMES[name])
    assert w.rest == THEMES[name].well
    assert (hex_of(w.hovered), hex_of(w.active)) == WELLS_HOVER_ACTIVE[name]


@pytest.mark.parametrize("name", list(SCROLLBAR))
def test_scrollbar_alphas_match_pptmstr(name: str) -> None:
    assert scrollbar_alphas(THEMES[name]) == pytest.approx(SCROLLBAR[name])


@pytest.mark.parametrize("name", list(THEMES))
def test_links_read_and_move_away_from_the_ground(name: str) -> None:
    p = THEMES[name]
    inks = link_inks(p)
    grounds = (p.bg, p.panel, p.panel_alt)

    def off(colour: tuple[float, float, float, float]) -> float:
        return min(contrast_ratio(colour, g) for g in grounds)

    assert off(inks.rest) >= 4.5
    assert off(inks.disabled) >= 4.5
    assert off(inks.hovered) >= off(inks.rest)
    assert off(inks.pressed) >= off(inks.hovered)


def test_derived_inks_are_memoised_per_palette() -> None:
    assert link_inks(PPTMSTR) is link_inks(PPTMSTR)
    assert link_inks(PPTMSTR) is link_inks(PPTMSTR.with_(name="renamed"))  # same colours, same inks
    assert link_inks(PPTMSTR.with_(accent=(1.0, 0.0, 0.0, 1.0))) is not link_inks(PPTMSTR)


def test_a_palette_can_be_shared_across_threads() -> None:
    out: list[bool] = []
    t = threading.Thread(target=lambda: out.append(link_inks(PPTMSTR) == link_inks(PPTMSTR)))
    t.start()
    t.join()
    assert out == [True]
