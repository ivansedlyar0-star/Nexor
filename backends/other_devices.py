"""Speakers, audio outputs, printers, laptop battery, and misc system devices."""

from __future__ import annotations

import json
import shutil
from typing import Any

from backends.base import ActionResult, AudioMixerBackend, DeviceProvider, IS_LINUX, IS_WINDOWS, clean_device_name, run_cmd
from backends.window_effects import open_path
from core.models import ConnectionType, DeviceCapability, DeviceCategory, DeviceInfo


class OtherDevicesProvider(DeviceProvider):
    """Discovers speakers/audio sinks, printers, and system battery devices."""

    provider_id = "other"

    def __init__(self, audio_backend: AudioMixerBackend) -> None:
        self.audio_backend = audio_backend

    def discover(self) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        devices.extend(self._discover_audio_sinks())
        devices.extend(self._discover_printers())
        devices.extend(self._discover_system_battery())
        return devices

    def _discover_audio_sinks(self) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        for ep in self.audio_backend.list_endpoints():
            if ep.kind != "sink":
                continue
            # Skip bluez headsets here because Bluetooth provider already represents them
            if ep.name.startswith("bluez_output."):
                continue
            desc = clean_device_name(ep.description or ep.name, "Динамики")
            caps = [
                DeviceCapability("audio_volume", "Громкость", "PipeWire / WASAPI", True),
                DeviceCapability("audio_mute", "Выключить звук", "PipeWire / WASAPI", True),
                DeviceCapability("set_default_sink", "Выход по умолчанию", "PipeWire / WASAPI", True),
            ]
            devices.append(
                DeviceInfo(
                    id=f"sink:{ep.id}",
                    name=desc,
                    category=DeviceCategory.SPEAKER.value,
                    connection=ConnectionType.AUDIO.value,
                    connected=True,
                    address=ep.id,
                    subtitle="По умолчанию" if ep.is_default else "Аудиовыход",
                    backend_id=self.provider_id,
                    capabilities=caps,
                    state={
                        "volume": ep.volume,
                        "muted": ep.muted,
                        "is_default": ep.is_default,
                        "endpoint_id": ep.id,
                    },
                )
            )
        return devices

    def _discover_printers(self) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        if IS_LINUX and shutil.which("lpstat"):
            try:
                res = run_cmd(["lpstat", "-p"], timeout=3.0)
                for line in res.stdout.splitlines():
                    if not line.startswith("printer "):
                        continue
                    parts = line.split()
                    if len(parts) < 2:
                        continue
                    name = parts[1]
                    online = "disabled" not in line.lower()
                    devices.append(
                        DeviceInfo(
                            id=f"printer:{name}",
                            name=name,
                            category=DeviceCategory.PRINTER.value,
                            connection=ConnectionType.LAN.value,
                            connected=online,
                            address=name,
                            subtitle="Принтер • Готов" if online else "Принтер • Пауза",
                            backend_id=self.provider_id,
                            capabilities=[
                                DeviceCapability("printer_queue", "Очередь печати", "CUPS / lpstat", True),
                                DeviceCapability("printer_test", "Пробная страница", "lp", shutil.which("lp") is not None),
                            ],
                        )
                    )
            except Exception:
                pass
        elif IS_WINDOWS:
            ps = "Get-Printer | Select-Object Name, PrinterStatus, PortName | ConvertTo-Json -Compress"
            try:
                res = run_cmd(["powershell", "-NoProfile", "-Command", ps], timeout=5.0)
                if res.returncode == 0 and res.stdout.strip():
                    raw = json.loads(res.stdout)
                    items = raw if isinstance(raw, list) else [raw]
                    for item in items:
                        name = clean_device_name(str(item.get("Name", "")))
                        if not name:
                            continue
                        port = str(item.get("PortName", ""))
                        devices.append(
                            DeviceInfo(
                                id=f"printer:{name}",
                                name=name,
                                category=DeviceCategory.PRINTER.value,
                                connection=ConnectionType.LAN.value if "IP_" in port or "WSD" in port else ConnectionType.USB.value,
                                connected=True,
                                address=port,
                                subtitle=f"Принтер • {port}" if port else "Принтер Windows",
                                backend_id=self.provider_id,
                                capabilities=[
                                    DeviceCapability("printer_queue", "Параметры принтера", "Windows Spooler", True),
                                ],
                            )
                        )
            except Exception:
                pass
        return devices

    def _discover_system_battery(self) -> list[DeviceInfo]:
        try:
            import psutil

            batt = psutil.sensors_battery()
            if batt is None:
                return []
            pct = max(0, min(100, round(batt.percent)))
            charging = bool(batt.power_plugged)
            return [
                DeviceInfo(
                    id="sys:battery",
                    name="Питание ПК",
                    category=DeviceCategory.LAPTOP.value,
                    connection=ConnectionType.SYSTEM.value,
                    connected=True,
                    battery_percent=pct,
                    battery_charging=charging,
                    address="ACPI / UPower",
                    subtitle="От сети" if charging else "От батареи",
                    backend_id=self.provider_id,
                    capabilities=[
                        DeviceCapability("battery", "Заряд и статус питания", "psutil / ACPI", True),
                    ],
                )
            ]
        except Exception:
            return []

    def execute(self, device: DeviceInfo, command: str, params: dict[str, Any]) -> ActionResult:
        if command == "set_volume":
            vol = int(params.get("volume", 50))
            return self.audio_backend.set_endpoint_volume(device.address, "sink", vol)
        if command == "set_mute":
            muted = bool(params.get("muted", False))
            return self.audio_backend.set_endpoint_mute(device.address, "sink", muted)
        if command == "set_default_sink":
            return self.audio_backend.set_default_sink(device.address)
        if command == "printer_queue":
            if IS_WINDOWS:
                return open_path("ms-settings:printers")
            return open_path("http://localhost:631/printers/")
        if command == "printer_test" and IS_LINUX and shutil.which("lp"):
            res = run_cmd(["lp", "-d", device.address, "/usr/share/cups/data/testprint"], timeout=5.0)
            return ActionResult(res.returncode == 0, "Отправлено в печать" if res.returncode == 0 else res.stderr.strip())
        return super().execute(device, command, params)
