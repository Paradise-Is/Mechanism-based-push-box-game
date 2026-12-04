"""只读绘制关卡与状态；优先使用本机中文字体，缺失时显示英文。"""
from os import environ
from pathlib import Path

import pygame

from game.levels import LEVEL_TITLES
from game.models import GameState, Level
from game.rules import is_completed


class Renderer:
    """使用几何图形区分对象，避免首个关卡依赖外部图片资源。"""

    def __init__(self, screen: pygame.Surface) -> None:
        """字体只初始化一次，系统字体仅在运行时使用。"""
        self.screen = screen
        try:
            font_path = pygame.font.match_font("microsoftyahei,simhei,notosanscjk,wenquanyizenhei")
        except TypeError:
            """Pygame 2.6.1 可能把 Windows 字体注册表中的非字符串值当作路径。"""
            font_dir = Path(environ.get("WINDIR", r"C:\Windows")) / "Fonts"
            font_path = next(
                (str(path) for path in (font_dir / "msyh.ttc", font_dir / "simhei.ttf")
                 if path.is_file()),
                None,
            )
        self.chinese = font_path is not None
        self.font_path = font_path
        self.fonts = {}
        self.font = pygame.font.Font(font_path, 21)
        self.heading = pygame.font.Font(font_path, 30)

    def font_at(self, size, language=None):
        """复用首页不同字号使用的字体。"""
        if size not in self.fonts:
            self.fonts[size] = pygame.font.Font(self.font_path, size)
        return self.fonts[size]

    def text(self, cn: str, en: str, y: int, *, title: bool = False,
             color: tuple = (225, 233, 245)) -> None:
        """按窗口宽度换行，确保加载错误和操作说明完整可见。"""
        font = self.heading if title else self.font
        line = ""
        for character in cn if self.chinese else en:
            if font.size(line + character)[0] > self.screen.get_width() - 64:
                self.screen.blit(font.render(line, True, color), (32, y))
                y += font.get_linesize()
                line = ""
            line += character
        self.screen.blit(font.render(line, True, color), (32, y))

    def menu(self, selected_level: int) -> None:
        """列出所有预设关卡并标出回放或进入时使用的选择。"""
        self.screen.fill((22, 29, 43))
        self.text("机关联动推箱子", "Mechanism Push Box", 70, title=True)
        for number, (chinese, english) in enumerate(LEVEL_TITLES.values(), 1):
            selected = number == selected_level
            prefix = "> " if selected else "   "
            color = (116, 218, 156) if selected else (225, 233, 245)
            self.text(prefix + chinese, prefix + english, 150 + (number - 1) * 54,
                      title=True, color=color)
        self.text("上下键：选择    Enter：进入    1–5：直接进入    P：当前关回放    Esc：首页",
                  "Up/Down: Select    Enter: Play    1-5: Quick play    P: Replay    Esc: Title", 470)
        self.text("箱子压板时开门，离板即关门。将全部箱子推到目标即可通关。",
                  "A box holds a gate open from its plate. Fill every goal to win.", 518)

    def error(self, message: str, replay_error: bool = False) -> None:
        """加载失败时保留重试与返回操作。"""
        self.screen.fill((22, 29, 43))
        self.text("回放加载失败" if replay_error else "关卡加载失败",
                  "Replay loading failed" if replay_error else "Level loading failed", 80, title=True)
        self.text(message, "Replay missing, damaged, incompatible or inaccessible. Try playing the level."
                  if replay_error else "Check the selected level file and its format.", 155)
        self.text("P：重试回放    Enter：进入关卡    Esc：返回" if replay_error else "Enter：重试    Esc：返回",
                  "P: Retry replay    Enter: Play    Esc: Back" if replay_error else "Enter: Retry    Esc: Back", 450)

    def game(self, level: Level, state: GameState, blocked: bool = False,
             message: tuple[str, str] | None = None, *, replaying: bool = False) -> None:
        """地形先绘制，动态对象后绘制；绘制过程保持状态只读。"""
        screen = self.screen
        screen.fill((22, 29, 43))
        chinese, english = LEVEL_TITLES[level.id]
        self.text(f"{chinese}    步数：{state.steps}", f"{english}    Steps: {state.steps}",
                  18, title=True)
        self.text("回放中    Esc：返回选关" if replaying else "方向键 / WASD：移动    Z：撤销    R：重开    Tab：暂停    Esc：选关",
                  "Replay    Esc: Menu" if replaying else "Arrows / WASD: Move    Z: Undo    R: Restart    Tab: Pause    Esc: Menu", 64)
        size = min(56, (screen.get_width() - 64) // level.width,
                   (screen.get_height() - 240) // level.height)
        left = (screen.get_width() - level.width * size) // 2

        def cell(position: tuple[int, int]) -> pygame.Rect:
            """网格坐标到像素区域的唯一转换。"""
            return pygame.Rect(left + position[0] * size, 108 + position[1] * size, size, size)

        for y in range(level.height):
            for x in range(level.width):
                rect = cell((x, y)).inflate(-2, -2)
                pygame.draw.rect(screen, (67, 80, 103) if (x, y) in level.walls else (35, 45, 62), rect, border_radius=4)
        for goal in level.goals:
            pygame.draw.circle(screen, (116, 218, 156), cell(goal).center, size // 5, 3)
        plate_numbers = {plate.id: index for index, plate in enumerate(level.plates, 1)}
        door_numbers = {link.door_id: plate_numbers[link.plate_id] for link in level.links}
        for plate in level.plates:
            rect = cell(plate.position).inflate(-12, -12)
            pygame.draw.rect(screen, (177, 131, 241), rect, 3, border_radius=5)
        for door in level.doors:
            rect = cell(door.position).inflate(-5, -5)
            opened = door.id in state.open_doors
            pygame.draw.rect(screen, (90, 207, 180) if opened else (177, 131, 241), rect,
                             3 if opened else 0, border_radius=4)
            number = str(door_numbers[door.id])
            screen.blit(self.font.render(number, True, (240, 240, 255)), rect.topleft)
        for box in state.boxes:
            rect = cell(box).inflate(-12, -12)
            pygame.draw.rect(screen, (94, 194, 127) if box in level.goals else (229, 172, 80), rect, border_radius=4)
            pygame.draw.line(screen, (79, 61, 33), rect.topleft, rect.bottomright, 2)
            pygame.draw.line(screen, (79, 61, 33), rect.topright, rect.bottomleft, 2)
        pygame.draw.circle(screen, (103, 177, 255), cell(state.player).center, size // 3)
        for plate in level.plates:
            number = str(plate_numbers[plate.id])
            label = self.font.render(number, True, (240, 230, 255), (79, 54, 111))
            screen.blit(label, cell(plate.position).move(4, 4).topleft)
        self.text("蓝圆：角色  金箱：箱子  绿圈：目标  紫框：压力板  同号板门关联",
                  "Blue: Player  Gold: Box  Green ring: Goal  Purple: Plate / gate (matching numbers)", 520)
        if is_completed(level, state):
            self.text("回放结束，已停留在通关局面。" if replaying else (message or ("通关成功！", "Level complete!"))[0],
                      "Replay finished. Final position shown." if replaying else (message or ("通关成功！", "Level complete!"))[1],
                      568, color=(116, 218, 156))
            self.text("Esc：返回选关" if replaying else "R：重玩    P：观看已保存回放    Esc：返回选关",
                      "Esc: Menu" if replaying else "R: Play again    P: Watch saved replay    Esc: Menu", 604)
        elif blocked:
            self.text("前方受阻，请换个方向，或按 R 重开。", "Move blocked. Try another direction, or press R to restart.", 568)
        elif message is not None:
            self.text(*message, 568)
        else:
            self.text("箱子压板开门，离板关门；箱子到达全部目标即可通关。",
                      "Hold plates with boxes to open gates. Fill every goal to win.", 568)
