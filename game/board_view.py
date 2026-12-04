"""工坊棋盘的绘制，独立于选关缩略图。"""
from game.home import GOLD, INK, TEAL

FLOOR = (38, 58, 54)
SHADOW = (17, 29, 28)
BRASS = (230, 174, 79)
STEEL = (92, 118, 108)
VIOLET = (170, 136, 206)
BLUE = (106, 186, 213)


class Tile:
    """在 40 单位的图元坐标中绘制，最终交给原生像素画布。"""
    def __init__(self, canvas, x, y, size):
        self.canvas, self.x, self.y = canvas, x, y
        self.scale = size / 40

    def point(self, point):
        x, y = point
        return self.x + x * self.scale, self.y + y * self.scale

    def rect(self, color, rect, width=0, radius=0):
        x, y, w, h = rect
        self.canvas.rect(color, (*self.point((x, y)), w * self.scale, h * self.scale),
                         width * self.scale, radius * self.scale)

    def poly(self, color, points, width=0):
        self.canvas.polygon(color, [self.point(p) for p in points], width * self.scale)

    def line(self, color, start, end, width=1):
        self.canvas.line(color, self.point(start), self.point(end), width * self.scale)

    def circle(self, color, x, y, r):
        self.canvas.circle(color, self.point((x, y)), r * self.scale)

    def ellipse(self, color, rect):
        x, y, w, h = rect
        self.canvas.ellipse(color, (*self.point((x, y)), w * self.scale, h * self.scale))


def wall(tile):
    """厚重的石墙有顶面、立面和砖缝。"""
    tile.rect(SHADOW, (1, 1, 38, 38), radius=3)
    tile.rect((66, 88, 82), (2, 3, 36, 32), radius=3)
    tile.rect((91, 114, 101), (3, 3, 34, 22), radius=3)
    tile.line((121, 141, 124), (5, 5), (35, 5), 2)
    tile.line((65, 85, 77), (4, 14), (36, 14))
    tile.line((65, 85, 77), (14, 5), (14, 14))
    tile.line((65, 85, 77), (25, 14), (25, 25))
    tile.line((42, 62, 58), (4, 27), (36, 27), 2)


def goal(tile):
    """嵌入地面的菱形目标与四角定位点。"""
    tile.poly((38, 88, 74), [(20, 7), (33, 20), (20, 33), (7, 20)])
    tile.poly(TEAL, [(20, 7), (33, 20), (20, 33), (7, 20)], width=2)
    tile.circle((110, 204, 172), 20, 20, 3)
    for x, y in ((8, 8), (32, 8), (8, 32), (32, 32)):
        tile.circle((96, 140, 116), x, y, 1.4)


def plate(tile, pressed):
    """压下的板面与底座齐平，未压下保留凸起和立面。"""
    tile.rect((22, 26, 36), (2, 6, 36, 32), radius=5)
    tile.rect((95, 73, 120), (3, 7, 34, 29), radius=4)
    top = 12 if pressed else 7
    tile.rect((65, 107, 96) if pressed else (122, 94, 154),
              (6, top, 28, 20), radius=3)
    tile.rect(TEAL if pressed else VIOLET, (6, top, 28, 20), width=1.5, radius=3)
    tile.line(TEAL if pressed else (196, 163, 225), (12, top + 4), (28, top + 4))
    for x in (10, 30):
        tile.circle(TEAL if pressed else VIOLET, x, 32, 1.6)
    if pressed:
        tile.line(TEAL, (8, 36), (32, 36), 1.5)


def door(tile, opened):
    """开启时只留两侧立柱和通道底板，关闭时加横闩。"""
    metal = TEAL if opened else VIOLET
    tile.rect(SHADOW, (2, 2, 36, 36), radius=4)
    tile.rect((41, 73, 62) if opened else (56, 50, 70), (7, 3, 26, 34), radius=2)
    for x in (5, 31):
        tile.rect(STEEL, (x, 3, 5, 34), radius=1)
        tile.line(metal, (x + 1, 4), (x + 1, 33))
        tile.circle(metal, x + 2, 34, 1.4)
    if opened:
        tile.poly(TEAL, [(15, 25), (20, 16), (25, 25)], width=1.4)
        tile.line((73, 136, 110), (13, 30), (27, 30))
    else:
        for x in (14, 19, 24):
            tile.line((135, 119, 151), (x, 4), (x, 35), 2)
        tile.rect((136, 88, 46), (8, 16, 24, 8), radius=2)
        tile.line(GOLD, (9, 17), (30, 17), 1.6)
        tile.rect(BRASS, (17, 16, 6, 10), radius=2)
        tile.circle(SHADOW, 20, 21, 1.2)


def crate(tile, placed):
    """通过三个明暗面、木纹和加固框呈现木箱体积。"""
    tile.ellipse(SHADOW, (5, 27, 31, 10))
    top = [(5, 11), (20, 5), (35, 11), (20, 17)]
    left = [(5, 11), (20, 17), (20, 35), (5, 28)]
    right = [(20, 17), (35, 11), (35, 28), (20, 35)]
    for color, face in (((233, 183, 105), top), ((153, 94, 53), left),
                        ((200, 133, 68), right)):
        tile.poly(color, face)
        tile.poly((86, 58, 39), face, 1.5)
    tile.line((184, 124, 68), (10, 9), (25, 15))
    tile.line((184, 124, 68), (15, 7), (29, 13))
    tile.line((225, 169, 96), (7, 13), (18, 18), 2)
    tile.line((111, 68, 46), (8, 27), (17, 20), 2)
    tile.line((237, 182, 101), (22, 32), (32, 16), 2)
    if placed:
        tile.poly(TEAL, [(20, 17), (35, 11), (35, 28), (20, 35)], width=2)
        tile.circle(TEAL, 29, 24, 2.3)


def player(tile):
    """工坊管理员佩戴铜色安全帽，青绿色围裙与木箱区分。"""
    tile.ellipse(SHADOW, (7, 31, 26, 7))
    tile.rect((27, 49, 51), (12, 29, 7, 7), radius=2)
    tile.rect((27, 49, 51), (21, 29, 7, 7), radius=2)
    tile.rect((39, 108, 103), (8, 21, 24, 11), radius=4)
    tile.rect(BLUE, (13, 22, 14, 10), radius=3)
    tile.rect((31, 68, 69), (16, 25, 8, 7), radius=2)
    tile.circle((244, 194, 147), 10, 26, 2.4)
    tile.circle((244, 194, 147), 30, 26, 2.4)
    tile.rect((236, 183, 139), (11, 11, 18, 12), radius=5)
    tile.circle((29, 45, 46), 16, 16, 1.2)
    tile.circle((29, 45, 46), 24, 16, 1.2)
    tile.line((149, 86, 64), (18, 20), (22, 20))
    tile.ellipse((190, 126, 59), (10, 4, 20, 10))
    tile.ellipse(GOLD, (12, 3, 15, 9))
    tile.rect(BRASS, (8, 10, 24, 4), radius=2)
    tile.line(INK, (16, 5), (19, 4))


def draw_board(front, frame, level, state):
    """按地形、机关、动态对象、联动编号的次序绘制。"""
    canvas = front.renderer.canvas
    size = max(1, min(72, (frame.w - 24) // level.width, (frame.h - 24) // level.height))
    left = frame.centerx - size * level.width // 2
    top = frame.centery - size * level.height // 2
    surround = (left - 12, top - 12, size * level.width + 24, size * level.height + 24)
    canvas.rect((9, 20, 21), surround, border_radius=12)
    canvas.rect((82, 109, 96), surround, 1, border_radius=12)

    def tile_for(position):
        """用地图坐标定位一个图元。"""
        x, y = position
        return Tile(canvas, left + x * size, top + y * size, size)

    for y in range(level.height):
        for x in range(level.width):
            pos = (x, y)
            tile = tile_for(pos)
            if pos in level.walls:
                wall(tile)
            else:
                tile.rect(FLOOR if (x + y) % 2 else (45, 66, 58), (0, 0, 39, 39),
                          radius=2)
                tile.line((54, 75, 66), (3, 2), (35, 2))
    for pos in level.goals:
        goal(tile_for(pos))
    numbers = {plate_.id: index for index, plate_ in enumerate(level.plates, 1)}
    door_numbers = {link.door_id: numbers[link.plate_id] for link in level.links}
    for part in level.plates:
        plate(tile_for(part.position), part.position in state.boxes)
    for part in level.doors:
        door(tile_for(part.position), part.id in state.open_doors)
    for pos in state.boxes:
        crate(tile_for(pos), pos in level.goals)
    player(tile_for(state.player))

    for pos, number in [(p.position, numbers[p.id]) for p in level.plates] + [
        (d.position, door_numbers[d.id]) for d in level.doors
    ]:
        badge = tile_for(pos)
        badge.rect((41, 32, 53), (1, 1, 12, 12), radius=3)
        front.label(str(number), badge.point((3, 0.4)), max(9, round(size * .22)), INK)
