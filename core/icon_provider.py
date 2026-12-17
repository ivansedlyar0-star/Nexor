"""Dynamic SVG icon and HSV RGB ColorWheel image providers for QML."""

from __future__ import annotations

import colorsys
import math
import re
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer


_STROKE_COLOR_RE = re.compile(r'stroke="currentColor"')
_STROKE_WIDTH_RE = re.compile(r'stroke-width="[^"]*"')


class LucideIconProvider(QQuickImageProvider):
    """Serves URLs like image://lucide/headphones/F4F6FA/1.75 cleanly at any DPI."""

    def __init__(self, icons_dir: Path) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.icons_dir = icons_dir
        self._cache: dict[tuple[str, str, str, int, int], QImage] = {}

    def requestImage(self, icon_id: str, size: QSize, requested_size: QSize) -> QImage:  # noqa: N802
        parts = icon_id.split("/")
        name = parts[0].strip() if parts else "settings"
        color_hex = parts[1].strip() if len(parts) > 1 and parts[1].strip() else "F4F6FA"
        stroke_w = parts[2].strip() if len(parts) > 2 and parts[2].strip() else "1.75"
        if not color_hex.startswith("#"):
            color_hex = "#" + color_hex

        w = requested_size.width() if requested_size.width() > 0 else 96
        h = requested_size.height() if requested_size.height() > 0 else w
        cache_key = (name, color_hex.upper(), stroke_w, w, h)
        if cache_key in self._cache:
            return self._cache[cache_key]

        svg_path = self.icons_dir / f"{name}.svg"
        if not svg_path.exists():
            img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            return img

        svg_text = svg_path.read_text(encoding="utf-8", errors="ignore")
        svg_text = _STROKE_COLOR_RE.sub(f'stroke="{color_hex}"', svg_text)
        svg_text = _STROKE_WIDTH_RE.sub(f'stroke-width="{stroke_w}"', svg_text)

        renderer = QSvgRenderer(svg_text.encode("utf-8"))
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter)
        painter.end()

        if len(self._cache) < 256:
            self._cache[cache_key] = img
        return img


class ColorWheelProvider(QQuickImageProvider):
    """Serves razor-sharp HSV color wheel disks: image://colorwheel/<val_0_100>."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._cache: dict[tuple[int, int], QImage] = {}

    def requestImage(self, wheel_id: str, size: QSize, requested_size: QSize) -> QImage:  # noqa: N802
        try:
            val_pct = max(5, min(100, int(wheel_id.split("/")[0])))
        except Exception:
            val_pct = 100
        # Bucket brightness by 2% steps so drags stay instantaneous
        val_bucket = (val_pct // 2) * 2
        dim = requested_size.width() if requested_size.width() > 0 else 240
        dim = max(96, min(320, dim))
        key = (dim, val_bucket)
        if key in self._cache:
            return self._cache[key]

        v = val_bucket / 100.0
        img = QImage(dim, dim, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        cx = cy = (dim - 1) / 2.0
        radius = dim / 2.0 - 2.0
        two_pi = math.pi * 2.0

        for y in range(dim):
            dy = y - cy
            for x in range(dim):
                dx = x - cx
                dist = math.hypot(dx, dy)
                if dist > radius + 1.0:
                    continue
                alpha = 255 if dist <= radius else max(0, int((radius + 1.0 - dist) * 255))
                sat = min(1.0, dist / radius)
                ang = math.atan2(dy, dx)
                if ang < 0:
                    ang += two_pi
                r, g, b = colorsys.hsv_to_rgb(ang / two_pi, sat, v)
                argb = (alpha << 24) | (int(r * 255) << 16) | (int(g * 255) << 8) | int(b * 255)
                img.setPixel(x, y, argb)

        if len(self._cache) < 32:
            self._cache[key] = img
        return img


class GlowProvider(QQuickImageProvider):
    """Serves smooth premultiplied radial glow blobs: image://glow/<RRGGBB>/<alpha_0_100>."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._cache: dict[tuple[str, int, int], QImage] = {}

    def requestImage(self, glow_id: str, size: QSize, requested_size: QSize) -> QImage:  # noqa: N802
        parts = glow_id.split("/")
        hex_col = (parts[0] if parts else "A8C9FF").lstrip("#").upper()
        if len(hex_col) != 6:
            hex_col = "A8C9FF"
        try:
            max_alpha = max(1, min(100, int(parts[1]))) / 100.0 if len(parts) > 1 else 0.35
        except Exception:
            max_alpha = 0.35
        dim = requested_size.width() if requested_size.width() > 0 else 256
        dim = max(64, min(320, dim))
        key = (hex_col, int(max_alpha * 100), dim)
        if key in self._cache:
            return self._cache[key]

        r = int(hex_col[0:2], 16)
        g = int(hex_col[2:4], 16)
        b = int(hex_col[4:6], 16)
        img = QImage(dim, dim, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        cx = cy = (dim - 1) / 2.0
        radius = dim / 2.0

        for y in range(dim):
            dy = (y - cy) / radius
            dy2 = dy * dy
            for x in range(dim):
                dx = (x - cx) / radius
                d2 = dx * dx + dy2
                if d2 >= 1.0:
                    continue
                t = 1.0 - math.sqrt(d2)
                # Deterministic micro-dither removes 8-bit gradient banding on dark surfaces
                dither = (((x * 73856093) ^ (y * 19349663)) & 0xFF) / 255.0 - 0.5
                a = max(0, min(255, int((t * t * (3.0 - 2.0 * t)) * max_alpha * 255 + dither * 0.9)))
                pr = (r * a + 127) // 255
                pg = (g * a + 127) // 255
                pb = (b * a + 127) // 255
                img.setPixel(x, y, (a << 24) | (pr << 16) | (pg << 8) | pb)

        if len(self._cache) < 32:
            self._cache[key] = img
        return img


class GlassRimProvider(QQuickImageProvider):
    """Serves 2x-supersampled diagonal Fresnel glass borders: image://glassrim/<w>/<h>/<r>/<alpha>/<stroke_x10>."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._cache: dict[tuple[int, int, int, int, int], QImage] = {}

    def requestImage(self, rim_id: str, size: QSize, requested_size: QSize) -> QImage:  # noqa: N802
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QLinearGradient, QPen

        parts = rim_id.split("/")
        try:
            w = max(16, int(round(float(parts[0])))) if len(parts) > 0 else 200
            h = max(16, int(round(float(parts[1])))) if len(parts) > 1 else 40
            r = max(1.0, min(min(w, h) / 2.0, float(parts[2]))) if len(parts) > 2 else h / 2.0
            a_pct = max(5, min(100, int(parts[3]))) if len(parts) > 3 else 82
            stroke_w = max(0.8, min(4.0, int(parts[4]) / 10.0)) if len(parts) > 4 else 1.3
        except Exception:
            w, h, r, a_pct, stroke_w = 200, 40, 20.0, 82, 1.3

        key = (w, h, int(round(r * 2)), a_pct, int(round(stroke_w * 10)))
        if key in self._cache:
            return self._cache[key]

        scale = 2
        iw, ih = w * scale, h * scale
        img = QImage(iw, ih, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)

        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        pad = (stroke_w * scale) / 2.0 + 1.0
        rect = QRectF(pad, pad, iw - pad * 2.0, ih - pad * 2.0)
        rad = max(1.0, r * scale - pad / 2.0)

        hi = int(255 * (a_pct / 100.0))
        grad = QLinearGradient(0, 0, iw, ih)
        grad.setColorAt(0.0, QColor(255, 255, 255, hi))
        grad.setColorAt(0.26, QColor(255, 255, 255, int(hi * 0.34)))
        grad.setColorAt(0.50, QColor(255, 255, 255, int(hi * 0.14)))
        grad.setColorAt(0.76, QColor(255, 255, 255, int(hi * 0.30)))
        grad.setColorAt(1.0, QColor(255, 255, 255, int(hi * 0.80)))

        painter.setPen(QPen(grad, stroke_w * scale))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, rad, rad)

        grad2 = QLinearGradient(iw, 0, 0, ih)
        grad2.setColorAt(0.0, QColor(255, 255, 255, int(hi * 0.50)))
        grad2.setColorAt(0.22, QColor(255, 255, 255, 0))
        grad2.setColorAt(0.78, QColor(255, 255, 255, 0))
        grad2.setColorAt(1.0, QColor(255, 255, 255, int(hi * 0.45)))
        painter.setPen(QPen(grad2, max(1.0, stroke_w * scale * 0.85)))
        painter.drawRoundedRect(rect, rad, rad)

        painter.end()

        if len(self._cache) < 128:
            self._cache[key] = img
        return img
