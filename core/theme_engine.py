"""Cross-platform system accent and Material You palette reader."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backends.base import IS_LINUX, IS_WINDOWS


_GTK_DEFINE_RE = re.compile(r"@define-color\s+([a-zA-Z0-9_\-]+)\s+(#[0-9a-fA-F]{6})\s*;")


def _hex(value: str, fallback: str) -> str:
    v = (value or "").strip()
    if not v:
        return fallback
    if not v.startswith("#"):
        v = "#" + v
    if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v.upper()
    return fallback


def _blend(hex_a: str, hex_b: str, t: float) -> str:
    """Blend two #RRGGBB colors (t=0 -> a, t=1 -> b)."""
    a = hex_a.lstrip("#")
    b = hex_b.lstrip("#")
    ra, ga, ba = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
    rb, gb, bb = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
    r = round(ra + (rb - ra) * t)
    g = round(ga + (gb - ga) * t)
    bl = round(ba + (bb - ba) * t)
    return f"#{r:02X}{g:02X}{bl:02X}"


def read_material_you_palette() -> dict[str, str] | None:
    """Extract live Material You colors from Caelestia / Noctalia / GTK / Windows."""
    if IS_LINUX:
        # 1) Caelestia dynamic Material You scheme.json
        scheme_path = Path.home() / ".local" / "state" / "caelestia" / "scheme.json"
        if scheme_path.exists():
            try:
                raw = json.loads(scheme_path.read_text(encoding="utf-8"))
                cols = raw.get("colours") or raw.get("colors") or {}
                primary = _hex(cols.get("primary", ""), "")
                surface = _hex(cols.get("surface", ""), "")
                on_surface = _hex(cols.get("onSurface", ""), "#EBF0EE")
                if primary and surface:
                    return {
                        "source": "Caelestia Material You",
                        "accent": primary,
                        "accentSoft": _hex(cols.get("secondary", ""), primary),
                        "windowBg": _blend(surface, "#0E1211", 0.45),
                        "surfaceTint": _hex(cols.get("surfaceContainerHigh", ""), _blend(surface, primary, 0.08)),
                        "textPrimary": on_surface,
                        "textSecondary": _hex(cols.get("onSurfaceVariant", ""), "#B0BCBA"),
                        "error": _hex(cols.get("error", ""), "#FA746F"),
                        "border": _hex(cols.get("outlineVariant", ""), _blend(primary, "#FFFFFF", 0.1)),
                    }
            except Exception:
                pass

        # 2) Noctalia / GTK3 CSS fallback
        for css_path in (
            Path.home() / ".config" / "gtk-3.0" / "gtk.css",
            Path.home() / ".config" / "gtk-3.0" / "noctalia.css",
            Path.home() / ".config" / "gtk-4.0" / "gtk.css",
        ):
            if not css_path.exists():
                continue
            try:
                text = css_path.read_text(encoding="utf-8", errors="ignore")
                found = {m.group(1): m.group(2).upper() for m in _GTK_DEFINE_RE.finditer(text)}
                accent = found.get("accent_color") or found.get("accent_bg_color")
                bg = found.get("window_bg_color")
                fg = found.get("window_fg_color")
                if accent:
                    return {
                        "source": css_path.name,
                        "accent": accent,
                        "accentSoft": _blend(accent, "#FFFFFF", 0.2),
                        "windowBg": _blend(bg or "#121517", "#14181A", 0.4),
                        "surfaceTint": _blend(bg or "#121517", accent, 0.09),
                        "textPrimary": fg or "#ECF2F1",
                        "textSecondary": _blend(fg or "#ECF2F1", "#707A78", 0.42),
                        "error": found.get("error_bg_color") or "#F27979",
                        "border": _blend(accent, "#FFFFFF", 0.2),
                    }
            except Exception:
                pass

    if IS_WINDOWS:
        accent = read_system_accent()
        if accent:
            return {
                "source": "Windows DWM",
                "accent": accent,
                "accentSoft": _blend(accent, "#FFFFFF", 0.22),
                "windowBg": _blend("#14171C", accent, 0.08),
                "surfaceTint": _blend("#1C2026", accent, 0.12),
                "textPrimary": "#F2F5F8",
                "textSecondary": "#B1BAC5",
                "error": "#F27979",
                "border": _blend(accent, "#FFFFFF", 0.28),
            }
    return None


def read_system_accent() -> str:
    """Read OS accent color on Windows (registry) or Linux (GTK/Qt6ct)."""
    if IS_WINDOWS:
        try:
            import winreg  # type: ignore[import-not-found]

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as key:
                val, _ = winreg.QueryValueEx(key, "AccentColor")
                # ABGR DWORD -> #RRGGBB
                r = val & 0xFF
                g = (val >> 8) & 0xFF
                b = (val >> 16) & 0xFF
                return f"#{r:02X}{g:02X}{b:02X}"
        except Exception:
            return "#60A5FA"

    if IS_LINUX:
        # Check qt6ct / gtk.css
        for css_path in (
            Path.home() / ".config" / "gtk-3.0" / "gtk.css",
            Path.home() / ".config" / "gtk-3.0" / "noctalia.css",
        ):
            if css_path.exists():
                try:
                    found = {
                        m.group(1): m.group(2).upper()
                        for m in _GTK_DEFINE_RE.finditer(css_path.read_text(encoding="utf-8", errors="ignore"))
                    }
                    if "accent_color" in found:
                        return found["accent_color"]
                except Exception:
                    pass
    return "#8AB4F8"


def build_theme_tokens(style: str, custom_accent: str = "#8AB4F8") -> dict[str, Any]:
    """Return a complete UI color palette dictionary for the selected theme style."""
    style = (style or "liquid_glass").lower()
    sys_accent = read_system_accent()
    mat_you = read_material_you_palette()

    if style == "material_you":
        if mat_you:
            return {
                "style": "material_you",
                "label": "Material You",
                "source": mat_you["source"],
                "accent": mat_you["accent"],
                "windowBg": mat_you["windowBg"],
                "cardTint": _blend(mat_you["surfaceTint"], mat_you["accent"], 0.08),
                "textPrimary": mat_you["textPrimary"],
                "textSecondary": mat_you["textSecondary"],
                "borderTint": mat_you["accent"],
                "sheen": True,
                "isLightAccent": True,
                "statusRed": mat_you["error"],
            }
        return {
            "style": "material_you",
            "label": "Material You",
            "source": "Fallback (ОС / DWM)",
            "accent": sys_accent,
            "windowBg": _blend("#14171B", sys_accent, 0.12),
            "cardTint": _blend("#23272D", sys_accent, 0.10),
            "textPrimary": "#F2F5F8",
            "textSecondary": "#B3BCC6",
            "borderTint": sys_accent,
            "sheen": True,
            "isLightAccent": True,
            "statusRed": "#F27979",
        }

    if style == "system":
        return {
            "style": "system",
            "label": "Цвет системы",
            "source": "ОС / GTK / DWM",
            "accent": sys_accent,
            "windowBg": _blend("#14171B", sys_accent, 0.08),
            "cardTint": _blend("#23272D", sys_accent, 0.09),
            "textPrimary": "#F2F5F8",
            "textSecondary": "#B3BCC6",
            "borderTint": sys_accent,
            "sheen": True,
            "isLightAccent": True,
            "statusRed": "#F27979",
        }

    if style == "graphite":
        return {
            "style": "graphite",
            "label": "Графит",
            "source": "Монохром",
            "accent": "#E6E9EF",
            "windowBg": "#16171A",
            "cardTint": "#2A2D33",
            "textPrimary": "#F5F6F8",
            "textSecondary": "#A8AEB8",
            "borderTint": "#FFFFFF",
            "sheen": False,
            "isLightAccent": True,
            "statusRed": "#F27979",
        }

    if style == "custom":
        accent = _hex(custom_accent, "#8AB4F8")
        return {
            "style": "custom",
            "label": "Свой цвет",
            "source": accent,
            "accent": accent,
            "windowBg": _blend("#121418", accent, 0.11),
            "cardTint": _blend("#22262E", accent, 0.12),
            "textPrimary": "#F4F6FA",
            "textSecondary": "#B6BFCC",
            "borderTint": accent,
            "sheen": True,
            "isLightAccent": True,
            "statusRed": "#F27979",
        }

    # Default: Liquid Glass (2026 refractive cool frosted glass)
    return {
        "style": "liquid_glass",
        "label": "Liquid Glass",
        "source": "2026 Frosted",
        "accent": "#A8C9FF",
        "windowBg": "#181C23",
        "cardTint": "#DCE6F5",
        "textPrimary": "#F5F8FC",
        "textSecondary": "#BBC6D6",
        "borderTint": "#FFFFFF",
        "sheen": True,
        "isLightAccent": True,
        "statusRed": "#F27979",
    }
