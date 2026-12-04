# 机关联动推箱子音频说明

## 背景音乐

七首配乐均由 MintoDog 创作，原发布页面标注 CC0。游戏使用所提供的 OGG 文件循环播放。

| 项目文件 | 播放场景 | 曲目与来源 |
| --- | --- | --- |
| `menu.ogg` | 首页、选关、设置 | [Cozy Puzzle Title](https://opengameart.org/content/cozy-puzzle-title) |
| `normal-01-02.ogg` | 普通模式第 1–2 关 | [Cozy Puzzle In-Game 3](https://opengameart.org/content/cozy-puzzle-in-game-3) |
| `normal-03.ogg` | 普通模式第 3 关 | [Cozy Puzzle In-Game 1](https://opengameart.org/content/cozy-puzzle-in-game-1) |
| `normal-04-05.ogg` | 普通模式第 4–5 关 | [Cozy Puzzle In-Game 2](https://opengameart.org/content/cozy-puzzle-in-game-2) |
| `challenge-01-02.ogg` | 挑战模式第 1–2 关 | [Sci-fi Puzzle In-Game 1](https://opengameart.org/content/sci-fi-puzzle-in-game-1) |
| `challenge-03.ogg` | 挑战模式第 3 关 | [Sci-fi Puzzle In-Game 2](https://opengameart.org/content/sci-fi-puzzle-in-game-2) |
| `challenge-04-05.ogg` | 挑战模式第 4–5 关 | [Sci-fi Puzzle In-Game 3](https://opengameart.org/content/sci-fi-puzzle-in-game-3) |

暂停、操作介绍、结算和回放沿用当前关卡及模式的配乐。进入共用同一首配乐的界面时继续播放。

## 音效

| 项目文件 | 播放时机 | 原素材与处理 |
| --- | --- | --- |
| `button.ogg` | 点击已启用的按钮或用 Enter 确认主要界面按钮 | Kenney Click 001。 |
| `step.ogg` | 角色成功走一格 | Kenney Footstep 00。 |
| `push.ogg` | 木箱被成功推动一格 | Wood Scrape Floor，截取 2.265–2.735 秒并缩短。 |
| `door-open.ogg` | 联动门由关闭变为开启 | Sliding Door，截取 1.08–3.52 秒的滑轨声并缩短。 |
| `door-close.ogg` | 联动门由开启变为关闭 | Sliding Door，截取 5.33–7.59 秒的滑轨声并缩短。 |
| `plate-down.ogg` | 箱子进入压力板 | Light Switch On Off，截取 1.420–1.525 秒。 |
| `plate-up.ogg` | 箱子离开压力板 | Light Switch On Off，截取 3.875–3.980 秒。 |
| `countdown.ogg` | 挑战剩余 5、4、3、2、1 秒时各提示一次 | Clock Tick，使用提供的单声时钟音效。 |

滑轨录音对应 simone_ds 的 [Sliding Door.wav](https://freesound.org/people/simone_ds/sounds/437163/)，开关录音对应 Iwan “qubodup” Gabovitch 的 [Light Switch On Off.flac](https://freesound.org/people/qubodup/sounds/183994/)，两份原发布页面均标注 CC0。木头摩擦和时钟素材的发布页及许可未在随附文件中确认。

受阻移动、撤销和重开不会触发走路、推箱或板门变化音效。回放会重现有效移动和机关声音。暂停时倒计时冻结，回放不播放倒计时提示。

## 音量与文件

设置里的「游戏音量」控制全部声音，「游戏音效」再调整音效相对音量。配乐预留一定混音音量，为推箱和机关提示留出空间。调整后立即生效。

项目目录保存游戏运行所需的 15 个 OGG 文件。完整录音和试听文件保留在原 `Music` 目录。FFmpeg 只用于离线剪辑，运行时使用项目已有的 Pygame。
