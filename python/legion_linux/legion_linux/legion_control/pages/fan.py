"""Fan page: live RPM, curve editor, presets and full-speed control."""

from __future__ import annotations

from typing import Dict, List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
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
        self._profile: Optional[str] = None
        self._fullspeed_row: Optional[ToggleRow] = None
        self._build()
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
        self._update_buttons()


__all__ = ["FanPage"]
