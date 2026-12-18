# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Legion Control is a community UI for LenovoLegionLinux and is not
# affiliated with or endorsed by Lenovo or the LenovoLegionLinux upstream.
# pylint: disable=invalid-name,too-many-boolean-expressions,attribute-defined-outside-init,broad-exception-caught

"""Main window, sidebar, custom title bar and toast notifications."""

from __future__ import annotations

from typing import Dict, Optional

from PyQt6.QtCore import (
    QByteArray,
    QEasingCurve,
    QEvent,
    QPropertyAnimation,
    QPoint,
    QTimer,
    Qt,
)
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QScrollBar,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .backend import MODE_LABELS, LegionBackend
from .controller import Controller
from .pages import (
    BatteryPage,
    DashboardPage,
    DevicesPage,
    DisplayPage,
    FanPage,
    MonitorPage,
    PerformancePage,
    SystemPage,
)
from .theme import mode_color
from .widgets import (
    IconButton,
    LogoMark,
    NavButton,
    ResizeGrip,
    StatusChip,
    make_app_icon,
    make_label,
)

# key, nav label, icon, header title, header subtitle, page class
NAV_ITEMS = [
    (
        "dashboard",
        "首页",
        "dashboard",
        "控制中心",
        "Y9000P IAX10 · 实时状态与快捷控制",
        DashboardPage,
    ),
    (
        "performance",
        "性能",
        "performance",
        "性能模式",
        "按场景切换性能，调校 CPU 功耗与温度墙",
        PerformancePage,
    ),
    (
        "fan",
        "风扇",
        "fan",
        "风扇控制",
        "实时转速、曲线编辑与预设",
        FanPage,
    ),
    (
        "battery",
        "电池",
        "battery",
        "电池",
        "充电模式、电池养护与健康状态",
        BatteryPage,
    ),
    (
        "display",
        "显示",
        "display",
        "显示与显卡",
        "屏幕、混合模式和 OLED 保护",
        DisplayPage,
    ),
    (
        "devices",
        "设备",
        "devices",
        "设备控制",
        "键盘、触控板、摄像头与接口开关",
        DevicesPage,
    ),
    (
        "monitor",
        "监控",
        "monitor",
        "资源监控",
        "温度、风扇、功耗与占用的实时趋势",
        MonitorPage,
    ),
    (
        "system",
        "系统",
        "system",
        "系统信息",
        "硬件、固件与 LLL 驱动状态",
        SystemPage,
    ),
]


class HeaderBar(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("HeaderBar")
        self.setFixedHeight(66)
        self._drag_offset: Optional[QPoint] = None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._drag_offset = (
                event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            toggle = getattr(window, "toggle_maximize", None)
            if toggle:
                toggle()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class MainWindow(QWidget):
    def __init__(self, backend: LegionBackend, persist: bool = True) -> None:
        super().__init__()
        self.backend = backend
        self._persist = persist
        self.restored_geometry = False
        self.setWindowTitle("Legion Control")
        self.setWindowIcon(make_app_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(1180, 760)
        self.resize(1360, 860)

        self.ctrl = Controller(backend, self)
        self.ctrl.toast.connect(self.show_toast)
        self._pages: Dict[str, QWidget] = {}
        self._nav_buttons: Dict[str, NavButton] = {}
        self._current_page: Optional[str] = None
        self._toast_anim: Optional[QPropertyAnimation] = None
        self._toast_opacity: Optional[QGraphicsOpacityEffect] = None
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._fade_toast_out)

        self._build()
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        self.ctrl.sampled.connect(self._on_sample)
        self._tray: Optional[QSystemTrayIcon] = None
        self._tray_menu: Optional[QMenu] = None
        if persist:
            geometry = self.ctrl.ui.get_geometry()
            if geometry:
                try:
                    restored = self.restoreGeometry(
                        QByteArray.fromBase64(geometry.encode("ascii"))
                    )
                    self.restored_geometry = bool(restored)
                except Exception:  # noqa: BLE001
                    self.restored_geometry = False
            try:
                self.ctrl.set_interval(self.ctrl.ui.get_refresh_interval())
            except Exception:  # noqa: BLE001
                pass
            page = self.ctrl.ui.get_last_page("dashboard")
            valid_keys = {item[0] for item in NAV_ITEMS}
            self.set_page(page if page in valid_keys else "dashboard")
        else:
            self.set_page("dashboard")
        if persist and QSystemTrayIcon.isSystemTrayAvailable():
            self._build_tray()

    def _build_tray(self) -> None:
        tray = QSystemTrayIcon(make_app_icon(), self)
        tray.setToolTip("Legion Control · 83F4")
        menu = QMenu(self)
        show_action = QAction("打开 Legion Control", self)
        show_action.triggered.connect(self._show_from_tray)
        menu.addAction(show_action)
        hide_action = QAction("隐藏窗口", self)
        hide_action.triggered.connect(self.hide)
        menu.addAction(hide_action)
        menu.addSeparator()
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.close)
        menu.addAction(quit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray
        self._tray_menu = menu

    def _show_from_tray(self) -> None:
        self.setWindowState(
            self.windowState() & ~Qt.WindowState.WindowMinimized
        )
        self.show()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_from_tray()

    # -- construction ------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.root_frame = QFrame()
        self.root_frame.setObjectName("WindowRoot")
        outer.addWidget(self.root_frame)

        root_layout = QHBoxLayout(self.root_frame)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self._build_sidebar())

        main_col = QVBoxLayout()
        main_col.setContentsMargins(0, 0, 0, 0)
        main_col.setSpacing(0)
        main_col.addWidget(self._build_header())
        self.stack = QStackedWidget()
        self.stack.setContentsMargins(0, 0, 0, 0)
        main_col.addWidget(self.stack, 1)
        root_layout.addLayout(main_col, 1)

        for key, _label, _icon, _title, _subtitle, page_cls in NAV_ITEMS:
            page = page_cls(self.ctrl)
            scroll = QScrollArea()
            scroll.setObjectName("PageScroll")
            scroll.setWidgetResizable(True)
            scroll.setAlignment(
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
            )
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidget(page)
            self._pages[key] = page
            self.stack.addWidget(scroll)

        self.size_grip = ResizeGrip(self.root_frame)
        self.size_grip.raise_()
        QTimer.singleShot(0, self._position_size_grip)

        self.toast = QLabel(self.root_frame)
        self.toast.setObjectName("Toast")
        self.toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.toast.hide()
        self._toast_opacity = QGraphicsOpacityEffect(self.toast)
        self._toast_opacity.setOpacity(0.0)
        self.toast.setGraphicsEffect(self._toast_opacity)
        self._toast_anim = QPropertyAnimation(self._toast_opacity, b"opacity", self)
        self._toast_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(226)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(6)

        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 4, 0)
        brand.setSpacing(10)
        brand.addWidget(LogoMark(36), 0, Qt.AlignmentFlag.AlignVCenter)
        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(0)
        brand_text.addWidget(make_label("LEGION CONTROL", "h3"))
        brand_text.addWidget(make_label("83F4 专属控制中心", "tiny"))
        brand.addLayout(brand_text, 1)
        layout.addLayout(brand)
        layout.addSpacing(18)

        for key, label, icon, _title, _subtitle, _cls in NAV_ITEMS:
            button = NavButton(key, label, icon)
            button.clicked.connect(lambda checked=False, k=key: self.set_page(k))
            self._nav_buttons[key] = button
            layout.addWidget(button)

        layout.addStretch(1)

        footer = QFrame()
        footer.setObjectName("GhostCard")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(12, 10, 12, 10)
        footer_layout.setSpacing(5)
        online = bool(self.backend.module_loaded)
        footer_layout.addWidget(
            StatusChip("LLL 驱动运行中" if online else "LLL 驱动未加载", "#39D98A" if online else "#FF5D73")
        )
        footer_layout.addWidget(make_label("83F4 · Q7CN37WW", "tiny"))
        layout.addWidget(footer)
        return sidebar

    def _build_header(self) -> QWidget:
        header = HeaderBar()
        layout = QHBoxLayout(header)
        layout.setContentsMargins(28, 10, 18, 4)
        layout.setSpacing(10)

        self.header_title = make_label("控制中心", "h2")
        self.header_title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.header_subtitle = make_label("", "small")
        self.header_subtitle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(0)
        title_col.addWidget(self.header_title)
        title_col.addWidget(self.header_subtitle)
        layout.addLayout(title_col)
        layout.addStretch(1)

        self.ac_chip = StatusChip("检查电源…", "#7E8DA5")
        layout.addWidget(self.ac_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        self.mode_chip = StatusChip("—", "#42B7FF")
        layout.addWidget(self.mode_chip, 0, Qt.AlignmentFlag.AlignVCenter)

        self.min_button = IconButton("minimize", 34, "#B8C5D8")
        self.min_button.setToolTip("最小化")
        self.min_button.clicked.connect(self.showMinimized)
        layout.addWidget(self.min_button)
        self.max_button = IconButton("maximize", 34, "#B8C5D8")
        self.max_button.setToolTip("最大化 / 还原")
        self.max_button.clicked.connect(self.toggle_maximize)
        layout.addWidget(self.max_button)
        self.close_button = IconButton("close", 34, "#B8C5D8", danger=True)
        self.close_button.setToolTip("关闭")
        self.close_button.clicked.connect(self.close)
        layout.addWidget(self.close_button)
        return header

    # -- navigation / window behaviour ------------------------------------
    def set_page(self, key: str) -> None:
        index = None
        for idx, (item_key, *_rest) in enumerate(NAV_ITEMS):
            if item_key == key:
                index = idx
                break
        if index is None:
            return
        for nav_key, button in self._nav_buttons.items():
            button.set_active(nav_key == key)
        self.stack.setCurrentIndex(index)
        item = NAV_ITEMS[index]
        self.header_title.setText(item[3])
        self.header_subtitle.setText(item[4])
        self._current_page = key
        if self._persist:
            try:
                self.ctrl.ui.set_last_page(key)
            except Exception:  # noqa: BLE001
                pass

    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.max_button.set_icon("maximize")
        else:
            self.showMaximized()
            self.max_button.set_icon("restore")

    def _position_size_grip(self) -> None:
        if not hasattr(self, "size_grip"):
            return
        self.size_grip.move(
            max(0, self.root_frame.width() - self.size_grip.width() - 2),
            max(0, self.root_frame.height() - self.size_grip.height() - 2),
        )
        self.size_grip.raise_()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._position_size_grip()
        QTimer.singleShot(0, self._position_size_grip)

    def _resize_edges_at(self, global_pos: QPoint) -> Qt.Edge:
        local = self.mapFromGlobal(global_pos)
        margin = 7
        edges = Qt.Edge(0)
        if local.x() <= margin:
            edges |= Qt.Edge.LeftEdge
        elif local.x() >= self.width() - margin:
            edges |= Qt.Edge.RightEdge
        if local.y() <= margin:
            edges |= Qt.Edge.TopEdge
        elif local.y() >= self.height() - margin:
            edges |= Qt.Edge.BottomEdge
        return edges

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and isinstance(watched, QWidget)
            and watched.window() is self
            and event.button() == Qt.MouseButton.LeftButton
            and not self.isMaximized()
            and not self.isFullScreen()
            and not isinstance(watched, QScrollBar)
        ):
            edges = self._resize_edges_at(event.globalPosition().toPoint())
            if edges != Qt.Edge(0):
                handle = self.windowHandle()
                if handle is not None and handle.startSystemResize(edges):
                    event.accept()
                    return True
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._position_size_grip()
        if hasattr(self, "toast") and self.toast.isVisible():
            self._position_toast()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._persist:
            try:
                geometry = bytes(self.saveGeometry().toBase64()).decode("ascii")
                self.ctrl.ui.set_geometry(geometry)
                if self._current_page:
                    self.ctrl.ui.set_last_page(self._current_page)
            except Exception:  # noqa: BLE001
                pass
        try:
            self.ctrl.shutdown()
        except Exception:  # noqa: BLE001
            pass
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        super().closeEvent(event)

    # -- live header -------------------------------------------------------
    def _on_sample(self, sample: dict) -> None:
        battery = sample.get("battery") or {}
        capacity = battery.get("capacity")
        on_ac = bool(sample.get("on_ac"))
        if capacity is not None:
            text = ("外接电源" if on_ac else "电池") + f" · {capacity}%"
        else:
            text = "外接电源" if on_ac else "电池"
        self.ac_chip.set_status(text, "#39D98A" if on_ac else "#FFB454")
        self.ac_chip.adjustSize()

        profile = sample.get("profile")
        if profile:
            color = mode_color(profile)[0]
            self.mode_chip.set_status(MODE_LABELS.get(profile, profile), color)
            self.mode_chip.adjustSize()

    # -- toasts ------------------------------------------------------------
    def _position_toast(self) -> None:
        self.toast.adjustSize()
        x = (self.root_frame.width() - self.toast.width()) // 2
        y = self.root_frame.height() - self.toast.height() - 42
        self.toast.move(max(10, x), max(10, y))

    def show_toast(self, message: str, kind: str = "info") -> None:
        colors = {
            "success": "#39D98A",
            "error": "#FF6D82",
            "info": "#42B7FF",
        }
        color = colors.get(kind, colors["info"])
        self.toast.setText(message)
        self.toast.setStyleSheet(
            "QLabel#Toast {"
            "background-color: rgba(16, 23, 34, 0.97);"
            f"border: 1px solid {color};"
            "border-radius: 12px;"
            "padding: 10px 18px;"
            "color: #ECF4FF;"
            "font-family: 'Noto Sans CJK SC';"
            "font-size: 13px;"
            "}"
        )
        self.toast.show()
        self.toast.raise_()
        self._position_toast()
        if self._toast_anim:
            self._toast_anim.stop()
            self._toast_anim.setDuration(160)
            self._toast_anim.setStartValue(0.0)
            self._toast_anim.setEndValue(1.0)
            self._toast_anim.start()
        self._toast_timer.start(2800)
        if self._tray is not None and (
            not self.isActiveWindow() or self.isMinimized() or not self.isVisible()
        ):
            icon = (
                QSystemTrayIcon.MessageIcon.Warning
                if kind == "error"
                else QSystemTrayIcon.MessageIcon.Information
            )
            self._tray.showMessage("Legion Control", message, icon, 3200)

    def _fade_toast_out(self) -> None:
        if self._toast_anim:
            self._toast_anim.stop()
            self._toast_anim.setDuration(280)
            self._toast_anim.setStartValue(1.0)
            self._toast_anim.setEndValue(0.0)
            self._toast_anim.start()
        QTimer.singleShot(300, self.toast.hide)
