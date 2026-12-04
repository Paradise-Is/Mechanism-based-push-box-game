"""设置视图与输入，菜单保留固定导航键，游玩按键可重新绑定。"""
import pygame

from game.home import GOLD, MUTED, TEAL
from game.localization import LANGUAGES, LANGUAGE_NAMES
from game.preferences import DEFAULT_KEYS

CATEGORIES = ("sound", "video", "keys", "language")
PANEL = pygame.Rect(278, 105, 630, 445)
BACK_BUTTON = pygame.Rect(52, 493, 197, 48)


def key_label(keys):
    """使用常见键帽表示默认或自定义按键。"""
    labels = {
        pygame.K_UP: "↑", pygame.K_DOWN: "↓", pygame.K_LEFT: "←",
        pygame.K_RIGHT: "→", pygame.K_ESCAPE: "Esc", pygame.K_TAB: "Tab",
        pygame.K_SPACE: "Space",
    }
    return " / ".join(labels[key] if key in labels else pygame.key.name(key).upper()
                      for key in keys)


class SettingsPanel:
    """管理声音偏好、显示、按键和语言设置。"""
    def __init__(self, front):
        """复用首页的字体、调色和画布。"""
        self.front = front
        self.category = 0
        self.focus = 0
        self.capturing = None
        self.notice = ""

    @property
    def items(self):
        """按当前分类返回操作顺序。"""
        return (
            ("master", "effects"), ("display",),
            (*DEFAULT_KEYS, "defaults"), LANGUAGES,
        )[self.category]

    def choose_category(self, index):
        """切换分类时取消改键并将焦点回到首项。"""
        self.category, self.focus, self.capturing, self.notice = index, 0, None, ""

    def row(self, index):
        """绘制与鼠标位置共用选项区域。"""
        gap = 34 if CATEGORIES[self.category] == "keys" else 67
        return pygame.Rect(300, 164 + gap*index, 586, gap-4)

    def activate(self, prefs, index, amount=5):
        """执行当前选项对应的设置操作。"""
        self.focus, self.notice = index, ""
        item = self.items[index]
        category = CATEGORIES[self.category]
        if category == "sound":
            value = getattr(prefs, item)
            setattr(prefs, item, max(0, min(100, value + amount)))
        elif category == "video":
            prefs.fullscreen = not prefs.fullscreen
        elif category == "keys":
            if item == "defaults":
                prefs.custom_keys.clear()
            else:
                self.capturing = item
        else:
            prefs.language = item
        return None

    def handle_key(self, key, prefs):
        """捕获改键优先处理，避免将新按键当作菜单导航。"""
        if self.capturing is not None:
            if key == pygame.K_ESCAPE:
                self.capturing, self.notice = None, ""
            elif prefs.assign(self.capturing, key):
                self.capturing, self.notice = None, ""
            else:
                self.notice = "conflict"
            return None
        if key == pygame.K_ESCAPE:
            return "back"
        if key == pygame.K_TAB:
            self.choose_category((self.category + 1) % len(CATEGORIES))
        elif key in (pygame.K_UP, pygame.K_DOWN):
            self.focus = (self.focus + (1 if key == pygame.K_DOWN else -1)) % len(self.items)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            return self.activate(prefs, self.focus)
        elif CATEGORIES[self.category] in ("sound", "video") and key in (pygame.K_LEFT, pygame.K_RIGHT):
            return self.activate(prefs, self.focus, 5 if key == pygame.K_RIGHT else -5)
        return None

    def click(self, position, prefs):
        """响应分类、选项和返回按钮的点击。"""
        if BACK_BUTTON.collidepoint(position):
            self.capturing = None
            return "back"
        for index in range(len(CATEGORIES)):
            if pygame.Rect(52, 174 + index*65, 197, 50).collidepoint(position):
                self.choose_category(index)
                return None
        for index in range(len(self.items)):
            rect = self.row(index)
            if not rect.collidepoint(position):
                continue
            self.capturing = None
            if CATEGORIES[self.category] == "sound" and position[0] >= 590:
                self.focus, self.notice = index, ""
                value = round((position[0] - 612) / 242 * 20) * 5
                setattr(prefs, self.items[index], max(0, min(100, value)))
                return None
            return self.activate(prefs, index)
        return None

    def draw(self, prefs):
        """显示当前值、默认按键和仅在设置页出现的操作说明。"""
        front = self.front
        screen = front.screen
        front.draw_background()
        pygame.draw.rect(screen, (11, 21, 22), PANEL.move(0, 4), border_radius=13)
        pygame.draw.rect(screen, (23, 39, 38), PANEL, border_radius=13)
        pygame.draw.rect(screen, (65, 92, 80), PANEL, 1, border_radius=13)
        front.text("settings", (52, 91), 33, GOLD)
        pygame.draw.line(screen, (65, 92, 80), (53, 147), (249, 147))
        category = CATEGORIES[self.category]
        badge = pygame.Rect(300, 117, 33, 33)
        pygame.draw.rect(screen, (42, 67, 59), badge, border_radius=6)
        front.icon(category, badge.center, TEAL, size=20)
        front.text(category, (345, 115), 25)
        for index, item in enumerate(CATEGORIES):
            rect = pygame.Rect(52, 174+index*65, 197, 50)
            front.button(rect, front.renderer.tr(item), item, index == self.category)
        front.button(BACK_BUTTON, front.renderer.tr("back_home"), "back", False)
        for index, item in enumerate(self.items):
            rect = self.row(index)
            selected = index == self.focus
            pygame.draw.rect(screen, (48, 62, 52) if selected else (29, 47, 44),
                             rect, border_radius=7)
            if selected:
                pygame.draw.rect(screen, (151, 126, 76), rect, 1, border_radius=7)
                pygame.draw.rect(screen, GOLD, (rect.x, rect.centery-8, 3, 16), border_radius=2)
            if category == "language":
                front.label(LANGUAGE_NAMES[index], (rect.x+12, rect.y+13), 22, language=item)
                if item == prefs.language:
                    check = pygame.Rect(rect.right-41, rect.centery-13, 26, 26)
                    pygame.draw.rect(screen, (58, 90, 72), check, border_radius=6)
                    front.icon("check", check.center, TEAL, size=18)
                continue
            size = 16 if category == "keys" else 22
            front.text(item, (rect.x+12, rect.y+5 if category == "keys" else rect.y+13), size)
            if category == "sound":
                value = getattr(prefs, item)
                slider_end = 612 + round(242 * value / 100)
                pygame.draw.line(screen, (75, 99, 91), (612, rect.centery), (854, rect.centery), 4)
                pygame.draw.line(screen, GOLD, (612, rect.centery), (slider_end, rect.centery), 4)
                pygame.draw.circle(screen, GOLD, (slider_end, rect.centery), 6)
                front.label(f"{value}%", (552, rect.y+15), 18)
            elif category == "video":
                current = front.renderer.tr("fullscreen" if prefs.fullscreen else "windowed")
                front.label(f"<  {current}  >", (655, rect.y+13), 22, GOLD)
            elif item in DEFAULT_KEYS:
                current = "..." if self.capturing == item else key_label(prefs.keys(item))
                default = front.renderer.tr("default")
                front.label(f"{default}  {key_label(DEFAULT_KEYS[item])}", (536, rect.y+5), 16, MUTED)
                key_font = front.renderer.font_at(16)
                key_width = min(143, key_font.size(current)[0] + 20)
                keycap = pygame.Rect(rect.right-key_width-12, rect.y+3, key_width, rect.h-6)
                pygame.draw.rect(screen, (17, 31, 30), keycap, border_radius=5)
                pygame.draw.rect(screen, (68, 88, 73), keycap, 1, border_radius=5)
                while key_font.size(current)[0] > keycap.w-12:
                    current = current[:-1]
                front.label(current, (keycap.centerx-key_font.size(current)[0]/2,
                                      rect.y+5), 16, GOLD)
        notice = self.notice
        if not notice:
            if self.capturing is not None:
                notice = "capture"
            elif category == "sound":
                notice = "audio_pending"
            elif category == "keys":
                notice = "control_help"
        if notice:
            front.text(notice, (301, 516), 16, GOLD if self.notice else MUTED)
        front.text("settings_help", (53, 584), 16, MUTED)
