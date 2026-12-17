"""Abstract backend interfaces and shared command helpers."""

from __future__ import annotations

import os
import platform
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from core.models import AudioEndpointInfo, AudioStreamInfo, DeviceInfo


IS_WINDOWS = platform.system().lower() == "windows"
IS_LINUX = platform.system().lower() == "linux"


@dataclass
class ActionResult:
    """Structured outcome for any hardware or OS control action."""

    ok: bool
    message: str
    data: dict[str, Any] | None = None


def run_cmd(
    args: list[str],
    timeout: float = 5.0,
    c_locale: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a subprocess safely with optional C locale and hidden console on Windows."""
    env = os.environ.copy()
    if c_locale and not IS_WINDOWS:
        env["LC_ALL"] = "C"
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": timeout,
        "env": env,
    }
    if IS_WINDOWS:
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(args, **kwargs)


def clean_device_name(name: str, fallback: str = "Устройство") -> str:
    """Strip broken trailing UTF-8 replacement characters and extra whitespace."""
    cleaned = name.replace("\ufffd", "").strip()
    # Avoid ugly truncated trailing word fragments from BlueZ classic aliases like "пользовате"
    if cleaned.endswith(" пользовате"):
        cleaned = cleaned[: -len(" пользовате")].strip()
    return cleaned or fallback


class AudioMixerBackend(ABC):
    """Cross-platform audio mixer interface (PipeWire/PulseAudio on Linux, WASAPI on Windows)."""

    @abstractmethod
    def list_streams(self) -> list[AudioStreamInfo]: ...

    @abstractmethod
    def list_endpoints(self) -> list[AudioEndpointInfo]: ...

    @abstractmethod
    def set_stream_volume(self, stream_ids: list[str], percent: int) -> ActionResult: ...

    @abstractmethod
    def set_stream_mute(self, stream_ids: list[str], muted: bool) -> ActionResult: ...

    @abstractmethod
    def set_endpoint_volume(self, endpoint_id: str, kind: str, percent: int) -> ActionResult: ...

    @abstractmethod
    def set_endpoint_mute(self, endpoint_id: str, kind: str, muted: bool) -> ActionResult: ...

    @abstractmethod
    def set_default_sink(self, sink_id: str) -> ActionResult: ...

    @abstractmethod
    def set_mic_mute(self, muted: bool | None = None) -> ActionResult:
        """If muted is None, toggles the default microphone."""


class DeviceProvider(ABC):
    """Discovers and controls a family of devices."""

    provider_id: str = "base"

    @abstractmethod
    def discover(self) -> list[DeviceInfo]: ...

    def execute(self, device: DeviceInfo, command: str, params: dict[str, Any]) -> ActionResult:
        return ActionResult(False, f"Команда «{command}» не поддерживается провайдером {self.provider_id}")
