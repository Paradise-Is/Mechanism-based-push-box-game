"""Pygame 生命周期和主循环。当前仅提供环境验证窗口，尚未接入游戏。"""
import pygame

from game.settings import FPS, WINDOW_SIZE, WINDOW_TITLE


def run(*, smoke_test: bool = False) -> None:
    """启动骨架窗口；smoke_test 在绘制一帧后退出。"""
    pygame.display.init()
    pygame.font.init()
    try:
        screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(WINDOW_TITLE)
        font = pygame.font.Font(None, 32)
        clock = pygame.time.Clock()
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    running = False
            screen.fill((30, 36, 46))
            lines = (
                "Mechanism Push Box",
                "Environment ready. Gameplay is not implemented yet.",
                "Press ESC or close the window to exit.",
            )
            for index, line in enumerate(lines):
                screen.blit(font.render(line, True, (230, 235, 240)), (40, 50 + index * 48))
            pygame.display.flip()
            clock.tick(FPS)
            if smoke_test:
                running = False
    finally:
        pygame.quit()
