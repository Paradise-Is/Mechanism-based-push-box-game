"""通过正式关卡与真实输入映射验证机关解谜闭环及加载失败路径。"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pygame

from game.app import Session, run
from game.input import command_for_key
from game.levels import LevelError, load_level, parse_level
from game.models import Direction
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


if __name__ == "__main__":
    unittest.main()
