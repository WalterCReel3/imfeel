"""
The semantic palette, as data.

A `Palette` is a frozen dataclass of named roles, each an RGBA float tuple.
**There is no module-level "current palette" here**, and none that a panel
imports: a palette is passed explicitly (`palette=`) or read from the context
(`imfeel.theme.current_palette`). pptmstr and orbital both have a module-level
proxy `P`; that is the shape imfeel does not adopt (decision recorded in
docs/DECISIONS.md).

Roles are named for their job, never for the colour they hold. Three accent
jobs, one colour each (pptmstr's rule, orbital's too): `accent` is structure and
live values, `focus` is selection only, `warn` is attention only. "If everything
glows, nothing reads as important."

What is here, in order: colour helpers (`rgb`, `mix`, `contrast_ratio`, ...),
`Palette`, the derived inks every theme needs and that are worked out from the
roles rather than stored (`link_inks`, `scrollbar_alphas`, `button_colours`,
`well_colours`), and the `THEMES` registry: pptmstr's palette as the default,
plus pptmstr's light and high-contrast, plus orbital's two.

Values are lifted from `docs/DEFAULTS.md`, which cites pptmstr's `theme.py` and
orbital's `theme.py` for each.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from functools import lru_cache
from types import MappingProxyType
from typing import Any

from imgui_bundle import imgui

RGBA = tuple[float, float, float, float]
"""Red, green, blue, alpha, each in 0..1 (what `imgui.ImVec4` holds)."""


# -- colour helpers ------------------------------------------------------------------


def rgb(hex_rgb: int, alpha: float = 1.0) -> RGBA:
    """A colour from `0xRRGGBB` (pptmstr's `col`)."""
    return (
        ((hex_rgb >> 16) & 0xFF) / 255.0,
        ((hex_rgb >> 8) & 0xFF) / 255.0,
        (hex_rgb & 0xFF) / 255.0,
        alpha,
    )


def rgba8(r: int, g: int, b: int, a: float = 1.0) -> RGBA:
    """A colour from 0..255 channels (orbital's `rgba`)."""
    return (r / 255.0, g / 255.0, b / 255.0, a)


def to_imvec4(colour: RGBA) -> imgui.ImVec4:
    """`colour` as the `ImVec4` widget calls take. Needs no ImGui context."""
    return imgui.ImVec4(*colour)


def to_u32(colour: RGBA) -> int:
    """
    `colour` packed as ImGui's `ImU32` (ABGR), for draw-list calls.

    Channels are rounded as Dear ImGui's own `ColorConvertFloat4ToU32` does:
    `(int)(x * 255 + 0.5)`, clamped. Computed in Python so it needs no context.
    """

    def channel(value: float) -> int:
        return max(0, min(255, int(value * 255.0 + 0.5)))

    r, g, b, a = (channel(c) for c in colour)
    return r | (g << 8) | (b << 16) | (a << 24)


def with_alpha(colour: RGBA, alpha: float) -> RGBA:
    """The same colour with its alpha replaced (pptmstr's and orbital's `dim`)."""
    return (colour[0], colour[1], colour[2], alpha)


def mix(base: RGBA, over: RGBA, alpha: float) -> RGBA:
    """
    What `over` at `alpha` shows as when drawn on `base`, opaque (pptmstr's `mixed`).

    `base + (over - base) * alpha` per channel; the result's alpha is 1.
    """
    return (
        base[0] + (over[0] - base[0]) * alpha,
        base[1] + (over[1] - base[1]) * alpha,
        base[2] + (over[2] - base[2]) * alpha,
        1.0,
    )


def opaque8(colour: RGBA) -> RGBA:
    """An opaque colour with every channel rounded to 8 bits, as a hex literal would be."""
    r, g, b = (round(channel * 255.0) / 255.0 for channel in colour[:3])
    return (r, g, b, 1.0)


def relative_luminance(colour: RGBA) -> float:
    """WCAG 2.1 relative luminance of the colour's RGB."""

    def channel(value: float) -> float:
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in colour[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: RGBA, b: RGBA) -> float:
    """WCAG contrast ratio, 1.0 (identical) to 21.0 (black on white)."""
    la, lb = relative_luminance(a), relative_luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def hex_of(colour: RGBA) -> str:
    """`RRGGBB` of the colour's RGB, for labels."""
    return "".join(f"{round(c * 255.0):02X}" for c in colour[:3])


# -- the palette -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Palette:
    """
    The role table. Every colour field is a role; none is named for the colour it holds.

    A role that only some themes define would render as a crash or an invisible
    widget in the others, so every role is required and `__post_init__` checks
    each is a well-formed RGBA.

    Hashable (all fields are immutable values), so derived inks are memoised on
    the palette itself and a theme switch needs nothing cleared.
    """

    name: str
    display_name: str
    is_dark: bool

    # surfaces
    bg: RGBA
    """A window's ground."""
    panel: RGBA
    """A child's fill, and the page imscribe text is set on."""
    panel_alt: RGBA
    """A popup's fill, a hovered row's, a button's base."""
    well: RGBA
    """Fill of an input *in a modal* (stands on `panel_alt`)."""
    dock_well: RGBA
    """Fill of an input *on a pane* (stands on `bg`); ImGui's `frame_bg`."""
    border: RGBA
    selection: RGBA
    """Fill of a selected row (`Col_.header`)."""

    # text
    text: RGBA
    text_dim: RGBA
    """Secondary text, and ImGui's `text_disabled`."""
    hint: RGBA
    """Placeholder in an empty field on a pane (`text_dim` stepped toward `text` to read)."""
    dialog_hint: RGBA
    """The same, for a field in a modal (`well`)."""
    text_strong: RGBA

    # accents: three jobs, one colour each
    accent: RGBA
    focus: RGBA
    warn: RGBA
    danger: RGBA
    ok: RGBA

    # diffs
    diff_add: RGBA
    diff_remove: RGBA
    diff_context: RGBA

    # code. Reserved for highlighted code: imfeel ships no lexer, so nothing in
    # the library reads these; they are here so a host's highlighter and the
    # palette share one place. Values are the roles pptmstr borrows for syntax.
    syntax_keyword: RGBA
    syntax_string: RGBA
    syntax_number: RGBA
    syntax_function: RGBA

    button_tint: float
    """
    Not a colour: how far a button at rest is from `panel_alt` toward `accent`.
    Hovered and held are each `BUTTON_STEP` further. 0.20, and 0.36 on light,
    whose buttons at 0.20 are 1.41:1 on the pane against 1.75 on dark.
    """

    outlined: bool = False
    """Whether frames and popups keep an outline (high contrast: the only panel edge there is)."""

    extras: tuple[tuple[str, RGBA], ...] = ()
    """App-specific colours that are not roles (orbital's map colours), by name."""

    def __post_init__(self) -> None:
        for role in COLOUR_ROLES:
            value = getattr(self, role)
            ok = (
                isinstance(value, tuple)
                and len(value) == 4
                and all(isinstance(c, float) and 0.0 <= c <= 1.0 for c in value)
            )
            if not ok:
                raise ValueError(
                    f"palette {self.name!r}: role {role!r} is not an RGBA in 0..1: {value!r}"
                )
        if not 0.0 <= self.button_tint <= 1.0:
            raise ValueError(f"palette {self.name!r}: button_tint {self.button_tint!r} not in 0..1")

    def with_(self, **changes: Any) -> Palette:
        """
        A derived variant: this palette with the named fields replaced.

        Unknown field names raise `TypeError`; replaced colours are checked as at
        construction. The name is kept unless `name=` is given, so give one when
        the variant is to be told apart.
        """
        return replace(self, **changes)

    def colour(self, role: str) -> RGBA:
        """The RGBA of a colour role, by name (`KeyError` for a name that is not one)."""
        if role not in COLOUR_ROLES:
            raise KeyError(role)
        value: RGBA = getattr(self, role)
        return value

    def vec4(self, role: str) -> imgui.ImVec4:
        """A colour role as an `ImVec4`."""
        return to_imvec4(self.colour(role))

    def u32(self, role: str) -> int:
        """A colour role as an `ImU32`."""
        return to_u32(self.colour(role))

    def extra(self, name: str) -> RGBA:
        """An app-specific colour by name (`KeyError` if the palette has none)."""
        for key, value in self.extras:
            if key == name:
                return value
        raise KeyError(name)


COLOUR_ROLES: tuple[str, ...] = tuple(f.name for f in fields(Palette) if f.type == "RGBA")
"""Every colour role of a `Palette`, in declaration order (the demo's swatches)."""


# -- derived inks -----------------------------------------------------------------------
#
# Worked out from the roles, not stored, so a theme is still only a table of roles.
# Memoised on the (hashable) palette: a theme switch needs nothing cleared and a
# frame pays a dict lookup.

BUTTON_STEP = 0.16
"""How much further toward `accent` a button is hovered, and again while held, than at rest."""

WELL_HOVERED = 0.18
"""How far a well moves toward `accent` under the pointer."""

WELL_ACTIVE = 0.28
"""How far a well moves toward `accent` while held."""

LINK_FLOOR = 4.5
"""What a link's text reads at on its surface, in every state."""

LINK_RISE = 1.15
"""A hovered link is this many times as far off the ground as it was at rest (and again held)."""

LINK_STEPS = 1000

SCROLLBAR_TRACK_FLOOR = 1.2
"""What a scrollbar's track reads at against every surface a bar stands on."""

SCROLLBAR_GRAB_FLOOR = 1.9
"""What the grab reads at against the track it is drawn over (or the bare surface)."""

SCROLLBAR_STEPS = 100


@dataclass(frozen=True, slots=True)
class LinkInks:
    """A link's text in each state. The underline is the text's ink; a disabled link has none."""

    rest: RGBA
    hovered: RGBA
    pressed: RGBA
    disabled: RGBA


def _toward_text(ink: RGBA, text: RGBA, grounds: tuple[RGBA, ...], floor: float) -> RGBA:
    """`ink`, or the least step of it toward `text` that reads at `floor` on every ground."""
    for step in range(LINK_STEPS + 1):
        tried = opaque8(mix(ink, text, step / LINK_STEPS))
        if min(contrast_ratio(tried, ground) for ground in grounds) >= floor:
            return tried
    return text


@lru_cache(maxsize=128)
def _link_inks(ink: RGBA, text: RGBA, dim: RGBA, grounds: tuple[RGBA, ...]) -> LinkInks:
    def off(colour: RGBA) -> float:
        return min(contrast_ratio(colour, ground) for ground in grounds)

    rest = _toward_text(ink, text, grounds, LINK_FLOOR)
    hovered = _toward_text(rest, text, grounds, off(rest) * LINK_RISE)
    pressed = _toward_text(hovered, text, grounds, off(hovered) * LINK_RISE)
    disabled = _toward_text(dim, text, grounds, LINK_FLOOR)
    return LinkInks(rest, hovered, pressed, disabled)


def link_inks(
    palette: Palette, *, ink: RGBA | None = None, grounds: tuple[RGBA, ...] | None = None
) -> LinkInks:
    """
    A link's inks on `grounds`: by default `accent` on the surfaces a link stands
    on (`bg`, `panel`, `panel_alt`), moving toward `text`.

    - `rest`: `ink`, or the least step of it toward `text` that reads at
      `LINK_FLOOR` on every ground.
    - `hovered`, `pressed`: each the least further step toward `text` that is
      `LINK_RISE` times the one before off the ground, so a state moves *away*
      from the surface and never toward it (Dear ImGui's `text_link` brightens
      toward the ground on a light theme: 5.15:1 to 3.32 and 2.85). Where `text`
      is reached first, the state is `text`.
    - `disabled`: `text_dim`, or the least step of it at the floor. Told from the
      others by its ink and by having no underline.
    """
    return _link_inks(
        palette.accent if ink is None else ink,
        palette.text,
        palette.text_dim,
        (palette.bg, palette.panel, palette.panel_alt) if grounds is None else grounds,
    )


def scrollbar_surfaces(palette: Palette) -> tuple[RGBA, ...]:
    """
    Every colour a scrollbar is drawn over: a window's ground, a child's fill, a
    popup's, a text box's on a pane and in a modal.

    pptmstr also counts its tool block's terminal ground; imfeel has none, so
    dark's track is 0.09 here and 0.11 there (docs/DEFAULTS.md 3.4).
    """
    return (palette.bg, palette.panel, palette.panel_alt, palette.dock_well, palette.well)


@lru_cache(maxsize=128)
def _scrollbar_alphas(
    text: RGBA, text_dim: RGBA, surfaces: tuple[RGBA, ...]
) -> tuple[float, float]:
    def least(over: RGBA, grounds: tuple[RGBA, ...], floor: float) -> float:
        for step in range(SCROLLBAR_STEPS + 1):
            alpha = step / SCROLLBAR_STEPS
            if all(
                contrast_ratio(opaque8(mix(ground, over, alpha)), ground) >= floor
                for ground in grounds
            ):
                return alpha
        return 1.0

    track = least(text, surfaces, SCROLLBAR_TRACK_FLOOR)
    tracks = tuple(opaque8(mix(ground, text, track)) for ground in surfaces)
    # And over the bare surfaces: a modal draws no track.
    return track, least(text_dim, tracks + surfaces, SCROLLBAR_GRAB_FLOOR)


def scrollbar_alphas(palette: Palette) -> tuple[float, float]:
    """
    The alphas of the scrollbar track (`text` over the surface) and grab (`text_dim`
    over the track), each the smallest 0.01 step that clears its floor on every
    surface (`scrollbar_surfaces`).

    Translucent and not a colour, because the bar stands on several surfaces and no
    one opaque track is a step off all of them.
    """
    return _scrollbar_alphas(palette.text, palette.text_dim, scrollbar_surfaces(palette))


@dataclass(frozen=True, slots=True)
class ButtonColours:
    """A button's fill at rest, under the pointer and held; opaque, so no outline is needed."""

    rest: RGBA
    hovered: RGBA
    active: RGBA


def button_colours(palette: Palette) -> ButtonColours:
    """`mix(panel_alt, accent, button_tint + k * BUTTON_STEP)` for k = 0, 1, 2."""
    tint = palette.button_tint
    return ButtonColours(
        mix(palette.panel_alt, palette.accent, tint),
        mix(palette.panel_alt, palette.accent, tint + BUTTON_STEP),
        mix(palette.panel_alt, palette.accent, tint + 2.0 * BUTTON_STEP),
    )


@dataclass(frozen=True, slots=True)
class WellColours:
    """An input's fill in a modal: `well`, and toward `accent` hovered and held, opaque."""

    rest: RGBA
    hovered: RGBA
    active: RGBA


def well_colours(palette: Palette) -> WellColours:
    """Opaque, because behind a modal's field is the modal's surface and not the field."""
    return WellColours(
        palette.well,
        mix(palette.well, palette.accent, WELL_HOVERED),
        mix(palette.well, palette.accent, WELL_ACTIVE),
    )


FRAME_FLOOR = 1.12
"""What a field or combo frame at rest reads at against the window and the pane it stands on."""

SELECTED_FLOOR = 1.25
"""What a selected row (or combo item) fills at against the popup and the pane it is on."""

HOVERED_FLOOR = 1.4
"""What a hovered row (or combo item), and a held one, fills at against the same grounds."""

APART_FLOOR = 1.25
"""What a selected row and a hovered one read at against each other."""

TEXT_FLOOR = 4.5
"""What text reads at on a row's fill in every state, and a combo's frame."""

BAR_FLOOR = 3.0
"""What the selected row's edge bar (`focus`) reads at against the popup (WCAG's 3:1 non-text)."""

BAR_ON_FILL_FLOOR = 2.5
"""And against the selected fill it is drawn on, which has been stepped toward `text` for the
floors above: plain's focus (amber) cannot reach 3 there and keep the fill off the hover."""

HEADER_STEPS = 1000


@dataclass(frozen=True, slots=True)
class HeaderColours:
    """
    ImGui's `header`, `header_hovered`, `header_active`: a selected row or combo item, one
    under the pointer, one held. `hovered` and `active` are translucent (over the surface),
    `selected` is opaque.
    """

    selected: RGBA
    hovered: RGBA
    active: RGBA


def composite(over: RGBA, ground: RGBA) -> RGBA:
    """What `over`, at its own alpha, shows as on an opaque `ground`: `mix(ground, over, alpha)`."""
    return mix(ground, over, over[3])


def header_surfaces(palette: Palette) -> tuple[RGBA, ...]:
    """What a row stands on: a popup's fill (a combo's list, a menu) and a pane's (`list_view`)."""
    return (palette.panel_alt, palette.panel)


@lru_cache(maxsize=128)
def _header_colours(
    selection: RGBA,
    text: RGBA,
    accent: RGBA,
    focus: RGBA,
    grounds: tuple[RGBA, ...],
    is_dark: bool,
) -> HeaderColours:
    hovered = with_alpha(accent, 0.28)
    active = with_alpha(focus, 0.35)
    # A light theme's hover is only about 1.5:1 off its surfaces, so a selected fill that is
    # `SELECTED_FLOOR` off them cannot also be `APART_FLOOR` off the hover and stay lighter
    # than it (1.25 x 1.25 > 1.5). The operator chose the lighter fill (DECISIONS): there the
    # selected fill steps toward `accent` and the hover is the stronger state, not 1.25 apart.
    toward = text if is_dark else accent

    def reads(fill: RGBA) -> bool:
        return all(
            contrast_ratio(fill, ground) >= SELECTED_FLOOR
            and (
                contrast_ratio(fill, composite(hovered, ground)) >= APART_FLOOR
                if is_dark
                else contrast_ratio(fill, ground)
                < contrast_ratio(composite(hovered, ground), ground)
            )
            and contrast_ratio(text, fill) >= TEXT_FLOOR
            and contrast_ratio(focus, fill) >= BAR_ON_FILL_FLOOR
            for ground in grounds
        )

    for step in range(HEADER_STEPS + 1):
        tried = selection if step == 0 else opaque8(mix(selection, toward, step / HEADER_STEPS))
        if reads(tried):
            return HeaderColours(tried, hovered, active)
    return HeaderColours(toward, hovered, active)


def header_colours(palette: Palette) -> HeaderColours:
    """
    A row's fill in each state. `hovered` is `accent` at 0.28 and `active` `focus` at 0.35
    (pptmstr's `header_hovered` and `header_active`). `selected` is the palette's `selection`
    itself where it is `SELECTED_FLOOR` off the surfaces (`header_surfaces`) and
    `APART_FLOOR` off the hovered fill, and the least step of it toward `text` that is
    otherwise. pptmstr's dark, high contrast and cyberpunk need no step; plain's
    (1.01 against the hover) does. In a light theme (`is_dark` False) the step is toward
    `accent`, for the least fill that clears `SELECTED_FLOOR` and is still weaker than the
    hover on every surface: pptmstr light's `selection` (1.12 on a popup) steps to `C1D8EF`.
    """
    return _header_colours(
        palette.selection,
        palette.text,
        palette.accent,
        palette.focus,
        header_surfaces(palette),
        palette.is_dark,
    )


# -- the themes ---------------------------------------------------------------------------

# pptmstr's `DARK` (theme.py), the default. Agent-state, pressure and terminal roles
# are pptmstr's and not ported; the four `syntax_*` roles hold the values of the
# state roles pptmstr borrows for code (supervising, running, rate_limited,
# calling_tool).
PPTMSTR = Palette(
    name="pptmstr",
    display_name="pptmstr (dark)",
    is_dark=True,
    bg=rgb(0x14161C),
    panel=rgb(0x1A1D26),
    panel_alt=rgb(0x21242F),
    well=rgb(0x1A1D26),
    dock_well=rgb(0x26282F),
    border=rgb(0x323848),
    selection=rgb(0x2B3550),
    text=rgb(0xC9CEDC),
    text_dim=rgb(0x7C8397),
    hint=rgb(0x888EA1),
    dialog_hint=rgb(0x7D8497),
    text_strong=rgb(0xF0F3FA),
    accent=rgb(0x4FC1E9),
    focus=rgb(0xC77DFF),
    warn=rgb(0xE8B339),
    danger=rgb(0xE5484D),
    ok=rgb(0x4EC97E),
    diff_add=rgb(0x4EC97E),
    diff_remove=rgb(0xE5484D),
    diff_context=rgb(0x7C8397),
    syntax_keyword=rgb(0xB39DFF),
    syntax_string=rgb(0x4EC97E),
    syntax_number=rgb(0xE07B39),
    syntax_function=rgb(0x8AB4F8),
    button_tint=0.20,
)

# pptmstr's `LIGHT`.
PPTMSTR_LIGHT = Palette(
    name="pptmstr_light",
    display_name="pptmstr (light)",
    is_dark=False,
    bg=rgb(0xF4F5F8),
    panel=rgb(0xFFFFFF),
    panel_alt=rgb(0xEBEDF2),
    well=rgb(0xFFFFFF),
    dock_well=rgb(0xE3E4E8),
    border=rgb(0xC4C9D4),
    selection=rgb(0xD3E2F7),
    text=rgb(0x1F232C),
    text_dim=rgb(0x5E6675),
    hint=rgb(0x5E6675),
    dialog_hint=rgb(0x5E6675),
    text_strong=rgb(0x0A0D14),
    accent=rgb(0x0C6E9E),
    focus=rgb(0x7A28C4),
    warn=rgb(0x8A5A00),
    danger=rgb(0xB3211F),
    ok=rgb(0x1A6E3C),
    diff_add=rgb(0x1A6E3C),
    diff_remove=rgb(0xB3211F),
    diff_context=rgb(0x5E6675),
    syntax_keyword=rgb(0x5B3FBF),
    syntax_string=rgb(0x1A6E3C),
    syntax_number=rgb(0x9A4A0A),
    syntax_function=rgb(0x2A4FA8),
    button_tint=0.36,
)

# pptmstr's `HIGH_CONTRAST`: maximum separation, not a darker dark.
PPTMSTR_HIGH_CONTRAST = Palette(
    name="pptmstr_high_contrast",
    display_name="pptmstr (high contrast)",
    is_dark=True,
    bg=rgb(0x000000),
    panel=rgb(0x000000),
    panel_alt=rgb(0x101010),
    well=rgb(0x000000),
    dock_well=rgb(0x1A1A1A),
    border=rgb(0xFFFFFF),
    selection=rgb(0x0050B3),
    text=rgb(0xFFFFFF),
    text_dim=rgb(0xC0C0C0),
    hint=rgb(0xC0C0C0),
    dialog_hint=rgb(0xC0C0C0),
    text_strong=rgb(0xFFFFFF),
    accent=rgb(0x00E5FF),
    focus=rgb(0xFF66FF),
    warn=rgb(0xFFD400),
    danger=rgb(0xFF6B6B),
    ok=rgb(0x4CFF88),
    diff_add=rgb(0x4CFF88),
    diff_remove=rgb(0xFF6B6B),
    diff_context=rgb(0xC0C0C0),
    syntax_keyword=rgb(0xD7A0FF),
    syntax_string=rgb(0x4CFF88),
    syntax_number=rgb(0xFFA23E),
    syntax_function=rgb(0x8FB8FF),
    button_tint=0.20,
    outlined=True,
)


def _orbital(
    name: str,
    display_name: str,
    *,
    is_dark: bool,
    bg: RGBA,
    panel: RGBA,
    panel_alt: RGBA,
    border: RGBA,
    text: RGBA,
    text_dim: RGBA,
    accent: RGBA,
    focus: RGBA,
    warn: RGBA,
    grid: RGBA,
    land: RGBA,
    land_fill: RGBA,
    night: RGBA,
) -> Palette:
    """
    One of orbital's palettes as an imfeel `Palette`.

    The eleven roles orbital has are taken as they are. The rest orbital has no
    word for, and are filled in here by a rule (a *proposal* of docs/DEFAULTS.md
    3.5, not a value from orbital's source): `well = panel`, `dock_well =
    panel_alt` stepped toward `text` until a field reads at `FRAME_FLOOR` on `bg` and
    `panel` (docs/DECISIONS.md; orbital's own input is `panel_alt`, 1.05:1 on a cyberpunk
    pane), `selection = mix(panel, focus, 0.28)` (orbital's own `header` is
    `focus` at 0.28; `header_colours` steps it where it does not read),
    `hint = dialog_hint = text_dim`, `text_strong = text`,
    `danger = warn` (orbital: amber is "warnings, staleness... and errors"),
    `ok = accent`, diffs from those, syntax from the three accents,
    `button_tint = 0.10` (orbital's resting button). orbital's map colours are
    kept as `extras`; its `effects` switch is app logic and is not carried.
    """
    return Palette(
        name=name,
        display_name=display_name,
        is_dark=is_dark,
        bg=bg,
        panel=panel,
        panel_alt=panel_alt,
        well=panel,
        dock_well=_toward_text(panel_alt, text, (bg, panel), FRAME_FLOOR),
        border=border,
        selection=mix(panel, focus, 0.28),
        text=text,
        text_dim=text_dim,
        hint=text_dim,
        dialog_hint=text_dim,
        text_strong=text,
        accent=accent,
        focus=focus,
        warn=warn,
        danger=warn,
        ok=accent,
        diff_add=accent,
        diff_remove=warn,
        diff_context=text_dim,
        syntax_keyword=focus,
        syntax_string=accent,
        syntax_number=warn,
        syntax_function=accent,
        button_tint=0.10,
        extras=(("grid", grid), ("land", land), ("land_fill", land_fill), ("night", night)),
    )


# orbital's `CYBERPUNK` (orbital/theme.py): cyan structure, magenta selection,
# amber warnings.
CYBERPUNK = _orbital(
    "cyberpunk",
    "orbital (cyberpunk)",
    is_dark=True,
    bg=rgba8(6, 9, 14),
    panel=rgba8(11, 17, 24),
    panel_alt=rgba8(15, 23, 32),
    border=rgba8(24, 54, 66),
    text=rgba8(198, 224, 232),
    text_dim=rgba8(104, 136, 150),
    accent=rgba8(34, 224, 240),
    focus=rgba8(255, 61, 154),
    warn=rgba8(255, 176, 32),
    grid=rgba8(24, 58, 70),
    land=rgba8(38, 110, 124),
    land_fill=rgba8(13, 32, 40),
    night=rgba8(0, 0, 0),
)

# orbital's `PLAIN`.
PLAIN = _orbital(
    "plain",
    "orbital (plain)",
    is_dark=True,
    bg=rgba8(32, 34, 37),
    panel=rgba8(42, 45, 49),
    panel_alt=rgba8(48, 51, 56),
    border=rgba8(70, 74, 80),
    text=rgba8(226, 228, 232),
    text_dim=rgba8(150, 154, 160),
    accent=rgba8(94, 156, 220),
    focus=rgba8(220, 160, 80),
    warn=rgba8(214, 118, 92),
    grid=rgba8(70, 74, 80),
    land=rgba8(120, 128, 136),
    land_fill=rgba8(56, 60, 66),
    night=rgba8(0, 0, 0),
)

DEFAULT_THEME = "pptmstr"
"""The name of the palette used where none is given."""

THEMES: Mapping[str, Palette] = MappingProxyType(
    {p.name: p for p in (PPTMSTR, PPTMSTR_LIGHT, PPTMSTR_HIGH_CONTRAST, CYBERPUNK, PLAIN)}
)
"""Every shipped palette by name, in the order a theme switcher lists them. Read-only."""

DEFAULT_PALETTE: Palette = THEMES[DEFAULT_THEME]


def get_theme(name: str) -> Palette:
    """
    The shipped palette called `name`.

    Raises `KeyError` for an unknown name, unlike pptmstr's `set_theme`, which
    falls back to dark because it is reachable from a hand-edited settings file:
    a library has no business hiding a typo, and the app that reads the file can
    catch it and choose its own fallback.
    """
    return THEMES[name]


def role_names() -> tuple[str, ...]:
    """Every colour role (the names `Palette.colour` accepts)."""
    return COLOUR_ROLES


__all__ = [
    "APART_FLOOR",
    "BAR_FLOOR",
    "BAR_ON_FILL_FLOOR",
    "BUTTON_STEP",
    "COLOUR_ROLES",
    "CYBERPUNK",
    "DEFAULT_PALETTE",
    "DEFAULT_THEME",
    "FRAME_FLOOR",
    "HOVERED_FLOOR",
    "LINK_FLOOR",
    "LINK_RISE",
    "PLAIN",
    "PPTMSTR",
    "PPTMSTR_HIGH_CONTRAST",
    "PPTMSTR_LIGHT",
    "RGBA",
    "SCROLLBAR_GRAB_FLOOR",
    "SCROLLBAR_TRACK_FLOOR",
    "SELECTED_FLOOR",
    "TEXT_FLOOR",
    "THEMES",
    "WELL_ACTIVE",
    "WELL_HOVERED",
    "ButtonColours",
    "HeaderColours",
    "LinkInks",
    "Palette",
    "WellColours",
    "button_colours",
    "composite",
    "contrast_ratio",
    "get_theme",
    "header_colours",
    "header_surfaces",
    "hex_of",
    "link_inks",
    "mix",
    "opaque8",
    "relative_luminance",
    "rgb",
    "rgba8",
    "role_names",
    "scrollbar_alphas",
    "scrollbar_surfaces",
    "to_imvec4",
    "to_u32",
    "well_colours",
    "with_alpha",
]


def _assert_names_match_roles() -> None:  # pragma: no cover - import-time guard
    """`THEMES` keys are palette names: a mismatch would make `get_theme(name).name` lie."""
    for key, palette in THEMES.items():
        if key != palette.name:
            raise AssertionError(f"theme {key!r} holds a palette named {palette.name!r}")


_assert_names_match_roles()
