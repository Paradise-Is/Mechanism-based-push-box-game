"""提供共享字体与错误界面绘制。"""
import pygame

from game.canvas import Canvas
from game.localization import translate
from game.settings import ASSETS_DIR, WINDOW_SIZE


class Renderer:
    """为各界面提供画布和本地化字体。"""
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

    def error(self, message: str, replay_error: bool = False) -> None:
        """用当前语言提示加载失败，保留简中原始错误详情。"""
        self.canvas.surface.fill((22, 29, 43))
        self.text(self.tr("replay_error" if replay_error else "level_error"), 80, title=True)
        detail = self.tr("replay_details" if replay_error else "level_details")
        self.text(message if self.language == "zh-CN" and message else detail, 155)
        self.text(self.tr("error_help"), 450)
