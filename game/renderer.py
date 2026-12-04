"""只读绘制选关、错误、棋盘和回放，统一使用项目随附字体。"""
import pygame

from game.canvas import Canvas
from game.levels import LEVEL_TITLES
from game.localization import TEXT, translate
from game.models import GameState, Level
from game.preferences import Preferences
from game.rules import is_completed
from game.settings import ASSETS_DIR, MAX_STEPS, WINDOW_SIZE
from game.settings_panel import key_label


class Renderer:
    """使用几何图形呈现棋盘，翻译和字体随语言偏好切换。"""
    def __init__(self, screen: pygame.Surface) -> None:
        """同一语言和字号复用已加载的字体。"""
        self.canvas = Canvas(screen)
        self.language = "zh-CN"
        self.fonts = {}

    def resize(self, size):
        """目标画布使用视口的实际像素尺寸。"""
        if size != self.canvas.surface.get_size():
            self.canvas = Canvas(pygame.Surface(size))
            self.fonts.clear()

    def tr(self, key):
        """使用当前界面语言查词。"""
        return translate(self.language, key)

    def font_at(self, size, language=None):
        """加载相应语种的清晰字体，复用已创建的字号。"""
        family = {"zh-CN": "SC", "zh-TW": "TC", "en": "EN", "ja": "JP"}[
            language or self.language
        ]
        pixel_size = self.canvas.pixels(size)
        key = (family, pixel_size)
        if key not in self.fonts:
            path = ASSETS_DIR / "fonts" / f"Language-{family}.ttf"
            self.fonts[key] = pygame.font.Font(path, pixel_size)
        return self.fonts[key]

    def text(self, value, y, *, title=False, color=(225, 233, 245)):
        """在窗口范围内换行，保留原有信息层级。"""
        font = self.font_at(30 if title else 21)
        line = ""
        for character in value:
            if font.size(line + character)[0] > self.canvas.pixels(WINDOW_SIZE[0] - 64):
                self.canvas.blit(font.render(line, True, color), (32, y))
                y += font.get_linesize() / self.canvas.scale
                line = ""
            line += character
        self.canvas.blit(font.render(line, True, color), (32, y))

    def menu(self, selected_level: int, prefs: Preferences) -> None:
        """列出五关，并根据当前绑定提示回放按键。"""
        self.canvas.surface.fill((22, 29, 43))
        self.text(self.tr("title"), 70, title=True)
        for number, level_id in enumerate(LEVEL_TITLES, 1):
            selected = number == selected_level
            color = (116, 218, 156) if selected else (225, 233, 245)
            self.text(("> " if selected else "   ") + self.tr(level_id),
                      150 + (number - 1) * 54, title=True, color=color)
        self.text(self.tr("select_help").format(key=key_label(prefs.keys("replay"))), 470)
        self.text(self.tr("goal"), 518)

    def error(self, message: str, replay_error: bool = False) -> None:
        """用当前语言提示加载失败，保留简中原始错误详情。"""
        self.canvas.surface.fill((22, 29, 43))
        self.text(self.tr("replay_error" if replay_error else "level_error"), 80, title=True)
        detail = self.tr("replay_details" if replay_error else "level_details")
        self.text(message if self.language == "zh-CN" and message else detail, 155)
        self.text(self.tr("error_help"), 450)

    def game(self, level: Level, state: GameState, blocked=False,
             message=None, *, replaying=False, prefs=None) -> None:
        """按地形、箱子、角色顺序绘制棋盘，不修改游戏状态。"""
        screen = self.canvas
        screen.surface.fill((22, 29, 43))
        self.text(f"{self.tr(level.id)}    {self.tr('steps')}：{state.steps}", 18, title=True)
        if replaying:
            self.text(self.tr("playing_replay"), 64)
        size = min(56, (WINDOW_SIZE[0] - 64) // level.width,
                   (WINDOW_SIZE[1] - 240) // level.height)
        left = (WINDOW_SIZE[0] - level.width * size) // 2

        def cell(position: tuple[int, int]) -> pygame.Rect:
            """网格坐标到像素区域的唯一转换。"""
            return pygame.Rect(left + position[0] * size, 108 + position[1] * size, size, size)

        for y in range(level.height):
            for x in range(level.width):
                rect = cell((x, y)).inflate(-2, -2)
                screen.rect((67, 80, 103) if (x, y) in level.walls else (35, 45, 62), rect, border_radius=4)
        for goal in level.goals:
            screen.circle((116, 218, 156), cell(goal).center, size // 5, 3)
        plate_numbers = {plate.id: index for index, plate in enumerate(level.plates, 1)}
        door_numbers = {link.door_id: plate_numbers[link.plate_id] for link in level.links}
        for plate in level.plates:
            rect = cell(plate.position).inflate(-12, -12)
            screen.rect((177, 131, 241), rect, 3, border_radius=5)
        for door in level.doors:
            rect = cell(door.position).inflate(-5, -5)
            opened = door.id in state.open_doors
            screen.rect((90, 207, 180) if opened else (177, 131, 241), rect,
                             3 if opened else 0, border_radius=4)
            number = str(door_numbers[door.id])
            screen.blit(self.font_at(17).render(number, True, (240, 240, 255)), rect.topleft)
        for box in state.boxes:
            rect = cell(box).inflate(-12, -12)
            screen.rect((94, 194, 127) if box in level.goals else (229, 172, 80), rect, border_radius=4)
            screen.line((79, 61, 33), rect.topleft, rect.bottomright, 2)
            screen.line((79, 61, 33), rect.topright, rect.bottomleft, 2)
        screen.circle((103, 177, 255), cell(state.player).center, size // 3)
        for plate in level.plates:
            number = str(plate_numbers[plate.id])
            label = self.font_at(17).render(number, True, (240, 230, 255), (79, 54, 111))
            screen.blit(label, cell(plate.position).move(4, 4).topleft)
        self.text(self.tr("legend"), 520)
        prefs = prefs or Preferences()
        completed = is_completed(level, state)
        if completed:
            status = "replay_finished" if replaying else "win"
            if not replaying and message:
                status = "save_failed" if message[1] == TEXT["save_failed"][2] else "saved"
            self.text(self.tr(status), 565, color=(116, 218, 156))
            actions = ("back",) if replaying else ("restart", "replay", "back")
            self.text("    ".join(
                f"{key_label(prefs.keys(action))}  {self.tr(action)}" for action in actions
            ), 602)
        elif blocked:
            self.text(self.tr("step_limit" if state.steps >= MAX_STEPS else "blocked"), 568)
        elif message is not None:
            key = next((key for key in ("restarted", "undone", "no_undo")
                        if TEXT[key][2] == message[1]), "goal")
            self.text(self.tr(key), 568)
        elif replaying:
            self.text(f"{key_label(prefs.keys('back'))}  {self.tr('back')}", 568)
        else:
            self.text(self.tr("goal"), 568)
