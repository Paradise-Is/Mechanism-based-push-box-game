"""初始化、通关及移动机关规则测试，不依赖关卡文件或 Pygame。"""
import unittest
from dataclasses import replace

from game.models import Direction, Door, GameState, Level, Link, Plate
from game.rules import apply_move, create_initial_state, is_completed
from game.settings import MAX_STEPS


def make_level(**changes) -> Level:
    """提供满足基础布局约束的测试关卡，可替换本次关注的字段。"""
    width, height = 7, 5
    walls = frozenset(
        (x, y)
        for x in range(width)
        for y in range(height)
        if x in (0, width - 1) or y in (0, height - 1)
    )
    level = Level(
        id="level_01", version=1, width=width, height=height,
        walls=walls, goals={(4, 1), (4, 2)}, player=(1, 1),
        boxes={(2, 1), (2, 2)},
    )
    return replace(level, **changes)


class InitialStateTests(unittest.TestCase):
    """验证初态位置、机关触发及重建状态的独立性。"""
    def test_initial_positions_and_zero_steps_without_mechanisms(self):
        """无机关关卡仍可正常初始化，且不修改静态关卡。"""
        level = make_level()
        original = replace(level)
        state = create_initial_state(level)
        self.assertEqual(state.player, (1, 1))
        self.assertEqual(state.boxes, frozenset({(2, 1), (2, 2)}))
        self.assertEqual(state.open_doors, frozenset())
        self.assertEqual(state.steps, 0)
        self.assertEqual(level, original)

    def test_each_door_follows_its_link_not_record_order(self):
        """压住的板只打开关联门，记录顺序不应决定板门对应。"""
        level = make_level(
            plates=(Plate(id="p1", position=(2, 1)), Plate(id="p2", position=(3, 2))),
            doors=(Door(id="d1", position=(5, 1)), Door(id="d2", position=(5, 2))),
            links=(Link(plate_id="p2", door_id="d1"), Link(plate_id="p1", door_id="d2")),
        )
        self.assertEqual(create_initial_state(level).open_doors, frozenset({"d2"}))
        both_pressed = replace(level, boxes={(2, 1), (3, 2)})
        self.assertEqual(
            create_initial_state(both_pressed).open_doors, frozenset({"d1", "d2"})
        )

    def test_player_on_plate_does_not_open_door(self):
        """玩家压板无效，未压板的门初始关闭。"""
        level = make_level(
            plates=(Plate(id="p1", position=(1, 1)),),
            doors=(Door(id="d1", position=(5, 1)),),
            links=(Link(plate_id="p1", door_id="d1"),),
        )
        self.assertEqual(create_initial_state(level).open_doors, frozenset())

    def test_reinitialization_ignores_previous_state(self):
        """产生其他状态后再初始化，恢复相同初态且返回不同实例。"""
        level = make_level(
            plates=(Plate(id="p1", position=(2, 1)),),
            doors=(Door(id="d1", position=(5, 1)),),
            links=(Link(plate_id="p1", door_id="d1"),),
        )
        first = create_initial_state(level)
        changed = replace(first, player=(3, 1), boxes={(3, 2), (2, 2)},
                          open_doors=frozenset(), steps=9)
        second = create_initial_state(level)
        self.assertIsNot(first, second)
        self.assertEqual(first, second)
        self.assertNotEqual(changed, second)
        self.assertEqual(second.open_doors, frozenset({"d1"}))
        self.assertEqual(second.steps, 0)


class CompletionTests(unittest.TestCase):
    """只以当前箱子与全部目标的对应关系判断通关。"""
    def test_no_or_partial_targets_are_not_completed(self):
        """使用当前状态判断；初态及只占部分目标均未通关。"""
        level = make_level()
        self.assertFalse(is_completed(level, create_initial_state(level)))
        partial = GameState(player=(1, 1), boxes={(4, 1), (2, 2)})
        self.assertFalse(is_completed(level, partial))

    def test_all_boxes_on_goals_complete_regardless_of_player_and_steps(self):
        """全部目标被箱子占据时通关，判断过程不改变状态。"""
        level = make_level()
        state = GameState(player=(3, 3), boxes=level.goals, steps=15)
        original = replace(state)
        self.assertTrue(is_completed(level, state))
        self.assertTrue(is_completed(level, replace(state, player=(1, 2), steps=0)))
        self.assertEqual(state, original)
        self.assertFalse(is_completed(level, create_initial_state(level)))

    def test_leaving_goal_before_completion_remains_unsolved(self):
        """箱子仍有未到目标时，将已有目标上的箱子移走不会通关。"""
        level = make_level()
        partial = GameState(player=(3, 1), boxes={(4, 1), (2, 2)})
        moved_off = replace(partial, boxes={(5, 1), (2, 2)}, steps=1)
        self.assertFalse(is_completed(level, partial))
        self.assertFalse(is_completed(level, moved_off))

    def test_empty_or_mismatched_boxes_do_not_report_completion(self):
        """防止空集合或箱子数量不符的数据误报通关。"""
        level = make_level()
        for boxes in [set(), {(4, 1)}, {(4, 1), (4, 2), (3, 3)}]:
            with self.subTest(boxes=boxes):
                self.assertFalse(is_completed(level, GameState(player=(1, 1), boxes=boxes)))
        empty_level = replace(level, boxes=frozenset(), goals=frozenset())
        empty_state = GameState(player=(1, 1), boxes=frozenset())
        self.assertFalse(is_completed(empty_level, empty_state))


class MoveTests(unittest.TestCase):
    """验证完整一步操作，包括不可变性、机关变化及确定性。"""
    def assert_blocked(self, level, state, direction):
        """失败必须返回同一个状态实例，不能留下任何部分更新。"""
        result, changed = apply_move(level, state, direction)
        self.assertFalse(changed)
        self.assertIs(result, state)

    def test_walk_four_directions_without_pulling_boxes(self):
        """移动一格并计一步，离开箱子不会把箱子拉走。"""
        level = make_level(boxes={(1, 3), (2, 3)})
        state = GameState(player=(3, 2), boxes=level.boxes, steps=7)
        for direction in Direction:
            with self.subTest(direction=direction):
                result, changed = apply_move(level, state, direction)
                dx, dy = direction.delta
                self.assertTrue(changed)
                self.assertEqual(result.player, (3 + dx, 2 + dy))
                self.assertEqual(result.boxes, state.boxes)
                self.assertEqual(result.steps, 8)
        self.assertEqual(state.player, (3, 2))
        self.assertEqual(state.steps, 7)
        beside_box = replace(state, player=(3, 3))
        result, _ = apply_move(level, beside_box, "right")
        self.assertEqual(result.boxes, beside_box.boxes)

    def test_wall_and_explicit_bounds_block_player(self):
        """即使移除围墙，也不能越出网格。"""
        level = make_level()
        self.assert_blocked(level, create_initial_state(level), "left")
        open_level = replace(level, walls=frozenset())
        for position, direction in [((0, 2), "left"), ((6, 2), "right"),
                                    ((3, 0), "up"), ((3, 4), "down")]:
            with self.subTest(direction=direction):
                state = GameState(player=position, boxes=level.boxes)
                self.assert_blocked(open_level, state, direction)

    def test_single_box_pushes_in_all_directions_and_only_counts_one_step(self):
        """一次只推动相邻单箱一格，旧位置和箱子集合保持不变。"""
        level = make_level(boxes={(3, 2)}, goals={(5, 3)})
        for direction in Direction:
            with self.subTest(direction=direction):
                dx, dy = direction.delta
                state = GameState(player=(3 - dx, 2 - dy), boxes=level.boxes)
                result, changed = apply_move(level, state, direction)
                self.assertTrue(changed)
                self.assertEqual(result.player, (3, 2))
                self.assertEqual(result.boxes, frozenset({(3 + dx, 2 + dy)}))
                self.assertEqual(result.steps, 1)
                self.assertEqual(state.boxes, level.boxes)

    def test_box_push_blocked_by_wall_box_or_boundary(self):
        """推箱受阻时角色也不前进。"""
        level = make_level()
        for walls, boxes, player in [
            (level.walls | {(3, 1)}, {(2, 1), (2, 2)}, (1, 1)),
            (level.walls, {(2, 1), (3, 1)}, (1, 1)),
            (frozenset(), {(6, 2), (2, 2)}, (5, 2)),
        ]:
            with self.subTest(walls=walls, boxes=boxes):
                case = replace(level, walls=walls)
                self.assert_blocked(case, GameState(player=player, boxes=boxes), "right")

    def test_box_can_leave_goal_before_completion(self):
        """部分目标上的箱子不锁定，推离后目标重新空出。"""
        level = make_level(boxes={(4, 1), (2, 2)})
        state = GameState(player=(3, 1), boxes=level.boxes)
        result, changed = apply_move(level, state, "right")
        self.assertTrue(changed)
        self.assertNotIn((4, 1), result.boxes)
        self.assertFalse(is_completed(level, result))

    def test_plate_push_opens_door_and_leaving_closes_it(self):
        """同一次推箱更新门，不额外计步，玩家压板无效。"""
        level = make_level(
            boxes={(2, 1)}, goals={(5, 3)},
            plates=(Plate(id="p", position=(3, 1)),),
            doors=(Door(id="d", position=(5, 2)),),
            links=(Link(plate_id="p", door_id="d"),),
        )
        initial = create_initial_state(level)
        pressed, changed = apply_move(level, initial, "right")
        self.assertTrue(changed)
        self.assertEqual(pressed.open_doors, frozenset({"d"}))
        released, changed = apply_move(level, pressed, "right")
        self.assertTrue(changed)
        self.assertEqual(released.player, (3, 1))
        self.assertEqual(released.open_doors, frozenset())
        self.assertEqual(released.steps, 2)
        self.assertEqual(initial.open_doors, frozenset())
        on_foot = replace(initial, player=(3, 2))
        walked, _ = apply_move(level, on_foot, "up")
        self.assertEqual(walked.open_doors, frozenset())

    def test_door_passage_depends_on_existing_state(self):
        """关门阻挡，箱子压板开门后玩家可进入及离开门格。"""
        level = make_level(
            plates=(Plate(id="p", position=(2, 2)),),
            doors=(Door(id="d", position=(4, 2)),),
            links=(Link(plate_id="p", door_id="d"),),
        )
        opened = replace(create_initial_state(level), player=(3, 2))
        entered, changed = apply_move(level, opened, "right")
        self.assertTrue(changed)
        self.assertEqual(entered.player, (4, 2))
        left, changed = apply_move(level, entered, "right")
        self.assertTrue(changed)
        self.assertEqual(left.player, (5, 2))
        closed = replace(opened, boxes={(2, 1), (3, 3)}, open_doors=frozenset())
        self.assert_blocked(level, closed, "right")

    def test_boxes_cannot_enter_open_or_closed_doors(self):
        """门无论开闭均不能供箱子停放。"""
        level = make_level(
            boxes={(2, 1), (2, 2)},
            plates=(Plate(id="p", position=(2, 2)),),
            doors=(Door(id="d", position=(3, 1)),),
            links=(Link(plate_id="p", door_id="d"),),
        )
        self.assert_blocked(level, create_initial_state(level), "right")
        closed = replace(create_initial_state(level), boxes={(2, 1), (3, 3)},
                         open_doors=frozenset())
        self.assert_blocked(level, closed, "right")

    def test_blocked_push_keeps_pressed_door_and_steps(self):
        """箱子无法离板时，不允许提前把门关上或增加步数。"""
        level = make_level(
            walls=make_level().walls | {(3, 1)},
            plates=(Plate(id="p", position=(2, 1)),),
            doors=(Door(id="d", position=(5, 2)),),
            links=(Link(plate_id="p", door_id="d"),),
        )
        self.assert_blocked(level, create_initial_state(level), "right")

    def test_defensive_closed_door_occupancy_rolls_back(self):
        """异常布局让箱子离板后占用门格时，必须整步回退。"""
        level = make_level(
            player=(1, 1), boxes={(2, 1), (4, 2)},
            plates=(Plate(id="p", position=(2, 1)),),
            doors=(Door(id="d", position=(4, 2)),),
            links=(Link(plate_id="p", door_id="d"),),
        )
        self.assert_blocked(level, create_initial_state(level), "right")
        overlapping = replace(level, doors=(Door(id="d", position=(2, 1)),))
        self.assert_blocked(overlapping, create_initial_state(overlapping), "right")

    def test_final_push_completes_and_further_moves_are_blocked(self):
        """最后一步可正常通关，后续不再改变状态。"""
        level = make_level(boxes={(2, 1)}, goals={(3, 1)})
        completed, changed = apply_move(level, create_initial_state(level), "right")
        self.assertTrue(changed)
        self.assertTrue(is_completed(level, completed))
        self.assertEqual(completed.steps, 1)
        self.assert_blocked(level, completed, "down")

    def test_step_limit_allows_last_step_then_blocks(self):
        """步数达到上限前可移动，达到后返回原状态。"""
        level = make_level()
        state = replace(create_initial_state(level), steps=MAX_STEPS - 1)
        last, changed = apply_move(level, state, "down")
        self.assertTrue(changed)
        self.assertEqual(last.steps, MAX_STEPS)
        self.assert_blocked(level, last, "up")

    def test_invalid_direction_is_rejected(self):
        """非法方向不是受阻输入，应由调用方识别输入错误。"""
        level = make_level()
        state = create_initial_state(level)
        with self.assertRaises(ValueError):
            apply_move(level, state, "diagonal")

    def test_same_actions_replay_to_same_states_without_mutation(self):
        """同一序列可重复重演，保留每一步快照不被后续操作污染。"""
        level = make_level(
            boxes={(2, 1)}, goals={(5, 1)},
            plates=(Plate(id="p", position=(3, 1)),),
            doors=(Door(id="d", position=(5, 2)),),
            links=(Link(plate_id="p", door_id="d"),),
        )
        sequences = []
        for _ in range(2):
            state = create_initial_state(level)
            snapshots = [state]
            for direction in ["right", "left", "right", "right", "right"]:
                state, changed = apply_move(level, state, direction)
                self.assertTrue(changed)
                snapshots.append(state)
            sequences.append(snapshots)
        self.assertEqual(sequences[0], sequences[1])
        self.assertEqual(sequences[0][0].boxes, level.boxes)
        self.assertEqual(sequences[0][1].open_doors, frozenset({"d"}))
        self.assertEqual(sequences[0][-1].open_doors, frozenset())
        self.assertTrue(is_completed(level, sequences[0][-1]))


if __name__ == "__main__":
    unittest.main()
