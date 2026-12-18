# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

"""Visual language for the modern Legion Control interface."""

from __future__ import annotations

from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication

FONT_UI = "Noto Sans CJK SC"
FONT_NUM = "DejaVu Sans"

COLORS = {
    "bg": "#0A0D12",
    "bg_soft": "#0E131A",
    "sidebar": "#0B0F15",
    "card": "#141A23",
    "card_alt": "#10161F",
    "text": "#ECF3FF",
    "text_dim": "#9AA7BC",
    "text_faint": "#64718A",
    "line": "rgba(255, 255, 255, 0.065)",
    "accent": "#42B7FF",
    "accent2": "#2EE6FF",
    "success": "#39D98A",
    "warning": "#FFB454",
    "danger": "#FF5D73",
}

MODE_COLORS = {
    "low-power": ("#2ED3B7", "#1A8A96"),
    "balanced": ("#4EA8FF", "#2B6BE0"),
    "performance": ("#FF9E45", "#E0562B"),
    "max-power": ("#FF5C7A", "#B83388"),
    "custom": ("#B096FF", "#6E5CFF"),
}

QSS = r"""
* {
    outline: none;
}
QWidget {
    color: #ECF3FF;
    font-family: "Noto Sans CJK SC";
    font-size: 13px;
    background: transparent;
}
QFrame#WindowRoot {
    background-color: #0B0F15;
    border: 1px solid rgba(255, 255, 255, 0.085);
    border-radius: 18px;
}
QFrame#Sidebar {
    background-color: #0A0E14;
    border-top-left-radius: 18px;
    border-bottom-left-radius: 18px;
    border-right: 1px solid rgba(255, 255, 255, 0.05);
}
QWidget#HeaderBar {
    background: transparent;
}
QFrame#Card {
    background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 1,
                                      stop: 0 rgba(26, 33, 45, 235),
                                      stop: 1 rgba(14, 18, 25, 235));
    border: 1px solid rgba(255, 255, 255, 0.062);
    border-radius: 18px;
}
QFrame#MetricTile {
    background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 1,
                                      stop: 0 rgba(25, 32, 44, 225),
                                      stop: 1 rgba(13, 17, 24, 225));
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 16px;
}
QFrame#GhostCard {
    background-color: rgba(255, 255, 255, 0.028);
    border: 1px solid rgba(255, 255, 255, 0.055);
    border-radius: 14px;
}
QFrame#DialogCard {
    background-color: #121A25;
    border: 1px solid rgba(255, 255, 255, 0.11);
    border-radius: 16px;
}
QFrame#Divider {
    background-color: rgba(255, 255, 255, 0.065);
    max-height: 1px;
    min-height: 1px;
}
QScrollArea#PageScroll {
    border: none;
    background: transparent;
}
QScrollArea#PageScroll > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    width: 8px;
    background: transparent;
    margin: 4px 2px 4px 2px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.15);
    border-radius: 3px;
    min-height: 36px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 0.26);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    height: 0;
}
QLabel[role="h1"] {
    font-size: 24px;
    font-weight: bold;
    color: #F5F9FF;
}
QLabel[role="h2"] {
    font-size: 17px;
    font-weight: bold;
    color: #F2F7FF;
}
QLabel[role="h3"] {
    font-size: 14px;
    font-weight: bold;
    color: #ECF3FF;
}
QLabel[role="body"] {
    font-size: 13px;
    color: #D6E0EF;
}
QLabel[role="muted"] {
    font-size: 12px;
    color: #94A1B6;
}
QLabel[role="small"] {
    font-size: 11px;
    color: #7C899E;
}
QLabel[role="tiny"] {
    font-size: 10px;
    color: #6C7A90;
}
QLabel[role="value"] {
    font-family: "DejaVu Sans";
    font-size: 28px;
    font-weight: bold;
    color: #F5F9FF;
}
QLabel[role="valueSmall"] {
    font-family: "DejaVu Sans";
    font-size: 19px;
    font-weight: bold;
    color: #F5F9FF;
}
QLabel[role="number"] {
    font-family: "DejaVu Sans";
    font-weight: bold;
}
QLabel[role="accent"] {
    color: #42B7FF;
}
QLabel#EmptyHint {
    color: #748198;
    font-size: 12px;
}
QPushButton {
    font-family: "Noto Sans CJK SC";
}
QPushButton#PrimaryButton {
    background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                                      stop: 0 #44B9FF, stop: 1 #30E0FF);
    color: #041019;
    border: none;
    border-radius: 10px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: bold;
}
QPushButton#PrimaryButton:hover {
    background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                                      stop: 0 #63C7FF, stop: 1 #55E7FF);
}
QPushButton#PrimaryButton:pressed {
    background-color: #2A9ADF;
}
QPushButton#PrimaryButton:disabled {
    background-color: #18212E;
    color: #59677D;
}
QPushButton#GhostButton {
    background-color: rgba(255, 255, 255, 0.035);
    border: 1px solid rgba(255, 255, 255, 0.085);
    border-radius: 10px;
    padding: 9px 16px;
    color: #C9D5E6;
    font-size: 13px;
}
QPushButton#GhostButton:hover {
    background-color: rgba(255, 255, 255, 0.075);
    border-color: rgba(255, 255, 255, 0.16);
}
QPushButton#GhostButton:pressed {
    background-color: rgba(255, 255, 255, 0.12);
}
QPushButton#GhostButton:disabled {
    color: #5B677A;
    border-color: rgba(255, 255, 255, 0.04);
}
QPushButton#DangerButton {
    background-color: rgba(255, 93, 115, 0.12);
    border: 1px solid rgba(255, 93, 115, 0.28);
    border-radius: 10px;
    padding: 9px 16px;
    color: #FF90A0;
    font-size: 13px;
}
QPushButton#DangerButton:hover {
    background-color: rgba(255, 93, 115, 0.2);
}
QPushButton#PillButton {
    background-color: rgba(255, 255, 255, 0.03);
    border: 1px solid rgba(255, 255, 255, 0.065);
    border-radius: 15px;
    padding: 6px 13px;
    color: #97A5BA;
    font-size: 12px;
}
QPushButton#PillButton:hover {
    color: #DCE7F7;
    background-color: rgba(255, 255, 255, 0.07);
}
QPushButton#PillButton:checked {
    background-color: rgba(66, 183, 255, 0.16);
    border-color: rgba(66, 183, 255, 0.55);
    color: #DDF5FF;
}
QPushButton#SegmentButton {
    background-color: transparent;
    border: none;
    border-radius: 9px;
    padding: 6px 13px;
    color: #8C9BB1;
    font-size: 12px;
}
QPushButton#SegmentButton:hover {
    color: #D9E6F8;
    background-color: rgba(255, 255, 255, 0.05);
}
QPushButton#SegmentButton:checked {
    background-color: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                                      stop: 0 rgba(68, 185, 255, 0.92),
                                      stop: 1 rgba(48, 224, 255, 0.92));
    color: #05111B;
    font-weight: bold;
}
QPushButton#SegmentButton:disabled {
    color: #566175;
}
QWidget#SegmentBar {
    background-color: rgba(255, 255, 255, 0.032);
    border: 1px solid rgba(255, 255, 255, 0.055);
    border-radius: 11px;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #1C2635;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                                stop: 0 #3EAAF8, stop: 1 #34E3FF);
    border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
    background: #F4FAFF;
    border: 3px solid #3BB1F6;
}
QSlider::handle:horizontal:hover {
    border-color: #60D5FF;
}
QSlider::handle:horizontal:disabled {
    background: #7A879B;
    border-color: #3A4658;
}
QSlider::sub-page:horizontal:disabled {
    background: #3A4658;
}
QLabel#ValueLabel {
    font-family: "DejaVu Sans";
    font-size: 15px;
    font-weight: bold;
    color: #F1F7FF;
}
QToolTip {
    background-color: #151C28;
    color: #E8F1FF;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 7px;
    padding: 6px 9px;
    font-size: 12px;
}
QDialog {
    background-color: #10161F;
}
QDialog QLabel {
    color: #E7EFFD;
}
QLineEdit, QSpinBox {
    background-color: #0D131B;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    padding: 6px 8px;
    color: #E7EFFD;
    selection-background-color: #2D8ED4;
}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor(COLORS["bg"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Base, QColor("#0D131B"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#121A24"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#151C28"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#E8F1FF"))
    palette.setColor(QPalette.ColorRole.Text, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor("#1B2432"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#E7EFFD"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#2F9FE8"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#041019"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#617086"))
    app.setPalette(palette)
    font = QFont(FONT_UI)
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(QSS)


def mode_color(mode: str) -> tuple[str, str]:
    return MODE_COLORS.get(mode, ("#4EA8FF", "#2B6BE0"))
