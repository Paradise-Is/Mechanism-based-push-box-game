"""绘制机关工坊首页与设置，使用原创透明图标与等距工坊场景。"""
import pygame

from game.settings import ASSETS_DIR

HOME_ACTIONS = ("choose", "resume", "settings", "quit")
INK = (240, 233, 213)
MUTED = (151, 172, 163)
GOLD = (246, 193, 105)
TEAL = (119, 220, 189)


class FrontScreen:
    """首页呈现与按钮区域共用一套布局，游戏进度由 Session 管理。"""
    def __init__(self, renderer):
        """缓存背景和字体，以便焦点变化时只重绘菜单。"""
        self.renderer = renderer
        self.background_name = None
        self.background_source = None
        self.background = None
        self.icons = {}
        self.tinted_icons = {}

    @staticmethod
    def rows():
        """绘制与鼠标命中使用同一按钮区域。"""
        return tuple(pygame.Rect(52, 266 + index * 64, 349, 52) for index in range(4))

    def hit(self, position, can_resume):
        """禁用的继续按钮不会接收鼠标指令。"""
        for index, (rect, action) in enumerate(zip(self.rows(), HOME_ACTIONS)):
            if rect.collidepoint(position) and (action != "resume" or can_resume):
                return index, action
        return None

    def label(self, label, position, size=22, color=INK, language=None):
        """绘制标签。"""
        font = self.renderer.font_at(size, language)
        self.renderer.canvas.blit(font.render(label, True, color), position)

    def text(self, key, position, size=22, color=INK):
        """绘制已翻译的菜单文本。"""
        self.label(self.renderer.tr(key), position, size, color)

    def draw_background(self, name="home.png"):
        """只在场景或实际视口尺寸改变时重新缩放背景。"""
        surface = self.renderer.canvas.surface
        size = surface.get_size()
        if self.background_name != name:
            self.background_source = pygame.image.load(ASSETS_DIR / "images" / name)
            self.background_name = name
            self.background = None
        if self.background is None or self.background.get_size() != size:
            self.background = pygame.transform.smoothscale(self.background_source, size)
            self.tinted_icons.clear()
        surface.blit(self.background, (0, 0))

    def draw(self, focus, can_resume):
        """首页仅显示游戏名称和四个入口。"""
        self.draw_background()
        self.renderer.canvas.rect(GOLD, (52, 102, 35, 3), border_radius=1)
        self.renderer.canvas.circle(GOLD, (96, 103), 2)
        top, bottom = {
            "zh-CN": ("机关联动", "推箱子"),
            "zh-TW": ("機關聯動", "推箱子"),
            "en": ("MECHANISM", "PUSH BOX"),
            "ja": ("からくり", "倉庫番"),
        }[self.renderer.language]
        self.label(top, (50, 119), 54)
        self.label(bottom, (50, 178), 54, GOLD)
        for index, (rect, action) in enumerate(zip(self.rows(), HOME_ACTIONS)):
            disabled = action == "resume" and not can_resume
            self.button(rect, self.renderer.tr(action), action, focus == index and not disabled,
                        disabled)

    def button(self, rect, labels, action, active, disabled=False):
        """用图标底座、面板层次和高亮描边呈现操作状态。"""
        x, y, width, height = rect
        color = (137, 153, 147) if disabled else INK
        edge = GOLD if active else (53, 78, 72)
        fill = (61, 54, 37) if active else (18, 30, 31) if disabled else (26, 46, 44)
        self.renderer.canvas.rect((11, 21, 22), rect.move(0, 3), border_radius=9)
        self.renderer.canvas.rect(fill, rect, border_radius=9)
        self.renderer.canvas.rect(edge, rect, 1, border_radius=9)
        well = pygame.Rect(x+9, y+(height-34)//2, 34, 34)
        well_color = GOLD if active else (26, 39, 39) if disabled else (39, 65, 58)
        self.renderer.canvas.rect(well_color, well, border_radius=7)
        icon_color = (40, 35, 24) if active else (120, 139, 132) if disabled else TEAL
        self.icon(action, well.center, icon_color)
        available_width = width - (88 if active or disabled else 66)
        size = 24 if width > 200 else 21
        while self.renderer.font_at(size).size(labels)[0] > self.renderer.canvas.pixels(available_width) and size > 14:
            size -= 1
        font = self.renderer.font_at(size)
        self.label(labels, (x+53, y+(height-font.get_height()/self.renderer.canvas.scale)/2), size, color)
        if active or disabled:
            self.icon("chevron" if active else "lock", (rect.right-18, rect.centery),
                      GOLD if active else color, size=16)

    def icon(self, action, center, color, size=21):
        """从项目资源加载图标，缓存各尺寸与按钮状态的着色结果。"""
        canvas = self.renderer.canvas
        size = canvas.pixels(size)
        key = (action, color, size)
        if key not in self.tinted_icons:
            if action not in self.icons:
                self.icons[action] = pygame.image.load(ASSETS_DIR / "icons" / f"{action}.png")
            glyph = pygame.transform.smoothscale(self.icons[action], (size, size))
            glyph.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.tinted_icons[key] = glyph
        glyph = self.tinted_icons[key]
        canvas.surface.blit(glyph, glyph.get_rect(center=canvas.point(center)))
