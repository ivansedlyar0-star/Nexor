"""Nexor — единый минималистичный центр управления беспроводными и проводными устройствами."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from backends.base import IS_WINDOWS
from backends.window_effects import apply_windows_backdrop
from core.controller import NexorController
from core.discovery import DeviceHub
from core.icon_provider import ColorWheelProvider, GlassRimProvider, GlowProvider, LucideIconProvider
from core.scenarios import ScenarioEngine
from core.storage import StorageManager


def _create_app_icon(base_dir: Path) -> QIcon:
    """Load the Nexor brand icon (ICO on Windows, PNG on Linux/macOS) with painted fallback."""
    candidates = (
        [base_dir / "ui" / "assets" / "nexor.ico", base_dir / "ui" / "assets" / "nexor.png"]
        if IS_WINDOWS
        else [base_dir / "ui" / "assets" / "nexor.png", base_dir / "ui" / "assets" / "nexor.svg"]
    )
    for icon_path in candidates:
        if icon_path.is_file():
            ico = QIcon(str(icon_path))
            if not ico.isNull():
                return ico
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#DCDCDF"))
    painter.setPen(QColor(0, 0, 0, 0))
    painter.drawRoundedRect(4, 4, 56, 56, 16, 16)
    painter.setBrush(QColor("#1A1617"))
    painter.drawEllipse(16, 36, 14, 14)
    painter.drawEllipse(34, 14, 14, 14)
    painter.end()
    return QIcon(pix)


def _run_scenario_cli(scenario_id: str) -> int:
    storage = StorageManager()
    devices = storage.load_devices()
    scenarios = storage.load_scenarios()
    hub = DeviceHub(shared_folder=storage.load_config().shared_folder)
    if not devices:
        devices = hub.discover_all()
        storage.save_devices(devices)
    sc = next((s for s in scenarios if s.id == scenario_id), None)
    if sc is None:
        print(f"Сценарий '{scenario_id}' не найден.", file=sys.stderr)
        return 1
    engine = ScenarioEngine(hub)
    logs = engine.run(sc, devices)
    storage.save_devices(devices)
    storage.save_scenarios(scenarios)
    print(json.dumps(logs, ensure_ascii=False, indent=2))
    return 0 if all(item["ok"] for item in logs) else 2


def _scan_only_cli() -> int:
    storage = StorageManager()
    hub = DeviceHub(shared_folder=storage.load_config().shared_folder)
    devices = hub.discover_all(existing=storage.load_devices())
    storage.save_devices(devices)
    print(json.dumps([d.to_dict() for d in devices], ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Nexor Device Manager")
    parser.add_argument("--run-scenario", dest="run_scenario", help="Выполнить сценарий по ID и выйти")
    parser.add_argument("--scan-only", action="store_true", help="Просканировать устройства и вывести JSON")
    parser.add_argument("--minimized", action="store_true", help="Запустить свёрнутым в трей")
    args = parser.parse_args()

    if args.run_scenario:
        return _run_scenario_cli(args.run_scenario)
    if args.scan_only:
        return _scan_only_cli()

    app = QApplication(sys.argv)
    app.setApplicationName("Nexor")
    app.setOrganizationName("Nexor")
    app.setQuitOnLastWindowClosed(False)

    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    icon = _create_app_icon(base_dir)
    app.setWindowIcon(icon)

    controller = NexorController()
    engine = QQmlApplicationEngine()
    icon_provider = LucideIconProvider(base_dir / "ui" / "assets" / "icons")
    wheel_provider = ColorWheelProvider()
    glow_provider = GlowProvider()
    rim_provider = GlassRimProvider()
    engine.addImageProvider("lucide", icon_provider)
    engine.addImageProvider("colorwheel", wheel_provider)
    engine.addImageProvider("glow", glow_provider)
    engine.addImageProvider("glassrim", rim_provider)
    engine.rootContext().setContextProperty("hubCtrl", controller)

    qml_entry = base_dir / "ui" / "main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_entry)))
    if not engine.rootObjects():
        print("Не удалось загрузить QML-интерфейс.", file=sys.stderr)
        return 1

    window = engine.rootObjects()[0]

    # Apply native Windows 11 DWM Acrylic backdrop + rounded corners
    if IS_WINDOWS:
        try:
            apply_windows_backdrop(int(window.winId()), mode="acrylic")
        except Exception:
            pass

    if args.minimized:
        window.hide()

    # System tray integration
    tray: QSystemTrayIcon | None = None
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray = QSystemTrayIcon(icon, app)
        tray.setToolTip("Nexor — устройства")
        menu = QMenu()
        show_act = QAction("Открыть Nexor", menu)
        scan_act = QAction("Обновить устройства", menu)
        mic_act = QAction("Переключить микрофон", menu)
        quit_act = QAction("Выход", menu)

        def show_window() -> None:
            window.show()
            window.raise_()
            window.requestActivate()

        show_act.triggered.connect(show_window)
        scan_act.triggered.connect(lambda: controller.runDiscovery(False))
        mic_act.triggered.connect(controller.toggleMicMute)
        quit_act.triggered.connect(app.quit)

        menu.addAction(show_act)
        menu.addAction(scan_act)
        menu.addAction(mic_act)
        menu.addSeparator()
        menu.addAction(quit_act)
        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: show_window()
            if reason == QSystemTrayIcon.ActivationReason.Trigger
            else None
        )
        tray.show()
    else:
        app.setQuitOnLastWindowClosed(True)

    app.aboutToQuit.connect(controller.shutdown)

    # Kick off initial discovery immediately after window renders
    QTimer.singleShot(180, lambda: controller.runDiscovery(controller.firstRun))

    code = app.exec()
    controller.shutdown()
    del engine
    return code


if __name__ == "__main__":
    raise SystemExit(main())
