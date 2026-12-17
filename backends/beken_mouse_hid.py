"""Native HID driver for Beken/Compx 2.4G gaming mice (1d57:fa60 / 1d57:fa55).

Compatible with Furycube G11, Attack Shark X6/X11/X3/R1, and other mice
sharing the exact 0xA0-grant / 0x04-DPI / 0x05-Lighting / 0x06-Polling /
0x03-Battery HID feature-report firmware (derived from MIT-licensed ATKsoft).

Uses pure-stdlib Linux /dev/hidrawN ioctls on Linux and optional `hidapi`
(`pip install hidapi`) on Windows.
"""

from __future__ import annotations

import array
import errno
import glob
import os
import select
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backends.base import ActionResult, IS_LINUX, IS_WINDOWS

_HID_LOCK = threading.Lock()

VENDOR_ID = 0x1D57
KNOWN_PIDS = {0xFA60, 0xFA55, 0xFA61}

RID_EVENT = 0x03
RID_DPI = 0x04
RID_LIGHT = 0x05
RID_POLL = 0x06
RID_PROFILE_SET = 0x0C
RID_READ = 0xA0

GRANT_LENGTH = 8
GRANT_GRANTED = 0x01
GRANT_DELAY_S = 0.25

READ_GRANT_LENGTH = {
    RID_DPI: 0x38,
    RID_LIGHT: 0x0F,
    RID_POLL: 0x09,
    RID_PROFILE_SET: 0x0A,
}

# Byte[3] of polling report 0x06; byte[4] = 0xFF - byte[3]
POLL_BY_BYTE = {0x08: 125, 0x04: 250, 0x02: 500, 0x01: 1000}
BYTE_BY_POLL = {hz: b for b, hz in POLL_BY_BYTE.items()}

LIGHT_MODES = {
    "off": 0x00,
    "static": 0x01,
    "steady": 0x01,
    "breathing": 0x02,
    "neon": 0x03,
    "wave": 0x04,
    "rainbow": 0x04,
    "steady-dpi": 0x05,
    "breathing-dpi": 0x06,
}

# PAW3311 sensitivity lookup table
DPI_3311 = (
    0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0E, 0x0F, 0x10, 0x11, 0x12,
    0x13, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x22, 0x23, 0x24, 0x25,
    0x26, 0x27, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2F, 0x30, 0x31, 0x32, 0x33, 0x34, 0x36, 0x37, 0x38,
    0x39, 0x3A, 0x3B, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x4A, 0x4B,
    0x4C, 0x4D, 0x4E, 0x4F, 0x51, 0x52, 0x53, 0x54, 0x55, 0x57, 0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5E,
    0x5F, 0x60, 0x61, 0x62, 0x63, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6B, 0x6C, 0x6D, 0x6E, 0x6F, 0x70,
    0x72, 0x73, 0x74, 0x75, 0x76, 0x77, 0x79, 0x7A, 0x7B, 0x7C, 0x7D, 0x7F, 0x80, 0x81, 0x82, 0x83,
    0x84, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x8B, 0x8D, 0x8E, 0x8F, 0x90, 0x91, 0x93, 0x94, 0x95, 0x96,
    0x97, 0x98, 0x9A, 0x9B, 0x9C, 0x9D, 0x9E, 0x9F, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA7, 0xA8, 0xA9,
    0xAA, 0xAB, 0xAC, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0xBB, 0xBC,
    0xBD, 0xBE, 0xBF, 0xC0, 0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCC, 0xCD, 0xCF,
    0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD6, 0xD7, 0xD8, 0xD9, 0xDA, 0xDB, 0xDD, 0xDE, 0xDF, 0xE0, 0xE1,
    0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xEA, 0xEB, 0x76, 0x77, 0x79, 0x7A, 0x7B, 0x7C, 0x7D, 0x7F,
    0x80, 0x81, 0x82, 0x83, 0x84, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x8B, 0x8D,
)

UDEV_RULE_PATH = Path("/etc/udev/rules.d/60-nexor-hid.rules")
UDEV_RULE_CONTENT = (
    "# Nexor — user-space hidraw access for Beken/Compx & Furycube/Attack Shark mice\n"
    'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1d57", ATTRS{idProduct}=="fa60", MODE="0660", TAG+="uaccess"\n'
    'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1d57", ATTRS{idProduct}=="fa55", MODE="0660", TAG+="uaccess"\n'
    'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1d57", ATTRS{idProduct}=="fa61", MODE="0660", TAG+="uaccess"\n'
)

DPI_X_OFFSET = 8
DPI_Y_OFFSET = 16
DPI_DOUBLE_MASK_OFFSET = 6
DPI_STAGE_INDEX_OFFSET = 24
DPI_COLOR_OFFSET = 25
DPI_CHECKSUM_OFFSET = 50

LIGHT_MODE_OFFSET = 3
LIGHT_DEEP_LED_OFFSET = 4
LIGHT_DEEP_BRIGHT_OFFSET = 5
LIGHT_RGB_OFFSET = 6
LIGHT_CHECKSUM_OFFSET = 11

BATTERY_NORMAL = 0x01
BATTERY_CHARGING = 0x03
MSG_BATTERY = 0x40
MSG_BATTERY_ALT = 0x41


def checksum16(buf: bytes | bytearray, start: int, end: int) -> int:
    return sum(buf[start:end]) & 0xFFFF


def dpi_to_bytes(dpi: int) -> tuple[int, int, bool]:
    value = int(dpi)
    if value <= 0:
        return 0x00, 0x00, False
    value = max(50, min(26000, value))
    if value == 20100:
        return 0xEB, 0x01, True
    is_double = False
    target = value
    if value > 10000:
        target = (value + 1) // 2
        is_double = True
    if target > 22000:
        combined = 199 + (target - 10100) // 100
        return combined & 0xFF, (combined >> 8) & 0xFF, is_double
    if target > 5000 and target % 100 == 0:
        return DPI_3311[target // 100 - 1], 0x01, is_double
    return DPI_3311[(target - 50) // 50], 0x00, is_double


def bytes_to_dpi(x_byte: int, y_byte: int, is_double: bool) -> int:
    if x_byte == 0 and y_byte == 0:
        return 0
    if y_byte == 0:
        idx = DPI_3311.index(x_byte) if x_byte in DPI_3311 else -1
        value = idx * 50 + 50 if idx >= 0 else 50
    elif y_byte == 1:
        idx = DPI_3311.index(x_byte) if x_byte in DPI_3311 else -1
        value = idx * 100 + 100 if idx >= 0 else 100
    else:
        value = 10100 + (((y_byte << 8) | x_byte) - 199) * 100
    if is_double:
        return 20100 if x_byte == 0xEB else min(26000, value * 2)
    return min(26000, value)


def hex_to_rgb(color_hex: str) -> tuple[int, int, int]:
    c = (color_hex or "#8AB4F8").strip().lstrip("#")
    if len(c) != 6:
        return (0x8A, 0xB4, 0xF8)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        return (0x8A, 0xB4, 0xF8)


def _ioc(direction: int, typ: str, nr: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord(typ) << 8) | nr


def _hidiocgfeature(size: int) -> int:
    return _ioc(3, "H", 0x07, size)


def _hidiocsfeature(size: int) -> int:
    return _ioc(3, "H", 0x06, size)


def parse_report_feature_lengths(descriptor: bytes) -> dict[int, int]:
    """Parse HID report descriptor into {report_id: feature_payload_bytes}."""
    out: dict[int, dict[str, int]] = {}
    rid = size = count = i = 0
    end = len(descriptor)
    while i < end:
        b = descriptor[i]
        if b == 0xFE:
            if i + 1 >= end:
                break
            i += 2 + descriptor[i + 1]
            continue
        tag = b & 0xFC
        blen = 4 if (b & 0x03) == 3 else (b & 0x03)
        data = int.from_bytes(descriptor[i + 1 : i + 1 + blen], "little") if blen else 0
        if tag == 0x84:
            rid = data
        elif tag == 0x74:
            size = data
        elif tag == 0x94:
            count = data
        elif tag == 0xB0:  # Feature
            slot = out.setdefault(rid, {})
            slot["feature"] = slot.get("feature", 0) + (size * count + 7) // 8
        i += 1 + blen
    return {r: d["feature"] for r, d in out.items() if d.get("feature")}


@dataclass
class BekenNodeInfo:
    path: str
    vid: int
    pid: int
    name: str
    features: dict[int, int]
    accessible: bool

    def transfer_len(self, rid: int) -> int:
        return self.features[rid] + 1 if rid in self.features else READ_GRANT_LENGTH.get(rid, 8)


def find_config_node() -> BekenNodeInfo | None:
    """Locate the vendor config HID interface (exposes 0x04 DPI and 0xA0 grant)."""
    if IS_LINUX:
        for root in sorted(
            glob.glob("/sys/class/hidraw/hidraw*"),
            key=lambda p: int(p.rsplit("hidraw", 1)[1]),
        ):
            try:
                uevent = Path(root, "device", "uevent").read_text(encoding="utf-8", errors="ignore")
                props = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
                hid_id = props.get("HID_ID", "").split(":")
                if len(hid_id) != 3:
                    continue
                vid, pid = int(hid_id[1], 16), int(hid_id[2], 16)
                if vid != VENDOR_ID or pid not in KNOWN_PIDS:
                    continue
                desc = Path(root, "device", "report_descriptor").read_bytes()
                feats = parse_report_feature_lengths(desc)
                if RID_DPI in feats and RID_READ in feats:
                    dev_path = "/dev/" + os.path.basename(root)
                    accessible = os.access(dev_path, os.R_OK | os.W_OK)
                    return BekenNodeInfo(
                        path=dev_path,
                        vid=vid,
                        pid=pid,
                        name=props.get("HID_NAME", "Furycube G11"),
                        features=feats,
                        accessible=accessible,
                    )
            except OSError:
                continue
        return None

    if IS_WINDOWS:
        try:
            import hid  # type: ignore[import-not-found]

            for entry in hid.enumerate(VENDOR_ID):
                pid = int(entry.get("product_id", 0))
                if pid in KNOWN_PIDS and entry.get("usage_page", 0) >= 0xFF00:
                    return BekenNodeInfo(
                        path=str(entry["path"]),
                        vid=VENDOR_ID,
                        pid=pid,
                        name=str(entry.get("product_string") or "Furycube G11"),
                        features={k: v - 1 for k, v in READ_GRANT_LENGTH.items()},
                        accessible=True,
                    )
        except Exception:
            return None
    return None


def install_udev_rule() -> ActionResult:
    """Install udev rule for 1d57:fa60/fa55 via pkexec (Linux only, explicit user action)."""
    if not IS_LINUX:
        return ActionResult(False, "Правила udev нужны только на Linux")
    cmd_script = (
        f"cat <<'EOF' > {UDEV_RULE_PATH}\n{UDEV_RULE_CONTENT}EOF\n"
        f"chmod 0644 {UDEV_RULE_PATH}\n"
        "udevadm control --reload-rules\n"
        "udevadm trigger --action=add --subsystem-match=hidraw\n"
    )
    if shutil.which("pkexec"):
        try:
            res = subprocess.run(["pkexec", "sh", "-c", cmd_script], capture_output=True, text=True, timeout=60)
            if res.returncode == 0:
                return ActionResult(
                    True,
                    "Доступ открыт! Если мышь ещё не отвечает — переподключите 2.4G-приёмник.",
                )
            return ActionResult(False, res.stderr.strip() or "Установка отменена")
        except Exception as exc:
            return ActionResult(False, f"Ошибка pkexec: {exc}")
    return ActionResult(
        False,
        f"Выполните в терминале: sudo tee {UDEV_RULE_PATH} && sudo udevadm control --reload-rules",
    )


class _HidTransport:
    """Unified thin wrapper around Linux /dev/hidrawN or Windows hidapi."""

    def __init__(self, node: BekenNodeInfo) -> None:
        self.node = node
        self.fd: int | None = None
        self.hdev: Any = None

    def __enter__(self) -> _HidTransport:
        if IS_LINUX:
            import fcntl  # noqa: F401

            self.fd = os.open(self.node.path, os.O_RDWR | os.O_NONBLOCK)
        elif IS_WINDOWS:
            import hid  # type: ignore[import-not-found]

            self.hdev = hid.device()
            self.hdev.open_path(self.node.path.encode() if isinstance(self.node.path, str) else self.node.path)
            self.hdev.set_nonblocking(1)
        return self

    def __exit__(self, *_: Any) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.hdev is not None:
            try:
                self.hdev.close()
            except Exception:
                pass
            self.hdev = None

    def set_feature(self, payload: bytes | bytearray) -> None:
        if self.fd is not None:
            import fcntl

            buf = array.array("B", bytes(payload))
            fcntl.ioctl(self.fd, _hidiocsfeature(len(buf)), buf, True)
        elif self.hdev is not None:
            self.hdev.send_feature_report(list(bytes(payload)))

    def get_feature(self, rid: int, length: int) -> bytearray:
        if self.fd is not None:
            import fcntl

            buf = array.array("B", [0] * length)
            buf[0] = rid & 0xFF
            fcntl.ioctl(self.fd, _hidiocgfeature(length), buf, True)
            return bytearray(buf)
        if self.hdev is not None:
            data = self.hdev.get_feature_report(rid & 0xFF, length)
            return bytearray(data)
        raise OSError("HID transport not open")

    def read_event(self, timeout_s: float) -> bytes | None:
        if self.fd is not None:
            ready, _, _ = select.select([self.fd], [], [], timeout_s)
            if not ready:
                return None
            try:
                return os.read(self.fd, 64)
            except (BlockingIOError, OSError) as exc:
                if getattr(exc, "errno", None) == errno.EAGAIN:
                    return None
                raise
        if self.hdev is not None:
            deadline = time.time() + timeout_s
            while time.time() < deadline:
                raw = self.hdev.read(64)
                if raw:
                    return bytes(raw)
                time.sleep(0.05)
        return None


def _grant_and_read(tr: _HidTransport, rid: int, parameter: int = 0x01, retries: int = 3) -> bytearray:
    """Perform the 0xA0 grant round-trip and fetch one feature report with retry."""
    declared = READ_GRANT_LENGTH[rid]
    last_err: Exception | None = None
    for attempt in range(max(1, retries)):
        try:
            req = bytearray(GRANT_LENGTH)
            req[0] = RID_READ
            req[1] = rid
            req[2] = declared
            req[3] = 0x00
            req[4] = parameter
            tr.set_feature(req)
            time.sleep(GRANT_DELAY_S)
            ans = tr.get_feature(RID_READ, GRANT_LENGTH)
            if len(ans) < 2 or ans[1] != GRANT_GRANTED:
                raise RuntimeError("Мышь отклонила запрос чтения (подвиньте мышь, если она спит)")
            wire_len = tr.node.transfer_len(rid)
            raw = tr.get_feature(rid, wire_len)
            if len(raw) < declared:
                raw.extend(b"\x00" * (declared - len(raw)))
            return raw[:declared]
        except Exception as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(0.15)
    assert last_err is not None
    raise last_err


def _active_stage_index(buf: bytes | bytearray) -> int:
    """Return 0-based active DPI stage index from report 0x04 byte[24] (1-based 1..8)."""
    raw_stage = int(buf[DPI_STAGE_INDEX_OFFSET])
    if 1 <= raw_stage <= 8:
        return raw_stage - 1
    return 0


def _write_report(tr: _HidTransport, full_buf: bytearray) -> None:
    rid = full_buf[0]
    wire_len = tr.node.transfer_len(rid)
    trimmed = bytearray(full_buf[:wire_len])
    if len(trimmed) < wire_len:
        trimmed.extend(b"\x00" * (wire_len - len(trimmed)))
    tr.set_feature(trimmed)


def decode_battery_event(raw: bytes) -> tuple[int, bool] | None:
    if len(raw) != 5 or raw[0] != RID_EVENT:
        return None
    event_code, state, pct = raw[2], raw[3], raw[4]
    if event_code in (MSG_BATTERY, MSG_BATTERY_ALT) and 0 <= pct <= 100:
        return int(pct), (state != BATTERY_NORMAL)
    return None


def read_status(timeout_s: float = 0.65) -> ActionResult:
    """Read DPI active stage, lighting color/mode, polling rate, and wait briefly for battery."""
    node = find_config_node()
    if node is None:
        return ActionResult(False, "Мышь Furycube G11 (1d57:fa60) не найдена")
    if not node.accessible:
        return ActionResult(
            False,
            f"Нет прав доступа к {node.path}. Нажмите «Открыть доступ (udev)».",
            {"needs_udev": True},
        )
    data: dict[str, Any] = {}
    with _HID_LOCK:
        try:
            with _HidTransport(node) as tr:
                try:
                    dpi_raw = _grant_and_read(tr, RID_DPI, 0x01)
                    stage = _active_stage_index(dpi_raw)
                    x_b = dpi_raw[DPI_X_OFFSET + stage]
                    y_b = dpi_raw[DPI_Y_OFFSET + stage]
                    dbl = bool((dpi_raw[DPI_DOUBLE_MASK_OFFSET] >> stage) & 1)
                    data["dpi"] = bytes_to_dpi(x_b, y_b, dbl)
                    data["dpi_stage"] = stage + 1
                except Exception:
                    pass
                try:
                    light_raw = _grant_and_read(tr, RID_LIGHT, 0x01)
                    r, g, b = light_raw[LIGHT_RGB_OFFSET : LIGHT_RGB_OFFSET + 3]
                    mode_nibble = light_raw[LIGHT_MODE_OFFSET] >> 4
                    mode_map = {0: "off", 1: "static", 2: "breathing", 3: "neon", 4: "wave", 5: "static", 6: "breathing"}
                    data["rgb_color"] = f"#{r:02X}{g:02X}{b:02X}"
                    data["rgb_mode"] = mode_map.get(mode_nibble, "static")
                    data["brightness"] = light_raw[LIGHT_DEEP_BRIGHT_OFFSET] & 0x0F
                except Exception:
                    pass
                try:
                    poll_raw = _grant_and_read(tr, RID_POLL, 0x01)
                    if poll_raw[3] in POLL_BY_BYTE:
                        data["polling_rate"] = POLL_BY_BYTE[poll_raw[3]]
                except Exception:
                    pass
                deadline = time.time() + timeout_s
                while time.time() < deadline:
                    pkt = tr.read_event(min(0.25, max(0.05, deadline - time.time())))
                    if pkt:
                        batt = decode_battery_event(pkt)
                        if batt is not None:
                            data["battery"], data["charging"] = batt
                            break
            return ActionResult(True, "Статус Furycube G11 обновлён", data=data)
        except Exception as exc:
            return ActionResult(False, f"Ошибка связи с мышью: {exc}")


def set_dpi(dpi: int) -> ActionResult:
    """Read-modify-write active stage DPI in report 0x04, verify via read-back, and sync LED."""
    node = find_config_node()
    if node is None:
        return ActionResult(False, "Мышь 1d57:fa60 не найдена")
    if not node.accessible:
        return ActionResult(False, f"Нет прав к {node.path}. Нажмите «Открыть доступ (udev)».", {"needs_udev": True})
    with _HID_LOCK:
        try:
            with _HidTransport(node) as tr:
                buf = _grant_and_read(tr, RID_DPI, 0x01)
                stage = _active_stage_index(buf)
                x_b, y_b, is_dbl = dpi_to_bytes(dpi)
                buf[DPI_X_OFFSET + stage] = x_b
                buf[DPI_Y_OFFSET + stage] = y_b
                if is_dbl:
                    buf[DPI_DOUBLE_MASK_OFFSET] |= 1 << stage
                else:
                    buf[DPI_DOUBLE_MASK_OFFSET] &= ~(1 << stage)
                csum = checksum16(buf, 3, DPI_CHECKSUM_OFFSET)
                buf[DPI_CHECKSUM_OFFSET] = csum >> 8
                buf[DPI_CHECKSUM_OFFSET + 1] = csum & 0xFF
                _write_report(tr, buf)
                time.sleep(0.08)
                try:
                    light_buf = _grant_and_read(tr, RID_LIGHT, 0x01)
                    _write_report(tr, light_buf)
                except Exception:
                    pass
                actual = bytes_to_dpi(x_b, y_b, is_dbl)
                try:
                    rb = _grant_and_read(tr, RID_DPI, 0x01)
                    rb_stage = _active_stage_index(rb)
                    rb_dbl = bool((rb[DPI_DOUBLE_MASK_OFFSET] >> rb_stage) & 1)
                    actual = bytes_to_dpi(rb[DPI_X_OFFSET + rb_stage], rb[DPI_Y_OFFSET + rb_stage], rb_dbl)
                    stage = rb_stage
                except Exception:
                    pass
                return ActionResult(True, f"DPI (ступень {stage + 1}): {actual}", {"dpi": actual, "dpi_stage": stage + 1})
        except Exception as exc:
            return ActionResult(False, f"Не удалось записать DPI: {exc}")


def set_lighting(color_hex: str, mode: str = "static", brightness: int | None = None) -> ActionResult:
    """Read-modify-write LED color, mode, and optional brightness in report 0x05."""
    node = find_config_node()
    if node is None:
        return ActionResult(False, "Мышь 1d57:fa60 не найдена")
    if not node.accessible:
        return ActionResult(False, f"Нет прав к {node.path}. Нажмите «Открыть доступ (udev)».", {"needs_udev": True})
    mode_val = LIGHT_MODES.get(mode.lower(), LIGHT_MODES["static"])
    r, g, b = hex_to_rgb(color_hex)
    with _HID_LOCK:
        try:
            with _HidTransport(node) as tr:
                buf = _grant_and_read(tr, RID_LIGHT, 0x01)
                buf[LIGHT_MODE_OFFSET] = (mode_val << 4) & 0xF0
                buf[LIGHT_RGB_OFFSET] = r
                buf[LIGHT_RGB_OFFSET + 1] = g
                buf[LIGHT_RGB_OFFSET + 2] = b
                if brightness is not None:
                    br = max(1, min(8, int(brightness)))
                    buf[LIGHT_DEEP_BRIGHT_OFFSET] = (buf[LIGHT_DEEP_BRIGHT_OFFSET] & 0xF0) | br
                csum = checksum16(buf, 3, LIGHT_CHECKSUM_OFFSET)
                buf[LIGHT_CHECKSUM_OFFSET] = csum >> 8
                buf[LIGHT_CHECKSUM_OFFSET + 1] = csum & 0xFF
                _write_report(tr, buf)
                hex_out = f"#{r:02X}{g:02X}{b:02X}"
                return ActionResult(
                    True,
                    f"Подсветка {hex_out} применена ({mode})",
                    {"rgb_color": hex_out, "rgb_mode": mode, "brightness": buf[LIGHT_DEEP_BRIGHT_OFFSET] & 0x0F},
                )
        except Exception as exc:
            return ActionResult(False, f"Не удалось записать подсветку: {exc}")


def set_polling_rate(hz: int) -> ActionResult:
    """Write polling rate (125 / 250 / 500 / 1000 Hz) to report 0x06."""
    if hz not in BYTE_BY_POLL:
        return ActionResult(False, "Поддерживаются частоты: 125, 250, 500, 1000 Гц")
    node = find_config_node()
    if node is None:
        return ActionResult(False, "Мышь 1d57:fa60 не найдена")
    if not node.accessible:
        return ActionResult(False, f"Нет прав к {node.path}. Нажмите «Открыть доступ (udev)».", {"needs_udev": True})
    with _HID_LOCK:
        try:
            with _HidTransport(node) as tr:
                buf = bytearray(READ_GRANT_LENGTH[RID_POLL])
                buf[0] = RID_POLL
                buf[1] = READ_GRANT_LENGTH[RID_POLL]
                buf[2] = 0x01
                rate_byte = BYTE_BY_POLL[hz]
                buf[3] = rate_byte
                buf[4] = (0xFF - rate_byte) & 0xFF
                _write_report(tr, buf)
                return ActionResult(True, f"Частота опроса записана: {hz} Гц", {"polling_rate": hz})
        except Exception as exc:
            return ActionResult(False, f"Не удалось записать частоту: {exc}")
