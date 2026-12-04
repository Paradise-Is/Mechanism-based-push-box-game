"""用预先走通的操作序列校验五关的选关、机关、通关和回放。"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pygame

from game.app import Session
from game.challenge import CHALLENGE_LIMITS, ChallengeLimits
from game.input import command_for_key
from game.models import Direction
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

    def test_all_levels_fit_challenge_limits(self):
        """按已知路线完成五个挑战，并验证记录独立保存。"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session = Session(replay_dir=root, challenge_selected=True)
            for number, route in enumerate(ROUTES, 1):
                with self.subTest(level=number):
                    session.handle(number)
                    initial = session.state
                    for key in "".join(route.split()):
                        session.update(450)
                        session.handle(command_for_key(getattr(pygame, f"K_{key}")))
                    self.assertEqual(session.result_status, "saved")
                    self.assertEqual(session.challenge_run.steps_used, session.state.steps)
                    self.assertGreater(session.challenge_run.remaining_ms, 0)
                    self.assertTrue((root / "challenge" / f"{session.level.id}.json").is_file())
                    self.assertFalse((root / f"{session.level.id}.json").exists())
                    session.handle("back")
                    self.assertTrue(session.has_saved_replay())
                    session.handle("normal")
                    self.assertFalse(session.has_saved_replay())
                    session.handle("challenge")
                    session.handle("replay")
                    self.assertEqual(session.state, initial)
                    session.handle("back")

    def test_challenge_clock_freezes_on_pause_and_resets_on_retry(self):
        session = Session(challenge_selected=True)
        session.handle(1)
        session.update(1000)
        remaining = session.challenge_run.remaining_ms
        session.handle("pause")
        session.handle("home")
        session.update(90000)
        self.assertEqual(session.challenge_run.remaining_ms, remaining)
        session.handle("resume")
        session.update(remaining)
        self.assertEqual((session.mode, session.result_status), ("result", "time_limit"))
        self.assertFalse(session.result_replay)
        session.handle("restart")
        self.assertEqual(session.mode, "play")
        self.assertEqual(session.challenge_run.remaining_ms, CHALLENGE_LIMITS["level_01"].seconds * 1000)

    def test_challenge_move_budget_counts_successes_even_after_undo(self):
        with patch.dict(CHALLENGE_LIMITS, {"level_01": ChallengeLimits(45, 2)}):
            session = Session(challenge_selected=True)
            session.handle(1)
            session.handle(Direction.LEFT)
            self.assertTrue(session.blocked)
            self.assertEqual(session.challenge_run.steps_used, 0)
            session.handle(Direction.DOWN)
            session.handle("undo")
            self.assertEqual(session.state.steps, 0)
            self.assertEqual(session.challenge_run.steps_used, 1)
            session.handle(Direction.DOWN)
            self.assertEqual((session.mode, session.result_status), ("result", "step_limit"))
            self.assertEqual(session.result_replay, ("down",))
            session.handle("replay")
            session.update(REPLAY_INTERVAL_MS)
            self.assertTrue(session.playback.finished)
            self.assertEqual(session.state.steps, 1)

    def test_last_challenge_step_can_complete_the_level(self):
        route = ROUTES[0]
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            CHALLENGE_LIMITS, {"level_01": ChallengeLimits(45, len(route))}
        ):
            session = Session(replay_dir=Path(directory), challenge_selected=True)
            session.handle(1)
            for key in route:
                session.handle(command_for_key(getattr(pygame, f"K_{key}")))
            self.assertEqual((session.mode, session.result_status), ("result", "saved"))
