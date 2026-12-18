# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

"""Small JSON-backed stores for presets and UI preferences."""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Dict, List, Optional

from .backend import FAN_LEVEL_MAX, FAN_MIN_LEVELS, POWER_TUNING_SPECS

CONFIG_DIR = "/etc/legion-83f4"


class JsonFile:
    def __init__(self, filename: str, default: Optional[Dict[str, Any]] = None) -> None:
        self.path = os.path.join(CONFIG_DIR, filename)
        self._default = default or {}
        self._data: Optional[Dict[str, Any]] = None

    def load(self) -> Dict[str, Any]:
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if not isinstance(data, dict):
                raise ValueError("not an object")
            self._data = data
        except (OSError, ValueError):
            self._data = json.loads(json.dumps(self._default))
        return self._data

    def data(self) -> Dict[str, Any]:
        return self._data if self._data is not None else self.load()

    def save(self) -> None:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".legion-control-", dir=CONFIG_DIR)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self._data if self._data is not None else self._default, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, self.path)
        finally:
            try:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
            except OSError:
                pass

    def get(self, key: str, default: Any = None) -> Any:
        return self.data().get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.data()[key] = value
        self.save()


def _valid_fan_levels(levels: Any) -> bool:
    if not isinstance(levels, list) or len(levels) != 10:
        return False
    for index, level in enumerate(levels):
        if not isinstance(level, int) or isinstance(level, bool):
            return False
        minimum = FAN_MIN_LEVELS[index] if index < len(FAN_MIN_LEVELS) else 1
        if level < minimum or level > FAN_LEVEL_MAX:
            return False
    return True


def _clean_name(name: str) -> str:
    name = (name or "").strip()
    if not name:
        raise ValueError("预设名称不能为空")
    if len(name) > 24:
        raise ValueError("预设名称不能超过 24 个字符")
    if any(ord(ch) < 32 for ch in name):
        raise ValueError("预设名称包含非法字符")
    return name


class PresetStore:
    """User-defined fan curves and custom-tuning presets.

    Built-in presets stay in the UI code; only user presets are written here.
    """

    def __init__(self) -> None:
        self._store = JsonFile("presets.json", {"fan": {}, "tuning": {}})

    # -- fan curves --------------------------------------------------------
    def fan_presets(self) -> Dict[str, List[int]]:
        raw = self._store.get("fan", {})
        result: Dict[str, List[int]] = {}
        if isinstance(raw, dict):
            for name, levels in raw.items():
                if isinstance(name, str) and _valid_fan_levels(levels):
                    result[name] = list(levels)
        return result

    def save_fan_preset(self, name: str, levels: List[int]) -> None:
        clean = _clean_name(name)
        values = [int(v) for v in levels]
        if not _valid_fan_levels(values):
            raise ValueError("风扇曲线数据无效（需要 10 个符合等级下限的整数）")
        presets = self.fan_presets()
        presets[clean] = values
        self._store.set("fan", presets)

    def delete_fan_preset(self, name: str) -> None:
        presets = self.fan_presets()
        if name in presets:
            del presets[name]
            self._store.set("fan", presets)

    # -- custom tuning -----------------------------------------------------
    def tuning_presets(self) -> Dict[str, Dict[str, int]]:
        raw = self._store.get("tuning", {})
        result: Dict[str, Dict[str, int]] = {}
        if isinstance(raw, dict):
            for name, values in raw.items():
                if not isinstance(name, str) or not isinstance(values, dict):
                    continue
                cleaned: Dict[str, int] = {}
                for key, value in values.items():
                    if not isinstance(key, str) or not isinstance(value, int) or isinstance(value, bool):
                        continue
                    cleaned[key] = value
                if cleaned:
                    result[name] = cleaned
        return result

    def save_tuning_preset(self, name: str, values: Dict[str, int]) -> None:
        clean = _clean_name(name)
        allowed = {spec[0] for spec in POWER_TUNING_SPECS}
        cleaned = {key: int(value) for key, value in values.items() if key in allowed}
        if not cleaned:
            raise ValueError("没有可保存的调校参数")
        presets = self.tuning_presets()
        presets[clean] = cleaned
        self._store.set("tuning", presets)

    def delete_tuning_preset(self, name: str) -> None:
        presets = self.tuning_presets()
        if name in presets:
            del presets[name]
            self._store.set("tuning", presets)


class UiSettings:
    def __init__(self) -> None:
        self._store = JsonFile("ui.json", {})

    def get_last_page(self, default: str = "dashboard") -> str:
        value = self._store.get("last_page", default)
        return value if isinstance(value, str) else default

    def set_last_page(self, page: str) -> None:
        self._store.set("last_page", page)

    def get_geometry(self) -> Optional[str]:
        value = self._store.get("geometry")
        return value if isinstance(value, str) else None

    def set_geometry(self, value: Optional[str]) -> None:
        self._store.set("geometry", value)

    def get_refresh_interval(self) -> float:
        value = self._store.get("refresh_interval", 1.0)
        try:
            value = float(value)
        except (TypeError, ValueError):
            return 1.0
        return max(0.5, min(10.0, value))

    def set_refresh_interval(self, seconds: float) -> None:
        self._store.set("refresh_interval", float(seconds))

    def get_auto_custom_curve(self) -> Optional[List[int]]:
        value = self._store.get("auto_custom_curve")
        if _valid_fan_levels(value):
            return list(value)
        return None

    def set_auto_custom_curve(self, levels: Optional[List[int]]) -> None:
        if levels is None:
            self._store.set("auto_custom_curve", None)
        else:
            values = [int(v) for v in levels]
            if not _valid_fan_levels(values):
                raise ValueError("自动应用的风扇曲线数据无效")
            self._store.set("auto_custom_curve", values)
