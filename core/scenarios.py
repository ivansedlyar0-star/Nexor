"""MacroDroid-style Trigger -> Actions scenario engine."""

from __future__ import annotations

import shlex
import subprocess
import time
from typing import Any

from backends.base import ActionResult
from backends.window_effects import send_notification
from core.discovery import DeviceHub
from core.models import DeviceCategory, DeviceInfo, Scenario, ScenarioAction


ACTION_CATALOG: list[dict[str, str]] = [
    {"type": "headphones_noise_mode", "label": "Наушники: режим шумоподавления"},
    {"type": "mic_mute", "label": "Микрофон: выкл / вкл / переключить"},
    {"type": "master_volume", "label": "Общая громкость системы"},
    {"type": "app_volume", "label": "Громкость приложения (Discord / Музыка)"},
    {"type": "phone_ring", "label": "Телефон: подать звуковой сигнал"},
    {"type": "device_dpi", "label": "Мышь: установить DPI"},
    {"type": "device_rgb", "label": "Подсветка: цвет / режим"},
    {"type": "notify", "label": "Показать уведомление"},
    {"type": "delay", "label": "Пауза (мс)"},
    {"type": "shell", "label": "Системная команда"},
]

_NOISE_LABELS = {"anc": "Шумодав", "ambient": "Прозрачность", "off": "Выкл"}
_MIC_LABELS = {"mute": "Выкл. микрофон", "unmute": "Вкл. микрофон", "toggle": "Перекл. микрофон"}


def describe_action(action: ScenarioAction) -> str:
    """Short human-readable chip label for a scenario step."""
    t = action.type
    p = action.params
    if t == "headphones_noise_mode":
        mode = str(p.get("mode", "ambient"))
        return f"Наушники: {_NOISE_LABELS.get(mode, mode)}"
    if t == "mic_mute":
        st = str(p.get("state", "mute"))
        return _MIC_LABELS.get(st, st)
    if t == "master_volume":
        return f"Громкость: {p.get('volume', 50)}%"
    if t == "app_volume":
        app_raw = str(p.get("app", "app")).strip()
        app_lbl = {"music": "Музыка", "discord": "Discord", "firefox": "Firefox"}.get(app_raw.lower(), app_raw)
        return f"{app_lbl}: {p.get('volume', 50)}%"
    if t == "phone_ring":
        return "Найти телефон"
    if t == "device_dpi":
        return f"DPI: {p.get('dpi', 1400)}"
    if t == "device_rgb":
        return f"Подсветка: {p.get('color', '#8AB4F8')}"
    if t == "notify":
        msg = str(p.get("message", "")).strip()
        if len(msg) > 36:
            msg = msg[:36].rsplit(" ", 1)[0] + "…"
        return f"Уведомление: {msg}" if msg else "Уведомление"
    if t == "delay":
        return f"Пауза {p.get('ms', 300)} мс"
    if t == "shell":
        return f"Команда: {str(p.get('command', ''))[:24]}"
    return t


class ScenarioEngine:
    """Executes multi-step scenarios against live hardware & OS backends."""

    def __init__(self, hub: DeviceHub) -> None:
        self.hub = hub

    def run(self, scenario: Scenario, devices: list[DeviceInfo]) -> list[dict[str, Any]]:
        """Execute every action sequentially and return structured step logs."""
        logs: list[dict[str, Any]] = []
        for action in scenario.actions:
            res = self._execute_step(action, devices)
            logs.append(
                {
                    "scenario": scenario.name,
                    "step": describe_action(action),
                    "ok": res.ok,
                    "message": res.message,
                    "timestamp": time.strftime("%H:%M:%S"),
                }
            )
        scenario.last_run = time.time()
        return logs

    def _find_first(self, devices: list[DeviceInfo], category: str, target_id: str = "") -> DeviceInfo | None:
        if target_id:
            for d in devices:
                if d.id == target_id:
                    return d
        connected = [d for d in devices if d.category == category and d.connected]
        if connected:
            return connected[0]
        any_match = [d for d in devices if d.category == category]
        return any_match[0] if any_match else None

    def _execute_step(self, action: ScenarioAction, devices: list[DeviceInfo]) -> ActionResult:
        t = action.type
        p = action.params

        if t == "headphones_noise_mode":
            mode = str(p.get("mode", "ambient"))
            hp = self._find_first(devices, DeviceCategory.HEADPHONES.value, str(p.get("device_id", "")))
            if not hp:
                return ActionResult(False, "Наушники не найдены")
            hp.state["noise_mode"] = mode
            return self.hub.execute_command(hp, "noise_mode", {"mode": mode})

        if t == "mic_mute":
            state = str(p.get("state", "toggle"))
            muted: bool | None = None
            if state == "mute":
                muted = True
            elif state == "unmute":
                muted = False
            return self.hub.audio_backend.set_mic_mute(muted)

        if t == "master_volume":
            vol = max(0, min(100, int(p.get("volume", 50))))
            return self.hub.audio_backend.set_endpoint_volume("", "sink", vol)

        if t == "app_volume":
            query = str(p.get("app", "")).lower().strip()
            vol = max(0, min(150, int(p.get("volume", 50))))
            if not query:
                return ActionResult(False, "Не указано имя приложения")
            matches = [
                s
                for s in self.hub.audio_backend.list_streams()
                if query in s.app_name.lower() or query in s.binary.lower() or query in s.media_name.lower()
                or (query == "music" and any(k in (s.binary + s.app_name).lower() for k in ("yandex", "music", "spotify", "музыка")))
            ]
            if not matches:
                return ActionResult(False, f"Поток «{query}» сейчас не воспроизводится")
            ok_all = True
            for stream in matches:
                r = self.hub.audio_backend.set_stream_volume(stream.stream_ids, vol)
                ok_all = ok_all and r.ok
            return ActionResult(ok_all, f"Изменена громкость для {len(matches)} прил. → {vol}%")

        if t == "phone_ring":
            phone = self._find_first(devices, DeviceCategory.PHONE.value, str(p.get("device_id", "")))
            if not phone:
                return ActionResult(False, "Смартфон не найден")
            return self.hub.execute_command(phone, "ring", {})

        if t == "device_dpi":
            dpi = int(p.get("dpi", 1400))
            mouse = self._find_first(devices, DeviceCategory.MOUSE.value, str(p.get("device_id", "")))
            if not mouse:
                return ActionResult(False, "Мышь не найдена")
            mouse.state["dpi"] = dpi
            return self.hub.execute_command(mouse, "set_dpi", {"dpi": dpi})

        if t == "device_rgb":
            color = str(p.get("color", "#8AB4F8"))
            mode = str(p.get("mode", "static"))
            target = (
                self._find_first(devices, DeviceCategory.KEYBOARD.value, str(p.get("device_id", "")))
                or self._find_first(devices, DeviceCategory.MOUSE.value)
            )
            if not target:
                return ActionResult(False, "Устройство с подсветкой не найдено")
            target.state["rgb_color"] = color
            target.state["rgb_mode"] = mode
            return self.hub.execute_command(target, "set_rgb", {"color": color, "mode": mode})

        if t == "notify":
            return send_notification(str(p.get("title", "Nexor")), str(p.get("message", "Сценарий выполнен")))

        if t == "delay":
            ms = max(0, min(10000, int(p.get("ms", 300))))
            time.sleep(ms / 1000.0)
            return ActionResult(True, f"Пауза {ms} мс")

        if t == "shell":
            cmd_str = str(p.get("command", "")).strip()
            if not cmd_str:
                return ActionResult(False, "Пустая команда")
            try:
                args = shlex.split(cmd_str)
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return ActionResult(True, f"Запущено: {args[0]}")
            except Exception as exc:
                return ActionResult(False, f"Ошибка запуска команды: {exc}")

        return ActionResult(False, f"Неизвестное действие: {t}")
