#!/usr/bin/python3
"""Launch the modern Legion Control UI without installing the package."""

import os
import sys

# Make it possible to run directly from the source checkout.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from legion_linux.legion_control.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
