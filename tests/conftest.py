"""
Shared fixtures: `sim` (a headless Dear ImGui context, see `tests/harness.py`) and a guard.

**The frame guard (`_no_frame_left_open`, autouse).** The Dear ImGui context is
process-wide. A test that raises between `begin` and `end` leaves it mid-frame,
and then every later test that starts a frame fails in `new_frame` ("Forgot to
call Render() or EndFrame()"), in files that have nothing to do with the one
that broke. After each test the guard closes an open frame with Dear ImGui's
own error recovery and warns, naming the test. The project turns warnings into
errors (`filterwarnings = ["error"]`), so the blame lands on that test only.
Same design as imscribe's `tests/conftest.py`.
"""

from __future__ import annotations

import sys
import warnings
from collections.abc import Iterator

import pytest

from harness import Sim, close_open_frame


@pytest.fixture
def sim() -> Iterator[Sim]:
    """A fresh headless context per test, destroyed (with any open frame closed) after."""
    s = Sim()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture(autouse=True)
def _no_frame_left_open(request: pytest.FixtureRequest) -> Iterator[None]:
    """After every test: a frame it left open is closed, and said."""
    yield
    if "imgui_bundle" not in sys.modules:
        return
    if close_open_frame():
        warnings.warn(
            f"{request.node.nodeid} left a Dear ImGui frame open (it raised between begin and "
            "end, or never ended its frame); tests/conftest.py closed it so the tests after "
            "it can run frames",
            stacklevel=1,
        )
