"""验证撤销跨越机关变化、历史分支、重开与最终方向序列的一致性。"""
import unittest
import tempfile
from pathlib import Path
from dataclasses import replace

import pygame

from game.app import Session
from game.history import History
from game.input import command_for_key
from game.levels import load_level
from game.rules import apply_move, create_initial_state, is_completed
from game.settings import MAX_STEPS


SOLUTION = "dsdddwdsaaaawwdss"


class HistoryTests(unittest.TestCase):
    """使用正式关卡，逐项检查状态与保留方向。"""

    def setUp(self):
        """为每个测试建立独立关卡初态与历史。"""
        self.level = load_level()
        self.history = History()
        self.initial = create_initial_state(self.level)

    def test_undo_all_states_across_open_and_close(self):
        """在通关前连续撤销，开门与关门两种变化均恢复完整快照。"""
        state = self.initial
        snapshots = [state]
        for key in SOLUTION[:-1]:
            state, moved = self.history.move(self.level, state, command_for_key(getattr(pygame, f"K_{key}")))
            self.assertTrue(moved)
            snapshots.append(state)
        self.assertFalse(snapshots[0].open_doors)
        self.assertTrue(snapshots[1].open_doors)
        self.assertTrue(snapshots[-2].open_doors)
        self.assertFalse(snapshots[-1].open_doors)
        for expected in reversed(snapshots[:-1]):
            state, undone = self.history.undo(self.level, state)
            self.assertTrue(undone)
            self.assertIs(state, expected)
            self.assertEqual(len(self.history.actions), state.steps)
        state, undone = self.history.undo(self.level, state)
        self.assertFalse(undone)
        self.assertIs(state, self.initial)
        self.assertEqual(self.history.actions, ())

    def test_rejected_moves_keep_existing_history(self):
        """墙体阻挡和步数上限均保持原状态及已有方向序列。"""
        state, _ = self.history.move(self.level, self.initial, "up")
        actions = self.history.actions
        candidate, moved = self.history.move(self.level, state, "up")
        self.assertFalse(moved)
        self.assertIs(candidate, state)
        self.assertEqual(self.history.actions, actions)
        limited = replace(state, steps=MAX_STEPS)
        candidate, moved = self.history.move(self.level, limited, "right")
        self.assertFalse(moved)
        self.assertIs(candidate, limited)
        self.assertEqual(self.history.actions, actions)

    def test_new_branch_discards_undone_direction(self):
        """撤销后选择新方向，导出的序列准确重演当前局面。"""
        opened, _ = self.history.move(self.level, self.initial, "right")
        saved_actions = self.history.actions
        state, _ = self.history.undo(self.level, opened)
        state, _ = self.history.move(self.level, state, "down")
        self.assertEqual(saved_actions, ("right",))
        self.assertEqual(self.history.actions, ("down",))
        replayed = create_initial_state(self.level)
        for direction in self.history.actions:
            replayed, moved = apply_move(self.level, replayed, direction)
            self.assertTrue(moved)
        self.assertEqual(replayed, state)
        self.assertFalse(replayed.open_doors)

    def test_histories_are_independent(self):
        """分别创建的历史实例保持各自记录。"""
        other = History()
        self.history.move(self.level, self.initial, "right")
        self.assertEqual(other.actions, ())


class HistorySessionTests(unittest.TestCase):
    """通过用户输入验证历史接入、提示和通关锁定。"""

    def setUp(self):
        """从入口进入真实关卡。"""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.session = Session(replay_dir=Path(temporary.name))
        self.session.handle("start")

    def press(self, keys):
        """按真实 WASD、Z 和 R 映射操作。"""
        for key in keys:
            self.session.handle(command_for_key(getattr(pygame, f"K_{key}")))

    def test_restart_undo_then_replay_final_sequence(self):
        """先走错、撤销和重开，再完成关卡，最终序列准确重演通关状态。"""
        self.press("dszdr")
        self.assertEqual(self.session.history.actions, ())
        self.assertEqual(self.session.state.steps, 0)
        self.press(SOLUTION[:-1])
        self.press("zss")
        final = self.session.state
        self.assertTrue(is_completed(self.session.level, final))
        directions = tuple(command_for_key(getattr(pygame, f"K_{key}")).value for key in SOLUTION)
        self.assertEqual(self.session.history.actions, directions)
        replayed = create_initial_state(self.session.level)
        for direction in self.session.history.actions:
            replayed, moved = apply_move(self.session.level, replayed, direction)
            self.assertTrue(moved)
        self.assertEqual(replayed, final)
        self.press("zw")
        self.assertIs(self.session.state, final)
        self.assertEqual(self.session.history.actions, directions)
        self.press("r")
        self.assertEqual(self.session.state, create_initial_state(self.session.level))
        self.assertEqual(self.session.history.actions, ())

    def test_empty_undo_and_successful_undo_feedback(self):
        """空历史显示提示；受阻后撤销有效操作时清除受阻提示。"""
        initial = self.session.state
        self.press("z")
        self.assertIs(self.session.state, initial)
        self.assertEqual(self.session.message[1], "No moves to undo.")
        self.press("ww")
        self.assertTrue(self.session.blocked)
        self.press("z")
        self.assertIs(self.session.state, initial)
        self.assertFalse(self.session.blocked)
        self.assertEqual(self.session.message[1], "Last move undone.")

    def test_return_and_reenter_clears_history(self):
        """离开关卡立即丢弃本轮记录，再进入从零步初态开始。"""
        self.press("d")
        self.session.handle("back")
        self.assertEqual(self.session.history.actions, ())
        self.session.handle("undo")
        self.assertEqual(self.session.mode, "menu")
        self.session.handle("start")
        self.assertEqual(self.session.state.steps, 0)
        self.assertEqual(self.session.history.actions, ())


if __name__ == "__main__":
    unittest.main()
