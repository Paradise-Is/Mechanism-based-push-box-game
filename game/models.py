"""各模块共用的不可变关卡、方向和游戏状态。

只约束基础类型并隔离可变输入；JSON 字段、重复坐标、地图布局与
板门引用的完整校验由 levels.py 负责。移动和门状态计算由 rules.py 负责。
"""
from dataclasses import dataclass
from enum import Enum

Position = tuple[int, int]


def _position(value: Position) -> Position:
    """将坐标复制为整数二元组，避免保留输入列表的引用。"""
    items = tuple(value)
    if len(items) != 2 or any(type(item) is not int for item in items):
        raise ValueError("坐标必须包含两个整数，不接受布尔值。")
    return items


def _positions(values: frozenset[Position]) -> frozenset[Position]:
    """冻结坐标集合；重复坐标须由关卡加载器在转换前检查。"""
    return frozenset(_position(value) for value in values)


def _identifier(value: str) -> None:
    """板、门和关卡标识使用非空字符串。"""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("标识必须为非空字符串。")


def _integer(value: int, minimum: int) -> None:
    """检查整数下限，拒绝将布尔值当作整数。"""
    if type(value) is not int or value < minimum:
        raise ValueError(f"必须为不小于 {minimum} 的整数。")


class Direction(str, Enum):
    """方向值与回放 JSON 一致；屏幕坐标向右、向下递增。"""
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"

    @property
    def delta(self) -> Position:
        """返回移动一格的 (dx, dy)，与 Pygame 按键无关。"""
        return {
            Direction.UP: (0, -1),
            Direction.DOWN: (0, 1),
            Direction.LEFT: (-1, 0),
            Direction.RIGHT: (1, 0),
        }[self]


@dataclass(frozen=True, slots=True, kw_only=True)
class Plate:
    """压力板的稳定标识及固定位置。"""
    id: str
    position: Position
    def __post_init__(self) -> None:
        """将外部坐标转换为不可变值。"""
        _identifier(self.id)
        object.__setattr__(self, "position", _position(self.position))


@dataclass(frozen=True, slots=True, kw_only=True)
class Door:
    """门的固定信息；是否打开存放在 GameState 中。"""
    id: str
    position: Position
    def __post_init__(self) -> None:
        """将外部坐标转换为不可变值。"""
        _identifier(self.id)
        object.__setattr__(self, "position", _position(self.position))


@dataclass(frozen=True, slots=True, kw_only=True)
class Link:
    """一块压力板与一扇门的对应关系，不保存动态状态。"""
    plate_id: str
    door_id: str

    def __post_init__(self) -> None:
        """引用是否存在及是否一对一由关卡加载器校验。"""
        _identifier(self.plate_id)
        _identifier(self.door_id)


@dataclass(frozen=True, slots=True, kw_only=True)
class Level:
    """静态关卡；player 和 boxes 是初始位置，不随游玩更新。

    字段与关卡 JSON 对齐，plates、doors、links 在加载时构造成对应记录。
    不保存初始门开闭；后续由 rules.py 根据初始箱子位置计算。
    """
    id: str
    version: int
    width: int
    height: int
    walls: frozenset[Position]
    goals: frozenset[Position]
    player: Position
    boxes: frozenset[Position]
    plates: tuple[Plate, ...] = ()
    doors: tuple[Door, ...] = ()
    links: tuple[Link, ...] = ()
    schema_version: int = 1

    def __post_init__(self) -> None:
        """冻结所有容器；不替代文件校验或推导任何游戏规则。"""
        _identifier(self.id)
        for value in (self.version, self.width, self.height):
            _integer(value, 1)
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("仅支持 schema_version 为整数 1。")
        object.__setattr__(self, "player", _position(self.player))
        for name in ("walls", "goals", "boxes"):
            object.__setattr__(self, name, _positions(getattr(self, name)))
        for name, record_type in (("plates", Plate), ("doors", Door), ("links", Link)):
            records = tuple(getattr(self, name))
            if any(not isinstance(record, record_type) for record in records):
                raise ValueError(f"{name} 必须由 {record_type.__name__} 记录组成。")
            object.__setattr__(self, name, records)


@dataclass(frozen=True, slots=True, kw_only=True)
class GameState:
    """某一步的完整动态状态，可直接作为撤销快照保存。

    open_doors 存放已打开的门标识，关卡中其余门为关闭状态；不是门坐标。
    使用 dataclasses.replace 生成下一状态，不修改已有实例。历史、方向序列、
    回放模式及文件信息不属于 GameState，由各自负责模块维护。
    """
    player: Position
    boxes: frozenset[Position]
    open_doors: frozenset[str] = frozenset()
    steps: int = 0

    def __post_init__(self) -> None:
        """复制冻结输入集合，使后续外部修改无法污染快照。"""
        _integer(self.steps, 0)
        object.__setattr__(self, "player", _position(self.player))
        object.__setattr__(self, "boxes", _positions(self.boxes))
        identifiers = frozenset(self.open_doors)
        for identifier in identifiers:
            _identifier(identifier)
        object.__setattr__(self, "open_doors", identifiers)
