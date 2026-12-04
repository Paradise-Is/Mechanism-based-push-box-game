"""通过正式关卡与真实输入映射验证机关解谜闭环及加载失败路径。"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pygame

from game.app import Session, run
from game.home import FrontScreen
from game.input import command_for_key
from game.levels import LevelError, load_level, parse_level
from game.models import Direction
from game.play_view import HELP_BACK, PAUSE_BUTTONS, PAUSE_CONTROL, RESULT_CONTROLS
from game.preferences import Preferences
from game.replay import REPLAY_INTERVAL_MS, replay_path
from game.rules import apply_move, create_initial_state, is_completed
from game.settings import LEVELS_DIR


class MilestoneTests(unittest.TestCase):
    """确定性解法经过开门、过门、返回、关门及最终通关。"""

    def setUp(self):
        """通关测试使用临时目录，保留玩家自己的通关记录。"""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.replay_dir = Path(temporary.name)

    def test_real_keys_complete_level_and_lock_moves(self):
        """验证 17 个真实按键均生效，旧快照保留且通关后锁定。"""
        session = Session(replay_dir=self.replay_dir)
        session.handle(command_for_key(pygame.K_RETURN))
        initial = session.state
        saw_open = saw_crossing = saw_closed_again = False
        solution = "dsdddwdsaaaawwdss"
        for key in solution:
            previous = session.state
            session.handle(command_for_key(getattr(pygame, f"K_{key}")))
            self.assertFalse(session.blocked)
            self.assertEqual(session.state.steps, previous.steps + 1)
            saw_open |= bool(session.state.open_doors)
            saw_crossing |= session.state.player == (4, 3)
            saw_closed_again |= saw_open and not session.state.open_doors
        self.assertTrue(saw_open and saw_crossing and saw_closed_again)
        self.assertTrue(is_completed(session.level, session.state))
        self.assertEqual(session.mode, "result")
        self.assertEqual(session.result_status, "saved")
        self.assertEqual(initial.steps, 0)
        final = session.state
        session.handle(Direction.UP)
        self.assertIs(session.state, final)
        session.handle("restart")
        self.assertEqual(session.state, initial)
        self.assertTrue(session.handle("back"))
        self.assertEqual(session.mode, "menu")
        self.assertTrue(session.handle("back"))
        self.assertEqual(session.mode, "home")
        self.assertFalse(session.handle("back"))

    def test_gate_blocks_before_plate_is_pressed(self):
        """从初态绕过箱子走向门，关闭门阻挡且受阻时零变化。"""
        level = load_level()
        state = create_initial_state(level)
        for direction in ("down", "right", "right"):
            state, moved = apply_move(level, state, direction)
            self.assertTrue(moved)
        candidate, moved = apply_move(level, state, "right")
        self.assertFalse(moved)
        self.assertIs(candidate, state)

    def test_deadlock_result_replays_failed_round_without_a_saved_clear(self):
        """从失败结算点击回放，重现本局失败局面。"""
        session = Session(replay_dir=self.replay_dir)
        session.handle("start")
        for direction in (Direction.DOWN, Direction.RIGHT):
            session.handle(direction)
        session.handle(Direction.UP)
        self.assertEqual((session.mode, session.result_status), ("result", "deadlock"))
        failed_state = session.state
        session.handle("undo")
        self.assertIs(session.state, failed_state)
        self.assertEqual(session.mode, "result")
        replay_button = next(rect for rect, action in RESULT_CONTROLS if action == "replay")
        with (
            patch("game.app.Session", return_value=session),
            patch("game.app.Preferences.load", return_value=Preferences()),
            patch("game.app._display", side_effect=lambda *_: pygame.display.set_mode((960, 640))),
            patch("pygame.event.get", side_effect=[
                [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=replay_button.center)],
                [pygame.event.Event(pygame.QUIT)],
            ]),
        ):
            run()
        self.assertEqual(session.mode, "replay")
        self.assertEqual(session.playback.actions, ("down", "right", "up"))
        for _ in range(3):
            session.update(REPLAY_INTERVAL_MS)
        self.assertTrue(session.playback.finished)
        self.assertEqual(session.state, failed_state)
        self.assertEqual(list(self.replay_dir.iterdir()), [])

    def test_step_limit_result_replays_this_round_and_preserves_previous_clear(self):
        """步数上限回放始于初态，旧通关记录原样保留。"""
        session = Session(replay_dir=self.replay_dir)
        session.handle("start")
        for key in "dsdddwdsaaaawwdss":
            session.handle(command_for_key(getattr(pygame, f"K_{key}")))
        saved_path = replay_path(session.level, self.replay_dir)
        saved_data = saved_path.read_bytes()
        session.handle("restart")
        with patch("game.app.MAX_STEPS", 1):
            session.handle(Direction.DOWN)
        self.assertEqual((session.mode, session.result_status), ("result", "step_limit"))
        failed_state = session.state
        self.assertEqual(session.result_replay, ("down",))
        session.handle("replay")
        self.assertEqual(session.mode, "replay")
        self.assertEqual(session.state.steps, 0)
        session.update(REPLAY_INTERVAL_MS)
        self.assertTrue(session.playback.finished)
        self.assertEqual(session.state, failed_state)
        self.assertEqual(saved_path.read_bytes(), saved_data)

    def test_invalid_level_data(self):
        """覆盖布尔整数、重复坐标、边界缺口、地形冲突和无效引用。"""
        original = json.loads((LEVELS_DIR / "level_01.json").read_text(encoding="utf-8"))
        mutations = [
            {"width": True}, {"extra": 1}, {"id": "level_02"},
            {"boxes": original["boxes"] * 2}, {"walls": original["walls"][1:]},
            {"goals": [[3, 2], [6, 4]]}, {"links": []},
            {"player": [4, 3]}, {"player": [-1, 2]},
            {"links": [{"plate_id": "missing", "door_id": "door_1"}]},
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                parse_level({**copy.deepcopy(original), **mutation}, "level_01")

    def test_load_error_can_retry_and_return(self):
        """加载失败后保持事件处理，支持重试和返回。"""
        session = Session(replay_dir=self.replay_dir)
        with patch("game.app.load_level", side_effect=LevelError("test error")):
            self.assertTrue(session.handle("start"))
        self.assertEqual(session.mode, "error")
        session.handle("start")
        self.assertEqual(session.mode, "play")
        session.handle("back")
        session.handle("start")
        self.assertEqual(session.state.steps, 0)

    def test_main_loop_processes_start_move_return_quit(self):
        """通过事件队列验证主循环实际接入输入与地图绘制。"""
        batches = [[pygame.event.Event(pygame.KEYDOWN, key=key)] for key in (
            pygame.K_RETURN, pygame.K_RETURN, pygame.K_d, pygame.K_TAB, pygame.K_RETURN,
            pygame.K_z, pygame.K_z,
            pygame.K_r, pygame.K_ESCAPE, pygame.K_ESCAPE, pygame.K_ESCAPE,
        )]
        with (
            patch("pygame.event.get", side_effect=batches),
            patch("pygame.key.stop_text_input", wraps=pygame.key.stop_text_input) as stop_text_input,
        ):
            run()
        stop_text_input.assert_called_once_with()

    def test_mouse_pause_help_home_and_resume_preserve_the_run(self):
        """通过真实按钮区域验证暂停期间棋盘、门和历史一起保留。"""
        session = Session(selected_level=1, replay_dir=self.replay_dir)
        session.handle("start")
        session.handle(Direction.RIGHT)
        snapshot, actions = session.state, tuple(session.history.actions)
        self.assertTrue(snapshot.open_doors)

        def check(mode):
            self.assertEqual(session.mode, mode)
            self.assertIs(session.state, snapshot)
            self.assertEqual(tuple(session.history.actions), actions)

        def click(rect):
            return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center)

        def events():
            yield [click(PAUSE_CONTROL)]
            check("paused")
            yield [click(PAUSE_BUTTONS[1]), pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r)]
            check("help")
            yield [click(HELP_BACK)]
            check("paused")
            yield [click(PAUSE_BUTTONS[2])]
            check("home")
            self.assertTrue(session.paused)
            yield [click(FrontScreen.rows()[1])]
            check("play")
            self.assertFalse(session.paused)
            yield [pygame.event.Event(pygame.QUIT)]

        with (
            patch("game.app.Session", return_value=session),
            patch("game.app.Preferences.load", return_value=Preferences()),
            patch("game.app._display", side_effect=lambda *_: pygame.display.set_mode((960, 640))),
            patch("pygame.event.get", side_effect=events()),
        ):
            run()


if __name__ == "__main__":
    unittest.main()
