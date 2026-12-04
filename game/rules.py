"""纯游戏规则：初始化、移动推箱、板门联动及通关，不依赖 Pygame 或文件读写。"""
from dataclasses import replace
from functools import lru_cache

from game.models import Direction, GameState, Level, Position
from game.settings import MAX_STEPS


def _open_doors(level: Level, boxes: frozenset[Position]) -> frozenset[str]:
    """初始化与移动统一按箱子位置计算门状态。"""
    plate_positions = {plate.id: plate.position for plate in level.plates}
    return frozenset(
        link.door_id
        for link in level.links
        if plate_positions[link.plate_id] in boxes
    )


def create_initial_state(level: Level) -> GameState:
    """从已通过关卡加载器校验的 Level 创建零步数状态。

    只有初始箱子压住压力板才打开对应门，玩家位置不参与触发。
    每次返回新的状态实例；不读取上轮状态、历史或本地回放。
    """
    return GameState(
        player=level.player,
        boxes=level.boxes,
        open_doors=_open_doors(level, level.boxes),
        steps=0,
    )


def is_completed(level: Level, state: GameState) -> bool:
    """箱子非空且恰好占满全部目标时通关，不受玩家位置和步数影响。

    只返回判断结果；锁定操作、通关提示及回放保存由调用方负责。
    """
    return bool(state.boxes) and state.boxes == level.goals


def _inside(level: Level, position: Position) -> bool:
    """边界判断独立于围墙，避免异常布局导致越界。"""
    x, y = position
    return 0 <= x < level.width and 0 <= y < level.height


@lru_cache(maxsize=16)
def goal_reachable_cells(level: Level) -> frozenset[Position]:
    """从目标反推箱子可达格，忽略其他箱子及门的开闭状态。

    即使放宽这些限制仍无法到达目标的箱子，才判定为卡死。
    门格可供角色站立，但仍不能容纳箱子。
    """
    doors = {door.position for door in level.doors}
    reachable = set(level.goals)
    pending = list(level.goals)
    offsets = tuple(direction.delta for direction in Direction)
    while pending:
        x, y = pending.pop()
        for dx, dy in offsets:
            box = (x - dx, y - dy)
            pusher = (x - 2 * dx, y - 2 * dy)
            if (box in reachable or box in doors or box in level.walls
                    or pusher in level.walls
                    or not _inside(level, box) or not _inside(level, pusher)):
                continue
            reachable.add(box)
            pending.append(box)
    return frozenset(reachable)


def apply_move(
    level: Level, state: GameState, direction: Direction | str
) -> tuple[GameState, bool]:
    """执行一个方向指令，成功返回新状态和 True，受阻返回原实例和 False。

    接收已校验关卡与一致状态，方向支持 Direction 或其四种字符串值，
    非法方向抛出 ValueError。按旧门状态检查通行，候选位置生成后计算新门状态，
    禁止箱子入门及关门占用；通关后或达到步数上限不再移动。
    不修改输入、不维护历史、不保存回放，调用方仅在 True 时记录方向和旧快照。
    """
    direction = Direction(direction)
    if is_completed(level, state) or state.steps >= MAX_STEPS:
        return state, False
    dx, dy = direction.delta
    target = (state.player[0] + dx, state.player[1] + dy)
    doors_at = {door.position: door.id for door in level.doors}
    if not _inside(level, target) or target in level.walls:
        return state, False
    if target in doors_at and doors_at[target] not in state.open_doors:
        return state, False
    boxes = state.boxes
    if target in boxes:
        destination = (target[0] + dx, target[1] + dy)
        if (
            not _inside(level, destination)
            or destination in level.walls
            or destination in boxes
            or destination in doors_at
        ):
            return state, False
        boxes = (boxes - {target}) | {destination}
    open_doors = _open_doors(level, boxes)
    if any(
        door.id not in open_doors and (door.position == target or door.position in boxes)
        for door in level.doors
    ):
        return state, False
    return replace(
        state, player=target, boxes=boxes, open_doors=open_doors, steps=state.steps + 1
    ), True
