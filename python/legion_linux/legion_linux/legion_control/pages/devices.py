# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=broad-exception-caught

"""Devices page: keyboard backlight, input toggles and privacy switches."""

from __future__ import annotations

from typing import Dict, Optional

from PyQt6.QtWidgets import QHBoxLayout

from ..widgets import SliderRow, ToggleRow, make_label
from .base import BasePage

TOGGLE_META = {
    "fn_lock": (
        "Fn 键锁定",
        "无需按 Fn 即可直接使用 F1–F12 功能键；与 Fn+Esc 相同",
        "keyboard",
        "已开启 Fn 键锁定",
        "已关闭 Fn 键锁定",
    ),
    "win_key": (
        "Windows 键",
        "关闭后禁用 Windows / 超级键，避免游戏时误触",
        "keyboard",
        "已启用 Windows 键",
        "已禁用 Windows 键",
    ),
    "touchpad": (
        "触控板",
        "关闭内置触控板，避免外接鼠标时误触",
        "touchpad",
        "已启用触控板",
        "已禁用触控板",
    ),
    "camera": (
        "摄像头",
        "控制内置摄像头的供电；隐私 LED 由固件联动",
        "camera",
        "已开启摄像头",
        "已关闭摄像头",
    ),
    "usb_charging": (
        "关机 USB 充电",
        "关机后仍为 USB 接口上的设备供电",
        "usb",
        "已开启关机 USB 充电",
        "已关闭关机 USB 充电",
    ),
    "flip_to_start": (
        "开盖自动开机",
        "打开顶盖时自动启动（UEFI/BIOS 设置）",
        "plug",
        "已开启开盖自动开机",
        "已关闭开盖自动开机",
    ),
}


class DevicesPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self.rows: Dict[str, ToggleRow] = {}
        self._kb_slider: Optional[SliderRow] = None
        self._build()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)

    def _build(self) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        input_card, input_layout = self.card(margins=(22, 18, 22, 18), spacing=8)
        input_layout.addLayout(
            self.card_header(
                "键盘与输入",
                "白色单色背光 · 不支持逐键 RGB（Legion Zone 的灯效页在 Linux 下仅对应亮度）",
            )
        )
        if self.backend.kbd_backlight_supported():
            self._kb_slider = SliderRow(
                "背光亮度", description="与 Fn+Space 快捷键同步；0 为关闭"
            )
            self._kb_slider.set_range(0, 2, 1)
            self._kb_slider.valueChanged.connect(self._on_kb_changed)
            input_layout.addWidget(self._kb_slider)
        for key in ("fn_lock", "win_key", "touchpad"):
            if not self.backend.feature_available(key):
                continue
            title, subtitle, icon, _on, _off = TOGGLE_META[key]
            toggle = ToggleRow(title, subtitle, icon_name=icon)
            toggle.toggled.connect(lambda checked, k=key: self._on_toggle(k, checked))
            self.rows[key] = toggle
            input_layout.addWidget(toggle)
        input_layout.addStretch(1)
        row.addWidget(input_card, 3)

        misc_card, misc_layout = self.card(margins=(22, 18, 22, 18), spacing=8)
        misc_layout.addLayout(self.card_header("摄像头与接口", "设备供电与启动相关"))
        for key in ("camera", "usb_charging", "flip_to_start"):
            if not self.backend.feature_available(key):
                continue
            title, subtitle, icon, _on, _off = TOGGLE_META[key]
            toggle = ToggleRow(title, subtitle, icon_name=icon)
            toggle.toggled.connect(lambda checked, k=key: self._on_toggle(k, checked))
            self.rows[key] = toggle
            misc_layout.addWidget(toggle)
        if not any(k in self.rows for k in ("camera", "usb_charging", "flip_to_start")):
            misc_layout.addWidget(make_label("当前固件未暴露这些选项。", "small"))
        if getattr(self.backend, "is_83f4", False):
            note = make_label(
                "摄像头隐私由机身上的物理 e-Shutter 开关控制，软件无法切换。",
                "small",
            )
            note.setWordWrap(True)
            misc_layout.addWidget(note)
        misc_layout.addStretch(1)
        row.addWidget(misc_card, 2)
        self.root.addLayout(row)
        self.root.addStretch(1)

    # -- actions -----------------------------------------------------------
    def _on_kb_changed(self, value: int) -> None:
        try:
            self.backend.set_kbd_backlight(value)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            sample = self.ctrl.last_sample or {}
            if sample.get("kbd_brightness") is not None:
                self._kb_slider.set_value(int(sample["kbd_brightness"]))

    def _on_toggle(self, key: str, checked: bool) -> None:
        _title, _subtitle, _icon, on_message, off_message = TOGGLE_META[key]
        if not self.ctrl.set_bool(key, checked, on_message if checked else off_message):
            feature = (self.ctrl.last_sample or {}).get("features", {}).get(key)
            if key in self.rows:
                self.rows[key].set_value(feature)

    # -- live updates ------------------------------------------------------
    def on_sample(self, sample: dict) -> None:
        features = sample.get("features", {})
        for key, toggle in self.rows.items():
            toggle.set_value(features.get(key))
        if self._kb_slider is not None:
            max_value = sample.get("kbd_max")
            if max_value is not None and max_value != self._kb_slider.slider.maximum():
                self._kb_slider.set_range(0, int(max_value), 1)
            value = sample.get("kbd_brightness")
            if value is not None and not self._kb_slider.slider.isSliderDown():
                self._kb_slider.set_value(int(value))


__all__ = ["DevicesPage"]
