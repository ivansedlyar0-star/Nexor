"""Mobile device LAN provider via KDE Connect (Linux D-Bus / Windows CLI) + Companion HTTP."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from backends.base import ActionResult, DeviceProvider, IS_LINUX, IS_WINDOWS, clean_device_name, run_cmd
from backends.window_effects import open_path
from core.models import ConnectionType, DeviceCapability, DeviceCategory, DeviceInfo


class MobileLanProvider(DeviceProvider):
    """Discovers and controls phones on the local network."""

    provider_id = "mobile_lan"

    def __init__(self, companion_devices: dict[str, dict[str, Any]] | None = None, shared_folder: str = "") -> None:
        self.companion_devices = companion_devices if companion_devices is not None else {}
        self.shared_folder = shared_folder

    def _discover_kdeconnect_dbus(self) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        try:
            import dbus  # type: ignore[import-not-found]

            bus = dbus.SessionBus()
            daemon = bus.get_object("org.kde.kdeconnect", "/modules/kdeconnect")
            iface = dbus.Interface(daemon, "org.kde.kdeconnect.daemon")
            dev_ids = iface.devices(False, False)  # paired & unpaired/reachable
            for dev_id in dev_ids:
                dev_id_str = str(dev_id)
                base_path = f"/modules/kdeconnect/devices/{dev_id_str}"
                props = dbus.Interface(
                    bus.get_object("org.kde.kdeconnect", base_path),
                    "org.freedesktop.DBus.Properties",
                ).GetAll("org.kde.kdeconnect.device")
                name = clean_device_name(str(props.get("name", "Смартфон")))
                reachable = bool(props.get("isReachable", False))
                paired = bool(props.get("isPaired", False))
                if not paired and not reachable:
                    continue
                addrs = [str(a) for a in props.get("reachableAddresses", [])]
                ip_addr = addrs[0] if addrs else ""
                plugins = {str(p) for p in props.get("supportedPlugins", [])}

                battery: int | None = None
                charging = False
                if "kdeconnect_battery" in plugins and reachable:
                    try:
                        bprops = dbus.Interface(
                            bus.get_object("org.kde.kdeconnect", f"{base_path}/battery"),
                            "org.freedesktop.DBus.Properties",
                        ).GetAll("org.kde.kdeconnect.device.battery")
                        if bool(bprops.get("hasBattery", True)):
                            raw_chg = int(bprops.get("charge", -1))
                            if 0 <= raw_chg <= 100:
                                battery = raw_chg
                            charging = bool(bprops.get("isCharging", False))
                    except Exception:
                        pass

                mount_point = ""
                if "kdeconnect_sftp" in plugins and reachable:
                    try:
                        sftp = dbus.Interface(
                            bus.get_object("org.kde.kdeconnect", f"{base_path}/sftp"),
                            "org.kde.kdeconnect.device.sftp",
                        )
                        mount_point = str(sftp.mountPoint())
                    except Exception:
                        pass

                caps = [
                    DeviceCapability("battery", "Заряд батареи", "KDE Connect", battery is not None or reachable),
                    DeviceCapability(
                        "shared_storage",
                        "Общее хранилище (SFTP)",
                        "KDE Connect SFTP",
                        supported=("kdeconnect_sftp" in plugins),
                    ),
                    DeviceCapability(
                        "ring",
                        "Найти телефон (звуковой сигнал)",
                        "KDE Connect",
                        supported=("kdeconnect_findmyphone" in plugins),
                    ),
                    DeviceCapability(
                        "share_file",
                        "Отправить файл на телефон",
                        "KDE Connect Share",
                        supported=("kdeconnect_share" in plugins),
                    ),
                    DeviceCapability(
                        "ping",
                        "Пинг",
                        "KDE Connect",
                        supported=("kdeconnect_ping" in plugins),
                    ),
                ]

                subtitle = f"LAN • {ip_addr}" if ip_addr else ("LAN • В сети" if reachable else "LAN • Не в сети")
                devices.append(
                    DeviceInfo(
                        id=f"kdec:{dev_id_str}",
                        name=name,
                        category=DeviceCategory.PHONE.value,
                        connection=ConnectionType.LAN.value,
                        connected=reachable,
                        battery_percent=battery,
                        battery_charging=charging,
                        address=ip_addr or dev_id_str,
                        subtitle=subtitle,
                        backend_id=self.provider_id,
                        capabilities=caps,
                        raw_meta={
                            "kdeconnect_id": dev_id_str,
                            "mount_point": mount_point,
                            "source": "kdeconnect_dbus",
                        },
                    )
                )
        except Exception:
            pass
        return devices

    def _discover_kdeconnect_cli(self) -> list[DeviceInfo]:
        cli = shutil.which("kdeconnect-cli")
        if not cli:
            return []
        devices: list[DeviceInfo] = []
        try:
            res = run_cmd([cli, "--list-devices", "--id-name-only"], timeout=5.0)
            for line in res.stdout.splitlines():
                parts = line.strip().split(" ", 1)
                if len(parts) < 2:
                    continue
                dev_id, name = parts[0], clean_device_name(parts[1])
                devices.append(
                    DeviceInfo(
                        id=f"kdec:{dev_id}",
                        name=name,
                        category=DeviceCategory.PHONE.value,
                        connection=ConnectionType.LAN.value,
                        connected=True,
                        address=dev_id,
                        subtitle="LAN • KDE Connect",
                        backend_id=self.provider_id,
                        capabilities=[
                            DeviceCapability("ring", "Найти телефон", "kdeconnect-cli", True),
                            DeviceCapability("share_file", "Отправить файл", "kdeconnect-cli", True),
                            DeviceCapability("ping", "Пинг", "kdeconnect-cli", True),
                            DeviceCapability("shared_storage", "Общая папка LAN", "Nexor Shared", True),
                        ],
                        raw_meta={"kdeconnect_id": dev_id, "source": "kdeconnect_cli"},
                    )
                )
        except Exception:
            pass
        return devices

    def _discover_companion_phones(self) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        for cid, meta in list(self.companion_devices.items()):
            batt = meta.get("battery")
            charging = bool(meta.get("charging", False))
            ip = str(meta.get("ip", ""))
            name = clean_device_name(str(meta.get("name", "Смартфон LAN")))
            devices.append(
                DeviceInfo(
                    id=f"lan:{cid}",
                    name=name,
                    category=DeviceCategory.PHONE.value,
                    connection=ConnectionType.LAN.value,
                    connected=True,
                    battery_percent=int(batt) if isinstance(batt, (int, float)) else None,
                    battery_charging=charging,
                    address=ip,
                    subtitle=f"LAN Companion • {ip}" if ip else "LAN Companion",
                    backend_id=self.provider_id,
                    capabilities=[
                        DeviceCapability("battery", "Заряд батареи", "Nexor Companion", batt is not None),
                        DeviceCapability("shared_storage", "Общее хранилище", "Nexor Shared Folder", True),
                    ],
                    raw_meta={"source": "companion"},
                )
            )
        return devices

    def discover(self) -> list[DeviceInfo]:
        devices: list[DeviceInfo] = []
        if IS_LINUX:
            devices = self._discover_kdeconnect_dbus()
            if not devices:
                devices = self._discover_kdeconnect_cli()
        elif IS_WINDOWS:
            devices = self._discover_kdeconnect_cli()
        devices.extend(self._discover_companion_phones())
        return devices

    def execute(self, device: DeviceInfo, command: str, params: dict[str, Any]) -> ActionResult:
        dev_id = str(device.raw_meta.get("kdeconnect_id", ""))
        source = str(device.raw_meta.get("source", ""))

        if command == "open_storage":
            if source == "kdeconnect_dbus" and dev_id:
                try:
                    import dbus  # type: ignore[import-not-found]

                    bus = dbus.SessionBus()
                    sftp = dbus.Interface(
                        bus.get_object("org.kde.kdeconnect", f"/modules/kdeconnect/devices/{dev_id}/sftp"),
                        "org.kde.kdeconnect.device.sftp",
                    )
                    mount_pt = str(sftp.mountPoint())
                    if not Path(mount_pt).exists() or not any(Path(mount_pt).iterdir()):
                        sftp.mountAndWait()
                        mount_pt = str(sftp.mountPoint())
                    if mount_pt and Path(mount_pt).exists():
                        return open_path(mount_pt)
                except Exception as exc:
                    # Fallback to Nexor shared folder if SFTP fails to mount
                    if self.shared_folder:
                        Path(self.shared_folder).mkdir(parents=True, exist_ok=True)
                        open_path(self.shared_folder)
                        return ActionResult(False, f"SFTP не смонтировался ({exc}). Открыта общая папка Nexor.")
                    return ActionResult(False, f"Ошибка SFTP: {exc}")
            if self.shared_folder:
                Path(self.shared_folder).mkdir(parents=True, exist_ok=True)
                return open_path(self.shared_folder)
            return ActionResult(False, "Путь к общему хранилищу не настроен")

        if command == "ring" and dev_id:
            if source == "kdeconnect_dbus":
                try:
                    import dbus  # type: ignore[import-not-found]

                    bus = dbus.SessionBus()
                    ring = dbus.Interface(
                        bus.get_object("org.kde.kdeconnect", f"/modules/kdeconnect/devices/{dev_id}/findmyphone"),
                        "org.kde.kdeconnect.device.findmyphone",
                    )
                    ring.ring()
                    return ActionResult(True, f"Сигнал отправлен на {device.name}")
                except Exception as exc:
                    return ActionResult(False, f"Не удалось позвонить: {exc}")
            cli = shutil.which("kdeconnect-cli")
            if cli:
                res = run_cmd([cli, "--device", dev_id, "--ring"], timeout=5.0)
                return ActionResult(res.returncode == 0, f"Сигнал отправлен на {device.name}" if res.returncode == 0 else res.stderr.strip())

        if command == "ping" and dev_id:
            cli = shutil.which("kdeconnect-cli")
            if cli:
                msg = str(params.get("message", "Привет из Nexor!"))
                res = run_cmd([cli, "--device", dev_id, "--ping-msg", msg], timeout=5.0)
                return ActionResult(res.returncode == 0, "Пинг отправлен" if res.returncode == 0 else res.stderr.strip())

        if command == "share_file" and dev_id:
            file_path = str(params.get("path", "")).strip()
            if not file_path or not Path(file_path).exists():
                return ActionResult(False, "Выберите существующий файл")
            cli = shutil.which("kdeconnect-cli")
            if cli:
                res = run_cmd([cli, "--device", dev_id, "--share", file_path], timeout=10.0)
                return ActionResult(res.returncode == 0, "Файл отправлен на телефон" if res.returncode == 0 else res.stderr.strip())

        return super().execute(device, command, params)
