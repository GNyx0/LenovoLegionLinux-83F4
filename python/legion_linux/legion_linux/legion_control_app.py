#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

"""Launch the modern Legion Control UI without installing the package."""

import os
import sys

# Make it possible to run directly from the source checkout.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from legion_linux.legion_control.app import main  # pylint: disable=wrong-import-position  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
