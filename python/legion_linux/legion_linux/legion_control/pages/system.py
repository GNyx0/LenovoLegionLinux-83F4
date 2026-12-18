"""System page: hardware, firmware and LLL driver information."""

from __future__ import annotations

from typing import Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ..backend import APP_VERSION
from ..widgets import LogoMark, StatusChip, make_label
from .base import BasePage


class SystemPage(BasePage):
    def __init__(self, controller) -> None:
        super().__init__(controller)
        self.info: Dict[str, str] = self.backend.get_static_info()
        self._status_chip: Optional[StatusChip] = None
        self._build()

    def _build(self) -> None:
        info = self.info
        hero, hero_layout = self.card(margins=(26, 22, 26, 22), spacing=10)
        hero_row = QHBoxLayout()
        hero_row.setContentsMargins(0, 0, 0, 0)
        hero_row.setSpacing(16)
        hero_row.addWidget(LogoMark(58), 0, Qt.AlignmentFlag.AlignVCenter)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(4)
        title_col.addWidget(make_label(info.get("model", "Y9000P IAX10"), "h1"))
        subtitle = (
            f"{info.get('vendor', 'LENOVO')} · 83F4 · BIOS {info.get('bios', '—')} · "
            f"{info.get('os', 'Linux')}"
        )
        title_col.addWidget(make_label(subtitle, "small"))
        title_col.addWidget(
            make_label(
                "专为 Legion Y9000P IAX10（Q7CN37WW）定制的 LenovoLegionLinux 控制中心",
                "small",
            )
        )
        hero_row.addLayout(title_col, 1)
        status_col = QVBoxLayout()
        status_col.setContentsMargins(0, 0, 0, 0)
        status_col.setSpacing(8)
        status_col.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        self._status_chip = StatusChip(
            "LLL 已加载" if self.backend.module_loaded else "LLL 未加载",
            color="#39D98A" if self.backend.module_loaded else "#FF5D73",
        )
        status_col.addWidget(self._status_chip, 0, Qt.AlignmentFlag.AlignRight)
        status_col.addWidget(
            make_label(f"Legion Control {APP_VERSION}", "small"), 0, Qt.AlignmentFlag.AlignRight
        )
        hero_row.addLayout(status_col)
        hero_layout.addLayout(hero_row)
        self.root.addWidget(hero)

        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(16)

        hardware_card, hardware_layout = self.card(margins=(22, 18, 22, 18), spacing=6)
        hardware_layout.addLayout(self.card_header("硬件", "当前设备的主要部件"))
        for title, value in (
            ("处理器", info.get("cpu", "—") + (f" · {info['cpu_threads']} 线程" if info.get("cpu_threads") else "")),
            ("显卡", info.get("gpu", "—")),
            ("内存", info.get("memory", "—")),
            ("存储", info.get("storage", "—")),
            ("显示面板", info.get("display", "—") + " · OLED 2.5K"),
            ("电池", info.get("battery", "—")),
        ):
            hardware_layout.addWidget(self._info_row(title, value))
        hardware_layout.addStretch(1)
        columns.addWidget(hardware_card, 1)

        firmware_card, firmware_layout = self.card(margins=(22, 18, 22, 18), spacing=6)
        firmware_layout.addLayout(self.card_header("固件与 LLL", "驱动、固件与发行版"))
        for title, value in (
            ("操作系统", info.get("os", "—")),
            ("内核", info.get("kernel", "—")),
            ("BIOS", f"{info.get('bios', '—')} · {info.get('bios_date', '—')}"),
            ("EC", info.get("ec", "—")),
            ("平台配置", info.get("config", "—")),
            ("LLL 模块", info.get("module", "—")),
            ("DKMS", info.get("dkms", "—")),
            ("应用版本", info.get("app", "—")),
        ):
            firmware_layout.addWidget(self._info_row(title, value))
        firmware_layout.addStretch(1)
        columns.addWidget(firmware_card, 1)
        self.root.addLayout(columns)

        footer = make_label(
            "Legion Control 是社区项目，与 Lenovo 官方无关联。Legion Zone 的更多功能（游戏中心、加速器、AI 助手、"
            "Windows 高级显示设置等）属于 Windows 服务或桌面环境能力，本应用只实现与 Linux/硬件控制相关的部分。",
            "tiny",
        )
        footer.setWordWrap(True)
        self.root.addWidget(footer)
        self.root.addStretch(1)

    @staticmethod
    def _info_row(title: str, value: str) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        title_label = make_label(title, "small")
        title_label.setFixedWidth(76)
        title_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(title_label)
        value_label = make_label(value or "—", "body")
        value_label.setWordWrap(True)
        value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(value_label, 1)
        return row


__all__ = ["SystemPage"]
