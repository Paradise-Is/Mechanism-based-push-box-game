"""课程测试补充项：偏好数据边界、资源加载和音频提示。"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

import pygame

from game.app import _display
from game.audio import Audio, EFFECTS, LEVEL_TRACK_GROUPS
from game.preferences import Preferences
from game.settings import ASSETS_DIR


class SystemTests(unittest.TestCase):
    def test_windows_recreates_display_when_switching_fullscreen(self):
        """切换模式时重建显示设备并恢复窗口标题。"""
        for fullscreen in (True, False):
            with self.subTest(fullscreen=fullscreen), patch("game.app.pygame.display") as display:
                surface = Mock()
                surface.get_flags.return_value = 0 if fullscreen else pygame.FULLSCREEN
                display.get_surface.return_value = surface
                display.get_driver.return_value = "windows"
                display.get_caption.return_value = ("Mechanism Push Box", "")
                self.assertIs(_display(fullscreen, (1200, 800)), display.set_mode.return_value)
                size = (0, 0) if fullscreen else (1200, 800)
                flags = pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE
                self.assertEqual(display.mock_calls[-4:], [
                    call.quit(), call.init(), call.set_caption("Mechanism Push Box"), call.set_mode(size, flags),
                ])

    def test_preferences_round_trip_and_invalid_volume_boundaries(self):
        """隔离用户存档，验证合法偏好持久化与非法值回退。"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            prefs = Preferences(language="ja", master=0, effects=100, fullscreen=True)
            self.assertTrue(prefs.assign("undo", pygame.K_u))
            prefs.save(path)
            self.assertEqual(Preferences.load(path), prefs)
            for value in (-1, 101, True, None, "50"):
                with self.subTest(invalid_volume=value):
                    path.write_text(json.dumps({"master": value, "effects": 0}), encoding="utf-8")
                    loaded = Preferences.load(path)
                    self.assertEqual(loaded.master, Preferences().master)
                    self.assertEqual(loaded.effects, 0)
            path.write_text("{", encoding="utf-8")
            self.assertEqual(Preferences.load(path), Preferences())

    def test_reserved_or_conflicting_key_keeps_previous_binding(self):
        """保留键和已占用键不会覆盖生效中的自定义按键。"""
        prefs = Preferences()
        self.assertTrue(prefs.assign("undo", pygame.K_u))
        for invalid_key in (pygame.K_RETURN, pygame.K_r, None):
            with self.subTest(key=invalid_key):
                self.assertFalse(prefs.assign("undo", invalid_key))
                self.assertEqual(prefs.keys("undo"), (pygame.K_u,))

    def test_scene_assets_decode_and_countdown_emits_five_ticks(self):
        """在 SDL 测试驱动中验证资源可加载和倒计时触发次数。"""
        driver = patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"})
        driver.start()
        self.addCleanup(driver.stop)
        self.addCleanup(pygame.quit)
        audio = Audio()
        self.assertTrue(audio.ready)
        self.assertEqual(set(audio.effects), set(EFFECTS))
        audio.set_volume(80, 70)
        self.assertAlmostEqual(audio.effects["step"].get_volume(), 0.56, delta=0.01)
        for challenge in (False, True):
            for level_id, group in LEVEL_TRACK_GROUPS.items():
                with self.subTest(level=level_id, challenge=challenge):
                    audio.music(level_id, challenge)
                    prefix = "challenge" if challenge else "normal"
                    self.assertEqual(audio.track, f"{prefix}-{group}")
                    self.assertTrue(pygame.mixer.music.get_busy())
        audio.music()
        self.assertEqual(audio.track, "menu")
        self.assertTrue(pygame.mixer.music.get_busy())
        for filename in ("home.png", *(f"{level}.jpg" for level in LEVEL_TRACK_GROUPS)):
            self.assertGreater(pygame.image.load(ASSETS_DIR / "images" / filename).get_width(), 0)
        with patch.object(audio, "play") as play:
            for previous in range(6100, 0, -100):
                audio.countdown(previous, previous - 100)
            self.assertEqual(play.call_args_list, [call("countdown")] * 5)
