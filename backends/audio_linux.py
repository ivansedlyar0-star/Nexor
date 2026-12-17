"""Linux PipeWire / PulseAudio mixer backend using pactl and wpctl."""

from __future__ import annotations

import re
import shutil
from typing import Any

from backends.base import ActionResult, AudioMixerBackend, clean_device_name, run_cmd
from core.models import AudioEndpointInfo, AudioStreamInfo


FRIENDLY_BINARY_NAMES: dict[str, str] = {
    "yandexmusic": "Яндекс Музыка",
    "discord": "Discord",
    "vesktop": "Vesktop",
    "firefox": "Firefox",
    "chromium": "Chromium",
    "google-chrome": "Chrome",
    "brave": "Brave",
    "spotify": "Spotify",
    "telegram-desktop": "Telegram",
    "mpv": "MPV",
    "vlc": "VLC",
    "steam": "Steam",
}

_VOLUME_RE = re.compile(r"(\d+)%")
_HEADER_RE = re.compile(r"^(?:Sink Input|Sink|Source)\s+#(\d+)")
_PROP_RE = re.compile(r'^\s*([a-zA-Z0-9_.\-]+)\s*=\s*"(.*)"\s*$')


def parse_pactl_blocks(raw: str) -> list[dict[str, Any]]:
    """Parse pactl 'list <kind>' output into structured dictionaries."""
    blocks: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for line in raw.splitlines():
        hdr = _HEADER_RE.match(line.strip())
        if hdr:
            if current is not None:
                blocks.append(current)
            current = {
                "index": hdr.group(1),
                "name": "",
                "description": "",
                "volume": 100,
                "muted": False,
                "state": "",
                "properties": {},
            }
            continue
        if current is None:
            continue
        stripped = line.strip()
        if stripped.startswith("Name:"):
            current["name"] = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("Description:"):
            current["description"] = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("State:"):
            current["state"] = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("Mute:"):
            current["muted"] = stripped.split(":", 1)[1].strip().lower() == "yes"
        elif stripped.startswith("Volume:") and "base" not in stripped.lower():
            percents = [int(m.group(1)) for m in _VOLUME_RE.finditer(stripped)]
            if percents:
                current["volume"] = round(sum(percents) / len(percents))
        else:
            prop = _PROP_RE.match(line)
            if prop:
                current["properties"][prop.group(1)] = prop.group(2)

    if current is not None:
        blocks.append(current)
    return blocks


def _friendly_app_label(props: dict[str, str]) -> tuple[str, str]:
    binary = (props.get("application.process.binary") or "").strip()
    app_name = (props.get("application.name") or "").strip()
    media = (props.get("media.name") or "").strip()
    bin_key = binary.lower()
    if bin_key in FRIENDLY_BINARY_NAMES:
        return FRIENDLY_BINARY_NAMES[bin_key], binary
    for key, label in FRIENDLY_BINARY_NAMES.items():
        if key in app_name.lower():
            return label, binary or key
    return app_name or binary or media or "Приложение", binary


class LinuxAudioMixerBackend(AudioMixerBackend):
    """Controls PipeWire/PulseAudio playback streams, sinks, and microphones."""

    def __init__(self) -> None:
        self.has_pactl = shutil.which("pactl") is not None
        self.has_wpctl = shutil.which("wpctl") is not None

    @property
    def available(self) -> bool:
        return self.has_pactl or self.has_wpctl

    def _get_defaults(self) -> tuple[str, str]:
        if not self.has_pactl:
            return "", ""
        try:
            res = run_cmd(["pactl", "info"])
            if res.returncode != 0:
                return "", ""
            default_sink = ""
            default_source = ""
            for line in res.stdout.splitlines():
                if line.startswith("Default Sink:"):
                    default_sink = line.split(":", 1)[1].strip()
                elif line.startswith("Default Source:"):
                    default_source = line.split(":", 1)[1].strip()
            return default_sink, default_source
        except Exception:
            return "", ""

    def list_streams(self) -> list[AudioStreamInfo]:
        if not self.has_pactl:
            return []
        try:
            res = run_cmd(["pactl", "list", "sink-inputs"])
            if res.returncode != 0:
                return []
        except Exception:
            return []

        grouped: dict[str, AudioStreamInfo] = {}
        for block in parse_pactl_blocks(res.stdout):
            props = block["properties"]
            label, binary = _friendly_app_label(props)
            group_key = (binary or label).lower()
            sid = str(block["index"])
            if group_key in grouped:
                existing = grouped[group_key]
                existing.stream_ids.append(sid)
                existing.volume = max(existing.volume, int(block["volume"]))
                existing.muted = existing.muted and bool(block["muted"])
            else:
                grouped[group_key] = AudioStreamInfo(
                    id=group_key,
                    app_name=label,
                    binary=binary,
                    volume=max(0, min(150, int(block["volume"]))),
                    muted=bool(block["muted"]),
                    media_name=props.get("media.name", ""),
                    stream_ids=[sid],
                )
        return sorted(grouped.values(), key=lambda s: s.app_name.lower())

    def list_endpoints(self) -> list[AudioEndpointInfo]:
        if not self.has_pactl:
            return []
        default_sink, default_source = self._get_defaults()
        endpoints: list[AudioEndpointInfo] = []

        for kind, cmd_arg, default_name in (
            ("sink", "sinks", default_sink),
            ("source", "sources", default_source),
        ):
            try:
                res = run_cmd(["pactl", "list", cmd_arg])
                if res.returncode != 0:
                    continue
            except Exception:
                continue
            for block in parse_pactl_blocks(res.stdout):
                name = block["name"]
                if kind == "source" and name.endswith(".monitor"):
                    continue
                desc = clean_device_name(
                    block["description"] or block["properties"].get("device.description") or name,
                    name,
                )
                endpoints.append(
                    AudioEndpointInfo(
                        id=name,
                        name=name,
                        description=desc,
                        kind=kind,
                        volume=max(0, min(150, int(block["volume"]))),
                        muted=bool(block["muted"]),
                        is_default=(name == default_name),
                        active=(block["state"].upper() == "RUNNING"),
                    )
                )
        return endpoints

    def set_stream_volume(self, stream_ids: list[str], percent: int) -> ActionResult:
        if not self.has_pactl:
            return ActionResult(False, "pactl не найден")
        val = max(0, min(150, int(percent)))
        errors: list[str] = []
        for sid in stream_ids:
            try:
                res = run_cmd(["pactl", "set-sink-input-volume", str(sid), f"{val}%"])
                if res.returncode != 0:
                    errors.append(res.stderr.strip() or f"#{sid}")
            except Exception as exc:
                errors.append(str(exc))
        if errors:
            return ActionResult(False, f"Ошибка громкости потока: {', '.join(errors)}")
        return ActionResult(True, f"Громкость: {val}%")

    def set_stream_mute(self, stream_ids: list[str], muted: bool) -> ActionResult:
        if not self.has_pactl:
            return ActionResult(False, "pactl не найден")
        flag = "1" if muted else "0"
        errors: list[str] = []
        for sid in stream_ids:
            try:
                res = run_cmd(["pactl", "set-sink-input-mute", str(sid), flag])
                if res.returncode != 0:
                    errors.append(res.stderr.strip() or f"#{sid}")
            except Exception as exc:
                errors.append(str(exc))
        if errors:
            return ActionResult(False, f"Ошибка mute потока: {', '.join(errors)}")
        return ActionResult(True, "Поток заглушён" if muted else "Поток включён")

    def set_endpoint_volume(self, endpoint_id: str, kind: str, percent: int) -> ActionResult:
        if not self.has_pactl:
            return ActionResult(False, "pactl не найден")
        val = max(0, min(150, int(percent)))
        target = endpoint_id or ("@DEFAULT_SINK@" if kind == "sink" else "@DEFAULT_SOURCE@")
        cmd = "set-sink-volume" if kind == "sink" else "set-source-volume"
        try:
            res = run_cmd(["pactl", cmd, target, f"{val}%"])
            if res.returncode != 0:
                return ActionResult(False, res.stderr.strip() or "Ошибка pactl")
            return ActionResult(True, f"Громкость устройства: {val}%")
        except Exception as exc:
            return ActionResult(False, str(exc))

    def set_endpoint_mute(self, endpoint_id: str, kind: str, muted: bool) -> ActionResult:
        if not self.has_pactl:
            return ActionResult(False, "pactl не найден")
        target = endpoint_id or ("@DEFAULT_SINK@" if kind == "sink" else "@DEFAULT_SOURCE@")
        cmd = "set-sink-mute" if kind == "sink" else "set-source-mute"
        try:
            res = run_cmd(["pactl", cmd, target, "1" if muted else "0"])
            if res.returncode != 0:
                return ActionResult(False, res.stderr.strip() or "Ошибка pactl")
            return ActionResult(True, "Звук выключен" if muted else "Звук включён")
        except Exception as exc:
            return ActionResult(False, str(exc))

    def set_default_sink(self, sink_id: str) -> ActionResult:
        if not self.has_pactl:
            return ActionResult(False, "pactl не найден")
        try:
            res = run_cmd(["pactl", "set-default-sink", sink_id])
            if res.returncode != 0:
                return ActionResult(False, res.stderr.strip() or "Не удалось сменить выход")
            return ActionResult(True, "Аудиовыход по умолчанию обновлён")
        except Exception as exc:
            return ActionResult(False, str(exc))

    def set_mic_mute(self, muted: bool | None = None) -> ActionResult:
        if not self.has_pactl and not self.has_wpctl:
            return ActionResult(False, "Не найдены pactl / wpctl")
        mode = "toggle" if muted is None else ("1" if muted else "0")
        try:
            if self.has_pactl:
                res = run_cmd(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", mode])
            else:
                wp_mode = "toggle" if muted is None else ("1" if muted else "0")
                res = run_cmd(["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", wp_mode])
            if res.returncode != 0:
                return ActionResult(False, res.stderr.strip() or "Ошибка переключения микрофона")
            if muted is None:
                return ActionResult(True, "Микрофон переключён")
            return ActionResult(True, "Микрофон выключен" if muted else "Микрофон включён")
        except Exception as exc:
            return ActionResult(False, str(exc))
