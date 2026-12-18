"""Resource monitor: live metrics and rolling charts."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtWidgets import QGridLayout, QHBoxLayout

from ..charts import TimeSeriesChart
from ..widgets import MetricTile
from .base import BasePage, legend_chip


class MonitorPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self._build()
        if self.ctrl.last_sample:
            self.on_sample(self.ctrl.last_sample)

    def _build(self) -> None:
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
        temp_header = self.card_header("温度趋势", "最近 60 秒 · 每秒刷新")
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

    def on_sample(self, sample: dict) -> None:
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
