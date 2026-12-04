"""主循环协调游玩、选关与加载错误，游戏规则统一交给 rules。"""
from dataclasses import dataclass, field
from pathlib import Path

import pygame

from game.history import History
from game.home import HOME_ACTIONS, FrontScreen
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
    front_focus: int = 0
    paused: bool = False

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
        if self.mode == "home":
            return self.handle_front(command)
        if (
            command == "pause" and self.mode == "play"
            and self.level is not None and self.state is not None
            and not is_completed(self.level, self.state)
        ):
            self.mode, self.paused, self.front_focus = "home", True, 1
            return True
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
                self.mode, self.front_focus = "home", 1 if self.paused else 0
                return True
            if self.mode == "error" and self.paused:
                self.mode, self.error = "menu", ""
                return True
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
                self.paused = False
                self.history.clear()
            except (LevelError, ReplayError) as error:
                self.mode, self.error, self.replay_error = "error", str(error), True
        elif command == "start" and self.mode in {"menu", "error"}:
            try:
                self.level = load_level(level_path)
                self.state = self.history.restart(self.level)
                self.mode, self.blocked, self.error = "play", False, ""
                self.paused = False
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

    def handle_front(self, command: Direction | str | int | None) -> bool:
        """首页和设置共享键盘焦点，鼠标直接传入对应动作。"""
        actions = HOME_ACTIONS
        if command in (Direction.UP, Direction.DOWN):
            offset = -1 if command == Direction.UP else 1
            self.front_focus = (self.front_focus + offset) % len(actions)
            if self.front_focus == 1 and not self.paused:
                self.front_focus = (self.front_focus + offset) % len(actions)
            return True
        if command == "start":
            command = actions[self.front_focus]
        if command == "choose":
            self.mode = "menu"
        elif command == "resume" and self.paused:
            self.mode, self.paused = "play", False
        elif command == "settings":
            self.mode, self.front_focus = "settings", 0
        elif command in {"quit", "back"}:
            return False
        return True


def run(*, smoke_test: bool = False) -> None:
    """启动后展示首页，输入进入选关、暂停恢复或退出。"""
    pygame.display.init()
    pygame.font.init()
    try:
        screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.key.stop_text_input()
        pygame.display.set_caption(WINDOW_TITLE)
        renderer = Renderer(screen)
        front = FrontScreen(renderer)
        session = Session(mode="menu" if smoke_test else "home")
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
                if session.mode == "settings":
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                        session.mode, session.front_focus = "home", 2
                    continue
                command = None
                if event.type == pygame.KEYDOWN:
                    command = command_for_key(event.key)
                elif session.mode == "home" and (
                    event.type == pygame.MOUSEMOTION
                    or event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                ):
                    hit = front.hit(event.pos, session.paused)
                    if hit is not None:
                        session.front_focus = hit[0]
                        if event.type == pygame.MOUSEBUTTONDOWN:
                            command = hit[1]
                if command is not None:
                    running = session.handle(command)
                    if not running:
                        break
            if not running:
                break
            session.update(elapsed_ms)
            if session.mode == "home":
                front.draw(session.front_focus, session.paused)
            elif session.mode == "settings":
                front.draw_background()
                renderer.text("设置", "Settings", 110, title=True)
                renderer.text("Esc：返回首页", "Esc: Back to title", 190)
            elif session.mode == "menu":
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
