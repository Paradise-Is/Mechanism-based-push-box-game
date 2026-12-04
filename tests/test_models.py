"""验证公共数据结构的值语义和快照隔离，不依赖 Pygame。"""
import copy
import json
import unittest
from dataclasses import FrozenInstanceError, replace

from game.models import Direction, Door, GameState, Level, Link, Plate


class ModelsTests(unittest.TestCase):
    """覆盖跨模块依赖的方向协议、关卡初态和历史状态安全性。"""
    def test_directions_match_replay_values_and_screen_coordinates(self):
        """回放方向可还原为枚举，偏移使用网格屏幕坐标。"""
        expected = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
        for value, delta in expected.items():
            with self.subTest(value=value):
                self.assertEqual(Direction(value).delta, delta)
                self.assertEqual(json.loads(json.dumps(Direction(value))), value)
        with self.assertRaises(ValueError):
            Direction("diagonal")

    def test_state_detaches_nested_mutable_inputs(self):
        """修改构造时传入的列表和集合，不改变已有状态。"""
        player = [1, 1]
        boxes = [[2, 1]]
        doors = {"door_1"}
        state = GameState(player=player, boxes=boxes, open_doors=doors)
        player[0] = 4
        boxes[0][0] = 4
        boxes.append([3, 1])
        doors.clear()
        self.assertEqual(state.player, (1, 1))
        self.assertEqual(state.boxes, frozenset({(2, 1)}))
        self.assertEqual(state.open_doors, frozenset({"door_1"}))

    def test_new_state_keeps_history_unchanged(self):
        """replace 生成新状态后，角色、箱子、门和步数的旧值保留。"""
        old = GameState(player=(1, 1), boxes={(2, 1)})
        snapshot = copy.deepcopy(old)
        new = replace(
            old, player=(2, 1), boxes={(3, 1)}, open_doors={"door_1"}, steps=1
        )
        self.assertEqual(old, snapshot)
        self.assertNotEqual(new, old)
        self.assertEqual(old.steps, 0)
        self.assertEqual(old.open_doors, frozenset())
        self.assertEqual(new.steps, 1)

    def test_state_rejects_in_place_changes(self):
        """字段和嵌套容器均不可原地修改。"""
        state = GameState(player=(1, 1), boxes={(2, 1)})
        with self.assertRaises(FrozenInstanceError):
            state.steps = 1
        with self.assertRaises(AttributeError):
            state.boxes.add((3, 1))
        with self.assertRaises(AttributeError):
            state.open_doors.add("door_1")

    def test_level_detaches_initial_layout_and_mechanism_records(self):
        """关卡、机制记录及位置不保留加载器输入列表的可变引用。"""
        position = [2, 2]
        plates = [Plate(id="plate_1", position=position)]
        walls = [[0, 0]]
        level = Level(
            id="level_01", version=1, width=5, height=4,
            walls=walls, goals=[[3, 1]], player=[1, 1], boxes=[[2, 1]],
            plates=plates, doors=[Door(id="door_1", position=[3, 2])],
            links=[Link(plate_id="plate_1", door_id="door_1")],
        )
        position[0] = 4
        plates.clear()
        walls[0][0] = 4
        state = GameState(player=level.player, boxes=level.boxes)
        replace(state, player=(2, 1), boxes={(3, 1)}, steps=1)
        self.assertEqual(level.player, (1, 1))
        self.assertEqual(level.boxes, frozenset({(2, 1)}))
        self.assertEqual(level.walls, frozenset({(0, 0)}))
        self.assertEqual(level.plates[0].position, (2, 2))
        self.assertEqual(copy.deepcopy(level), level)
        with self.assertRaises(FrozenInstanceError):
            level.plates[0].position = (3, 2)

    def test_independent_states_have_no_shared_mutable_defaults(self):
        """相同值的状态可安全比较，共享不可变空集合不会污染其他状态。"""
        first = GameState(player=(1, 1), boxes={(2, 1)})
        second = GameState(player=(1, 1), boxes={(2, 1)})
        changed = replace(first, open_doors={"door_1"})
        self.assertEqual(first, second)
        self.assertNotEqual(changed, second)
        self.assertEqual(second.open_doors, frozenset())

    def test_invalid_coordinates_and_steps_are_rejected(self):
        """基础值检查拒绝布尔坐标、错误维数及非法步数。"""
        for player in [(True, 1), (1,), (1, 2, 3), (1.0, 1)]:
            with self.subTest(player=player), self.assertRaises(ValueError):
                GameState(player=player, boxes=set())
        for steps in [-1, True, 1.5]:
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                GameState(player=(1, 1), boxes=set(), steps=steps)

    def test_mechanism_records_require_nonempty_identifiers(self):
        """门状态与板门引用统一使用非空字符串标识。"""
        with self.assertRaises(ValueError):
            Door(id="", position=(1, 1))
        with self.assertRaises(ValueError):
            Link(plate_id="plate_1", door_id=" ")
        with self.assertRaises(ValueError):
            GameState(player=(1, 1), boxes=set(), open_doors={1})


if __name__ == "__main__":
    unittest.main()
