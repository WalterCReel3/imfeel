# imfeel

A consistent look and feel for [Dear ImGui](https://github.com/ocornut/imgui) apps in
Python, on [`imgui-bundle`](https://pypi.org/project/imgui-bundle/), with
[imscribe](https://pypi.org/project/imscribe/) and
[imtypeset](https://pypi.org/project/imtypeset/) for all read-only text.

It is a small library of conventions, not a framework: plain functions and
begin/end context managers that call ImGui the same way every time, with small
per-widget state keyed by the ImGui ID. There is no retained widget tree and no
event system, raw `imgui` stays usable beside it, and adopting it is opt-in.

```
pip install imfeel
```

## What is in it

- **A semantic palette** as data (`imfeel.Palette`, a frozen dataclass of named
  roles) with five themes in `imfeel.THEMES`, and `apply_style(palette)`, which
  sets `ImGuiStyle` once; `apply_style(palette, metrics=ORBITAL_METRICS)`
  applies orbital's sizes instead of pptmstr's, and `scale` also scales Dear
  ImGui's fonts. Sizes are in ems of the UI font. The palette is passed
  explicitly or through `use_palette`, never a module global that panels import.
- **Widgets** with one convention each: `button`, `small_button`, `safe_button`
  (mouse release only, never Space or Enter, for actions that cannot be undone),
  `link`, `section`, `help_mark`, `notice`, dialog helpers, `begin_context_menu`,
  `multiline_input`.
- **Containers that scroll the same way everywhere**: `scroll_area` and
  `scroll_window` (Up, Down, PageUp, PageDown, Home and End when focused or
  hovered, routed with `imgui.shortcut`, never by turning on keyboard
  navigation; drag-edge auto-scroll that works with imscribe views; follow-tail).
- **`list_view`**: rows of one height on Dear ImGui's native multi-select and
  box-select, with keyboard row movement, cheap at 10,000 rows; a double-click
  or Enter activates a row (`on_activate=`), and `ids=` keeps the selection on
  the same items when rows are inserted or deleted.
- **Value controls** (`slider_float`, `drag_int`, `combo`, ...) that answer the
  arrow keys, and **shortcuts** (`escape_closes`, `copy_shortcut`) so Escape and
  copy behave the same everywhere.
- **imscribe's default rendering**, as pptmstr sets it: faces, sizes, roles and
  formulas on by default, with the fonts loaded by `load_fonts()`.

The demo is the specification: every default the library sets is drawn and
labelled in it. Run it with

```
python -m imfeel.demo
```

(it needs a display), or `python -m imfeel.demo --list` for its window names.

## Pins

imfeel requires `imgui-bundle==1.92.900` exactly, the version imscribe and
imtypeset are built for, and `imscribe>=0.3.0`. It cannot be installed beside
anything that needs another `imgui-bundle`. An application that pins its own
dependencies pins that one with it.

## Fonts

The wheel carries Inconsolata Bold (`imfeel/assets/fonts/Inconsolata-Bold.ttf`)
under the SIL Open Font License 1.1, with `OFL.txt` beside it: imscribe backs
bold code with a proportional bold unless a host registers a monospace one, and
the `imgui-bundle` wheel ships no Inconsolata Bold.

## Licence

MIT. See the [repository](https://github.com/WalterCReel3/imfeel) for the
source, the inventory of defaults (`docs/DEFAULTS.md`) and the decisions behind
them (`docs/DECISIONS.md`).
