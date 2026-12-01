"""
The combo colour audit, as markdown for the docs.

    PYTHONPATH=src .venv/bin/python scripts/combo_audit.py

Prints, for every shipped theme, each colour pair of a combo (the closed frame at rest and
hovered, the arrow button, the popup, a selected / hovered / held item, the text on each) as a
WCAG contrast ratio, measured by `imfeel.theme.combo_contrasts` from what `apply_style` sets,
against its floor; the selected fill before and after `header_colours`; and the list-row
comparison (a `list_view` selected row and a selected combo item are the same fill and bar).
Exit status 1 if any pair is below its floor.
"""

from __future__ import annotations

import sys

from imfeel.palette import RGBA, THEMES, Palette, composite, contrast_ratio, header_colours, hex_of
from imfeel.theme import combo_contrasts


def _hovered_row(p: Palette) -> RGBA:
    return composite(header_colours(p).hovered, p.panel)


def main() -> int:
    names = list(THEMES)
    rows = {name: combo_contrasts(THEMES[name]) for name in names}
    pairs = [(c.name, c.floor) for c in rows[names[0]]]
    print("| pair | floor | " + " | ".join(names) + " |")
    print("|---|---|" + "---|" * len(names))
    failed = False
    for i, (pair, floor) in enumerate(pairs):
        cells = []
        for name in names:
            c = rows[name][i]
            failed |= not c.ok
            cells.append(f"{c.ratio:.2f}" + ("" if c.ok else " **FAIL**"))
        print(
            f"| {pair} | {'-' if floor is None else f'{floor:.2f}'} | " + " | ".join(cells) + " |"
        )
    print()
    print("| selected fill | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(names))
    print(
        "| palette `selection` | "
        + " | ".join(f"`{hex_of(THEMES[n].selection)}`" for n in names)
        + " |"
    )
    print(
        "| `header` after `header_colours` | "
        + " | ".join(f"`{hex_of(header_colours(THEMES[n]).selected)}`" for n in names)
        + " |"
    )
    print(
        "| `selection` on the popup, before | "
        + " | ".join(
            f"{contrast_ratio(THEMES[n].selection, THEMES[n].panel_alt):.2f}" for n in names
        )
        + " |"
    )
    print(
        "| a `list_view` selected row on its pane (same fill, same bar) | "
        + " | ".join(
            f"{contrast_ratio(header_colours(THEMES[n]).selected, THEMES[n].panel):.2f}"
            for n in names
        )
        + " |"
    )
    print(
        "| a hovered `list_view` row on its pane | "
        + " | ".join(
            f"{contrast_ratio(_hovered_row(THEMES[n]), THEMES[n].panel):.2f}" for n in names
        )
        + " |"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
