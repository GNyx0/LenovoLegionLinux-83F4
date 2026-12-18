# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=too-many-statements

"""Resource monitor: live metrics and rolling charts."""

from __future__ import annotations

import csv
import os
from datetime import datetime
from typing import Dict, List, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QPushButton

from ..charts import TimeSeriesChart
from ..widgets import MetricTile, StatusChip, make_label
from .base import BasePage, legend_chip


class MonitorPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self._recording = False
        self._records: List[Dict[str, object]] = []
        self._last_export: Optional[str] = None
        self._build()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)

    def _build(self) -> None:
        record_card, record_layout = self.card(margins=(20, 12, 20, 12), spacing=8)
        record_layout.addLayout(
            self.card_header(
                "记录与导出",
                "按当前采样间隔记录实时数据，停止后导出 UTF-8 CSV 到用户主目录",
            )
        )
        record_row = QHBoxLayout()
        record_row.setContentsMargins(0, 0, 0, 0)
        record_row.setSpacing(10)
        self.record_chip = StatusChip("未记录", color="#8791A5")
        record_row.addWidget(self.record_chip)
        self.record_status = make_label(
            "点击「开始记录」后，每个采样点都会写入内存；停止时保存为 CSV。",
            "small",
        )
        self.record_status.setWordWrap(True)
        record_row.addWidget(self.record_status, 1)
        self.start_record_button = QPushButton("开始记录")
        self.start_record_button.setObjectName("GhostButton")
        self.start_record_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_record_button.clicked.connect(self._start_recording)
        record_row.addWidget(self.start_record_button)
        self.stop_record_button = QPushButton("停止并导出 CSV")
        self.stop_record_button.setObjectName("PrimaryButton")
        self.stop_record_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_record_button.clicked.connect(self._stop_and_export)
        record_row.addWidget(self.stop_record_button)
        record_layout.addLayout(record_row)
        self.root.addWidget(record_card)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        self.cpu_temp_tile = MetricTile("CPU 温度", "temp", "#42B7FF")
        self.gpu_temp_tile = MetricTile("GPU 温度", "temp", "#FF8A5C")
        self.cpu_usage_tile = MetricTile("CPU 占用", "performance", "#42B7FF")
        self.gpu_usage_tile = MetricTile("GPU 占用", "gpu", "#B096FF")
        self.cpu_power_tile = MetricTile("CPU 功耗", "bolt", "#FFB454")
        self.gpu_power_tile = MetricTile("GPU 功耗", "bolt", "#39D98A")
        self.cpu_freq_tile = MetricTile("CPU 频率", "performance", "#42B7FF")
        self.gpu_freq_tile = MetricTile("GPU 频率", "gpu", "#B096FF")
        row1 = [
            self.cpu_temp_tile,
            self.gpu_temp_tile,
            self.cpu_usage_tile,
            self.gpu_usage_tile,
        ]
        row2 = [
            self.cpu_power_tile,
            self.gpu_power_tile,
            self.cpu_freq_tile,
            self.gpu_freq_tile,
        ]
        for col, tile in enumerate(row1):
            grid.addWidget(tile, 0, col)
        for col, tile in enumerate(row2):
            grid.addWidget(tile, 1, col)
        self.root.addLayout(grid)

        charts = QHBoxLayout()
        charts.setContentsMargins(0, 0, 0, 0)
        charts.setSpacing(16)

        temp_card, temp_layout = self.card(margins=(20, 18, 20, 14), spacing=6)
        temp_card.setMinimumHeight(300)
        temp_header = self.card_header("温度趋势", "最近 60 秒 · 实时滚动")
        temp_header.addWidget(legend_chip("CPU", "#42B7FF"))
        temp_header.addWidget(legend_chip("GPU", "#FF6B9A"))
        temp_layout.addLayout(temp_header)
        self.temp_chart = TimeSeriesChart(
            [
                {"key": "cpu_temp", "name": "CPU", "color": "#42B7FF"},
                {"key": "gpu_temp", "name": "GPU", "color": "#FF6B9A"},
            ],
            unit="°C",
            compact=False,
        )
        self.temp_chart.setMinimumHeight(220)
        temp_layout.addWidget(self.temp_chart, 1)
        charts.addWidget(temp_card, 2)

        fan_card, fan_layout = self.card(margins=(20, 18, 20, 14), spacing=6)
        fan_card.setMinimumHeight(300)
        fan_header = self.card_header("风扇趋势", "最近 60 秒 · RPM")
        fan_header.addWidget(legend_chip("风扇 1", "#42B7FF"))
        fan_header.addWidget(legend_chip("风扇 2", "#FF6B9A"))
        fan_header.addWidget(legend_chip("风扇 3", "#B096FF"))
        fan_layout.addLayout(fan_header)
        self.fan_chart = TimeSeriesChart(
            [
                {"key": "fan1", "name": "风扇 1", "color": "#42B7FF"},
                {"key": "fan2", "name": "风扇 2", "color": "#FF6B9A"},
                {"key": "fan3", "name": "风扇 3", "color": "#B096FF"},
            ],
            unit="RPM",
            compact=False,
        )
        self.fan_chart.setMinimumHeight(220)
        fan_layout.addWidget(self.fan_chart, 1)
        charts.addWidget(fan_card, 2)
        self.root.addLayout(charts)
        self.root.addStretch(1)

        self._update_record_ui()

    # -- recording / export ------------------------------------------------
    def _start_recording(self) -> None:
        if self._recording:
            return
        self._recording = True
        self._records = []
        self._last_export = None
        self.record_status.setText("正在记录：请保持本应用运行；停止后会自动导出 CSV。")
        self._update_record_ui()

    def _stop_and_export(self) -> None:
        if not self._recording:
            return
        self._recording = False
        count = len(self._records)
        try:
            path = self._export_csv()
        except OSError as exc:
            self._records = []
            self._last_export = None
            self.record_status.setText(f"导出失败：{exc}")
            self.ctrl.notify(f"CSV 导出失败：{exc}", "error")
            self._update_record_ui()
            return
        self._records = []
        self._last_export = path
        self.record_status.setText(f"已导出 {count} 条记录：{path}")
        self.ctrl.notify(f"已导出 {count} 条监控记录：{path}", "success")
        self._update_record_ui()

    def _export_csv(self) -> str:
        session = self.backend.session_user()
        directory = session[2] if session else "/tmp"
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.join(directory, f"legion-control-monitor-{stamp}.csv")
        header = [
            "timestamp",
            "profile",
            "ac_online",
            "charge_mode",
            "cpu_temp_c",
            "gpu_temp_c",
            "cpu_usage_pct",
            "gpu_usage_pct",
            "cpu_power_w",
            "gpu_power_w",
            "cpu_freq_mhz",
            "gpu_clock_mhz",
            "fan1_rpm",
            "fan2_rpm",
            "fan3_rpm",
            "battery_percent",
        ]
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=header, extrasaction="ignore")
            writer.writeheader()
            for record in self._records:
                writer.writerow(record)
        if session:
            try:
                os.chown(path, session[1], -1)
            except OSError:
                pass
        return path

    def _update_record_ui(self) -> None:
        if not hasattr(self, "start_record_button"):
            return
        self.start_record_button.setEnabled(not self._recording)
        self.stop_record_button.setEnabled(self._recording)
        if self._recording:
            self.record_chip.set_status(
                f"记录中 · {len(self._records)} 条", color="#FF6B9A"
            )
        elif self._last_export:
            self.record_chip.set_status("已导出", color="#39D98A")
        else:
            self.record_chip.set_status("未记录", color="#8791A5")

    def _record_sample(self, sample: dict) -> None:
        timestamp = sample.get("timestamp")
        if isinstance(timestamp, (int, float)):
            iso = datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="seconds")
        else:
            iso = datetime.now().astimezone().isoformat(timespec="seconds")
        battery = sample.get("battery") or {}
        percent = battery.get("capacity")
        self._records.append(
            {
                "timestamp": iso,
                "profile": sample.get("profile") or "",
                "ac_online": sample.get("on_ac"),
                "charge_mode": sample.get("charge_mode") or "",
                "cpu_temp_c": sample.get("cpu_temp"),
                "gpu_temp_c": sample.get("gpu_temp"),
                "cpu_usage_pct": sample.get("cpu_usage"),
                "gpu_usage_pct": sample.get("gpu_usage"),
                "cpu_power_w": sample.get("cpu_power"),
                "gpu_power_w": sample.get("gpu_power"),
                "cpu_freq_mhz": sample.get("cpu_freq_mhz"),
                "gpu_clock_mhz": sample.get("gpu_clock_mhz"),
                "fan1_rpm": sample.get("fan1"),
                "fan2_rpm": sample.get("fan2"),
                "fan3_rpm": sample.get("fan3"),
                "battery_percent": percent,
            }
        )

    def on_sample(self, sample: dict) -> None:
        if self._recording:
            self._record_sample(sample)
            self._update_record_ui()
        cpu_temp = sample.get("cpu_temp")
        gpu_temp = sample.get("gpu_temp")
        self.cpu_temp_tile.set_value(
            f"{cpu_temp:.1f} °C" if cpu_temp is not None else "—", "LLL hwmon"
        )
        self.gpu_temp_tile.set_value(
            f"{gpu_temp:.1f} °C" if gpu_temp is not None else "—", "LLL hwmon"
        )
        cpu_usage = sample.get("cpu_usage")
        self.cpu_usage_tile.set_value(
            f"{cpu_usage:.0f}%" if cpu_usage is not None else "—", "全部逻辑核心"
        )
        gpu_usage = sample.get("gpu_usage")
        self.gpu_usage_tile.set_value(
            f"{gpu_usage:.0f}%" if gpu_usage is not None else "—", "NVIDIA GPU"
        )
        cpu_power = sample.get("cpu_power")
        self.cpu_power_tile.set_value(
            f"{cpu_power:.1f} W" if cpu_power is not None else "—", "RAPL 估算"
        )
        gpu_power = sample.get("gpu_power")
        self.gpu_power_tile.set_value(
            f"{gpu_power:.1f} W" if gpu_power is not None else "—", "NVIDIA 驱动读数"
        )
        cpu_mhz = sample.get("cpu_freq_mhz")
        self.cpu_freq_tile.set_value(
            f"{cpu_mhz / 1000:.2f} GHz" if cpu_mhz else "—", "平均当前频率"
        )
        gpu_mhz = sample.get("gpu_clock_mhz")
        self.gpu_freq_tile.set_value(
            f"{gpu_mhz / 1000:.2f} GHz" if gpu_mhz else "—", "NVIDIA 当前频率"
        )

        temp_data = self.ctrl.history_series(["cpu_temp", "gpu_temp"])
        self.temp_chart.set_data(temp_data)
        fan_data = self.ctrl.history_series(["fan1", "fan2", "fan3"])
        self.fan_chart.set_data(fan_data)


__all__ = ["MonitorPage"]
