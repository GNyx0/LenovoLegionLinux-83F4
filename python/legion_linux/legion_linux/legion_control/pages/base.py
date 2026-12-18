# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

"""Shared helpers for the modern control center pages."""

from __future__ import annotations

from typing import Callable, Optional, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..backend import BackendError
from ..widgets import make_label


class BasePage(QWidget):
    # Keep dashboards readable on wide monitors instead of stretching every
    # card and gauge across the whole window.  The scroll area centres the
    # page when the viewport is wider than this.
    MAX_CONTENT_WIDTH = 2200

    def __init__(self, controller, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMaximumWidth(self.MAX_CONTENT_WIDTH)
        self.ctrl = controller
        self.backend = controller.backend
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(28, 14, 28, 26)
        self.root.setSpacing(18)
        self.ctrl.sampled.connect(self.on_sample)

    def on_sample(self, sample: dict) -> None:  # pragma: no cover - overridden
        pass

    def card(
        self,
        margins: Tuple[int, int, int, int] = (20, 18, 20, 18),
        spacing: int = 12,
    ) -> Tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("Card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(*margins)
        layout.setSpacing(spacing)
        return frame, layout

    @staticmethod
    def card_header(
        title: str,
        subtitle: Optional[str] = None,
        right: Optional[QWidget] = None,
    ) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(2)
        text.addWidget(make_label(title, "h3"))
        if subtitle:
            text.addWidget(make_label(subtitle, "small"))
        row.addLayout(text)
        row.addStretch(1)
        if right is not None:
            row.addWidget(right, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def run(self, func: Callable[[], None], success: Optional[str] = None) -> bool:
        try:
            func()
        except BackendError as exc:
            self.ctrl.error(exc)
            return False
        if success:
            self.ctrl.notify(success, "success")
        return True


def legend_chip(text: str, color: str) -> QLabel:
    label = QLabel(f"●  {text}")
    label.setProperty("role", "small")
    label.setStyleSheet(f"color: {color}; font-size: 11px;")
    return label
