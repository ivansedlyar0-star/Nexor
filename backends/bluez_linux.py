"""Linux BlueZ D-Bus + UPower + bluetoothctl backend for Bluetooth devices."""

from __future__ import annotations

import shutil
from typing import Any

from backends import galaxy_buds
from backends.base import ActionResult, DeviceProvider, clean_device_name, run_cmd
from core.models import ConnectionType, DeviceCapability, DeviceCategory, DeviceInfo


def _classify_bt_device(icon: str, name: str, device_class: int) -> str:
    low_name = name.lower()
    low_icon = icon.lower()
    if "headset" in low_icon or "headphone" in low_icon or any(
        k in low_name for k in ("buds", "airpods", "wh-", "wf-", "headphone", "headset", "наушн", "гарнит")
    ):
        return DeviceCategory.HEADPHONES.value
    if "audio-card" in low_icon or "speaker" in low_icon or any(
        k in low_name for k in ("speaker", "jbl", "soundbar", "колонк")
    ):
        return DeviceCategory.SPEAKER.value
    if "mouse" in low_icon or "mouse" in low_name or "мыш" in low_name:
        return DeviceCategory.MOUSE.value
    if "keyboard" in low_icon or "keyboard" in low_name or "клав" in low_name:
        return DeviceCategory.KEYBOARD.value
    if "phone" in low_icon or any(k in low_name for k in ("galaxy s", "iphone", "pixel", "xiaomi", "phone")):
        return DeviceCategory.PHONE.value
    # Fallback major class bits (Bluetooth CoD)
    major = (device_class >> 8) & 0x1F
    if major == 4:
        return DeviceCategory.HEADPHONES.value
    if major == 5:
        return DeviceCategory.MOUSE.value
    if major == 2:
        return DeviceCategory.PHONE.value
    return DeviceCategory.OTHER.value


class LinuxBluetoothProvider(DeviceProvider):
    """Reads paired/connected Bluetooth devices and live battery via BlueZ D-Bus."""

    provider_id = "bluez"

    def _query_upower_batteries(self) -> dict[str, tuple[int, bool]]:
        """Map MAC address (upper with colons) -> (percent, is_charging) from UPower."""
        result: dict[str, tuple[int, bool]] = {}
        try:
            import dbus  # type: ignore[import-not-found]

            bus = dbus.SystemBus()
            upower = bus.get_object("org.freedesktop.UPower", "/org/freedesktop/UPower")
            iface = dbus.Interface(upower, "org.freedesktop.UPower")
            for path in iface.EnumerateDevices():
                p_str = str(path)
                if "dev_" not in p_str:
                    continue
                props = dbus.Interface(
                    bus.get_object("org.freedesktop.UPower", path),
                    "org.freedesktop.DBus.Properties",
                ).GetAll("org.freedesktop.UPower.Device")
                pct = props.get("Percentage")
                state = int(props.get("State", 0))
                if pct is not None:
                    mac_part = p_str.split("dev_", 1)[1].replace("_", ":").upper()
                    result[mac_part] = (max(0, min(100, round(float(pct)))), state == 1)
        except Exception:
            pass
        return result

    def discover(self) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        upower_map = self._query_upower_batteries()
        try:
            import dbus  # type: ignore[import-not-found]

            bus = dbus.SystemBus()
            om = dbus.Interface(bus.get_object("org.bluez", "/"), "org.freedesktop.DBus.ObjectManager")
            managed = om.GetManagedObjects()
        except Exception:
            return self._discover_via_cli(upower_map)

        for path, ifaces in managed.items():
            if "org.bluez.Device1" not in ifaces:
                continue
            dev = ifaces["org.bluez.Device1"]
            if not bool(dev.get("Paired", False)) and not bool(dev.get("Connected", False)):
                continue
            mac = str(dev.get("Address", "")).upper()
            raw_name = str(dev.get("Alias") or dev.get("Name") or mac)
            name = clean_device_name(raw_name, mac or "Bluetooth-устройство")
            icon = str(dev.get("Icon", ""))
            cod = int(dev.get("Class", 0))
            connected = bool(dev.get("Connected", False))
            uuids = [str(u) for u in dev.get("UUIDs", [])]
            category = _classify_bt_device(icon, name, cod)

            battery: int | None = None
            charging = False
            batt_iface = ifaces.get("org.bluez.Battery1")
            if batt_iface and "Percentage" in batt_iface:
                battery = max(0, min(100, int(batt_iface["Percentage"])))
            elif mac in upower_map:
                battery, charging = upower_map[mac]

            caps: list[DeviceCapability] = [
                DeviceCapability(
                    key="bt_connect",
                    label="Подключение / Отключение",
                    backend="BlueZ D-Bus",
                    supported=True,
                )
            ]
            if battery is not None or connected:
                caps.append(
                    DeviceCapability(
                        key="battery",
                        label="Уровень заряда",
                        backend="BlueZ Battery1 / UPower",
                        supported=(battery is not None),
                        note="" if battery is not None else "Появится после подключения",
                    )
                )

            is_buds = galaxy_buds.is_galaxy_buds_uuids(uuids)
            if category == DeviceCategory.HEADPHONES.value:
                caps.append(
                    DeviceCapability(
                        key="audio_volume",
                        label="Громкость и микрофон",
                        backend="PipeWire / PulseAudio",
                        supported=True,
                    )
                )
                caps.append(
                    DeviceCapability(
                        key="noise_control",
                        label="Шумоподавление (ANC / Прозрачность)",
                        backend="Galaxy Buds SPP" if is_buds else "headsetcontrol",
                        supported=is_buds,
                        experimental=is_buds,
                        note=(
                            "Экспериментальный RFCOMM SPP (не прерывает звук)"
                            if is_buds
                            else "Модель не сообщает совместимый SPP-профиль"
                        ),
                    )
                )
                if is_buds:
                    caps.append(
                        DeviceCapability(
                            key="spp_battery",
                            label="Заряд L / R / Кейс",
                            backend="Galaxy Buds SPP",
                            supported=True,
                            experimental=True,
                            note="Запрашивается вручную по нажатию",
                        )
                    )

            subtitle = "Bluetooth • Подключено" if connected else "Bluetooth • Сопряжено"
            if battery is not None:
                subtitle = f"Bluetooth • {battery}%"
            devices.append(
                DeviceInfo(
                    id=f"bt:{mac.lower()}",
                    name=name,
                    category=category,
                    connection=ConnectionType.BLUETOOTH.value,
                    connected=connected,
                    battery_percent=battery,
                    battery_charging=charging,
                    address=mac,
                    subtitle=subtitle,
                    backend_id=self.provider_id,
                    capabilities=caps,
                    state={"noise_mode": "off"},
                    raw_meta={
                        "dbus_path": str(path),
                        "uuids": uuids,
                        "is_galaxy_buds": is_buds,
                    },
                )
            )
        return devices

    def _discover_via_cli(self, upower_map: dict[str, tuple[int, bool]]) -> list[DeviceInfo]:
        if not shutil.which("bluetoothctl"):
            return []
        devices: list[DeviceInfo] = []
        try:
            res = run_cmd(["bluetoothctl", "devices", "Paired"], timeout=4.0)
            if res.returncode != 0:
                res = run_cmd(["bluetoothctl", "devices"], timeout=4.0)
            for line in res.stdout.splitlines():
                parts = line.split(" ", 2)
                if len(parts) < 3 or parts[0] != "Device":
                    continue
                mac = parts[1].upper()
                name = clean_device_name(parts[2], mac)
                batt, charging = upower_map.get(mac, (None, False))
                devices.append(
                    DeviceInfo(
                        id=f"bt:{mac.lower()}",
                        name=name,
                        category=_classify_bt_device("", name, 0),
                        connection=ConnectionType.BLUETOOTH.value,
                        connected=mac in upower_map,
                        battery_percent=batt,
                        battery_charging=charging,
                        address=mac,
                        subtitle="Bluetooth",
                        backend_id=self.provider_id,
                        capabilities=[
                            DeviceCapability("bt_connect", "Подключение", "bluetoothctl", True),
                            DeviceCapability("battery", "Заряд", "UPower", batt is not None),
                        ],
                    )
                )
        except Exception:
            pass
        return devices

    def scan_nearby(self, duration_sec: int = 5) -> list[dict[str, Any]]:
        """Actively scan for new Bluetooth devices to pair via Settings."""
        found: list[dict[str, Any]] = []
        if not shutil.which("bluetoothctl"):
            return found
        try:
            run_cmd(["bluetoothctl", "--timeout", str(duration_sec), "scan", "on"], timeout=duration_sec + 3.0)
            res = run_cmd(["bluetoothctl", "devices"], timeout=4.0)
            paired_res = run_cmd(["bluetoothctl", "devices", "Paired"], timeout=4.0)
            paired_macs = {
                line.split(" ", 2)[1].upper()
                for line in paired_res.stdout.splitlines()
                if line.startswith("Device ") and len(line.split(" ", 2)) >= 3
            }
            for line in res.stdout.splitlines():
                parts = line.split(" ", 2)
                if len(parts) < 3 or parts[0] != "Device":
                    continue
                mac = parts[1].upper()
                name = clean_device_name(parts[2], mac)
                # Skip unnamed random MACs
                if name.replace(":", "-") == mac.replace(":", "-"):
                    continue
                found.append(
                    {
                        "address": mac,
                        "name": name,
                        "paired": mac in paired_macs,
                        "connection": "bluetooth",
                    }
                )
        except Exception:
            pass
        return found

    def pair_and_connect(self, mac: str) -> ActionResult:
        if not shutil.which("bluetoothctl"):
            return ActionResult(False, "bluetoothctl не найден")
        try:
            run_cmd(["bluetoothctl", "trust", mac], timeout=4.0)
            run_cmd(["bluetoothctl", "pair", mac], timeout=12.0)
            res = run_cmd(["bluetoothctl", "connect", mac], timeout=12.0)
            if res.returncode == 0 or "Connection successful" in res.stdout:
                return ActionResult(True, f"Устройство {mac} подключено")
            return ActionResult(False, res.stdout.strip() or res.stderr.strip() or "Не удалось подключиться")
        except Exception as exc:
            return ActionResult(False, str(exc))

    def execute(self, device: DeviceInfo, command: str, params: dict[str, Any]) -> ActionResult:
        mac = device.address
        if command == "connect":
            if not shutil.which("bluetoothctl"):
                return ActionResult(False, "bluetoothctl не найден")
            res = run_cmd(["bluetoothctl", "connect", mac], timeout=10.0)
            ok = res.returncode == 0 or "Connection successful" in res.stdout
            return ActionResult(ok, "Подключено" if ok else (res.stdout.strip() or res.stderr.strip() or "Ошибка"))
        if command == "disconnect":
            if not shutil.which("bluetoothctl"):
                return ActionResult(False, "bluetoothctl не найден")
            res = run_cmd(["bluetoothctl", "disconnect", mac], timeout=8.0)
            ok = res.returncode == 0
            return ActionResult(ok, "Отключено" if ok else (res.stdout.strip() or res.stderr.strip() or "Ошибка"))
        if command == "noise_mode":
            mode = str(params.get("mode", "off"))
            if device.raw_meta.get("is_galaxy_buds"):
                return galaxy_buds.set_noise_mode(mac, mode)
            if shutil.which("headsetcontrol"):
                level = "128" if mode == "ambient" else "0"
                res = run_cmd(["headsetcontrol", "-s", level], timeout=4.0)
                if res.returncode == 0:
                    return ActionResult(True, f"Режим обновлён через HeadsetControl: {mode}")
                return ActionResult(False, res.stderr.strip() or "HeadsetControl не поддержал модель")
            return ActionResult(
                False,
                "Для этой гарнитуры не найден протокол шумоподавления (попробуйте Galaxy Buds / HeadsetControl).",
            )
        if command == "query_spp_battery":
            if not device.raw_meta.get("is_galaxy_buds"):
                return ActionResult(False, "SPP-телеметрия доступна только для совместимых Galaxy Buds")
            return galaxy_buds.query_extended_battery(mac)
        return super().execute(device, command, params)
