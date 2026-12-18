# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=invalid-name,too-many-statements,attribute-defined-outside-init,broad-exception-caught

"""Dashboard: live gauges, mode selector and quick controls."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..backend import MODE_LABELS
from ..charts import MeterBar, RingGauge, TimeSeriesChart
from ..widgets import (
    IconWidget,
    SegmentBar,
    SliderRow,
    StatusChip,
    make_label,
)
from .base import BasePage, legend_chip

CHARGE_LABELS = {
    "standard": "常规",
    "rapid": "快充",
    "conservation": "养护",
}
CHARGE_DESCRIPTIONS = {
    "standard": "常规充电：充满为止",
    "rapid": "快充：提升充电速度约 30%",
    "conservation": "电池养护：充电上限约 60%，延长电池寿命",
}
BATTERY_STATUS = {
    "Charging": "充电中",
    "Discharging": "放电中",
    "Full": "已充满",
    "Not charging": "未充电",
    "Unknown": "未知",
}


class DashboardPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self._mode_bar: Optional[SegmentBar] = None
        self._last_profile: Optional[str] = None
        self._build()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)

    # -- construction ------------------------------------------------------
    def _build(self) -> None:
        hero, hero_layout = self.card(margins=(24, 18, 24, 18), spacing=8)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(1)
        title_col.addWidget(make_label("实时状态", "h2"))
        title_col.addWidget(make_label("Y9000P IAX10 的性能、温度与风扇概览", "small"))
        head.addLayout(title_col)
        head.addStretch(1)
        head.addWidget(StatusChip("定时刷新", color="#7E8DA5"))
        hero_layout.addLayout(head)

        gauges = QHBoxLayout()
        gauges.setContentsMargins(0, 2, 0, 0)
        gauges.setSpacing(4)
        self.cpu_gauge = RingGauge("CPU", ("#3CB6FF", "#2DE7FF"))
        self.cpu_gauge.setMinimumHeight(280)
        self.cpu_gauge.setMaximumSize(420, 300)
        self.mem_gauge = RingGauge("DRAM", ("#2ED3B7", "#3AC8FF"))
        self.mem_gauge.setMinimumHeight(190)
        self.mem_gauge.setMaximumSize(190, 190)
        self.gpu_gauge = RingGauge("GPU", ("#8A7CFF", "#42D1FF"))
        self.gpu_gauge.setMinimumHeight(280)
        self.gpu_gauge.setMaximumSize(420, 300)
        gauges.addWidget(self.cpu_gauge, 1)
        gauges.addWidget(self.mem_gauge, 0, Qt.AlignmentFlag.AlignCenter)
        gauges.addWidget(self.gpu_gauge, 1)
        hero_layout.addLayout(gauges)

        fans_row = QHBoxLayout()
        fans_row.setContentsMargins(8, 0, 8, 2)
        fans_row.setSpacing(8)
        self.fan1_value = self._mini_stat(fans_row, "CPU 风扇", "fan", "#42B7FF")
        self.fan2_value = self._mini_stat(fans_row, "GPU 风扇", "fan", "#42B7FF")
        self.fan3_value = self._mini_stat(fans_row, "辅助风扇", "fan", "#42B7FF")
        self.cpu_freq_value = self._mini_stat(fans_row, "CPU 频率", "performance", "#8E9BB2")
        self.gpu_freq_value = self._mini_stat(fans_row, "GPU 频率", "gpu", "#8E9BB2")
        hero_layout.addLayout(fans_row)

        mode_head = QHBoxLayout()
        mode_head.setContentsMargins(2, 2, 2, 0)
        mode_head.setSpacing(8)
        mode_head.addWidget(make_label("性能模式", "small"))
        mode_head.addStretch(1)
        mode_head.addWidget(make_label("Fn+Q 可随时切换", "tiny"))
        hero_layout.addLayout(mode_head)

        choices = self.backend.get_mode_choices() or [
            "low-power",
            "balanced",
            "performance",
            "max-power",
            "custom",
        ]
        self._mode_bar = SegmentBar([(key, MODE_LABELS.get(key, key)) for key in choices])
        self._mode_bar.changed.connect(self._on_mode_changed)
        hero_layout.addWidget(self._mode_bar)

        self.root.addWidget(hero)

        lower = QHBoxLayout()
        lower.setContentsMargins(0, 0, 0, 0)
        lower.setSpacing(16)

        chart_card, chart_layout = self.card(margins=(20, 16, 20, 12), spacing=6)
        chart_card.setMinimumHeight(238)
        chart_header = self.card_header("温度趋势", "最近 60 秒")
        chart_header.addWidget(legend_chip("CPU", "#42B7FF"))
        chart_header.addWidget(legend_chip("GPU", "#FF6B9A"))
        chart_layout.addLayout(chart_header)
        self.chart = TimeSeriesChart(
            [
                {"key": "cpu_temp", "name": "CPU", "color": "#42B7FF"},
                {"key": "gpu_temp", "name": "GPU", "color": "#FF6B9A"},
            ],
            unit="°C",
            compact=False,
        )
        self.chart.setMinimumHeight(150)
        chart_layout.addWidget(self.chart, 1)
        lower.addWidget(chart_card, 3)

        charge_card, charge_layout = self.card(margins=(18, 16, 18, 16), spacing=8)
        charge_card.setMinimumHeight(238)
        self.battery_chip = StatusChip("—", color="#39D98A")
        charge_layout.addLayout(self.card_header("充电模式", right=self.battery_chip))
        self.charge_desc = make_label("", "small")
        self.charge_desc.setWordWrap(True)
        charge_layout.addWidget(self.charge_desc)
        self.charge_bar = SegmentBar(
            [(key, CHARGE_LABELS[key]) for key in ("standard", "rapid", "conservation")]
        )
        self.charge_bar.changed.connect(self._on_charge_changed)
        charge_layout.addWidget(self.charge_bar)
        self.battery_meter = MeterBar(("#39D98A", "#2EE6FF"), height=7)
        charge_layout.addWidget(self.battery_meter)
        self.charge_status = make_label("", "tiny")
        charge_layout.addWidget(self.charge_status)
        charge_layout.addStretch(1)
        lower.addWidget(charge_card, 2)

        keyboard_card, keyboard_layout = self.card(margins=(18, 16, 18, 16), spacing=8)
        keyboard_card.setMinimumHeight(238)
        keyboard_layout.addLayout(
            self.card_header(
                "键盘背光", right=IconWidget("keyboard", 20, "#8FA0B7")
            )
        )
        self.kb_slider = SliderRow(
            "背光亮度", description="本机为白色单色背光（无 RGB）· Fn+Space 快捷切换"
        )
        self.kb_slider.valueChanged.connect(self._on_kb_changed)
        self.kb_slider.set_range(0, 2, 1)
        keyboard_layout.addWidget(self.kb_slider)
        keyboard_layout.addStretch(1)
        lower.addWidget(keyboard_card, 2)

        self.root.addLayout(lower)
        self._extra_rows = [
            self._build_extra_row(
                [
                    (
                        "风扇趋势",
                        "最近 60 秒 · RPM",
                        "RPM",
                        [
                            {"key": "fan1", "name": "风扇 1", "color": "#42B7FF"},
                            {"key": "fan2", "name": "风扇 2", "color": "#FF6B9A"},
                            {"key": "fan3", "name": "风扇 3", "color": "#B096FF"},
                        ],
                        ("风扇 1", "#42B7FF"),
                        ("风扇 2", "#FF6B9A"),
                        ("风扇 3", "#B096FF"),
                    ),
                    (
                        "功耗趋势",
                        "最近 60 秒 · W",
                        "W",
                        [
                            {"key": "cpu_power", "name": "CPU", "color": "#FFB454"},
                            {"key": "gpu_power", "name": "GPU", "color": "#39D98A"},
                        ],
                        ("CPU", "#FFB454"),
                        ("GPU", "#39D98A"),
                    ),
                ]
            ),
            self._build_extra_row(
                [
                    (
                        "占用趋势",
                        "最近 60 秒 · %",
                        "%",
                        [
                            {"key": "cpu_usage", "name": "CPU", "color": "#42B7FF"},
                            {"key": "gpu_usage", "name": "GPU", "color": "#B096FF"},
                        ],
                        ("CPU", "#42B7FF"),
                        ("GPU", "#B096FF"),
                    ),
                    (
                        "频率趋势",
                        "最近 60 秒 · MHz",
                        "MHz",
                        [
                            {"key": "cpu_freq_mhz", "name": "CPU", "color": "#42B7FF"},
                            {"key": "gpu_clock_mhz", "name": "GPU", "color": "#B096FF"},
                        ],
                        ("CPU", "#42B7FF"),
                        ("GPU", "#B096FF"),
                    ),
                ]
            ),
        ]
        for row in self._extra_rows:
            self.root.addWidget(row, 2)
            row.hide()
        self.root.addStretch(1)

    def _build_extra_row(self, cards: list) -> QWidget:
        row_widget = QWidget()
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)
        for title, subtitle, unit, series, *legends in cards:
            card, layout = self.card(margins=(20, 14, 20, 12), spacing=6)
            card.setMinimumHeight(190)
            header = self.card_header(title, subtitle)
            for legend, color in legends:
                header.addWidget(legend_chip(legend, color))
            layout.addLayout(header)
            chart = TimeSeriesChart(series, unit=unit, compact=False)
            chart.setMinimumHeight(120)
            layout.addWidget(chart, 1)
            row.addWidget(card, 1)
            key = series[0]["key"]
            if key == "fan1":
                self.fan_trend = chart
            elif key == "cpu_power":
                self.power_trend = chart
            elif key == "cpu_usage":
                self.usage_trend = chart
            elif key == "cpu_freq_mhz":
                self.freq_trend = chart
        return row_widget

    def _mini_stat(self, row: QHBoxLayout, title: str, icon: str, color: str) -> QLabel:
        box = QVBoxLayout()
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(1)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(5)
        top.addWidget(IconWidget(icon, 14, color), 0, Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(make_label(title, "small"))
        top.addStretch(1)
        box.addLayout(top)
        value = QLabel("—")
        value.setProperty("role", "number")
        value.setStyleSheet("font-size: 13px; color: #EAF3FF;")
        box.addWidget(value)
        row.addLayout(box, 1)
        return value

    # -- actions -----------------------------------------------------------
    def _on_mode_changed(self, mode: str) -> None:
        if self._last_profile == mode:
            return
        ok = self.ctrl.set_mode(mode)
        if not ok:
            current = self._last_profile or self.backend.get_mode()
            if current:
                self._mode_bar.set_value(current)

    def _on_charge_changed(self, mode: str) -> None:
        ok = self.ctrl.set_charge_mode(mode)
        if not ok:
            current = (self.ctrl.last_sample or {}).get("charge_mode", "standard")
            self.charge_bar.set_value(current)

    def _on_kb_changed(self, value: int) -> None:
        try:
            self.backend.set_kbd_backlight(value)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            sample = self.ctrl.last_sample or {}
            old = sample.get("kbd_brightness")
            if old is not None:
                self.kb_slider.set_value(int(old))

    # -- responsive extra charts ------------------------------------------
    def _update_extra_visibility(self) -> None:
        rows = getattr(self, "_extra_rows", None)
        if not rows:
            return
        # Show the additional trends only when the maximized/tall window has
        # enough room.  This keeps the default 1360x860 dashboard compact
        # without ever stretching the gauges to fill a 1600px-tall screen.
        visible = self.height() >= 1220
        for row in rows:
            if row.isVisible() != visible:
                row.setVisible(visible)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_extra_visibility()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._update_extra_visibility()

    # -- live updates ------------------------------------------------------
    def on_sample(self, sample: dict) -> None:
        cpu_temp = sample.get("cpu_temp")
        gpu_temp = sample.get("gpu_temp")
        self.cpu_gauge.set_value(
            sample.get("cpu_usage"),
            f"{cpu_temp:.0f} °C" if cpu_temp is not None else "— °C",
        )
        self.gpu_gauge.set_value(
            sample.get("gpu_usage"),
            f"{gpu_temp:.0f} °C" if gpu_temp is not None else "— °C",
        )
        mem_percent = sample.get("mem_percent")
        mem_used = sample.get("mem_used_gib") or 0.0
        mem_total = sample.get("mem_total_gib") or 0.0
        self.mem_gauge.set_value(
            mem_percent, f"{mem_used:.1f} / {mem_total:.1f} GB"
        )

        for label, key in ((self.fan1_value, "fan1"), (self.fan2_value, "fan2"), (self.fan3_value, "fan3")):
            value = sample.get(key)
            label.setText(f"{value} RPM" if value is not None else "— RPM")
        cpu_mhz = sample.get("cpu_freq_mhz")
        gpu_mhz = sample.get("gpu_clock_mhz")
        self.cpu_freq_value.setText(f"{cpu_mhz / 1000:.2f} GHz" if cpu_mhz else "— GHz")
        self.gpu_freq_value.setText(f"{gpu_mhz / 1000:.2f} GHz" if gpu_mhz else "— GHz")

        profile = sample.get("profile")
        if profile:
            self._last_profile = profile
            self._mode_bar.set_value(profile)

        charge_mode = sample.get("charge_mode", "standard")
        self.charge_bar.set_value(charge_mode)
        self.charge_desc.setText(CHARGE_DESCRIPTIONS.get(charge_mode, ""))
        battery = sample.get("battery") or {}
        capacity = battery.get("capacity")
        if capacity is not None:
            self.battery_chip.set_status(f"{capacity}%", "#39D98A" if sample.get("on_ac") else "#FFB454")
            self.battery_meter.set_value(capacity)
        else:
            self.battery_chip.set_status("—", "#7E8DA5")
            self.battery_meter.set_value(0)
        status = battery.get("status", "")
        status_text = BATTERY_STATUS.get(status, status or "—")
        if battery.get("health"):
            status_text += f" · 健康度 {battery['health']:.0f}%"
        self.charge_status.setText(status_text)

        kb_value = sample.get("kbd_brightness")
        kb_max = sample.get("kbd_max")
        if kb_max is not None and kb_max != self.kb_slider.slider.maximum():
            self.kb_slider.set_range(0, int(kb_max), 1)
        if kb_value is not None and not self.kb_slider.slider.isSliderDown():
            self.kb_slider.set_value(int(kb_value))
        if sample.get("gpu_vram_used") is not None and sample.get("gpu_vram_total"):
            pass

        self.chart.set_data(self.ctrl.history_series(["cpu_temp", "gpu_temp"]))
        if hasattr(self, "fan_trend"):
            self.fan_trend.set_data(self.ctrl.history_series(["fan1", "fan2", "fan3"]))
            self.power_trend.set_data(
                self.ctrl.history_series(["cpu_power", "gpu_power"])
            )
            self.usage_trend.set_data(
                self.ctrl.history_series(["cpu_usage", "gpu_usage"])
            )
            self.freq_trend.set_data(
                self.ctrl.history_series(["cpu_freq_mhz", "gpu_clock_mhz"])
            )


__all__ = ["DashboardPage"]
