"""窗口参数及项目路径；不得依赖当前工作目录。"""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LEVELS_DIR = PROJECT_ROOT / "data" / "levels"
ASSETS_DIR = PROJECT_ROOT / "assets"
USER_DATA_DIR = PROJECT_ROOT / "data"
if getattr(sys, "frozen", False):
    """打包版将玩家数据放在用户目录，便于从任意位置运行或更新。"""
    local_app_data = os.environ.get("LOCALAPPDATA")
    user_root = Path(local_app_data) if local_app_data else Path.home()
    USER_DATA_DIR = user_root / "MechanismPushBox"
REPLAYS_DIR = USER_DATA_DIR / "replays"
WINDOW_SIZE = (960, 640)
WINDOW_TITLE = "Mechanism Push Box"
FPS = 60
MAX_STEPS = 100000
