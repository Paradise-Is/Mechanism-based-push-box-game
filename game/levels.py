"""加载关卡并在冻结集合前校验坐标、地形和一对一机关引用。"""
import json
from pathlib import Path

from game.models import Door, Level, Link, Plate
from game.settings import LEVELS_DIR

LEVEL_TITLES = {
    "level_01": ("第 1 关：借门而行", "Level 1: Across the gate"),
    "level_02": ("第 2 关：转角借位", "Level 2: Around the corner"),
    "level_03": ("第 3 关：双门接力", "Level 3: Two-gate relay"),
    "level_04": ("第 4 关：借门推箱", "Level 4: Push from the doorway"),
    "level_05": ("第 5 关：四室回环", "Level 5: Four-room circuit"),
}


class LevelError(ValueError):
    """可向玩家展示的关卡加载错误。"""


def parse_level(data: object, expected_id: str) -> Level:
    """校验正式 JSON 契约，避免集合转换掩盖重复坐标。"""
    fields = {
        "schema_version", "id", "version", "width", "height", "walls", "goals",
        "player", "boxes", "plates", "doors", "links",
    }
    if not isinstance(data, dict) or set(data) != fields:
        raise LevelError("关卡字段缺失或包含未知字段。")
    if expected_id not in LEVEL_TITLES or data["id"] != expected_id:
        raise LevelError("关卡标识与文件名不匹配。")
    for name in ("schema_version", "version", "width", "height"):
        if type(data[name]) is not int or data[name] < 1:
            raise LevelError(f"{name} 必须为正整数。")
    if data["schema_version"] != 1:
        raise LevelError("关卡格式版本须为 1。")
    width, height = data["width"], data["height"]

    def position(value: object) -> tuple[int, int]:
        """坐标须为地图范围内的整数二元数组。"""
        if (
            not isinstance(value, list) or len(value) != 2
            or any(type(n) is not int for n in value)
            or not (0 <= value[0] < width and 0 <= value[1] < height)
        ):
            raise LevelError("坐标须为地图内的两个整数。")
        return tuple(value)

    def array(name: str) -> list:
        """各集合字段在 JSON 中统一使用数组。"""
        if not isinstance(data[name], list):
            raise LevelError(f"{name} 必须为数组。")
        return data[name]

    def positions(name: str) -> frozenset:
        """先检查重复，再冻结。"""
        values = [position(value) for value in array(name)]
        if len(values) != len(set(values)):
            raise LevelError(f"{name} 存在重复坐标。")
        return frozenset(values)

    def records(name: str, record_type: type) -> tuple:
        """检查板门记录的字段、标识及位置唯一性。"""
        result = []
        for item in array(name):
            if not isinstance(item, dict) or set(item) != {"id", "position"}:
                raise LevelError(f"{name} 的记录字段错误。")
            result.append(record_type(id=item["id"], position=position(item["position"])))
        if len({r.id for r in result}) != len(result) or len({r.position for r in result}) != len(result):
            raise LevelError(f"{name} 存在重复标识或位置。")
        return tuple(result)

    walls, goals, boxes = (positions(name) for name in ("walls", "goals", "boxes"))
    player = position(data["player"])
    plates, doors = records("plates", Plate), records("doors", Door)
    links = []
    for item in array("links"):
        if not isinstance(item, dict) or set(item) != {"plate_id", "door_id"}:
            raise LevelError("机关关联字段错误。")
        links.append(Link(**item))
    if (
        len(links) != len(plates) or len(links) != len(doors)
        or {r.plate_id for r in links} != {r.id for r in plates}
        or {r.door_id for r in links} != {r.id for r in doors}
    ):
        raise LevelError("压力板与门须通过有效引用一一对应。")
    plate_cells = {r.position for r in plates}
    door_cells = {r.position for r in doors}
    if goals & plate_cells or goals & door_cells or plate_cells & door_cells:
        raise LevelError("目标、压力板和门的地形重叠。")
    if walls & (goals | boxes | plate_cells | door_cells | {player}):
        raise LevelError("墙与其他对象重叠。")
    if player in boxes or player in door_cells or boxes & door_cells:
        raise LevelError("角色或箱子的初始位置冲突。")
    if not boxes or len(boxes) != len(goals) or boxes == goals:
        raise LevelError("箱子与目标数量须相等且大于零，初态须尚未通关。")
    boundary = {(x, y) for x in range(width) for y in (0, height - 1)}
    boundary |= {(x, y) for y in range(height) for x in (0, width - 1)}
    if not boundary <= walls:
        raise LevelError("地图边界须全部为墙。")
    return Level(**{
        **data, "walls": walls, "goals": goals, "boxes": boxes, "player": player,
        "plates": plates, "doors": doors, "links": tuple(links),
    })


def load_level(path: Path = LEVELS_DIR / "level_01.json") -> Level:
    """统一文件与结构异常，供界面显示并保留返回入口。"""
    path = Path(path)
    try:
        return parse_level(json.loads(path.read_text(encoding="utf-8")), path.stem)
    except (OSError, ValueError, TypeError, RecursionError) as error:
        raise LevelError(f"关卡加载失败：{error}") from error
