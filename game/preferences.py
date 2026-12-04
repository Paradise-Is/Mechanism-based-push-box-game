"""游戏偏好与按键，独立于关卡进度和回放。"""
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile

import pygame

from game.localization import LANGUAGES
from game.settings import PROJECT_ROOT

PREFERENCES_PATH = PROJECT_ROOT / "data" / "preferences.json"
DEFAULT_KEYS = {
    "up": (pygame.K_UP, pygame.K_w), "down": (pygame.K_DOWN, pygame.K_s),
    "left": (pygame.K_LEFT, pygame.K_a), "right": (pygame.K_RIGHT, pygame.K_d),
    "undo": (pygame.K_z,), "restart": (pygame.K_r,), "pause": (pygame.K_TAB,),
    "replay": (pygame.K_p,), "back": (pygame.K_ESCAPE,),
}
RESERVED = {
    pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_TAB,
    pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5,
}
MENU_KEYS = {pygame.K_UP, pygame.K_DOWN}


@dataclass
class Preferences:
    """保存语言、音量、显示模式和自定义按键。"""
    language: str = "zh-CN"
    master: int = 80
    effects: int = 70
    fullscreen: bool = False
    custom_keys: dict[str, int] = field(default_factory=dict)

    def keys(self, action):
        """改键替换该动作的默认键组。"""
        return (self.custom_keys[action],) if action in self.custom_keys else DEFAULT_KEYS[action]

    def assign(self, action, key):
        """拦截冲突和保留键，确保界面始终可返回。"""
        if action not in DEFAULT_KEYS or type(key) is not int or not 0 < key < 2**31:
            return False
        if not pygame.key.name(key) or key in RESERVED - set(DEFAULT_KEYS[action]):
            return False
        if action == "replay" and key in MENU_KEYS:
            return False
        if any(key in self.keys(other) or key in DEFAULT_KEYS[other]
               for other in DEFAULT_KEYS if other != action):
            return False
        if self.keys(action) != (key,):
            self.custom_keys[action] = key
        return True

    @classmethod
    def load(cls, path: Path):
        """允许偏好文件缺失或损坏，字段分别回退到默认值。"""
        result = cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return result
        if not isinstance(data, dict):
            return result
        if data.get("language") in LANGUAGES:
            result.language = data["language"]
        for name in ("master", "effects"):
            value = data.get(name)
            if type(value) is int and 0 <= value <= 100:
                setattr(result, name, value)
        result.fullscreen = data.get("fullscreen") is True
        keys = data.get("custom_keys")
        if isinstance(keys, dict):
            for action, key in keys.items():
                result.assign(action, key)
        return result

    def save(self, path: Path):
        """先写临时文件再替换，保留上一次成功保存的设置。"""
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as stream:
                temporary = Path(stream.name)
                json.dump(asdict(self), stream, ensure_ascii=False, indent=2)
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
