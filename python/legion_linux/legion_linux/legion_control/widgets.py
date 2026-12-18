# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=invalid-name,too-many-lines,too-few-public-methods,too-many-branches,too-many-statements,unused-argument

"""Reusable, self-painted widgets for the modern control center."""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    pyqtProperty,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSizeGrip,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .theme import FONT_NUM, FONT_UI


def qcolor(value: str | QColor, alpha: Optional[int] = None) -> QColor:
    color = value if isinstance(value, QColor) else QColor(value)
    if alpha is not None:
        color.setAlpha(alpha)
    return color


def make_label(text: str = "", role: Optional[str] = None) -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setProperty("role", role)
    return lab


def repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


# ---------------------------------------------------------------------------
# icons
# ---------------------------------------------------------------------------

_BOLT_POINTS = [
    (13.4, 2.5),
    (5.0, 13.3),
    (11.0, 13.3),
    (9.7, 21.5),
    (19.0, 9.2),
    (13.0, 9.2),
]


def _scaled_icon(painter: QPainter, name: str, rect: QRectF, color, width: float) -> None:
    color = qcolor(color)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.translate(rect.x(), rect.y())
    side = min(rect.width(), rect.height())
    painter.scale(side / 24.0, side / 24.0)
    pen = QPen(
        color,
        width,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    def line(x1: float, y1: float, x2: float, y2: float) -> None:
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def rr(x: float, y: float, w: float, h: float, radius: float = 2.0) -> None:
        painter.drawRoundedRect(QRectF(x, y, w, h), radius, radius)

    def circle(cx: float, cy: float, radius: float, fill: bool = False) -> None:
        if fill:
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(cx, cy), radius, radius)
            painter.restore()
        else:
            painter.drawEllipse(QPointF(cx, cy), radius, radius)

    def poly(points: Sequence[Tuple[float, float]], close: bool = False, fill: bool = False) -> None:
        path = QPainterPath()
        path.moveTo(points[0][0], points[0][1])
        for x, y in points[1:]:
            path.lineTo(x, y)
        if close:
            path.closeSubpath()
        if fill:
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawPath(path)
            painter.restore()
        else:
            painter.drawPath(path)

    if name == "dashboard":
        for x, y in ((3.0, 3.0), (14.0, 3.0), (3.0, 14.0), (14.0, 14.0)):
            rr(x, y, 7.0, 7.0, 2.0)
    elif name == "performance":
        painter.drawArc(QRectF(3.0, 3.5, 18.0, 18.0), 225 * 16, -270 * 16)
        line(12.0, 12.5, 16.5, 8.0)
        circle(12.0, 12.5, 1.25, fill=True)
    elif name == "fan":
        painter.save()
        painter.translate(12.0, 12.0)
        for angle in (0.0, 120.0, 240.0):
            painter.save()
            painter.rotate(angle)
            path = QPainterPath()
            path.moveTo(0.0, -1.4)
            path.cubicTo(2.6, -2.1, 6.6, -4.7, 8.9, -2.8)
            path.cubicTo(10.6, -1.2, 7.0, 1.9, 1.4, 1.1)
            painter.drawPath(path)
            painter.restore()
        painter.restore()
        circle(12.0, 12.0, 1.55, fill=True)
    elif name == "battery":
        rr(2.0, 7.0, 17.0, 10.0, 3.0)
        line(21.0, 10.3, 21.0, 13.7)
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        rr(4.5, 9.3, 6.2, 5.4, 1.5)
        painter.restore()
    elif name == "display":
        rr(2.0, 4.0, 20.0, 13.0, 2.5)
        line(9.0, 20.0, 15.0, 20.0)
        line(12.0, 17.0, 12.0, 20.0)
    elif name == "devices":
        line(3.0, 6.0, 21.0, 6.0)
        line(3.0, 12.0, 21.0, 12.0)
        line(3.0, 18.0, 21.0, 18.0)
        circle(8.0, 6.0, 2.2, fill=True)
        circle(15.0, 12.0, 2.2, fill=True)
        circle(10.0, 18.0, 2.2, fill=True)
    elif name == "monitor":
        poly([(2.0, 17.0), (6.5, 11.0), (10.5, 14.5), (14.0, 7.0), (17.0, 10.0), (22.0, 4.5)])
        line(2.0, 21.0, 22.0, 21.0)
    elif name == "system":
        rr(7.0, 7.0, 10.0, 10.0, 2.0)
        rr(10.0, 10.0, 4.0, 4.0, 1.0)
        for x in (9.0, 12.0, 15.0):
            line(x, 3.0, x, 7.0)
            line(x, 17.0, x, 21.0)
        for y in (9.0, 12.0, 15.0):
            line(3.0, y, 7.0, y)
            line(17.0, y, 21.0, y)
    elif name == "quiet":
        outer = QPainterPath()
        outer.addEllipse(QRectF(4.0, 4.0, 16.0, 16.0))
        cut = QPainterPath()
        cut.addEllipse(QRectF(8.5, 1.5, 16.0, 16.0))
        moon = outer.subtracted(cut)
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawPath(moon)
        painter.restore()
    elif name == "balanced":
        line(12.0, 4.0, 12.0, 20.0)
        line(8.0, 20.0, 16.0, 20.0)
        line(5.0, 7.0, 19.0, 7.0)
        line(5.0, 7.0, 2.5, 12.0)
        line(5.0, 7.0, 7.5, 12.0)
        line(2.5, 12.0, 7.5, 12.0)
        line(19.0, 7.0, 16.5, 12.0)
        line(19.0, 7.0, 21.5, 12.0)
        line(16.5, 12.0, 21.5, 12.0)
    elif name in ("max-power", "bolt"):
        poly(_BOLT_POINTS, close=True, fill=True)
    elif name == "custom":
        line(3.0, 8.0, 21.0, 8.0)
        line(3.0, 16.0, 21.0, 16.0)
        circle(15.0, 8.0, 2.2, fill=True)
        circle(8.0, 16.0, 2.2, fill=True)
    elif name == "temp":
        rr(10.0, 3.0, 4.0, 12.0, 2.0)
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(12.0, 17.2), 3.2, 3.2)
        painter.restore()
        line(12.0, 8.0, 12.0, 14.0)
    elif name == "memory":
        rr(3.0, 7.0, 18.0, 10.0, 1.6)
        for x in (6.0, 9.0, 12.0, 15.0, 18.0):
            line(x, 17.0, x, 20.0)
        line(7.0, 11.0, 17.0, 11.0)
    elif name == "gpu":
        rr(3.0, 7.0, 18.0, 10.0, 2.0)
        circle(17.0, 12.0, 2.0)
        line(5.0, 11.5, 11.0, 11.5)
        line(5.0, 14.5, 9.0, 14.5)
    elif name == "keyboard":
        rr(2.0, 6.0, 20.0, 12.0, 2.2)
        for x in (5.0, 8.0, 11.0, 14.0, 17.0):
            line(x, 10.0, x + 0.8, 10.0)
        line(7.0, 14.0, 17.0, 14.0)
    elif name == "touchpad":
        rr(5.0, 3.0, 14.0, 18.0, 2.2)
        rr(8.0, 6.0, 8.0, 10.0, 1.2)
        line(8.0, 18.0, 16.0, 18.0)
    elif name == "camera":
        rr(3.0, 7.0, 18.0, 11.0, 2.2)
        circle(12.0, 12.5, 3.0)
        line(8.0, 5.2, 11.0, 7.0)
    elif name == "storage":
        rr(5.0, 3.5, 14.0, 17.0, 2.0)
        line(8.0, 17.5, 16.0, 17.5)
        line(9.0, 7.0, 15.0, 7.0)
    elif name == "info":
        circle(12.0, 12.0, 9.0)
        circle(12.0, 8.2, 1.0, fill=True)
        line(12.0, 11.2, 12.0, 16.8)
    elif name == "check":
        poly([(5.0, 12.3), (10.0, 17.2), (19.0, 7.0)])
    elif name == "warning":
        poly([(12.0, 3.0), (22.0, 20.0), (2.0, 20.0)], close=True)
        line(12.0, 9.0, 12.0, 14.2)
        circle(12.0, 17.0, 0.9, fill=True)
    elif name == "refresh":
        painter.drawArc(QRectF(4.0, 4.0, 16.0, 16.0), 40 * 16, 285 * 16)
        poly([(15.5, 4.8), (20.2, 6.2), (18.7, 10.7)])
    elif name == "chevron_down":
        poly([(5.0, 9.0), (12.0, 16.0), (19.0, 9.0)])
    elif name == "chevron_right":
        poly([(9.0, 5.0), (16.0, 12.0), (9.0, 19.0)])
    elif name == "minimize":
        line(6.0, 12.0, 18.0, 12.0)
    elif name == "maximize":
        rr(5.0, 5.0, 14.0, 14.0, 2.0)
    elif name == "restore":
        rr(4.0, 8.0, 12.0, 12.0, 2.0)
        poly([(8.0, 8.0), (8.0, 4.0), (20.0, 4.0), (20.0, 16.0), (16.0, 16.0)])
    elif name == "close":
        line(6.0, 6.0, 18.0, 18.0)
        line(18.0, 6.0, 6.0, 18.0)
    elif name == "plug":
        rr(7.0, 3.0, 10.0, 8.0, 2.0)
        line(10.0, 11.0, 10.0, 15.0)
        line(14.0, 11.0, 14.0, 15.0)
        line(8.0, 15.0, 16.0, 15.0)
        line(12.0, 15.0, 12.0, 21.0)
    elif name == "usb":
        rr(4.0, 8.0, 16.0, 8.0, 2.0)
        rr(9.0, 11.0, 6.0, 2.0, 1.0)
    elif name == "trash":
        line(5.0, 7.0, 19.0, 7.0)
        line(9.0, 7.0, 10.0, 4.5)
        line(15.0, 7.0, 14.0, 4.5)
        line(10.0, 4.5, 14.0, 4.5)
        rr(6.5, 8.0, 11.0, 11.5, 1.8)
        line(10.0, 10.5, 10.0, 16.5)
        line(14.0, 10.5, 14.0, 16.5)
    else:
        circle(12.0, 12.0, 8.0)
    painter.restore()


def draw_icon(painter: QPainter, name: str, rect: QRectF, color, width: float = 1.75) -> None:
    _scaled_icon(painter, name, rect, color, width)


def _bolt_path() -> QPainterPath:
    path = QPainterPath()
    path.moveTo(_BOLT_POINTS[0][0], _BOLT_POINTS[0][1])
    for x, y in _BOLT_POINTS[1:]:
        path.lineTo(x, y)
    path.closeSubpath()
    return path


def draw_logo_mark(painter: QPainter, rect: QRectF) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    radius = rect.width() * 0.27
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    gradient.setColorAt(0.0, QColor("#46BFFF"))
    gradient.setColorAt(0.55, QColor("#2F82FF"))
    gradient.setColorAt(1.0, QColor("#815BFF"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(gradient))
    painter.drawRoundedRect(rect, radius, radius)

    # subtle inner highlight
    highlight = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    highlight.setColorAt(0.0, QColor(255, 255, 255, 70))
    highlight.setColorAt(0.35, QColor(255, 255, 255, 0))
    painter.setBrush(QBrush(highlight))
    painter.drawRoundedRect(rect.adjusted(1.0, 1.0, -1.0, -1.0), radius - 1.0, radius - 1.0)

    inset = rect.adjusted(
        rect.width() * 0.24, rect.height() * 0.17, -rect.width() * 0.24, -rect.height() * 0.17
    )
    scale = min(inset.width() / 24.0, inset.height() / 24.0)
    painter.translate(inset.x(), inset.y())
    painter.scale(scale, scale)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#F7FCFF"))
    painter.drawPath(_bolt_path())
    painter.restore()


def make_app_icon(size: int = 256) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    margin = size * 0.06
    draw_logo_mark(painter, QRectF(margin, margin, size - 2 * margin, size - 2 * margin))
    painter.end()
    return QIcon(pixmap)


class IconWidget(QWidget):
    def __init__(
        self,
        name: str,
        size: int = 20,
        color: str = "#9AA7BC",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._name = name
        self._color = color
        self._size = size
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_icon(self, name: str, color: Optional[str] = None) -> None:
        self._name = name
        if color is not None:
            self._color = color
        self.update()

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        draw_icon(painter, self._name, QRectF(self.rect()), self._color, 1.8)


class LogoMark(QWidget):
    def __init__(self, size: int = 38, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        draw_logo_mark(painter, QRectF(self.rect()))


# ---------------------------------------------------------------------------
# buttons / switches
# ---------------------------------------------------------------------------


class IconButton(QAbstractButton):
    def __init__(
        self,
        icon_name: str,
        size: int = 34,
        color: str = "#B5C3D8",
        danger: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._size = size
        self._color = color
        self._danger = danger
        self._hover = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_icon(self, icon_name: str) -> None:
        self._icon_name = icon_name
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._hover:
            if self._danger:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(255, 93, 115, 42))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(255, 255, 255, 20))
            painter.drawRoundedRect(rect, 9, 9)
        color = "#FF8CA0" if (self._danger and self._hover) else self._color
        icon_rect = QRectF(rect).adjusted(
            self._size * 0.29, self._size * 0.29, -self._size * 0.29, -self._size * 0.29
        )
        draw_icon(painter, self._icon_name, icon_rect, color, 1.9)


class NavButton(QAbstractButton):
    def __init__(self, key: str, label: str, icon_name: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._key = key
        self._label = label
        self._icon_name = icon_name
        self._active = False
        self._hover = False
        self.setFixedHeight(46)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(label)

    @property
    def key(self) -> str:
        return self._key

    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        if self._active:
            gradient = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
            gradient.setColorAt(0.0, QColor(66, 183, 255, 46))
            gradient.setColorAt(1.0, QColor(46, 230, 255, 8))
            painter.setPen(QPen(QColor(88, 198, 255, 62), 1))
            painter.setBrush(QBrush(gradient))
            painter.drawRoundedRect(rect, 12, 12)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#47C6FF"))
            painter.drawRoundedRect(QRectF(rect.left(), rect.top() + 11, 3.0, rect.height() - 22), 1.5, 1.5)
        elif self._hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 14))
            painter.drawRoundedRect(rect, 12, 12)

        icon_color = "#E7F7FF" if self._active else "#93A2B8"
        icon_rect = QRectF(rect.left() + 16, rect.center().y() - 10, 20, 20)
        draw_icon(painter, self._icon_name, icon_rect, icon_color, 1.75)

        font = QFont(FONT_UI)
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.DemiBold if self._active else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor("#F1F8FF" if self._active else "#A9B7CB"))
        text_rect = QRectF(rect.left() + 50, rect.top(), rect.width() - 60, rect.height())
        painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._label)


class ToggleSwitch(QAbstractButton):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._offset = 0.0
        self._animation = QPropertyAnimation(self, b"offset", self)
        self._animation.setDuration(160)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _animate(self, checked: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._offset)
        self._animation.setEndValue(1.0 if checked else 0.0)
        self._animation.start()

    @pyqtProperty(float)
    def offset(self) -> float:
        return self._offset

    @offset.setter
    def offset(self, value: float) -> None:
        self._offset = value
        self.update()

    def set_checked_silent(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(bool(checked))
        self.blockSignals(False)
        self._animation.stop()
        self._offset = 1.0 if checked else 0.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = rect.height() / 2.0
        enabled = self.isEnabled()
        if self.isChecked():
            gradient = QLinearGradient(rect.topLeft(), rect.topRight())
            c1 = QColor("#3AA9F5") if enabled else QColor("#33566F")
            c2 = QColor("#28D7F3") if enabled else QColor("#3C6276")
            gradient.setColorAt(0.0, c1)
            gradient.setColorAt(1.0, c2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(gradient))
            painter.drawRoundedRect(rect, radius, radius)
        else:
            painter.setPen(QPen(QColor(255, 255, 255, 20), 1))
            painter.setBrush(QColor("#1A2331") if enabled else QColor("#151C27"))
            painter.drawRoundedRect(rect, radius, radius)
        knob_radius = radius - 3.2
        margin = 3.2
        x = rect.left() + margin + knob_radius + (rect.width() - 2 * margin - 2 * knob_radius) * self._offset
        y = rect.center().y()
        painter.setPen(Qt.PenStyle.NoPen)
        if self.isChecked():
            painter.setBrush(QColor(4, 17, 28, 55))
            painter.drawEllipse(QPointF(x, y + 0.8), knob_radius, knob_radius)
        painter.setBrush(QColor("#F4FAFF") if enabled else QColor("#8B96A8"))
        painter.drawEllipse(QPointF(x, y), knob_radius, knob_radius)


class ToggleRow(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        icon_name: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._subtitle = subtitle
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(12)
        if icon_name:
            icon = IconWidget(icon_name, 20, "#8FA0B7")
            layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(1)
        self._title_label = make_label(title, "body")
        text_layout.addWidget(self._title_label)
        if subtitle:
            self._subtitle_label = make_label(subtitle, "small")
            self._subtitle_label.setWordWrap(True)
            text_layout.addWidget(self._subtitle_label)
        layout.addLayout(text_layout, 1)
        self.switch = ToggleSwitch()
        self.switch.toggled.connect(self.toggled.emit)
        layout.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_value(self, value: Optional[bool], enabled: bool = True, tooltip: Optional[str] = None) -> None:
        self.switch.set_checked_silent(bool(value))
        self.switch.setEnabled(enabled)
        if tooltip:
            self.setToolTip(tooltip)
        else:
            self.setToolTip("")
        self.setEnabled(enabled)


class SliderRow(QWidget):
    valueChanged = pyqtSignal(int)

    def __init__(
        self,
        title: str,
        unit: str = "",
        description: str = "",
        compact: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._unit = unit
        self._title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(6)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        self._title_label = make_label(title, "body")
        header.addWidget(self._title_label)
        header.addStretch(1)
        self._value_label = make_label("", None)
        self._value_label.setObjectName("ValueLabel")
        header.addWidget(self._value_label)
        layout.addLayout(header)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setMinimumHeight(22)
        self.slider.valueChanged.connect(self._on_change)
        layout.addWidget(self.slider)
        if description and not compact:
            desc = make_label(description, "small")
            desc.setWordWrap(True)
            layout.addWidget(desc)
        elif description:
            self.setToolTip(description)
            self._title_label.setToolTip(description)
            self.slider.setToolTip(description)

    def _on_change(self, value: int) -> None:
        self._value_label.setText(f"{value} {self._unit}".strip())
        self.valueChanged.emit(int(value))

    def set_range(self, low: int, high: int, step: int = 1) -> None:
        self.slider.blockSignals(True)
        self.slider.setRange(int(low), int(high))
        self.slider.setSingleStep(max(1, int(step)))
        self.slider.setPageStep(max(1, int(step) * 5))
        self.slider.blockSignals(False)

    def set_value(self, value: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(int(value))
        self.slider.blockSignals(False)
        self._value_label.setText(f"{int(value)} {self._unit}".strip())

    def set_enabled(self, enabled: bool) -> None:
        self.slider.setEnabled(enabled)
        self.setToolTip("" if enabled else "当前条件下不可用")


class SegmentBar(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, options: Sequence[Tuple[str, str]], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("SegmentBar")
        self._buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        for key, label in options:
            button = QPushButton(label)
            button.setObjectName("SegmentButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self._group.addButton(button)
            self._buttons[key] = button
            button.clicked.connect(lambda checked=False, k=key: self._emit(k))
            layout.addWidget(button, 1)

    def _emit(self, key: str) -> None:
        self.changed.emit(key)

    def set_value(self, key: str) -> None:
        button = self._buttons.get(key)
        if button and not button.isChecked():
            button.setChecked(True)

    def set_enabled(self, enabled: bool) -> None:
        self.setEnabled(enabled)
        for button in self._buttons.values():
            button.setEnabled(enabled)


class ModeCard(QAbstractButton):
    """A large selectable profile card used on the Performance page."""

    def __init__(
        self,
        mode: str,
        title: str,
        description: str,
        icon_name: str,
        accent: tuple[str, str],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode
        self._title = title
        self._description = description
        self._icon_name = icon_name
        self._accent = accent
        self._active = False
        self._hover = False
        self._locked = False
        self._meta = ""
        self.setMinimumSize(180, 148)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(152)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self.update()

    def set_locked(self, locked: bool) -> None:
        if self._locked != locked:
            self._locked = locked
            self.update()

    def set_meta(self, text: str) -> None:
        self._meta = text
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        accent = QColor(self._accent[0])
        if self._active:
            gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
            gradient.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 54))
            gradient.setColorAt(0.55, QColor(24, 32, 44, 245))
            gradient.setColorAt(1.0, QColor(12, 16, 23, 245))
            painter.setBrush(QBrush(gradient))
            painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 160), 1.2))
        else:
            gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
            gradient.setColorAt(0.0, QColor(34, 43, 58, 235) if self._hover else QColor(27, 34, 46, 230))
            gradient.setColorAt(1.0, QColor(14, 18, 25, 235))
            painter.setBrush(QBrush(gradient))
            painter.setPen(QPen(QColor(255, 255, 255, 28 if self._hover else 16), 1))
        painter.drawRoundedRect(rect, 16, 16)

        if self._active:
            glow = QRadialGradient(QPointF(rect.left() + 36, rect.top() + 30), 100)
            glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 64))
            glow.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(glow))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 15, 15)

        tile = QRectF(rect.left() + 16, rect.top() + 16, 36, 36)
        painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 100), 1))
        painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 40 if not self._active else 62))
        painter.drawRoundedRect(tile, 10, 10)
        draw_icon(
            painter,
            self._icon_name,
            tile.adjusted(8, 8, -8, -8),
            accent.lighter(130) if self._active else accent,
            1.9,
        )

        font = QFont(FONT_UI)
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor("#F5FAFF"))
        painter.drawText(
            QRectF(
                tile.right() + 10,
                tile.top() - 2,
                rect.right() - tile.right() - 24,
                24,
            ),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            self._title,
        )

        if self._active:
            dot_center = QPointF(rect.right() - 18, rect.top() + 18)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 70))
            painter.drawEllipse(dot_center, 7, 7)
            painter.setBrush(accent)
            painter.drawEllipse(dot_center, 3.2, 3.2)

        desc_font = QFont(FONT_UI)
        desc_font.setPixelSize(12)
        painter.setFont(desc_font)
        painter.setPen(QColor("#A8B6C9"))
        desc_rect = QRectF(rect.left() + 16, tile.bottom() + 12, rect.width() - 32, 40)
        painter.drawText(
            desc_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
            self._description,
        )

        if self._meta:
            meta_font = QFont(FONT_NUM)
            meta_font.setPixelSize(11)
            meta_font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(meta_font)
            painter.setPen(QColor(accent.red(), accent.green(), accent.blue(), 230))
            painter.drawText(
                QRectF(rect.left() + 16, rect.bottom() - 26, rect.width() - 32, 16),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                self._meta,
            )
        if self._locked:
            lock_font = QFont(FONT_UI)
            lock_font.setPixelSize(10)
            painter.setFont(lock_font)
            painter.setPen(QColor("#E5A857"))
            painter.drawText(
                QRectF(rect.left() + 16, rect.bottom() - 25, rect.width() - 32, 16),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                "需接电源",
            )


class MetricTile(QFrame):
    def __init__(
        self,
        title: str,
        icon_name: Optional[str] = None,
        accent: str = "#42B7FF",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MetricTile")
        self._accent = accent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(4)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(7)
        if icon_name:
            top.addWidget(IconWidget(icon_name, 17, accent), 0, Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(make_label(title, "small"))
        top.addStretch(1)
        layout.addLayout(top)
        self.value_label = QLabel("—")
        self.value_label.setProperty("role", "valueSmall")
        layout.addWidget(self.value_label)
        self.sub_label = make_label("", "small")
        layout.addWidget(self.sub_label)

    def set_value(self, value: str, sub: str = "") -> None:
        self.value_label.setText(value)
        self.sub_label.setText(sub)


class StatusChip(QWidget):
    def __init__(self, text: str = "", color: str = "#42B7FF", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._text = text
        self._color = color
        self._dot = True
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_status(self, text: str, color: Optional[str] = None, dot: bool = True) -> None:
        self._text = text
        if color:
            self._color = color
        self._dot = dot
        self.updateGeometry()
        self.adjustSize()
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        metrics = QFontMetrics(QFont(FONT_UI, 9))
        width = metrics.horizontalAdvance(self._text) + 30 + (12 if self._dot else 0)
        return QSize(width, 26)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 1, -0.5, -1)
        color = QColor(self._color)
        painter.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 85), 1))
        painter.setBrush(QColor(color.red(), color.green(), color.blue(), 30))
        painter.drawRoundedRect(rect, 12, 12)
        x = rect.left() + 11
        if self._dot:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawEllipse(QPointF(x + 1, rect.center().y()), 2.8, 2.8)
            x += 11
        font = QFont(FONT_UI)
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(QColor(color.red(), color.green(), color.blue(), 245).lighter(120))
        painter.drawText(
            QRectF(x, rect.top(), rect.right() - x - 10, rect.height()),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            self._text,
        )


class ResizeGrip(QSizeGrip):
    """Visible bottom-right resize grip for the frameless window."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip("拖动调整窗口大小")

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(208, 222, 242, 150), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        width = self.width()
        height = self.height()
        for offset in (5, 9, 13, 17):
            painter.drawLine(
                QPointF(width - offset, height - 2),
                QPointF(width - 2, height - offset),
            )
        painter.end()


class ConfirmDialog(QDialog):
    def __init__(
        self,
        parent: Optional[QWidget],
        title: str,
        message: str,
        confirm_text: str = "确定",
        cancel_text: str = "取消",
        danger: bool = False,
        icon_name: str = "warning",
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self._drag_pos: Optional[QPointF] = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.card = QFrame()
        self.card.setObjectName("DialogCard")
        outer.addWidget(self.card)
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        icon = IconWidget(icon_name, 22, "#FFB454" if not danger else "#FF6D82")
        header.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        title_label = make_label(title, "h2")
        header.addWidget(title_label, 1)
        layout.addLayout(header)
        body = make_label(message, "body")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(body)
        row = QHBoxLayout()
        row.setContentsMargins(0, 6, 0, 0)
        row.setSpacing(10)
        row.addStretch(1)
        cancel = QPushButton(cancel_text)
        cancel.setObjectName("GhostButton")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        confirm = QPushButton(confirm_text)
        confirm.setObjectName("DangerButton" if danger else "PrimaryButton")
        confirm.setCursor(Qt.CursorShape.PointingHandCursor)
        confirm.clicked.connect(self.accept)
        row.addWidget(confirm)
        layout.addLayout(row)
        self.setFixedWidth(460)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.parentWidget():
            parent_rect = self.parentWidget().window().frameGeometry()
            x = parent_rect.left() + (parent_rect.width() - self.width()) // 2
            y = parent_rect.top() + (parent_rect.height() - self.height()) // 2
            self.move(max(0, x), max(0, y))

    @classmethod
    def ask(
        cls,
        parent: Optional[QWidget],
        title: str,
        message: str,
        confirm_text: str = "确定",
        cancel_text: str = "取消",
        danger: bool = False,
        icon_name: str = "warning",
    ) -> bool:
        dialog = cls(parent, title, message, confirm_text, cancel_text, danger, icon_name)
        return dialog.exec() == QDialog.DialogCode.Accepted


class TextPromptDialog(QDialog):
    """Small frameless prompt used for naming user presets."""

    def __init__(
        self,
        parent: Optional[QWidget],
        title: str,
        message: str,
        default: str = "",
        placeholder: str = "",
        confirm_text: str = "保存",
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        card = QFrame()
        card.setObjectName("DialogCard")
        outer.addWidget(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        title_label = make_label(title, "h2")
        layout.addWidget(title_label)
        if message:
            body = make_label(message, "body")
            body.setWordWrap(True)
            layout.addWidget(body)
        self.line_edit = QLineEdit()
        self.line_edit.setText(default)
        self.line_edit.setPlaceholderText(placeholder)
        self.line_edit.setMaxLength(24)
        self.line_edit.setMinimumHeight(36)
        layout.addWidget(self.line_edit)
        row = QHBoxLayout()
        row.setContentsMargins(0, 4, 0, 0)
        row.setSpacing(10)
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("GhostButton")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        self.confirm_button = QPushButton(confirm_text)
        self.confirm_button.setObjectName("PrimaryButton")
        self.confirm_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.confirm_button.clicked.connect(self.accept)
        row.addWidget(self.confirm_button)
        layout.addLayout(row)
        self.setFixedWidth(440)
        self.line_edit.textChanged.connect(self._update_button)
        self.line_edit.returnPressed.connect(self._accept_if_valid)
        self._update_button(self.line_edit.text())
        self.line_edit.setFocus()
        self.line_edit.selectAll()

    def _update_button(self, text: str) -> None:
        self.confirm_button.setEnabled(bool(text.strip()))

    def _accept_if_valid(self) -> None:
        if self.line_edit.text().strip():
            self.accept()

    def value(self) -> str:
        return self.line_edit.text().strip()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.parentWidget():
            parent_rect = self.parentWidget().window().frameGeometry()
            x = parent_rect.left() + (parent_rect.width() - self.width()) // 2
            y = parent_rect.top() + (parent_rect.height() - self.height()) // 2
            self.move(max(0, x), max(0, y))

    @classmethod
    def ask(
        cls,
        parent: Optional[QWidget],
        title: str,
        message: str = "",
        default: str = "",
        placeholder: str = "",
        confirm_text: str = "保存",
    ) -> Optional[str]:
        dialog = cls(parent, title, message, default, placeholder, confirm_text)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.value()
        return None
