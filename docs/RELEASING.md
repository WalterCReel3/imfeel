# Releasing imfeel

How imfeel gets onto PyPI. It is imscribe's route (`~/Source/imscribe/.github/workflows/release.yml`,
`scripts/make_dist.py`), adapted for a pure-Python wheel. **Everything under "Owner steps" is the
owner's**: the session that wrote this pushed nothing, tagged nothing and published nothing, and
could not (no network, and no account of the owner's).

**Round three: this file now prepares `0.2.0`.** Round two wrote it for the first release, `0.1.0`; the coordinator's brief for round three says `0.1.0` is on PyPI (*relayed, not checked here*), so steps 1 to 4 (the name, the pending trusted publishers, the environments) are what the first release needed and are kept as that record: re-check that they still stand before relying on them. For `0.2.0` the owner's work is steps 5 to 7 with the version changed: the version in `pyproject.toml` and `imfeel.__version__` is `0.2.0` (`tests/test_dist.py` holds them equal), the tag is `v0.2.0`, and nothing was pushed or tagged by the sessions that prepared it. There is no CHANGELOG: the release notes are in `docs/DECISIONS.md` ("Round three: what changes for a user") and the pull request's description. Where this file names `0.1.0` below it is the history of the first release, or says so.

What exists in the tree:

| file | is |
| --- | --- |
| `pyproject.toml` | version `0.2.0` (round two wrote `0.1.0`), `readme = "README-pypi.md"`, MIT with `license-files`, `imgui-bundle==1.92.900`, `imscribe>=0.3.0` (round two wrote `>=0.2.0`), the hatch wheel and sdist lists |
| `README-pypi.md` | the page PyPI shows (imscribe's split: `README.md` is the repository's, in neither file) |
| `scripts/make_dist.py`, `make dist` | builds HEAD twice with `git archive` and `python -m build --no-isolation`, refuses two builds that differ and any member that is not expected, writes `dist/` with sha256 files and `BUILT-FROM` |
| `.github/workflows/release.yml` | build job (its `build`, `hatchling` and `twine` are installed from `requirements-dev.lock` with `--require-hashes`, as in ci.yml's `dist` job), `publish-pypi` (a pushed tag `v*` only), `publish-testpypi` (a manual run with `testpypi: true` only) |
| `.github/workflows/ci.yml` | on push to `main` and on pull requests, CPython 3.11 to 3.14: installs `requirements-dev.lock` with hashes, then `pip check`, `make lint`, `make typecheck`, `make test` and `make lock-check` as separate steps that each run after another failed; and a `make dist` job built from the same lock |
| `.github/workflows/newest.yml` | weekly (Mondays 06:00 UTC) and by hand: the same checks on the newest versions `pyproject.toml`'s ranges allow, no lock, no `lock-check`; blocks no pull request and is not in branch protection. When it is red: a small PR that runs `make lock UPGRADE=1` and fixes what broke (README, "Dependency versions") |
| `tests/test_dist.py` | the version, the script against a stand-in builder, a real wheel where the builder is installed, and the shape of the workflows |

## Owner steps, in order

1. **Check the name.** The PyPI JSON API (`https://pypi.org/pypi/imfeel/json`) answered **404** on
   2026-11-30, which says no project of that name exists (relayed by the coordinator and not
   re-checked by the session that wrote this: it had no network). Confirm in a browser at
   `https://pypi.org/project/imfeel/` and `https://test.pypi.org/project/imfeel/`. A 404 is not a
   reservation: someone can take the name before step 2 does.
2. **Create a pending trusted publisher on PyPI** (`https://pypi.org/manage/account/publishing/`,
   "Add a new pending publisher"): PyPI project name `imfeel`, owner `WalterCReel3`, repository
   `imfeel`, workflow `release.yml`, environment `pypi`. A pending publisher creates the project on
   the first upload and holds the name only until someone uses it. **No token is created or stored
   anywhere**: the workflow exchanges GitHub's OIDC identity for a short-lived upload token.
3. **The same on TestPyPI** (`https://test.pypi.org/manage/account/publishing/`; a separate
   account and a separate form): project `imfeel`, owner `WalterCReel3`, repository `imfeel`,
   workflow `release.yml`, environment **`testpypi`**.
4. **Create the two GitHub environments** (repository Settings, Environments): `pypi` and
   `testpypi`, spelled exactly so (they are in `release.yml` and in the publishers above). Add a
   required reviewer to `pypi` if you want a person to approve the real upload.
5. **Run the TestPyPI rehearsal.** Actions, "release", "Run workflow", on the branch you want to
   rehearse, with `testpypi` ticked. It builds, checks, installs the wheel into a clean venv and
   uploads to TestPyPI as `imfeel <version>` (`0.2.0` now; `0.1.0` when round two wrote this). It never reaches PyPI. **A version uploaded to TestPyPI
   can never be uploaded to it again** (a deleted file's name is not reusable either), so the
   rehearsal spends that version there (if round two's rehearsal ran, `0.1.0` is already spent; it was not run by the sessions that wrote this, as far as they could tell); if you need another, bump the version first.
   *Caveat, from GitHub's documentation as remembered, not checked here:* a manual run is offered
   only for a workflow file that is on the **default branch**. If the "Run workflow" button is not
   there, do step 6 first. Merging publishes nothing: the PyPI job needs a pushed tag.
6. **Merge to `main`** (round two's text: the branch `feat/scroll-window-and-full-demo`, with round one; those are merged as `3b54529`. For `0.2.0`: the pull request from `feat/round-3`, opened by the steward). `ci.yml` then runs on `main`: look at it
   before tagging. Its other legs (3.12 to 3.14) and its `pip install -e '.[dev]'` from the index
   have never run.
7. **Tag and push the tag.** The tag must be the version in `pyproject.toml`, with a `v`:

   ```
   git tag v0.2.0                 # v0.1.0 was the first release
   git push origin v0.2.0
   ```

   The build job refuses a tag that is not `v` plus `pyproject.toml`'s version. Pushing the tag
   starts `release.yml`: build, the install test, then `publish-pypi` in the environment `pypi`
   (waiting for your approval if you set a reviewer). Nothing else sends anything to PyPI.

## Before step 5 or 7: what the build needs from the index

The build job (and CI) install the wheel **from the index with its dependencies**. They need
`imgui-bundle==1.92.900` and an `imscribe` of at least `0.3.0` to be on PyPI (round two wrote `0.2.0`), and `imscribe`'s own
`imtypeset` pin with them. imscribe's notes say `0.2.0` was published on 2026-10-14; the session that
wrote this did not check (no network). If it is not there, the install step fails and nothing is
published; `pip index versions imscribe` says.

The build job's first install step reads the index too: it installs every file `requirements-dev.lock`
names (`imscribe` 0.4.0, `imtypeset`, `imgui-bundle` 1.92.900, `mypy`, `black`, `ruff`, `pytest`, and the
rest) by exact version and sha256, so each must still be downloadable from PyPI or the release stops
there, before building, and publishes nothing. A green CI run on the tagged commit (`ci.yml`'s `dist`
job installs the same lock) shows they were.

## After publishing: how to verify

In a fresh directory, in a fresh venv, on a machine that has a display library
(`libGL`, `libX11`; a headless box needs them for importing `imgui_bundle`):

```
python3 -m venv /tmp/imfeel-check && cd /tmp/imfeel-check
bin/pip install imfeel==0.2.0                 # TestPyPI: add
                                               #   --index-url https://test.pypi.org/simple/
                                               #   --extra-index-url https://pypi.org/simple/
bin/pip check
bin/python -P -c 'import imfeel; from imfeel import fonts; print(imfeel.__version__, fonts.BOLD_FILE.is_file())'
bin/python -P -m imfeel.demo --list
```

It should print `0.2.0 True` and the demo's window names. Then:

- the project page renders (`https://pypi.org/project/imfeel/`), and "Download files" lists
  exactly one wheel and one sdist;
- the files' sha256 on the index equal the build job's log (`dist/BUILT-FROM`). **A re-run of a
  version already on the index goes green and uploads nothing** (`skip-existing: true`), so the
  index may hold the first upload's files and not the run's;
- the wheel carries `imfeel/assets/fonts/Inconsolata-Bold.ttf` and `OFL.txt`
  (`unzip -l imfeel-0.2.0-py3-none-any.whl | grep assets`).

`python -m imfeel.demo` itself needs a display and was not part of any automated release check.

## Running the build yourself

```
make dist                    # HEAD, into dist/: two files, <file>.sha256, BUILT-FROM
make dist DIST_REV=v0.2.0    # another commit or tag (once it exists)
.venv/bin/python -m twine check --strict dist/*.whl dist/*.tar.gz
```

`make dist` builds a **commit**, never the working tree (it says how many paths were uncommitted).
It needs `build`, `hatchling` and `twine` in `.venv` (the `dev` extra; offline, install them once
from a machine with an index). A wheel and an sdist whose members are not what `pyproject.toml`
describes are refused with exit 3, and `dist/` is not touched; two builds of one commit that
differ are refused too.

## What the release installs, and how to refresh it

The build job installs `requirements-dev.lock` with `pip install --require-hashes`, on Python 3.11, before it builds: the same pinned, hash-checked `build`, `hatchling` and `twine` (and their dependencies) that development and CI use. No version is resolved on the day of the tag, and there is no separate lock for the release. The lock is the whole dev lock, not a subset, for the reason given at the head of `ci.yml`. The fresh venv of the install test is separate: it installs the wheel from the index and does not read the lock.

To move the tools, change the lock in a pull request. `make lock` brings the lock in line with an edit to `pyproject.toml` and keeps every version the lock already holds that still satisfies it, so it moves a tool only when you first raise that tool's minimum in the `dev` extra of `pyproject.toml` (then only what no longer satisfies moves). `make lock UPGRADE=1` moves every package to the newest version the ranges allow, not only the tools. Both need the network and the uv version `scripts/lock.py` names (`UV_VERSION`, 0.14.0 at the time of writing; README, "Make targets" says which). `make lock-check` says whether the lock agrees with `pyproject.toml` and runs in CI. Tag only from a commit whose lock is the one CI was green on.

## Decisions made while writing this

- **The sdist holds the package, `pyproject.toml`, `LICENSE` and `README-pypi.md`, and nothing
  else** (imscribe's rule): no tests, docs or scripts, which are in the repository the project page
  links. So the suite cannot be run from an unpacked sdist.
- **The wheel holds `imfeel/` (with `py.typed`, the vendored Inconsolata Bold and `OFL.txt`) and the
  dist-info (with `licenses/LICENSE`)**, and `make_dist.py` refuses a wheel without the font or
  its licence. `imfeel.fonts.ASSETS_DIR` is found relative to the module, so an installed wheel
  finds them where the source tree does; `tests/test_dist.py` builds a real wheel, unpacks it
  elsewhere and reads the font from there (it needs `build` and `hatchling`, and skips without).
  This settles "wheel packaging of `assets/` untried" in `docs/FOR-COORDINATOR.md`.
- **`ci.yml` gets imscribe and imtypeset as dependencies from PyPI, not from sibling checkouts.**
  *Round three wrote that CI ran `pip install -e '.[dev]'`, what a user's install does; since 2027-01-01 it installs the versions in `requirements-dev.lock` (the decision is in `docs/DECISIONS.md`), and only `newest.yml` installs without the lock.* The cost is the same as
  imscribe's: an index without the locked versions stops every job. A sibling checkout was not
  chosen because imfeel's `pyproject.toml` already names a released imscribe floor (`>=0.2.0` when this was written; `>=0.3.0` since round three).
- **CI runs CPython 3.11 to 3.14 but the classifiers name 3.11 only**: only 3.11 has run. Add a
  classifier when its leg is green.
- **Both workflows pin every action by commit** (imscribe's `release.yml` commits, copied because
  there was no network to look up others; imscribe's own `ci.yml` uses major versions, and imfeel's
  is held to the stricter rule). The commits were not re-checked against their tags here.
- **`skip-existing: true` on both upload jobs**, as imscribe has it, with the same cost (see
  "After publishing").
- **The first release is `0.1.0`, `Development Status :: 3 - Alpha`.** Round three makes the next one `0.2.0`, same status (the new API is additive and one behaviour moved: `apply_style(p, scale=s)` with `s != 1.0` also scales Dear ImGui's fonts (`style.font_scale_main`), while `apply_style(p)` is unchanged; see `docs/DECISIONS.md`).

## What was not run

On GitHub: both workflows, the OIDC exchange, the upload, the TestPyPI rehearsal, the pending
publishers. Against an index: `pip install imfeel` and the `imscribe>=0.3.0` resolution (`>=0.2.0` in round two's text). On another
platform than Linux x86-64, or another CPython than 3.11: anything. With a person at a display:
the demo from an installed wheel (only `python -m imfeel.demo --list` was run from one).
