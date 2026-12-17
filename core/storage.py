"""Cross-platform persistent JSON storage for Nexor."""

from __future__ import annotations

import json
import os
import platform
import shutil
from pathlib import Path
from typing import Any

from core.models import AppConfig, DeviceInfo, Scenario, ScenarioAction


def get_config_dir() -> Path:
    """Return platform-appropriate config directory, migrating legacy LinkHub data once."""
    system = platform.system().lower()
    if system == "windows":
        base = Path(os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming"))
        path = base / "Nexor"
        legacy = base / "LinkHub"
    elif system == "darwin":
        base = Path.home() / "Library" / "Application Support"
        path = base / "Nexor"
        legacy = base / "LinkHub"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg) if xdg else Path.home() / ".config"
        path = base / "nexor"
        legacy = base / "linkhub"
    path.mkdir(parents=True, exist_ok=True)
    if legacy.exists() and not (path / "config.json").exists():
        for fname in ("config.json", "devices.json", "scenarios.json"):
            src = legacy / fname
            dst = path / fname
            if src.is_file() and not dst.exists():
                try:
                    shutil.copy2(src, dst)
                except OSError:
                    pass
    return path


def get_default_shared_folder() -> Path:
    """Return default folder for LAN mobile file sharing."""
    return Path.home() / "Nexor Shared"


def default_scenarios() -> list[Scenario]:
    """Seed two core MacroDroid-style hotkey scenarios plus one evening preset."""
    return [
        Scenario(
            id="ambient_mute_mic",
            name="Режим разговора",
            hotkey="Win+Num1",
            enabled=True,
            description="Включить прозрачность на наушниках и выключить микрофон",
            actions=[
                ScenarioAction(
                    type="headphones_noise_mode",
                    params={"mode": "ambient"},
                ),
                ScenarioAction(
                    type="mic_mute",
                    params={"state": "mute"},
                ),
                ScenarioAction(
                    type="notify",
                    params={"title": "Nexor", "message": "Прозрачность включена, микрофон выключен"},
                ),
            ],
        ),
        Scenario(
            id="focus_anc",
            name="Фокус / Игра",
            hotkey="Win+Num2",
            enabled=True,
            description="Включить шумоподавление и приглушить фоновую музыку",
            actions=[
                ScenarioAction(
                    type="headphones_noise_mode",
                    params={"mode": "anc"},
                ),
                ScenarioAction(
                    type="mic_mute",
                    params={"state": "unmute"},
                ),
                ScenarioAction(
                    type="app_volume",
                    params={"app": "music", "volume": 30},
                ),
                ScenarioAction(
                    type="notify",
                    params={"title": "Nexor", "message": "ANC включён, музыка 30%"},
                ),
            ],
        ),
    ]


class StorageManager:
    """Handles reading and writing config, discovered devices, and scenarios."""

    def __init__(self, config_dir: Path | None = None) -> None:
        self.config_dir = config_dir or get_config_dir()
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.config_dir / "config.json"
        self.devices_path = self.config_dir / "devices.json"
        self.scenarios_path = self.config_dir / "scenarios.json"

    def _read_json(self, path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return default

    def _write_json(self, path: Path, data: Any) -> None:
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        tmp.replace(path)

    def load_config(self) -> AppConfig:
        raw = self._read_json(self.config_path, {})
        cfg = AppConfig.from_dict(raw if isinstance(raw, dict) else {})
        if not cfg.shared_folder:
            cfg.shared_folder = str(get_default_shared_folder())
        return cfg

    def save_config(self, config: AppConfig) -> None:
        self._write_json(self.config_path, config.to_dict())

    def load_devices(self) -> list[DeviceInfo]:
        raw = self._read_json(self.devices_path, [])
        if not isinstance(raw, list):
            return []
        devices: list[DeviceInfo] = []
        for item in raw:
            try:
                devices.append(DeviceInfo.from_dict(item))
            except Exception:
                continue
        return devices

    def save_devices(self, devices: list[DeviceInfo]) -> None:
        self._write_json(self.devices_path, [d.to_dict() for d in devices])

    def load_scenarios(self) -> list[Scenario]:
        if not self.scenarios_path.exists():
            seeded = default_scenarios()
            self.save_scenarios(seeded)
            return seeded
        raw = self._read_json(self.scenarios_path, [])
        if not isinstance(raw, list):
            return default_scenarios()
        scenarios: list[Scenario] = []
        for item in raw:
            try:
                scenarios.append(Scenario.from_dict(item))
            except Exception:
                continue
        return scenarios

    def save_scenarios(self, scenarios: list[Scenario]) -> None:
        self._write_json(self.scenarios_path, [s.to_dict() for s in scenarios])

    def reset_devices(self) -> None:
        if self.devices_path.exists():
            self.devices_path.unlink()
