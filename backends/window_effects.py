"""OS-native window glass effects, notifications, file opening, and autostart."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from backends.base import IS_LINUX, IS_WINDOWS, ActionResult


def apply_windows_backdrop(hwnd: int, mode: str = "acrylic") -> bool:
    """Apply Windows 11 DWM Mica/Acrylic translucent backdrop and rounded corners via ctypes."""
    if not IS_WINDOWS or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        dwmapi = ctypes.windll.dwmapi
        # DWMWA_WINDOW_CORNER_PREFERENCE = 33; DWMWCP_ROUND = 2
        corner_pref = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            33,
            ctypes.byref(corner_pref),
            ctypes.sizeof(corner_pref),
        )
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        dark = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            20,
            ctypes.byref(dark),
            ctypes.sizeof(dark),
        )
        # DWMWA_SYSTEMBACKDROP_TYPE = 38: 2=Mica, 3=Transient/Acrylic, 4=Tabbed
        backdrop = ctypes.c_int(3 if mode == "acrylic" else 2)
        res = dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            38,
            ctypes.byref(backdrop),
            ctypes.sizeof(backdrop),
        )
        return res == 0
    except Exception:
        return False


def send_notification(title: str, message: str) -> ActionResult:
    """Send a native desktop toast notification without blocking."""
    try:
        if IS_LINUX and shutil.which("notify-send"):
            subprocess.Popen(
                ["notify-send", "-a", "Nexor", "-t", "3500", title, message],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return ActionResult(True, "Уведомление отправлено")
        if IS_WINDOWS:
            safe_title = title.replace("'", "''")
            safe_msg = message.replace("'", "''")
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
                "ContentType = WindowsRuntime] > $null; "
                "$tpl = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
                "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
                "$txt = $tpl.GetElementsByTagName('text'); "
                f"$txt.Item(0).AppendChild($tpl.CreateTextNode('{safe_title}')) > $null; "
                f"$txt.Item(1).AppendChild($tpl.CreateTextNode('{safe_msg}')) > $null; "
                "$toast = [Windows.UI.Notifications.ToastNotification]::new($tpl); "
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Nexor').Show($toast)"
            )
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return ActionResult(True, "Уведомление Windows отправлено")
    except Exception as exc:
        return ActionResult(False, f"Ошибка уведомления: {exc}")
    return ActionResult(True, f"{title}: {message}")


def open_path(target: str) -> ActionResult:
    """Open a folder, file, or URL in the OS file manager / browser."""
    try:
        if IS_WINDOWS:
            os.startfile(target)  # type: ignore[attr-defined]
            return ActionResult(True, f"Открыто: {target}")
        if platform.system().lower() == "darwin":
            subprocess.Popen(["open", target])
            return ActionResult(True, f"Открыто: {target}")
        if shutil.which("xdg-open"):
            subprocess.Popen(
                ["xdg-open", target],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return ActionResult(True, f"Открыто: {target}")
        return ActionResult(False, "Не найден xdg-open для открытия папки")
    except Exception as exc:
        return ActionResult(False, f"Не удалось открыть: {exc}")


def set_autostart(enabled: bool, app_entry: Path | None = None) -> ActionResult:
    """Enable/disable OS login autostart on Windows (Registry) or Linux (XDG .desktop)."""
    entry = app_entry or (Path(__file__).resolve().parent.parent / "main.py")
    if IS_WINDOWS:
        try:
            import winreg  # type: ignore[import-not-found]

            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    if getattr(sys, "frozen", False):
                        cmd = f'"{sys.executable}" --minimized'
                    else:
                        cmd = f'"{sys.executable}" "{entry}" --minimized'
                    winreg.SetValueEx(key, "Nexor", 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, "Nexor")
                    except FileNotFoundError:
                        pass
            return ActionResult(True, "Автозапуск обновлён в реестре Windows")
        except Exception as exc:
            return ActionResult(False, f"Ошибка реестра Windows: {exc}")
    if IS_LINUX:
        autostart_dir = Path.home() / ".config" / "autostart"
        desktop_file = autostart_dir / "nexor.desktop"
        try:
            if enabled:
                autostart_dir.mkdir(parents=True, exist_ok=True)
                exec_cmd = f'"{sys.executable}" --minimized' if getattr(sys, "frozen", False) else f'"{sys.executable}" "{entry}" --minimized'
                content = (
                    "[Desktop Entry]\n"
                    "Type=Application\n"
                    "Name=Nexor\n"
                    "Icon=nexor\n"
                    "Comment=Единый центр управления устройствами\n"
                    f"Exec={exec_cmd}\n"
                    "Terminal=false\n"
                    "X-GNOME-Autostart-enabled=true\n"
                )
                desktop_file.write_text(content, encoding="utf-8")
                return ActionResult(True, f"Автозапуск включён ({desktop_file.name})")
            if desktop_file.exists():
                desktop_file.unlink()
            return ActionResult(True, "Автозапуск отключён")
        except Exception as exc:
            return ActionResult(False, f"Ошибка автозапуска: {exc}")
    return ActionResult(False, "Автозапуск не поддерживается на этой ОС")


def platform_summary() -> dict[str, str]:
    """Return human-readable summary of current OS and active backend stack."""
    if IS_WINDOWS:
        return {
            "os": f"Windows {platform.release()}",
            "audio": "WASAPI (pycaw / comtypes)",
            "bluetooth": "Windows PnP / WinRT Bluetooth",
            "hotkeys": "RegisterHotKey (Win32 API)",
            "glass": "DWM Acrylic / Mica",
            "mobile": "KDE Connect Windows / LAN HTTP",
        }
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "Linux")
    return {
        "os": f"Linux ({desktop})",
        "audio": "PipeWire / PulseAudio (pactl, wpctl)",
        "bluetooth": "BlueZ D-Bus + UPower + SPP RFCOMM",
        "hotkeys": "Hyprland binds / In-app / CLI trigger",
        "glass": "Wayland Translucent + Compositor Blur",
        "mobile": "KDE Connect D-Bus/SFTP + LAN HTTP",
    }
