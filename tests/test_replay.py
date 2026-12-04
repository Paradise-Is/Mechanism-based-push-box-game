"""验证原子保存、损坏文件拒绝播放和游玩到定时回放的完整流程。"""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pygame

from game.app import Session, run
from game.home import FrontScreen
from game.input import command_for_key
from game.level_select import WATCH
from game.levels import load_level
from game.preferences import Preferences
from game.replay import (
    MAX_REPLAY_BYTES, REPLAY_INTERVAL_MS, ReplayError,
    load_replay, save_replay, validate_replay,
)
from game.rules import is_completed
from game.settings import MAX_STEPS

SOLUTION = "dsdddwdsaaaawwdss"


class ReplayTests(unittest.TestCase):
    """所有文件操作隔离在临时目录，故障注入覆盖旧记录保留。"""

    def setUp(self):
        """为每个测试建立独立关卡、记录和游玩会话。"""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.level = load_level()
        self.path = self.directory / "level_01.json"
        self.actions = tuple(command_for_key(getattr(pygame, f"K_{key}")).value for key in SOLUTION)
        self.session = Session(replay_dir=self.directory)
        self.session.handle("start")

    def press(self, keys):
        """经真实按键映射操作本轮游戏。"""
        for key in keys:
            self.session.handle(command_for_key(getattr(pygame, f"K_{key}")))

    def test_branch_restart_save_and_timed_replay(self):
        """保存最终分支，定时播放保持状态一致，回放结束保持旧记录。"""
        self.press("dszdr")
        self.press(SOLUTION[:-1])
        self.press("zss")
        final = self.session.state
        self.assertTrue(is_completed(self.level, final))
        self.assertEqual(load_replay(self.level, self.directory), self.actions)
        self.assertEqual(set(json.loads(self.path.read_text())), {
            "schema_version", "level_id", "level_version", "actions",
        })
        original = self.path.read_bytes()
        self.session.handle("replay")
        self.assertEqual(self.session.mode, "replay")
        initial = self.session.state
        self.press("dzrp")
        self.assertIs(self.session.state, initial)
        self.session.update(REPLAY_INTERVAL_MS - 1)
        self.assertIs(self.session.state, initial)
        self.session.update(1)
        self.assertEqual(self.session.state.steps, 1)
        for _ in self.actions[1:]:
            self.session.update(REPLAY_INTERVAL_MS)
        self.assertEqual(self.session.state, final)
        self.assertTrue(self.session.playback.finished)
        with patch("game.app.save_replay") as saver:
            self.session.update(10000)
            self.press("dzr")
            saver.assert_not_called()
        self.assertEqual(self.path.read_bytes(), original)
        self.session.handle("back")
        self.session.handle("replay")
        self.assertEqual(self.session.state.steps, 0)

    def test_latest_success_overwrites_single_file(self):
        """同关第二次通关用新有效序列覆盖原文件。"""
        save_replay(self.level, self.actions, self.directory)
        second = ("down", "up") + self.actions
        save_replay(self.level, second, self.directory)
        self.assertEqual(load_replay(self.level, self.directory), second)
        self.assertEqual(list(self.directory.iterdir()), [self.path])

    def test_replace_and_write_failure_preserve_record_and_clean_temporary(self):
        """替换失败或磁盘写入失败时旧文件字节不变，临时文件被清理。"""
        save_replay(self.level, self.actions, self.directory)
        original = self.path.read_bytes()
        for target in ("game.replay.os.replace", "game.replay.os.fsync"):
            with self.subTest(target=target), patch(target, side_effect=PermissionError("denied")):
                with self.assertRaises(ReplayError):
                    save_replay(self.level, ("down", "up") + self.actions, self.directory)
            self.assertEqual(self.path.read_bytes(), original)
            self.assertEqual(list(self.directory.iterdir()), [self.path])

    def test_save_failure_preserves_win_and_reports_failure_once(self):
        """保存失败保留通关状态与旧记录，后续按键保持失败提示。"""
        save_replay(self.level, self.actions, self.directory)
        original = self.path.read_bytes()
        with patch("game.replay.os.replace", side_effect=OSError("disk full")) as replacer:
            self.press(SOLUTION)
            self.assertTrue(is_completed(self.level, self.session.state))
            message = self.session.message
            self.assertIn("failed", message[1])
            self.press("dzz")
            self.assertEqual(self.session.message, message)
            self.assertEqual(replacer.call_count, 1)
        self.assertEqual(self.path.read_bytes(), original)
        self.press("r")
        self.assertEqual(self.path.read_bytes(), original)

    def test_invalid_metadata_and_actions(self):
        """拒绝类型伪装、未知字段、无效方向、受阻及非通关序列。"""
        original = dict(schema_version=1, level_id=self.level.id,
                        level_version=1, actions=list(self.actions))
        mutations = [
            {"schema_version": True}, {"schema_version": 2}, {"level_version": True},
            {"level_version": 2}, {"level_id": "level_02"}, {"extra": 1},
            {"actions": []}, {"actions": "right"}, {"actions": [True]},
            {"actions": [[]]}, {"actions": ["jump"]}, {"actions": ["up", "up"]},
            {"actions": list(self.actions[:-1])}, {"actions": list(self.actions) + ["up"]},
            {"actions": ["down"] * (MAX_STEPS + 1)},
        ]
        for index, mutation in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ReplayError):
                validate_replay({**original, **mutation}, self.level)
        with self.assertRaises(ReplayError):
            validate_replay(original, replace(self.level, version=2))

    def test_missing_damaged_oversized_and_inaccessible_files(self):
        """覆盖缺失、JSON 损坏、编码损坏、超限及权限错误。"""
        with self.assertRaises(ReplayError):
            load_replay(self.level, self.directory)
        for raw in (b'{broken', b'\xff', b' ' * (MAX_REPLAY_BYTES + 1)):
            self.path.write_bytes(raw)
            with self.assertRaises(ReplayError):
                load_replay(self.level, self.directory)
        with patch("pathlib.Path.open", side_effect=PermissionError("denied")):
            with self.assertRaises(ReplayError):
                load_replay(self.level, self.directory)

    def test_failed_replay_keeps_normal_play_accessible(self):
        """播放前完整检查序列，损坏记录留在错误界面并允许正常游玩。"""
        save_replay(self.level, self.actions, self.directory)
        data = json.loads(self.path.read_text())
        data["actions"].append("up")
        self.path.write_text(json.dumps(data))
        self.session.handle("back")
        self.session.handle("replay")
        self.assertEqual(self.session.mode, "error")
        self.assertIsNone(self.session.playback)
        self.session.handle("start")
        self.assertEqual(self.session.mode, "play")
        self.assertEqual(self.session.state.steps, 0)

    def test_replay_main_loop_can_exit_between_steps(self):
        """主循环播放过程中处理返回和退出，按键保持响应。"""
        save_replay(self.level, self.actions, self.directory)
        session = Session(replay_dir=self.directory)
        batches = [[pygame.event.Event(pygame.KEYDOWN, key=key)] for key in (
            pygame.K_p, pygame.K_d, pygame.K_z, pygame.K_r,
            pygame.K_ESCAPE, pygame.K_ESCAPE, pygame.K_ESCAPE,
        )]
        with patch("game.app.Session", return_value=session), patch("pygame.event.get", side_effect=batches):
            run()
        self.assertEqual(session.mode, "home")

    def test_level_select_disables_missing_replay_for_mouse_and_shortcut(self):
        """同一按钮随关卡切换刷新，没有记录时鼠标和快捷键都留在选关页。"""
        save_replay(self.level, self.actions, self.directory)
        session = Session(replay_dir=self.directory, selected_level=2)
        click_watch = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=WATCH.center)

        def events():
            yield [click_watch, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p)]
            self.assertEqual(session.mode, "menu")
            yield [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT)]
            self.assertEqual(session.selected_level, 1)
            yield [click_watch]
            self.assertEqual(session.mode, "replay")
            yield [pygame.event.Event(pygame.QUIT)]

        with (
            patch("game.app.Session", return_value=session),
            patch("game.app.Preferences.load", return_value=Preferences()),
            patch("game.app._display", side_effect=lambda *_: pygame.display.set_mode((960, 640))),
            patch("pygame.event.get", side_effect=events()),
            patch.object(FrontScreen, "button", autospec=True, side_effect=FrontScreen.button) as button,
        ):
            run()
        replay_buttons = [call for call in button.call_args_list if call.args[1] == WATCH]
        self.assertEqual([call.kwargs["disabled"] for call in replay_buttons], [True, False])


if __name__ == "__main__":
    unittest.main()
