"""Data models for Nexor cross-platform device hub."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any
import time
import uuid


class DeviceCategory(str, Enum):
    HEADPHONES = "headphones"
    MOUSE = "mouse"
    KEYBOARD = "keyboard"
    PHONE = "phone"
    SPEAKER = "speaker"
    PRINTER = "printer"
    CAMERA = "camera"
    LAPTOP = "laptop"
    OTHER = "other"


class ConnectionType(str, Enum):
    BLUETOOTH = "bluetooth"
    USB = "usb"
    WIRELESS_24G = "wireless_24g"
    LAN = "lan"
    AUDIO = "audio"
    SYSTEM = "system"
    UNKNOWN = "unknown"


@dataclass
class DeviceCapability:
    """Represents a probed control/telemetry capability for a device."""

    key: str
    label: str
    backend: str
    supported: bool = True
    experimental: bool = False
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeviceCapability:
        return cls(
            key=data["key"],
            label=data.get("label", data["key"]),
            backend=data.get("backend", "unknown"),
            supported=bool(data.get("supported", True)),
            experimental=bool(data.get("experimental", False)),
            note=data.get("note", ""),
        )


@dataclass
class DeviceInfo:
    """Unified representation of any wired, wireless, or LAN device."""

    id: str
    name: str
    category: str = DeviceCategory.OTHER.value
    connection: str = ConnectionType.UNKNOWN.value
    connected: bool = False
    battery_percent: int | None = None
    battery_charging: bool = False
    battery_details: dict[str, int] = field(default_factory=dict)  # e.g. left/right/case
    address: str = ""  # MAC, IP, USB VID:PID, or PipeWire/WASAPI ID
    subtitle: str = ""
    backend_id: str = ""
    vendor_id: str = ""
    product_id: str = ""
    capabilities: list[DeviceCapability] = field(default_factory=list)
    state: dict[str, Any] = field(default_factory=dict)
    raw_meta: dict[str, Any] = field(default_factory=dict)
    last_seen: float = field(default_factory=time.time)
    pinned: bool = False
    hidden: bool = False

    def has_capability(self, key: str) -> bool:
        return any(c.key == key and c.supported for c in self.capabilities)

    def get_capability(self, key: str) -> DeviceCapability | None:
        for cap in self.capabilities:
            if cap.key == key:
                return cap
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "connection": self.connection,
            "connected": self.connected,
            "battery_percent": self.battery_percent,
            "battery_charging": self.battery_charging,
            "battery_details": dict(self.battery_details),
            "address": self.address,
            "subtitle": self.subtitle,
            "backend_id": self.backend_id,
            "vendor_id": self.vendor_id,
            "product_id": self.product_id,
            "capabilities": [c.to_dict() for c in self.capabilities],
            "state": dict(self.state),
            "raw_meta": dict(self.raw_meta),
            "last_seen": self.last_seen,
            "pinned": self.pinned,
            "hidden": self.hidden,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeviceInfo:
        caps = [DeviceCapability.from_dict(c) for c in data.get("capabilities", [])]
        return cls(
            id=data["id"],
            name=data.get("name", "Устройство"),
            category=data.get("category", DeviceCategory.OTHER.value),
            connection=data.get("connection", ConnectionType.UNKNOWN.value),
            connected=bool(data.get("connected", False)),
            battery_percent=data.get("battery_percent"),
            battery_charging=bool(data.get("battery_charging", False)),
            battery_details=dict(data.get("battery_details", {})),
            address=data.get("address", ""),
            subtitle=data.get("subtitle", ""),
            backend_id=data.get("backend_id", ""),
            vendor_id=data.get("vendor_id", ""),
            product_id=data.get("product_id", ""),
            capabilities=caps,
            state=dict(data.get("state", {})),
            raw_meta=dict(data.get("raw_meta", {})),
            last_seen=float(data.get("last_seen", time.time())),
            pinned=bool(data.get("pinned", False)),
            hidden=bool(data.get("hidden", False)),
        )


@dataclass
class AudioStreamInfo:
    """Represents a playback app stream (grouped by app when multiple exist)."""

    id: str
    app_name: str
    binary: str
    volume: int  # 0..150
    muted: bool = False
    media_name: str = ""
    stream_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AudioEndpointInfo:
    """Represents an audio sink (output) or source (microphone)."""

    id: str
    name: str
    description: str
    kind: str  # "sink" | "source"
    volume: int  # 0..150
    muted: bool = False
    is_default: bool = False
    active: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScenarioAction:
    """A single MacroDroid-style action step inside a scenario."""

    type: str  # e.g. headphones_noise_mode, mic_mute, master_volume, app_volume, device_dpi, phone_ring, notify, delay, shell
    params: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.type, "params": dict(self.params)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ScenarioAction:
        return cls(
            id=data.get("id") or uuid.uuid4().hex[:8],
            type=data["type"],
            params=dict(data.get("params", {})),
        )


@dataclass
class Scenario:
    """A user-configurable Trigger -> Actions automation."""

    id: str
    name: str
    hotkey: str  # e.g. "Win+Num1"
    enabled: bool = True
    description: str = ""
    actions: list[ScenarioAction] = field(default_factory=list)
    last_run: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "hotkey": self.hotkey,
            "enabled": self.enabled,
            "description": self.description,
            "actions": [a.to_dict() for a in self.actions],
            "last_run": self.last_run,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Scenario:
        return cls(
            id=data["id"],
            name=data.get("name", "Сценарий"),
            hotkey=data.get("hotkey", ""),
            enabled=bool(data.get("enabled", True)),
            description=data.get("description", ""),
            actions=[ScenarioAction.from_dict(a) for a in data.get("actions", [])],
            last_run=data.get("last_run"),
        )


@dataclass
class AppConfig:
    """Persistent application preferences."""

    first_run_complete: bool = False
    theme_style: str = "liquid_glass"  # liquid_glass | material_you | system | graphite | custom
    custom_accent: str = "#8AB4F8"
    layout_mode: str = "flat"  # flat | revolver_h | revolver_v
    revolver_sensitivity: float = 1.0  # 0.5 .. 2.5 scroll multiplier for revolver layouts
    corner_style: str = "soft"  # soft | medium | sharp
    card_sheen: bool = True
    glass_opacity: float = 0.78
    accent_color: str = "#8AB4F8"
    poll_interval_sec: int = 8
    companion_server_enabled: bool = False
    companion_port: int = 48721
    shared_folder: str = ""
    autostart_enabled: bool = False
    start_minimized: bool = False
    global_hotkeys_enabled: bool = True
    show_offline_devices: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)
