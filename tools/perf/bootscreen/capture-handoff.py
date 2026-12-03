#!/usr/bin/env python3
"""Render the handoff previews from the frozen integration archive."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    runpy.run_path(str(Path(__file__).with_name('check-retained.py')), run_name='__main__')
