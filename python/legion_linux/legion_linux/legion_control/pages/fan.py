# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

"""Fan page: live RPM, curve editor, presets and full-speed control."""

from __future__ import annotations

from typing import Dict, List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..backend import (
    FAN_DEFAULT_CURVE,
    MODE_LABELS,
    BackendError,
)
from ..charts import FanCurveEditor
from ..widgets import (
    ConfirmDialog,
    MetricTile,
    StatusChip,
    TextPromptDialog,
    ToggleRow,
    make_label,
)
from .base import BasePage

PRESETS: Dict[str, List[int]] = {
    "默认": [1, 2, 3, 4, 5, 6, 7, 8, 8, 8],
    "静音": [1, 1, 1, 2, 3, 4, 5, 6, 7, 8],
    "均衡": [1, 2, 2, 3, 4, 5, 6, 7, 8, 9],
    "性能": [2, 3, 4, 5, 6, 7, 8, 9, 10, 10],
    "极速": [10] * 10,
}


class FanPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self._busy = False
        self._dirty = False
        self._loaded_levels: List[int] = list(FAN_DEFAULT_CURVE)
        self._ladders = self.backend.fan_ladders()
        self._on_ac = True
        self._profile: Optional[str] = self.backend.get_mode()
        self._fullspeed_row: Optional[ToggleRow] = None
        self._auto_curve_row: Optional[ToggleRow] = None
        self._auto_pending = False
        self._build()
        self._refresh_user_presets()
        self._refresh_auto_curve_row()
        self._load_curve()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)

    # -- construction ------------------------------------------------------
    def _build(self) -> None:
        tiles = QHBoxLayout()
        tiles.setContentsMargins(0, 0, 0, 0)
        tiles.setSpacing(14)
        fan1_ladder, fan2_ladder = self._ladders
        self.tile_fan1 = MetricTile("CPU 风扇", "fan", "#42B7FF")
        self.tile_fan2 = MetricTile("GPU 风扇", "fan", "#42B7FF")
        self.tile_fan3 = MetricTile("辅助风扇", "fan", "#42B7FF")
        self.tile_mode = MetricTile("当前模式", "performance", "#A78BFA")
        tiles.addWidget(self.tile_fan1, 1)
        tiles.addWidget(self.tile_fan2, 1)
        tiles.addWidget(self.tile_fan3, 1)
        tiles.addWidget(self.tile_mode, 1)
        self.root.addLayout(tiles)

        main = QHBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(16)

        curve_card, curve_layout = self.card(margins=(20, 18, 20, 16), spacing=8)
        curve_layout.addLayout(
            self.card_header(
                "风扇曲线",
                "拖动节点调整等级 · 这张表同时作用于所有风扇",
                right=StatusChip("10 点等级表", color="#42B7FF"),
            )
        )
        self.editor = FanCurveEditor(
            levels=self._loaded_levels, ladders=self._ladders
        )
        self.editor.levelsChanged.connect(self._on_levels_changed)
        curve_layout.addWidget(self.editor, 1)
        self.curve_note = make_label("", "small")
        self.curve_note.setWordWrap(True)
        curve_layout.addWidget(self.curve_note)
        main.addWidget(curve_card, 3)

        control_card, control_layout = self.card(margins=(20, 18, 20, 18), spacing=10)
        control_layout.addLayout(self.card_header("曲线控制", "预设不会直接写入，点击「应用曲线」后生效"))

        preset_grid = QGridLayout()
        preset_grid.setContentsMargins(0, 0, 0, 0)
        preset_grid.setHorizontalSpacing(8)
        preset_grid.setVerticalSpacing(8)
        for index, name in enumerate(PRESETS):
            button = QPushButton(name)
            button.setObjectName("PillButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, n=name: self._apply_preset(n))
            preset_grid.addWidget(button, index // 3, index % 3)
        control_layout.addLayout(preset_grid)

        user_header = QHBoxLayout()
        user_header.setContentsMargins(0, 2, 0, 0)
        user_header.setSpacing(8)
        user_header.addWidget(make_label("我的预设", "small"))
        user_header.addStretch(1)
        self.save_preset_button = QPushButton("＋ 保存当前")
        self.save_preset_button.setObjectName("PillButton")
        self.save_preset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_preset_button.clicked.connect(self._on_save_preset)
        user_header.addWidget(self.save_preset_button)
        control_layout.addLayout(user_header)
        self.user_presets_grid = QGridLayout()
        self.user_presets_grid.setContentsMargins(0, 0, 0, 0)
        self.user_presets_grid.setHorizontalSpacing(8)
        self.user_presets_grid.setVerticalSpacing(8)
        control_layout.addLayout(self.user_presets_grid)
        self.user_presets_empty = make_label(
            "还没有自定义预设。点击「保存当前」把当前曲线存为预设。", "tiny"
        )
        self.user_presets_empty.setWordWrap(True)
        control_layout.addWidget(self.user_presets_empty)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(0, 4, 0, 0)
        button_row.setSpacing(8)
        self.apply_button = QPushButton("应用曲线")
        self.apply_button.setObjectName("PrimaryButton")
        self.apply_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.apply_button.clicked.connect(self._on_apply_clicked)
        button_row.addWidget(self.apply_button)
        self.read_button = QPushButton("读取当前")
        self.read_button.setObjectName("GhostButton")
        self.read_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.read_button.clicked.connect(self._on_read_clicked)
        button_row.addWidget(self.read_button)
        button_row.addStretch(1)
        control_layout.addLayout(button_row)

        divider = QWidget()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: rgba(255,255,255,0.06);")
        control_layout.addWidget(divider)

        self._fullspeed_row = ToggleRow(
            "风扇全速",
            "绕过曲线，直接请求 EC 最高转速（仅自定义模式 + 电源）",
            icon_name="fan",
        )
        self._fullspeed_row.toggled.connect(self._on_fullspeed_toggled)
        control_layout.addWidget(self._fullspeed_row)

        self._auto_curve_row = ToggleRow(
            "进入自定义后自动应用曲线",
            "仅本应用运行时生效：切换到自定义模式并接通电源约 2.6 秒后，"
            "写入下面保存的自动曲线。",
            icon_name="refresh",
        )
        self._auto_curve_row.toggled.connect(self._on_auto_curve_toggled)
        control_layout.addWidget(self._auto_curve_row)

        self.hint_label = make_label(
            "说明：本机使用固件的 1–10 等级表，温度轴由 EC 固定；"
            "进入自定义模式后约 1 秒，EC 会把曲线抬到模式默认值，写入前会等待约 2.6 秒。"
            "风扇全速与高等级会增加噪音和功耗。",
            "small",
        )
        self.hint_label.setWordWrap(True)
        control_layout.addWidget(self.hint_label)
        control_layout.addStretch(1)
        main.addWidget(control_card, 2)
        self.root.addLayout(main)
        self.root.addStretch(1)

    # -- user preset library ----------------------------------------------
    def _refresh_user_presets(self) -> None:
        while self.user_presets_grid.count():
            item = self.user_presets_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        try:
            presets = self.ctrl.presets.fan_presets()
        except Exception as exc:  # noqa: BLE001
            presets = {}
            self.ctrl.error(exc)
        for index, (name, levels) in enumerate(presets.items()):
            button = QPushButton(name)
            button.setObjectName("PillButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip("点击载入到编辑器；右键可删除")
            button.clicked.connect(
                lambda checked=False, lv=levels: self._load_user_preset(lv)
            )
            button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            button.customContextMenuRequested.connect(
                lambda pos, n=name, b=button: self._show_user_preset_menu(b, pos, n)
            )
            self.user_presets_grid.addWidget(button, index // 3, index % 3)
        self.user_presets_empty.setVisible(not presets)

    def _load_user_preset(self, levels: List[int]) -> None:
        if self._busy:
            return
        self.editor.set_levels(levels, emit=True)
        self.curve_note.setText("已载入用户预设，点击「应用曲线」写入硬件。")

    def _show_user_preset_menu(self, button: QPushButton, pos, name: str) -> None:
        menu = QMenu(self)
        delete_action = menu.addAction("删除预设")
        delete_action.triggered.connect(lambda: self._delete_user_preset(name))
        menu.exec(button.mapToGlobal(pos))

    def _on_save_preset(self) -> None:
        name = TextPromptDialog.ask(
            self,
            "保存风扇预设",
            "当前 10 点曲线会保存为用户预设；之后可在「我的预设」中一键载入。",
            placeholder="例如：夜间静音",
        )
        if not name:
            return
        if name in PRESETS:
            self.ctrl.notify("与内置预设同名，请换一个名称", "error")
            return
        try:
            existing = self.ctrl.presets.fan_presets()
            if name in existing and not ConfirmDialog.ask(
                self,
                "覆盖预设？",
                f"用户预设「{name}」已存在，是否用当前曲线覆盖？",
                confirm_text="覆盖",
            ):
                return
            self.ctrl.presets.save_fan_preset(name, self.editor.levels())
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            return
        self._refresh_user_presets()
        self.ctrl.notify(f"已保存用户预设「{name}」", "success")

    def _delete_user_preset(self, name: str) -> None:
        if not ConfirmDialog.ask(
            self,
            "删除风扇预设？",
            f"确定删除用户预设「{name}」吗？",
            confirm_text="删除",
            danger=True,
            icon_name="trash",
        ):
            return
        try:
            self.ctrl.presets.delete_fan_preset(name)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            return
        self._refresh_user_presets()
        self.ctrl.notify(f"已删除用户预设「{name}」", "success")

    # -- custom-mode auto curve -------------------------------------------
    def _refresh_auto_curve_row(self) -> None:
        if self._auto_curve_row is None:
            return
        self._auto_curve_row.set_value(
            self.ctrl.ui.get_auto_custom_curve() is not None
        )

    def _on_auto_curve_toggled(self, checked: bool) -> None:
        try:
            if checked:
                self.ctrl.ui.set_auto_custom_curve(self.editor.levels())
            else:
                self.ctrl.ui.set_auto_custom_curve(None)
        except Exception as exc:  # noqa: BLE001
            self.ctrl.error(exc)
            self._refresh_auto_curve_row()
            return
        self._refresh_auto_curve_row()
        if checked:
            self.ctrl.notify(
                "已把当前曲线设为自动曲线：进入自定义模式后约 2.6 秒应用",
                "success",
            )
        else:
            self.ctrl.notify("已关闭自定义模式自动应用曲线", "success")

    def _schedule_auto_curve(self) -> None:
        if self._auto_pending:
            return
        if self.ctrl.ui.get_auto_custom_curve() is None:
            return
        if self._busy or self._dirty:
            if self._dirty:
                self.curve_note.setText("检测到未应用的编辑，本次不自动应用保存的曲线。")
            return
        self._auto_pending = True
        self.curve_note.setText("已进入自定义模式，约 2.6 秒后自动应用保存的曲线…")
        QTimer.singleShot(2600, self._apply_auto_curve)

    def _apply_auto_curve(self) -> None:
        self._auto_pending = False
        curve = self.ctrl.ui.get_auto_custom_curve()
        if not curve or self._busy:
            return
        if self.backend.get_mode() != "custom" or not self.backend.is_on_ac():
            return
        if self._dirty:
            return
        self._set_busy(True)
        try:
            self.backend.write_fan_curve(curve)
        except BackendError as exc:
            self.ctrl.error(exc)
            self._set_busy(False)
            return
        levels_now, _initialized = self.backend.read_fan_curve()
        if levels_now:
            self._loaded_levels = list(levels_now)
            self.editor.set_levels(levels_now)
            self._dirty = False
        self._set_busy(False)
        self.curve_note.setText("已自动应用进入自定义模式时保存的曲线。")
        self.ctrl.notify("已自动应用自定义风扇曲线", "success")

    # -- curve helpers -----------------------------------------------------
    def _load_curve(self) -> None:
        levels, initialized = self.backend.read_fan_curve()
        if not levels:
            levels = list(FAN_DEFAULT_CURVE)
            self._loaded_levels = list(levels)
            self.editor.set_levels(levels)
            self.editor.set_editable(False)
            self.curve_note.setText("当前内核模块未提供可写的风扇曲线接口。")
            self._dirty = False
            self._update_buttons()
            return
        self._loaded_levels = list(levels)
        self.editor.set_editable(True)
        self.editor.set_levels(levels)
        self._dirty = False
        if initialized:
            self.curve_note.setText("已从硬件读取当前风扇曲线。")
        else:
            self.curve_note.setText("固件中的曲线尚未初始化，当前显示默认曲线；点击「应用曲线」后会写入。")
        self._update_buttons()

    def _apply_preset(self, name: str) -> None:
        levels = PRESETS.get(name)
        if not levels:
            return
        self.editor.set_levels(levels, emit=True)

    def _on_levels_changed(self, levels: List[int]) -> None:
        self._dirty = list(levels) != self._loaded_levels
        self.curve_note.setText(
            "有未应用的更改。" if self._dirty else "与当前硬件曲线一致。"
        )

    def _on_read_clicked(self) -> None:
        if self._busy:
            return
        self._load_curve()

    def _update_buttons(self) -> None:
        if not hasattr(self, "apply_button"):
            return
        can_apply = self._on_ac and not self._busy
        self.apply_button.setEnabled(can_apply)
        self.read_button.setEnabled(not self._busy)
        self.apply_button.setToolTip("" if self._on_ac else "需要连接电源适配器")
        if self._busy:
            self.apply_button.setText("正在写入…")
        else:
            self.apply_button.setText("应用曲线")
        if self._fullspeed_row is not None:
            enabled = bool(self._profile == "custom" and self._on_ac and not self._busy)
            self._fullspeed_row.set_value(
                self.ctrl.last_sample.get("features", {}).get("fan_full_speed")
                if self.ctrl.last_sample
                else None,
                enabled=enabled,
                tooltip=None if enabled else "需要自定义模式和电源适配器",
            )

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_buttons()

    def _on_apply_clicked(self) -> None:
        if self._busy:
            return
        if not self.backend.is_on_ac():
            self.ctrl.notify("应用风扇曲线需要连接电源适配器", "error")
            return
        profile = self.backend.get_mode()
        if profile != "custom":
            ok = ConfirmDialog.ask(
                self,
                "切换到自定义模式？",
                "风扇曲线只在自定义模式下由 EC 应用。\n\n"
                "将切换到自定义模式，等待约 2.6 秒后写入曲线。此过程需要连接电源适配器。",
                confirm_text="切换并应用",
                icon_name="fan",
            )
            if not ok:
                return
            try:
                self.backend.set_mode("custom")
            except BackendError as exc:
                self.ctrl.error(exc)
                return
            self._profile = "custom"
            self._set_busy(True)
            self.curve_note.setText("已进入自定义模式，等待 EC 稳定后写入曲线…")
            QTimer.singleShot(2600, self._write_curve_now)
            return
        self._set_busy(True)
        QTimer.singleShot(80, self._write_curve_now)

    def _write_curve_now(self) -> None:
        levels = self.editor.levels()
        try:
            self.backend.write_fan_curve(levels)
        except BackendError as exc:
            self.ctrl.error(exc)
            self._set_busy(False)
            self.curve_note.setText("写入失败，请检查模式、电源连接或固件状态。")
            return
        levels_now, initialized = self.backend.read_fan_curve()
        if levels_now:
            self._loaded_levels = list(levels_now)
            self.editor.set_levels(levels_now)
            self._dirty = False
        self._set_busy(False)
        self.curve_note.setText("曲线已写入并回读验证。")
        self.ctrl.notify("风扇曲线已应用", "success")

    def _on_fullspeed_toggled(self, checked: bool) -> None:
        if self._fullspeed_row is None:
            return
        if not (self.backend.get_mode() == "custom" and self.backend.is_on_ac()):
            self.ctrl.notify("风扇全速需要自定义模式和电源适配器", "error")
            self._fullspeed_row.set_value(
                (self.ctrl.last_sample or {}).get("features", {}).get("fan_full_speed"),
                enabled=False,
                tooltip="需要自定义模式和电源适配器",
            )
            return
        try:
            self.backend.set_bool("fan_full_speed", checked)
        except BackendError as exc:
            self.ctrl.error(exc)
            self._fullspeed_row.set_value(
                (self.ctrl.last_sample or {}).get("features", {}).get("fan_full_speed"),
                enabled=True,
            )
            return
        self.ctrl.notify("已开启风扇全速" if checked else "已关闭风扇全速", "success")

    # -- live updates ------------------------------------------------------
    def on_sample(self, sample: dict) -> None:
        fan1, fan2, fan3 = sample.get("fan1"), sample.get("fan2"), sample.get("fan3")
        fan1_ladder, fan2_ladder = self._ladders
        sub1 = f"最高 {fan1_ladder[-1]} RPM" if fan1_ladder else "CPU 散热"
        sub2 = f"最高 {fan2_ladder[-1]} RPM" if fan2_ladder else "GPU 散热"
        self.tile_fan1.set_value(f"{fan1} RPM" if fan1 is not None else "—", sub1)
        self.tile_fan2.set_value(f"{fan2} RPM" if fan2 is not None else "—", sub2)
        self.tile_fan3.set_value(f"{fan3} RPM" if fan3 is not None else "—", "辅助散热")
        previous_profile = self._profile
        profile = sample.get("profile")
        self._profile = profile
        self._on_ac = bool(sample.get("on_ac"))
        self.tile_mode.set_value(
            MODE_LABELS.get(profile, profile or "—"),
            "自定义模式：曲线可写入" if profile == "custom" else "曲线需自定义模式",
        )
        if self._fullspeed_row is not None:
            enabled = bool(profile == "custom" and self._on_ac and not self._busy)
            self._fullspeed_row.set_value(
                sample.get("features", {}).get("fan_full_speed"),
                enabled=enabled,
                tooltip=None if enabled else "需要自定义模式和电源适配器",
            )
        if (
            profile == "custom"
            and previous_profile != "custom"
            and self._on_ac
        ):
            self._schedule_auto_curve()
        self._update_buttons()


__all__ = ["FanPage"]
