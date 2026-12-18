# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

"""Qt controller bridging the backend sampler and the pages."""

from __future__ import annotations

import time
from collections import deque
from typing import Deque, Dict, List, Optional

from PyQt6.QtCore import QObject, pyqtSignal

from .backend import BackendError, LegionBackend, TelemetryWorker
from .storage import PresetStore, UiSettings

HISTORY_KEYS = (
    "cpu_temp",
    "gpu_temp",
    "fan1",
    "fan2",
    "fan3",
    "cpu_usage",
    "gpu_usage",
    "cpu_power",
    "gpu_power",
    "cpu_freq_mhz",
    "gpu_clock_mhz",
)


class Controller(QObject):
    sampled = pyqtSignal(dict)
    toast = pyqtSignal(str, str)  # message, kind: info / success / error

    def __init__(self, backend: LegionBackend, parent=None) -> None:
        super().__init__(parent)
        self.backend = backend
        self.ui = UiSettings()
        self.presets = PresetStore()
        self.last_sample: Dict = {}
        self.history: Dict[str, Deque[Optional[float]]] = {
            key: deque(maxlen=60) for key in HISTORY_KEYS
        }
        self._last_worker_error = 0.0
        self.worker = TelemetryWorker(backend, self)
        self.worker.sampled.connect(self._on_sample)
        self.worker.failed.connect(self._on_worker_failed)
        self.worker.start()

    def _on_sample(self, sample: dict) -> None:
        self.last_sample = sample
        for key, buffer in self.history.items():
            value = sample.get(key)
            if isinstance(value, (int, float)):
                buffer.append(float(value))
            else:
                buffer.append(None)
        self.sampled.emit(sample)

    def _on_worker_failed(self, message: str) -> None:
        now = time.monotonic()
        if now - self._last_worker_error > 20:
            self._last_worker_error = now
            self.toast.emit(f"读取传感器失败：{message}", "error")

    def history_series(self, keys: Optional[List[str]] = None) -> Dict[str, List[Optional[float]]]:
        selected = keys or list(HISTORY_KEYS)
        return {key: list(self.history.get(key, [])) for key in selected}

    def notify(self, text: str, kind: str = "info") -> None:
        self.toast.emit(text, kind)

    def error(self, exc: Exception) -> None:
        self.toast.emit(str(exc), "error")

    def set_mode(self, mode: str, quiet: bool = False) -> bool:
        try:
            self.backend.set_mode(mode)
        except BackendError as exc:
            self.error(exc)
            return False
        if not quiet:
            from .backend import MODE_LABELS

            self.notify(f"已切换到「{MODE_LABELS.get(mode, mode)}」模式", "success")
        return True

    def set_bool(self, name: str, value: bool, success: str) -> bool:
        try:
            self.backend.set_bool(name, value)
        except BackendError as exc:
            self.error(exc)
            return False
        self.notify(success, "success")
        return True

    def set_charge_mode(self, mode: str) -> bool:
        try:
            self.backend.set_charge_mode(mode)
        except BackendError as exc:
            self.error(exc)
            return False
        self.notify(
            {
                "standard": "已切换到常规充电",
                "rapid": "已启用快充",
                "conservation": "已启用电池养护",
            }.get(mode, "充电模式已更新"),
            "success",
        )
        return True

    def set_interval(self, seconds: float) -> None:
        self.worker.set_interval(seconds)

    def shutdown(self) -> None:
        self.worker.stop()
        self.worker.wait(1800)
