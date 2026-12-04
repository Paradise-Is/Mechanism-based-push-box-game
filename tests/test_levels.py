"""用预先走通的操作序列校验五关的选关、机关、通关和回放。"""
import tempfile
import unittest
from pathlib import Path

import pygame

from game.app import Session
from game.input import command_for_key
from game.replay import REPLAY_INTERVAL_MS
from game.rules import is_completed

ROUTES = (
    "dsdddwdsaaaawwdss",
    "dwds dssdd wd wdss aaaa wwass",
    "ds dssdd wwwd ss ddd wdssasd wwaaaa ss dsa wwaaa wwasss asd",
    "dw dwdd dd sdss as wdwwawaaaa ssssddddd as wwdwwaw dwds aaaaaa wasssss dsa",
    "wwa dddddd wds assdsss dsa saaawaa sawdwa waaww ssddsaa sddddd "
    "sdddwa was wwddww awdd awaaaaaaaa waassdddd wds",
)


class PresetLevelTests(unittest.TestCase):
    """每关都能从正常选关入口进入并独立重放通关记录。"""

    def test_all_levels_can_be_played_and_replayed(self):
        """逐步验证操作生效、所有门都曾被使用，以及回放终局一致。"""
        with tempfile.TemporaryDirectory() as directory:
            session = Session(replay_dir=Path(directory))
            for number, route in enumerate(ROUTES, 1):
                with self.subTest(level=number):
                    session.handle(command_for_key(getattr(pygame, f"K_{number}")))
                    self.assertEqual(session.mode, "play")
                    level = session.level
                    self.assertEqual(level.id, f"level_{number:02}")
                    self.assertEqual(session.state.steps, 0)
                    self.assertFalse(session.state.open_doors)

                    visited = set()
                    for step, key in enumerate("".join(route.split()), 1):
                        session.handle(command_for_key(getattr(pygame, f"K_{key}")))
                        self.assertEqual(session.state.steps, step)
                        visited.add(session.state.player)
                    self.assertTrue(is_completed(level, session.state))
                    self.assertTrue(all(door.position in visited for door in level.doors))
                    self.assertFalse(session.state.open_doors)
                    self.assertTrue((Path(directory) / f"{level.id}.json").is_file())

                    completed = session.state
                    session.handle("back")
                    session.handle(command_for_key(pygame.K_p))
                    self.assertEqual(session.mode, "replay")
                    self.assertEqual(session.level.id, level.id)
                    self.assertEqual(session.state.steps, 0)
                    for _ in range(completed.steps):
                        session.update(REPLAY_INTERVAL_MS)
                    self.assertTrue(session.playback.finished)
                    self.assertEqual(session.state, completed)
                    session.handle("back")

    def test_menu_wraps_and_enters_selected_level_without_replay(self):
        """菜单可循环选择，没有回放时仍可进入当前关卡。"""
        with tempfile.TemporaryDirectory() as directory:
            session = Session(replay_dir=Path(directory))
            session.handle(command_for_key(pygame.K_UP))
            self.assertEqual(session.selected_level, 5)
            session.handle(command_for_key(pygame.K_DOWN))
            self.assertEqual(session.selected_level, 1)
            session.handle(command_for_key(pygame.K_DOWN))
            session.handle(command_for_key(pygame.K_p))
            self.assertEqual(session.mode, "menu")
            session.handle(command_for_key(pygame.K_RETURN))
            self.assertEqual(session.mode, "play")
            self.assertEqual(session.level.id, "level_02")
