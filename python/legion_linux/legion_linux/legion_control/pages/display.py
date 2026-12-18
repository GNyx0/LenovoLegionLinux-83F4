# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=invalid-name,too-many-statements,broad-exception-caught

"""Display page: panel information, GPU mode request and OLED helpers."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

from ..charts import MeterBar
from ..widgets import (
    ConfirmDialog,
    StatusChip,
    ToggleRow,
    make_label,
)
from .base import BasePage


class DisplayPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self._hybrid_pending: Optional[bool] = None
        self._oled_state: dict = {"available": False}
        self._oled_rows: dict[str, ToggleRow] = {}
        self._display_info: dict = {}
        self._future_hybrid = False
        self._build()
        self._refresh_display_info()
        self._refresh_oled_state()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)

    # -- construction ------------------------------------------------------
    def _build(self) -> None:
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(16)

        display_card, display_layout = self.card(margins=(22, 18, 22, 18), spacing=10)
        self.display_chip = StatusChip("eDP", color="#42B7FF")
        display_layout.addLayout(
            self.card_header("显示面板", "Samsung ATNA60HU01-0 · OLED", right=self.display_chip)
        )
        stats = QHBoxLayout()
        stats.setContentsMargins(0, 4, 0, 2)
        stats.setSpacing(18)
        self.resolution_label = self._big_stat(stats, "分辨率")
        self.refresh_label = self._big_stat(stats, "刷新率")
        self.output_label = self._big_stat(stats, "输出")
        display_layout.addLayout(stats)
        self.display_note = make_label(
            "面板为 16 英寸级 2.5K OLED；色域、对比度与刷新率由桌面显示服务管理。",
            "small",
        )
        self.display_note.setWordWrap(True)
        display_layout.addWidget(self.display_note)
        display_layout.addStretch(1)
        top.addWidget(display_card, 3)

        gpu_card, gpu_layout = self.card(margins=(22, 18, 22, 18), spacing=8)
        gpu = self.backend.get_gpu_static()
        self.gpu_name = gpu.get("name", "NVIDIA GPU")
        driver = gpu.get("driver", "")
        gpu_layout.addLayout(
            self.card_header(
                "显卡",
                f"{self.gpu_name}" + (f" · 驱动 {driver}" if driver else ""),
                right=StatusChip("NVIDIA", color="#39D98A"),
            )
        )
        vram_row = QHBoxLayout()
        vram_row.setContentsMargins(0, 2, 0, 0)
        vram_row.addWidget(make_label("显存占用", "small"))
        vram_row.addStretch(1)
        self.vram_label = make_label("—", "body")
        vram_row.addWidget(self.vram_label)
        gpu_layout.addLayout(vram_row)
        self.vram_meter = MeterBar(("#8A7CFF", "#42D1FF"), height=7)
        gpu_layout.addWidget(self.vram_meter)

        self.hybrid_row = ToggleRow(
            "混合模式 · G-Sync",
            "开启：iGPU 与独显混合输出；关闭：请求独显模式。写入的是下次启动的显示模式请求，重启后生效。",
            icon_name="display",
        )
        self.hybrid_row.toggled.connect(self._on_hybrid_toggled)
        if self.backend.feature_available("hybrid_mode"):
            gpu_layout.addWidget(self.hybrid_row)
        else:
            self.hybrid_row.hide()
        self.hybrid_state = make_label("", "small")
        self.hybrid_state.setWordWrap(True)
        gpu_layout.addWidget(self.hybrid_state)
        gpu_layout.addStretch(1)
        top.addWidget(gpu_card, 2)
        self.root.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(16)

        oled_card, oled_layout = self.card(margins=(20, 18, 20, 18), spacing=6)
        oled_layout.addLayout(
            self.card_header("OLED 保护", "通过 GNOME 桌面设置实现，不占用硬件控制")
        )
        for key, title, subtitle, icon in (
            ("dark_mode", "深色外观", "使用深色界面，减少大面积高亮像素", "quiet"),
            ("night_light", "夜间模式", "降低蓝光，夜间使用更舒适", "custom"),
            ("autohide_dock", "自动隐藏 Dock", "减少长时间静止的高亮区域", "display"),
        ):
            row = ToggleRow(title, subtitle, icon_name=icon)
            row.toggled.connect(lambda checked, k=key: self._on_oled_toggled(k, checked))
            self._oled_rows[key] = row
            oled_layout.addWidget(row)
        self.oled_note = make_label("", "small")
        self.oled_note.setWordWrap(True)
        oled_layout.addWidget(self.oled_note)
        oled_layout.addStretch(1)
        bottom.addWidget(oled_card, 3)

        note_card, note_layout = self.card(margins=(20, 18, 20, 18), spacing=8)
        note_layout.addLayout(self.card_header("显示说明", "Linux 与 Windows 的差异"))
        for text in (
            "刷新率、色域、对比度与 HDR 由桌面显示服务 / 驱动管理，本应用不直接修改。",
            "混合模式切换通过固件写入下一次启动的显卡模式请求，重启后生效。",
            "独显直连 / 集显模式的完整切换取决于 BIOS 与 NVIDIA 驱动；当前仅提供混合模式请求开关。",
            "Windows 版 Legion Zone 的 OLED 防烧屏还包含动态锁屏与自动换壁纸，本应用暂未实现。",
        ):
            label = make_label("·  " + text, "small")
            label.setWordWrap(True)
            note_layout.addWidget(label)
        note_layout.addStretch(1)
        bottom.addWidget(note_card, 2)
        self.root.addLayout(bottom)
        self.root.addStretch(1)

    def _big_stat(self, layout: QHBoxLayout, title: str) -> QLabel:
        box = QVBoxLayout()
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(2)
        box.addWidget(make_label(title, "small"))
        value = QLabel("—")
        value.setStyleSheet(
            "font-family: 'DejaVu Sans'; font-size: 22px; font-weight: bold; color: #F4FAFF;"
        )
        box.addWidget(value)
        layout.addLayout(box, 1)
        return value

    # -- helpers -----------------------------------------------------------
    def _refresh_display_info(self) -> None:
        info = self.backend.get_display_info()
        self._display_info = info
        self.resolution_label.setText(info.get("resolution") or "—")
        refresh = info.get("refresh")
        self.refresh_label.setText(f"{float(refresh):.0f} Hz" if refresh else "—")
        self.output_label.setText(info.get("output") or "—")
        self.display_chip.set_status(info.get("output") or "eDP", "#42B7FF")
        if info.get("size"):
            self.display_note.setText(
                f"面板为 {info['size']} 2.5K OLED；色域、对比度与刷新率由桌面显示服务管理。"
            )

    def _refresh_oled_state(self) -> None:
        state = self.backend.get_oled_care()
        self._oled_state = state
        available = bool(state.get("available"))
        for key, row in self._oled_rows.items():
            row.set_value(bool(state.get(key)) if available else None, enabled=available)
        if available:
            self.oled_note.setText("这些开关会立即作用于当前 GNOME 会话。")
        else:
            self.oled_note.setText("未检测到可用的 GNOME 会话，OLED 保护开关不可用。")

    # -- actions -----------------------------------------------------------
    def _on_hybrid_toggled(self, checked: bool) -> None:
        ok = ConfirmDialog.ask(
            self,
            "切换显卡输出模式？",
            "将向固件写入下一次启动的显示模式请求："
            + ("混合模式（iGPU + 独显）" if checked else "独显模式")
            + "。\n\n"
            "这需要重启后才会生效。在 Linux 下，实际显示路由还取决于 BIOS 与 NVIDIA 驱动的行为；"
            "如果重启后没有画面，请进入 BIOS 恢复混合模式或连接外接显示器。",
            confirm_text="写入请求",
            icon_name="display",
        )
        if not ok:
            self._reset_hybrid_row()
            return
        try:
            self.backend.set_bool("hybrid_mode", checked)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            self._reset_hybrid_row()
            return
        self._hybrid_pending = checked
        self.ctrl.notify(
            "已请求切换到" + ("混合模式" if checked else "独显模式") + "，重启后生效",
            "success",
        )
        self._update_hybrid_text(self.ctrl.last_sample or {})

    def _reset_hybrid_row(self) -> None:
        if self._hybrid_pending is not None:
            self.hybrid_row.set_value(self._hybrid_pending, enabled=True)
        else:
            sample = self.ctrl.last_sample or {}
            self.hybrid_row.set_value(sample.get("features", {}).get("hybrid_mode"), enabled=True)

    def _on_oled_toggled(self, key: str, checked: bool) -> None:
        if not self._oled_state.get("available"):
            return
        try:
            self.backend.set_oled_care(key, checked)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            row = self._oled_rows.get(key)
            if row:
                row.set_value(self._oled_state.get(key))
            return
        self._oled_state[key] = checked
        self.ctrl.notify(
            {"dark_mode": "深色外观", "night_light": "夜间模式", "autohide_dock": "自动隐藏 Dock"}.get(key, "桌面设置")
            + (" 已开启" if checked else " 已关闭"),
            "success",
        )

    def _update_hybrid_text(self, sample: dict) -> None:
        feature = sample.get("features", {}).get("hybrid_mode")
        current = "混合模式" if feature else "独显模式" if feature is not None else "未知"
        text = f"当前固件状态：{current}"
        if self._hybrid_pending is not None:
            target = "混合模式" if self._hybrid_pending else "独显模式"
            text += f" · 已请求：{target}（重启后生效）"
        self.hybrid_state.setText(text)

    # -- live updates ------------------------------------------------------
    def on_sample(self, sample: dict) -> None:
        used = sample.get("gpu_vram_used")
        total = sample.get("gpu_vram_total")
        if used is not None and total:
            self.vram_label.setText(f"{used / 1024:.1f} / {total / 1024:.1f} GB")
            self.vram_meter.set_value(used / total * 100.0)
        else:
            self.vram_label.setText("—")
            self.vram_meter.set_value(0)
        if self.backend.feature_available("hybrid_mode"):
            if self._hybrid_pending is None:
                self.hybrid_row.set_value(sample.get("features", {}).get("hybrid_mode"), enabled=True)
            else:
                self.hybrid_row.set_value(self._hybrid_pending, enabled=True)
        self._update_hybrid_text(sample)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._refresh_display_info()


__all__ = ["DisplayPage"]
