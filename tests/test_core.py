"""Automated tests for Nexor core protocols, parsing, storage, and scenarios."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from backends import galaxy_buds
from backends.audio_linux import parse_pactl_blocks
from backends.base import ActionResult
from core.hotkeys import generate_hyprland_binds, normalize_hotkey, parse_hotkey
from core.models import AppConfig, DeviceCategory, DeviceInfo, Scenario, ScenarioAction
from core.scenarios import ScenarioEngine, describe_action
from core.storage import StorageManager, get_config_dir


class TestGalaxyBudsProtocol(unittest.TestCase):
    def test_crc16_xmodem_known_vector(self) -> None:
        self.assertEqual(galaxy_buds.crc16_xmodem(b"123456789"), 0x31C3)

    def test_spp_packet_roundtrip(self) -> None:
        pkt = galaxy_buds.build_spp_packet(galaxy_buds.MSG_SET_NOISE_CONTROLS, bytes([0x02]))
        self.assertEqual(pkt[0], galaxy_buds.SOM)
        self.assertEqual(pkt[-1], galaxy_buds.EOM)
        frames = galaxy_buds.parse_spp_frames(b"\x00\xff" + pkt + b"\xaa")
        self.assertEqual(len(frames), 1)
        self.assertTrue(frames[0].crc_valid)
        self.assertEqual(frames[0].msg_id, galaxy_buds.MSG_SET_NOISE_CONTROLS)
        self.assertEqual(frames[0].payload, bytes([0x02]))

    def test_parse_extended_status_batteries(self) -> None:
        # payload[2]=L, [3]=R, [6]=wear placement (0x11), [7]=case (65 or 0xFF when unknown)
        payload = bytes([0x00, 0x0A, 82, 79, 0x01, 0x00, 0x11, 65])
        parsed = galaxy_buds.parse_extended_status(payload)
        self.assertEqual(parsed, {"left": 82, "right": 79, "case": 65})
        closed_case = bytes([0x00, 0x0A, 62, 61, 0x01, 0x00, 0x11, 0xFF])
        self.assertEqual(galaxy_buds.parse_extended_status(closed_case), {"left": 62, "right": 61})

    def test_uuid_detection(self) -> None:
        self.assertTrue(galaxy_buds.is_galaxy_buds_uuids(["0000110b-0000-1000-8000-00805f9b34fb", galaxy_buds.GALAXY_BUDS_SPP_UUID.upper()]))
        self.assertFalse(galaxy_buds.is_galaxy_buds_uuids(["0000110b-0000-1000-8000-00805f9b34fb"]))


class TestAudioParser(unittest.TestCase):
    def test_parse_pactl_russian_locale(self) -> None:
        sample = (
            "Sink Input #121\n"
            "\tMute: no\n"
            "\tVolume: front-left: 36009 /  55% / -15,60 dB,   front-right: 36009 /  55% / -15,60 dB\n"
            "\tProperties:\n"
            '\t\tapplication.name = "Chromium"\n'
            '\t\tapplication.process.binary = "yandexmusic"\n'
            '\t\tmedia.name = "Playback"\n'
            "Sink Input #127\n"
            "\tMute: yes\n"
            "\tVolume: front-left: 65536 / 100% / 0,00 dB\n"
            "\tProperties:\n"
            '\t\tapplication.name = "Discord"\n'
            '\t\tapplication.process.binary = "discord"\n'
        )
        blocks = parse_pactl_blocks(sample)
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0]["volume"], 55)
        self.assertFalse(blocks[0]["muted"])
        self.assertEqual(blocks[0]["properties"]["application.process.binary"], "yandexmusic")
        self.assertEqual(blocks[1]["volume"], 100)
        self.assertTrue(blocks[1]["muted"])


class TestHotkeys(unittest.TestCase):
    def test_parse_and_normalize(self) -> None:
        mods, key = parse_hotkey("super+kp_1")
        self.assertEqual(mods, ["super"])
        self.assertEqual(key, "kp_1")
        self.assertEqual(normalize_hotkey("win+num1"), "Win+Num1")
        self.assertEqual(normalize_hotkey("ctrl + shift + m"), "Ctrl+Shift+M")

    def test_generate_hyprland_binds(self) -> None:
        sc = Scenario(id="s1", name="Test", hotkey="Win+Num1", enabled=True)
        out = generate_hyprland_binds([sc], entry_script=Path("/opt/nexor/main.py"))
        self.assertIn("bind = SUPER, KP_1, exec,", out)
        self.assertIn("--run-scenario s1", out)


class TestStorageAndScenarios(unittest.TestCase):
    def test_storage_seeds_and_roundtrips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = StorageManager(config_dir=Path(tmp))
            scenarios = store.load_scenarios()
            self.assertGreaterEqual(len(scenarios), 2)
            self.assertEqual(scenarios[0].hotkey, "Win+Num1")

            cfg = AppConfig(layout_mode="revolver_h", revolver_sensitivity=1.7)
            store.save_config(cfg)
            loaded_cfg = store.load_config()
            self.assertEqual(loaded_cfg.layout_mode, "revolver_h")
            self.assertAlmostEqual(loaded_cfg.revolver_sensitivity, 1.7)

            dev = DeviceInfo(id="bt:aa:bb", name="Buds Core", category=DeviceCategory.HEADPHONES.value, battery_percent=70)
            store.save_devices([dev])
            loaded = store.load_devices()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].battery_percent, 70)

    def test_legacy_linkhub_config_migration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            legacy = base / "linkhub"
            legacy.mkdir()
            (legacy / "config.json").write_text(json.dumps({"theme_style": "graphite"}), encoding="utf-8")
            with (
                patch("platform.system", return_value="Linux"),
                patch.dict(os.environ, {"XDG_CONFIG_HOME": str(base)}, clear=False),
            ):
                migrated = get_config_dir()
            self.assertEqual(migrated, base / "nexor")
            self.assertTrue((migrated / "config.json").is_file())
            self.assertEqual(json.loads((migrated / "config.json").read_text(encoding="utf-8"))["theme_style"], "graphite")

    def test_scenario_engine_executes_steps(self) -> None:
        hub = MagicMock()
        hub.execute_command.return_value = ActionResult(True, "ok")
        hub.audio_backend.set_mic_mute.return_value = ActionResult(True, "muted")

        engine = ScenarioEngine(hub)
        hp = DeviceInfo(id="hp1", name="Buds", category=DeviceCategory.HEADPHONES.value, connected=True)
        sc = Scenario(
            id="t1",
            name="Talk",
            hotkey="Win+Num1",
            actions=[
                ScenarioAction(type="headphones_noise_mode", params={"mode": "ambient"}),
                ScenarioAction(type="mic_mute", params={"state": "mute"}),
            ],
        )
        logs = engine.run(sc, [hp])
        self.assertEqual(len(logs), 2)
        self.assertTrue(all(x["ok"] for x in logs))
        self.assertEqual(hp.state["noise_mode"], "ambient")
        hub.execute_command.assert_called_once()
        hub.audio_backend.set_mic_mute.assert_called_once_with(True)
        self.assertIn("Прозрачность", describe_action(sc.actions[0]))


class TestBekenMouseHid(unittest.TestCase):
    def test_dpi_roundtrip(self) -> None:
        from backends import beken_mouse_hid as bm

        for target in (800, 1200, 1400, 1600, 3200, 5000, 10000, 20100):
            xb, yb, dbl = bm.dpi_to_bytes(target)
            self.assertEqual(bm.bytes_to_dpi(xb, yb, dbl), target)

    def test_battery_event_decode(self) -> None:
        from backends import beken_mouse_hid as bm

        self.assertEqual(bm.decode_battery_event(bytes([0x03, 0x55, 0x40, 0x01, 74])), (74, False))
        self.assertEqual(bm.decode_battery_event(bytes([0x03, 0x85, 0x41, 0x03, 91])), (91, True))
        self.assertIsNone(bm.decode_battery_event(bytes([0x03, 0x55, 0x10, 0x02, 0x00])))

    def test_hex_to_rgb(self) -> None:
        from backends import beken_mouse_hid as bm

        self.assertEqual(bm.hex_to_rgb("#9dd1c4"), (0x9D, 0xD1, 0xC4))

    def test_active_stage_index_is_one_based(self) -> None:
        from backends import beken_mouse_hid as bm

        buf = bytearray(56)
        buf[bm.DPI_STAGE_INDEX_OFFSET] = 3
        self.assertEqual(bm._active_stage_index(buf), 2)
        buf[bm.DPI_STAGE_INDEX_OFFSET] = 1
        self.assertEqual(bm._active_stage_index(buf), 0)
        buf[bm.DPI_STAGE_INDEX_OFFSET] = 0
        self.assertEqual(bm._active_stage_index(buf), 0)
        buf[bm.DPI_STAGE_INDEX_OFFSET] = 8
        self.assertEqual(bm._active_stage_index(buf), 7)


class TestThemeEngine(unittest.TestCase):
    def test_all_theme_styles(self) -> None:
        from core.theme_engine import build_theme_tokens

        for style in ("liquid_glass", "material_you", "system", "graphite", "custom"):
            tok = build_theme_tokens(style, custom_accent="#FF6B9A")
            self.assertTrue(tok["accent"].startswith("#"))
            self.assertEqual(tok["style"], style)
        custom = build_theme_tokens("custom", custom_accent="#ff6b9a")
        self.assertEqual(custom["accent"], "#FF6B9A")


class TestDiscoveryStateMerge(unittest.TestCase):
    def test_preserves_user_state_over_provider_defaults(self) -> None:
        from unittest.mock import patch
        from core.discovery import DeviceHub

        hub = DeviceHub()
        prev_hp = DeviceInfo(
            id="bt:aa:bb",
            name="Buds",
            category=DeviceCategory.HEADPHONES.value,
            backend_id="bluez",
            state={"noise_mode": "anc"},
        )
        fresh_hp = DeviceInfo(
            id="bt:aa:bb",
            name="Buds",
            category=DeviceCategory.HEADPHONES.value,
            backend_id="bluez",
            state={"noise_mode": "off"},
        )
        prev_mouse = DeviceInfo(
            id="usb:1d57:fa60",
            name="Furycube G11",
            category=DeviceCategory.MOUSE.value,
            backend_id="hid",
            battery_percent=100,
            battery_charging=True,
            state={"dpi": 3200, "rgb_mode": "wave", "rgb_color": "#FF33AA"},
        )
        fresh_mouse = DeviceInfo(
            id="usb:1d57:fa60",
            name="Furycube G11",
            category=DeviceCategory.MOUSE.value,
            backend_id="hid",
            battery_percent=None,
            battery_charging=False,
            state={"dpi": 1400, "rgb_mode": "static", "rgb_color": "#8AB4F8"},
        )
        with (
            patch.object(hub.bt_provider, "discover", return_value=[fresh_hp]),
            patch.object(hub.hid_provider, "discover", return_value=[fresh_mouse]),
            patch.object(hub.mobile_provider, "discover", return_value=[]),
            patch.object(hub.other_provider, "discover", return_value=[]),
        ):
            merged = {d.id: d for d in hub.discover_all(existing=[prev_hp, prev_mouse])}
        self.assertEqual(merged["bt:aa:bb"].state["noise_mode"], "anc")
        self.assertEqual(merged["usb:1d57:fa60"].battery_percent, 100)
        self.assertTrue(merged["usb:1d57:fa60"].battery_charging)
        self.assertEqual(merged["usb:1d57:fa60"].state["dpi"], 3200)
        self.assertEqual(merged["usb:1d57:fa60"].state["rgb_mode"], "wave")
        self.assertEqual(merged["usb:1d57:fa60"].state["rgb_color"], "#FF33AA")


if __name__ == "__main__":
    unittest.main()
