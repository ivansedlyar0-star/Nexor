"""Windows Bluetooth device provider via PowerShell PnP / WinRT battery properties."""

from __future__ import annotations

import json
from typing import Any

from backends import galaxy_buds
from backends.base import ActionResult, DeviceProvider, IS_WINDOWS, clean_device_name, run_cmd
from core.models import ConnectionType, DeviceCapability, DeviceCategory, DeviceInfo


class WindowsBluetoothProvider(DeviceProvider):
    """Discovers paired Bluetooth devices and battery levels on Windows 10/11."""

    provider_id = "win_bt"

    def discover(self) -> list[DeviceInfo]:
        if not IS_WINDOWS:
            return []
        ps = (
            "$devs = Get-PnpDevice -Class Bluetooth | Where-Object { $_.FriendlyName -and $_.InstanceId -match 'BTHENUM|BTHLE' }; "
            "$out = foreach ($d in $devs) { "
            "  $batt = $null; "
            "  try { "
            "    $p = Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName '{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2' -ErrorAction SilentlyContinue; "
            "    if ($p -and $p.Data -ne $null) { $batt = [int]$p.Data } "
            "  } catch {}; "
            "  [PSCustomObject]@{ Name = $d.FriendlyName; Id = $d.InstanceId; Status = $d.Status; Battery = $batt } "
            "}; "
            "$out | ConvertTo-Json -Compress"
        )
        try:
            res = run_cmd(["powershell", "-NoProfile", "-Command", ps], timeout=8.0)
            if res.returncode != 0 or not res.stdout.strip():
                return []
            raw = json.loads(res.stdout)
            items = raw if isinstance(raw, list) else [raw]
        except Exception:
            return []

        devices: list[DeviceInfo] = []
        seen: set[str] = set()
        for item in items:
            name = clean_device_name(str(item.get("Name", "")))
            if not name or name.lower() in seen or "enumerator" in name.lower():
                continue
            seen.add(name.lower())
            low = name.lower()
            category = DeviceCategory.OTHER.value
            if any(k in low for k in ("buds", "airpods", "headphone", "headset", "wh-", "wf-")):
                category = DeviceCategory.HEADPHONES.value
            elif "mouse" in low:
                category = DeviceCategory.MOUSE.value
            elif "keyboard" in low:
                category = DeviceCategory.KEYBOARD.value
            elif "speaker" in low or "jbl" in low:
                category = DeviceCategory.SPEAKER.value
            battery = item.get("Battery")
            connected = str(item.get("Status", "")).upper() == "OK"
            caps = [
                DeviceCapability("battery", "Уровень заряда", "Windows PnP DEVPKEY", battery is not None),
                DeviceCapability("bt_connect", "Настройки Bluetooth", "ms-settings:bluetooth", True),
            ]
            if category == DeviceCategory.HEADPHONES.value:
                is_buds = "buds" in low
                caps.append(
                    DeviceCapability(
                        "noise_control",
                        "Шумоподавление (ANC / Прозрачность)",
                        "Galaxy Buds SPP" if is_buds else "Требуется драйвер",
                        supported=is_buds,
                        experimental=is_buds,
                    )
                )
            devices.append(
                DeviceInfo(
                    id=f"winbt:{low.replace(' ', '_')[:32]}",
                    name=name,
                    category=category,
                    connection=ConnectionType.BLUETOOTH.value,
                    connected=connected,
                    battery_percent=int(battery) if isinstance(battery, (int, float)) else None,
                    address=str(item.get("Id", "")),
                    subtitle=f"Bluetooth • {battery}%" if battery is not None else "Bluetooth",
                    backend_id=self.provider_id,
                    capabilities=caps,
                    raw_meta={"is_galaxy_buds": "buds" in low},
                )
            )
        return devices

    def scan_nearby(self, duration_sec: int = 5) -> list[dict[str, Any]]:
        return []

    def execute(self, device: DeviceInfo, command: str, params: dict[str, Any]) -> ActionResult:
        if command in ("connect", "disconnect"):
            try:
                import os

                os.startfile("ms-settings:bluetooth")  # type: ignore[attr-defined]
                return ActionResult(True, "Открыты параметры Bluetooth Windows")
            except Exception as exc:
                return ActionResult(False, str(exc))
        if command == "noise_mode" and device.raw_meta.get("is_galaxy_buds"):
            return galaxy_buds.set_noise_mode(device.address, str(params.get("mode", "off")))
        return super().execute(device, command, params)
