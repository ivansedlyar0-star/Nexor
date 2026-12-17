# -*- mode: python ; coding: utf-8 -*-

import sys
from pathlib import Path

is_windows = sys.platform.startswith("win")
is_macos = sys.platform == "darwin"

datas = [
    ("ui", "ui"),
]

hiddenimports = [
    "backends.base",
    "backends.hid_peripherals",
    "backends.beken_mouse_hid",
    "backends.mobile_lan",
    "backends.other_devices",
    "backends.galaxy_buds",
    "backends.companion_server",
    "backends.window_effects",
    "core.controller",
    "core.discovery",
    "core.hotkeys",
    "core.icon_provider",
    "core.models",
    "core.scenarios",
    "core.storage",
    "core.theme_engine",
]

if is_windows:
    hiddenimports.extend([
        "backends.audio_windows",
        "backends.bluetooth_windows",
        "hid",
        "pycaw.pycaw",
        "comtypes",
        "win32api",
        "win32con",
    ])
else:
    hiddenimports.extend([
        "backends.audio_linux",
        "backends.bluez_linux",
    ])

icon_file = None
if is_windows and Path("ui/assets/nexor.ico").exists():
    icon_file = "ui/assets/nexor.ico"
elif Path("ui/assets/nexor.png").exists():
    icon_file = "ui/assets/nexor.png"

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Nexor",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Nexor",
)
