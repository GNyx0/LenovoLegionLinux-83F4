# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.

from .dashboard import DashboardPage
from .performance import PerformancePage
from .fan import FanPage
from .battery import BatteryPage
from .display import DisplayPage
from .devices import DevicesPage
from .monitor import MonitorPage
from .system import SystemPage

__all__ = [
    "DashboardPage",
    "PerformancePage",
    "FanPage",
    "BatteryPage",
    "DisplayPage",
    "DevicesPage",
    "MonitorPage",
    "SystemPage",
]
