"""纯游戏规则；当前提供初态创建和通关判断，不依赖 Pygame 或文件读写。"""
from game.models import GameState, Level


def create_initial_state(level: Level) -> GameState:
    """从已通过关卡加载器校验的 Level 创建零步数状态。

    只有初始箱子压住压力板才打开对应门，玩家位置不参与触发。
    每次返回新的状态实例；不读取上轮状态、历史或本地回放。
    """
    plate_positions = {plate.id: plate.position for plate in level.plates}
    open_doors = frozenset(
        link.door_id
        for link in level.links
        if plate_positions[link.plate_id] in level.boxes
    )
    return GameState(
        player=level.player,
        boxes=level.boxes,
        open_doors=open_doors,
        steps=0,
    )


def is_completed(level: Level, state: GameState) -> bool:
    """箱子非空且恰好占满全部目标时通关，不受玩家位置和步数影响。

    只返回判断结果；锁定操作、通关提示及回放保存由调用方负责。
    """
    return bool(state.boxes) and state.boxes == level.goals
