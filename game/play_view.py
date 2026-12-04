"""游玩界面的棋盘、状态栏与暂停页面。"""
import pygame

from game.board_view import draw_board
from game.home import GOLD, INK, MUTED, TEAL
from game.localization import TEXT
from game.rules import is_completed
from game.settings import MAX_STEPS
from game.settings_panel import key_label

BOARD = pygame.Rect(28, 80, 904, 480)
PAUSE_CONTROL = pygame.Rect(772, 22, 160, 46)
STAT_BAR = pygame.Rect(28, 576, 231, 48)
RESULT_BUTTONS = tuple(pygame.Rect(468 + i * 156, 576, 152, 48) for i in range(3))
PAUSE_ACTIONS = ("resume", "help", "home")
PAUSE_BUTTONS = tuple(pygame.Rect(325, 248 + i * 62, 310, 51) for i in range(3))
HELP_BACK = pygame.Rect(202, 495, 210, 47)


class PlayView:
    """棋盘、状态栏与暂停层共用绘制和命中区域。"""
    def __init__(self, front):
        self.front = front
        self.shade = None

    def controls(self, completed, replaying):
        """仅返回当前模式的按钮，供绘制及鼠标命中共用。"""
        if replaying:
            return ((PAUSE_CONTROL, "back"),)
        if completed:
            return tuple(zip(RESULT_BUTTONS, ("restart", "replay", "back")))
        return ((PAUSE_CONTROL, "pause"),)

    def hit(self, position, mode, completed):
        """把布局坐标映射成按钮命令和暂停菜单焦点。"""
        if position is None:
            return None
        if mode == "help":
            return ("back", 0) if HELP_BACK.collidepoint(position) else None
        if mode == "paused":
            controls = zip(PAUSE_BUTTONS, PAUSE_ACTIONS)
        else:
            controls = self.controls(completed, mode == "replay")
        for index, (region, action) in enumerate(controls):
            if region.collidepoint(position):
                return action, index
        return None

    def label_fit(self, text, x, y, width, size, color=INK):
        """让较长的关卡名称和翻译适配控件宽度。"""
        renderer = self.front.renderer
        while size > 12 and renderer.font_at(size).size(text)[0] > renderer.canvas.pixels(width):
            size -= 1
        self.front.label(text, (x, y), size, color)

    def wrap(self, text, x, y, width, size, color=MUTED):
        """以实际字号测量反馈文字，长句在卡片内换行。"""
        renderer = self.front.renderer
        font = renderer.font_at(size)
        line, limit = "", renderer.canvas.pixels(width)
        for char in text:
            if line and font.size(line + char)[0] > limit:
                cut = line.rfind(" ") if renderer.language == "en" else -1
                self.front.label(line[:cut] if cut > 0 else line, (x, y), size, color)
                line = line[cut + 1:] if cut > 0 else ""
                y += font.get_linesize() / renderer.canvas.scale
            if line or not char.isspace():
                line += char
        if line:
            self.front.label(line, (x, y), size, color)
        return y + font.get_linesize() / renderer.canvas.scale

    def draw(self, level, state, prefs, *, mode, blocked, message, focus):
        """绘制关卡、进度和必要反馈，再绘制暂停页面。"""
        front = self.front
        renderer = front.renderer
        canvas = renderer.canvas
        tr = renderer.tr
        front.draw_background(f"{level.id}.jpg")
        canvas.rect((17, 32, 33), (28, 22, 368, 46), border_radius=9)
        canvas.rect((61, 86, 76), (28, 22, 368, 46), 1, border_radius=9)
        self.label_fit(tr(level.id), 42, 28, 339, 25)
        draw_board(front, BOARD, level, state)
        canvas.rect((17, 32, 33), STAT_BAR, border_radius=9)
        canvas.rect((61, 86, 76), STAT_BAR, 1, border_radius=9)
        canvas.line((58, 83, 74), (105, 584), (105, 616))
        front.text("steps", (40, 578), 14, MUTED)
        front.label(str(state.steps), (40, 596), 18, GOLD)
        front.text("goal_progress", (117, 578), 14, MUTED)
        placed = len(level.goals & state.boxes)
        total = len(level.goals)
        front.label(f"{placed} / {total}", (117, 596), 18, TEAL)
        canvas.rect((9, 20, 21), (182, 606, 65, 5), border_radius=2)
        if placed:
            canvas.rect(TEAL, (182, 606, round(65 * placed / total), 5), border_radius=2)
        completed = is_completed(level, state)
        replaying = mode == "replay"
        for rect, action in self.controls(completed, replaying):
            icon = {"pause": "pause", "restart": "resume", "replay": "resume", "back": "back"}[action]
            front.button(rect, tr(action), icon, action == "pause")
        status, color = None, MUTED
        if completed:
            status = "replay_finished" if replaying else "win"
            if not replaying and message:
                status = "save_failed" if message[1] == TEXT["save_failed"][2] else "saved"
            color = TEAL
        elif blocked:
            status, color = ("step_limit" if state.steps >= MAX_STEPS else "blocked"), GOLD
        elif message:
            status = next((key for key in ("restarted", "undone", "no_undo")
                           if TEXT[key][2] == message[1]), None)
        elif replaying:
            status, color = "playing_replay", TEAL
        if status:
            canvas.rect((17, 32, 33), (269, 576, 189, 48), border_radius=9)
            self.wrap(tr(status), 279, 578, 169, 12, color)
        if mode in {"paused", "help"}:
            self.draw_overlay(mode, focus, prefs)

    def draw_overlay(self, mode, focus, prefs):
        """暂停时遮暗棋盘，说明页集中呈现操作和机关规则。"""
        front = self.front
        renderer = front.renderer
        canvas = renderer.canvas
        size = canvas.surface.get_size()
        if self.shade is None or self.shade.get_size() != size:
            self.shade = pygame.Surface(size, pygame.SRCALPHA)
            self.shade.fill((7, 15, 16, 183))
        canvas.surface.blit(self.shade, (0, 0))
        panel = pygame.Rect(175, 82, 610, 484) if mode == "help" else pygame.Rect(280, 166, 400, 298)
        canvas.rect((24, 42, 39), panel, border_radius=16)
        canvas.rect((118, 111, 68), panel, 1, border_radius=16)
        if mode == "paused":
            front.text("pause_title", (325, 191), 30, GOLD)
            for index, (rect, action) in enumerate(zip(PAUSE_BUTTONS, PAUSE_ACTIONS)):
                icon = {"resume": "choose", "help": "keys", "home": "back"}[action]
                front.button(rect, renderer.tr("back_home" if action == "home" else action),
                             icon, index == focus)
            return
        front.text("help", (202, 104), 29, GOLD)
        y = 158
        for key in ("help_player", "help_crate", "help_goal", "help_plate", "help_door"):
            canvas.circle(TEAL, (210, y + 10), 3)
            y = self.wrap(renderer.tr(key), 224, y, 530, 16, INK) + 8
        canvas.line((58, 83, 74), (202, 376), (758, 376))
        y = 390
        directions = " / ".join(key_label(prefs.keys(k)) for k in ("up", "down", "left", "right"))
        for text in (f"{renderer.tr('move')}: {directions}",
                     f"{renderer.tr('undo')}: {key_label(prefs.keys('undo'))}    "
                     f"{renderer.tr('restart')}: {key_label(prefs.keys('restart'))}    "
                     f"{renderer.tr('pause')}: {key_label(prefs.keys('pause'))}"):
            y = self.wrap(text, 202, y, 550, 15) + 6
        front.button(HELP_BACK, renderer.tr("back_to_pause"), "back", True)
