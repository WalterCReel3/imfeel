"""Pages for the palette, the theme switcher, and imscribe's default rendering."""

from __future__ import annotations

from imgui_bundle import imgui

from .. import fonts, palette, theme, values, widgets
from ..fonts import DEFAULT_RENDERING, Role, em
from ..palette import COLOUR_ROLES, THEMES, Palette, contrast_ratio
from .docs import RENDERING_SAMPLE
from .state import Demo, hex_label


def from_u32(packed: int) -> tuple[float, float, float, float]:
    """An ImGui `ImU32` (ABGR) as the RGBA the palette module uses."""
    return (
        (packed & 0xFF) / 255.0,
        ((packed >> 8) & 0xFF) / 255.0,
        ((packed >> 16) & 0xFF) / 255.0,
        ((packed >> 24) & 0xFF) / 255.0,
    )


def scribe_palette_map(
    p: Palette,
) -> list[tuple[str, str, tuple[float, float, float, float]]]:
    """
    (imscribe `Palette` field, the imfeel role it comes from, its colour), read off the imscribe
    palette `imscribe_palette(p)` builds: so the table shows what imscribe is given.
    """
    from imscribe import BlockKind

    scribe = fonts.imscribe_palette(p)
    diff = scribe.diff
    rows: list[tuple[str, str, int]] = [
        ("page", "panel", scribe.page),
        ("ink", "text", scribe.ink),
        ("rule", "border", scribe.rule),
        ("highlight", f"focus @ {fonts.SELECTION_ALPHA:g}", scribe.highlight),
        ("link", "accent", scribe.link),
    ]
    for heading in fonts.HEADINGS:
        kind = BlockKind[f"HEADING_{heading.level}"]
        rows.append((f"HEADING_{heading.level} ink", "accent", scribe.ink_for(kind)))
    rows += [
        ("QUOTE ink", "text_dim", scribe.ink_for(BlockKind.QUOTE)),
        ("CODE ink", "diff_context", scribe.ink_for(BlockKind.CODE)),
        ("diff.add", "diff_add", diff.add),
        ("diff.remove", "diff_remove", diff.remove),
        ("diff.context", "diff_context", diff.context),
        ("diff.meta", "text", diff.meta),
        ("diff.add_fill", f"diff_add @ {fonts.FILL_ALPHA:g}", diff.add_fill),
        ("diff.remove_fill", f"diff_remove @ {fonts.FILL_ALPHA:g}", diff.remove_fill),
        ("diff.add_emphasis", f"diff_add @ {fonts.EMPHASIS_ALPHA:g}", diff.add_emphasis),
        ("diff.remove_emphasis", f"diff_remove @ {fonts.EMPHASIS_ALPHA:g}", diff.remove_emphasis),
        ("diff.gutter", "text", diff.gutter),
        ("diff.header", "accent", diff.header),
        ("diff.header_fill", f"accent @ {fonts.FILL_ALPHA:g}", diff.header_fill),
        ("diff.warning", "warn", diff.warning),
        ("diff.current", "accent", diff.current),
    ]
    return [(name, source, from_u32(packed)) for name, source, packed in rows]


def palette_page(d: Demo) -> None:
    p = d.palette
    d.heading(f"palette: {p.display_name}")
    d.convention(
        "a palette is data: a frozen dataclass of named roles, each an RGBA. Panels never import a "
        "current palette; they are handed one (palette=) or read the context (use_palette). Roles "
        "are named for their job: accent is structure and live values, focus is selection only, "
        "warn is attention only. If everything glows, nothing reads as important."
    )
    d.line(
        f"name {p.name!r}  is_dark {p.is_dark}  outlined {p.outlined}  "
        f"button_tint {p.button_tint:g}"
    )
    d.line(f"COLOUR_ROLES: {len(COLOUR_ROLES)} named colour roles")
    for role in COLOUR_ROLES:
        d.swatch(p.colour(role), f"{role:<16}{hex_label(p.colour(role))}")
    d.shows("palette", "Palette", "COLOUR_ROLES")
    accent = p.accent
    swapped = p.with_(name="demo")
    d.line(
        f"hex_of(accent) = {palette.hex_of(accent)}; rgb(0x{palette.hex_of(accent)}) -> "
        f"{palette.hex_of(palette.rgb(int(palette.hex_of(accent), 16)))}; "
        f"rgba8(255, 128, 0) = {hex_label(palette.rgba8(255, 128, 0))}; "
        f"to_u32(accent) = 0x{palette.to_u32(accent):08X} (ABGR); "
        f"to_imvec4(accent) = ({', '.join(f'{v:.2f}' for v in palette.to_imvec4(accent))})"
    )
    d.shows("palette", "rgb", "rgba8", "to_u32", "to_imvec4", "hex_of")
    d.line(
        f"Palette.with_(name='demo').name = {swapped.name!r}: a palette is replaced, never "
        f"edited (frozen)"
    )
    d.line(f"Palette.extras (app colours that are not roles): {len(p.extras)}")
    for name, colour in p.extras:
        d.swatch(colour, f"{name:<16}{hex_label(colour)}")
    d.shows("palette", "with_", "extras")

    d.heading("contrast")
    for role in ("text", "text_dim", "hint", "accent", "focus", "warn", "danger"):
        d.line(f"contrast_ratio({role}, panel) = {contrast_ratio(p.colour(role), p.panel):5.2f}:1")
    d.shows("palette", "contrast_ratio")

    d.heading("themes")
    d.convention(
        "every shipped palette: pptmstr's three (the default is the dark one) and orbital's."
    )
    for name, shipped in THEMES.items():
        marker = "   <- DEFAULT_THEME" if name == palette.DEFAULT_THEME else ""
        d.line(f"THEMES[{name!r}] = {shipped.display_name}{marker}")
    d.line(
        f"get_theme(DEFAULT_THEME) is DEFAULT_PALETTE: "
        f"{palette.get_theme(palette.DEFAULT_THEME) is palette.DEFAULT_PALETTE}"
    )
    d.shows("palette", "THEMES", "DEFAULT_THEME", "DEFAULT_PALETTE", "get_theme")


def theme_page(d: Demo) -> None:
    app = d.app
    p = d.palette
    d.heading("theme switcher")
    d.convention(
        "apply_style(palette) pushes a palette into ImGuiStyle ONCE, when the theme changes (never "
        "per frame) and never touches keyboard navigation. The palette components draw with is a "
        "context variable (use_palette / current_palette), not a module global: this demo sets it "
        "around every window; an explicit palette= wins."
    )
    names = list(THEMES)
    index = names.index(p.name) if p.name in names else 0
    changed, index = values.combo("theme", index, [THEMES[n].display_name for n in names])
    if changed:
        app.palette = THEMES[names[index]]
        app.dirty = True
    d.shows("theme", "apply_style", "style_colours")
    d.line(
        f"current_palette().name = {theme.current_palette().name!r}; "
        f"resolve_palette(None) is {theme.resolve_palette(None).name!r} (the one in force; "
        "an explicit palette= wins)"
    )
    d.shows("theme", "current_palette", "use_palette", "resolve_palette")

    d.heading("explicit palette= and use_palette")
    d.convention(
        "the same calls, three palettes: the one in force, one given, one set for a block."
    )
    other = THEMES["pptmstr_light"] if p.is_dark else THEMES["pptmstr"]
    widgets.button("in force")
    imgui.same_line()
    widgets.button(f"palette={other.name}", palette=other)
    imgui.same_line()
    with theme.use_palette(other):
        widgets.button("use_palette block")
    widgets.link("a link in force")
    imgui.same_line()
    widgets.link("a link, explicit", palette=other)
    imgui.same_line()
    with theme.use_palette(other):
        widgets.link("a link, in a block")

    d.heading("ImGuiStyle metrics (ems)")
    d.convention(
        "StyleMetrics (theme.METRICS): every size is an em of the UI font, converted at "
        "apply_style's scale; at scale 1 and a "
        "16 px font they are pptmstr's pixels. Borders are pixels: a hairline stays one. A "
        "high-contrast palette (outlined) keeps a 1 px outline on frames and popups and a 2 px "
        "child border."
    )
    m = theme.METRICS
    style = imgui.get_style()

    def pair(v: imgui.ImVec2) -> str:
        return f"({v.x:g}, {v.y:g})"

    rows = (
        ("window_padding", m.window_padding, pair(style.window_padding)),
        ("frame_padding", m.frame_padding, pair(style.frame_padding)),
        ("item_spacing", m.item_spacing, pair(style.item_spacing)),
        ("cell_padding", m.cell_padding, pair(style.cell_padding)),
        ("frame_rounding", m.frame_rounding, f"{style.frame_rounding:g}"),
        ("popup_rounding", m.popup_rounding, f"{style.popup_rounding:g}"),
        ("scrollbar_rounding", m.scrollbar_rounding, f"{style.scrollbar_rounding:g}"),
        ("scrollbar_size", m.scrollbar_size, f"{style.scrollbar_size:g}"),
        ("scrollbar_padding", m.scrollbar_padding, f"{style.scrollbar_padding:g}"),
        ("grab_min_size", m.grab_min_size, f"{style.grab_min_size:g}"),
    )
    for name, ems, applied in rows:
        d.line(f"{name} = {ems} em  ->  {applied} px in ImGuiStyle now")
    d.line(
        f"borders: window {style.window_border_size:g} px, popup {style.popup_border_size:g}, "
        f"frame {style.frame_border_size:g}, child {style.child_border_size:g}"
    )
    d.line(f"modal dim: rgba{theme.MODAL_DIM} (literal black: a dim must darken in every theme)")
    nav = imgui.get_io().config_flags & (
        imgui.ConfigFlags_.nav_enable_keyboard.value | imgui.ConfigFlags_.nav_enable_gamepad.value
    )
    d.line(f"keyboard navigation bits in io.config_flags: {nav} (apply_style never sets them)")
    d.shows("theme", "METRICS", "StyleMetrics", "MODAL_DIM")

    d.heading("ImGuiStyle colours (style_colours)")
    d.convention(
        "every Col_ slot apply_style sets, as the colour it gets: roles by name, the translucent "
        "ones (with_alpha) over the pane behind them. Nothing is left at Dear ImGui's default."
    )
    for col, colour in theme.style_colours(p):
        d.swatch(colour, f"{col.name:<24}{hex_label(colour)}")
    d.shows("theme", "style_colours")
    d.shows("palette", "with_alpha")


def rendering_page(d: Demo) -> None:
    app = d.app
    d.heading("imscribe default rendering")
    d.convention(
        "text is not imfeel's job: imscribe views draw it, imtypeset sets it. imfeel only "
        "configures them, as pptmstr does: Roboto prose and monospace code at the UI font's 16 px, "
        "a pane's heading scale (22/19/17/16 px, not a page's 31), left-aligned with French "
        "spacing (imscribe's own default is justified). The palette maps role for role."
    )
    loaded = app.fonts
    d.line(
        f"load_fonts() = load_ui_fonts() + load_typeset_fonts(BOLD_FILE): "
        f"Fonts(body {loaded is not None and loaded.body is not None}, "
        f"bold {loaded is not None and loaded.bold is not None}, "
        f"imscribe ready {loaded is not None and loaded.typeset}); "
        f"BOLD_FILE = {fonts.BOLD_FILE.name}"
    )
    cfg = DEFAULT_RENDERING
    d.line(
        f"DEFAULT_RENDERING = RenderingConfig(body {cfg.live_body_px:g} px, align {cfg.align}, "
        f"spacing {cfg.spacing}); PROSE_FAMILY = {fonts.PROSE_FAMILY}; imscribe_theme(cfg) is "
        f"the Theme every view below is set with"
    )
    d.shows(
        "fonts",
        "DEFAULT_RENDERING",
        "RenderingConfig",
        "load_fonts",
        "load_ui_fonts",
        "load_typeset_fonts",
        "Fonts",
        "PROSE_FAMILY",
    )
    d.line(
        "ROLE_DEFAULTS: a Role (what the text is for) has a RoleStyle (Slot: which family, and a "
        "step over the body); role_px(role, cfg) is its size; role_pitch(role, cfg) is "
        "LEADING[role] times that, in whole pixels."
    )
    d.text("role          family  step  px  pitch")
    for role in Role:
        style = cfg.style(role)
        pitch = f"{fonts.role_pitch(role, cfg):g}" if role in fonts.LEADING else "-"
        d.text(
            f"{role.value:<13} {style.slot.value[:5]:<7} {style.step:+d}    "
            f"{fonts.role_px(role, cfg):<3g} {pitch}"
        )
    d.shows(
        "fonts",
        "Role",
        "RoleStyle",
        "Slot",
        "ROLE_DEFAULTS",
        "LEADING",
        "role_px",
        "role_pitch",
    )
    d.constants("fonts", ("SIZE_STEPS", "TEXT_SCALES"))
    scales = ", ".join(
        f"{scale:g} -> {fonts.UI_FONT_PX * scale:g} px" for scale in fonts.TEXT_SCALES
    )
    d.line(f"TEXT_SCALES at the {fonts.UI_FONT_PX:g} px UI font: {scales}")
    d.line(
        "HEADINGS: a Heading has a level, a scale (of the heading role's px), air above and below "
        "(ems of its own size) and a face; heading_px(heading, cfg) is its size."
    )
    d.text("heading  scale  px  air above/below  face")
    for heading in fonts.HEADINGS:
        d.text(
            f"{heading.level}        {heading.scale:<6.4g} {fonts.heading_px(heading, cfg):<3g} "
            f"{heading.above:g}/{heading.below:<8g} {heading.face}"
        )
    d.shows("fonts", "HEADINGS", "Heading", "heading_px")
    d.constants(
        "fonts",
        (
            "PARAGRAPH_GAP_EM",
            "CODE_GAP_EM",
            "SELECTION_ALPHA",
            "FILL_ALPHA",
            "EMPHASIS_ALPHA",
            "UI_FONT_PX",
            "BASE_FONT_PX",
        ),
    )
    d.line(f"em(1) at this font = {em(1.0):g} px; em(1.75) = {em(1.75):g} px")
    d.shows("fonts", "em", "imscribe_theme", "BOLD_FILE")
    d.heading("palette map (imscribe_palette)")
    d.convention(
        "imscribe's Palette from imfeel's, role for role (pptmstr's themes.build_palette): the "
        "value is read off the imscribe Palette built for the palette in force, not typed here."
    )
    for field_name, source, colour in scribe_palette_map(d.palette):
        d.swatch(colour, f"{field_name:<24}{source:<26}{hex_label(colour)}")
    d.shows("fonts", "imscribe_palette")

    d.heading("sample")
    d.convention(
        "one document with every block: h1 to h6, paragraph, bullet and ordered lists, quote, "
        "inline code, fences with and without a language, a table, a link, a bare address, and "
        "the math fence (typeset: imfeel reads markdown with formulas on) and the mermaid fence "
        "(code: neither imscribe nor imtypeset has a mermaid renderer)."
    )
    d.draw_document("sample", RENDERING_SAMPLE)
    if d.app.followed:
        d.line(f"link followed (nothing is opened): {d.app.followed}")
