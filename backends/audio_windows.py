"""Windows WASAPI audio mixer backend powered by pycaw + comtypes."""

from __future__ import annotations

from backends.base import ActionResult, AudioMixerBackend, IS_WINDOWS, run_cmd
from core.models import AudioEndpointInfo, AudioStreamInfo


class WindowsAudioMixerBackend(AudioMixerBackend):
    """Per-app session mixer and endpoint control for Windows 10/11."""

    def __init__(self) -> None:
        self._pycaw_ok = False
        if IS_WINDOWS:
            try:
                import pycaw.pycaw  # noqa: F401
                import comtypes  # noqa: F401

                self._pycaw_ok = True
            except Exception:
                self._pycaw_ok = False

    def _com_guard(self) -> None:
        import comtypes  # type: ignore[import-not-found]

        try:
            comtypes.CoInitialize()
        except Exception:
            pass

    def list_streams(self) -> list[AudioStreamInfo]:
        if not self._pycaw_ok:
            return []
        try:
            from pycaw.pycaw import AudioUtilities  # type: ignore[import-not-found]

            self._com_guard()
            grouped: dict[str, AudioStreamInfo] = {}
            for session in AudioUtilities.GetAllSessions():
                proc = session.Process
                if not proc:
                    continue
                name = proc.name()
                display = name.replace(".exe", "").replace(".EXE", "")
                key = name.lower()
                vol_iface = session.SimpleAudioVolume
                pct = round(vol_iface.GetMasterVolume() * 100)
                muted = bool(vol_iface.GetMute())
                sid = str(proc.pid)
                if key in grouped:
                    grouped[key].stream_ids.append(sid)
                    grouped[key].volume = max(grouped[key].volume, pct)
                    grouped[key].muted = grouped[key].muted and muted
                else:
                    grouped[key] = AudioStreamInfo(
                        id=key,
                        app_name=display,
                        binary=name,
                        volume=pct,
                        muted=muted,
                        media_name="",
                        stream_ids=[sid],
                    )
            return sorted(grouped.values(), key=lambda s: s.app_name.lower())
        except Exception:
            return []

    def list_endpoints(self) -> list[AudioEndpointInfo]:
        if not self._pycaw_ok:
            return []
        endpoints: list[AudioEndpointInfo] = []
        try:
            from ctypes import POINTER, cast
            from comtypes import CLSCTX_ALL  # type: ignore[import-not-found]
            from pycaw.pycaw import (  # type: ignore[import-not-found]
                AudioUtilities,
                IAudioEndpointVolume,
            )

            self._com_guard()
            for kind, getter in (
                ("sink", AudioUtilities.GetSpeakers),
                ("source", AudioUtilities.GetMicrophone),
            ):
                dev = getter()
                if dev is None:
                    continue
                iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                vol = cast(iface, POINTER(IAudioEndpointVolume))
                pct = round(vol.GetMasterVolumeLevelScalar() * 100)
                muted = bool(vol.GetMute())
                friendly = getattr(dev, "FriendlyName", None) or (
                    "Динамики / Наушники" if kind == "sink" else "Микрофон"
                )
                endpoints.append(
                    AudioEndpointInfo(
                        id=f"default_{kind}",
                        name=f"default_{kind}",
                        description=str(friendly),
                        kind=kind,
                        volume=pct,
                        muted=muted,
                        is_default=True,
                        active=True,
                    )
                )
        except Exception:
            pass
        return endpoints

    def set_stream_volume(self, stream_ids: list[str], percent: int) -> ActionResult:
        if not self._pycaw_ok:
            return ActionResult(False, "Установите pycaw: pip install pycaw comtypes")
        val = max(0, min(100, int(percent))) / 100.0
        target_pids = {int(s) for s in stream_ids if str(s).isdigit()}
        try:
            from pycaw.pycaw import AudioUtilities  # type: ignore[import-not-found]

            self._com_guard()
            changed = 0
            for session in AudioUtilities.GetAllSessions():
                if session.Process and session.Process.pid in target_pids:
                    session.SimpleAudioVolume.SetMasterVolume(val, None)
                    changed += 1
            if changed == 0:
                return ActionResult(False, "Сессия приложения больше не активна")
            return ActionResult(True, f"Громкость: {round(val * 100)}%")
        except Exception as exc:
            return ActionResult(False, f"WASAPI ошибка: {exc}")

    def set_stream_mute(self, stream_ids: list[str], muted: bool) -> ActionResult:
        if not self._pycaw_ok:
            return ActionResult(False, "Установите pycaw: pip install pycaw comtypes")
        target_pids = {int(s) for s in stream_ids if str(s).isdigit()}
        try:
            from pycaw.pycaw import AudioUtilities  # type: ignore[import-not-found]

            self._com_guard()
            for session in AudioUtilities.GetAllSessions():
                if session.Process and session.Process.pid in target_pids:
                    session.SimpleAudioVolume.SetMute(int(muted), None)
            return ActionResult(True, "Поток заглушён" if muted else "Поток включён")
        except Exception as exc:
            return ActionResult(False, f"WASAPI ошибка: {exc}")

    def _default_volume_iface(self, kind: str):
        from ctypes import POINTER, cast
        from comtypes import CLSCTX_ALL  # type: ignore[import-not-found]
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume  # type: ignore[import-not-found]

        self._com_guard()
        dev = AudioUtilities.GetSpeakers() if kind == "sink" else AudioUtilities.GetMicrophone()
        if dev is None:
            return None
        iface = dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(iface, POINTER(IAudioEndpointVolume))

    def set_endpoint_volume(self, endpoint_id: str, kind: str, percent: int) -> ActionResult:
        if not self._pycaw_ok:
            return ActionResult(False, "Установите pycaw: pip install pycaw comtypes")
        val = max(0, min(100, int(percent))) / 100.0
        try:
            vol = self._default_volume_iface(kind)
            if vol is None:
                return ActionResult(False, "Аудиоустройство не найдено")
            vol.SetMasterVolumeLevelScalar(val, None)
            return ActionResult(True, f"Громкость: {round(val * 100)}%")
        except Exception as exc:
            return ActionResult(False, f"WASAPI ошибка: {exc}")

    def set_endpoint_mute(self, endpoint_id: str, kind: str, muted: bool) -> ActionResult:
        if not self._pycaw_ok:
            return ActionResult(False, "Установите pycaw: pip install pycaw comtypes")
        try:
            vol = self._default_volume_iface(kind)
            if vol is None:
                return ActionResult(False, "Аудиоустройство не найдено")
            vol.SetMute(int(muted), None)
            return ActionResult(True, "Звук выключен" if muted else "Звук включён")
        except Exception as exc:
            return ActionResult(False, f"WASAPI ошибка: {exc}")

    def set_default_sink(self, sink_id: str) -> ActionResult:
        if not IS_WINDOWS:
            return ActionResult(False, "Доступно только на Windows")
        # PowerShell AudioDeviceCmdlets fallback if installed
        res = run_cmd(
            ["powershell", "-NoProfile", "-Command", f"Set-AudioDevice -Name '*{sink_id}*'"],
            timeout=6.0,
        )
        if res.returncode == 0:
            return ActionResult(True, "Аудиовыход переключён")
        return ActionResult(
            False,
            "Для смены выхода по умолчанию в Windows установите модуль AudioDeviceCmdlets",
        )

    def set_mic_mute(self, muted: bool | None = None) -> ActionResult:
        if not self._pycaw_ok:
            return ActionResult(False, "Установите pycaw: pip install pycaw comtypes")
        try:
            vol = self._default_volume_iface("source")
            if vol is None:
                return ActionResult(False, "Микрофон не найден")
            target = (not bool(vol.GetMute())) if muted is None else bool(muted)
            vol.SetMute(int(target), None)
            return ActionResult(True, "Микрофон выключен" if target else "Микрофон включён")
        except Exception as exc:
            return ActionResult(False, f"WASAPI ошибка: {exc}")
