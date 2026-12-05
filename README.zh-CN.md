# Mario Lab

[English](README.md) · **简体中文**

在本机训练和操控 NES《超级马里奥兄弟》1-1 至 8-4 的 32 个关卡。控制器从 RGB 画面或 RAM 构建状态，每次决策默认按住手柄按键 5 个游戏步。推理期间模拟器暂停。

## 第一世界通关回放

每段动图预览 5 秒，同时显示游戏画面和决策检查器。点击画面可看带游戏声音的完整通关视频。在本地控制台打开同一份 JSONL 日志，可逐步查看每次按键。

### 1-1 · Laya

[![1-1 关游戏画面和决策检查器](docs/media/world-1-1.gif)](docs/media/world-1-1.mp4)

[完整有声视频](docs/media/world-1-1.mp4) · [回放日志](runs/checked-laya-5.jsonl)

### 1-2 · 视觉路线模仿

[![1-2 关游戏画面和决策检查器](docs/media/world-1-2.gif)](docs/media/world-1-2.mp4)

[完整有声视频](docs/media/world-1-2.mp4) · [回放日志](runs/route-1-2-delay0.jsonl)

### 1-3 · 视觉路线模仿

[![1-3 关游戏画面和决策检查器](docs/media/world-1-3.gif)](docs/media/world-1-3.mp4)

[完整有声视频](docs/media/world-1-3.mp4) · [回放日志](runs/route-1-3-delay0.jsonl)

### 1-4 · 视觉路线模仿

[![1-4 关游戏画面和决策检查器](docs/media/world-1-4.gif)](docs/media/world-1-4.mp4)

[完整有声视频](docs/media/world-1-4.mp4) · [回放日志](runs/route-1-4-delay0.jsonl)

关于模型如何分工、画面如何变成手柄动作，以及如何解释通关率，见[技术方案与架构图](docs/technical-design.md)。训练配置、逐关结果和复现命令见[实验记录](docs/experiments.md)。

## 项目结构

| 目录 | 职责 |
| --- | --- |
| `mario_lab/simulation/` | 创建 NES 环境，执行动作，记录声音和决策，按日志重放并验证画面。 |
| `mario_lab/vision/` | 采集和标注画面，将检测结果与 RGB 几何特征转换为策略状态。 |
| `mario_lab/policies/` | 根据当前观测选择动作，加载逐关策略和路线模型。`route_models.py` 统一定位原始、改进和筛选后的路线权重。 |
| `mario_lab/training/`、`mario_lab/evaluation/` | 分别负责拟合候选策略、训练检测器，以及在指定开局评估并写出结果。 |
| `mario_lab/dashboard/` | `server.py` 提供 HTTP 接口，`episodes.py` 提供模拟数据流，`reports.py` 汇总关卡结果，`training.py` 读取训练指标。 |
| `web/` | `app.js` 管理工作区切换，`views/` 下的模块分别管理回放、实验流程、任务进度、关卡实验和训练监控，`ui.js` 提供公共控件与格式化函数。 |
| `requirements/` | 按模拟环境、AI、桌面窗口和 WebUI 分组的安装依赖。 |
| `configs/`、`examples/` | YOLO 数据集配置模板和决策器使用的示例状态。 |
| `models/`、`datasets/` | 模型权重、逐关评估记录和归档数据集。 |
| `runs/`、`captures/` | 回放日志、训练输出、环境自检结果和采集画面。 |
| `docs/` | 实验记录和复现命令。 |
| `tests/` | 模拟器、视觉、控制器、回放和 Web 接口的回归测试。 |

从项目根目录运行 `python -m mario_lab --help` 查看命令。原先的脚本名直接作为子命令，例如 `python replay.py 日志路径` 现在写作 `python -m mario_lab replay 日志路径`。命令参数沿用原格式。运行测试使用 `.venv/bin/python -m unittest discover -s tests`。

## 浏览器控制台

在项目目录启动服务，然后打开 [Mario Lab 本机控制台](http://127.0.0.1:8791)。

```bash
.venv/bin/python -m mario_lab webui
```

- **模拟控制台**默认打开 1-1 的 Laya 通关回放。「游戏画面」里的「回放关卡」可以直接选 1-1 至 8-4 的全部 32 关。每关优先打开通关记录，「本关回放」可选其他真实回合。「上一关」「下一关」按关卡顺序切换。打开「仅播通关」会立即按关卡顺序连播，每关选一条通关记录，跳过尚无通关回放的关卡。关闭筛选可恢复全部回合。「连续播关」默认开启，播放到结尾会自动进入下一关，在 8-4 结束。关闭后仅播放当前关，浏览器会记住选择。播放或拖动时间轴，可以看到从首次观测到终局的每一个模拟器游戏步。选择「逐帧」查看按键期间的跳跃、碰撞和落地，选择「逐决策」直接定位到策略读取画面的时刻。世界坐标 X 跟随当前游戏步。右侧标明最近一次决策的观测步数，显示当时的状态、候选、按键、模型概率和耗时。检测框只叠加在实际观测帧上。展开「原始决策参数」可查检测置信度、权重摘要、模型版本、奖励和坐标。规则回合显示候选排序。
- **游戏声音**在点击播放或启动实时模拟后启用。可用「声音开 / 关」静音，进度、倍速和音频同步。服务逐游戏步读取本机模拟器 RAM 的副本，在隔离的 6502 上执行随附 NES ROM 的音乐例程，把寄存器写入交给浏览器的 JSNES 音频芯片模拟。音乐和跳跃、进管等音效随实际对局变化。[SMB 声音例程](https://github.com/Xkeeper0/smb1/blob/main/src/music-engine.asm) · [JSNES](https://github.com/bfirsh/jsnes) · [本地音频组件许可](web/vendor/jsnes-LICENSE.txt)
- **新建模拟**可选择关卡、全关卡 YOLO、YOLO 加 RGB 几何校正、原 1-1 YOLO 或 RAM 感知，以及逐关训练策略、Laya、规则或随机策略，并设置设备、种子、开局等待、每次按键步数和决策上限。「YOLO · 关卡默认」在 1-1 使用原模型，其余关卡加载共享模型。从本次逐关对照结果启动模拟时，表单会选中 RGB 校正和当前查看的开局等待。暂停播放时模拟器继续生成记录，可以拖回去复查。「结束模拟」会在决策边界结束回合。浏览器发起的回合保存在 `runs/web-*.jsonl`，也可用命令行回放。
- **实验流程**串起 1-1 基线、逐关策略拟合、YOLO 检测器、RGB 几何校正、两轮路线搜索、8-4 城堡专项和示范筛选。选择一个阶段，可查看候选参数、按关卡筛选训练与评测记录，或从配对结果打开各自的真实回放。[打开示范筛选与复测](http://127.0.0.1:8791/?experiment=selection)
- **任务进度**每三秒读取一次通过 `python -m mario_lab` 启动的训练与评测命令，显示命令参数、开始与结束时间、状态和最近 100 条进度记录。历史报告继续按实验阶段查看。新任务日志写入 `runs/experiment-history.sqlite3`。
- **界面语言**默认为中文，可从顶栏切换为 English。浏览器记住选择，切换时保留当前关卡、回放位置、批次和筛选条件。
- **关卡实验**可按世界筛选，查看每关的训练回合数、训练和验证图像数、YOLO 检测精确率与召回率、RAM 保留开局的通关次数。切换「视觉开局等待」可逐关对照两种视觉方案的结局和最远 X。点击结局可逐帧回放，点击「参数」可看训练所得的策略参数、RGB 校正训练画面数和两次 RAM 评估的结果。
- **训练监控**每 3 秒读取一次训练输出。切换训练阶段或损失类型，点击曲线或表格行查看该轮的训练和验证损失、精确率、召回率、mAP 与各参数组学习率。右侧可展开完整超参数。随附训练数据位于 `models/training/{mario,refine,final}`，保留原始运行路径和配置。三阶段分别记录了 10、8、8 轮，首阶段的计划轮数为 16。

默认自动发现 `runs/detect/` 下的 YOLO 训练。其他训练目录可以用 `--training-dir` 指定，也可以传入其上级目录。在新环境安装网页与回放依赖用 `python -m pip install -r requirements/web.txt`；要训练检测器、实时运行视觉模型或 Laya，再安装 `requirements/ai.txt`。服务仅监听本机，端口可用 `--port` 设置。

### 回放里的奖励

在游戏画面的「决策检查器」展开「按键奖励」，可查看该次决策覆盖的游戏步、七项原始贡献、逐步裁剪调整和实际计入的奖励。点「决策轨迹」中的行可定位到相应按键。停在终局时，面板保留最后一个按键的奖励。实时模拟和历史回放都能查看，历史分项由模拟器按原动作重算。

每个模拟器步的原始奖励由七项相加。下表中的数值均为裁剪前的分项。

| 分项 | 每个模拟器步的计算 |
| --- | --- |
| 向右推进 `progress` | 超过此前最远 X，每新增 1 像素给 +1。单步新增超过 5 像素时更新纪录，该步给 0。 |
| 倒计时 `time` | 游戏倒计时每减少 1 给 −1，计时器上调给 0。 |
| 游戏得分 `score` | 正的得分增量除以 100。 |
| 金币 `coins` | 每枚 +5，计数从 99 回到 0 仍计入。 |
| 变身 `powerup` | 小马里奥、大马里奥、火焰马里奥的等级依次为 0、1、2。每升一级 +5，每降一级 −5。 |
| 通关 `completion` | 本关首次触发 `flag_get` 给 +50。 |
| 死亡 `death` | 检测到濒死或死亡时给 −25。 |

模拟器把每步的总和裁剪到 [−15, +15]，回放里的 `reward` 累加本次按键实际执行的每一步。普通逐关策略用训练开局的通关次数、各局最远 X 的最小值、各局最远 X 的总和依次排序。

### 在训练中查看一个批次

准备好下文的标注数据后，可以用项目的监控入口启动检测训练。它接受 `key=value` 形式的 Ultralytics 参数，默认从随附检测权重开始，输出到 `runs/detect/`。

```bash
.venv/bin/python -m mario_lab train_detector data=/path/to/data.yaml epochs=60 batch=8 device=cpu name=mario
```

在「训练监控」选择该次运行，第一批结束后即可看到即时损失、实际输入尺寸、图像与标注数量、目标梯度累积批数及优化器是否执行了更新。梯度 L2 范数采自优化器更新前，已执行反缩放和裁剪。仅累积梯度的批次对应栏显示「—」。展开「优化器参数组」可查当时各组的实际学习率、权重衰减及动量或 Adam β 值。拖动批次时间轴可固定查看某一批，「跟随最新」恢复自动跟踪。复制地址栏里的本机链接可重新定位到所选训练和批次。

批次记录保存在该次训练目录的 `batches.sqlite3`，每批完成即提交。常规 `yolo detect train` 输出的 `args.yaml` 和 `results.csv` 仍用于查看配置和逐轮指标。[查看真实批次示例](http://127.0.0.1:8791/?training=%E9%9A%8F%E9%99%84%E8%AE%AD%E7%BB%83%2Fbatch-example&batch=3)。这次独立微调从 `models/mario-1-1.pt` 开始，在 CPU 上训练 2 轮、16 批，第 3 批触发了第一次 AdamW 更新。示例记录位于 `models/training/batch-example/`。

## 32 关训练实验

1-1 到 8-4 的每一关都有可重放的通关记录。训练配置、各轮实验结果、独立开局评估和复现命令集中在[逐关实验记录](docs/experiments.md)。在[关卡实验页](http://127.0.0.1:8791/?stages=1)可以按世界和开局查看结果。

## 直接试玩

在项目目录运行。当前机器已配好 Python 3.13 虚拟环境。

```bash
source .venv/bin/activate
python -m mario_lab run_agent --show
```

想先看 Laya 的通关实录，可运行 `python -m mario_lab replay runs/checked-laya-5.jsonl --show`，只需安装环境和窗口依赖。

默认用 RAM 感知和规则控制，可以直接看一局。右侧面板显示候选动作、选择和决策耗时；Esc 或 Q 退出。去掉 `--show` 可在无桌面环境运行。每局打印新建的 JSONL 路径。

切换到视觉与模型决策：

```bash
python -m mario_lab run_agent --weights models/mario-1-1.pt --policy laya --show
```

首次在新机器加载 Laya 时加 `--allow-model-downloads`。之后默认从本地缓存加载固定版本。视觉模式的状态来自当前 RGB 帧上的检测框，模拟器的世界坐标和终局标志用于记录结果。加上 `--ram-terrain` 可切换到双路感知：由 RAM 提供地面、水管和砖块，角色、敌人和旗杆仍从画面识别。

### 从空环境安装

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements/env.txt
python -m mario_lab env_smoke --steps 500 --out runs/smoke
python -m mario_lab run_agent --policy rules
```

环境检查输出首帧、末帧和 `report.json`，其中有动作次数、最大前进位置和每种结束原因的计数。模型、训练、窗口和键盘采集按需安装：

```bash
python -m pip install -r requirements/ai.txt -r requirements/ui.txt
python -m mario_lab decision --inspect
python -m mario_lab decision --device cpu --allow-model-downloads
```

单题示例使用已落地、前方 20 像素有敌人的状态。`--inspect` 可只查看模型题面。Laya 固定使用经典 `convaiinnovations/laya` 的 `ed6524f5ce8961e6b8dbd25004fa9b8ac8e80ec5`。候选概率表示模型在本次候选集中的偏好。

## 比较策略

```bash
python -m mario_lab run_agent --policy rules --candidate-mode filtered --output runs/rules-demo.jsonl
python -m mario_lab run_agent --policy random --candidate-mode filtered --seed 42 --output runs/random-demo.jsonl
python -m mario_lab run_agent --policy laya --candidate-mode all --output runs/laya-all-demo.jsonl
python -m mario_lab summarize_log runs/*-demo.jsonl
```

这些命令使用相同的 RAM 感知；要比较视觉策略，给各条命令传入相同的 `--weights`。显式指定的输出文件需为新路径。`--max-decisions` 限制一局的决策数，`--frames-per-action` 设置按键持续时间。改变步数也会改变跳跃时机。

要测试晚一点出发对策略的影响，可以在重置后先松开所有手柄按键，让模拟器运行指定步数。下面的命令先等 30 个游戏步，再让 Laya 每 5 步决策一次。

```bash
python -m mario_lab run_agent --weights models/mario-1-1.pt --policy laya --start-delay 30 --output runs/wait-demo.jsonl
python -m mario_lab summarize_log runs/wait-demo.jsonl
python -m mario_lab replay runs/wait-demo.jsonl --check-controller
```

`--start-delay` 默认是 0，立即出发。汇总的 `start_delay_frames` 是实际等待步数，`control_frames` 是策略接手后的步数，`frames` 是两者之和。决策编号始终从 0 开始，日志中的 `frame` 和导出图片的文件名从模拟器重置时计步。开局等待不占决策预算，也不计入控制器停滞步数。如果等待期间已经死亡或超时，本局直接记录实际终点，决策次数为 0。回放、视觉复查和单次按键对照都会重现开局等待，并核对等待结束时的画面。

- `mario_lab/vision/state_builder.py` 根据脚底与平台表面的距离判断落地，按实际游戏步数计算垂直速度。计算敌人与障碍物的水平距离时先筛选与角色高度相交的框。
- 地面框可以拼接。看见两岸时估算缺口宽度；只看见近岸时报告边缘；观察距离不足或没有地面依据时保留未知。320 像素输入漏检 Mario 时，先在同一暂停画面以 416 像素再检测一次。若仍漏检，用原版地上关卡的角色配色查找唯一精灵，包括跳入记分栏的角色；有多个匹配或没有匹配时结束本局，日志保留该帧的检测结果，同名的 `.missing.png` 保存原始画面。
- 如果 YOLO 选中的角色框也圈住了敌人，程序会核对同一帧的精灵配色。只有画面中存在唯一匹配、且匹配位置与所选角色框完全分离时，才改选匹配精灵的候选角色框，或用精灵本身的位置补出角色框。后者在日志中标为 `sprite-conflict`。马里奥与敌人实际接触时可保留两个重叠的框。
- `mario_lab/policies/decision.py` 根据地形、起落状态和上一步 A 键的状态筛选动作。规则策略取首选项，随机策略从候选中等概率抽取，Laya 给候选打分。障碍物越高、每次按键持续越久，需要为起跳预留的距离就越长。贴墙或坑边起跳后，若下一张画面仍显示落地，允许再保持一次跳键。仍然落地时再释放 A。
- 在窄平台上方下落时，程序用脚底速度估算下次观测前能否落上平台。如果跑动会使双脚越过边缘，且前下方有敌人，就保持向右、松开跑键，留出在平台上再次起跳的机会。这一步只有一个候选动作，Laya 模式直接执行，日志中该动作的概率为 1。跨坑时会记住最近一次岸边起跳，上升阶段保持跳键，落地后清除跨坑状态。
- 每次执行都记录动作前的框、状态、候选、分数、实际按住的游戏步数、耗时、奖励和动作后坐标。死亡、拿旗或超时会立即打断当前按键。汇总可查看死亡位置、动作分布和最长未刷新前进纪录的步数。在过滤候选模式下，`rule_comparison.different` 统计实际动作有多少次偏离规则首选。

### 复现一个回合

```bash
python -m mario_lab replay runs/cadence-rules-4.jsonl --show
python -m mario_lab replay runs/vision-laya.jsonl --last 8 --out captures/laya-failure
```

回放按日志里的实际按键重新运行原版模拟器，逐步核对坐标、奖励、游戏步数和结束原因，无需加载 YOLO 或 Laya。加上 `--show` 可以直接观看已记录的动作与检测框，Esc 关闭窗口后会继续完成验证。新日志还核对每次决策前和终局的 RGB 画面摘要，`checked_images` 显示实际核对的数量。旧日志缺少画面摘要时仍可验证游戏状态。指定新的输出目录，可导出最后几次观测的原始 PNG 和对应的 RAM 近似标签，用来复查漏检或补充训练数据。

### 在同一批画面上比较检测器

```bash
python -m mario_lab audit_vision runs/cadence-laya-5.jsonl --weights models/mario-1-1.pt
python -m mario_lab audit_vision runs/cadence-laya-5.jsonl --weights models/mario-1-1.pt --sprite-first --details
python -m mario_lab replay runs/cadence-laya-5.jsonl --at-decision 132 --out captures/laya-decision-132
```

`python -m mario_lab audit_vision` 从模拟器重建每张观测画面，执行指定的视觉检测器，按日志中的按键推进游戏。原有检测框和新检测框各自通过当前版本的状态构建器和规则。报告列出新漏检、找回的角色、两个角色框完全分离的次数，以及状态、候选列表和规则首选发生变化的次数。`--details` 给出对应的决策编号、游戏步和字段值，`--at-decision` 可按该编号导出原图和 RAM 近似标签。审查旧日志时，`replay.checked_images` 表示有原始摘要可核对的画面数。报告和新对局日志都记录所用权重的 SHA-256。

以历史轨迹 `runs/cadence-laya-5.jsonl` 为例，第 132 次决策时，马里奥在云朵前，旧角色框却套在地面的绿壳龟上，底部在 y≈203。现在默认检测器把角色框移到 y=71，RAM 碰撞框底部在 y=70。复查整局 258 次观测，有 1 次角色框完全分离，这次修正也改变了下一次观测算出的垂直速度。在原有 8 条视觉通关轨迹中，共找到 7 张旧版所选角色框与已记录敌人框重叠的画面。新检测器修正了其中 6 张，6 个新角色框均与当时的 RAM 碰撞框相交。[查看第 660 个游戏步的原图](runs/cadence-laya-5-frame-660.png)

加上 `--sprite-first` 后，320 像素检测漏掉角色时先查精灵配色，找不到唯一匹配时才放大到 416 像素。复查沿用原按键，完整对局可用 `python -m mario_lab run_agent` 在相同设置下另行实测。

### 对照失败前的一次按键

```bash
python -m mario_lab compare_actions runs/vision-rules-hold-4.jsonl --decision 176 --horizon 6
python -m mario_lab compare_actions runs/before-landing-laya-6.jsonl --decision 118 --horizon 4
```

工具先验证原日志，再从相同的起点重放到指定决策，依次试遍六个按键组合。每种组合只替换这一次动作，后续按键和总时间窗口沿用原日志。原动作必须复现同一终止原因和位置。第一例在离开平台时向右跑，24 步内撞敌，改为跑跳后活到了窗口末尾。第二例在落上窄砖前继续向右跑，同样在 24 步内撞敌，改为向右走后活到了窗口末尾。输出中的 `window_end` 只表示已走完本次对照窗口。

## 采集并训练自己的 YOLO

```bash
python -m mario_lab collect_frames --mode scripted --out captures --every 8 --steps 6000
python -m mario_lab collect_frames --mode human --out captures --every 8 --steps 18000
python -m mario_lab collect_frames --mode rules --ram-labels --out captures --every 6 --steps 1233
```

人工操作用 → 前进、Z 跳、X 跑，可同时按下；← 后退，↓ 进入水管，Esc 结束。每次采集生成一个带时间戳的目录，图片按回合存放。`frames.jsonl` 记录每张图对应的游戏步数和即将执行的动作。`--ram-labels` 在对应的 `labels` 目录写入 YOLO 格式的近似框。它使用原版 NES 的角色碰撞框、地形图块和区域类型，对截边敌人、隐藏物体和旗杆需要人工检查。[RAM 图块参考](https://tasvideos.org/GameResources/NES/SuperMarioBros#BackgroundBlocks)

标注顺序为 `mario, enemy, pipe, block, ground, flag`。每行写 `class_id center_x center_y width height`，坐标和宽高归一化到 0–1。每段连续地面各用一个框，遇坑断开。按整局或采集批次分组，留出不同操作轨迹用于验证。将图像和标签放入 `images/{train,val}`、`labels/{train,val}`，在 `configs/dataset.yaml` 中设置数据根目录。也可把 `train`、`val` 直接指向两个采集批次各自的绝对 `images` 路径。

```bash
yolo detect train model=yolov8n.pt data=configs/dataset.yaml epochs=60 imgsz=320 batch=8 device=cpu workers=0 project=runs/detect name=mario
yolo detect predict model=runs/detect/mario/weights/best.pt source=/path/to/validation/images imgsz=320 conf=0.35 save=True
python -m mario_lab run_agent --weights runs/detect/mario/weights/best.pt --policy laya --candidate-mode filtered --show
```

Apple Silicon 训练可将 `device=cpu` 改成 `device=mps`。游戏里独立使用 `--detector-device` 和 `--decision-device` 选择设备。优先检查小马里奥、落地、坑边和滚屏场景的预测，再用完整回合评估实际前进距离与拿旗情况。

### 随附权重的训练数据

`models/mario-1-1.pt` 从 YOLOv8n 微调，输入尺寸 320。训练用 266 张 RAM 近似标注图，其中 206 张来自默认规则通关轨迹（每 6 步一张），60 张来自开局固定脚本（每 2 步一张）。验证用另一局 37 张图，规则每次按键 4 步，从前 550 步中每 15 步采样。训练和验证都来自同一关卡，部分开局画面相似，验证批次没有覆盖旗杆。

第一阶段用 206 张图微调 YOLOv8n，取第 9 轮检查点；随后冻结前 10 层训练 8 轮；加入开局样本后解冻全网再训练 8 轮，按验证结果选权重。后两阶段用 AdamW、batch 8，关闭左右翻转和 mosaic，分别使用初始学习率 0.0015 和 0.0008。新关卡、变身和截边场景仍需要补充标注。

## 本机验证

```bash
python -m unittest -v
python -m mario_lab summarize_log runs/checked-*.jsonl
python -m mario_lab replay runs/checked-rules-7.jsonl --check-controller
```

在 Apple M1 Pro、Python 3.13.18 上，从 World 1-1 标准起点运行，每个配置一局，种子为 0。下表均由 CPU 运行相同的 YOLO 权重，并启用候选过滤。Laya 的 5 步回合在 CPU 上决策，4、6 步回合用 `--decision-device mps` 在 Apple GPU 上决策。每次按键的步数在一局内固定，拿旗时提前结束该次按键。表中每局都经过模拟器回放，核对了每次决策前和终局的 RGB 摘要。

加上 `--check-controller` 可以用现版本控制器从日志里的检测框、按键和实际步数重建每次状态与候选动作。规则策略还会核对所选动作，Laya 和随机策略核对所选动作是否在候选内。基础回放可继续验证旧版控制器留下的游戏轨迹。

| 感知与策略 | 每次按键步数 | 决策次数 | 实际游戏步数 | 结果 |
| --- | ---: | ---: | ---: | --- |
| RGB + 规则 | 3 | 424 | 1272 | 拿旗 |
| RGB + 规则 | 4 | 320 | 1279 | 拿旗 |
| RGB + 规则 | 5 | 265 | 1321 | 拿旗 |
| RGB + 规则 | 6 | 209 | 1253 | 拿旗 |
| RGB + 规则 | 7 | 180 | 1258 | 拿旗 |
| RGB + 本地 Laya | 4 | 356 | 1422 | 拿旗 |
| RGB + 本地 Laya | 5 | 258 | 1288 | 拿旗 |
| RGB + 本地 Laya | 6 | 224 | 1341 | 拿旗 |

默认 5 步的 CPU Laya 回合中，模型有 8 次选择了当时规则首选之外的动作。196 次角色框来自 320 像素输入，48 次来自 416 像素重试，13 次由精灵配色补出，另有 1 次通过配色排除敌人误识别。游戏在每次推理时暂停。按 60 Hz 计算，5 个游戏步约为 83 毫秒，观看接近原速的动作可使用回放。JSONL 里的 `decision_ms` 和 `perception_ms` 记录每次实测耗时。

相同的 5 步设置下，让随机策略从过滤后的候选中选择，种子 0 的这局有 75 次偏离规则首选，最远到达 x=1413。第 735 步角色落入坑中，检测器失去角色，本局以 `mario_missing` 结束。默认的 RAM + 规则入口另外跑了 256 次决策，1,278 步拿旗。起跳距离在本关调过，这些结果只覆盖列出的起点、策略和步数。

历史 `--sprite-first` 对照中，5 步 Laya 用 281 次决策、1,404 步拿旗。视觉规则在 5 步和 6 步拿旗，3 步和 7 步在坑中失去角色，4 步到达 x=2228 后用尽 500 次决策。现版本会在看见坑前有能落脚的高台时及时松开跳键。在原先失败的 7 步设置下，配色优先也以 180 次决策、1,258 步拿旗。两版可分别回放 `runs/sprite-first-rules-7.jsonl` 和 `runs/checked-sprite-first-7.jsonl`。

旧版视觉规则在按键持续 4 步和 6 步时分别在 x=1958 和 x=693 死亡，两个回合保存在 `runs/vision-rules-hold-4.jsonl` 和 `runs/vision-rules-hold-6.jsonl`。更早的视觉规则和 Laya 在 x=2227 和 x=660 因漏检角色结束，原始回合保存在 `runs/vision-rules.jsonl` 和 `runs/vision-laya.jsonl`。各版使用同一份 YOLO 权重，37 张验证图上有样本的五类合计 mAP50 为 0.912，Mario 的召回率为 0.784。

### 改变开局等待后的对局

在 World 1-1、种子 0、每次按键 5 步的设置下，CPU YOLO 搭配规则或 MPS Laya，五种出发时机各跑一局。下表是策略接手后的游戏步数，10 局均拿旗，合计 2,730 次决策通过控制器回放核对。

| 开局等待步数 | 规则控制步数 | Laya 控制步数 |
| ---: | ---: | ---: |
| 0 | 1321 | 1288 |
| 7 | 1307 | 1389 |
| 30 | 1321 | 1326 |
| 61 | 1307 | 1442 |
| 120 | 1321 | 1597 |

等待 61 步时，旧版把上升途中的脚底与叠放台阶的边缘接触判成落地，在 x=2226 反复松开跳键。修正后用 289 次决策拿旗。等待 120 步时，低砖挡住了起跳路线，旧版在 x=1827 撞敌。现版在落地时看到前方低砖和后面的敌人会提早起跳。到屏幕右边缘时，如果脚下地面一直延伸到视野尽头，也会尝试向前跳。在旧轨迹的第 321 号决策处单独换成跑跳，14 步后即拿旗。可在 WebUI 分别选择 `before-edge-delay-laya-120.jsonl` 和 `delay-laya-120.jsonl` 对照。

实现依据为[分享教程](https://chatgpt.com/share/6b125b6a-da5c-83ea-9b4a-999761b9afc4)。模型与工具参考 [Laya 模型卡](https://huggingface.co/convaiinnovations/laya)、[Ultralytics YOLOv8n](https://huggingface.co/Ultralytics/YOLOv8)。
