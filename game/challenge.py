"""五个预设关卡的挑战配置及本局预算。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ChallengeLimits:
    seconds: int
    steps: int


CHALLENGE_LIMITS = {
    "level_01": ChallengeLimits(45, 25),
    "level_02": ChallengeLimits(65, 35),
    "level_03": ChallengeLimits(110, 65),
    "level_04": ChallengeLimits(145, 85),
    "level_05": ChallengeLimits(210, 125),
}


@dataclass
class ChallengeRun:
    """计时与累计步数独立于棋盘快照，撤销时不会退还预算。"""
    limits: ChallengeLimits
    remaining_ms: int
    steps_used: int = 0


def clock_text(seconds: int) -> str:
    """显示倒计时及结算用时。"""
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes}:{seconds:02}"
