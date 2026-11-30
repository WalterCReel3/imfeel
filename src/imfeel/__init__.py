"""imfeel: a consistent look and feel for Dear ImGui apps.

A small library of conventions, not a framework: plain functions and begin/end
context managers that always call ImGui the same way. The public API is filled
in by the component modules as they land; exports here are additive.

Theme and palette: `Palette`, `THEMES`, `apply_style`, `use_palette`,
`current_palette`. Fonts and sizes: `em`, `load_fonts`, `DEFAULT_RENDERING`.
"""

from __future__ import annotations

from .fonts import (
    BASE_FONT_PX,
    DEFAULT_RENDERING,
    UI_FONT_PX,
    Fonts,
    RenderingConfig,
    Role,
    RoleStyle,
    Slot,
    em,
    imscribe_palette,
    imscribe_theme,
    load_fonts,
    load_typeset_fonts,
    load_ui_fonts,
    role_pitch,
    role_px,
)
from .palette import (
    COLOUR_ROLES,
    DEFAULT_PALETTE,
    DEFAULT_THEME,
    RGBA,
    THEMES,
    ButtonColours,
    LinkInks,
    Palette,
    WellColours,
    button_colours,
    contrast_ratio,
    get_theme,
    link_inks,
    mix,
    rgb,
    rgba8,
    scrollbar_alphas,
    to_imvec4,
    to_u32,
    well_colours,
    with_alpha,
)
from .theme import (
    METRICS,
    StyleMetrics,
    apply_style,
    current_palette,
    resolve_palette,
    style_colours,
    use_palette,
)

__version__ = "0.1.0"

__all__ = [
    "BASE_FONT_PX",
    "COLOUR_ROLES",
    "DEFAULT_PALETTE",
    "DEFAULT_RENDERING",
    "DEFAULT_THEME",
    "METRICS",
    "RGBA",
    "THEMES",
    "UI_FONT_PX",
    "ButtonColours",
    "Fonts",
    "LinkInks",
    "Palette",
    "RenderingConfig",
    "Role",
    "RoleStyle",
    "Slot",
    "StyleMetrics",
    "WellColours",
    "__version__",
    "apply_style",
    "button_colours",
    "contrast_ratio",
    "current_palette",
    "em",
    "get_theme",
    "imscribe_palette",
    "imscribe_theme",
    "link_inks",
    "load_fonts",
    "load_typeset_fonts",
    "load_ui_fonts",
    "mix",
    "resolve_palette",
    "rgb",
    "rgba8",
    "role_pitch",
    "role_px",
    "scrollbar_alphas",
    "style_colours",
    "to_imvec4",
    "to_u32",
    "use_palette",
    "well_colours",
    "with_alpha",
]
