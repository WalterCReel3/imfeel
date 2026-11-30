# imfeel decisions

Each entry: the decision, then the reason. Appended as work lands; later entries may overturn earlier ones and say so.

## Package skeleton

### Offline venv through `.pth` files, not an editable install

`./.venv` is made with `python3 -m venv`, plus one `.pth` pointing at pptmstr's `site-packages` (which holds imgui-bundle 1.92.900, imscribe 0.2.0, imtypeset and the dev tools) and a second pointing at `./src`. Reason: the sessions that built this have no network, so `pip install -e` cannot run. The `.pth` for `./src` is not load-bearing: the Makefile exports `PYTHONPATH=src` and pytest sets `pythonpath = ["src"]`, and the suite was run with the `.pth` removed to check. `make bootstrap` prints the recipe. Consequence: the venv depends on another project's tree existing; it is a development convenience, not a deployment story. With a network, `pip install -e '.[dev]'` replaces all of it.

### The tools are run as `python -m ruff|black|mypy`

The venv's `bin/` has no `ruff`, `black` or `mypy` launchers (only the borrowed site-packages is shared, not its scripts), so the Makefile calls them through the interpreter. Same effect, works with either venv shape.

### Pins

`imgui-bundle==1.92.900` is exact because pptmstr and imscribe pin the same version and a process holds one imgui_bundle: a different version in imfeel would be a different Dear ImGui under the same apps. `imscribe>=0.2.0` is a floor, as 0.2.0 is the first full release (imscribe's own `requires`). Dev extras mirror imscribe's, minus its release tooling (`build`, `twine`).

### Tooling configured like imscribe's

Line length 100, ruff `E F I UP B`, black py311, mypy strict with `ignore_missing_imports`, pytest `filterwarnings = ["error"]`. `filterwarnings=error` was tried and does not break imgui_bundle headless. Addition: ruff's isort treats `harness` (tests/harness.py, imported as a top-level module) as first-party so the import order is stable.

### Minimal Makefile

Targets: help, bootstrap, test, lint, format, format-file, typecheck, check, demo, shot, clean. imscribe's Makefile (725 lines) carries imtypeset-library selection, a pairing check, a dist build and per-page shots; imfeel only consumes imscribe and imtypeset as installed packages, so none of that applies. `format-file` is kept because several agents write in one tree and a tree-wide `make format` can reformat someone else's half-written file.

### `make shot` and the display

`make shot` runs the demo directly where `DISPLAY` is set, and under `xvfb-run` otherwise (or with `XVFB=1`). Measured in the build sandbox: `xvfb-run -a python -c ...` hangs and was killed by timeout, matching imscribe's note that Xvfb cannot create its lock file under `/tmp` there. So in a sandbox like this one the screenshot may need a reachable `DISPLAY`, or imscribe's Xvfb-in-user-namespace recipe (`scripts/mouse_probe.py::xvfb_command`); the demo task decides which. Not verified against a real display from this task, as the demo does not exist yet.

### Headless test harness: no render backend

`tests/harness.py` drives Dear ImGui in the pytest process with no window and no backend. Only `io.backend_flags |= renderer_has_textures` is needed (without it the first `new_frame` asserts the font atlas is not built); fonts then build lazily. Input is queued and applied at the start of the next frame; a click takes three frames (hover, press, release). A guard fixture closes a frame a test left open, as imscribe's conftest does, so one failing test does not cascade into every later one.
