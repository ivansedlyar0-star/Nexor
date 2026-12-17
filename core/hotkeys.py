"""Cross-platform hotkey parsing, Windows RegisterHotKey listener, and Hyprland snippet helper."""

from __future__ import annotations

import platform
import shlex
import sys
import threading
from pathlib import Path
from typing import Callable

from backends.base import IS_WINDOWS
from core.models import Scenario


# Windows Virtual-Key map for common keys & numpad
_WIN_MOD_MAP = {
    "win": 0x0008,  # MOD_WIN
    "super": 0x0008,
    "meta": 0x0008,
    "ctrl": 0x0002,  # MOD_CONTROL
    "control": 0x0002,
    "alt": 0x0001,  # MOD_ALT
    "shift": 0x0004,  # MOD_SHIFT
}

_WIN_VK_MAP = {
    "num0": 0x60,
    "num1": 0x61,
    "num2": 0x62,
    "num3": 0x63,
    "num4": 0x64,
    "num5": 0x65,
    "num6": 0x66,
    "num7": 0x67,
    "num8": 0x68,
    "num9": 0x69,
    "space": 0x20,
    "enter": 0x0D,
    "tab": 0x09,
    **{str(i): 0x30 + i for i in range(10)},
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
    **{chr(c): ord(chr(c).upper()) for c in range(ord("a"), ord("z") + 1)},
}

_HYPR_MOD_MAP = {
    "win": "SUPER",
    "super": "SUPER",
    "meta": "SUPER",
    "ctrl": "CTRL",
    "control": "CTRL",
    "alt": "ALT",
    "shift": "SHIFT",
}

_HYPR_KEY_MAP = {
    f"num{i}": f"KP_{i}" for i in range(10)
}


def parse_hotkey(combo: str) -> tuple[list[str], str]:
    """Split a combo like 'Win+Num1' into (['win'], 'num1')."""
    tokens = [t.strip() for t in combo.split("+") if t.strip()]
    if not tokens:
        return [], ""
    mods = [t.lower() for t in tokens[:-1]]
    key = tokens[-1].lower()
    return mods, key


def normalize_hotkey(combo: str) -> str:
    """Format a hotkey nicely for display, e.g. 'Win+Num1'."""
    mods, key = parse_hotkey(combo)
    if not key:
        return ""
    nice_mods = []
    for m in mods:
        if m in ("win", "super", "meta"):
            nice_mods.append("Win")
        elif m in ("ctrl", "control"):
            nice_mods.append("Ctrl")
        elif m == "alt":
            nice_mods.append("Alt")
        elif m == "shift":
            nice_mods.append("Shift")
    if key.startswith("num") and len(key) == 4 and key[3].isdigit():
        nice_key = f"Num{key[3]}"
    elif key.startswith("f") and key[1:].isdigit():
        nice_key = key.upper()
    elif len(key) == 1:
        nice_key = key.upper()
    else:
        nice_key = key.capitalize()
    return "+".join(nice_mods + [nice_key])


def generate_hyprland_binds(scenarios: list[Scenario], entry_script: Path | None = None) -> str:
    """Generate ready-to-paste ~/.config/hypr/hyprland.conf lines for Linux Wayland."""
    script = entry_script or (Path(__file__).resolve().parent.parent / "main.py")
    lines = ["# Nexor — горячие клавиши сценариев (добавьте в ~/.config/hypr/hyprland.conf)"]
    for sc in scenarios:
        if not sc.enabled or not sc.hotkey:
            continue
        mods, key = parse_hotkey(sc.hotkey)
        hypr_mods = " ".join(_HYPR_MOD_MAP.get(m, "") for m in mods if m in _HYPR_MOD_MAP)
        hypr_key = _HYPR_KEY_MAP.get(key, key.upper() if len(key) == 1 or key.startswith("f") else key)
        cmd = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))} --run-scenario {shlex.quote(sc.id)}"
        lines.append(f"bind = {hypr_mods}, {hypr_key}, exec, {cmd}  # {sc.name}")
    return "\n".join(lines)


class GlobalHotkeyManager:
    """Manages native Windows RegisterHotKey thread and provides Linux bind generation."""

    def __init__(self, on_trigger: Callable[[str], None]) -> None:
        self.on_trigger = on_trigger
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._thread_id: int | None = None
        self._active = False

    @property
    def native_supported(self) -> bool:
        return IS_WINDOWS

    @property
    def mode_label(self) -> str:
        if IS_WINDOWS:
            return "Win32 RegisterHotKey (активно глобально)"
        if platform.system().lower() == "linux":
            return "Wayland / Hyprland binds + CLI (--run-scenario) + в окне"
        return "Внутри окна приложения"

    def register_scenarios(self, scenarios: list[Scenario], enabled: bool = True) -> None:
        self.stop()
        if not enabled or not IS_WINDOWS:
            return
        bindings: list[tuple[int, int, str]] = []
        for sc in scenarios:
            if not sc.enabled or not sc.hotkey:
                continue
            mods, key = parse_hotkey(sc.hotkey)
            mod_mask = 0x4000  # MOD_NOREPEAT
            for m in mods:
                mod_mask |= _WIN_MOD_MAP.get(m, 0)
            vk = _WIN_VK_MAP.get(key)
            if vk is not None:
                bindings.append((mod_mask, vk, sc.id))
        if not bindings:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._win_loop, args=(bindings,), daemon=True)
        self._thread.start()
        self._active = True

    def _win_loop(self, bindings: list[tuple[int, int, str]]) -> None:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())
        id_map: dict[int, str] = {}
        for idx, (mod_mask, vk, sc_id) in enumerate(bindings, start=1001):
            if user32.RegisterHotKey(None, idx, mod_mask, vk):
                id_map[idx] = sc_id
        msg = wintypes.MSG()
        WM_HOTKEY = 0x0312
        WM_QUIT = 0x0012
        try:
            while not self._stop_event.is_set():
                res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if res <= 0 or msg.message == WM_QUIT:
                    break
                if msg.message == WM_HOTKEY and msg.wParam in id_map:
                    self.on_trigger(id_map[msg.wParam])
        finally:
            for hotkey_id in id_map:
                try:
                    user32.UnregisterHotKey(None, hotkey_id)
                except Exception:
                    pass
            self._active = False
            self._thread_id = None

    def stop(self) -> None:
        self._stop_event.set()
        if IS_WINDOWS and self._thread_id:
            try:
                import ctypes

                ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        self._active = False
