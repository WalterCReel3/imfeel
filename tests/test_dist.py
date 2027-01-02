"""
The version a host can read, and `make dist`: a wheel and an sdist of a commit.

Adapted from imscribe's `tests/test_dist.py`. Four things are held here:

- the version is one string in the two places it is written, and what `pyproject.toml` says the
  wheel and the sdist hold is what `scripts/make_dist.py` demands of them;
- the script's own promises, against a STAND-IN builder (a small script that writes a zip and a
  tar.gz the way hatchling is expected to): the commit and not the working tree, two builds
  compared, the contents checked, nothing installed on a refusal;
- the REAL builder, where `build` and `hatchling` are installed (they are in the dev extra, and
  skipped when they are not): a wheel is built from a copy of this tree, holds the vendored font
  and its licence, and `imfeel.fonts` finds them when the wheel is unpacked somewhere else;
- the shape of `.github/workflows/*.yml`, which was written without being run on GitHub: what a
  test can hold is that every action is named by a commit, that only the two publishing jobs have
  `id-token: write`, that PyPI is reached by a pushed tag and nothing else, that ci.yml installs
  from the lock and every check step runs whatever the others did (ci.yml and the weekly
  newest.yml alike), and that newest.yml is never a check on a pull request.

What is NOT tested here: the workflows' runs on GitHub, the upload, and `pip install` from an
index (no network). `docs/RELEASING.md` says so.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

import imfeel

_ROOT = Path(__file__).resolve().parent.parent
_SCRIPT = _ROOT / "scripts" / "make_dist.py"
_WORKFLOWS = _ROOT / ".github" / "workflows"

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
needs_make = pytest.mark.skipif(shutil.which("make") is None, reason="make is not installed")


def _script() -> ModuleType:
    """`scripts/make_dist.py` as a module, without putting `scripts/` on `sys.path`."""
    spec = importlib.util.spec_from_file_location("_make_dist_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pyproject() -> dict[str, Any]:
    return tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# The version, and what pyproject.toml says is shipped
# ---------------------------------------------------------------------------


def test_the_version_is_one_string_in_the_two_places_it_is_written() -> None:
    stated = _pyproject()["project"]["version"]
    assert imfeel.__version__ == stated
    assert re.fullmatch(r"\d+\.\d+\.\d+", stated), stated
    # The script reads the two the way this file does.
    assert _script().declared_version(_ROOT) == (stated, stated)


def test_what_pyproject_says_the_wheel_and_the_sdist_hold() -> None:
    project = _pyproject()
    script = _script()
    assert project["build-system"]["build-backend"] == "hatchling.build"
    targets = project["tool"]["hatch"]["build"]["targets"]
    assert targets["wheel"] == {"packages": [script.PACKAGE]}
    assert (_ROOT / script.PACKAGE / "py.typed").is_file()
    # The sdist: the package and the three files a build of the wheel reads, and nothing else.
    included = targets["sdist"]["include"]
    assert sorted(included) == sorted(
        ["/" + script.PACKAGE, *("/" + n for n in script.SDIST_HOLDS)]
    )
    assert set(script.SDIST_HOLDS) == {"pyproject.toml", "LICENSE", project["project"]["readme"]}
    assert project["project"]["readme"] == "README-pypi.md"
    assert (_ROOT / "README-pypi.md").is_file()
    assert project["project"]["license"] == "MIT"
    assert project["project"]["license-files"] == ["LICENSE"]
    assert project["project"]["requires-python"] == ">=3.11"
    # The vendored font and its licence are files the wheel must hold, and exist in the tree.
    for member in script.WHEEL_REQUIRED:
        assert (_ROOT / script.PACKAGE / member).is_file(), member
    # The two tools `make dist` runs are what the dev extra installs, and twine is there too.
    dev = " ".join(project["project"]["optional-dependencies"]["dev"])
    for tool in (*script.TOOLS, "twine"):
        assert re.search(rf"\b{tool}>=", dev), tool


def test_the_dependencies_and_urls_are_what_the_release_was_asked_for() -> None:
    project = _pyproject()["project"]
    assert "imgui-bundle==1.92.900" in project["dependencies"]
    assert "imscribe>=0.3.0" in project["dependencies"]
    assert project["urls"]["Repository"] == "https://github.com/WalterCReel3/imfeel"
    assert project["name"] == "imfeel"
    # A classifier names a Python that has been run: 3.11 only, until CI's other legs are green.
    pythons = [c for c in project["classifiers"] if re.search(r"Python :: 3\.\d+$", c)]
    assert pythons == ["Programming Language :: Python :: 3.11"]


def test_the_package_finds_its_font_beside_itself() -> None:
    """`ASSETS_DIR` is relative to the module, so the wheel's layout is the source's."""
    from imfeel import fonts

    package = Path(fonts.__file__).resolve().parent
    assert fonts.ASSETS_DIR == package / "assets"
    assert fonts.BOLD_FILE == package / "assets" / "fonts" / "Inconsolata-Bold.ttf"
    assert fonts.BOLD_FILE.is_file()
    assert (fonts.ASSETS_DIR / "fonts" / "OFL.txt").is_file()


# ---------------------------------------------------------------------------
# The member checks, on lists
# ---------------------------------------------------------------------------


def _good_wheel(script: ModuleType, version: str = "1.2.3") -> list[str]:
    info = f"imfeel-{version}.dist-info/"
    return [
        *(f"imfeel/{member}" for member in script.WHEEL_REQUIRED),
        "imfeel/demo/app.py",
        f"{info}METADATA",
        f"{info}WHEEL",
        f"{info}RECORD",
        f"{info}licenses/LICENSE",
    ]


def _good_sdist(script: ModuleType, version: str = "1.2.3") -> list[str]:
    top = f"imfeel-{version}/"
    return [
        top.rstrip("/"),
        *(top + name for name in (*script.SDIST_HOLDS, "PKG-INFO", ".gitignore")),
        *(f"{top}src/imfeel/{member}" for member in script.WHEEL_REQUIRED),
        f"{top}src/imfeel/demo/app.py",
    ]


def test_a_wheel_is_the_package_with_its_font_and_licence_and_nothing_else() -> None:
    script = _script()
    assert script.wheel_problems(_good_wheel(script), "1.2.3") == []

    names = _good_wheel(script)
    names.remove("imfeel/assets/fonts/Inconsolata-Bold.ttf")
    assert script.wheel_problems(names, "1.2.3") == [
        "the wheel has no imfeel/assets/fonts/Inconsolata-Bold.ttf"
    ]
    names = _good_wheel(script)
    names.remove("imfeel/assets/fonts/OFL.txt")
    assert script.wheel_problems(names, "1.2.3") == ["the wheel has no imfeel/assets/fonts/OFL.txt"]
    names = _good_wheel(script)
    names.remove("imfeel-1.2.3.dist-info/licenses/LICENSE")
    assert "licenses/LICENSE" in script.wheel_problems(names, "1.2.3")[0]

    strangers = [*_good_wheel(script), "tests/test_x.py", "scripts/make_dist.py"]
    problem = script.wheel_problems(strangers, "1.2.3")
    assert len(problem) == 1 and "2 member(s) outside" in problem[0]
    compiled = [*_good_wheel(script), "imfeel/__pycache__/x.cpython-311.pyc"]
    assert "compiled files" in script.wheel_problems(compiled, "1.2.3")[0]
    # The dist-info of another version is a stranger.
    assert script.wheel_problems(_good_wheel(script), "9.9.9")


def test_an_sdist_is_the_package_and_what_builds_and_describes_it() -> None:
    script = _script()
    assert script.sdist_problems(_good_sdist(script), "1.2.3") == []

    names = [n for n in _good_sdist(script) if not n.endswith("OFL.txt")]
    assert script.sdist_problems(names, "1.2.3") == [
        "the sdist has no src/imfeel/assets/fonts/OFL.txt"
    ]
    names = [*_good_sdist(script), "imfeel-1.2.3/tests/test_a.py", "imfeel-1.2.3/docs/x.md"]
    problem = script.sdist_problems(names, "1.2.3")
    assert len(problem) == 1 and "2 member(s) that are not src/imfeel/" in problem[0]
    assert (
        "outside imfeel-1.2.3/"
        in script.sdist_problems([*_good_sdist(script), "elsewhere/x"], "1.2.3")[0]
    )


# ---------------------------------------------------------------------------
# The script, against a stand-in builder
# ---------------------------------------------------------------------------

_STANDIN = r'''
"""A stand-in for `python -m build`: a zip and a tar.gz of the source it is given."""
import gzip, io, os, re, sys, tarfile, time, zipfile
from pathlib import Path

out = Path(sys.argv[sys.argv.index("--outdir") + 1])
source = Path(sys.argv[-1])
fault = os.environ.get("STANDIN_FAULT", "")
epoch = int(os.environ["SOURCE_DATE_EPOCH"])
stated = (source / "pyproject.toml").read_text()
version = re.search(r'^version\s*=\s*"([^"]+)"', stated, re.M).group(1)
stamp = time.gmtime(epoch)[:6]

def files(*tops):
    found = []
    for top in tops:
        path = source / top
        if path.is_file():
            found.append(path)
        elif path.is_dir():
            found.extend(sorted(p for p in path.rglob("*") if p.is_file()))
    return found

info_dir = f"imfeel-{version}.dist-info"
metadata = f"Metadata-Version: 2.1\nName: imfeel\nVersion: {version}\n"
if fault == "path":
    metadata += f"Built-In: {source}\n"
with zipfile.ZipFile(out / f"imfeel-{version}-py3-none-any.whl", "w") as wheel:
    for path in files("src/imfeel"):
        name = path.relative_to(source / "src").as_posix()
        if fault == "untyped" and name.endswith("py.typed"):
            continue
        if fault == "nofont" and name.endswith(".ttf"):
            continue
        wheel.writestr(zipfile.ZipInfo(name, stamp), path.read_bytes())
    if fault == "tests":
        wheel.writestr(zipfile.ZipInfo("tests/test_it.py", stamp), b"x")
    wheel.writestr(zipfile.ZipInfo(f"{info_dir}/METADATA", stamp), metadata)
    wheel.writestr(zipfile.ZipInfo(f"{info_dir}/WHEEL", stamp), "Wheel-Version: 1.0\n")
    if fault != "unlicensed":
        licence = (source / "LICENSE").read_bytes()
        wheel.writestr(zipfile.ZipInfo(f"{info_dir}/licenses/LICENSE", stamp), licence)

top = f"imfeel-{version}"
sdist_tops = ["src/imfeel", "pyproject.toml", "LICENSE", ".gitignore"]
if fault != "bare":
    sdist_tops.append("README-pypi.md")
if fault == "notes":
    sdist_tops += ["tests", "docs", "scripts"]
raw = io.BytesIO()
with tarfile.open(fileobj=raw, mode="w") as sdist:
    def add(name, data):
        member = tarfile.TarInfo(f"{top}/{name}")
        member.size, member.mtime, member.mode = len(data), epoch, 0o644
        sdist.addfile(member, io.BytesIO(data))
    for path in files(*sdist_tops):
        add(path.relative_to(source).as_posix(), path.read_bytes())
    add("PKG-INFO", metadata.encode())
header_time = int.from_bytes(os.urandom(3), "big") if fault == "clock" else epoch
with open(out / f"{top}.tar.gz", "wb") as handle:
    with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=header_time) as packed:
        packed.write(raw.getvalue())
'''


def _git(where: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return done.stdout.strip()


_TREE = {
    "pyproject.toml": (
        '[project]\nname = "imfeel"\nversion = "9.8.7"\n'
        'dependencies = [\n    "imgui-bundle==1.92.900",\n    "imscribe>=0.3.0",\n]\n'
    ),
    "src/imfeel/__init__.py": '"""committed"""\n__version__ = "9.8.7"\n',
    "src/imfeel/py.typed": "",
    "src/imfeel/demo/app.py": "X = 1\n",
    "src/imfeel/assets/fonts/Inconsolata-Bold.ttf": "font",
    "src/imfeel/assets/fonts/OFL.txt": "licence",
    "tests/test_it.py": "def test_it():\n    pass\n",
    "scripts/make_dist.py": "# the script\n",
    "docs/RELEASING.md": "steps\n",
    "README.md": "readme\n",
    "README-pypi.md": "the page\n",
    "LICENSE": "MIT\n",
    ".gitignore": "dist/\n",
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A committed miniature of this repository, and the stand-in builder beside it."""
    root = tmp_path / "repo"
    for name, text in _TREE.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "--no-gpg-sign", "-m", "a tree")
    (tmp_path / "standin.py").write_text(_STANDIN, encoding="utf-8")
    return root


def _run(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str = "",
    rev: str = "HEAD",
) -> tuple[int, str, Path, Path]:
    """`make()` with the stand-in: the exit code, what was said, the out and stage directories."""
    script = _script()
    monkeypatch.setenv("STANDIN_FAULT", fault)
    out, stage = project.parent / "dist", project.parent / "stage"
    said: list[str] = []
    builder = [sys.executable, "-P", "-B", str(project.parent / "standin.py")]
    try:
        code = script.make(project, out, stage, rev, builder, said.append)
    except script.Stop as stop:
        return int(stop.code), str(stop), out, stage
    return int(code), "\n".join(said), out, stage


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@needs_git
def test_it_builds_the_commit_and_not_the_working_tree(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commit = _git(project, "rev-parse", "HEAD")
    # Two things the commit does not have: an edit, and a file nobody added.
    (project / "src/imfeel/__init__.py").write_text(
        '"""edited"""\n__version__ = "0.0.0"\n', encoding="utf-8"
    )
    (project / "src/imfeel/stray.py").write_text("STRAY = 1\n", encoding="utf-8")

    code, said, out, _ = _run(project, monkeypatch)
    assert code == 0, said

    wheel = out / "imfeel-9.8.7-py3-none-any.whl"
    sdist = out / "imfeel-9.8.7.tar.gz"
    assert sorted(path.name for path in out.iterdir()) == sorted(
        [wheel.name, sdist.name, wheel.name + ".sha256", sdist.name + ".sha256", "BUILT-FROM"]
    )
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        assert archive.read("imfeel/__init__.py").decode().startswith('"""committed"""')
    assert "imfeel/stray.py" not in names
    assert "imfeel/assets/fonts/Inconsolata-Bold.ttf" in names
    assert "imfeel/assets/fonts/OFL.txt" in names
    with tarfile.open(sdist) as archive:
        inside = archive.getnames()
    # The package, what builds it, what describes it; none of the commit's tests, docs or scripts.
    assert sorted(name.removeprefix("imfeel-9.8.7/") for name in inside) == [
        ".gitignore",
        "LICENSE",
        "PKG-INFO",
        "README-pypi.md",
        "pyproject.toml",
        "src/imfeel/__init__.py",
        "src/imfeel/assets/fonts/Inconsolata-Bold.ttf",
        "src/imfeel/assets/fonts/OFL.txt",
        "src/imfeel/demo/app.py",
        "src/imfeel/py.typed",
    ]
    assert "2 path(s) of the working tree" in said and "NOT in what is built" in said

    record = (out / "BUILT-FROM").read_text(encoding="utf-8")
    for built in (wheel, sdist):
        assert (out / f"{built.name}.sha256").read_text() == f"{_sha(built)}  {built.name}\n"
        assert f"sha256: {_sha(built)}  {built.name}" in record
    assert f"commit: {commit}" in record and "version: 9.8.7" in record

    repository = _script().REPOSITORY
    assert repository == "https://github.com/WalterCReel3/imfeel"
    assert f"imfeel @ git+{repository}.git@{commit}" in said
    assert f"imfeel==9.8.7 --hash=sha256:{_sha(wheel)} --hash=sha256:{_sha(sdist)}" in said
    assert "    imgui-bundle==1.92.900" in said and "imscribe>=" not in said
    assert "Nothing below has been published or pushed" in said


@needs_git
def test_the_two_builds_are_made_from_two_exports_and_are_the_same_bytes(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, said, out, stage = _run(project, monkeypatch)
    assert code == 0, said
    assert "two builds from two exports: the same bytes" in said
    for name in ("imfeel-9.8.7-py3-none-any.whl", "imfeel-9.8.7.tar.gz"):
        first, second = stage / "out-first" / name, stage / "out-second" / name
        assert _sha(first) == _sha(second) == _sha(out / name)
    exports = sorted(path.name for path in stage.iterdir() if path.name.startswith("export-"))
    assert exports == ["export-first", "export-second"]


@needs_git
@pytest.mark.parametrize(
    ("fault", "named"),
    [
        # The export's path written into a member: the two exports have two names.
        ("path", ("imfeel-9.8.7.dist-info/METADATA", "PKG-INFO", "sha256")),
        # A clock in the gzip header and every member equal.
        ("clock", ("imfeel-9.8.7.tar.gz", "every member is equal", "container")),
    ],
)
def test_two_builds_that_differ_are_said_and_nothing_is_installed(
    project: Path, monkeypatch: pytest.MonkeyPatch, fault: str, named: tuple[str, ...]
) -> None:
    out = project.parent / "dist"
    out.mkdir()
    (out / "imfeel-0.0.1-py3-none-any.whl").write_text("the build before", encoding="utf-8")

    code, said, _, stage = _run(project, monkeypatch, fault)
    assert code == _script().EXIT_REFUSED
    assert "two builds of one commit differ" in said
    for word in named:
        assert word in said, said
    assert [path.name for path in out.iterdir()] == ["imfeel-0.0.1-py3-none-any.whl"]
    assert (stage / "out-first").is_dir() and (stage / "out-second").is_dir()


@needs_git
@pytest.mark.parametrize(
    ("fault", "named"),
    [
        ("tests", "1 member(s) outside imfeel/ and imfeel-9.8.7.dist-info/: tests/test_it.py"),
        ("untyped", "the wheel has no imfeel/py.typed"),
        ("nofont", "the wheel has no imfeel/assets/fonts/Inconsolata-Bold.ttf"),
        ("unlicensed", "the wheel has no imfeel-9.8.7.dist-info/licenses/LICENSE"),
        ("bare", "the sdist has no README-pypi.md"),
        (
            "notes",
            "the sdist holds 3 member(s) that are not src/imfeel/, pyproject.toml, README-pypi.md, "
            "LICENSE or the backend's own: docs/RELEASING.md, scripts/make_dist.py, "
            "tests/test_it.py",
        ),
    ],
)
def test_a_build_that_is_not_what_pyproject_describes_is_not_installed(
    project: Path, monkeypatch: pytest.MonkeyPatch, fault: str, named: str
) -> None:
    code, said, out, _ = _run(project, monkeypatch, fault)
    assert code == _script().EXIT_REFUSED
    assert named in said, said
    assert not out.exists()


@needs_git
def test_a_commit_whose_two_versions_disagree_is_not_installed(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (project / "src/imfeel/__init__.py").write_text('__version__ = "9.8.6"\n', encoding="utf-8")
    _git(project, "commit", "-q", "--no-gpg-sign", "-a", "-m", "disagree")
    code, said, out, _ = _run(project, monkeypatch)
    assert code == _script().EXIT_REFUSED
    assert "pyproject.toml states version '9.8.7' and src/imfeel/__init__.py '9.8.6'" in said
    assert not out.exists()


@needs_git
def test_a_directory_that_is_not_the_top_of_a_checkout_is_refused(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = _script()
    with pytest.raises(script.Stop) as stop:
        script.resolve(project / "src", "HEAD")
    assert stop.value.code == script.EXIT_CANNOT_START
    with pytest.raises(script.Stop) as stop:
        script.resolve(project, "no-such-rev")
    assert stop.value.code == script.EXIT_CANNOT_START


def test_without_the_tools_it_stops_before_anything_is_written() -> None:
    script = _script()
    assert script.missing_tools(lambda name: None) == ["build", "hatchling"]

    class Namespace:
        origin = None

    assert script.missing_tools(lambda name: Namespace()) == ["build", "hatchling"]
    assert script.missing_tools(lambda name: object()) == ["build", "hatchling"]

    class Real:
        origin = "/somewhere/__init__.py"

    assert script.missing_tools(lambda name: Real()) == []


@needs_make
def test_the_dist_target_hands_the_script_the_commit_and_the_directory() -> None:
    clean = {name: value for name, value in os.environ.items() if name != "MAKEFLAGS"}

    def recipe(*args: str) -> str:
        done = subprocess.run(
            [
                "make",
                "-C",
                str(_ROOT),
                "--no-print-directory",
                "-n",
                "dist",
                "PY=python-stub",
                *args,
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
            env=clean,
        )
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    assert recipe() == 'python-stub -P scripts/make_dist.py --out "dist" --rev "HEAD"'
    assert (
        recipe("DIST_DIR=/tmp/else", "DIST_REV=v0.1.0", "ARGS=--stage /tmp/s")
        == 'python-stub -P scripts/make_dist.py --out "/tmp/else" --rev "v0.1.0" --stage /tmp/s'
    )


# ---------------------------------------------------------------------------
# The real builder
# ---------------------------------------------------------------------------


def _tools_present() -> bool:
    return not _script().missing_tools()


@pytest.mark.skipif(not _tools_present(), reason="build and hatchling are not installed")
def test_a_real_wheel_carries_the_font_and_its_licence_and_finds_them_when_unpacked(
    tmp_path: Path,
) -> None:
    """
    Hatchling builds a wheel from a copy of this tree (its tracked files' sources, `.pyc` left out):
    the font and `OFL.txt` are in it, `licenses/LICENSE` is in it, nothing outside `imfeel/`
    and the dist-info is, and `imfeel.fonts` finds the font from the unpacked wheel and not
    from this tree.
    """
    script = _script()
    source = tmp_path / "source"
    source.mkdir()
    for name in ("pyproject.toml", "LICENSE", "README-pypi.md"):
        shutil.copy2(_ROOT / name, source / name)
    shutil.copytree(
        _ROOT / "src", source / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    out = tmp_path / "out"
    done = subprocess.run(
        [
            sys.executable,
            "-P",
            "-m",
            "build",
            "--no-isolation",
            "--wheel",
            "--outdir",
            str(out),
            str(source),
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
        cwd=tmp_path,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    (wheel,) = out.glob("*.whl")
    version = _pyproject()["project"]["version"]
    assert wheel.name == f"imfeel-{version}-py3-none-any.whl"
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        unpacked = tmp_path / "site"
        archive.extractall(unpacked)
    assert script.wheel_problems(names, version) == []

    # From the unpacked wheel, in a fresh interpreter, with this tree's `src` not on the path.
    probe = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "import imfeel; from imfeel import fonts;"
        "print(imfeel.__file__); print(fonts.BOLD_FILE); print(fonts.BOLD_FILE.is_file());"
        "print((fonts.ASSETS_DIR / 'fonts' / 'OFL.txt').is_file())"
    )
    env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    found = subprocess.run(
        [sys.executable, "-I", "-c", probe, str(unpacked)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        cwd=tmp_path,
        env=env,
    )
    assert found.returncode == 0, found.stdout + found.stderr
    package_file, font_file, font_found, licence_found = found.stdout.split("\n")[:4]
    assert Path(package_file).is_relative_to(unpacked), package_file
    assert Path(font_file) == unpacked / "imfeel" / "assets" / "fonts" / "Inconsolata-Bold.ttf"
    assert (font_found, licence_found) == ("True", "True")


# ---------------------------------------------------------------------------
# The workflows (written without being run on GitHub)
# ---------------------------------------------------------------------------


def _workflow(name: str) -> str:
    return (_WORKFLOWS / name).read_text(encoding="utf-8")


def _body(text: str) -> str:
    """The file without its comment lines: what GitHub reads."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def _jobs(text: str) -> dict[str, str]:
    """Each job's text, split at the two-space-indented job names under `jobs:`."""
    body = _body(text).split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([a-z][a-z0-9-]*):\n", body, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


@pytest.mark.parametrize("name", ["release.yml", "ci.yml", "newest.yml"])
def test_every_action_is_named_by_a_commit(name: str) -> None:
    uses = re.findall(r"^\s*(?:-\s+)?uses:\s*(\S+)", _body(_workflow(name)), re.MULTILINE)
    assert uses
    for used in uses:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", used), used
    # Each is read from a version on the line above, as imscribe's release.yml does.
    text = _workflow(name).splitlines()
    for number, line in enumerate(text):
        if re.match(r"^\s*(-\s+)?uses:", line) and "gh-action-pypi-publish" not in line:
            assert re.match(r"^\s*# v\d+\.\d+\.\d+$", text[number - 1]), line


def test_newest_uses_the_same_commits_as_ci() -> None:
    def commits(name: str) -> dict[str, str]:
        pattern = r"^\s*(?:-\s+)?uses:\s*(\S+)@([0-9a-f]{40})"
        return dict(re.findall(pattern, _body(_workflow(name)), re.M))

    assert commits("newest.yml") == commits("ci.yml")
    assert set(commits("newest.yml")) == {"actions/checkout", "actions/setup-python"}


def test_release_publishes_to_pypi_for_a_pushed_tag_and_to_testpypi_for_a_run_by_hand() -> None:
    text = _workflow("release.yml")
    body = _body(text)
    assert re.search(r"^on:\n  workflow_dispatch:\n", body, re.MULTILINE)
    assert re.search(r'^  push:\n    tags:\n      - "v\*"$', body, re.MULTILINE)
    assert "branches" not in body.split("\njobs:\n")[0]
    # The top level can read the repository and nothing more.
    assert re.search(r"^permissions:\n  contents: read\n", body, re.MULTILINE)
    jobs = _jobs(text)
    assert list(jobs) == ["build", "publish-pypi", "publish-testpypi"]
    # Only the two publishing jobs may ask for an identity token, and each needs the build.
    assert "id-token" not in jobs["build"]
    for name in ("publish-pypi", "publish-testpypi"):
        assert "needs: build" in jobs[name]
        assert "id-token: write" in jobs[name]
        assert "pypa/gh-action-pypi-publish@" in jobs[name]
        assert "skip-existing: true" in jobs[name]
    pypi, testpypi = jobs["publish-pypi"], jobs["publish-testpypi"]
    assert "if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')" in pypi
    assert "name: pypi\n" in pypi and "https://pypi.org/project/imfeel/" in pypi
    assert "repository-url" not in pypi
    assert (
        "if: github.event_name == 'workflow_dispatch' && github.event.inputs.testpypi == 'true'"
        in testpypi
    )
    assert "name: testpypi\n" in testpypi and "https://test.pypi.org/project/imfeel/" in testpypi
    assert "repository-url: https://test.pypi.org/legacy/" in testpypi
    assert re.search(r"testpypi:\n(?:.*\n)*?\s+default: false", body)
    # The build refuses a tag that is not the version, builds with make_dist and checks the page.
    build = jobs["build"]
    assert 'test "v$version" = "$RELEASE_TAG"' in build
    assert "scripts/make_dist.py --out dist --rev HEAD" in build
    assert "twine check --strict" in build
    # Its tools come from the lock with hashes (as ci.yml's dist job does), after the checkout
    # that puts the lock on the runner, and are not resolved from ranges on the day of the tag.
    assert "pip install --require-hashes -r requirements-dev.lock" in build
    assert "build>=" not in build and "hatchling>=" not in build and "twine>=" not in build
    assert build.index("actions/checkout@") < build.index("requirements-dev.lock")
    assert build.index("requirements-dev.lock") < build.index("scripts/make_dist.py")
    assert "python -P -m imfeel.demo --list" in build.replace("bin/python", "python")
    assert "OFL.txt" in build and "BOLD_FILE" in build
    # No token is stored anywhere.
    assert "secrets." not in body and "password" not in body


def _apt_packages(job: str) -> list[str]:
    block = re.search(
        r"apt-get install -y --no-install-recommends \\\n((?:\s+[\w.+-]+.*\\?\n)+)", job
    )
    assert block is not None
    return sorted(re.findall(r"[a-z][\w.+-]+", block.group(1).replace("\\", " ")))


# The condition every check step carries: it runs after another check was red, and not when the
# venv was not made, was the wrong Python, or the run was cancelled.
_ALWAYS = (
    "if: ${{ !cancelled() && steps.venv.outcome == 'success' "
    "&& steps.python.outcome == 'success' }}"
)


def _steps(job: str) -> list[str]:
    """Each step's text, split at the six-space-indented `- name:` lines."""
    return re.split(r"(?m)^(?=      - name: )", job)[1:]


def _run_line(step: str) -> str | None:
    found = re.search(r"(?m)^        run: (\S.*)$", step)
    return found.group(1) if found else None


_CHECKS = [".venv/bin/python -m pip check", "make lint", "make typecheck", "make test"]


def _check_steps(job: str) -> dict[str, str]:
    """The steps that are a check: their `run:` is one command, and the command is named here."""
    named = [*_CHECKS, "make lock-check"]
    return {run: step for step in _steps(job) if (run := _run_line(step)) in named}


@pytest.mark.parametrize(("name", "lock"), [("ci.yml", True), ("newest.yml", False)])
def test_every_check_is_its_own_step_and_runs_whatever_the_others_did(
    name: str, lock: bool
) -> None:
    text = _workflow(name)
    body = _body(text)
    job = _jobs(text)["check"]
    # `make check` would stop at the first red target: its targets are steps of their own.
    assert "make check" not in body
    # A red step makes the job red and nothing makes it green again.
    assert "continue-on-error" not in body
    want = [*_CHECKS, *(["make lock-check"] if lock else [])]
    checks = _check_steps(job)
    assert list(checks) == want
    for run, step in checks.items():
        assert _ALWAYS in step, run
        assert step.count("run:") == 1 and "if:" in step and step.count("if:") == 1
    # The two steps the condition names come before the checks, and nothing else follows them: a
    # step that has no `if:` of its own is skipped once one has failed.
    steps = _steps(job)
    venv_at = [i for i, s in enumerate(steps) if "        id: venv\n" in s]
    python_at = [i for i, s in enumerate(steps) if "        id: python\n" in s]
    assert len(venv_at) == len(python_at) == 1 and venv_at[0] < python_at[0]
    assert "if:" not in steps[venv_at[0]] and "if:" not in steps[python_at[0]]
    assert [_run_line(s) for s in steps[python_at[0] + 1 :]] == want
    # The venv is checked against the matrix.
    python_step = steps[python_at[0]]
    assert 'WANT: "${{ matrix.python }}"' in python_step and "sys.version_info" in python_step
    assert ("make lock-check" in body) is lock


def test_ci_installs_from_the_lock_and_newest_installs_without_it() -> None:
    ci_jobs = _jobs(_workflow("ci.yml"))
    venv = next(s for s in _steps(ci_jobs["check"]) if "        id: venv\n" in s)
    assert "pip install --require-hashes -r requirements-dev.lock" in venv
    # imfeel itself: editable, nothing else resolved, built by the hatchling the lock installed.
    assert "pip install --no-deps --no-build-isolation -e ." in venv
    assert "pip freeze" in venv
    assert venv.index("requirements-dev.lock") < venv.index("--no-deps") < venv.index("pip freeze")
    assert "cache: pip\n          cache-dependency-path: requirements-dev.lock" in ci_jobs["check"]
    # The build job takes its tools from the lock with hashes, not from ranges.
    assert "--require-hashes -r requirements-dev.lock" in ci_jobs["dist"]
    assert "build>=" not in ci_jobs["dist"] and "twine>=" not in ci_jobs["dist"]

    newest = _workflow("newest.yml")
    venv = next(s for s in _steps(_jobs(newest)["check"]) if "        id: venv\n" in s)
    assert "pip install -e '.[dev]'" in venv and "pip freeze" in venv
    assert ".lock" not in _body(newest) and "--require-hashes" not in _body(newest)


def test_ci_runs_its_checks_and_builds_the_dist_and_installs_what_release_installs() -> None:
    ci = _workflow("ci.yml")
    body = _body(ci)
    assert re.search(
        r"^on:\n  workflow_dispatch:\n  push:\n    branches:\n      - main\n", body, re.M
    )
    assert "pull_request:" in body
    assert re.search(r"^permissions:\n  contents: read\n", body, re.MULTILINE)
    assert "id-token" not in body and "secrets." not in body
    jobs = _jobs(ci)
    assert list(jobs) == ["check", "dist"]
    assert (
        'python:\n          - "3.11"\n          - "3.12"\n          - "3.13"\n          - "3.14"'
        in jobs["check"]
    )
    assert "fail-fast: false" in jobs["check"]
    release_build = _jobs(_workflow("release.yml"))["build"]
    libraries = [p for p in _apt_packages(jobs["check"]) if p.startswith("lib")]
    assert libraries == [p for p in _apt_packages(release_build) if p.startswith("lib")]
    assert "scripts/make_dist.py" in jobs["dist"] and "twine check --strict" in jobs["dist"]


def test_newest_is_a_weekly_run_that_is_never_a_check_on_a_pull_request() -> None:
    newest = _workflow("newest.yml")
    body = _body(newest)
    # Its triggers are exactly a weekly schedule and a run by hand.
    assert re.search(
        r'^on:\n  workflow_dispatch:\n  schedule:\n    - cron: "\d+ \d+ \* \* \d"\n\npermissions:',
        body,
        re.M,
    )
    on = body.split("\npermissions:\n", 1)[0]
    for trigger in ("push", "pull_request", "pull_request_target", "workflow_run"):
        assert trigger not in on
    assert re.search(r"^permissions:\n  contents: read\n", body, re.MULTILINE)
    assert "id-token" not in body and "secrets." not in body
    jobs = _jobs(newest)
    assert list(jobs) == ["check"]
    ci_check = _jobs(_workflow("ci.yml"))["check"]

    def matrix(job: str) -> str:
        found = re.search(r"    strategy:\n(?:      .*\n)+", job)
        assert found is not None
        return found.group(0)

    # The same matrix, and the same system libraries, as ci.yml and release.yml.
    assert matrix(jobs["check"]) == matrix(ci_check)
    assert "fail-fast: false" in jobs["check"]
    release_build = _jobs(_workflow("release.yml"))["build"]
    libraries = [p for p in _apt_packages(jobs["check"]) if p.startswith("lib")]
    assert libraries == [p for p in _apt_packages(release_build) if p.startswith("lib")]
    assert libraries == [p for p in _apt_packages(ci_check) if p.startswith("lib")]
