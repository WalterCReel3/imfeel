"""The imfeel demo: one window per component family, every default shown and labelled.

Run it with `python -m imfeel.demo` (`make demo`); `--screenshot PATH` renders and exits
(`make shot`). The pages are in `imfeel.demo.pages`; the demo is the specification.
"""

from __future__ import annotations

from .app import build_runner, main
from .pages import PAGES, PAGES_BY_KEY, Page, all_declared
from .state import AppState, Demo

__all__ = [
    "PAGES",
    "PAGES_BY_KEY",
    "AppState",
    "Demo",
    "Page",
    "all_declared",
    "build_runner",
    "main",
]
