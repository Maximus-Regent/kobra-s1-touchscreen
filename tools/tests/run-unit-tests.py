#!/usr/bin/env python3
"""Run UX unit tests without loading a native LVGL binding."""
from pathlib import Path
import sys
from types import ModuleType
import unittest


def unexpected_lvgl_call(*args):
    raise AssertionError("UX unit tests must mock LVGL calls")


def main():
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "app"))
    # ui_type resolves color_hex when App is imported. These tests mock rendering.
    lvgl = ModuleType("lvgl")
    lvgl.color_hex = unexpected_lvgl_call
    sys.modules["lvgl"] = lvgl
    suite = unittest.TestSuite()
    for name in ("ux-fix1", "ux-fix2"):
        suite.addTests(unittest.TestLoader().discover(str(root / "tools/ux" / name)))
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
