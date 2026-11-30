# imfeel

Consistent look and feel for Dear ImGui apps in Python: a small library of conventions (buttons, links, scroll areas, lists, shortcuts, a semantic palette) on imgui_bundle, with imscribe and imtypeset for all text. Not a framework: plain functions and context managers, raw imgui always usable. A demo app is the specification of every default.

Status: foundation only. The package has no public API yet beyond `__version__`; components land in `src/imfeel/` task by task, and the demo (`python -m imfeel.demo`) is the specification of every default.

## Setup (offline)

No editable install is possible without a network, so the venv reuses another project's site-packages. See `make bootstrap` for the recipe; in short, `python3 -m venv .venv`, then a `.pth` in it naming a site-packages that holds imgui-bundle 1.92.900, imscribe >= 0.2.0, imtypeset and the dev tools, and a second `.pth` naming `./src`. With a network, `.venv/bin/pip install -e '.[dev]'` does it. `PYTHONPATH=src` (the Makefile exports it) and pytest's `pythonpath = ["src"]` make the `.pth` for `./src` optional.

## Make targets

| target | does |
| --- | --- |
| `make help` | list targets |
| `make bootstrap` | print the offline venv recipe (`RUN=1 SITE=...` to run it) |
| `make test` | pytest |
| `make lint` | ruff check + black --check |
| `make format` / `make format-file FILE=...` | black in place (prefer `format-file`) |
| `make typecheck` | mypy (strict) over `src/imfeel` |
| `make check` | lint + typecheck + test |
| `make demo` | `python -m imfeel.demo` (once the demo lands) |
| `make shot` | `python -m imfeel.demo --screenshot build/demo.png` |
| `make clean` | remove caches and `build/` |

`PY=` overrides the interpreter (default `./.venv/bin/python`).

## Tests

`tests/harness.py` is a headless Dear ImGui harness (no window, no backend): simulated mouse, keys and wheel across frames. Its docstring records exactly what works headless.
