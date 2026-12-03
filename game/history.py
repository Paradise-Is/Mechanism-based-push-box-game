"""将操作前快照与有效方向成对保存，保证撤销和重开同步更新序列。"""
from game.models import Direction, GameState, Level
from game.rules import apply_move, create_initial_state, is_completed


class History:
    """维护单轮游玩的撤销栈；快照复用已冻结的 GameState。"""

    def __init__(self) -> None:
        """每个实例独立持有历史，方向与快照共用一个栈。"""
        self._entries: list[tuple[GameState, Direction]] = []

    @property
    def actions(self) -> tuple[str, ...]:
        """返回最终保留方向的只读副本，供后续通关保存使用。"""
        return tuple(direction.value for _, direction in self._entries)

    def move(self, level: Level, state: GameState,
             direction: Direction | str) -> tuple[GameState, bool]:
        """规则接受操作后才压栈；受阻、步数上限和通关锁定均保持历史。"""
        direction = Direction(direction)
        candidate, moved = apply_move(level, state, direction)
        if moved:
            self._entries.append((state, direction))
        return candidate, moved

    def undo(self, level: Level, state: GameState) -> tuple[GameState, bool]:
        """未通关时弹出整对记录，一次恢复角色、箱子、门及步数。"""
        if is_completed(level, state) or not self._entries:
            return state, False
        previous, _ = self._entries.pop()
        return previous, True

    def clear(self) -> None:
        """离开关卡时丢弃本轮快照与方向，避免跨关卡保留历史。"""
        self._entries.clear()

    def restart(self, level: Level) -> GameState:
        """先构建合法初态，再清空本轮记录，门状态由规则重新计算。"""
        initial = create_initial_state(level)
        self.clear()
        return initial
