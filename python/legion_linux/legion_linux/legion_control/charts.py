# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=invalid-name,too-many-branches,too-many-statements,unused-argument

"""Custom-painted charts and gauges for the modern Legion Control UI."""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import QSizePolicy, QWidget

from .theme import FONT_NUM, FONT_UI


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _first_or(points: List[QPointF]) -> QPointF:
    return points[0]


def smooth_path(points: Sequence[QPointF]) -> QPainterPath:
    path = QPainterPath()
    if not points:
        return path
    path.moveTo(points[0])
    if len(points) == 1:
        return path
    if len(points) == 2:
        path.lineTo(points[1])
        return path
    for i in range(len(points) - 1):
        p0 = points[i - 1] if i > 0 else points[i]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[i + 2] if i + 2 < len(points) else p2
        c1 = QPointF(
            p1.x() + (p2.x() - p0.x()) / 6.0,
            p1.y() + (p2.y() - p0.y()) / 6.0,
        )
        c2 = QPointF(
            p2.x() - (p3.x() - p1.x()) / 6.0,
            p2.y() - (p3.y() - p1.y()) / 6.0,
        )
        path.cubicTo(c1, c2, p2)
    return path


# ---------------------------------------------------------------------------
# RingGauge
# ---------------------------------------------------------------------------


class RingGauge(QWidget):
    """A 270-degree ring gauge with a soft neon arc and optional caption."""

    def __init__(
        self,
        label: str = "",
        accent: Tuple[str, str] = ("#41B6FF", "#2EE6FF"),
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._label = label
        self._accent = accent
        self._value: Optional[float] = 0.0
        self._caption = ""
        self._compact = False
        self.setMinimumSize(150, 150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_value(self, value: Optional[float], caption: str = "") -> None:
        self._value = value
        self._caption = caption
        self.update()

    def set_label(self, label: str) -> None:
        self._label = label
        self.update()

    def set_accent(self, accent: Tuple[str, str]) -> None:
        self._accent = accent
        self.update()

    def set_compact(self, compact: bool) -> None:
        self._compact = compact
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(240, 240)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        side = min(self.width(), self.height()) - 8
        if side <= 10:
            return
        rect = QRectF(
            (self.width() - side) / 2.0, (self.height() - side) / 2.0, side, side
        )
        thickness = max(7.0, side * 0.045)
        arc_rect = rect.adjusted(
            thickness / 2 + side * 0.055,
            thickness / 2 + side * 0.055,
            -thickness / 2 - side * 0.055,
            -thickness / 2 - side * 0.055,
        )
        start = 225.0
        span = -270.0
        accent = self._accent
        c1 = QColor(accent[0])
        c2 = QColor(accent[1])
        center = arc_rect.center()
        radius = arc_rect.width() / 2.0

        # Soft halo inside the ring.
        halo = QRadialGradient(center, radius * 1.15)
        halo.setColorAt(0.0, QColor(c1.red(), c1.green(), c1.blue(), 22))
        halo.setColorAt(0.55, QColor(c1.red(), c1.green(), c1.blue(), 5))
        halo.setColorAt(1.0, QColor(c1.red(), c1.green(), c1.blue(), 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(center, radius * 1.15, radius * 1.15)

        # Track.
        track_pen = QPen(
            QColor(255, 255, 255, 24),
            thickness,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
        painter.setPen(track_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(arc_rect, int(start * 16), int(span * 16))

        # Dotted inner decoration.
        dot_radius = radius - thickness * 0.5 - side * 0.095
        painter.setPen(Qt.PenStyle.NoPen)
        dot_color = QColor(c1.red(), c1.green(), c1.blue(), 115 if self._value is not None else 60)
        dot_size = max(1.0, side * 0.0062)
        for index in range(52):
            angle = start + span * index / 51.0
            rad = math.radians(angle)
            painter.setBrush(dot_color)
            painter.drawEllipse(
                QPointF(
                    center.x() + dot_radius * math.cos(rad),
                    center.y() - dot_radius * math.sin(rad),
                ),
                dot_size,
                dot_size,
            )

        # Value arc.
        value = self._value
        if value is not None:
            fraction = _clamp(value, 0.0, 100.0) / 100.0
            if fraction > 0.0005:
                value_rect = arc_rect
                gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
                gradient.setColorAt(0.0, c1)
                gradient.setColorAt(1.0, c2)
                # glow
                glow_pen = QPen(
                    QColor(c1.red(), c1.green(), c1.blue(), 42),
                    thickness + 9,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
                painter.setPen(glow_pen)
                painter.drawArc(value_rect, int(start * 16), int(span * fraction * 16))
                # main arc
                arc_pen = QPen(
                    QBrush(gradient),
                    thickness,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
                painter.setPen(arc_pen)
                painter.drawArc(value_rect, int(start * 16), int(span * fraction * 16))

        # Center text.
        center_rect = QRectF(
            center.x() - side * 0.33,
            center.y() - side * 0.27,
            side * 0.66,
            side * 0.54,
        )
        value_font = QFont(FONT_NUM)
        value_font.setPixelSize(max(22, int(side * 0.18)))
        value_font.setWeight(QFont.Weight.Bold)
        painter.setFont(value_font)
        painter.setPen(QColor("#F4FAFF"))
        value_text = "—" if value is None else f"{int(round(_clamp(value, 0.0, 100.0)))}%"
        painter.drawText(
            QRectF(center_rect.left(), center_rect.top(), center_rect.width(), center_rect.height() * 0.58),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom),
            value_text,
        )

        label_font = QFont(FONT_UI)
        label_font.setPixelSize(max(10, int(side * 0.048)))
        label_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(label_font)
        painter.setPen(QColor(c1.red(), c1.green(), c1.blue(), 235))
        painter.drawText(
            QRectF(
                center_rect.left(),
                center_rect.top() + center_rect.height() * 0.57,
                center_rect.width(),
                center_rect.height() * 0.17,
            ),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop),
            self._label,
        )

        if self._caption:
            caption_font = QFont(FONT_UI)
            caption_font.setPixelSize(max(10, int(side * 0.042)))
            painter.setFont(caption_font)
            painter.setPen(QColor("#9BAAC0"))
            painter.drawText(
                QRectF(
                    center_rect.left(),
                    center_rect.top() + center_rect.height() * 0.78,
                    center_rect.width(),
                    center_rect.height() * 0.18,
                ),
                int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop),
                self._caption,
            )


# ---------------------------------------------------------------------------
# Meter bar
# ---------------------------------------------------------------------------


class MeterBar(QWidget):
    def __init__(
        self,
        accent: Tuple[str, str] = ("#41B6FF", "#2EE6FF"),
        height: int = 8,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._accent = accent
        self._value = 0.0
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, value: Optional[float]) -> None:
        self._value = 0.0 if value is None else _clamp(value, 0.0, 100.0)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect())
        radius = rect.height() / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 22))
        painter.drawRoundedRect(rect, radius, radius)
        width = rect.width() * self._value / 100.0
        if width > 0.5:
            gradient = QLinearGradient(rect.topLeft(), rect.topRight())
            gradient.setColorAt(0.0, QColor(self._accent[0]))
            gradient.setColorAt(1.0, QColor(self._accent[1]))
            painter.setBrush(QBrush(gradient))
            painter.drawRoundedRect(
                QRectF(
                    rect.left(),
                    rect.top(),
                    max(width, radius * 2),
                    rect.height(),
                ),
                radius,
                radius,
            )


# ---------------------------------------------------------------------------
# Time-series chart
# ---------------------------------------------------------------------------


class TimeSeriesChart(QWidget):
    def __init__(
        self,
        series: Sequence[Dict[str, str]],
        unit: str = "",
        window: int = 60,
        compact: bool = False,
        y_min_zero: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._series = list(series)
        self._unit = unit
        self._window = window
        self._compact = compact
        self._y_min_zero = y_min_zero
        self._data: Dict[str, List[Optional[float]]] = {
            item["key"]: [] for item in self._series
        }
        self.setMinimumHeight(120 if not compact else 80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_data(self, data: Dict[str, Iterable[Optional[float]]]) -> None:
        for item in self._series:
            key = item["key"]
            values = list(data.get(key, []))
            if len(values) > self._window:
                values = values[-self._window:]
            self._data[key] = values
        self.update()

    def _plot_rect(self) -> QRectF:
        if self._compact:
            return QRectF(self.rect()).adjusted(10, 10, -10, -10)
        return QRectF(self.rect()).adjusted(42, 12, -12, -24)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        plot = self._plot_rect()
        if plot.width() <= 4 or plot.height() <= 4:
            return

        # Collect finite values.
        values: List[float] = []
        for item in self._series:
            for value in self._data.get(item["key"], []):
                if value is not None and math.isfinite(value):
                    values.append(float(value))
        if not values:
            painter.setPen(QColor("#7D8AA0"))
            font = QFont(FONT_UI)
            font.setPixelSize(12)
            painter.setFont(font)
            painter.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "等待数据…")
            return

        low = min(values)
        high = max(values)
        if self._y_min_zero:
            low = 0.0
        if high - low < 1e-6:
            high = low + 1.0
        span = high - low
        low -= span * 0.12
        high += span * 0.12
        if self._y_min_zero:
            low = 0.0
        if high <= low:
            high = low + 1.0

        def y_of(value: float) -> float:
            return plot.bottom() - (value - low) / (high - low) * plot.height()

        def x_of(index: int, count: int) -> float:
            if self._window <= 1:
                return plot.right()
            # Align the newest sample to the right edge of the plot.
            # index is within the current data list (newest at end): compute
            # position from the right, leaving empty history on the left.
            offset = self._window - count + index
            return plot.left() + plot.width() * offset / (self._window - 1)

        # Grid.
        grid_pen = QPen(QColor(255, 255, 255, 18), 1)
        painter.setPen(grid_pen)
        for idx in range(4):
            y = plot.top() + plot.height() * idx / 3.0
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        for idx in range(1, 4):
            x = plot.left() + plot.width() * idx / 4.0
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))

        # Y labels.
        if not self._compact:
            label_font = QFont(FONT_NUM)
            label_font.setPixelSize(10)
            painter.setFont(label_font)
            painter.setPen(QColor("#738197"))
            for idx in range(4):
                value = low + (high - low) * (3 - idx) / 3.0
                y = plot.top() + plot.height() * idx / 3.0
                text = f"{value:.0f}" if abs(high - low) >= 10 else f"{value:.1f}"
                painter.drawText(
                    QRectF(0, y - 7, plot.left() - 8, 14),
                    int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                    text,
                )
            if self._unit:
                unit_font = QFont(FONT_UI)
                unit_font.setPixelSize(10)
                painter.setFont(unit_font)
                painter.setPen(QColor("#738197"))
                painter.drawText(
                    QRectF(plot.left(), 0, plot.width(), 12),
                    int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                    self._unit,
                )
            painter.setFont(QFont(FONT_UI, 9))
            painter.setPen(QColor("#6E7C92"))
            painter.drawText(
                QRectF(plot.left(), plot.bottom() + 5, plot.width() / 2, 16),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                "60 秒前",
            )
            painter.drawText(
                QRectF(plot.left() + plot.width() / 2, plot.bottom() + 5, plot.width() / 2, 16),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                "现在",
            )

        # Lines.
        for series_index, item in enumerate(self._series):
            key = item["key"]
            raw = self._data.get(key, [])
            color = QColor(item["color"])
            count = len(raw)
            if count == 0:
                continue
            segments: List[List[QPointF]] = []
            current: List[QPointF] = []
            for idx, value in enumerate(raw):
                if value is None or not math.isfinite(value):
                    if current:
                        segments.append(current)
                        current = []
                    continue
                current.append(QPointF(x_of(idx, count), y_of(float(value))))
            if current:
                segments.append(current)

            # Area fill for the first series only.
            if series_index == 0:
                for points in segments:
                    if len(points) < 2:
                        continue
                    area = smooth_path(points)
                    area.lineTo(points[-1].x(), plot.bottom())
                    area.lineTo(points[0].x(), plot.bottom())
                    area.closeSubpath()
                    gradient = QLinearGradient(0, plot.top(), 0, plot.bottom())
                    gradient.setColorAt(0.0, QColor(color.red(), color.green(), color.blue(), 55))
                    gradient.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 2))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(gradient))
                    painter.drawPath(area)

            pen = QPen(color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for points in segments:
                if len(points) == 1:
                    painter.drawEllipse(points[0], 1.7, 1.7)
                else:
                    painter.drawPath(smooth_path(points))

            # Latest point highlight.
            for points in segments:
                if len(points) >= 1:
                    last = points[-1]
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(color.red(), color.green(), color.blue(), 70))
                    painter.drawEllipse(last, 5.2, 5.2)
                    painter.setBrush(color)
                    painter.drawEllipse(last, 2.2, 2.2)


# ---------------------------------------------------------------------------
# Fan curve editor
# ---------------------------------------------------------------------------

FAN_MIN_LEVELS = [1, 1, 1, 1, 1, 1, 1, 1, 3, 5]


class FanCurveEditor(QWidget):
    levelsChanged = pyqtSignal(list)

    def __init__(
        self,
        levels: Optional[Sequence[int]] = None,
        ladders: Optional[Tuple[Optional[List[int]], Optional[List[int]]]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._levels: List[int] = list(levels) if levels else [1, 2, 3, 4, 5, 6, 7, 8, 8, 8]
        if len(self._levels) != 10:
            self._levels = [1, 2, 3, 4, 5, 6, 7, 8, 8, 8]
        self._ladders = ladders or (None, None)
        self._editable = True
        self._hover_index: Optional[int] = None
        self._drag_index: Optional[int] = None
        self._accent = ("#41B6FF", "#2EE6FF")
        self.setMinimumSize(520, 280)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def levels(self) -> List[int]:
        return list(self._levels)

    def set_levels(self, levels: Sequence[int], emit: bool = False) -> None:
        if len(levels) != 10:
            return
        self._levels = [max(1, min(10, int(v))) for v in levels]
        self.update()
        if emit:
            self.levelsChanged.emit(self.levels())

    def set_editable(self, editable: bool) -> None:
        self._editable = editable
        self.setCursor(Qt.CursorShape.PointingHandCursor if editable else Qt.CursorShape.ArrowCursor)
        if not editable:
            self._hover_index = None
            self._drag_index = None
        self.update()

    def _plot_rect(self) -> QRectF:
        rect = QRectF(self.rect())
        return rect.adjusted(44, 22, -20, -36)

    def _x_of(self, index: int, plot: QRectF) -> float:
        return plot.left() + plot.width() * index / 9.0

    def _y_of(self, level: float, plot: QRectF) -> float:
        return plot.bottom() - (level - 1.0) / 9.0 * plot.height()

    def _level_at(self, y: float, plot: QRectF) -> int:
        raw = 1.0 + (plot.bottom() - y) / plot.height() * 9.0
        level = int(round(raw))
        return max(1, min(10, level))

    def _nearest_index(self, pos: QPointF, plot: QRectF) -> Optional[int]:
        if not plot.contains(pos):
            return None
        nearest = 0
        best = 1e9
        for index in range(10):
            distance = abs(pos.x() - self._x_of(index, plot))
            if distance < best:
                best = distance
                nearest = index
        if best > 22:
            return None
        return nearest

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self._editable or event.button() != Qt.MouseButton.LeftButton:
            return
        plot = self._plot_rect()
        pos = event.position()
        index = self._nearest_index(pos, plot)
        if index is None:
            return
        self._drag_index = index
        self._update_level(index, pos.y(), plot)
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._editable:
            return
        plot = self._plot_rect()
        pos = event.position()
        if self._drag_index is not None:
            self._update_level(self._drag_index, pos.y(), plot)
            self.setCursor(Qt.CursorShape.SizeVerCursor)
            event.accept()
            return
        index = self._nearest_index(pos, plot)
        if index != self._hover_index:
            self._hover_index = index
            self.update()
        self.setCursor(Qt.CursorShape.SizeVerCursor if index is not None else Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._drag_index is not None:
            self._drag_index = None
            self.update()
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._editable else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hover_index is not None:
            self._hover_index = None
            self.update()

    def _update_level(self, index: int, y: float, plot: QRectF) -> None:
        level = self._level_at(y, plot)
        minimum = FAN_MIN_LEVELS[index] if index < len(FAN_MIN_LEVELS) else 1
        level = max(minimum, level)
        if level != self._levels[index]:
            self._levels[index] = level
            self.levelsChanged.emit(self.levels())
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setPen(QPen(QColor(255, 255, 255, 18), 1))
        painter.setBrush(QColor(8, 13, 20, 160))
        painter.drawRoundedRect(rect, 14, 14)

        plot = self._plot_rect()
        # Grid lines.
        grid_pen = QPen(QColor(255, 255, 255, 15), 1)
        painter.setPen(grid_pen)
        for level in range(1, 11, 2):
            y = self._y_of(level, plot)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        for index in range(10):
            x = self._x_of(index, plot)
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))

        # Axis labels.
        axis_font = QFont(FONT_NUM)
        axis_font.setPixelSize(10)
        painter.setFont(axis_font)
        painter.setPen(QColor("#738197"))
        for level in (2, 4, 6, 8, 10):
            y = self._y_of(level, plot)
            painter.drawText(
                QRectF(8, y - 7, plot.left() - 16, 14),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                f"L{level}",
            )
        x_font = QFont(FONT_NUM)
        x_font.setPixelSize(10)
        painter.setFont(x_font)
        for index in range(10):
            x = self._x_of(index, plot)
            painter.drawText(
                QRectF(x - 10, plot.bottom() + 6, 20, 16),
                int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop),
                str(index + 1),
            )
        hint_font = QFont(FONT_UI)
        hint_font.setPixelSize(10)
        painter.setFont(hint_font)
        painter.setPen(QColor("#64728A"))
        painter.drawText(
            QRectF(plot.left(), 2, plot.width(), 14),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            "固件温度节点 1 → 10",
        )
        painter.drawText(
            QRectF(plot.left(), 2, plot.width(), 14),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            "等级 1–10",
        )

        # Curve points.
        points = [
            QPointF(self._x_of(index, plot), self._y_of(level, plot))
            for index, level in enumerate(self._levels)
        ]
        curve = smooth_path(points)

        # Area under curve.
        area = QPainterPath(curve)
        area.lineTo(points[-1].x(), plot.bottom())
        area.lineTo(points[0].x(), plot.bottom())
        area.closeSubpath()
        c1 = QColor(self._accent[0])
        c2 = QColor(self._accent[1])
        gradient = QLinearGradient(0, plot.top(), 0, plot.bottom())
        gradient.setColorAt(0.0, QColor(c1.red(), c1.green(), c1.blue(), 88))
        gradient.setColorAt(0.6, QColor(c1.red(), c1.green(), c1.blue(), 22))
        gradient.setColorAt(1.0, QColor(c1.red(), c1.green(), c1.blue(), 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawPath(area)

        # Curve line with glow.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(QColor(c1.red(), c1.green(), c1.blue(), 45), 8.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        painter.drawPath(curve)
        gradient_pen = QLinearGradient(plot.topLeft(), plot.bottomRight())
        gradient_pen.setColorAt(0.0, c1)
        gradient_pen.setColorAt(1.0, c2)
        painter.setPen(
            QPen(QBrush(gradient_pen), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        )
        painter.drawPath(curve)

        # Handles.
        active_index = self._drag_index if self._drag_index is not None else self._hover_index
        for index, point in enumerate(points):
            selected = index == active_index
            radius = 6.2 if selected else 4.6
            if selected:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(c1.red(), c1.green(), c1.blue(), 50))
                painter.drawEllipse(point, radius + 5, radius + 5)
            painter.setPen(QPen(c1, 2.2))
            painter.setBrush(QColor("#F4FAFF") if selected else QColor("#101822"))
            painter.drawEllipse(point, radius, radius)

        # Tooltip while hovering or dragging a handle.
        if active_index is not None:
            point = points[active_index]
            level = self._levels[active_index]
            ladders = self._ladders
            text = f"点 {active_index + 1} · 等级 {level}"
            rpm1 = ladders[0][level - 1] if ladders[0] and 0 < level <= len(ladders[0]) else None
            if rpm1:
                text += f" · {rpm1} RPM"
            tip_font = QFont(FONT_UI)
            tip_font.setPixelSize(11)
            metrics = QFontMetrics(tip_font)
            tip_rect = QRectF(0, 0, metrics.horizontalAdvance(text) + 20, 24)
            tip_x = point.x() - tip_rect.width() / 2
            tip_x = max(6, min(self.width() - tip_rect.width() - 6, tip_x))
            tip_y = point.y() - 40
            if tip_y < 4:
                tip_y = point.y() + 18
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
            painter.setBrush(QColor(17, 25, 36, 248))
            painter.drawRoundedRect(QRectF(tip_x, tip_y, tip_rect.width(), 24), 8, 8)
            painter.setFont(tip_font)
            painter.setPen(QColor("#E3EEFC"))
            painter.drawText(
                QRectF(tip_x, tip_y, tip_rect.width(), 24),
                int(Qt.AlignmentFlag.AlignCenter),
                text,
            )

        if not self._editable:
            painter.setFont(QFont(FONT_UI, 9))
            painter.setPen(QColor("#8B98AD"))
            painter.drawText(plot, int(Qt.AlignmentFlag.AlignCenter), "当前不可编辑")
