# imfeel. Small on purpose: the targets a contributor needs and nothing else.
#
# Modelled on imscribe's Makefile (same venv guard, same target names, same
# lint/typecheck/test split) without its imtypeset-library machinery: imfeel
# only consumes imscribe and imtypeset as installed packages.

.DEFAULT_GOAL := help
.PHONY: help bootstrap lock lock-check test lint format format-file typecheck check demo shot shots display-checks dist clean

VENV    ?= .venv
PY      ?= $(VENV)/bin/python
# The interpreter that makes the venv (`make bootstrap RUN=1 NET=1`); $(PY) is the venv's own.
PYTHON  ?= python3
# scripts/lock.py is checked like the package; the other scripts are not (they are not under lint today).
SRC     := src tests scripts/lock.py
SHOT    ?= build/demo.png
ARGS    ?=

# The package is importable without an editable install (none is possible
# offline): src/ goes on PYTHONPATH for every target. pytest also sets
# `pythonpath = ["src"]`, so a bare `pytest` works too.
export PYTHONPATH := $(CURDIR)/src$(if $(PYTHONPATH),:$(PYTHONPATH))

help:              ## this list
	@echo "imfeel targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
	  | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "interpreter: $(PY)"

UNLOCKED ?=

# The offline recipe. This target does not run it for you: a venv is a
# machine-specific object and the recipe reuses another project's site-packages.
# Run the three commands by hand (or `make bootstrap RUN=1 SITE=<site-packages>`).
#
#   1. python3 -m venv .venv
#   2. echo <a site-packages that has imgui-bundle 1.92.900, imscribe, imtypeset, pytest, ruff,
#      black and mypy> > .venv/lib/python3.11/site-packages/deps.pth
#      (this tree used pptmstr's: ~/Source/pptmstr/.venv/lib/python3.11/site-packages)
#   3. echo <this worktree>/src > .venv/lib/python3.11/site-packages/imfeel_src.pth
#
# With the network (`make bootstrap RUN=1 NET=1`): the same set CI installs. A venv from $(PYTHON),
# `pip install --require-hashes --only-binary :all: -r requirements-dev.lock` (every file checked
# against its hash), and imfeel editable with no dependencies and no build isolation, built by the
# hatchling that lock installed. It stops first where the lock does not cover this interpreter
# (`scripts/lock.py covers`). Without a lock, or with UNLOCKED=1, `pip install -e '.[dev]'`
# installs pyproject.toml's ranges instead, the newest of everything they allow, as the weekly
# newest-versions run does. An existing venv is kept: pip replaces what it holds.
bootstrap:         ## print the venv recipes (RUN=1 SITE=<site-packages> offline; RUN=1 NET=1 from the lock)
	@if [ -n "$(RUN)" ] && [ -n "$(NET)" ]; then \
	  if [ -z "$(strip $(UNLOCKED))" ] && [ -e requirements-dev.lock ]; then \
	    $(PYTHON) scripts/lock.py covers || exit 1; \
	    test -x $(PY) || $(PYTHON) -m venv $(VENV) || exit 1; \
	    echo "bootstrap: locked: installing exactly what requirements-dev.lock names, every file checked against its hash"; \
	    $(PY) -m pip install --require-hashes --only-binary :all: -r requirements-dev.lock && \
	    $(PY) -m pip install --no-deps --no-build-isolation -e . || exit 1; \
	  else \
	    echo "bootstrap: UNLOCKED: pyproject.toml's ranges, so every version is today's newest ($(if $(strip $(UNLOCKED)),UNLOCKED was asked for,there is no requirements-dev.lock: make lock writes it))"; \
	    test -x $(PY) || $(PYTHON) -m venv $(VENV) || exit 1; \
	    $(PY) -m pip install -e '.[dev]' || exit 1; \
	  fi; \
	  echo "venv ready: $(VENV)"; \
	elif [ -n "$(RUN)" ]; then \
	  test -n "$(SITE)" || { echo "usage: make bootstrap RUN=1 SITE=/path/to/site-packages (offline) or make bootstrap RUN=1 NET=1 (network)"; exit 2; }; \
	  python3 -m venv $(VENV) && \
	  sp=$$($(VENV)/bin/python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])') && \
	  echo "$(SITE)" > "$$sp/deps.pth" && \
	  echo "$(CURDIR)/src" > "$$sp/imfeel_src.pth" && \
	  echo "venv ready: $(VENV)"; \
	else \
	  sed -n '/^# The offline recipe/,/^bootstrap:/p' $(firstword $(MAKEFILE_LIST)) | sed '$$d'; \
	fi

# The dependency lock: requirements-dev.lock and requirements.lock (scripts/lock.py says what
# each is). `lock` is the one target here that needs the network and uv (the version lock.py
# names, UV_VERSION; UV=/path/to/uv names one that is not on PATH); it refuses in a sentence
# without either, and replaces both files or neither. It keeps every version the current lock
# holds unless UPGRADE=1 asks for the newest that pyproject.toml's ranges allow.
UV      ?= uv
UPGRADE ?=
lock:              ## resolve the lock with uv (network); UPGRADE=1 takes the newest
	@test -x $(PY) || { echo "no $(PY): run 'make bootstrap' first (the lock is checked with packaging)"; exit 1; }
	$(PY) scripts/lock.py lock --uv "$(UV)" $(if $(filter-out 0,$(strip $(UPGRADE))),--upgrade)

lock-check:        ## offline: both lock files exist and agree with pyproject.toml
	$(PY) scripts/lock.py check

test:              ## pytest
	$(PY) -m pytest -q

# Both run, and the target fails if either did: a ruff failure does not hide black's.
lint:              ## ruff check + black --check (both always run)
	@status=0; \
	$(PY) -m ruff check $(SRC) || status=1; \
	$(PY) -m black --check $(SRC) || status=1; \
	exit $$status

# Writes source files tree-wide: when several agents write at once, prefer format-file.
format:            ## black, in place, across the whole tree
	$(PY) -m black $(SRC)

format-file:       ## black, in place, on FILE= only
	@test -n "$(FILE)" || { echo 'usage: make format-file FILE=path/to/file.py'; exit 2; }
	$(PY) -m black $(FILE)

typecheck:         ## mypy over the package
	$(PY) -m mypy src/imfeel

# Serial, and stops at the first failure as make does; `make -k check` goes on to the later
# targets and reports every failure (CI runs each one as a step of its own).
check: lint typecheck lock-check test   ## everything the gate runs

demo:              ## run the demo app (ARGS= passes through)
	$(PY) -m imfeel.demo $(ARGS)

# scripts/with_display.sh runs the command on the real display where one answers, and otherwise on
# a private Xvfb (a user and mount namespace over TCP: `xvfb-run` hangs in a sandbox). The grab is
# numpy-free (glReadPixels + a zlib PNG writer), so nothing needs installing. SHOT= names the PNG,
# under the repository (the private server's /tmp shadows the caller's).
shot:              ## screenshot the demo to build/demo.png (SHOT=, ARGS= e.g. "--window list")
	@mkdir -p $(dir $(SHOT))
	scripts/with_display.sh $(PY) -m imfeel.demo --screenshot $(SHOT) $(ARGS)

shots:             ## one screenshot per demo window into build/shots/
	@mkdir -p build/shots
	@for w in $$($(PY) -m imfeel.demo --list); do \
	  scripts/with_display.sh $(PY) -m imfeel.demo --window $$w --screenshot build/shots/$$w.png $(ARGS) || exit $$?; \
	done

# Each scripts/display/<name>.py opens the real hello_imgui runner, plays input into io, measures,
# and exits non-zero if a check fails. Files starting with an underscore are helpers, not checks.
# Every check runs even if an earlier one failed; the target fails if any did. NOT part of `check`:
# it needs a display (or the private Xvfb with_display.sh makes) and a few seconds a script.
# CHECK=keys_pane runs one.
display-checks:    ## run the real-display checks in scripts/display/ (CHECK=name for one)
	@status=0; \
	for f in $(if $(CHECK),scripts/display/$(CHECK).py,$$(ls scripts/display/[a-z]*.py)); do \
	  echo "== $$f"; \
	  scripts/with_display.sh $(PY) $$f || status=1; \
	done; \
	exit $$status

# A wheel and an sdist of a COMMIT (git archive; the working tree is not read), built twice and
# compared, held to what pyproject.toml describes, with sha256 and requirement strings. Needs
# `build` and `hatchling` in $(PY)'s interpreter (the dev extra); builds with no network.
# `-P` keeps the repository's own build/ directory from being imported as the `build` package.
# Nothing is pushed, tagged or uploaded: docs/RELEASING.md is the owner's part.
DIST_DIR ?= dist
DIST_REV ?= HEAD

dist:              ## build a wheel and an sdist of HEAD (not the working tree) into dist/, twice, with sha256
	$(PY) -P scripts/make_dist.py --out "$(DIST_DIR)" --rev "$(DIST_REV)" $(ARGS)

clean:             ## remove caches and generated files
	rm -rf .mypy_cache .ruff_cache .pytest_cache build dist
	find . -name __pycache__ -type d -not -path './.venv/*' -prune -exec rm -rf {} +
