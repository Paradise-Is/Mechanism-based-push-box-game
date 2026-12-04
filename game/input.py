"""键盘到领域指令的映射，每次按下对应一格移动。"""
import pygame

from game.models import Direction


def command_for_key(key: int) -> Direction | str | int | None:
    """方向交由纯规则处理，界面负责进入、返回、撤销与重开。"""
    return {
        pygame.K_UP: Direction.UP, pygame.K_w: Direction.UP,
        pygame.K_DOWN: Direction.DOWN, pygame.K_s: Direction.DOWN,
        pygame.K_LEFT: Direction.LEFT, pygame.K_a: Direction.LEFT,
        pygame.K_RIGHT: Direction.RIGHT, pygame.K_d: Direction.RIGHT,
        pygame.K_ESCAPE: "back", pygame.K_RETURN: "start",
        pygame.K_TAB: "pause",
        pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3, pygame.K_4: 4, pygame.K_5: 5,
        pygame.K_KP_ENTER: "start", pygame.K_r: "restart",
        pygame.K_z: "undo",
        pygame.K_p: "replay",
    }.get(key)
