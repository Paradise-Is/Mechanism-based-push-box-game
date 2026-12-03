"""主循环协调游玩、选关与加载错误，游戏规则统一交给 rules。"""
from dataclasses import dataclass, field
from pathlib import Path

import pygame

from game.history import History
from game.input import command_for_key
from game.levels import LEVEL_TITLES, LevelError, load_level
from game.models import Direction, GameState, Level
from game.renderer import Renderer
from game.replay import Playback, ReplayError, load_replay, save_replay
from game.rules import is_completed
from game.settings import FPS, LEVELS_DIR, REPLAYS_DIR, WINDOW_SIZE, WINDOW_TITLE


@dataclass
class Session:
    """界面模式与本轮状态，集中处理输入以便验证真实游玩路径。"""
    mode: str = "menu"
    level: Level | None = None
    state: GameState | None = None
    error: str = ""
    blocked: bool = False
    history: History = field(default_factory=History)
    message: tuple[str, str] | None = None
    replay_dir: Path = REPLAYS_DIR
    playback: Playback | None = None
    replay_error: bool = False
    selected_level: int = 1

    def update(self, elapsed_ms: int) -> None:
        """回放由主循环计时推进，方向输入与历史记录保持隔离。"""
        if self.mode == "replay" and self.playback is not None:
            try:
                self.state = self.playback.update(elapsed_ms)
            except ReplayError as error:
                self.mode, self.error, self.replay_error = "error", str(error), True

    def save_completion(self) -> None:
        """仅在有效移动首次到达终局时保存，失败仍保留通关状态。"""
        try:
            save_replay(self.level, self.history.actions, self.replay_dir)
            self.message = ("通关成功！回放已保存。", "Level complete! Replay saved.")
        except ReplayError as error:
            self.error = str(error)
            self.message = ("通关成功！本次新回放保存失败，旧记录保留。",
                            "Level complete! New replay save failed; previous record kept.")

    def handle(self, command: Direction | str | int | None) -> bool:
        """返回是否继续运行；返回选关后重新进入会重新加载初态。"""
        if (
            self.mode in {"menu", "error"} and type(command) is int
            and 1 <= command <= len(LEVEL_TITLES)
        ):
            self.selected_level, command = command, "start"
        elif self.mode == "menu" and command in (Direction.UP, Direction.DOWN):
            offset = -1 if command == Direction.UP else 1
            self.selected_level = (self.selected_level - 1 + offset) % len(LEVEL_TITLES) + 1
            return True

        level_path = LEVELS_DIR / f"level_{self.selected_level:02}.json"
        if command == "back":
            if self.mode == "menu":
                return False
            self.mode, self.level, self.state = "menu", None, None
            self.history.clear()
            self.blocked, self.message = False, None
            self.playback = None
        elif command == "replay" and (
            self.mode in {"menu", "error"}
            or self.mode == "play" and self.level is not None
            and self.state is not None and is_completed(self.level, self.state)
        ):
            try:
                level = self.level if self.mode == "play" else load_level(level_path)
                actions = load_replay(level, self.replay_dir)
                self.level, self.playback = level, Playback(level, actions)
                self.state = self.playback.state
                self.mode, self.blocked, self.message = "replay", False, None
                self.history.clear()
            except (LevelError, ReplayError) as error:
                self.mode, self.error, self.replay_error = "error", str(error), True
        elif command == "start" and self.mode in {"menu", "error"}:
            try:
                self.level = load_level(level_path)
                self.state = self.history.restart(self.level)
                self.mode, self.blocked, self.error = "play", False, ""
                self.message = None
                self.playback = None
            except LevelError as error:
                self.mode, self.error, self.replay_error = "error", str(error), False
        elif self.mode == "play" and self.level is not None and self.state is not None:
            if command == "restart":
                self.state = self.history.restart(self.level)
                self.blocked = False
                self.error = ""
                self.message = ("已重开，步数和本轮历史已清空。", "Restarted. Steps and history cleared.")
            elif command == "undo" and not is_completed(self.level, self.state):
                self.state, undone = self.history.undo(self.level, self.state)
                self.blocked = False
                self.message = (
                    ("已撤销上一步。", "Last move undone.") if undone else
                    ("当前没有可撤销的操作。", "No moves to undo.")
                )
            elif isinstance(command, Direction) and not is_completed(self.level, self.state):
                self.state, moved = self.history.move(self.level, self.state, command)
                self.blocked = not moved
                self.message = None
                if moved and is_completed(self.level, self.state):
                    self.save_completion()
        return True


def run(*, smoke_test: bool = False) -> None:
    """单帧检查直接加载并绘制关卡；正常启动先显示关卡入口。"""
    pygame.display.init()
    pygame.font.init()
    try:
        screen = pygame.display.set_mode(WINDOW_SIZE)
        """游戏只处理按键指令，关闭文本输入以避免触发输入法。"""
        pygame.key.stop_text_input()
        pygame.display.set_caption(WINDOW_TITLE)
        renderer = Renderer(screen)
        session = Session()
        if smoke_test:
            session.handle("start")
        clock = pygame.time.Clock()
        running = True
        while running:
            elapsed_ms = clock.tick(FPS)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                elif event.type == pygame.KEYDOWN:
                    running = session.handle(command_for_key(event.key))
                    if not running:
                        break
            session.update(elapsed_ms)
            if session.mode == "menu":
                renderer.menu(session.selected_level)
            elif session.mode == "error":
                renderer.error(session.error, session.replay_error)
            else:
                renderer.game(session.level, session.state, session.blocked, session.message,
                              replaying=session.mode == "replay")
            pygame.display.flip()
            if smoke_test:
                if session.mode == "error":
                    raise LevelError(session.error)
                running = False
    finally:
        pygame.quit()
