# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=too-many-statements

"""Battery page: charge modes, health and instant-boot options."""

from __future__ import annotations

from typing import Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QPushButton,
)

from ..charts import RingGauge
from ..widgets import MetricTile, SegmentBar, ToggleRow, make_label
from .base import BasePage

CHARGE_LABELS = {"standard": "常规", "rapid": "快充", "conservation": "养护"}
CHARGE_DESCRIPTIONS = {
    "standard": "充满为止，适合需要经常外出的场景。",
    "rapid": "提升充电速度约 30%，适合临时补电。",
    "conservation": "将充电上限限制在 60% 左右，适合长期插电使用。",
}
STATUS_TEXT = {
    "Charging": "充电中",
    "Discharging": "放电中",
    "Full": "已充满",
    "Not charging": "未充电",
    "Unknown": "未知",
}


def format_hours(hours: Optional[float]) -> str:
    if not hours or hours <= 0:
        return "—"
    whole = int(hours)
    minutes = int(round((hours - whole) * 60))
    if minutes == 60:
        whole += 1
        minutes = 0
    if whole >= 24:
        days = whole // 24
        return f"{days} 天 {whole % 24} 小时"
    return f"{whole} 小时 {minutes:02d} 分"


class BatteryPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self.charge_bar: Optional[SegmentBar] = None
        self.boot_rows: Dict[str, ToggleRow] = {}
        self._last_profile: Optional[str] = None
        self._build()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)

    def _build(self) -> None:
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(16)

        battery_card, battery_layout = self.card(margins=(22, 18, 22, 16), spacing=6)
        battery_layout.addLayout(self.card_header("电池状态", "ATL L24N4PC0 · 80 Wh 设计容量"))
        self.battery_gauge = RingGauge("BATTERY", ("#39D98A", "#2EE6FF"))
        self.battery_gauge.setMinimumSize(250, 238)
        self.battery_gauge.setMaximumSize(320, 320)
        battery_layout.addWidget(
            self.battery_gauge, 1, Qt.AlignmentFlag.AlignHCenter
        )
        self.battery_footer = make_label("", "small")
        self.battery_footer.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        battery_layout.addWidget(self.battery_footer)
        top.addWidget(battery_card, 2)

        metrics = QGridLayout()
        metrics.setContentsMargins(0, 0, 0, 0)
        metrics.setHorizontalSpacing(14)
        metrics.setVerticalSpacing(14)
        self.health_tile = MetricTile("健康度", "battery", "#39D98A")
        self.cycles_tile = MetricTile("循环次数", "refresh", "#42B7FF")
        self.power_tile = MetricTile("当前功率", "bolt", "#FFB454")
        self.time_tile = MetricTile("预计续航", "performance", "#B096FF")
        metrics.addWidget(self.health_tile, 0, 0)
        metrics.addWidget(self.cycles_tile, 0, 1)
        metrics.addWidget(self.power_tile, 1, 0)
        metrics.addWidget(self.time_tile, 1, 1)
        top.addLayout(metrics, 3)
        self.root.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(16)

        charge_card, charge_layout = self.card(margins=(20, 18, 20, 18), spacing=8)
        charge_layout.addLayout(self.card_header("充电模式", "常规 / 快充 / 电池养护"))
        self.charge_bar = SegmentBar(
            [(key, CHARGE_LABELS[key]) for key in ("standard", "rapid", "conservation")]
        )
        self.charge_bar.changed.connect(self._on_charge_changed)
        charge_layout.addWidget(self.charge_bar)
        self.charge_desc = make_label("", "small")
        self.charge_desc.setWordWrap(True)
        charge_layout.addWidget(self.charge_desc)
        charge_layout.addStretch(1)
        bottom.addWidget(charge_card, 3)

        boot_card, boot_layout = self.card(margins=(20, 18, 20, 18), spacing=6)
        boot_layout.addLayout(self.card_header("电源与启动", "接入电源后自动开机"))
        for key, title, subtitle, icon in (
            (
                "instant_boot_ac",
                "AC 适配器接入自启",
                "插上方形电源适配器后自动开机（需在下次接入时生效）",
                "plug",
            ),
            (
                "instant_boot_usb_pd",
                "USB-C 充电器接入自启",
                "支持 USB-PD 充电器接入后自动开机",
                "usb",
            ),
        ):
            if not self.backend.feature_available(key):
                continue
            row = ToggleRow(title, subtitle, icon_name=icon)
            row.toggled.connect(lambda checked, k=key: self._on_toggle(k, checked))
            self.boot_rows[key] = row
            boot_layout.addWidget(row)
        if not self.boot_rows:
            boot_layout.addWidget(make_label("当前固件未暴露通电自启选项。", "small"))
        boot_layout.addStretch(1)
        bottom.addWidget(boot_card, 3)

        low_card, low_layout = self.card(margins=(20, 18, 20, 18), spacing=8)
        low_layout.addLayout(self.card_header("超级省电", "降低功耗，延长续航"))
        low_layout.addWidget(
            make_label("切换到安静（low-power）平台模式；独立显卡仍由系统调度。", "small")
        )
        self.low_power_button = QPushButton("切换到安静模式")
        self.low_power_button.setObjectName("GhostButton")
        self.low_power_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.low_power_button.clicked.connect(self._on_low_power)
        low_layout.addWidget(self.low_power_button, 0, Qt.AlignmentFlag.AlignLeft)
        low_layout.addStretch(1)
        bottom.addWidget(low_card, 2)
        self.root.addLayout(bottom)
        self.root.addStretch(1)

    # -- actions -----------------------------------------------------------
    def _on_charge_changed(self, mode: str) -> None:
        ok = self.ctrl.set_charge_mode(mode)
        if not ok:
            current = (self.ctrl.last_sample or {}).get("charge_mode", "standard")
            self.charge_bar.set_value(current)

    def _on_toggle(self, key: str, checked: bool) -> None:
        labels = {
            "instant_boot_ac": ("已开启 AC 接入自启", "已关闭 AC 接入自启"),
            "instant_boot_usb_pd": ("已开启 USB-C 接入自启", "已关闭 USB-C 接入自启"),
        }
        messages = labels.get(key, ("设置已更新", "设置已更新"))
        msg = messages[0] if checked else messages[1]
        if not self.ctrl.set_bool(key, checked, msg):
            feature = (self.ctrl.last_sample or {}).get("features", {}).get(key)
            self.boot_rows[key].set_value(feature)

    def _on_low_power(self) -> None:
        self.ctrl.set_mode("low-power")

    # -- live updates ------------------------------------------------------
    def on_sample(self, sample: dict) -> None:
        battery = sample.get("battery") or {}
        present = bool(battery.get("present", True)) and battery.get("capacity") is not None
        status = battery.get("status", "")
        status_text = STATUS_TEXT.get(status, status or "—")
        if present:
            self.battery_gauge.set_value(battery.get("capacity"), status_text)
            self.battery_footer.setText(
                f"{battery.get('energy_now', 0):.1f} / {battery.get('energy_full', 0):.1f} Wh · {status_text}"
            )
        else:
            self.battery_gauge.set_value(None, "未检测到电池")
            self.battery_footer.setText("未检测到电池")

        health = battery.get("health")
        self.health_tile.set_value(
            f"{health:.0f}%" if health is not None else "—",
            f"{battery.get('energy_full', 0):.1f} / {battery.get('energy_design', 0):.1f} Wh",
        )
        cycles = battery.get("cycles")
        self.cycles_tile.set_value(f"{cycles}" if cycles is not None else "—", "次完整充放电")
        power = battery.get("power_now") or 0.0
        if power > 0:
            self.power_tile.set_value(f"{power:.1f} W", status_text)
        else:
            self.power_tile.set_value("0.0 W", "未充电 / 待机")
        self.time_tile.set_value(
            format_hours(battery.get("hours_remaining")),
            "仅在电池放电时估算" if status != "Discharging" else "按当前功耗估算",
        )

        charge_mode = sample.get("charge_mode", "standard")
        self.charge_bar.set_value(charge_mode)
        self.charge_desc.setText(CHARGE_DESCRIPTIONS.get(charge_mode, ""))

        features = sample.get("features", {})
        for key, row in self.boot_rows.items():
            row.set_value(features.get(key))

        profile = sample.get("profile")
        self._last_profile = profile
        if profile == "low-power":
            self.low_power_button.setText("已处于安静模式")
            self.low_power_button.setEnabled(False)
        else:
            self.low_power_button.setText("切换到安静模式")
            self.low_power_button.setEnabled(True)


__all__ = ["BatteryPage"]
