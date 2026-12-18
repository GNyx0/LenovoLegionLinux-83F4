# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=too-many-branches,too-many-statements,too-many-lines,broad-exception-caught

"""Hardware/backend layer for the modern Legion Control application.

The module intentionally talks to the same sysfs/firmware interfaces used by
LenovoLegionLinux (LLL) and the kernel's lenovo-wmi-other driver.  It is
tailored to the Lenovo Legion Y9000P IAX10 (83F4, Q7CN37WW) but keeps the
lookup logic generic enough to fail gracefully if an attribute is missing.
"""

from __future__ import annotations

import glob
import json
import os
import platform
import pwd
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import QThread, pyqtSignal

APP_VERSION = "1.0.1"

# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

SUPPORTED_MODES = ("low-power", "balanced", "performance", "max-power", "custom")
MODE_LABELS = {
    "low-power": "安静",
    "balanced": "均衡",
    "performance": "野兽",
    "max-power": "超能",
    "custom": "自定义",
}
MODE_DESCRIPTIONS = {
    "low-power": "功耗与风扇最克制，适合电池供电和安静办公",
    "balanced": "在性能与噪音之间取得平衡",
    "performance": "解锁更高的 CPU/GPU 功耗，适合游戏和重负载",
    "max-power": "最高功耗与风扇上限，需要原装电源适配器",
    "custom": "由你决定 CPU 功耗、温度限制和风扇曲线",
}
MODE_REQUIRES_AC = {"performance", "max-power", "custom"}


class BackendError(RuntimeError):
    """User-presentable backend failure."""


class BackendUnavailable(BackendError):
    """The LLL kernel module or a required sysfs interface is missing."""


def _r(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def _r_int(path: Optional[str]) -> Optional[int]:
    value = _r(path)
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        try:
            return int(float(value))
        except ValueError:
            return None


def _r_float(path: Optional[str]) -> Optional[float]:
    value = _r(path)
    if value is None or value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _w(path: Optional[str], value: Any) -> None:
    if not path:
        raise BackendError("对应的 sysfs 属性不存在")
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(str(value))
            fh.write("\n")
    except OSError as exc:
        raise BackendError(f"写入 {path} 失败：{exc.strerror or exc}") from exc


def _parse_bool(value: Optional[str]) -> Optional[bool]:
    if value is None:
        return None
    text = value.strip().lower()
    if text in ("1", "y", "yes", "true", "on"):
        return True
    if text in ("0", "n", "no", "false", "off"):
        return False
    return None


def _exists(path: Optional[str]) -> bool:
    return bool(path) and os.path.exists(path)


def _first(paths: List[Optional[str]]) -> Optional[str]:
    for path in paths:
        if _exists(path):
            return path
    return None


def _join(base: Optional[str], *parts: str) -> Optional[str]:
    if not base:
        return None
    return os.path.join(base, *parts)


def _run(cmd: List[str], timeout: float = 2.0) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.setdefault("LC_ALL", "C")
    return subprocess.run(
        cmd, capture_output=True, text=True, timeout=timeout, env=env, check=False
    )


def _read_cpu_times() -> Tuple[int, int]:
    try:
        with open("/proc/stat", "r", encoding="utf-8") as fh:
            parts = fh.readline().split()
        values = [int(v) for v in parts[1:9]]
        idle = values[3] + (values[4] if len(values) > 4 else 0)
        total = sum(values[:8])
        return idle, total
    except (OSError, ValueError, IndexError):
        return 0, 0


def _read_meminfo() -> Dict[str, int]:
    info: Dict[str, int] = {}
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                key, rest = line.split(":", 1)
                parts = rest.strip().split()
                if parts and parts[0].isdigit():
                    info[key] = int(parts[0])
    except OSError:
        pass
    return info


def _read_cpu_frequency_mhz() -> Optional[float]:
    values: List[float] = []
    for path in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq"):
        value = _r_int(path)
        if value and value > 0:
            values.append(value / 1000.0)
    if not values:
        return None
    return sum(values) / len(values)


FAN_DEFAULT_CURVE = [1, 2, 3, 4, 5, 6, 7, 8, 8, 8]
FAN_MIN_LEVELS = [1, 1, 1, 1, 1, 1, 1, 1, 3, 5]
FAN_LEVEL_MAX = 10

# (sysfs firmware attribute, Chinese title, unit, short description)
POWER_TUNING_SPECS = [
    ("ppt_pl1_spl", "CPU 持续功耗 · PL1", "W", "长时间负载下的 CPU 稳态功耗上限"),
    ("ppt_pl2_sppt", "CPU 瞬时功耗 · PL2", "W", "短时加速阶段的 CPU 功耗上限"),
    ("ppt_cpu_cl", "CPU 交叉负载功耗", "W", "CPU 与 GPU 同时高负载时的功耗上限"),
    ("cpu_temp", "CPU 温度限制", "°C", "达到该温度后固件开始压低 CPU 频率"),
    ("gpu_temp", "GPU 温度限制", "°C", "达到该温度后固件开始压低 GPU 频率"),
    ("gpu_nv_ac_offset", "GPU 交流功耗偏移", "W", "接入电源时 GPU 的基础功耗偏移量"),
]
POWER_INFO_ATTRS = [
    ("gpu_nv_ctgp", "GPU TGP", "W"),
    ("gpu_nv_ppab", "Dynamic Boost", "W"),
    ("gpu_nv_cpu_boost", "CPU 动态加速", "W"),
    ("ppt_pl1_tau", "PL1 时间常数", "s"),
]

BOOL_FEATURES = [
    "battery_conservation",
    "rapid_charge",
    "fn_lock",
    "win_key",
    "touchpad",
    "camera",
    "usb_charging",
    "instant_boot_ac",
    "instant_boot_usb_pd",
    "flip_to_start",
    "fan_full_speed",
    "hybrid_mode",
]

# ---------------------------------------------------------------------------
# backend
# ---------------------------------------------------------------------------


class LegionBackend:
    def __init__(self) -> None:
        self.dmi_product = _r("/sys/class/dmi/id/product_name") or ""
        self.is_83f4 = self.dmi_product == "83F4"
        self.legion = self._find_legion_base()
        self.ideapad = self._find_ideapad_base()
        self.hwmon = self._find_hwmon()
        self.profile_file, self.profile_choices_file = self._find_platform_profile()
        self.fw_attrs = self._find_fw_attrs()
        self.battery_dir = self._find_power_supply("Battery")
        self.ac_dir = self._find_power_supply("Mains")
        self.kbd_led = "/sys/class/leds/platform::kbd_backlight"
        self.rapl_dir = self._find_rapl_dir()
        self._bool_paths: Dict[str, Optional[str]] = {}
        self._resolve_features()
        self._cpu_last: Optional[Tuple[int, int]] = None
        self._energy_last: Optional[Tuple[int, float]] = None
        self._energy_max: Optional[int] = None
        self._static_cache: Optional[Dict[str, str]] = None
        self._hardware_details_cache: Optional[Dict[str, str]] = None
        self._gpu_static_cache: Optional[Dict[str, Any]] = None
        self._gnome_available: Optional[bool] = None

    # -- discovery ---------------------------------------------------------
    @staticmethod
    def _find_legion_base() -> Optional[str]:
        candidates = [
            "/sys/bus/platform/drivers/legion/legion",
            "/sys/module/legion_laptop/drivers/platform:legion/legion",
            "/sys/module/legion_laptop/drivers/platform:legion/PNP0C09:00",
        ]
        candidates.extend(sorted(glob.glob("/sys/bus/platform/devices/*/legion")))
        for path in candidates:
            if os.path.isdir(path) and any(
                os.path.exists(os.path.join(path, attr))
                for attr in ("powermode", "fan1_level_rpm_table", "hwmon")
            ):
                return path
        return None

    @staticmethod
    def _find_ideapad_base() -> Optional[str]:
        candidates = [
            "/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00",
            "/sys/bus/platform/devices/VPC2004:00",
            "/sys/devices/platform/VPC2004:00",
        ]
        candidates.extend(sorted(glob.glob("/sys/devices/platform/VPC2004:00")))
        candidates.extend(
            sorted(glob.glob("/sys/devices/platform/*/VPC2004:00"))
        )
        return _first(candidates)

    @staticmethod
    def _find_hwmon() -> Optional[str]:
        for base in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
            if _r(os.path.join(base, "name")) == "legion_hwmon":
                return base
        return None

    @staticmethod
    def _find_platform_profile() -> Tuple[Optional[str], Optional[str]]:
        providers = []
        for entry in sorted(glob.glob("/sys/class/platform-profile/platform-profile-*")):
            name = _r(os.path.join(entry, "name")) or ""
            profile = os.path.join(entry, "profile")
            choices = os.path.join(entry, "choices")
            if os.path.exists(profile):
                providers.append((name, profile, choices))
        for preferred in ("lenovo-wmi-gamezone", "lenovo-legion"):
            for name, profile, choices in providers:
                if name == preferred:
                    return profile, choices
        if providers:
            return providers[0][1], providers[0][2]
        acpi = "/sys/firmware/acpi/platform_profile"
        if os.path.exists(acpi):
            return acpi, "/sys/firmware/acpi/platform_profile_choices"
        return None, None

    @staticmethod
    def _find_fw_attrs() -> Optional[str]:
        for base in sorted(
            glob.glob("/sys/class/firmware-attributes/lenovo-wmi-other*/attributes")
        ):
            if os.path.exists(os.path.join(base, "ppt_pl1_spl", "current_value")):
                return base
        for base in sorted(
            glob.glob("/sys/class/firmware-attributes/lenovo-wmi-other*/attributes")
        ):
            if os.path.isdir(base):
                return base
        return None

    @staticmethod
    def _find_power_supply(kind: str) -> Optional[str]:
        matches = []
        for base in sorted(glob.glob("/sys/class/power_supply/*")):
            if _r(os.path.join(base, "type")) == kind:
                matches.append(base)
        if not matches:
            return None
        # Prefer the canonical BAT0/ADP0 names.
        for preferred in ("BAT0", "BAT1", "ADP0", "ACAD", "AC"):
            for base in matches:
                if os.path.basename(base) == preferred:
                    return base
        return matches[0]

    @staticmethod
    def _find_rapl_dir() -> Optional[str]:
        patterns = [
            "/sys/class/powercap/intel-rapl-mmio*/intel-rapl-mmio*/constraint_0_power_limit_uw",
            "/sys/class/powercap/intel-rapl-mmio*/constraint_0_power_limit_uw",
        ]
        for pattern in patterns:
            matches = sorted(glob.glob(pattern))
            if matches:
                return str(Path(matches[0]).parent)
        return None

    def _resolve_features(self) -> None:
        base = self.legion
        idea = self.ideapad
        self._bool_paths = {
            "battery_conservation": _first(
                [
                    _join(idea, "conservation_mode"),
                    _join(base, "battery_conservation"),
                ]
            ),
            "rapid_charge": _join(base, "rapidcharge"),
            "fn_lock": _first([_join(idea, "fn_lock"), _join(base, "fn_lock")]),
            "win_key": _join(base, "winkey"),
            "touchpad": _first([_join(idea, "touchpad"), _join(base, "touchpad")]),
            # On the 83F4 the camera privacy switch is a physical e-Shutter;
            # ideapad's camera_power attribute cannot toggle it in software
            # (verified with a write/readback test on this unit).
            "camera": None if self.is_83f4 else first_existing([_join(idea, "camera_power")]),
            "usb_charging": first_existing([_join(idea, "usb_charging")]),
            "instant_boot_ac": _join(base, "instant_boot_ac"),
            "instant_boot_usb_pd": _join(base, "instant_boot_usb_pd"),
            "flip_to_start": _join(base, "flip_to_start"),
            "fan_full_speed": _join(base, "fan_fullspeed"),
            "hybrid_mode": _join(base, "gsync"),
        }

    # -- convenience -------------------------------------------------------
    @property
    def module_loaded(self) -> bool:
        return self.legion is not None

    def feature_available(self, name: str) -> bool:
        return _exists(self._bool_paths.get(name))

    def available_bool_features(self) -> List[str]:
        return [name for name in BOOL_FEATURES if self.feature_available(name)]

    def _bool_path(self, name: str) -> Optional[str]:
        return self._bool_paths.get(name)

    # -- boolean features --------------------------------------------------
    def get_bool(self, name: str) -> Optional[bool]:
        path = self._bool_path(name)
        if not path:
            return None
        return _parse_bool(_r(path))

    def set_bool(self, name: str, value: bool, verify: bool = True) -> None:
        path = self._bool_path(name)
        if not path:
            raise BackendError("此功能在当前固件/驱动上不可用")

        # Battery conservation and rapid charging are mutually exclusive.
        if name == "battery_conservation" and value:
            if self.feature_available("rapid_charge") and self.get_bool("rapid_charge"):
                _w(self._bool_path("rapid_charge"), 0)
        if name == "rapid_charge" and value:
            if self.feature_available("battery_conservation") and self.get_bool("battery_conservation"):
                _w(self._bool_path("battery_conservation"), 0)

        _w(path, 1 if value else 0)
        if verify:
            after = self.get_bool(name)
            if after is None:
                raise BackendError("无法读取写入后的状态")
            if after != value:
                # Some firmware requests (notably hybrid mode) only become
                # visible after a reboot; let the caller decide how to present
                # that rather than raising here.
                if name != "hybrid_mode":
                    raise BackendError("固件未接受该设置")

    def get_charge_mode(self) -> str:
        conservation = self.get_bool("battery_conservation")
        rapid = self.get_bool("rapid_charge")
        if conservation:
            return "conservation"
        if rapid:
            return "rapid"
        return "standard"

    def set_charge_mode(self, mode: str) -> None:
        if mode not in ("standard", "rapid", "conservation"):
            raise BackendError("未知的充电模式")
        if mode == "standard":
            if self.feature_available("rapid_charge"):
                self.set_bool("rapid_charge", False)
            if self.feature_available("battery_conservation"):
                self.set_bool("battery_conservation", False)
        elif mode == "rapid":
            if not self.feature_available("rapid_charge"):
                raise BackendError("当前固件不支持快充模式")
            self.set_bool("rapid_charge", True)
        else:
            if not self.feature_available("battery_conservation"):
                raise BackendError("当前固件不支持电池养护模式")
            self.set_bool("battery_conservation", True)
        if self.get_charge_mode() != mode:
            raise BackendError("充电模式未能切换，请检查适配器与供电状态")

    # -- performance profiles ---------------------------------------------
    def get_mode_choices(self) -> List[str]:
        raw = _r(self.profile_choices_file)
        if raw:
            return [item for item in raw.split() if item in SUPPORTED_MODES]
        return []

    def get_mode(self) -> Optional[str]:
        if not self.profile_file:
            return None
        value = _r(self.profile_file)
        return value if value in SUPPORTED_MODES else value

    def set_mode(self, mode: str) -> None:
        if mode not in SUPPORTED_MODES:
            raise BackendError("未知的性能模式")
        if not self.profile_file:
            raise BackendError("平台性能模式接口不可用")
        choices = self.get_mode_choices()
        if choices and mode not in choices:
            raise BackendError("当前固件不支持该性能模式")
        if mode in MODE_REQUIRES_AC and not self.is_on_ac():
            raise BackendError("该模式需要连接电源适配器")
        _w(self.profile_file, mode)
        # The kernel normally applies this synchronously.  Poll briefly to
        # give the firmware a chance to reflect the change.
        deadline = time.monotonic() + 1.0
        after = None
        while time.monotonic() < deadline:
            after = self.get_mode()
            if after == mode:
                return
            time.sleep(0.05)
        raise BackendError("固件未能切换到该模式，请确认电源适配器已连接")

    def get_mode_defaults(self) -> Dict[str, Tuple[int, int]]:
        """Return the firmware defaults {profile: (pl1, pl2)} in watts."""
        long_defaults = self._parse_pl_defaults(
            _r(_join(self.legion, "cpu_longterm_powerlimit_defaults"))
        )
        short_defaults = self._parse_pl_defaults(
            _r(_join(self.legion, "cpu_shortterm_powerlimit_defaults"))
        )
        result: Dict[str, Tuple[int, int]] = {}
        for mode in set(long_defaults) | set(short_defaults):
            if mode in long_defaults and mode in short_defaults:
                result[mode] = (long_defaults[mode], short_defaults[mode])
        return result

    @staticmethod
    def _parse_pl_defaults(raw: Optional[str]) -> Dict[str, int]:
        if not raw:
            return {}
        result: Dict[str, int] = {}
        for item in raw.split():
            if ":" not in item:
                continue
            name, value = item.split(":", 1)
            try:
                result[name] = int(value)
            except ValueError:
                continue
        return result

    # -- RAPL --------------------------------------------------------------
    def get_rapl_limits(self) -> Tuple[Optional[float], Optional[float]]:
        if not self.rapl_dir:
            return None, None
        pl1 = _r_int(os.path.join(self.rapl_dir, "constraint_0_power_limit_uw"))
        pl2 = _r_int(os.path.join(self.rapl_dir, "constraint_1_power_limit_uw"))
        return (
            pl1 / 1e6 if pl1 is not None else None,
            pl2 / 1e6 if pl2 is not None else None,
        )

    def set_rapl_limits(self, pl1_w: float, pl2_w: float) -> None:
        if not self.rapl_dir:
            raise BackendError("RAPL 接口不可用")
        try:
            _w(os.path.join(self.rapl_dir, "constraint_0_power_limit_uw"), int(round(pl1_w * 1_000_000)))
            _w(os.path.join(self.rapl_dir, "constraint_1_power_limit_uw"), int(round(pl2_w * 1_000_000)))
        except BackendError as exc:
            raise BackendError(f"写入 RAPL 功耗限制失败：{exc}") from exc

    # -- power-sync service (legiond / thermald) ---------------------------
    @staticmethod
    def _systemctl(*args: str, timeout: float = 5.0) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["systemctl", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    @staticmethod
    def _unit_state(*args: str) -> bool:
        try:
            return subprocess.run(
                ["systemctl", *args],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            ).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    def sync_status(self) -> Dict[str, Any]:
        legiond_bin = shutil.which("legiond") or "/usr/local/bin/legiond"
        present = os.path.exists(legiond_bin)
        supported = present and self._legiond_supports_power_sync(legiond_bin)
        return {
            "installed": supported,
            "legiond_present": present,
            "power_sync_supported": supported,
            "legiond_active": self._unit_state("is-active", "--quiet", "legiond"),
            "legiond_enabled": self._unit_state("is-enabled", "--quiet", "legiond"),
            "thermald_active": self._unit_state("is-active", "--quiet", "thermald"),
            "thermald_enabled": self._unit_state("is-enabled", "--quiet", "thermald"),
        }

    @staticmethod
    def _legiond_supports_power_sync(path: str) -> bool:
        """The upstream 0.0.20 daemon lacks cpu_powerlimit_sync.

        The newer daemon carries the config key and log strings in its
        binary.  Checking for the marker prevents the UI from pretending an
        old distro legiond can synchronise RAPL.
        """
        try:
            with open(path, "rb") as handle:
                return b"cpu_powerlimit_sync" in handle.read(2_000_000)
        except OSError:
            return False

    def _power_sync_state_path(self) -> str:
        return "/etc/legion-83f4/power-sync.json"

    def _read_sync_state(self) -> Dict[str, Any]:
        try:
            return json.loads(Path(self._power_sync_state_path()).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write_sync_state(self, state: Dict[str, Any]) -> None:
        os.makedirs("/etc/legion-83f4", exist_ok=True)
        Path(self._power_sync_state_path()).write_text(
            json.dumps(state, indent=2), encoding="utf-8"
        )

    def enable_power_sync(self) -> None:
        if not (shutil.which("legiond") or os.path.exists("/usr/local/bin/legiond")):
            raise BackendError("legiond 尚未安装")
        legiond_bin = shutil.which("legiond") or "/usr/local/bin/legiond"
        if not self._legiond_supports_power_sync(legiond_bin):
            raise BackendError(
                "当前 legiond 版本不支持 CPU 功耗同步，请安装新版 legiond（Legion Zone 83F4 配套包）"
            )
        if not os.path.exists("/etc/systemd/system/legiond.service") and not os.path.exists(
            "/usr/lib/systemd/system/legiond.service"
        ):
            raise BackendError("legiond.service 尚未安装")
        state = self._read_sync_state()
        if not state:
            state = {
                "thermald_enabled": self._unit_state("is-enabled", "--quiet", "thermald"),
                "thermald_active": self._unit_state("is-active", "--quiet", "thermald"),
            }
            self._write_sync_state(state)
        try:
            self._systemctl("disable", "--now", "thermald")
        except (OSError, subprocess.SubprocessError):
            pass
        result = self._systemctl("enable", "--now", "legiond")
        if result.returncode != 0:
            # Roll back thermald if legiond failed to start.
            if state.get("thermald_enabled"):
                self._systemctl("enable", "--now", "thermald")
            raise BackendError(
                "启动 legiond 失败：" + (result.stderr.strip() or result.stdout.strip() or "未知错误")
            )
        time.sleep(0.4)
        if not self._unit_state("is-active", "--quiet", "legiond"):
            if state.get("thermald_enabled"):
                self._systemctl("enable", "--now", "thermald")
            raise BackendError("legiond 没有保持运行")
        # Apply the current mode immediately instead of waiting for the
        # daemon's 3-second debounce timer.
        try:
            self._systemctl("reload", "legiond", timeout=4.0)
        except (OSError, subprocess.SubprocessError):
            pass

    def disable_power_sync(self) -> None:
        state = self._read_sync_state()
        try:
            self._systemctl("disable", "--now", "legiond")
        except (OSError, subprocess.SubprocessError):
            pass
        if state.get("thermald_enabled"):
            try:
                self._systemctl("enable", "--now", "thermald")
            except (OSError, subprocess.SubprocessError):
                pass
        try:
            os.remove(self._power_sync_state_path())
        except OSError:
            pass

    # -- firmware tuning attributes ---------------------------------------
    def _fw_attr_dir(self, name: str) -> Optional[str]:
        if not self.fw_attrs:
            return None
        path = os.path.join(self.fw_attrs, name)
        return path if os.path.isdir(path) else None

    def get_tuning(self) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        for key, title, unit, description in POWER_TUNING_SPECS:
            attr = self._fw_attr_dir(key)
            if not attr:
                continue
            current = _r_int(os.path.join(attr, "current_value"))
            low = _r_int(os.path.join(attr, "min_value"))
            high = _r_int(os.path.join(attr, "max_value"))
            step = _r_int(os.path.join(attr, "scalar_increment"))
            default = _r_int(os.path.join(attr, "default_value"))
            if current is None:
                continue
            result.append(
                {
                    "key": key,
                    "title": title,
                    "unit": unit,
                    "description": description,
                    "current": current,
                    "default": default if default is not None else current,
                    "min": low if low is not None else current,
                    "max": high if high is not None else current,
                    "step": step if step and step > 0 else 1,
                    "writable": bool(low is not None and high is not None and high > low),
                }
            )
        return result

    def get_power_info(self) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        for key, title, unit in POWER_INFO_ATTRS:
            attr = self._fw_attr_dir(key)
            if not attr:
                continue
            current = _r_int(os.path.join(attr, "current_value"))
            if current is not None:
                result.append({"title": title, "value": current, "unit": unit})
        return result

    def get_mode_pl_values(self, mode: str) -> Tuple[Optional[int], Optional[int]]:
        """Best-effort read of the WMI power-limit values for a profile."""
        defaults = self.get_mode_defaults().get(mode)
        if defaults:
            return defaults
        return None, None

    def write_tuning_value(self, key: str, value: int) -> None:
        allowed = {spec[0] for spec in POWER_TUNING_SPECS}
        if key not in allowed:
            raise BackendError("不支持调校该参数")
        attr = self._fw_attr_dir(key)
        if not attr:
            raise BackendError("当前固件不支持该参数")
        low = _r_int(os.path.join(attr, "min_value"))
        high = _r_int(os.path.join(attr, "max_value"))
        if low is not None and high is not None and high > low:
            if value < low or value > high:
                raise BackendError(f"数值必须在 {low}–{high} 之间")
        _w(os.path.join(attr, "current_value"), int(value))
        after = _r_int(os.path.join(attr, "current_value"))
        if after != int(value):
            raise BackendError("固件未接受该调校值")

    def restore_tuning_defaults(self) -> None:
        for key, _title, _unit, _description in POWER_TUNING_SPECS:
            attr = self._fw_attr_dir(key)
            if not attr:
                continue
            default = _r_int(os.path.join(attr, "default_value"))
            if default is not None:
                self.write_tuning_value(key, default)

    # -- fan curve ---------------------------------------------------------
    def fan_curve_supported(self) -> bool:
        if not self.hwmon:
            return False
        return os.path.exists(os.path.join(self.hwmon, "pwm1_auto_point1_pwm"))

    def fan_point_count(self) -> int:
        if not self.hwmon:
            return 0
        count = _r_int(os.path.join(self.hwmon, "auto_points_size"))
        if count and count > 0:
            return min(count, FAN_LEVEL_MAX)
        count = 0
        for idx in range(1, 21):
            if os.path.exists(os.path.join(self.hwmon, f"pwm1_auto_point{idx}_pwm")):
                count = idx
        return count

    def fan_ladders(self) -> Tuple[Optional[List[int]], Optional[List[int]]]:
        def ladder(name: str) -> Optional[List[int]]:
            raw = _r(_join(self.legion, name))
            if not raw:
                return None
            try:
                values = [int(v) for v in raw.split()]
            except ValueError:
                return None
            return values if len(values) == FAN_LEVEL_MAX else None

        return ladder("fan1_level_rpm_table"), ladder("fan2_level_rpm_table")

    @staticmethod
    def level_to_pwm(level: int) -> int:
        return round(level * 255 / FAN_LEVEL_MAX)

    @staticmethod
    def pwm_to_level(pwm: int) -> int:
        return (pwm * FAN_LEVEL_MAX + 127) // 255

    def read_fan_curve(self) -> Tuple[List[int], bool]:
        """Return (levels, initialized).  Uninitialized tables read as zeros."""
        if not self.hwmon or not self.fan_curve_supported():
            return [], False
        levels: List[int] = []
        raw: List[int] = []
        for idx in range(1, self.fan_point_count() + 1):
            pwm = _r_int(os.path.join(self.hwmon, f"pwm1_auto_point{idx}_pwm"))
            if pwm is None:
                pwm = 0
            raw.append(pwm)
            levels.append(self.pwm_to_level(pwm))
        return levels, any(v > 0 for v in raw)

    def write_fan_curve(self, levels: List[int]) -> None:
        if not self.fan_curve_supported():
            raise BackendError("当前内核模块未提供风扇曲线接口")
        if len(levels) != self.fan_point_count():
            raise BackendError("风扇曲线点数不匹配")
        for idx, level in enumerate(levels):
            min_level = FAN_MIN_LEVELS[idx] if idx < len(FAN_MIN_LEVELS) else 1
            if level < min_level or level > FAN_LEVEL_MAX:
                raise BackendError(f"第 {idx + 1} 个点的等级必须在 {min_level}–{FAN_LEVEL_MAX} 之间")
        for idx, level in enumerate(levels, start=1):
            _w(
                os.path.join(self.hwmon, f"pwm1_auto_point{idx}_pwm"),
                self.level_to_pwm(level),
            )
        time.sleep(0.15)
        after, _init = self.read_fan_curve()
        if after != list(levels):
            raise BackendError("风扇曲线写入后回读不一致")

    def fan_levels_rpm(self, levels: List[int]) -> List[Tuple[Optional[int], Optional[int]]]:
        fan1, fan2 = self.fan_ladders()
        result: List[Tuple[Optional[int], Optional[int]]] = []

        def pick(table: Optional[List[int]], level: int) -> Optional[int]:
            if not table or level < 1 or level > len(table):
                return None
            return table[level - 1]

        for level in levels:
            result.append((pick(fan1, level), pick(fan2, level)))
        return result

    # -- battery / power supply -------------------------------------------
    def is_on_ac(self) -> bool:
        if not self.ac_dir:
            return False
        return (_r_int(os.path.join(self.ac_dir, "online")) or 0) == 1

    def get_battery_info(self) -> Dict[str, Any]:
        info: Dict[str, Any] = {"present": False}
        if not self.battery_dir:
            return info
        base = self.battery_dir
        info["present"] = True
        info["capacity"] = _r_int(os.path.join(base, "capacity"))
        info["status"] = _r(os.path.join(base, "status")) or ""
        info["energy_now"] = (_r_int(os.path.join(base, "energy_now")) or 0) / 1_000_000
        info["energy_full"] = (_r_int(os.path.join(base, "energy_full")) or 0) / 1_000_000
        info["energy_design"] = (
            _r_int(os.path.join(base, "energy_full_design")) or 0
        ) / 1_000_000
        info["power_now"] = (_r_int(os.path.join(base, "power_now")) or 0) / 1_000_000
        info["cycles"] = _r_int(os.path.join(base, "cycle_count"))
        info["model"] = _r(os.path.join(base, "model_name")) or ""
        info["manufacturer"] = _r(os.path.join(base, "manufacturer")) or ""
        if info["energy_full"] and info["energy_design"]:
            info["health"] = info["energy_full"] / info["energy_design"] * 100.0
        else:
            info["health"] = None
        hours = None
        if info["status"] == "Discharging" and info["power_now"] > 0:
            hours = info["energy_now"] / info["power_now"]
        info["hours_remaining"] = hours
        return info

    # -- keyboard backlight ------------------------------------------------
    def kbd_backlight_supported(self) -> bool:
        return os.path.exists(os.path.join(self.kbd_led, "brightness"))

    def get_kbd_backlight(self) -> Tuple[Optional[int], Optional[int]]:
        if not self.kbd_backlight_supported():
            return None, None
        return (
            _r_int(os.path.join(self.kbd_led, "brightness")),
            _r_int(os.path.join(self.kbd_led, "max_brightness")),
        )

    def set_kbd_backlight(self, value: int) -> None:
        if not self.kbd_backlight_supported():
            raise BackendError("键盘背光 LED 不可用")
        maximum = _r_int(os.path.join(self.kbd_led, "max_brightness")) or 0
        if value < 0 or value > maximum:
            raise BackendError("键盘背光亮度超出范围")
        _w(os.path.join(self.kbd_led, "brightness"), int(value))
        time.sleep(0.05)

    # -- display / GPU static info ----------------------------------------
    def session_user(self) -> Optional[Tuple[str, int, str]]:
        """Return (name, uid, home) for the desktop user when available."""
        session = self._session_user()
        if not session:
            return None
        user, uid = session
        try:
            home = pwd.getpwnam(user).pw_dir
        except KeyError:
            home = "/tmp"
        return user, uid, home

    @staticmethod
    def _edid_panel_name() -> Optional[str]:
        for path in sorted(glob.glob("/sys/class/drm/card*-eDP-*/edid")):
            try:
                raw = Path(path).read_bytes()
            except OSError:
                continue
            if len(raw) < 128:
                continue
            for offset in (54, 72, 90, 108):
                block = raw[offset : offset + 18]
                if len(block) == 18 and block[3] == 0xFC:
                    name = block[5:].split(b"\x00", 1)[0].decode("ascii", "ignore").strip()
                    if name:
                        return name
        return None

    def get_gpu_static(self) -> Dict[str, Any]:
        if self._gpu_static_cache is not None:
            return self._gpu_static_cache
        info: Dict[str, Any] = {}
        try:
            res = _run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,driver_version,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                timeout=3,
            )
            if res.returncode == 0 and res.stdout.strip():
                parts = [p.strip() for p in res.stdout.splitlines()[0].split(",")]
                if len(parts) >= 3:
                    info = {
                        "name": parts[0],
                        "driver": parts[1],
                        "vram_mib": _to_float(parts[2]),
                    }
        except (OSError, subprocess.SubprocessError):
            pass
        self._gpu_static_cache = info
        return info

    def get_display_info(self) -> Dict[str, Optional[str]]:
        info: Dict[str, Optional[str]] = {
            "output": None,
            "resolution": None,
            "refresh": None,
            "size": None,
            "panel": self._edid_panel_name(),
        }
        try:
            res = _run(["xrandr", "--query"], timeout=2)
        except (OSError, subprocess.SubprocessError):
            return info
        if res.returncode != 0:
            return info
        lines = res.stdout.splitlines()
        current_output = None
        for line in lines:
            match = re.match(
                r"^(\S+) connected(?: primary)? (\d+)x(\d+)(?:\+\d+\+\d+)?", line
            )
            if match:
                current_output = match.group(1)
                info["output"] = current_output
                info["resolution"] = f"{match.group(2)}×{match.group(3)}"
                size_match = re.search(r"(\d+)mm x (\d+)mm", line)
                if size_match:
                    width_mm, height_mm = int(size_match.group(1)), int(size_match.group(2))
                    diagonal = (width_mm**2 + height_mm**2) ** 0.5 / 25.4
                    info["size"] = f"{diagonal:.1f}\""
                continue
            if current_output:
                mode_match = re.match(r"^\s+(\d+)x(\d+)\s+([\d.]+)(\*\+|\*)", line)
                if mode_match:
                    info["refresh"] = mode_match.group(3)
                    if not info["resolution"]:
                        info["resolution"] = f"{mode_match.group(1)}×{mode_match.group(2)}"
                    if "*" in (mode_match.group(4) or ""):
                        break
        return info

    def get_hardware_details(self) -> Dict[str, str]:
        """Additional read-only hardware inventory for the System page."""
        if self._hardware_details_cache is not None:
            return self._hardware_details_cache
        details: Dict[str, str] = {}

        # Memory modules via SMBIOS (root needed; silently skipped otherwise).
        modules: List[str] = []
        try:
            res = _run(["dmidecode", "-t", "memory"], timeout=3)
            if res.returncode == 0:
                blocks = re.split(r"\n\s*\n", res.stdout)
                for block in blocks:
                    if "Memory Device" not in block:
                        continue
                    size = re.search(r"^\s*Size:\s*(.+)$", block, re.M)
                    if not size or "No Module" in size.group(1):
                        continue
                    kind = re.search(r"^\s*Type:\s*(.+)$", block, re.M)
                    speed = re.search(r"^\s*Speed:\s*(.+)$", block, re.M)
                    maker = re.search(r"^\s*Manufacturer:\s*(.+)$", block, re.M)
                    part = re.search(r"^\s*Part Number:\s*(.+)$", block, re.M)
                    pieces = [size.group(1).strip()]
                    if kind:
                        pieces.append(kind.group(1).strip())
                    if speed:
                        pieces.append(speed.group(1).strip())
                    if maker:
                        pieces.append(maker.group(1).strip())
                    if part:
                        pieces.append(part.group(1).strip())
                    modules.append(" · ".join(pieces))
        except (OSError, subprocess.SubprocessError):
            pass
        if modules:
            details["memory"] = "\n".join(f"• {item}" for item in modules)
        else:
            mem = _read_meminfo()
            details["memory"] = f"{mem.get('MemTotal', 0) / 1024 / 1024:.0f} GB（SMBIOS 明细不可读）"

        # NVMe drives (model / capacity / serial).
        storage_lines: List[str] = []
        for controller in sorted(glob.glob("/sys/class/nvme/nvme*")):
            base = os.path.basename(controller)
            model = _r(os.path.join(controller, "model")) or "NVMe"
            serial = _r(os.path.join(controller, "serial")) or "—"
            firmware = _r(os.path.join(controller, "firmware_rev")) or ""
            namespaces = sorted(glob.glob(f"/sys/class/block/{base}n*"))
            namespace = namespaces[0] if namespaces else None
            size_text = ""
            if namespace:
                try:
                    sectors = int(Path(namespace, "size").read_text(encoding="utf-8").strip())
                    gb = sectors * 512 / 1_000_000_000
                    size_text = f"{gb / 1000:.1f} TB" if gb >= 1000 else f"{gb:.0f} GB"
                except (OSError, ValueError):
                    size_text = ""
            line = f"{model} · {size_text or '—'} · S/N {serial}"
            if firmware:
                line += f" · 固件 {firmware}"
            storage_lines.append(line)
        if storage_lines:
            details["storage"] = "\n".join(f"• {item}" for item in storage_lines)

        # PCI network and audio inventory.
        network_lines: List[str] = []
        audio_lines: List[str] = []
        try:
            res = _run(["lspci", "-nn"], timeout=2)
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    cleaned = re.sub(r"\s*\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\]", "", line)
                    cleaned = re.sub(r"\s*\(rev [0-9a-fA-F]+\)\s*$", "", cleaned).strip()
                    if "Ethernet controller" in line or "Network controller" in line:
                        network_lines.append(cleaned.split(": ", 1)[-1])
                    if "Audio device" in line:
                        audio_lines.append(cleaned.split(": ", 1)[-1])
        except (OSError, subprocess.SubprocessError):
            pass
        details["network"] = "\n".join(f"• {item}" for item in network_lines) or "—"
        details["audio"] = "\n".join(f"• {item}" for item in audio_lines) or "—"
        details["board"] = _r("/sys/class/dmi/id/board_name") or "—"
        details["panel"] = self._edid_panel_name() or "—"
        self._hardware_details_cache = details
        return details

    def reboot_to_firmware(self) -> None:
        if not os.path.isdir("/sys/firmware/efi"):
            raise BackendError("当前系统不是 UEFI 启动，无法重启到固件设置")
        try:
            result = subprocess.run(
                ["systemctl", "reboot", "--firmware-setup"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise BackendError(f"重启到固件设置失败：{exc}") from exc
        if result.returncode != 0:
            raise BackendError(
                "重启到固件设置失败：" + (result.stderr.strip() or result.stdout.strip())
            )

    # -- GNOME OLED-care helpers ------------------------------------------
    def _session_user(self) -> Optional[Tuple[str, int]]:
        user = os.environ.get("SUDO_USER") or os.environ.get("PKEXEC_UID")
        if user and user != "root":
            if user.isdigit():
                try:
                    entry = pwd.getpwuid(int(user))
                    return entry.pw_name, entry.pw_uid
                except KeyError:
                    pass
            else:
                try:
                    entry = pwd.getpwnam(user)
                    if entry.pw_uid != 0:
                        return entry.pw_name, entry.pw_uid
                except KeyError:
                    pass
        for runtime_dir in sorted(glob.glob("/run/user/*")):
            try:
                uid = int(os.path.basename(runtime_dir))
            except ValueError:
                continue
            if uid >= 1000 and os.path.exists(os.path.join(runtime_dir, "bus")):
                try:
                    entry = pwd.getpwuid(uid)
                    return entry.pw_name, entry.pw_uid
                except KeyError:
                    continue
        return None

    def _user_cmd(self, argv: List[str]) -> Optional[subprocess.CompletedProcess]:
        session = self._session_user()
        if not session or not shutil.which("runuser"):
            return None
        user, uid = session
        runtime = f"/run/user/{uid}"
        env = [
            "env",
            f"XDG_RUNTIME_DIR={runtime}",
            f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime}/bus",
        ]
        try:
            return subprocess.run(
                ["runuser", "-u", user, "--", *env, *argv],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None

    def _gsettings_get(self, schema: str, key: str) -> Optional[str]:
        if not shutil.which("gsettings"):
            return None
        res = self._user_cmd(["gsettings", "get", schema, key])
        if not res or res.returncode != 0:
            return None
        return res.stdout.strip()

    def _gsettings_set(self, schema: str, key: str, value: str) -> None:
        if not shutil.which("gsettings"):
            raise BackendError("gsettings 不可用")
        res = self._user_cmd(["gsettings", "set", schema, key, value])
        if not res or res.returncode != 0:
            detail = (res.stderr.strip() if res else "") or "无法访问当前 GNOME 会话"
            raise BackendError(f"桌面设置写入失败：{detail}")

    def get_oled_care(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {"available": False}
        scheme = self._gsettings_get("org.gnome.desktop.interface", "color-scheme")
        night = self._gsettings_get(
            "org.gnome.settings-daemon.plugins.color", "night-light-enabled"
        )
        autohide = self._gsettings_get(
            "org.gnome.shell.extensions.dash-to-dock", "autohide"
        )
        if scheme is None and night is None and autohide is None:
            return result
        result["available"] = True
        result["dark_mode"] = (scheme or "").strip("'\"") == "prefer-dark"
        result["night_light"] = (night or "").strip().lower() == "true"
        result["autohide_dock"] = (autohide or "").strip().lower() == "true"
        return result

    def set_oled_care(self, key: str, value: bool) -> None:
        if key == "dark_mode":
            self._gsettings_set(
                "org.gnome.desktop.interface",
                "color-scheme",
                "prefer-dark" if value else "default",
            )
        elif key == "night_light":
            self._gsettings_set(
                "org.gnome.settings-daemon.plugins.color",
                "night-light-enabled",
                "true" if value else "false",
            )
        elif key == "autohide_dock":
            self._gsettings_set(
                "org.gnome.shell.extensions.dash-to-dock",
                "autohide",
                "true" if value else "false",
            )
        else:
            raise BackendError("未知的 OLED 保护选项")

    # -- live telemetry ----------------------------------------------------
    def _cpu_usage(self) -> Optional[float]:
        idle, total = _read_cpu_times()
        if total == 0:
            return None
        previous = self._cpu_last
        self._cpu_last = (idle, total)
        if previous is None:
            return 0.0
        d_idle = idle - previous[0]
        d_total = total - previous[1]
        if d_total <= 0:
            return 0.0
        usage = (d_total - d_idle) / d_total * 100.0
        return max(0.0, min(100.0, usage))

    def _cpu_power(self) -> Optional[float]:
        if not self.rapl_dir:
            return None
        energy_path = os.path.join(self.rapl_dir, "energy_uj")
        value = _r_int(energy_path)
        if value is None:
            return None
        now = time.monotonic()
        previous = self._energy_last
        self._energy_last = (value, now)
        if previous is None:
            return None
        delta_u = value - previous[0]
        delta_t = now - previous[1]
        if delta_u < 0:
            if self._energy_max is None:
                self._energy_max = (
                    _r_int(os.path.join(self.rapl_dir, "max_energy_range_uj")) or 0
                )
            delta_u += self._energy_max
        if delta_t <= 0:
            return None
        return delta_u / 1_000_000 / delta_t

    def _gpu_live(self) -> Dict[str, Any]:
        fields = [
            "utilization.gpu",
            "temperature.gpu",
            "power.draw",
            "clocks.current.graphics",
            "memory.used",
            "memory.total",
        ]
        try:
            res = _run(
                [
                    "nvidia-smi",
                    "--query-gpu=" + ",".join(fields),
                    "--format=csv,noheader,nounits",
                ],
                timeout=2,
            )
        except (OSError, subprocess.SubprocessError):
            return {}
        if res.returncode != 0 or not res.stdout.strip():
            return {}
        parts = [p.strip() for p in res.stdout.splitlines()[0].split(",")]
        if len(parts) < len(fields):
            return {}

        def number(text: str) -> Optional[float]:
            try:
                return float(text)
            except ValueError:
                return None

        return {
            "gpu_usage": number(parts[0]),
            "gpu_temp_nv": number(parts[1]),
            "gpu_power": number(parts[2]),
            "gpu_clock_mhz": number(parts[3]),
            "gpu_vram_used": number(parts[4]),
            "gpu_vram_total": number(parts[5]),
        }

    def _hwmon_temp_c(self, name: str) -> Optional[float]:
        if not self.hwmon:
            return None
        value = _r_int(os.path.join(self.hwmon, name))
        if value is None:
            return None
        return value / 1000.0

    def _hwmon_fan(self, name: str) -> Optional[int]:
        if not self.hwmon:
            return None
        return _r_int(os.path.join(self.hwmon, name))

    def read_live(self) -> Dict[str, Any]:
        cpu_usage = self._cpu_usage()
        cpu_power = self._cpu_power()
        gpu = self._gpu_live()
        mem = _read_meminfo()
        mem_total = mem.get("MemTotal", 0) / 1024 / 1024
        mem_available = mem.get("MemAvailable", 0) / 1024 / 1024
        mem_used = max(0.0, mem_total - mem_available)
        mem_percent = (mem_used / mem_total * 100.0) if mem_total else None

        cpu_temp = self._hwmon_temp_c("temp1_input")
        gpu_temp = self._hwmon_temp_c("temp2_input")
        if gpu_temp is None:
            gpu_temp = gpu.get("gpu_temp_nv")
        if cpu_temp is None:
            cpu_temp = gpu.get("cpu_temp")

        battery = self.get_battery_info()
        pl1, pl2 = self.get_rapl_limits()
        kbd_value, kbd_max = self.get_kbd_backlight()

        features = {
            name: self.get_bool(name) for name in self.available_bool_features()
        }
        return {
            "timestamp": time.time(),
            "cpu_usage": cpu_usage,
            "cpu_temp": cpu_temp,
            "cpu_power": cpu_power,
            "cpu_freq_mhz": _read_cpu_frequency_mhz(),
            "gpu_usage": gpu.get("gpu_usage"),
            "gpu_temp": gpu_temp,
            "gpu_power": gpu.get("gpu_power"),
            "gpu_clock_mhz": gpu.get("gpu_clock_mhz"),
            "gpu_vram_used": gpu.get("gpu_vram_used"),
            "gpu_vram_total": gpu.get("gpu_vram_total"),
            "fan1": self._hwmon_fan("fan1_input"),
            "fan2": self._hwmon_fan("fan2_input"),
            "fan3": self._hwmon_fan("fan3_input"),
            "mem_used_gib": mem_used,
            "mem_total_gib": mem_total,
            "mem_percent": mem_percent,
            "battery": battery,
            "on_ac": self.is_on_ac(),
            "profile": self.get_mode(),
            "pl1": pl1,
            "pl2": pl2,
            "mode_defaults": self.get_mode_defaults(),
            "kbd_brightness": kbd_value,
            "kbd_max": kbd_max,
            "features": features,
            "charge_mode": self.get_charge_mode(),
        }

    # -- static information ------------------------------------------------
    def get_static_info(self) -> Dict[str, str]:
        if self._static_cache is not None:
            return self._static_cache

        dmi = {
            "vendor": _r("/sys/class/dmi/id/sys_vendor") or "",
            "product": _r("/sys/class/dmi/id/product_name") or "",
            "version": _r("/sys/class/dmi/id/product_version") or "",
            "bios": _r("/sys/class/dmi/id/bios_version") or "",
            "bios_date": _r("/sys/class/dmi/id/bios_date") or "",
            "board": _r("/sys/class/dmi/id/board_name") or "",
        }

        os_name = ""
        try:
            for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
                if line.startswith("PRETTY_NAME="):
                    os_name = line.split("=", 1)[1].strip().strip('"')
        except OSError:
            os_name = "Linux"

        cpu_name = ""
        cpu_threads = 0
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("model name"):
                        cpu_name = line.split(":", 1)[1].strip()
                    elif line.startswith("processor"):
                        cpu_threads += 1
        except OSError:
            pass
        if not cpu_name:
            try:
                res = _run(["lscpu"], timeout=2)
                for line in res.stdout.splitlines():
                    if line.startswith("Model name:"):
                        cpu_name = line.split(":", 1)[1].strip()
                        break
            except (OSError, subprocess.SubprocessError):
                pass

        gpu = self.get_gpu_static()
        gpu_name = gpu.get("name", "NVIDIA GPU")
        gpu_driver = gpu.get("driver", "")
        vram = gpu.get("vram_mib")
        gpu_text = gpu_name
        if vram:
            gpu_text += f" · {vram / 1024:.0f} GB"
        if gpu_driver:
            gpu_text += f" · 驱动 {gpu_driver}"

        mem = _read_meminfo()
        mem_gb = mem.get("MemTotal", 0) / 1024 / 1024
        try:
            usage = shutil.disk_usage("/")
            storage_text = f"已用 {usage.used / usage.total * 100:.0f}% · {usage.total / 1e9:.0f} GB"
        except OSError:
            storage_text = "—"

        display = self.get_display_info()
        display_text = ""
        if display.get("resolution"):
            display_text = display["resolution"]
            if display.get("refresh"):
                display_text += f" @ {float(display['refresh']):.0f} Hz"
            if display.get("size"):
                display_text += f" · {display['size']}"

        battery = self.get_battery_info()
        battery_text = ""
        if battery.get("present"):
            battery_text = f"{battery.get('energy_full', 0):.0f} Wh"
            if battery.get("cycles") is not None:
                battery_text += f" · {battery['cycles']} 次循环"

        config_text = ""
        ec_text = ""
        try:
            res = _run(["dmesg"], timeout=2)
            for line in res.stdout.splitlines():
                if "Using configuration for system:" in line:
                    config_text = line.split("Using configuration for system:", 1)[1].strip()
            for line in res.stdout.splitlines():
                if "Read embedded controller ID" in line:
                    ec_text = line.split("ID", 1)[1].strip()
        except (OSError, subprocess.SubprocessError):
            pass
        fancurve = _r("/sys/kernel/debug/legion/fancurve") or ""
        ec_version = None
        for line in fancurve.splitlines():
            if line.startswith("EC Chip Version:"):
                ec_version = line.split(":", 1)[1].strip()
        if ec_version:
            ec_text = f"{ec_text} / {ec_version}" if ec_text else ec_version

        module_signer = ""
        module_version = ""
        try:
            res = _run(["modinfo", "-F", "signer", "legion_laptop"], timeout=2)
            if res.returncode == 0:
                module_signer = res.stdout.strip()
            res = _run(["modinfo", "-F", "version", "legion_laptop"], timeout=2)
            if res.returncode == 0:
                module_version = res.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass

        dkms_text = ""
        try:
            res = _run(["dkms", "status"], timeout=3)
            for line in res.stdout.splitlines():
                if "LenovoLegionLinux" in line:
                    dkms_text = line.split(",", 1)[0].strip()
                    break
        except (OSError, subprocess.SubprocessError):
            pass

        self._static_cache = {
            "model": f"{dmi['version']} ({dmi['product']})",
            "vendor": dmi["vendor"],
            "product": dmi["product"],
            "bios": dmi["bios"],
            "bios_date": dmi["bios_date"],
            "os": os_name,
            "kernel": platform_release(),
            "cpu": cpu_name or "—",
            "cpu_threads": str(cpu_threads),
            "gpu": gpu_text,
            "memory": f"{mem_gb:.0f} GB" if mem_gb else "—",
            "storage": storage_text,
            "display": display_text or "—",
            "battery": battery_text or "—",
            "ec": ec_text or "—",
            "config": config_text or "Q7CN 83F4 Y9000P IAX10",
            "module": f"legion_laptop · {module_version or 'DKMS'}"
            + (f" · 签名 {module_signer}" if module_signer else ""),
            "dkms": dkms_text or "—",
            "app": f"Legion Control {APP_VERSION}",
        }
        return self._static_cache


def first_existing(paths: List[Optional[str]]) -> Optional[str]:
    for path in paths:
        if _exists(path):
            return path
    return None


def platform_release() -> str:
    return platform.release()


def _to_float(text: str) -> Optional[float]:
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


class TelemetryWorker(QThread):
    """Reads hardware samples off the UI thread and emits them once per second."""

    sampled = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, backend: LegionBackend, parent=None) -> None:
        super().__init__(parent)
        self.backend = backend
        self._running = True
        self._interval = 1.0

    def stop(self) -> None:
        self._running = False

    def set_interval(self, seconds: float) -> None:
        self._interval = max(0.5, min(10.0, float(seconds)))

    def run(self) -> None:  # pragma: no cover - timing/thread loop
        while self._running:
            started = time.monotonic()
            try:
                sample = self.backend.read_live()
                self.sampled.emit(sample)
            except Exception as exc:  # noqa: BLE001 - keep the UI alive
                self.failed.emit(str(exc))
            elapsed = time.monotonic() - started
            self.msleep(max(100, int((self._interval - elapsed) * 1000)))
