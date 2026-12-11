"""主循环协调游玩、选关与加载错误，游戏规则统一交给 rules。"""
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from sys import platform

import pygame

from game.audio import Audio
from game.challenge import CHALLENGE_LIMITS, ChallengeRun
from game.history import History
from game.home import HOME_ACTIONS, FrontScreen
from game.input import command_for_key
from game.level_select import LevelSelect
from game.levels import LEVEL_TITLES, LevelError, load_level
from game.models import Direction, GameState, Level
from game.play_view import PAUSE_ACTIONS, RESULT_ACTIONS, PlayView
from game.preferences import DEFAULT_KEYS, PREFERENCES_PATH, Preferences
from game.renderer import Renderer
from game.replay import Playback, ReplayError, load_replay, replay_path, save_replay
from game.rules import goal_reachable_cells, is_completed
from game.settings import ASSETS_DIR, FPS, LEVELS_DIR, MAX_STEPS, REPLAYS_DIR, WINDOW_SIZE
from game.settings_panel import SettingsPanel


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
    pause_focus: int = 0
    result_status: str = ""
    result_replay: tuple[str, ...] | None = None
    result_focus: int = 0
    challenge_selected: bool = False
    challenge_run: ChallengeRun | None = None

    def replay_folder(self, challenge: bool) -> Path:
        """每种模式分别保留本关的通关记录。"""
        return self.replay_dir / "challenge" if challenge else self.replay_dir

    def has_saved_replay(self) -> bool:
        """选关时检查当前页是否有可尝试读取的通关记录。"""
        level_id = f"level_{self.selected_level:02}"
        try:
            return replay_path(level_id, self.replay_folder(self.challenge_selected)).is_file()
        except (OSError, ReplayError):
            return False

    def update(self, elapsed_ms: int) -> None:
        """只给实际游玩计时，回放使用独立的播放节奏。"""
        if self.mode == "play" and self.challenge_run is not None:
            run = self.challenge_run
            run.remaining_ms = max(0, run.remaining_ms - max(0, elapsed_ms))
            if run.remaining_ms == 0:
                self.finish_round("time_limit")
        elif self.mode == "replay" and self.playback is not None:
            try:
                self.state = self.playback.update(elapsed_ms)
            except ReplayError as error:
                self.mode, self.error, self.replay_error = "error", str(error), True

    def save_completion(self) -> bool:
        """仅在有效移动首次到达终局时保存，失败仍保留通关状态。"""
        try:
            save_replay(self.level, self.history.actions, self.replay_folder(self.challenge_run is not None))
            self.message = ("通关成功！回放已保存。", "Level complete! Replay saved.")
            return True
        except ReplayError as error:
            self.error = str(error)
            self.message = ("通关成功！本次新回放保存失败，旧记录保留。",
                            "Level complete! New replay save failed; previous record kept.")
            return False

    def finish_round(self, status: str) -> None:
        """固定本局结算信息并准备可播放的通关记录。"""
        self.mode, self.result_focus = "result", 0
        if status == "win":
            status = "saved" if self.save_completion() else "save_failed"
        self.result_status = status
        if status != "save_failed":
            self.result_replay = self.history.actions
            return
        try:
            self.result_replay = load_replay(self.level, self.replay_folder(self.challenge_run is not None))
        except ReplayError:
            self.result_replay = None

    def handle(self, command: Direction | str | int | None) -> bool:
        """返回是否继续运行；返回选关后重新进入会重新加载初态。"""
        if self.mode == "home":
            return self.handle_front(command)
        if self.mode == "menu" and command in {"normal", "challenge", "toggle_challenge"}:
            self.challenge_selected = (not self.challenge_selected if command == "toggle_challenge"
                                       else command == "challenge")
            return True
        if self.mode == "result":
            if command in (Direction.LEFT, Direction.RIGHT, Direction.UP, Direction.DOWN):
                offset = -1 if command in (Direction.LEFT, Direction.UP) else 1
                self.result_focus = (self.result_focus + offset) % len(RESULT_ACTIONS)
                if RESULT_ACTIONS[self.result_focus] == "replay" and not self.result_replay:
                    self.result_focus = (self.result_focus + offset) % len(RESULT_ACTIONS)
                return True
            if command == "start":
                command = RESULT_ACTIONS[self.result_focus]
            if command == "replay" and not self.result_replay:
                return True
            if command not in RESULT_ACTIONS:
                return True
        if self.mode == "help":
            if command in {"back", "pause", "start"}:
                self.mode = "paused"
            return True
        if self.mode == "paused":
            if command in (Direction.UP, Direction.DOWN):
                offset = -1 if command == Direction.UP else 1
                self.pause_focus = (self.pause_focus + offset) % len(PAUSE_ACTIONS)
                return True
            if command == "start":
                command = PAUSE_ACTIONS[self.pause_focus]
            if command == "home":
                self.mode, self.paused, self.front_focus = "home", True, 1
            elif command == "help":
                self.mode = "help"
            elif command in {"resume", "pause", "back"}:
                self.mode, self.paused = "play", False
            return True
        if (
            command == "pause" and self.mode == "play"
            and self.level is not None and self.state is not None
            and not is_completed(self.level, self.state)
        ):
            self.mode, self.pause_focus = "paused", 0
            return True
        if (
            self.mode in {"menu", "error"} and type(command) is int
            and 1 <= command <= len(LEVEL_TITLES)
        ):
            self.selected_level, command = command, "start"
        elif self.mode == "menu" and command in (
            Direction.UP, Direction.DOWN, Direction.LEFT, Direction.RIGHT,
        ):
            offset = -1 if command in (Direction.UP, Direction.LEFT) else 1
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
            self.result_replay = None
            self.challenge_run = None
        elif command == "replay" and (
            self.mode in {"menu", "error", "result"}
        ):
            if self.mode == "menu" and not self.has_saved_replay():
                return True
            try:
                level = self.level if self.mode == "result" else load_level(level_path)
                actions = (self.result_replay if self.mode == "result" else
                           load_replay(level, self.replay_folder(self.challenge_selected)))
                self.level, self.playback = level, Playback(level, actions)
                self.state = self.playback.state
                self.mode, self.blocked, self.message = "replay", False, None
                self.paused = False
                self.history.clear()
                self.result_replay = None
                self.challenge_run = None
            except (LevelError, ReplayError) as error:
                if self.mode == "menu" and not self.has_saved_replay():
                    return True
                self.mode, self.error, self.replay_error = "error", str(error), True
        elif command == "start" and self.mode in {"menu", "error"}:
            try:
                self.level = load_level(level_path)
                self.state = self.history.restart(self.level)
                limits = CHALLENGE_LIMITS[self.level.id] if self.challenge_selected else None
                self.challenge_run = ChallengeRun(limits, limits.seconds * 1000) if limits else None
                self.mode, self.blocked, self.error = "play", False, ""
                self.paused = False
                self.message = None
                self.playback = None
            except LevelError as error:
                self.mode, self.error, self.replay_error = "error", str(error), False
        elif self.mode in {"play", "result"} and self.level is not None and self.state is not None:
            if command == "restart":
                self.state = self.history.restart(self.level)
                if self.challenge_run is not None:
                    limits = self.challenge_run.limits
                    self.challenge_run = ChallengeRun(limits, limits.seconds * 1000)
                self.blocked = False
                self.error = ""
                self.message = ("已重开，步数和本轮历史已清空。", "Restarted. Steps and history cleared.")
                self.mode, self.result_replay = "play", None
            elif command == "undo" and not is_completed(self.level, self.state):
                self.state, undone = self.history.undo(self.level, self.state)
                self.blocked = False
                self.message = (
                    ("已撤销上一步。", "Last move undone.") if undone else
                    ("当前没有可撤销的操作。", "No moves to undo.")
                )
            elif isinstance(command, Direction) and not is_completed(self.level, self.state):
                previous = self.state
                self.state, moved = self.history.move(self.level, previous, command)
                self.blocked = not moved
                self.message = None
                run = self.challenge_run
                if moved and run is not None:
                    run.steps_used += 1
                if is_completed(self.level, self.state):
                    self.finish_round("win")
                elif self.state.steps >= MAX_STEPS or (run is not None and run.steps_used >= run.limits.steps):
                    self.finish_round("step_limit")
                elif moved and self.state.boxes != previous.boxes:
                    if not self.state.boxes <= goal_reachable_cells(self.level):
                        self.finish_round("deadlock")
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
            self.challenge_selected = self.challenge_run is not None
        elif command == "settings":
            self.mode, self.front_focus = "settings", 0
        elif command in {"quit", "back"}:
            return False
        return True


def _key_command(key, mode, prefs):
    """在游玩模式使用玩家绑定，界面导航始终可用。"""
    if mode in {"paused", "help"} and key in prefs.keys("pause"):
        return "pause"
    if mode == "result":
        for action in RESULT_ACTIONS:
            if key in prefs.keys(action):
                return action
        command = command_for_key(key)
        return command if command == "start" or isinstance(command, Direction) else None
    if mode in {"play", "replay"}:
        for action in DEFAULT_KEYS:
            if key in prefs.keys(action):
                return Direction(action) if action in {"up", "down", "left", "right"} else action
        return None
    if mode in {"menu", "error"}:
        if key in prefs.keys("replay"):
            return "replay"
        if key == pygame.K_p:
            return None
        if mode == "menu" and key == pygame.K_TAB:
            return "toggle_challenge"
    return command_for_key(key)


def _enable_windows_dpi():
    """在创建窗口前启用每屏 DPI 感知，避免 Windows 额外放大位图。"""
    if platform == "win32":
        from ctypes import c_void_p, windll

        try:
            windll.user32.SetProcessDpiAwarenessContext(c_void_p(-4))
        except AttributeError:
            windll.user32.SetProcessDPIAware()


def _display(fullscreen, window_size):
    """全屏使用桌面分辨率，窗口保留可拖动调整的实际尺寸。"""
    current = pygame.display.get_surface()
    if (current is not None and pygame.display.get_driver() == "windows"
            and bool(current.get_flags() & pygame.FULLSCREEN) != fullscreen):
        """Windows 原生驱动切换显示模式时重新创建窗口。"""
        caption = pygame.display.get_caption()[0]
        pygame.display.quit()
        pygame.display.init()
        pygame.display.set_caption(caption)
    return pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if fullscreen else (
        pygame.display.set_mode(window_size, pygame.RESIZABLE)
    )


def _viewport(display):
    """保持 3:2 游戏画面比例，绘制与鼠标命中共用视口。"""
    width, height = display.get_size()
    scale = min(width / WINDOW_SIZE[0], height / WINDOW_SIZE[1])
    size = tuple(max(1, round(base * scale)) for base in WINDOW_SIZE)
    return pygame.Rect(((width - size[0]) // 2, (height - size[1]) // 2), size)


def _pointer_position(position, viewport):
    """把显示坐标还原为布局坐标，视口外的黑边不参与点击。"""
    if viewport.collidepoint(position):
        x, y = position[0] - viewport.x, position[1] - viewport.y
        return (int((x + 0.5) * WINDOW_SIZE[0] / viewport.width),
                int((y + 0.5) * WINDOW_SIZE[1] / viewport.height))
    return None


def run(*, smoke_test: bool = False) -> None:
    """正常启动显示首页，单帧检查直接验证关卡载入。"""
    _enable_windows_dpi()
    pygame.display.init()
    pygame.font.init()
    try:
        icon = pygame.image.load(ASSETS_DIR / "icons" / "game-icon.png")
        icon = pygame.transform.smoothscale(icon, (32, 32))
        pygame.display.set_icon(icon)
        prefs = Preferences() if smoke_test else Preferences.load(PREFERENCES_PATH)
        audio = Audio()
        audio.set_volume(prefs.master, prefs.effects)
        desktop = pygame.display.get_desktop_sizes()[0]
        scale = min(1.5, *(0.9 * available / base for available, base in zip(desktop, WINDOW_SIZE)))
        window_size = WINDOW_SIZE if smoke_test else tuple(round(base * scale) for base in WINDOW_SIZE)
        try:
            display = _display(prefs.fullscreen, window_size)
        except pygame.error:
            prefs.fullscreen = False
            display = _display(False, window_size)
        viewport = _viewport(display)
        pygame.key.stop_text_input()
        renderer = Renderer(pygame.Surface(viewport.size))
        renderer.language = prefs.language
        pygame.display.set_caption(renderer.tr("title"))
        front = FrontScreen(renderer)
        level_select = LevelSelect(front)
        play_view = PlayView(front)
        settings = SettingsPanel(front)
        session = Session(mode="menu" if smoke_test else "home")
        if smoke_test:
            session.handle("start")
        clock = pygame.time.Clock()
        running = True
        while running:
            elapsed_ms = clock.tick(FPS)
            if session.mode == "play":
                challenge = session.challenge_run
                previous_ms = challenge.remaining_ms if challenge is not None else None
                session.update(elapsed_ms)
                if previous_ms is not None:
                    audio.countdown(previous_ms, challenge.remaining_ms)
            events = pygame.event.get()
            display = pygame.display.get_surface()
            viewport = _viewport(display)
            if not prefs.fullscreen:
                window_size = display.get_size()
            for event in events:
                if event.type == pygame.QUIT:
                    running = False
                    break
                clicked = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                position = None
                if clicked or event.type == pygame.MOUSEMOTION:
                    position = _pointer_position(event.pos, viewport)
                if session.mode == "settings":
                    before = deepcopy(prefs)
                    result = None
                    if event.type == pygame.KEYDOWN:
                        result = settings.handle_key(event.key, prefs)
                    elif clicked and position is not None:
                        result = settings.click(position, prefs)
                    if result == "back":
                        session.mode, session.front_focus = "home", 2
                    if before.fullscreen != prefs.fullscreen:
                        try:
                            display = _display(prefs.fullscreen, window_size)
                        except pygame.error:
                            prefs.fullscreen = before.fullscreen
                            display = _display(prefs.fullscreen, window_size)
                            settings.notice = "video_failed"
                        pygame.display.set_icon(icon)
                        pygame.key.stop_text_input()
                        viewport = _viewport(display)
                    if prefs != before:
                        if (before.master, before.effects) != (prefs.master, prefs.effects):
                            audio.set_volume(prefs.master, prefs.effects)
                        try:
                            prefs.save(PREFERENCES_PATH)
                        except OSError:
                            settings.notice = "load_prefs_failed"
                    if clicked and result is not None:
                        audio.play("button")
                    continue
                command = None
                if event.type == pygame.KEYDOWN:
                    command = _key_command(event.key, session.mode, prefs)
                elif session.mode == "home" and position is not None:
                    hit = front.hit(position, session.paused)
                    if hit is not None:
                        session.front_focus = hit[0]
                        if clicked:
                            command = hit[1]
                elif session.mode == "menu" and (clicked or event.type == pygame.MOUSEMOTION):
                    hit = level_select.hit(position, session.has_saved_replay())
                    level_select.hovered = hit
                    if clicked:
                        if isinstance(hit, int):
                            session.selected_level = hit
                            audio.play("button")
                        elif hit == "previous":
                            command = Direction.LEFT
                        elif hit == "next":
                            command = Direction.RIGHT
                        else:
                            command = hit
                elif session.mode in {"play", "replay", "paused", "help", "result"} and (
                    clicked or event.type == pygame.MOUSEMOTION
                ):
                    hit = play_view.hit(position, session.mode, bool(session.result_replay))
                    if hit is not None:
                        action, focus = hit
                        if session.mode == "paused":
                            session.pause_focus = focus
                        if session.mode == "result":
                            session.result_focus = focus
                        if clicked:
                            command = action
                if command is None:
                    continue
                moving = session.mode == "play" and isinstance(command, Direction)
                previous_state = session.state
                running = session.handle(command)
                if moving:
                    audio.move(session.level, previous_state, session.state)
                elif clicked or (event.type == pygame.KEYDOWN and command == "start"):
                    audio.play("button")
                if not running:
                    break
            if not running:
                break
            if session.mode == "replay":
                previous_state = session.state
                session.update(elapsed_ms)
                audio.move(session.level, previous_state, session.state)
            in_level = session.mode in {"play", "paused", "help", "result", "replay"}
            challenge_music = (session.challenge_selected if session.mode == "replay"
                               else session.challenge_run is not None)
            audio.music(session.level.id if in_level else None, challenge_music)
            renderer.resize(viewport.size)
            if renderer.language != prefs.language:
                renderer.language = prefs.language
                pygame.display.set_caption(renderer.tr("title"))
            if session.mode == "home":
                front.draw(session.front_focus, session.paused)
            elif session.mode == "settings":
                settings.draw(prefs)
            elif session.mode == "menu":
                level_select.draw(session.selected_level, prefs, session.has_saved_replay(),
                                  session.challenge_selected)
            elif session.mode == "error":
                renderer.error(session.error, session.replay_error)
            else:
                play_view.draw(session.level, session.state, prefs, mode=session.mode,
                               blocked=session.blocked, message=session.message,
                               focus=session.result_focus if session.mode == "result" else session.pause_focus,
                               result_status=session.result_status, can_replay=bool(session.result_replay),
                               replay_finished=session.playback is not None and session.playback.finished,
                               challenge=session.challenge_run)
            if viewport.size != display.get_size():
                display.fill((9, 16, 17))
            display.blit(renderer.canvas.surface, viewport)
            pygame.display.flip()
            if smoke_test:
                if session.mode == "error":
                    raise LevelError(session.error)
                running = False
    finally:
        pygame.quit()
