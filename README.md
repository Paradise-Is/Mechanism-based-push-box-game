<div align="center">
  <img src="assets/icons/game-icon.png" width="88" alt="机关联动推箱子游戏图标">
  <h1>机关联动推箱子</h1>
  <p>用箱子压住压力板，打开联动门，在预设关卡中找出通往目标的路线。</p>
  <p>
    <a href="#项目环境">安装与运行</a> ·
    <a href="#代码结构">代码结构</a> ·
    <a href="docs/DEVELOPMENT.md">开发约定</a> ·
    <a href="docs/PLAN.md">实施计划</a> ·
    <a href="README.en.md"><kbd>English</kbd></a>
  </p>
</div>

## 项目目标范围

基于 Python 和 Pygame 的二维单机游戏，由三人团队维护一个 `game/` 包。

1. **机关推箱解谜**。在普通模式或限时限步的挑战模式中游玩预设关卡，通过推动箱子控制压力板和联动门。
2. **纠错与复盘**。游玩时可暂停、逐步撤销或重开。本地保存通关记录，结算时可从关卡初态回放本局保留的有效操作。

游戏范围为预设关卡的单机游玩与本地复盘。详细规则见 [开发约定](docs/DEVELOPMENT.md)。

## 项目环境

团队统一使用本地 **Python 3.12.10** 和 **Pygame 2.6.1**。在项目根目录运行以下命令，其中 `python` 指向本机的 Python 3.12.10。

```powershell
python --version
python -m pip install -r requirements.txt
python main.py
```

## 代码结构

```text
Mechanism-based push-box game/
├── main.py                 # 启动入口
├── game/                   # 游戏代码，模块职责见下表
├── data/
│   ├── levels/             # 预设关卡 JSON 文件
│   ├── preferences.json    # 本地设置，运行时按需生成
│   └── replays/            # 本地记录，挑战通关记录位于 challenge/
├── assets/
│   ├── images/             # 首页与关卡背景
│   ├── icons/              # 按钮与游戏图标
│   ├── fonts/              # 四种界面语言的字体与许可
│   └── music/              # 背景音乐、音效与素材说明
├── tests/                  # 规则、关卡、挑战、撤销与回放验证
├── docs/
│   ├── DEVELOPMENT.md      # 实际分工、协作约定、规则与数据格式
│   └── PLAN.md             # 需求优先级与实施安排
├── requirements.txt        # 运行依赖
├── pyproject.toml          # 可选 Ruff 静态检查配置
├── .editorconfig           # 编码、缩进和换行约定
└── .gitignore              # 排除缓存、IDE 文件与本地玩家数据
```

| 模块 | 主要职责 |
| --- | --- |
| `app.py`、`input.py` | 主循环、事件与按键处理、界面切换 |
| `models.py`、`rules.py`、`levels.py` | 关卡与状态结构、地图校验、移动推箱、板门联动与通关判定 |
| `history.py`、`replay.py`、`challenge.py` | 撤销与重开、通关记录和逐步回放、挑战时限与步限 |
| `home.py`、`settings_panel.py`、`level_select.py` | 首页、设置与选关界面 |
| `play_view.py`、`board_view.py` | 游玩与回放棋盘、状态栏、暂停及结算 |
| `canvas.py`、`renderer.py`、`localization.py` | 实际像素画布、字体与错误页、四种语言的界面文案 |
| `settings.py`、`preferences.py`、`audio.py` | 全局常量与资源路径、本地偏好设置、配乐与音效 |

## 需求优先级及计划

需求按 Must / Should / Could / Won’t 划分，详见 [实施计划](docs/PLAN.md)。

## 协作约定

- 团队在现有主分支协作。开始前拉取更新，验证后按任务小批量提交。
- 共享数据结构、公共配置、跨模块接口和依赖配置由项目创建者维护，其他成员修改前先沟通。
- `.idea/`、本地设置和玩家回放由 Git 忽略。新增资源时记录来源及许可，音频可参考 [素材说明](assets/music/Explanation.md)。项目发布许可由团队决定。

## 依赖与注释规范

- **运行依赖**。仅使用 [requirements.txt](requirements.txt) 中的 Pygame，新增依赖时同步更新版本。Ruff 用于可选静态检查。
- **注释规范**。Python 说明性注释统一使用 ASCII 三双引号 `"""`。完整规范及 JSON 数据格式见 [开发约定](docs/DEVELOPMENT.md)。
