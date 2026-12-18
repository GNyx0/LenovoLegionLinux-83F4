# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

"""Application entry point for the modern Legion Control interface."""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import List

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from .backend import LegionBackend
from .theme import apply_theme
from .window import MainWindow, NAV_ITEMS


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Legion Control - modern LLL control center")
    parser.add_argument(
        "--page", default=None, help="initial page key (default: last used page)"
    )
    parser.add_argument(
        "--screenshot", metavar="DIR", help="render each page to PNG in DIR and exit"
    )
    parser.add_argument(
        "--screenshot-delay",
        type=float,
        default=6.5,
        help="seconds to wait for telemetry before capturing (default 6.5)",
    )
    return parser.parse_args(argv)


def _capture(app: QApplication, window: MainWindow, directory: str) -> None:
    os.makedirs(directory, exist_ok=True)
    for key, _label, _icon, _title, _subtitle, _cls in NAV_ITEMS:
        window.set_page(key)
        for _ in range(6):
            app.processEvents()
        time.sleep(0.08)
        app.processEvents()
        filename = os.path.join(directory, f"{key}.png")
        pixmap = window.grab()
        pixmap.save(filename)
        print(f"saved {filename}")
    window.close()
    app.quit()


def main(argv: List[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Legion Control")
    app.setApplicationDisplayName("Legion Control")
    app.setOrganizationName("83F4-custom")
    apply_theme(app)

    backend = LegionBackend()
    window = MainWindow(backend, persist=not bool(args.screenshot))
    if args.page:
        window.set_page(args.page)
    screen = app.primaryScreen()
    if screen is not None and not window.restored_geometry:
        geometry = screen.availableGeometry()
        window.move(geometry.center() - window.rect().center())

    if args.screenshot:
        window.show()
        app.processEvents()
        QTimer.singleShot(
            int(args.screenshot_delay * 1000),
            lambda: _capture(app, window, args.screenshot),
        )
        app.exec()
        return 0

    window.show()
    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
