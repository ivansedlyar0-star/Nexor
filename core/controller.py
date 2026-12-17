"""Qt QObject bridge connecting Nexor backend engine to the QML UI."""

from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from backends.base import ActionResult
from backends.companion_server import CompanionServer
from backends.window_effects import open_path, platform_summary, set_autostart
from core.discovery import DeviceHub
from core.hotkeys import GlobalHotkeyManager, generate_hyprland_binds, normalize_hotkey
from core.models import AppConfig, DeviceInfo, Scenario, ScenarioAction
from core.scenarios import ACTION_CATALOG, ScenarioEngine, describe_action
from core.storage import StorageManager
from core.theme_engine import build_theme_tokens


class NexorController(QObject):
    """Reactive application state and command controller exposed to QML."""

    devicesChanged = Signal()
    audioChanged = Signal()
    scenariosChanged = Signal()
    logsChanged = Signal()
    configChanged = Signal()
    themeChanged = Signal()
    discoveryStateChanged = Signal()
    nearbyChanged = Signal()
    companionChanged = Signal()
    toastRequested = Signal(str, bool)  # (message, is_error)
    firstRunChanged = Signal()
    # Internal cross-thread marshaling signals
    _discoveryDone = Signal(list)
    _discoveryTick = Signal(int, str)
    _nearbyDone = Signal(list)
    _actionCompleted = Signal(str, bool, str)  # (device_id, ok, message)
    _scenarioDone = Signal(list)
    _hotkeyTriggered = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.storage = StorageManager()
        self.config: AppConfig = self.storage.load_config()
        self._devices: list[DeviceInfo] = self.storage.load_devices()
        self._scenarios: list[Scenario] = self.storage.load_scenarios()
        self._audio_streams: list[dict[str, Any]] = []
        self._audio_outputs: list[dict[str, Any]] = []
        self._audio_inputs: list[dict[str, Any]] = []
        self._master_volume: int = 75
        self._master_muted: bool = False
        self._mic_muted: bool = False
        self._scenario_logs: list[dict[str, Any]] = []
        self._nearby_devices: list[dict[str, Any]] = []
        self._discovering: bool = False
        self._scanning_nearby: bool = False
        self._discovery_progress: int = 0
        self._discovery_status: str = "Готово"
        self._first_run: bool = not self.config.first_run_complete or len(self._devices) == 0

        self.companion = CompanionServer(
            shared_folder=self.config.shared_folder,
            port=self.config.companion_port,
            on_update=self._on_companion_update,
        )
        self.hub = DeviceHub(
            companion_devices=self.companion.devices,
            shared_folder=self.config.shared_folder,
        )
        self.scenario_engine = ScenarioEngine(self.hub)
        self.hotkeys = GlobalHotkeyManager(on_trigger=lambda sid: self._hotkeyTriggered.emit(sid))

        # Wire cross-thread signals
        self._discoveryDone.connect(self._apply_discovery_results)
        self._discoveryTick.connect(self._apply_discovery_tick)
        self._nearbyDone.connect(self._apply_nearby_results)
        self._actionCompleted.connect(self._apply_action_completed)
        self._scenarioDone.connect(self._apply_scenario_logs)
        self._hotkeyTriggered.connect(self.runScenario)

        if self.config.companion_server_enabled:
            self.companion.start()
        self.hotkeys.register_scenarios(self._scenarios, self.config.global_hotkeys_enabled)

        # Periodic light audio & battery refresh
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(max(3, self.config.poll_interval_sec) * 1000)
        self._poll_timer.timeout.connect(self._periodic_refresh)
        self._poll_timer.start()

        # Initial audio snapshot
        self.refreshAudio()

    def shutdown(self) -> None:
        self._poll_timer.stop()
        self.hotkeys.stop()
        self.companion.stop()

    def _on_companion_update(self, entry: dict[str, Any]) -> None:
        self.toastRequested.emit(f"LAN: {entry.get('name', 'Телефон')} обновлён", False)
        self.runDiscovery(False)

    # ── Serializers ───────────────────────────────────────────────────────
    def _serialize_device(self, d: DeviceInfo) -> dict[str, Any]:
        # Inject live sink volume for headphones if available
        state = dict(d.state)
        if d.category == "headphones" and d.address:
            mac_u = d.address.replace(":", "_").upper()
            for ep in self._audio_outputs:
                if mac_u in str(ep.get("id", "")).upper():
                    state["volume"] = ep.get("volume", state.get("volume", 70))
                    state["muted"] = ep.get("muted", False)
                    state["is_default"] = ep.get("is_default", False)
                    break
        return {
            "id": d.id,
            "name": d.name,
            "category": d.category,
            "connection": d.connection,
            "connected": d.connected,
            "batteryPercent": d.battery_percent if d.battery_percent is not None else -1,
            "batteryCharging": d.battery_charging,
            "batteryDetails": d.battery_details,
            "address": d.address,
            "subtitle": d.subtitle,
            "backendId": d.backend_id,
            "capabilities": [c.to_dict() for c in d.capabilities],
            "state": state,
            "pinned": d.pinned,
            "hidden": d.hidden,
            "bekenHid": bool(d.raw_meta.get("beken_hid", False)),
            "bekenAccessible": bool(d.raw_meta.get("beken_accessible", False)),
        }

    def _serialize_scenario(self, s: Scenario) -> dict[str, Any]:
        return {
            "id": s.id,
            "name": s.name,
            "hotkey": s.hotkey,
            "enabled": s.enabled,
            "description": s.description,
            "actions": [
                {
                    "id": a.id,
                    "type": a.type,
                    "params": a.params,
                    "label": describe_action(a),
                }
                for a in s.actions
            ],
        }

    # ── Properties for QML ────────────────────────────────────────────────
    @Property("QVariantList", notify=devicesChanged)
    def devices(self) -> list[dict[str, Any]]:
        visible = [
            d for d in self._devices
            if not d.hidden and (self.config.show_offline_devices or d.connected)
        ]
        return [self._serialize_device(d) for d in visible]

    @Property("QVariantList", notify=audioChanged)
    def audioStreams(self) -> list[dict[str, Any]]:
        return self._audio_streams

    @Property("QVariantList", notify=audioChanged)
    def audioOutputs(self) -> list[dict[str, Any]]:
        return self._audio_outputs

    @Property("QVariantList", notify=audioChanged)
    def audioInputs(self) -> list[dict[str, Any]]:
        return self._audio_inputs

    @Property(int, notify=audioChanged)
    def masterVolume(self) -> int:
        return self._master_volume

    @Property(bool, notify=audioChanged)
    def masterMuted(self) -> bool:
        return self._master_muted

    @Property(bool, notify=audioChanged)
    def micMuted(self) -> bool:
        return self._mic_muted

    @Property("QVariantList", notify=scenariosChanged)
    def scenarios(self) -> list[dict[str, Any]]:
        return [self._serialize_scenario(s) for s in self._scenarios]

    @Property("QVariantList", notify=logsChanged)
    def scenarioLogs(self) -> list[dict[str, Any]]:
        return self._scenario_logs

    @Property("QVariantList", constant=True)
    def actionCatalog(self) -> list[dict[str, str]]:
        return ACTION_CATALOG

    @Property("QVariantMap", notify=configChanged)
    def configMap(self) -> dict[str, Any]:
        return self.config.to_dict()

    @Property("QVariantMap", notify=themeChanged)
    def themeTokens(self) -> dict[str, Any]:
        return build_theme_tokens(self.config.theme_style, self.config.custom_accent)

    @Property("QVariantMap", constant=True)
    def platformInfo(self) -> dict[str, str]:
        return platform_summary()

    @Property(str, constant=True)
    def hotkeyMode(self) -> str:
        return self.hotkeys.mode_label

    @Property(str, notify=scenariosChanged)
    def hyprlandSnippet(self) -> str:
        return generate_hyprland_binds(self._scenarios)

    @Property(bool, notify=discoveryStateChanged)
    def discovering(self) -> bool:
        return self._discovering

    @Property(int, notify=discoveryStateChanged)
    def discoveryProgress(self) -> int:
        return self._discovery_progress

    @Property(str, notify=discoveryStateChanged)
    def discoveryStatus(self) -> str:
        return self._discovery_status

    @Property(bool, notify=nearbyChanged)
    def scanningNearby(self) -> bool:
        return self._scanning_nearby

    @Property("QVariantList", notify=nearbyChanged)
    def nearbyDevices(self) -> list[dict[str, Any]]:
        return self._nearby_devices

    @Property(bool, notify=firstRunChanged)
    def firstRun(self) -> bool:
        return self._first_run

    @Property(bool, notify=companionChanged)
    def companionRunning(self) -> bool:
        return self.companion.running

    @Property(str, notify=companionChanged)
    def companionUrl(self) -> str:
        return self.companion.url

    # ── Discovery & Onboarding ────────────────────────────────────────────
    @Slot()
    def finishOnboarding(self) -> None:
        self._first_run = False
        self.config.first_run_complete = True
        self.storage.save_config(self.config)
        self.firstRunChanged.emit()
        self.configChanged.emit()

    @Slot(bool)
    def runDiscovery(self, show_progress: bool = True) -> None:
        if self._discovering:
            return
        self._discovering = True
        if show_progress:
            self._discovery_progress = 8
            self._discovery_status = "Запуск автопоиска устройств…"
        self.discoveryStateChanged.emit()

        snapshot = list(self._devices)

        def worker() -> None:
            def cb(pct: int, msg: str) -> None:
                if show_progress:
                    self._discoveryTick.emit(pct, msg)

            found = self.hub.discover_all(existing=snapshot, on_progress=cb)
            self._discoveryDone.emit(found)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_discovery_tick(self, pct: int, msg: str) -> None:
        self._discovery_progress = pct
        self._discovery_status = msg
        self.discoveryStateChanged.emit()

    def _apply_discovery_results(self, found: list[DeviceInfo]) -> None:
        self._devices = found
        self.storage.save_devices(self._devices)
        self._discovering = False
        self._discovery_progress = 100
        self._discovery_status = f"Найдено устройств: {len(self._devices)}"
        self.discoveryStateChanged.emit()
        self.devicesChanged.emit()
        self.refreshAudio()

    @Slot()
    def scanNearbyBluetooth(self) -> None:
        if self._scanning_nearby:
            return
        self._scanning_nearby = True
        self.nearbyChanged.emit()

        def worker() -> None:
            items = self.hub.scan_nearby_bluetooth(duration_sec=5)
            self._nearbyDone.emit(items)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_nearby_results(self, items: list[dict[str, Any]]) -> None:
        self._nearby_devices = items
        self._scanning_nearby = False
        self.nearbyChanged.emit()
        if not items:
            self.toastRequested.emit("Новых Bluetooth-устройств рядом не обнаружено", False)

    @Slot(str)
    def pairBluetoothDevice(self, mac: str) -> None:
        self.toastRequested.emit(f"Подключение {mac}…", False)

        def worker() -> None:
            res = self.hub.pair_bluetooth(mac)
            self._actionCompleted.emit("", res.ok, res.message)
            if res.ok:
                found = self.hub.discover_all(existing=list(self._devices))
                self._discoveryDone.emit(found)

        threading.Thread(target=worker, daemon=True).start()

    @Slot()
    def resetRegistry(self) -> None:
        self.storage.reset_devices()
        self._devices = []
        self.devicesChanged.emit()
        self.toastRequested.emit("Реестр очищен — выполняется новый поиск…", False)
        self.runDiscovery(True)

    # ── Device commands ───────────────────────────────────────────────────
    def _find_device(self, device_id: str) -> DeviceInfo | None:
        for d in self._devices:
            if d.id == device_id:
                return d
        return None

    @Slot(str, str, str)
    def executeDeviceCommand(self, device_id: str, command: str, params_json: str = "{}") -> None:
        dev = self._find_device(device_id)
        if dev is None:
            self.toastRequested.emit("Устройство не найдено", True)
            return
        try:
            params = json.loads(params_json) if params_json else {}
        except Exception:
            params = {}

        # Optimistic local state updates for crisp UI
        if command == "set_dpi" and "dpi" in params:
            dev.state["dpi"] = int(params["dpi"])
            self.storage.save_devices(self._devices)
            self.devicesChanged.emit()
        elif command == "set_polling_rate" and "rate" in params:
            dev.state["polling_rate"] = int(params["rate"])
            self.storage.save_devices(self._devices)
            self.devicesChanged.emit()
        elif command == "set_rgb":
            if "color" in params:
                dev.state["rgb_color"] = str(params["color"])
            if "mode" in params:
                dev.state["rgb_mode"] = str(params["mode"])
            self.storage.save_devices(self._devices)
            self.devicesChanged.emit()
        elif command == "noise_mode" and "mode" in params:
            dev.state["noise_mode"] = str(params["mode"])
            self.storage.save_devices(self._devices)
            self.devicesChanged.emit()
        elif command == "set_volume" and "volume" in params:
            dev.state["volume"] = int(params["volume"])
            self.devicesChanged.emit()

        def worker() -> None:
            res = self.hub.execute_command(dev, command, params)
            if command == "query_spp_battery" and res.ok and res.data:
                dev.battery_details = {
                    k: int(v) for k, v in res.data.items() if isinstance(v, (int, float))
                }
                self.storage.save_devices(self._devices)
            if command == "read_hid_status" and res.ok and res.data:
                if "battery" in res.data:
                    dev.battery_percent = int(res.data["battery"])
                    dev.battery_charging = bool(res.data.get("charging", False))
                for k in ("dpi", "dpi_stage", "polling_rate", "rgb_color", "rgb_mode", "brightness"):
                    if k in res.data:
                        dev.state[k] = res.data[k]
                self.storage.save_devices(self._devices)
            if command in ("set_dpi", "set_rgb", "set_polling_rate") and res.ok and res.data:
                for k in ("dpi", "dpi_stage", "polling_rate", "rgb_color", "rgb_mode", "brightness"):
                    if k in res.data:
                        dev.state[k] = res.data[k]
                self.storage.save_devices(self._devices)
            if command == "install_udev" and res.ok:
                found = self.hub.discover_all(existing=list(self._devices))
                self._discoveryDone.emit(found)
            if command in ("connect", "disconnect") and res.ok:
                dev.connected = (command == "connect")
                self.storage.save_devices(self._devices)
            self._actionCompleted.emit(device_id, res.ok, res.message)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_action_completed(self, device_id: str, ok: bool, message: str) -> None:
        if message:
            self.toastRequested.emit(message, not ok)
        if device_id:
            self.devicesChanged.emit()
        self.refreshAudio()

    @Slot(str)
    def pickFileAndShare(self, device_id: str) -> None:
        path, _ = QFileDialog.getOpenFileName(None, "Выберите файл для отправки на телефон")
        if path:
            self.executeDeviceCommand(device_id, "share_file", {"path": path})

    @Slot(str)
    def togglePinDevice(self, device_id: str) -> None:
        dev = self._find_device(device_id)
        if not dev:
            return
        dev.pinned = not dev.pinned
        self.storage.save_devices(self._devices)
        self.devicesChanged.emit()

    # ── Audio Mixer ───────────────────────────────────────────────────────
    def _periodic_refresh(self) -> None:
        self.refreshAudio()
        if not self._discovering:
            self.runDiscovery(False)

    @Slot()
    def refreshAudio(self) -> None:
        def worker() -> None:
            streams = [s.to_dict() for s in self.hub.audio_backend.list_streams()]
            endpoints = self.hub.audio_backend.list_endpoints()
            outputs = [e.to_dict() for e in endpoints if e.kind == "sink"]
            inputs = [e.to_dict() for e in endpoints if e.kind == "source"]

            master_v, master_m = self._master_volume, self._master_muted
            for ep in outputs:
                if ep["is_default"]:
                    master_v = int(ep["volume"])
                    master_m = bool(ep["muted"])
                    break
            mic_m = self._mic_muted
            for ep in inputs:
                if ep["is_default"]:
                    mic_m = bool(ep["muted"])
                    break

            self._audio_streams = streams
            self._audio_outputs = outputs
            self._audio_inputs = inputs
            self._master_volume = master_v
            self._master_muted = master_m
            self._mic_muted = mic_m
            self.audioChanged.emit()
            self.devicesChanged.emit()

        threading.Thread(target=worker, daemon=True).start()

    @Slot("QVariantList", int)
    def setStreamVolume(self, stream_ids: list[Any], volume: int) -> None:
        ids = [str(x) for x in stream_ids]
        for s in self._audio_streams:
            if s.get("stream_ids") == ids:
                s["volume"] = volume
        self.audioChanged.emit()

        def worker() -> None:
            self.hub.audio_backend.set_stream_volume(ids, volume)

        threading.Thread(target=worker, daemon=True).start()

    @Slot("QVariantList", bool)
    def setStreamMute(self, stream_ids: list[Any], muted: bool) -> None:
        ids = [str(x) for x in stream_ids]
        for s in self._audio_streams:
            if s.get("stream_ids") == ids:
                s["muted"] = muted
        self.audioChanged.emit()

        def worker() -> None:
            self.hub.audio_backend.set_stream_mute(ids, muted)

        threading.Thread(target=worker, daemon=True).start()

    @Slot(int)
    def setMasterVolume(self, volume: int) -> None:
        self._master_volume = max(0, min(150, int(volume)))
        self.audioChanged.emit()

        def worker() -> None:
            self.hub.audio_backend.set_endpoint_volume("", "sink", self._master_volume)

        threading.Thread(target=worker, daemon=True).start()

    @Slot(bool)
    def setMasterMute(self, muted: bool) -> None:
        self._master_muted = muted
        self.audioChanged.emit()

        def worker() -> None:
            self.hub.audio_backend.set_endpoint_mute("", "sink", muted)

        threading.Thread(target=worker, daemon=True).start()

    @Slot()
    def toggleMicMute(self) -> None:
        target = not self._mic_muted
        self._mic_muted = target
        self.audioChanged.emit()

        def worker() -> None:
            res = self.hub.audio_backend.set_mic_mute(target)
            self._actionCompleted.emit("", res.ok, res.message)

        threading.Thread(target=worker, daemon=True).start()

    @Slot(str)
    def setDefaultSink(self, sink_id: str) -> None:
        def worker() -> None:
            res = self.hub.audio_backend.set_default_sink(sink_id)
            self._actionCompleted.emit("", res.ok, res.message)

        threading.Thread(target=worker, daemon=True).start()

    # ── Scenarios & Hotkeys ───────────────────────────────────────────────
    @Slot(str)
    def runScenario(self, scenario_id: str) -> None:
        sc = next((s for s in self._scenarios if s.id == scenario_id), None)
        if not sc:
            return
        self.toastRequested.emit(f"Запуск: {sc.name}…", False)

        def worker() -> None:
            logs = self.scenario_engine.run(sc, self._devices)
            self.storage.save_scenarios(self._scenarios)
            self.storage.save_devices(self._devices)
            self._scenarioDone.emit(logs)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_scenario_logs(self, new_logs: list[dict[str, Any]]) -> None:
        self._scenario_logs = (new_logs + self._scenario_logs)[:25]
        self.logsChanged.emit()
        self.devicesChanged.emit()
        self.refreshAudio()
        if new_logs:
            all_ok = all(item.get("ok") for item in new_logs)
            if all_ok:
                self.toastRequested.emit(f"Сценарий «{new_logs[0]['scenario']}» выполнен", False)
            else:
                failed = next((item["message"] for item in new_logs if not item.get("ok")), "Часть шагов не выполнена")
                self.toastRequested.emit(failed, True)

    @Slot(str)
    def saveScenario(self, scenario_json: str) -> None:
        try:
            data = json.loads(scenario_json)
            sc_id = str(data.get("id") or f"sc_{uuid.uuid4().hex[:8]}")
            actions = [
                ScenarioAction(type=str(a["type"]), params=dict(a.get("params", {})))
                for a in data.get("actions", [])
                if a.get("type")
            ]
            sc = Scenario(
                id=sc_id,
                name=str(data.get("name", "Новый сценарий")).strip() or "Новый сценарий",
                hotkey=normalize_hotkey(str(data.get("hotkey", ""))),
                enabled=bool(data.get("enabled", True)),
                description=str(data.get("description", "")),
                actions=actions,
            )
            idx = next((i for i, existing in enumerate(self._scenarios) if existing.id == sc_id), -1)
            if idx >= 0:
                self._scenarios[idx] = sc
            else:
                self._scenarios.append(sc)
            self.storage.save_scenarios(self._scenarios)
            self.hotkeys.register_scenarios(self._scenarios, self.config.global_hotkeys_enabled)
            self.scenariosChanged.emit()
            self.toastRequested.emit(f"Сценарий «{sc.name}» сохранён", False)
        except Exception as exc:
            self.toastRequested.emit(f"Ошибка сохранения сценария: {exc}", True)

    @Slot(str, bool)
    def toggleScenarioEnabled(self, scenario_id: str, enabled: bool) -> None:
        for s in self._scenarios:
            if s.id == scenario_id:
                s.enabled = enabled
                break
        self.storage.save_scenarios(self._scenarios)
        self.hotkeys.register_scenarios(self._scenarios, self.config.global_hotkeys_enabled)
        self.scenariosChanged.emit()

    @Slot(str)
    def deleteScenario(self, scenario_id: str) -> None:
        self._scenarios = [s for s in self._scenarios if s.id != scenario_id]
        self.storage.save_scenarios(self._scenarios)
        self.hotkeys.register_scenarios(self._scenarios, self.config.global_hotkeys_enabled)
        self.scenariosChanged.emit()
        self.toastRequested.emit("Сценарий удалён", False)

    @Slot(str)
    def handleInAppHotkey(self, combo: str) -> None:
        norm = normalize_hotkey(combo)
        for s in self._scenarios:
            if s.enabled and normalize_hotkey(s.hotkey) == norm:
                self.runScenario(s.id)
                return

    # ── Settings & Utilities ──────────────────────────────────────────────
    @Slot(str, "QVariant")
    def updateConfig(self, key: str, value: Any) -> None:
        if not hasattr(self.config, key):
            return
        setattr(self.config, key, value)
        self.storage.save_config(self.config)
        if key == "autostart_enabled":
            res = set_autostart(bool(value))
            self.toastRequested.emit(res.message, not res.ok)
        elif key == "global_hotkeys_enabled":
            self.hotkeys.register_scenarios(self._scenarios, bool(value))
        elif key == "shared_folder":
            self.hub.set_shared_folder(str(value))
            self.companion.shared_folder = Path(str(value))
        elif key == "poll_interval_sec":
            self._poll_timer.setInterval(max(3, int(value)) * 1000)
        elif key in ("theme_style", "custom_accent", "corner_style", "card_sheen", "glass_opacity"):
            self.themeChanged.emit()
        self.configChanged.emit()

    @Slot(bool)
    def toggleCompanionServer(self, enabled: bool) -> None:
        self.config.companion_server_enabled = enabled
        self.storage.save_config(self.config)
        if enabled:
            ok = self.companion.start()
            self.toastRequested.emit(
                f"LAN-сервер запущен: {self.companion.url}" if ok else "Не удалось открыть порт 48721",
                not ok,
            )
        else:
            self.companion.stop()
            self.toastRequested.emit("LAN-сервер остановлен", False)
        self.companionChanged.emit()
        self.configChanged.emit()

    @Slot()
    def openSharedFolder(self) -> None:
        folder = Path(self.config.shared_folder)
        folder.mkdir(parents=True, exist_ok=True)
        res = open_path(str(folder))
        if not res.ok:
            self.toastRequested.emit(res.message, True)

    @Slot(str)
    def copyToClipboard(self, text: str) -> None:
        cb = QGuiApplication.clipboard()
        if cb:
            cb.setText(text)
            self.toastRequested.emit("Скопировано в буфер обмена", False)
