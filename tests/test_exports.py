"""Every public round-two name is importable from `imfeel`, and a new one cannot be forgotten."""

from __future__ import annotations

import importlib
from types import ModuleType

import pytest

import imfeel

# What round two added to the package, by module. `imfeel.<name>` must be the module's object.
ROUND_TWO: dict[str, tuple[str, ...]] = {
    "scroll": ("scroll_window", "SCROLL_WINDOW_FLAGS"),
    "fonts": (
        "FORMULA_AIR",
        "FORMULA_AIR_PER_SCALE",
        "FORMULA_LINES",
        "FORMULA_SCALE",
        "FORMULA_SCALE_STEPS",
        "formula_scale",
        "math_fences_as_display",
        "math_ready",
        "read_markdown",
    ),
    "values": (
        "COARSE",
        "FINE",
        "SLIDER_STEPS",
        "Axis",
        "combo",
        "drag_float",
        "drag_int",
        "key_step",
        "slider_float",
        "slider_int",
        "vslider_float",
        "vslider_int",
    ),
    "palette": (
        "APART_FLOOR",
        "BAR_FLOOR",
        "BAR_ON_FILL_FLOOR",
        "FRAME_FLOOR",
        "HOVERED_FLOOR",
        "SELECTED_FLOOR",
        "TEXT_FLOOR",
        "HeaderColours",
        "composite",
        "header_colours",
        "header_surfaces",
    ),
    "theme": ("Contrast", "combo_contrasts"),
}

# What round one left in its module on purpose: tuning constants and helpers of one module, and
# the individual themes (reached through `THEMES`). Listed so that a name added to a module's
# `__all__` later fails `test_a_new_public_name_is_exported_or_listed_here` until someone decides.
NOT_EXPORTED: dict[str, frozenset[str]] = {
    "extras": frozenset(
        {
            "DEFAULTS",
            "ELLIPSIS",
            "LOUD_BAR_EMS",
            "LOUD_FILL_ALPHA",
            "MULTILINE_CAPTION",
            "MULTILINE_HEIGHT_EMS",
            "PATH_ELLIPSIS",
            "ellipsis_by",
            "over_window",
        }
    ),
    "listview": frozenset(
        {
            "DEFAULTS",
            "MULTI_SELECT_FLAGS",
            "ROW_EDGE_BAR_EMS",
            "ROW_HEIGHT_EMS",
            "ROW_PADDING_X_EMS",
        }
    ),
    "palette": frozenset(
        {
            "BUTTON_STEP",
            "CYBERPUNK",
            "LINK_FLOOR",
            "LINK_RISE",
            "PLAIN",
            "PPTMSTR",
            "PPTMSTR_HIGH_CONTRAST",
            "PPTMSTR_LIGHT",
            "SCROLLBAR_GRAB_FLOOR",
            "SCROLLBAR_TRACK_FLOOR",
            "WELL_ACTIVE",
            "WELL_HOVERED",
            "hex_of",
            "opaque8",
            "relative_luminance",
            "role_names",
            "scrollbar_surfaces",
        }
    ),
    "scroll": frozenset(
        {
            "EDGE_BASE_SPEED",
            "EDGE_GAIN",
            "EDGE_MAX_FRAME_S",
            "EDGE_MAX_SPEED",
            "FOOT_TOLERANCE_PX",
            "PAGE_OVERLAP_LINES",
            "scroll_area_keys",
        }
    ),
    "shortcuts": frozenset({"KeyChord"}),
    "theme": frozenset({"MODAL_DIM"}),
    "values": frozenset(),
    "widgets": frozenset(
        {
            "BUTTON_WIDTH_PRIMARY_EMS",
            "BUTTON_WIDTH_SECONDARY_EMS",
            "DEFAULTS",
            "DIALOG_CAPTION_EMS",
            "DIALOG_FIELD_EMS",
            "DIALOG_FIELD_WIDTH_EMS",
            "DIALOG_FRAME_PADDING_EMS",
            "DIALOG_GROUP_EMS",
            "DIALOG_INNER_SPACING_EMS",
            "DIALOG_ITEM_SPACING_EMS",
            "DIALOG_LABEL_COLUMN_EMS",
            "DIALOG_WIDTH_EMS",
            "DIALOG_WINDOW_PADDING_EMS",
            "HELP_FLOOR_EMS",
            "HELP_MARK",
            "HELP_WIDTH_EMS",
            "LINK_UNDERLINE_DESCENT",
            "NUL_SHOWN",
            "SMALL_BUTTON_PADDING_EMS",
            "SMALL_BUTTON_ROUNDING_EMS",
            "SMALL_BUTTON_TEXT_EMS",
            "begin_dialog_body",
            "dialog_body_room",
            "dialog_caption",
            "dialog_field",
            "dialog_group",
            "help_mark_width",
            "help_showing",
            "link_width",
            "printable",
        }
    ),
}


def module(name: str) -> ModuleType:
    return importlib.import_module(f"imfeel.{name}")


def test_every_name_in_all_is_a_real_unique_attribute() -> None:
    assert len(imfeel.__all__) == len(set(imfeel.__all__))
    for name in imfeel.__all__:
        assert hasattr(imfeel, name), name


def test_the_package_exports_nothing_it_does_not_list() -> None:
    public = {
        n
        for n in vars(imfeel)
        if not n.startswith("_")
        and n != "annotations"  # `from __future__ import annotations`
        and not isinstance(getattr(imfeel, n), ModuleType)
    }
    assert public == set(imfeel.__all__) - {"__version__"}


@pytest.mark.parametrize(("name", "names"), list(ROUND_TWO.items()))
def test_each_round_two_name_is_importable_from_imfeel_and_is_the_modules_object(
    name: str, names: tuple[str, ...]
) -> None:
    source = module(name)
    for n in names:
        assert n in imfeel.__all__, f"{name}.{n} is not in imfeel.__all__"
        assert getattr(imfeel, n) is getattr(source, n), f"imfeel.{n} is not imfeel.{name}.{n}"


@pytest.mark.parametrize("name", list(NOT_EXPORTED))
def test_a_new_public_name_is_exported_or_listed_here(name: str) -> None:
    source = module(name)
    public = set(source.__all__)
    missing = public - set(imfeel.__all__)
    assert missing == set(NOT_EXPORTED[name]), (
        f"imfeel.{name}.__all__ names not exported from imfeel: {sorted(missing)}; "
        f"export them in src/imfeel/__init__.py or list them in NOT_EXPORTED"
    )


def test_fonts_has_no_all_so_its_round_two_names_are_listed_above() -> None:
    assert not hasattr(module("fonts"), "__all__")


def test_the_values_module_exports_all_of_its_public_names() -> None:
    assert set(module("values").__all__) <= set(imfeel.__all__)


def test_the_round_two_names_are_what_a_user_imports() -> None:
    from imfeel import (  # noqa: F401
        FORMULA_SCALE,
        combo,
        combo_contrasts,
        header_colours,
        key_step,
        read_markdown,
        scroll_window,
        slider_float,
    )
