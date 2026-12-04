"""在实际像素画布上以基准坐标绘制界面。"""
import pygame

from game.settings import WINDOW_SIZE


class Canvas:
    """布局沿用基准尺寸，坐标与线宽在绘制前转换为像素。"""
    def __init__(self, surface):
        self.surface = surface
        self.scale_x = surface.get_width() / WINDOW_SIZE[0]
        self.scale_y = surface.get_height() / WINDOW_SIZE[1]
        self.scale = min(self.scale_x, self.scale_y)

    def pixels(self, value):
        """把字号、线宽或长度转换为物理像素。"""
        return max(1, round(value * self.scale)) if value else 0

    def point(self, point):
        """把布局坐标转换为物理像素坐标。"""
        x, y = point
        return round(x * self.scale_x), round(y * self.scale_y)

    def bounds(self, rect):
        """分别转换两侧边界，确保相邻元素共用同一个像素边缘。"""
        x, y, w, h = rect
        left, top = self.point((x, y))
        right, bottom = self.point((x + w, y + h))
        return pygame.Rect(left, top, right - left, bottom - top)

    def rect(self, color, rect, width=0, border_radius=0):
        pygame.draw.rect(self.surface, color, self.bounds(rect), self.pixels(width),
                         border_radius=self.pixels(border_radius))

    def line(self, color, start, end, width=1):
        pygame.draw.line(self.surface, color, self.point(start), self.point(end),
                         self.pixels(width))

    def lines(self, color, closed, points, width=1):
        pygame.draw.lines(self.surface, color, closed, [self.point(p) for p in points],
                          self.pixels(width))

    def circle(self, color, center, radius, width=0):
        pygame.draw.circle(self.surface, color, self.point(center), self.pixels(radius),
                           self.pixels(width))

    def ellipse(self, color, rect, width=0):
        pygame.draw.ellipse(self.surface, color, self.bounds(rect), self.pixels(width))

    def polygon(self, color, points, width=0):
        pygame.draw.polygon(self.surface, color, [self.point(p) for p in points],
                            self.pixels(width))

    def blit(self, image, position):
        """直接贴入原生字号的文字或已缩放的单个图标。"""
        self.surface.blit(image, self.point(position))
