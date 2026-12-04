"""使用 Pygame 混音器播放场景音乐和操作音效。"""
import logging

import pygame

from game.settings import ASSETS_DIR

MUSIC_DIR = ASSETS_DIR / "music"
LEVEL_TRACK_GROUPS = {
    "level_01": "01-02", "level_02": "01-02", "level_03": "03",
    "level_04": "04-05", "level_05": "04-05",
}
EFFECTS = ("button", "step", "push", "plate-down", "plate-up", "door-open", "door-close", "countdown")
LOGGER = logging.getLogger(__name__)


class Audio:
    """音频设备或单个资源失效时，游戏依然可以运行。"""
    def __init__(self):
        self.effects = {}
        self.track = None
        self.music_volume = 0.0
        self.effects_volume = 0.0
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
            pygame.mixer.set_num_channels(16)
        except pygame.error as error:
            LOGGER.warning("音频设备初始化失败：%s", error)
            self.ready = False
            return
        self.ready = True
        for name in EFFECTS:
            try:
                self.effects[name] = pygame.mixer.Sound(MUSIC_DIR / f"{name}.ogg")
            except (OSError, pygame.error) as error:
                LOGGER.warning("无法载入音效 %s：%s", name, error)

    def set_volume(self, master, effects):
        """总音量同时作用于音乐和音效，音效滑块再调整音效比例。"""
        self.music_volume = master / 100 * 0.4
        self.effects_volume = master * effects / 10000
        if self.ready:
            pygame.mixer.music.set_volume(self.music_volume)
            for sound in self.effects.values():
                sound.set_volume(self.effects_volume)

    def music(self, level_id=None, challenge=False):
        """共用曲目的场景切换时延续播放进度。"""
        group = LEVEL_TRACK_GROUPS.get(level_id)
        mode = "challenge" if challenge else "normal"
        track = f"{mode}-{group}" if group else "menu"
        if not self.ready or track == self.track:
            return
        self.track = track
        try:
            pygame.mixer.music.load(MUSIC_DIR / f"{track}.ogg")
            pygame.mixer.music.set_volume(self.music_volume)
            pygame.mixer.music.play(loops=-1)
        except (OSError, pygame.error) as error:
            pygame.mixer.music.stop()
            LOGGER.warning("无法播放配乐 %s：%s", track, error)

    def play(self, name):
        """音量为零时跳过播放。"""
        sound = self.effects.get(name)
        if sound is not None and self.effects_volume > 0:
            sound.play()

    def move(self, level, previous, current):
        """按成功移动前后的箱子、压力板和门状态触发音效。"""
        if current.steps != previous.steps + 1:
            return
        pushed = previous.boxes != current.boxes
        self.play("push" if pushed else "step")
        if not pushed:
            return
        plates = {plate.position for plate in level.plates}
        if (current.boxes - previous.boxes) & plates:
            self.play("plate-down")
        if (previous.boxes - current.boxes) & plates:
            self.play("plate-up")
        if current.open_doors - previous.open_doors:
            self.play("door-open")
        if previous.open_doors - current.open_doors:
            self.play("door-close")

    def countdown(self, previous_ms, current_ms):
        """进入最后五秒后，只在显示秒数下降时播放提示。"""
        previous = (previous_ms + 999) // 1000
        current = (current_ms + 999) // 1000
        if 1 <= current <= 5 and current < previous:
            self.play("countdown")
