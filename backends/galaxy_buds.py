"""Experimental Samsung Galaxy Buds SPP (RFCOMM) protocol client.

Implements the community-documented binary framing used by Samsung Galaxy Buds
series (UUID 2e73a4ad-332d-41fc-90e2-16bef06523f2) without disturbing active
A2DP audio links during passive discovery.
"""

from __future__ import annotations

import shutil
import socket
import struct
from dataclasses import dataclass

from backends.base import ActionResult, run_cmd


GALAXY_BUDS_SPP_UUID = "2e73a4ad-332d-41fc-90e2-16bef06523f2"

SOM = 0xFD
EOM = 0xDD

MSG_EXTENDED_STATUS_UPDATED = 0x61
MSG_STATUS_UPDATED = 0x60
MSG_SET_NOISE_CONTROLS = 0x78
MSG_NOISE_CONTROLS_UPDATE = 0x77

NOISE_MODE_BYTES: dict[str, int] = {
    "off": 0x00,
    "anc": 0x01,
    "ambient": 0x02,
}

NOISE_BYTE_TO_MODE: dict[int, str] = {v: k for k, v in NOISE_MODE_BYTES.items()}


def crc16_xmodem(data: bytes) -> int:
    """Compute CRC-16/XMODEM (poly 0x1021, init 0x0000)."""
    crc = 0x0000
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def build_spp_packet(msg_id: int, payload: bytes = b"") -> bytes:
    """Encode a framed Galaxy Buds SPP packet."""
    body = bytes([msg_id & 0xFF]) + payload
    crc = crc16_xmodem(body)
    crc_bytes = struct.pack("<H", crc)
    # Length field: msg_id + payload + crc (2 bytes)
    length = len(body) + 2
    header = bytes([SOM]) + struct.pack("<H", length & 0x03FF)
    return header + body + crc_bytes + bytes([EOM])


@dataclass
class SppFrame:
    msg_id: int
    payload: bytes
    crc_valid: bool


def parse_spp_frames(buffer: bytes) -> list[SppFrame]:
    """Extract all complete SPP frames from a raw byte buffer."""
    frames: list[SppFrame] = []
    idx = 0
    total = len(buffer)
    while idx < total:
        start = buffer.find(bytes([SOM]), idx)
        if start == -1 or start + 6 > total:
            break
        raw_len = struct.unpack_from("<H", buffer, start + 1)[0]
        length = raw_len & 0x03FF
        end_pos = start + 3 + length
        if end_pos >= total or length < 3:
            idx = start + 1
            continue
        if buffer[end_pos] != EOM:
            idx = start + 1
            continue
        body_and_crc = buffer[start + 3 : end_pos]
        body = body_and_crc[:-2]
        recv_crc = struct.unpack_from("<H", body_and_crc, len(body))[0]
        calc_crc = crc16_xmodem(body)
        frames.append(
            SppFrame(
                msg_id=body[0],
                payload=body[1:],
                crc_valid=(recv_crc == calc_crc),
            )
        )
        idx = end_pos + 1
    return frames


def parse_extended_status(payload: bytes) -> dict[str, int | str]:
    """Decode EXTENDED_STATUS_UPDATED (0x61) battery fields verified on Buds Core."""
    info: dict[str, int | str] = {}
    if len(payload) >= 4:
        batt_l = payload[2]
        batt_r = payload[3]
        if 0 <= batt_l <= 100:
            info["left"] = int(batt_l)
        if 0 <= batt_r <= 100:
            info["right"] = int(batt_r)
    # payload[6] is wear placement (e.g. 0x11 = both in ear); payload[7] is case (0xFF when unknown/closed)
    if len(payload) >= 8:
        batt_case = payload[7]
        if 0 <= batt_case <= 100:
            info["case"] = int(batt_case)
    return info


def is_galaxy_buds_uuids(uuids: list[str]) -> bool:
    """Return True if a device advertises Samsung Galaxy Buds SPP UUID."""
    lower = {u.lower() for u in uuids}
    return GALAXY_BUDS_SPP_UUID in lower


def _discover_rfcomm_channel(mac: str) -> int | None:
    """Look up the RFCOMM channel for Galaxy Buds SPP via sdptool when available."""
    if not shutil.which("sdptool"):
        return None
    try:
        res = run_cmd(["sdptool", "browse", mac], timeout=6.0)
        if res.returncode != 0:
            return None
        lines = res.stdout.splitlines()
        in_service = False
        for line in lines:
            low = line.lower()
            if GALAXY_BUDS_SPP_UUID in low:
                in_service = True
            elif in_service and "channel:" in low:
                part = low.split("channel:", 1)[1].strip()
                if part.isdigit():
                    return int(part)
            elif in_service and low.startswith("service name:"):
                in_service = False
    except Exception:
        return None
    return None


_CACHED_CHANNELS: dict[str, int] = {}


def _connect_spp(mac: str, channel: int | None = None, timeout: float = 2.5) -> tuple[socket.socket, int, bytes]:
    """Open an RFCOMM socket to the working Galaxy Buds SPP channel.

    Returns (socket, channel, initial_bytes_pushed_by_buds).
    """
    if not hasattr(socket, "AF_BLUETOOTH") or not hasattr(socket, "BTPROTO_RFCOMM"):
        raise RuntimeError("Python собран без поддержки Bluetooth RFCOMM")
    candidates: list[int] = []
    if channel:
        candidates.append(channel)
    if mac.upper() in _CACHED_CHANNELS and _CACHED_CHANNELS[mac.upper()] not in candidates:
        candidates.append(_CACHED_CHANNELS[mac.upper()])
    detected = _discover_rfcomm_channel(mac)
    if detected and detected not in candidates:
        candidates.append(detected)
    # Buds Core / FE / Buds2 commonly use channel 21 (others 13/14/20/22 or 1..30)
    for ch in (21, 13, 14, 20, 22, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 16, 17, 18, 19, 23, 24, 25):
        if ch not in candidates:
            candidates.append(ch)
    fallback_sock: tuple[socket.socket, int] | None = None
    last_err: Exception | None = None
    for ch in candidates:
        sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        sock.settimeout(min(timeout, 1.4))
        try:
            sock.connect((mac, ch))
            # Prefer a channel that actually pushes a framed 0xFD...0xDD SPP packet
            sock.settimeout(1.1)
            initial = b""
            try:
                initial = sock.recv(512)
            except Exception:
                pass
            if initial and SOM in initial and parse_spp_frames(initial):
                _CACHED_CHANNELS[mac.upper()] = ch
                if fallback_sock is not None:
                    try:
                        fallback_sock[0].close()
                    except Exception:
                        pass
                return sock, ch, initial
            if fallback_sock is None:
                fallback_sock = (sock, ch)
            else:
                sock.close()
        except Exception as exc:
            last_err = exc
            sock.close()
    if fallback_sock is not None:
        sock, ch = fallback_sock
        _CACHED_CHANNELS[mac.upper()] = ch
        return sock, ch, b""
    raise ConnectionError(f"Не удалось открыть SPP-канал к {mac}: {last_err}")


def set_noise_mode(mac: str, mode: str, channel: int | None = None) -> ActionResult:
    """Send SET_NOISE_CONTROLS over Galaxy Buds SPP RFCOMM and listen briefly for status."""
    if mode not in NOISE_MODE_BYTES:
        return ActionResult(False, f"Неизвестный режим шумоподавления: {mode}")
    sock: socket.socket | None = None
    try:
        sock, ch, _ = _connect_spp(mac, channel=channel, timeout=2.5)
        packet = build_spp_packet(MSG_SET_NOISE_CONTROLS, bytes([NOISE_MODE_BYTES[mode]]))
        sock.sendall(packet)
        confirmed = False
        sock.settimeout(0.8)
        try:
            chunk = sock.recv(512)
            for frame in parse_spp_frames(chunk):
                if frame.crc_valid and frame.msg_id in (MSG_NOISE_CONTROLS_UPDATE, MSG_SET_NOISE_CONTROLS, 0x79):
                    confirmed = True
                    break
        except Exception:
            pass
        labels = {"off": "Выкл", "anc": "Шумоподавление (ANC)", "ambient": "Прозрачность"}
        suffix = " (подтверждено)" if confirmed else f" (отправлено, SPP ch {ch})"
        return ActionResult(
            True,
            f"Режим наушников: {labels[mode]}{suffix}",
            data={"mode": mode, "channel": ch, "confirmed": confirmed},
        )
    except Exception as exc:
        return ActionResult(
            False,
            f"SPP недоступен ({exc}). Убедитесь, что наушники подключены и не заняты другим клиентом.",
        )
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def query_extended_battery(mac: str, channel: int | None = None) -> ActionResult:
    """Parse initial EXTENDED_STATUS_UPDATED or wait briefly on SPP socket for battery telemetry."""
    sock: socket.socket | None = None
    try:
        sock, ch, initial = _connect_spp(mac, channel=channel, timeout=3.0)
        buf = bytearray(initial)
        for frame in parse_spp_frames(bytes(buf)):
            if frame.crc_valid and frame.msg_id in (MSG_EXTENDED_STATUS_UPDATED, MSG_STATUS_UPDATED):
                parsed = parse_extended_status(frame.payload)
                if parsed:
                    parsed["channel"] = ch
                    return ActionResult(True, "Получены данные L / R / кейс", data=parsed)
        for _ in range(4):
            try:
                chunk = sock.recv(512)
                if not chunk:
                    break
                buf.extend(chunk)
                for frame in parse_spp_frames(bytes(buf)):
                    if frame.crc_valid and frame.msg_id in (MSG_EXTENDED_STATUS_UPDATED, MSG_STATUS_UPDATED):
                        parsed = parse_extended_status(frame.payload)
                        if parsed:
                            parsed["channel"] = ch
                            return ActionResult(True, "Получены данные L / R / кейс", data=parsed)
            except TimeoutError:
                break
        return ActionResult(False, f"SPP ch {ch}: наушники не прислали пакет EXTENDED_STATUS_UPDATED")
    except Exception as exc:
        return ActionResult(False, f"Не удалось запросить SPP-телеметрию: {exc}")
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass
