"""Unified device auto-discovery, capability matching, and command router."""

from __future__ import annotations

import time
from typing import Any, Callable

from backends.audio_linux import LinuxAudioMixerBackend
from backends.audio_windows import WindowsAudioMixerBackend
from backends.base import ActionResult, AudioMixerBackend, DeviceProvider, IS_WINDOWS
from backends.bluetooth_windows import WindowsBluetoothProvider
from backends.bluez_linux import LinuxBluetoothProvider
from backends.hid_peripherals import HidPeripheralProvider
from backends.mobile_lan import MobileLanProvider
from backends.other_devices import OtherDevicesProvider
from core.models import DeviceCategory, DeviceInfo


CATEGORY_SORT_ORDER: dict[str, int] = {
    DeviceCategory.PHONE.value: 0,
    DeviceCategory.MOUSE.value: 1,
    DeviceCategory.HEADPHONES.value: 2,
    DeviceCategory.KEYBOARD.value: 3,
    DeviceCategory.SPEAKER.value: 4,
    DeviceCategory.PRINTER.value: 5,
    DeviceCategory.CAMERA.value: 6,
    DeviceCategory.LAPTOP.value: 7,
    DeviceCategory.OTHER.value: 8,
}


def create_audio_backend() -> AudioMixerBackend:
    if IS_WINDOWS:
        return WindowsAudioMixerBackend()
    return LinuxAudioMixerBackend()


class DeviceHub:
    """Owns all platform providers, merges discovered state, and routes commands."""

    def __init__(self, companion_devices: dict[str, dict[str, Any]] | None = None, shared_folder: str = "") -> None:
        self.audio_backend: AudioMixerBackend = create_audio_backend()
        self.bt_provider = WindowsBluetoothProvider() if IS_WINDOWS else LinuxBluetoothProvider()
        self.hid_provider = HidPeripheralProvider()
        self.mobile_provider = MobileLanProvider(companion_devices=companion_devices, shared_folder=shared_folder)
        self.other_provider = OtherDevicesProvider(self.audio_backend)

        self.providers: dict[str, DeviceProvider] = {
            self.bt_provider.provider_id: self.bt_provider,
            self.hid_provider.provider_id: self.hid_provider,
            self.mobile_provider.provider_id: self.mobile_provider,
            self.other_provider.provider_id: self.other_provider,
        }

    def set_shared_folder(self, folder: str) -> None:
        self.mobile_provider.shared_folder = folder

    def discover_all(
        self,
        existing: list[DeviceInfo] | None = None,
        on_progress: Callable[[int, str], None] | None = None,
    ) -> list[DeviceInfo]:
        """Scan all device classes, match working commands, and merge with persisted state."""
        existing_map = {d.id: d for d in (existing or [])}
        steps: list[tuple[int, str, DeviceProvider]] = [
            (20, "Поиск Bluetooth-наушников и батарей…", self.bt_provider),
            (45, "Поиск мышей, клавиатур и USB/HID…", self.hid_provider),
            (70, "Поиск смартфонов в локальной сети…", self.mobile_provider),
            (90, "Проверка колонок, принтеров и питания…", self.other_provider),
        ]
        found: dict[str, DeviceInfo] = {}
        for pct, label, provider in steps:
            if on_progress:
                on_progress(pct, label)
            try:
                items = provider.discover()
            except Exception:
                items = []
            for dev in items:
                if dev.id in existing_map:
                    prev = existing_map[dev.id]
                    dev.pinned = prev.pinned
                    dev.hidden = prev.hidden
                    # Start with provider defaults, then KEEP user/live-synced state
                    # (fixes noise_mode/dpi/rgb/polling snapping back on periodic refresh!)
                    merged_state = dict(dev.state)
                    for k, v in prev.state.items():
                        merged_state[k] = v
                    # Always take fresh live audio sink telemetry from PipeWire/WASAPI
                    for live_key in ("volume", "muted", "is_default", "endpoint_id"):
                        if live_key in dev.state:
                            merged_state[live_key] = dev.state[live_key]
                    dev.state = merged_state
                    if dev.battery_percent is None and prev.battery_percent is not None:
                        dev.battery_percent = prev.battery_percent
                        dev.battery_charging = prev.battery_charging
                    if prev.battery_details and not dev.battery_details:
                        dev.battery_details = dict(prev.battery_details)
                dev.last_seen = time.time()
                found[dev.id] = dev

        # Keep previously known paired Bluetooth / LAN devices as offline if momentarily disconnected
        for dev_id, prev in existing_map.items():
            if dev_id not in found and prev.connection in ("bluetooth", "lan"):
                prev.connected = False
                if prev.subtitle and "Не в сети" not in prev.subtitle:
                    prev.subtitle = f"{prev.connection.upper()} • Не в сети"
                found[dev_id] = prev

        if on_progress:
            on_progress(100, "Готово! Команды для устройств подобраны.")

        devices = list(found.values())
        devices.sort(
            key=lambda d: (
                0 if d.pinned else 1,
                0 if d.connected else 1,
                CATEGORY_SORT_ORDER.get(d.category, 99),
                d.name.lower(),
            )
        )
        return devices

    def scan_nearby_bluetooth(self, duration_sec: int = 5) -> list[dict[str, Any]]:
        if hasattr(self.bt_provider, "scan_nearby"):
            return self.bt_provider.scan_nearby(duration_sec=duration_sec)
        return []

    def pair_bluetooth(self, mac: str) -> ActionResult:
        if hasattr(self.bt_provider, "pair_and_connect"):
            return self.bt_provider.pair_and_connect(mac)
        return ActionResult(False, "Открытие системного сопряжения не поддерживается")

    def execute_command(self, device: DeviceInfo, command: str, params: dict[str, Any]) -> ActionResult:
        # Headset volume / default sink shortcuts route directly through audio backend
        if command == "headset_volume":
            sink = self._find_matching_sink(device)
            vol = int(params.get("volume", 50))
            return self.audio_backend.set_endpoint_volume(sink or "", "sink", vol)
        if command == "headset_set_default":
            sink = self._find_matching_sink(device)
            if not sink:
                return ActionResult(False, "Аудиовыход этих наушников сейчас не активен")
            return self.audio_backend.set_default_sink(sink)
        if command == "mic_mute":
            return self.audio_backend.set_mic_mute(params.get("muted"))

        provider = self.providers.get(device.backend_id)
        if provider is None:
            return ActionResult(False, f"Провайдер «{device.backend_id}» не найден")
        return provider.execute(device, command, params)

    def _find_matching_sink(self, device: DeviceInfo) -> str | None:
        mac_underscored = device.address.replace(":", "_").upper()
        name_low = device.name.lower()
        endpoints = self.audio_backend.list_endpoints()
        for ep in endpoints:
            if ep.kind != "sink":
                continue
            if mac_underscored and mac_underscored in ep.name.upper():
                return ep.id
            if name_low and name_low in ep.description.lower():
                return ep.id
        return None
