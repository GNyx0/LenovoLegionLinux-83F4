# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=invalid-name,too-many-branches,too-many-statements,broad-exception-caught

"""Performance profiles, custom tuning and CPU power-sync control."""

from __future__ import annotations

import time
from typing import Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..backend import (
    MODE_DESCRIPTIONS,
    MODE_LABELS,
    MODE_REQUIRES_AC,
    BackendError,
)
from ..theme import MODE_COLORS
from ..widgets import (
    ConfirmDialog,
    ModeCard,
    SliderRow,
    StatusChip,
    TextPromptDialog,
    ToggleRow,
    make_label,
)
from .base import BasePage

MODE_ICONS = {
    "low-power": "quiet",
    "balanced": "balanced",
    "performance": "performance",
    "max-power": "bolt",
    "custom": "custom",
}


class PerformancePage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self.mode_cards: Dict[str, ModeCard] = {}
        self.tuning_rows: Dict[str, SliderRow] = {}
        self._sync_status: dict = {}
        self._last_profile: Optional[str] = None
        self._sync_row: Optional[ToggleRow] = None
        self._build()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)
        self._refresh_sync_status()

    # -- construction ------------------------------------------------------
    def _build(self) -> None:
        self._build_mode_cards()

        lower = QHBoxLayout()
        lower.setContentsMargins(0, 0, 0, 0)
        lower.setSpacing(16)

        tuning_card, tuning_layout = self.card(margins=(22, 18, 22, 18), spacing=8)
        header = self.card_header(
            "自定义模式调校",
            "仅自定义模式生效 · 应用时会切换到自定义模式（需要电源适配器）",
            right=StatusChip("固件 WMI", color="#8A7CFF"),
        )
        tuning_layout.addLayout(header)
        self.tuning_hint = make_label("", "small")
        self.tuning_hint.setWordWrap(True)
        tuning_layout.addWidget(self.tuning_hint)

        preset_header = QHBoxLayout()
        preset_header.setContentsMargins(0, 2, 0, 0)
        preset_header.setSpacing(8)
        preset_header.addWidget(make_label("我的调校预设", "small"))
        preset_header.addStretch(1)
        self.save_tuning_preset_button = QPushButton("＋ 保存当前")
        self.save_tuning_preset_button.setObjectName("PillButton")
        self.save_tuning_preset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_tuning_preset_button.clicked.connect(self._on_save_tuning_preset)
        preset_header.addWidget(self.save_tuning_preset_button)
        tuning_layout.addLayout(preset_header)
        self.tuning_presets_grid = QGridLayout()
        self.tuning_presets_grid.setContentsMargins(0, 0, 0, 0)
        self.tuning_presets_grid.setHorizontalSpacing(8)
        self.tuning_presets_grid.setVerticalSpacing(8)
        tuning_layout.addLayout(self.tuning_presets_grid)
        self.tuning_presets_empty = make_label(
            "还没有自定义调校预设。点击「保存当前」把滑杆值存为预设。", "tiny"
        )
        self.tuning_presets_empty.setWordWrap(True)
        tuning_layout.addWidget(self.tuning_presets_empty)

        tuning = self.backend.get_tuning()
        if not tuning:
            tuning_layout.addWidget(make_label("当前固件没有暴露可调校的功耗属性。", "small"))
        for item in tuning:
            row = SliderRow(
                item["title"],
                unit=item["unit"],
                description=item["description"],
                compact=True,
            )
            row.set_range(item["min"], item["max"], item["step"])
            row.set_value(item["current"])
            if not item["writable"]:
                row.set_enabled(False)
            self.tuning_rows[item["key"]] = row
            tuning_layout.addWidget(row)
        self._refresh_tuning_presets()
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 6, 0, 0)
        buttons.setSpacing(10)
        self.apply_button = QPushButton("应用")
        self.apply_button.setObjectName("PrimaryButton")
        self.apply_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_button.clicked.connect(self._apply_tuning)
        buttons.addWidget(self.apply_button)
        self.reset_button = QPushButton("恢复固件默认")
        self.reset_button.setObjectName("GhostButton")
        self.reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_button.clicked.connect(self._reset_tuning)
        buttons.addWidget(self.reset_button)
        buttons.addStretch(1)
        tuning_layout.addLayout(buttons)
        tuning_layout.addStretch(1)
        lower.addWidget(tuning_card, 3)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(16)

        sync_card, sync_layout = self.card(margins=(20, 18, 20, 18), spacing=8)
        sync_layout.addLayout(self.card_header("CPU 功耗同步", "让 CPU 功耗随性能模式切换"))
        self.sync_row = ToggleRow(
            "自动同步固件 PL1 / PL2",
            "使用 LLL 的 legiond 把当前模式的固件默认值写入 RAPL。启用时会停用 thermald，避免两者互相覆盖。",
            icon_name="bolt",
        )
        self.sync_row.toggled.connect(self._on_sync_toggled)
        sync_layout.addWidget(self.sync_row)
        self.sync_detail = make_label("", "small")
        self.sync_detail.setWordWrap(True)
        sync_layout.addWidget(self.sync_detail)
        self.pl_current_label = make_label("—", "body")
        self.pl_default_label = make_label("—", "body")
        self.pl_hint_label = make_label("", "small")
        self.pl_hint_label.setWordWrap(True)
        pl_grid = QVBoxLayout()
        pl_grid.setSpacing(4)
        pl_grid.addLayout(self._kv_row("RAPL 当前生效", self.pl_current_label))
        pl_grid.addLayout(self._kv_row("当前模式固件默认", self.pl_default_label))
        pl_grid.addWidget(self.pl_hint_label)
        sync_layout.addLayout(pl_grid)
        sync_layout.addStretch(1)
        right_col.addWidget(sync_card, 1)

        info_card, info_layout = self.card(margins=(20, 18, 20, 18), spacing=8)
        info_layout.addLayout(self.card_header("GPU / 固件功耗信息", "只读"))
        power_info = self.backend.get_power_info()
        if power_info:
            for item in power_info:
                value = QLabel(f"{item['value']} {item['unit']}")
                value.setProperty("role", "body")
                info_layout.addLayout(self._kv_row(item["title"], value))
        else:
            info_layout.addWidget(make_label("无可用信息", "small"))
        info_layout.addStretch(1)
        right_col.addWidget(info_card, 2)

        lower.addLayout(right_col, 2)
        self.root.addLayout(lower)
        self.root.addStretch(1)

    def _build_mode_cards(self) -> None:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        choices = self.backend.get_mode_choices() or list(MODE_REQUIRES_AC | {"low-power", "balanced"})
        defaults = self.backend.get_mode_defaults()
        for mode in choices:
            accent = MODE_COLORS.get(mode, ("#4EA8FF", "#2B6BE0"))
            card = ModeCard(
                mode,
                MODE_LABELS.get(mode, mode),
                MODE_DESCRIPTIONS.get(mode, ""),
                MODE_ICONS.get(mode, "custom"),
                accent,
            )
            if mode == "custom":
                card.set_meta("功耗 · 温度墙 · 风扇")
            elif mode in defaults:
                card.set_meta(f"PL1 {defaults[mode][0]} W · PL2 {defaults[mode][1]} W")
            else:
                card.set_meta("固件自动")
            card.clicked.connect(lambda checked=False, m=mode: self._on_mode_clicked(m))
            self.mode_cards[mode] = card
            row.addWidget(card, 1)
        self.root.addLayout(row)

    @staticmethod
    def _kv_row(title: str, value: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(make_label(title, "small"))
        row.addStretch(1)
        row.addWidget(value, 0, Qt.AlignmentFlag.AlignRight)
        return row

    # -- actions -----------------------------------------------------------
    def _on_mode_clicked(self, mode: str) -> None:
        if self.backend.get_mode() == mode:
            return
        self.ctrl.set_mode(mode)

    def _refresh_tuning_values(self) -> None:
        for item in self.backend.get_tuning():
            row = self.tuning_rows.get(item["key"])
            if row:
                row.set_value(item["current"])

    # -- user tuning presets ----------------------------------------------
    def _refresh_tuning_presets(self) -> None:
        while self.tuning_presets_grid.count():
            item = self.tuning_presets_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        try:
            presets = self.ctrl.presets.tuning_presets()
        except Exception as exc:  # noqa: BLE001
            presets = {}
            self.ctrl.error(exc)
        for index, (name, values) in enumerate(presets.items()):
            button = QPushButton(name)
            button.setObjectName("PillButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip("点击载入参数到滑杆；右键可删除")
            button.clicked.connect(
                lambda checked=False, vals=values: self._load_tuning_preset(vals)
            )
            button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            button.customContextMenuRequested.connect(
                lambda pos, n=name, b=button: self._show_tuning_preset_menu(b, pos, n)
            )
            self.tuning_presets_grid.addWidget(button, index // 3, index % 3)
        self.tuning_presets_empty.setVisible(not presets)

    def _load_tuning_preset(self, values: Dict[str, int]) -> None:
        for key, value in values.items():
            row = self.tuning_rows.get(key)
            if row is not None:
                row.set_value(int(value))
        self.ctrl.notify("已载入调校预设，点击「应用」写入固件", "info")

    def _show_tuning_preset_menu(self, button: QPushButton, pos, name: str) -> None:
        menu = QMenu(self)
        delete_action = menu.addAction("删除预设")
        delete_action.triggered.connect(lambda: self._delete_tuning_preset(name))
        menu.exec(button.mapToGlobal(pos))

    def _on_save_tuning_preset(self) -> None:
        name = TextPromptDialog.ask(
            self,
            "保存调校预设",
            "当前滑杆上的 PL1/PL2、温度墙和 GPU 偏移会保存为预设；载入后仍需点击「应用」才会写入固件。",
            placeholder="例如：游戏持久 120W",
        )
        if not name:
            return
        try:
            existing = self.ctrl.presets.tuning_presets()
            if name in existing and not ConfirmDialog.ask(
                self,
                "覆盖调校预设？",
                f"用户调校预设「{name}」已存在，是否覆盖？",
                confirm_text="覆盖",
            ):
                return
            values = {
                key: int(row.slider.value()) for key, row in self.tuning_rows.items()
            }
            self.ctrl.presets.save_tuning_preset(name, values)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            return
        self._refresh_tuning_presets()
        self.ctrl.notify(f"已保存调校预设「{name}」", "success")

    def _delete_tuning_preset(self, name: str) -> None:
        if not ConfirmDialog.ask(
            self,
            "删除调校预设？",
            f"确定删除用户调校预设「{name}」吗？",
            confirm_text="删除",
            danger=True,
            icon_name="trash",
        ):
            return
        try:
            self.ctrl.presets.delete_tuning_preset(name)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            return
        self._refresh_tuning_presets()
        self.ctrl.notify(f"已删除调校预设「{name}」", "success")

    def _ensure_custom_mode(self) -> bool:
        if self.backend.get_mode() == "custom":
            return True
        if not self.backend.is_on_ac():
            self.ctrl.notify("自定义调校需要连接电源适配器", "error")
            return False
        try:
            self.backend.set_mode("custom")
        except BackendError as exc:
            self.ctrl.error(exc)
            return False
        time.sleep(0.3)
        return True

    def _apply_tuning(self) -> None:
        if not self._ensure_custom_mode():
            return
        failures = []
        for key, row in self.tuning_rows.items():
            try:
                self.backend.write_tuning_value(key, int(row.slider.value()))
            except BackendError as exc:
                failures.append(str(exc))
        self._refresh_tuning_values()
        if failures:
            self.ctrl.notify("部分调校未生效：" + failures[0], "error")
            return
        self.ctrl.notify("已进入自定义模式并应用调校", "success")

    def _reset_tuning(self) -> None:
        if not self._ensure_custom_mode():
            return
        try:
            self.backend.restore_tuning_defaults()
        except BackendError as exc:
            self.ctrl.error(exc)
            return
        self._refresh_tuning_values()
        self.ctrl.notify("已恢复固件默认调校值", "success")

    # -- power sync --------------------------------------------------------
    def _refresh_sync_status(self) -> None:
        try:
            status = self.backend.sync_status()
        except Exception as exc:  # noqa: BLE001
            status = {"installed": False, "error": str(exc)}
        self._sync_status = status
        installed = bool(status.get("installed"))
        if self.sync_row:
            if installed:
                tooltip = None
            elif status.get("legiond_present"):
                tooltip = "已安装的 legiond 不支持 CPU 功耗同步，需要新版 legiond 包"
            else:
                tooltip = "未安装 legiond，无法启用功耗同步"
            self.sync_row.set_value(
                bool(status.get("legiond_active")),
                enabled=installed,
                tooltip=tooltip,
            )
            parts = []
            if not installed:
                parts.append(
                    "legiond 版本过旧" if status.get("legiond_present") else "未安装 legiond"
                )
            else:
                if status.get("legiond_active"):
                    parts.append("legiond 运行中")
                elif status.get("legiond_enabled"):
                    parts.append("legiond 已启用但未运行")
                else:
                    parts.append("legiond 未启用")
                if status.get("thermald_active"):
                    parts.append("thermald 正在运行")
                elif status.get("thermald_enabled"):
                    parts.append("thermald 已启用")
                else:
                    parts.append("thermald 未运行")
            self.sync_detail.setText(" · ".join(parts))
        self._update_pl_labels(self.ctrl.last_sample if self.ctrl.last_sample else {})

    def _on_sync_toggled(self, checked: bool) -> None:
        if checked:
            ok = ConfirmDialog.ask(
                self,
                "启用 CPU 功耗同步？",
                "将启动并启用 legiond，同时停用 thermald。\n\n"
                "legiond 会在每次性能模式变化时把固件的 PL1/PL2 默认值写入 CPU 的 "
                "RAPL 限制；thermald 的 --adaptive 模式会写入同一组寄存器，二者不能同时运行。\n\n"
                "停用 thermald 后，CPU 温度保护仍由固件/EC 和 RAPL 限制负责。可以随时在此处关闭并恢复 thermald。",
                confirm_text="启用并停用 thermald",
                icon_name="bolt",
            )
            if not ok:
                self._refresh_sync_status()
                return
            try:
                self.backend.enable_power_sync()
            except BackendError as exc:
                self.ctrl.error(exc)
                self._refresh_sync_status()
                return
            self.ctrl.notify("CPU 功耗同步已启用", "success")
        else:
            try:
                self.backend.disable_power_sync()
            except BackendError as exc:
                self.ctrl.error(exc)
                self._refresh_sync_status()
                return
            self.ctrl.notify("CPU 功耗同步已停用，已恢复 thermald", "success")
        self._refresh_sync_status()

    # -- live updates ------------------------------------------------------
    def _update_pl_labels(self, sample: dict) -> None:
        pl1 = sample.get("pl1")
        pl2 = sample.get("pl2")
        profile = sample.get("profile")
        defaults = sample.get("mode_defaults") or {}
        default = defaults.get(profile) if profile else None
        self.pl_current_label.setText(
            f"{pl1:.0f} W / {pl2:.0f} W" if pl1 is not None and pl2 is not None else "—"
        )
        if default:
            self.pl_default_label.setText(f"{default[0]} W / {default[1]} W")
        else:
            self.pl_default_label.setText("—")
        if profile == "custom":
            self.pl_hint_label.setText("自定义模式由固件应用你设置的 PL1/PL2；legiond 不会覆盖它。")
        elif pl1 is not None and default and (abs(pl1 - default[0]) > 0.5 or abs((pl2 or 0) - default[1]) > 0.5):
            self.pl_hint_label.setText("当前 RAPL 与固件默认不一致，通常是因为 thermald 或开机默认值在接管。")
        else:
            self.pl_hint_label.setText("")

    def on_sample(self, sample: dict) -> None:
        profile = sample.get("profile")
        self._last_profile = profile
        on_ac = bool(sample.get("on_ac"))
        for mode, card in self.mode_cards.items():
            card.set_active(mode == profile)
            card.set_locked(mode in MODE_REQUIRES_AC and not on_ac)
        self.apply_button.setEnabled(on_ac)
        self.reset_button.setEnabled(on_ac)
        if not on_ac:
            self.apply_button.setToolTip("需要连接电源适配器")
            self.reset_button.setToolTip("需要连接电源适配器")
        else:
            self.apply_button.setToolTip("")
            self.reset_button.setToolTip("")
        if profile and profile != "custom":
            self.tuning_hint.setText("当前不是自定义模式；点击「应用」会先切换到自定义模式。")
        else:
            self.tuning_hint.setText("正在使用自定义模式，可直接调整并应用。")
        self._update_pl_labels(sample)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._refresh_sync_status()


__all__ = ["PerformancePage"]
