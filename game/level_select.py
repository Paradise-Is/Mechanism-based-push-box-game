"""用工坊控制面板呈现预设关卡，复用首页的背景、按钮和字体。"""
import pygame

from game.challenge import CHALLENGE_LIMITS, clock_text
from game.home import GOLD, INK, MUTED, TEAL
from game.levels import LEVEL_TITLES, LevelError, load_level
from game.settings import LEVELS_DIR
from game.settings_panel import key_label

LEVEL_IDS = tuple(LEVEL_TITLES)
PANEL = pygame.Rect(42, 118, 876, 429)
PREVIEW = pygame.Rect(104, 177, 440, 259)
BACK = pygame.Rect(64, 474, 191, 49)
WATCH = pygame.Rect(597, 367, 230, 49)
PLAY = pygame.Rect(597, 309, 230, 49)
PREVIOUS = pygame.Rect(302, 474, 46, 49)
NEXT = pygame.Rect(611, 474, 46, 49)
TABS = tuple(pygame.Rect(363 + index * 49, 478, 38, 40) for index in range(len(LEVEL_IDS)))
MODE_TABS = ((pygame.Rect(597, 183, 111, 38), "normal"),
             (pygame.Rect(716, 183, 111, 38), "challenge"))


class LevelSelect:
    """卡片、关卡预览和按钮使用同一套布局与点击区域。"""
    def __init__(self, front):
        self.front = front
        self.previews = {}
        self.hovered = None

    def hit(self, position, can_replay):
        """返回关卡编号或对应按钮操作。"""
        if position is None:
            return None
        for index, rect in enumerate(TABS, 1):
            if rect.collidepoint(position):
                return index
        for rect, action in MODE_TABS:
            if rect.collidepoint(position):
                return action
        for rect, action in ((BACK, "back"), (WATCH, "replay"), (PLAY, "start"),
                             (PREVIOUS, "previous"), (NEXT, "next")):
            if rect.collidepoint(position) and (action != "replay" or can_replay):
                return action
        return None

    def center_text(self, text, center, size, color, max_width=None):
        """用实际像素的字宽居中，长标题按卡片宽度缩小。"""
        renderer = self.front.renderer
        canvas = renderer.canvas
        font = renderer.font_at(size)
        while max_width and font.size(text)[0] > canvas.pixels(max_width) and size > 11:
            size -= 1
            font = renderer.font_at(size)
        picture = font.render(text, True, color)
        canvas.surface.blit(picture, picture.get_rect(center=canvas.point(center)))

    def preview(self, level_id, frame):
        """用初始关卡数据绘制缩略图，文件加载错误由正式进入流程提示。"""
        if level_id not in self.previews:
            try:
                self.previews[level_id] = load_level(LEVELS_DIR / f"{level_id}.json")
            except LevelError:
                self.previews[level_id] = None
        level = self.previews[level_id]
        if level is None:
            self.front.icon("keys", frame.center, MUTED, size=27)
            return
        canvas = self.front.renderer.canvas
        cell = min((frame.w - 28) // level.width, (frame.h - 28) // level.height)
        if cell < 4:
            self.front.icon("keys", frame.center, MUTED, size=27)
            return
        left = frame.centerx - level.width * cell // 2
        top = frame.centery - level.height * cell // 2
        plates = {plate.position for plate in level.plates}
        doors = {door.position for door in level.doors}
        for y in range(level.height):
            for x in range(level.width):
                pos = (x, y)
                color = (42, 64, 58)
                if pos in level.walls:
                    color = (85, 109, 97)
                elif pos in doors:
                    color = (172, 136, 197)
                elif pos in plates:
                    color = (120, 89, 155)
                cx, cy = left + x * cell, top + y * cell
                canvas.rect(color, (cx, cy, cell - 1, cell - 1), border_radius=1)
                center = (cx + cell // 2, cy + cell // 2)
                if pos in level.goals:
                    canvas.circle(TEAL, center, max(1, cell // 4), 1)
                if pos in level.boxes:
                    canvas.rect(GOLD, (cx + 1, cy + 1, cell - 3, cell - 3), border_radius=1)
                if pos == level.player:
                    canvas.circle((147, 205, 244), center, max(1, cell // 4))

    def tab(self, rect, item, selected=False):
        """突出当前页，并为上一页和下一页提供轻量的箭头按钮。"""
        front = self.front
        canvas = front.renderer.canvas
        hovered = self.hovered == item
        fill = (74, 61, 40) if selected else (40, 64, 56) if hovered else (29, 48, 44)
        edge = GOLD if selected else TEAL if hovered else (60, 85, 75)
        canvas.rect((13, 24, 24), rect.move(0, 3), border_radius=8)
        canvas.rect(fill, rect, border_radius=8)
        canvas.rect(edge, rect, 1, border_radius=8)
        if isinstance(item, int):
            self.center_text(str(item), rect.center, 20, GOLD if selected else INK)
        elif item in {"normal", "challenge"}:
            self.center_text(front.renderer.tr(f"mode_{item}"), rect.center, 17,
                             GOLD if selected else INK, rect.width - 12)
        else:
            arrow = "←" if item == "previous" else "→"
            self.center_text(arrow, rect.center, 22, INK if hovered else TEAL)

    def draw(self, selected, prefs, can_replay, challenge=False):
        """每个标签页展示一关，导航与开玩入口位于固定位置。"""
        front = self.front
        canvas = front.renderer.canvas
        front.draw_background()
        canvas.rect((12, 23, 24), PANEL.move(0, 5), border_radius=17)
        canvas.rect((22, 38, 37), PANEL, border_radius=17)
        canvas.rect((65, 92, 80), PANEL, 1, border_radius=17)
        badge = pygame.Rect(307, 89, 346, 62)
        canvas.rect((13, 23, 24), badge.move(0, 4), border_radius=11)
        canvas.rect((38, 54, 46), badge, border_radius=11)
        canvas.rect(GOLD, badge, 1, border_radius=11)
        for x in (badge.left + 18, badge.right - 18):
            canvas.circle(GOLD, (x, badge.centery), 2)
        self.center_text(front.renderer.tr("level_select"), badge.center, 30, INK, 278)

        canvas.rect((15, 27, 28), PREVIEW, border_radius=11)
        canvas.rect((61, 85, 76), PREVIEW, 1, border_radius=11)
        level_id = LEVEL_IDS[selected - 1]
        self.preview(level_id, PREVIEW)
        canvas.line((59, 80, 73), (570, 188), (570, 426))
        for rect, action in MODE_TABS:
            self.tab(rect, action, selected=challenge == (action == "challenge"))
        title = front.renderer.tr(level_id).replace("：", ":", 1).split(":", 1)[-1].strip()
        self.center_text(title, (712, 249), 29, GOLD, 229)
        if challenge:
            limits = CHALLENGE_LIMITS[level_id]
            summary = front.renderer.tr("challenge_summary").format(
                time=clock_text(limits.seconds), steps=limits.steps)
            self.center_text(summary, (712, 284), 16, TEAL, 230)
        front.button(PLAY, front.renderer.tr("choose"), "choose", True)
        front.button(WATCH, front.renderer.tr("replay"), "resume",
                     can_replay and self.hovered == "replay", disabled=not can_replay)

        canvas.line((59, 80, 73), (64, 451), (894, 451))
        front.button(BACK, front.renderer.tr("back_home"), "back", self.hovered == "back")
        self.tab(PREVIOUS, "previous")
        for index, rect in enumerate(TABS, 1):
            self.tab(rect, index, selected=index == selected)
        self.tab(NEXT, "next")
        help_text = front.renderer.tr("select_help" if can_replay else "select_help_no_replay")
        if can_replay:
            help_text = help_text.format(key=key_label(prefs.keys("replay")))
        self.center_text(help_text, (480, 583), 16, MUTED, 876)
        self.center_text(front.renderer.tr("mode_shortcut"), (480, 608), 13, MUTED, 876)
