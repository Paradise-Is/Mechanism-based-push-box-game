"""原子覆盖通关记录，完整校验后通过同一规则逐步播放。"""
import json
import os
import tempfile
from pathlib import Path

from game.models import GameState, Level
from game.rules import apply_move, create_initial_state, is_completed
from game.settings import MAX_STEPS, REPLAYS_DIR

MAX_REPLAY_BYTES = 2 * 1024 * 1024
REPLAY_INTERVAL_MS = 250


class ReplayError(ValueError):
    """供界面展示的回放读取、校验或保存错误。"""


def replay_path(level: Level | str, directory: Path) -> Path:
    """固定使用正式关卡标识，路径仅指向该关最近一次通关记录。"""
    level_id = level if isinstance(level, str) else level.id
    if level_id not in {f"level_{i:02}" for i in range(1, 6)}:
        raise ReplayError("关卡标识无效。")
    return Path(directory) / f"{level_id}.json"


def validate_replay(data: object, level: Level) -> tuple[str, ...]:
    """播放前重演全部方向，拒绝受阻、提前通关或结尾未通关的序列。"""
    if not isinstance(data, dict) or set(data) != {
        "schema_version", "level_id", "level_version", "actions",
    }:
        raise ReplayError("回放字段缺失或包含未知字段。")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ReplayError("回放格式版本须为整数 1。")
    if data["level_id"] != level.id:
        raise ReplayError("回放与关卡标识不匹配。")
    if type(data["level_version"]) is not int or data["level_version"] != level.version:
        raise ReplayError("回放与当前关卡版本不匹配。")
    actions = data["actions"]
    if not isinstance(actions, list) or not 1 <= len(actions) <= MAX_STEPS:
        raise ReplayError(f"回放须包含 1 至 {MAX_STEPS} 个方向。")
    if any(type(action) is not str or action not in ("up", "down", "left", "right") for action in actions):
        raise ReplayError("回放包含非法方向。")
    state = create_initial_state(level)
    for index, action in enumerate(actions, 1):
        state, moved = apply_move(level, state, action)
        if not moved:
            raise ReplayError(f"回放第 {index} 步无效或在此前已经通关。")
    if not is_completed(level, state):
        raise ReplayError("回放结尾尚未通关。")
    return tuple(actions)


def load_replay(level: Level, directory: Path = REPLAYS_DIR) -> tuple[str, ...]:
    """有界读取 UTF-8 JSON，缺失、损坏和权限错误统一反馈给界面。"""
    path = replay_path(level, directory)
    try:
        with path.open("rb") as source:
            raw = source.read(MAX_REPLAY_BYTES + 1)
        if len(raw) > MAX_REPLAY_BYTES:
            raise ReplayError("回放文件超过 2 MiB。")
        return validate_replay(json.loads(raw.decode("utf-8")), level)
    except FileNotFoundError as error:
        raise ReplayError("本关尚无已保存的通关记录。") from error
    except (OSError, ValueError, RecursionError) as error:
        raise ReplayError(f"回放读取失败：{error}") from error


def save_replay(level: Level, actions: tuple[str, ...],
                directory: Path = REPLAYS_DIR) -> None:
    """先验证再写同目录临时文件，成功关闭文件后原子替换旧记录。"""
    data = {"schema_version": 1, "level_id": level.id,
            "level_version": level.version, "actions": list(actions)}
    validate_replay(data, level)
    path = replay_path(level, directory)
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, prefix=f".{level.id}-",
                                         suffix=".tmp", delete=False) as target:
            temporary = Path(target.name)
            json.dump(data, target, ensure_ascii=False)
            target.write("\n")
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
    except OSError as error:
        raise ReplayError(f"通关记录保存失败：{error}") from error
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


class Playback:
    """只维护当前状态与游标；事件循环每帧推进，播放结束停留在终局。"""

    def __init__(self, level: Level, actions: tuple[str, ...]) -> None:
        """接收已验证的通关记录，或本局历史中的有效方向。"""
        self.level = level
        self.actions = actions
        self.state = create_initial_state(level)
        self.index = 0
        self.elapsed_ms = 0

    @property
    def finished(self) -> bool:
        """全部有效方向已经播放时结束。"""
        return self.index == len(self.actions)

    def update(self, elapsed_ms: int) -> GameState:
        """每帧最多推进一格；卡顿后放慢播放，保持事件处理机会。"""
        if self.finished:
            return self.state
        self.elapsed_ms += max(0, elapsed_ms)
        if self.elapsed_ms >= REPLAY_INTERVAL_MS:
            self.elapsed_ms = 0
            self.state, moved = apply_move(self.level, self.state, self.actions[self.index])
            if not moved:
                raise ReplayError("播放状态与已验证记录不一致。")
            self.index += 1
        return self.state
