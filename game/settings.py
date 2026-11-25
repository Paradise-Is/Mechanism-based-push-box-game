"""窗口参数及项目路径；不得依赖当前工作目录。"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LEVELS_DIR = PROJECT_ROOT / "data" / "levels"
REPLAYS_DIR = PROJECT_ROOT / "data" / "replays"
ASSETS_DIR = PROJECT_ROOT / "assets"
WINDOW_SIZE = (960, 640)
WINDOW_TITLE = "Mechanism Push Box - Development Scaffold"
FPS = 60
MAX_STEPS = 100000
