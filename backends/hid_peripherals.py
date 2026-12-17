"""Mice, keyboards, and USB/2.4G HID peripherals discovery & real command backends."""

from __future__ import annotations

import json
import re
import shutil
import socket
from pathlib import Path
from typing import Any

from backends import beken_mouse_hid
from backends.base import ActionResult, DeviceProvider, IS_LINUX, IS_WINDOWS, clean_device_name, run_cmd
from core.models import ConnectionType, DeviceCapability, DeviceCategory, DeviceInfo


_LSUSB_RE = re.compile(r"Bus\s+\d+\s+Device\s+\d+:\s+ID\s+([0-9a-fA-F]{4}):([0-9a-fA-F]{4})\s+(.*)")
_IGNORE_USB_KEYWORDS = (
    "root hub",
    "card reader",
    "fingerprint",
    "wireless_device",
    "bluetooth",
    "integrated camera",
    "webcam",
    "ethernet",
    "hub",
)
_MOUSE_KEYWORDS = (
    "mouse",
    "g11",
    "furycube",
    "logitech",
    "razer",
    "steelseries",
    "lamzu",
    "pulsar",
    "attack shark",
    "xenta",
    "deathadder",
    "viper",
    "superlight",
    "g pro",
    "мыш",
)
_KB_KEYWORDS = ("keyboard", "keychron", "akko", "wooting", "corsair", "hyperx", "ducky", "клав")

# Friendly display names for shared OEM receiver VID:PIDs
_FRIENDLY_VID_PID: dict[str, str] = {
    "1d57:fa60": "Furycube G11",
    "1d57:fa55": "Furycube G11 (USB)",
}


def _probe_openrgb_sdk(host: str = "127.0.0.1", port: int = 6742, timeout: float = 0.25) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        sock.close()


class HidPeripheralProvider(DeviceProvider):
    """Discovers USB/2.4G mice & keyboards and wires Beken HID, ratbagctl, Solaar, and OpenRGB."""

    provider_id = "hid"

    def __init__(self) -> None:
        self.has_ratbag = shutil.which("ratbagctl") is not None
        self.has_solaar = shutil.which("solaar") is not None
        self.has_openrgb_cli = shutil.which("openrgb") is not None

    def _query_solaar_batteries(self) -> dict[str, int]:
        if not self.has_solaar:
            return {}
        out: dict[str, int] = {}
        try:
            res = run_cmd(["solaar", "show"], timeout=4.0)
            if res.returncode != 0:
                return out
            cur_name = ""
            for line in res.stdout.splitlines():
                if line.startswith("  ") and not line.startswith("   ") and ":" in line:
                    cur_name = line.strip().split(":", 1)[0].lower()
                elif "battery:" in line.lower() and cur_name:
                    m = re.search(r"(\d+)%", line)
                    if m:
                        out[cur_name] = int(m.group(1))
        except Exception:
            pass
        return out

    def _query_ratbag_devices(self) -> dict[str, str]:
        if not self.has_ratbag:
            return {}
        found: dict[str, str] = {}
        try:
            res = run_cmd(["ratbagctl", "list"], timeout=3.0)
            for line in res.stdout.splitlines():
                if ":" in line:
                    dev_id, label = line.split(":", 1)
                    found[label.strip().lower()] = dev_id.strip()
        except Exception:
            pass
        return found

    def _probe_caps(
        self,
        name: str,
        category: str,
        ratbag_id: str | None,
        has_openrgb: bool,
        battery: int | None,
        beken_node: beken_mouse_hid.BekenNodeInfo | None = None,
    ) -> list[DeviceCapability]:
        caps: list[DeviceCapability] = []
        if beken_node is not None:
            ok = beken_node.accessible
            note = "" if ok else "Нужны права udev (кнопка ниже)"
            caps.extend(
                [
                    DeviceCapability("battery", "Уровень заряда", "Beken HID (0x03)", ok, note=note),
                    DeviceCapability("dpi", "Настройка DPI", "Beken HID (0x04)", ok, note=note),
                    DeviceCapability("polling_rate", "Частота опроса", "Beken HID (0x06)", ok, note=note),
                    DeviceCapability("rgb", "RGB-подсветка", "Beken HID (0x05)", ok, note=note),
                ]
            )
            if not ok and IS_LINUX:
                caps.append(DeviceCapability("install_udev", "Открыть доступ (udev)", "polkit / udev", True))
            return caps

        caps.append(
            DeviceCapability(
                key="battery",
                label="Уровень заряда",
                backend="Solaar / HID" if self.has_solaar else "HID / UPower",
                supported=(battery is not None),
                note="" if battery is not None else "Не отдаётся по стандартному HID",
            )
        )
        if category == DeviceCategory.MOUSE.value:
            caps.append(
                DeviceCapability(
                    key="dpi",
                    label="Настройка DPI",
                    backend="ratbagctl (libratbag)" if ratbag_id else ("Solaar" if self.has_solaar and "logitech" in name.lower() else "libratbag / vendor"),
                    supported=bool(ratbag_id),
                    note="" if ratbag_id else "Установите libratbag / Solaar",
                )
            )
            caps.append(
                DeviceCapability(
                    key="polling_rate",
                    label="Частота опроса",
                    backend="ratbagctl (libratbag)" if ratbag_id else "libratbag / vendor",
                    supported=bool(ratbag_id),
                    note="" if ratbag_id else "Недоступно без HID-драйвера",
                )
            )
        caps.append(
            DeviceCapability(
                key="rgb",
                label="Настройка подсветки",
                backend="OpenRGB" if has_openrgb else "OpenRGB (не запущен)",
                supported=has_openrgb,
                note="" if has_openrgb else "Установите/запустите OpenRGB",
            )
        )
        return caps

    def discover(self) -> list[DeviceInfo]:
        self.has_ratbag = shutil.which("ratbagctl") is not None
        self.has_solaar = shutil.which("solaar") is not None
        self.has_openrgb_cli = shutil.which("openrgb") is not None
        openrgb_ok = self.has_openrgb_cli or _probe_openrgb_sdk()
        solaar_batts = self._query_solaar_batteries()
        ratbag_map = self._query_ratbag_devices()
        beken_node = beken_mouse_hid.find_config_node()

        if IS_LINUX:
            return self._discover_linux(openrgb_ok, solaar_batts, ratbag_map, beken_node)
        if IS_WINDOWS:
            return self._discover_windows(openrgb_ok, beken_node)
        return []

    def _match_dict(self, name: str, mapping: dict[str, Any]) -> Any | None:
        low = name.lower()
        for key, val in mapping.items():
            if key in low or low in key:
                return val
        return None

    def _discover_linux(
        self,
        openrgb_ok: bool,
        solaar_batts: dict[str, int],
        ratbag_map: dict[str, str],
        beken_node: beken_mouse_hid.BekenNodeInfo | None,
    ) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        seen_names: set[str] = set()

        if shutil.which("lsusb"):
            try:
                res = run_cmd(["lsusb"], timeout=3.0)
                for line in res.stdout.splitlines():
                    m = _LSUSB_RE.match(line.strip())
                    if not m:
                        continue
                    vid, pid, raw_label = m.groups()
                    vid_pid = f"{vid.lower()}:{pid.lower()}"
                    low = raw_label.lower()
                    if any(ig in low for ig in _IGNORE_USB_KEYWORDS):
                        continue
                    category = DeviceCategory.OTHER.value
                    if any(k in low for k in _KB_KEYWORDS):
                        category = DeviceCategory.KEYBOARD.value
                    elif any(k in low for k in _MOUSE_KEYWORDS) or vid_pid in _FRIENDLY_VID_PID:
                        category = DeviceCategory.MOUSE.value
                    else:
                        continue
                    name = _FRIENDLY_VID_PID.get(vid_pid) or clean_device_name(raw_label)
                    is_24g = "2.4g" in low or "receiver" in low or "wireless" in low or vid_pid == "1d57:fa60"
                    conn = ConnectionType.WIRELESS_24G.value if is_24g else ConnectionType.USB.value
                    matched_beken = beken_node if (beken_node and vid_pid == f"{beken_node.vid:04x}:{beken_node.pid:04x}") else None
                    batt = self._match_dict(name, solaar_batts)
                    ratbag_id = self._match_dict(name, ratbag_map)
                    caps = self._probe_caps(name, category, ratbag_id, openrgb_ok, batt, matched_beken)
                    seen_names.add(name.lower())
                    sub = "2.4 ГГц • Beken HID" if matched_beken else ("2.4 ГГц • USB-приёмник" if is_24g else f"USB • {vid}:{pid}")
                    if matched_beken and not matched_beken.accessible:
                        sub = "2.4 ГГц • нужен udev"
                    devices.append(
                        DeviceInfo(
                            id=f"usb:{vid_pid}",
                            name=name,
                            category=category,
                            connection=conn,
                            connected=True,
                            battery_percent=batt,
                            address=f"{vid}:{pid}",
                            vendor_id=vid.lower(),
                            product_id=pid.lower(),
                            subtitle=sub,
                            backend_id=self.provider_id,
                            capabilities=caps,
                            state={
                                "dpi": 1400,
                                "polling_rate": 1000,
                                "rgb_color": "#8AB4F8",
                                "rgb_mode": "static",
                                "rgb_brightness": 6,
                            },
                            raw_meta={
                                "ratbag_id": ratbag_id or "",
                                "openrgb": openrgb_ok,
                                "beken_hid": matched_beken is not None,
                                "beken_accessible": bool(matched_beken and matched_beken.accessible),
                                "beken_path": matched_beken.path if matched_beken else "",
                            },
                        )
                    )
            except Exception:
                pass

        if not any(d.category == DeviceCategory.KEYBOARD.value for d in devices):
            input_root = Path("/sys/class/input")
            if input_root.exists():
                for name_file in sorted(input_root.glob("event*/device/name")):
                    try:
                        ev_name = clean_device_name(name_file.read_text(encoding="utf-8", errors="ignore"))
                    except Exception:
                        continue
                    low = ev_name.lower()
                    if any(k in low for k in _KB_KEYWORDS) and "power" not in low and "at translated set 2" not in low:
                        if ev_name.lower() in seen_names:
                            continue
                        seen_names.add(ev_name.lower())
                        caps = self._probe_caps(ev_name, DeviceCategory.KEYBOARD.value, None, openrgb_ok, None)
                        devices.append(
                            DeviceInfo(
                                id=f"input:{low.replace(' ', '_')[:28]}",
                                name=ev_name,
                                category=DeviceCategory.KEYBOARD.value,
                                connection=ConnectionType.USB.value,
                                connected=True,
                                address=name_file.parent.parent.name,
                                subtitle="HID клавиатура",
                                backend_id=self.provider_id,
                                capabilities=caps,
                                state={"rgb_color": "#8AB4F8", "rgb_mode": "static", "rgb_brightness": 6},
                                raw_meta={"openrgb": openrgb_ok},
                            )
                        )
                        break
        return devices

    def _discover_windows(
        self,
        openrgb_ok: bool,
        beken_node: beken_mouse_hid.BekenNodeInfo | None,
    ) -> list[DeviceInfo]:
        ps = (
            "Get-PnpDevice -PresentOnly | Where-Object { $_.Class -in @('Mouse','Keyboard') } | "
            "Select-Object FriendlyName, Class, InstanceId | ConvertTo-Json -Compress"
        )
        try:
            res = run_cmd(["powershell", "-NoProfile", "-Command", ps], timeout=6.0)
            if res.returncode != 0 or not res.stdout.strip():
                return []
            raw = json.loads(res.stdout)
            items = raw if isinstance(raw, list) else [raw]
        except Exception:
            return []

        devices: list[DeviceInfo] = []
        seen: set[str] = set()
        for item in items:
            iid = str(item.get("InstanceId", "")).upper()
            raw_name = clean_device_name(str(item.get("FriendlyName", "")))
            is_beken = "VID_1D57&PID_FA60" in iid or "VID_1D57&PID_FA55" in iid
            name = "Furycube G11" if is_beken else raw_name
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            cls = str(item.get("Class", "")).lower()
            category = DeviceCategory.MOUSE.value if cls == "mouse" or is_beken else DeviceCategory.KEYBOARD.value
            caps = self._probe_caps(name, category, None, openrgb_ok, None, beken_node if is_beken else None)
            devices.append(
                DeviceInfo(
                    id=f"winhid:{cls}:{name.lower().replace(' ', '_')[:24]}",
                    name=name,
                    category=category,
                    connection=ConnectionType.WIRELESS_24G.value if is_beken else ConnectionType.USB.value,
                    connected=True,
                    address=iid[:40],
                    subtitle="2.4 ГГц • Beken HID" if is_beken else "Windows HID",
                    backend_id=self.provider_id,
                    capabilities=caps,
                    state={
                        "dpi": 1400,
                        "polling_rate": 1000,
                        "rgb_color": "#8AB4F8",
                        "rgb_mode": "static",
                        "rgb_brightness": 6,
                    },
                    raw_meta={"openrgb": openrgb_ok, "beken_hid": is_beken},
                )
            )
        return devices

    def execute(self, device: DeviceInfo, command: str, params: dict[str, Any]) -> ActionResult:
        is_beken = bool(device.raw_meta.get("beken_hid"))
        ratbag_id = device.raw_meta.get("ratbag_id") or ""

        if command == "install_udev":
            return beken_mouse_hid.install_udev_rule()

        if command == "read_hid_status" and is_beken:
            return beken_mouse_hid.read_status(timeout_s=2.0)

        if command == "set_dpi":
            dpi = max(100, min(26000, int(params.get("dpi", 800))))
            if is_beken:
                return beken_mouse_hid.set_dpi(dpi)
            if ratbag_id and self.has_ratbag:
                res = run_cmd(["ratbagctl", ratbag_id, "dpi", "set", str(dpi)], timeout=4.0)
                if res.returncode == 0:
                    return ActionResult(True, f"DPI установлен: {dpi}", {"dpi": dpi})
                return ActionResult(False, res.stderr.strip() or "Ошибка ratbagctl")
            return ActionResult(
                False,
                f"Профиль {dpi} DPI сохранён. Для аппаратной записи нужен libratbag/драйвер модели.",
                {"dpi": dpi, "local_only": True},
            )

        if command == "set_polling_rate":
            rate = int(params.get("rate", 1000))
            if is_beken:
                return beken_mouse_hid.set_polling_rate(rate)
            if ratbag_id and self.has_ratbag:
                res = run_cmd(["ratbagctl", ratbag_id, "rate", "set", str(rate)], timeout=4.0)
                if res.returncode == 0:
                    return ActionResult(True, f"Частота опроса: {rate} Гц", {"polling_rate": rate})
                return ActionResult(False, res.stderr.strip() or "Ошибка ratbagctl")
            return ActionResult(
                False,
                f"Частота {rate} Гц сохранена в профиле. Для аппаратной записи нужен libratbag/драйвер модели.",
                {"polling_rate": rate, "local_only": True},
            )

        if command == "set_rgb":
            color_hex = str(params.get("color", "#8AB4F8"))
            mode = str(params.get("mode", "static"))
            brightness = params.get("brightness")
            if is_beken:
                return beken_mouse_hid.set_lighting(
                    color_hex,
                    mode=mode,
                    brightness=int(brightness) if brightness is not None else None,
                )
            clean_hex = color_hex.lstrip("#")
            if self.has_openrgb_cli:
                args = ["openrgb", "--color", clean_hex]
                if mode == "off":
                    args = ["openrgb", "--mode", "Off"]
                elif mode == "breathing":
                    args = ["openrgb", "--mode", "Breathing", "--color", clean_hex]
                elif mode == "wave":
                    args = ["openrgb", "--mode", "Rainbow Wave"]
                res = run_cmd(args, timeout=5.0)
                if res.returncode == 0:
                    return ActionResult(True, f"Подсветка обновлена (#{clean_hex})")
                return ActionResult(False, res.stderr.strip() or "OpenRGB вернул ошибку")
            return ActionResult(
                False,
                "OpenRGB не найден. Установите OpenRGB, чтобы аппаратно менять подсветку.",
                {"local_only": True},
            )

        return super().execute(device, command, params)
