"""绘制机关工坊首页与设置，使用原创透明图标与等距工坊场景。"""
from math import cos, pi, sin

import pygame

from game.canvas import Canvas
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

    def draw_background(self):
        """视口尺寸变化时按新的像素密度重绘并缓存工坊场景。"""
        surface = self.renderer.canvas.surface
        if self.background is None or self.background.get_size() != surface.get_size():
            self.background = self.build_background()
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

    def build_background(self):
        """绘制原创等距机关台，展示木箱、压力板和联动门。"""
        surface = pygame.Surface(self.renderer.canvas.surface.get_size())
        draw = Canvas(surface)
        surface.fill((15, 27, 28))
        for radius in range(380, 0, -3):
            strength = (380-radius)/380
            color = (15+int(22*strength), 27+int(29*strength), 28+int(22*strength))
            draw.ellipse(color, (713-radius, 303-radius*0.66, 2*radius, radius*1.32))
        for x in range(445, 951, 19):
            for y in range(64, 550, 19):
                shade = (x*7+y*11) % 13
                if shade < 7:
                    draw.circle((49, 67, 61), (x, y), 1)
        for x, y, radius in ((805, 147, 66), (517, 329, 61), (851, 426, 83)):
            for r in (radius, radius-9):
                draw.circle((47, 70, 64), (x, y), r, 1)
            for tooth in range(16):
                angle = tooth*pi/8
                draw.line((50, 76, 67),
                          (x+cos(angle)*radius, y+sin(angle)*radius),
                          (x+cos(angle)*(radius+8), y+sin(angle)*(radius+8)), 2)

        def project(x, y, z=0):
            """将网格坐标投影到右侧工作台。"""
            return (round(690+(x-y)*43), round(222+(x+y)*22-z))

        def polygon(points, color, outline=(22, 35, 33)):
            """为等距平面填色并勾边。"""
            vertices = [project(*point) for point in points]
            draw.polygon(color, vertices)
            draw.polygon(outline, vertices, 2)

        def tile(x, y, z, color):
            """绘制一个投影后的地板方格。"""
            polygon([(x,y,z), (x+1,y,z), (x+1,y+1,z), (x,y+1,z)], color)

        def cube(x, y, span, height, colors):
            """绘制立体箱体，三个可见面用不同亮度。"""
            a, b = x+span, y+span
            polygon([(x,b,0), (a,b,0), (a,b,height), (x,b,height)], colors[1])
            polygon([(a,y,0), (a,b,0), (a,b,height), (a,y,height)], colors[2])
            polygon([(x,y,height), (a,y,height), (a,b,height), (x,b,height)], colors[0])

        draw.ellipse((13, 24, 25), (465, 386, 443, 90))
        polygon([(0,5,0), (5,5,0), (5,5,-22), (0,5,-22)], (55, 79, 73))
        polygon([(5,0,0), (5,5,0), (5,5,-22), (5,0,-22)], (39, 56, 55))
        for y in range(5):
            for x in range(5):
                tile(x, y, 0, (90, 112, 97) if (x+y) % 2 else (103, 124, 105))
        cable = [project(1.5, 3.5, 2), project(3.4, 3.5, 2),
                 project(3.4, 1.5, 2), project(4.4, 1.5, 2)]
        draw.lines((28, 65, 54), False, cable, 9)
        draw.lines(TEAL, False, cable, 3)
        for x, y in ((1, 3), (4, 1)):
            tile(x, y, 4, (47, 111, 93))
            draw.circle(TEAL, project(x+0.76, y+0.78, 5), 4)
        for y in (1.03, 1.82):
            cube(4.12, y, 0.15, 84, ((133, 169, 153), (64, 96, 88), (87, 119, 104)))
        polygon([(4.1,1.03,84), (4.28,1.03,84), (4.28,1.98,84), (4.1,1.98,84)], GOLD)
        draw.circle(TEAL, project(4.28, 1.51, 79), 5)
        draw.ellipse((211, 199, 142), (*project(3.37, 3.41, 1), 24, 11), 2)
        for x, y, height in ((2.08, 1.08, 32), (1.1, 3.1, 39)):
            size = 0.77
            cube(x, y, size, height, ((231, 171, 91), (155, 99, 48), (191, 126, 59)))
            for inset in (0.17, 0.38, 0.6):
                draw.line((181, 123, 57),
                          project(x+inset, y+0.035, height),
                          project(x+inset, y+size-0.035, height), 2)
            draw.line((109, 69, 39), project(x+0.07, y+size, 5),
                      project(x+size-0.07, y+size, height-5), 3)
        for x, y in ((532, 195), (833, 200), (568, 453), (870, 366), (735, 169)):
            draw.line((137, 145, 100), (x-3, y), (x+3, y), 1)
            draw.line((137, 145, 100), (x, y-3), (x, y+3), 1)
        return surface
