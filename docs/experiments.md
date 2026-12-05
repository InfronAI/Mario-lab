# 32 关训练实验

以下命令均在项目根目录运行。模型分工、训练与推理数据流、评测口径见[技术方案](technical-design.md)。

[打开逐关结果](http://127.0.0.1:8791/?stages=1)。每关从对应 NES 环境的正常起点开始，关卡顺序为 1-1 到 8-4。每个环境单独重置，因此即使上一关失败，后续关卡也会参与训练。命令行默认关卡仍为 1-1。

```bash
.venv/bin/python -m mario_lab run_agent --stage 8-4 --policy trained --weights models/mario-all-stages.pt --show
.venv/bin/python -m mario_lab run_agent --stage 2-2 --policy trained --show
.venv/bin/python -m mario_lab replay runs/stage-vision-8-4.jsonl --check-controller
```

**决策训练。** 每个候选控制器在等待 0 步和 11 步的两个开局各跑一局，以通关次数、较差开局的最远 X、两个开局的最远 X 之和依次排序。第一轮搜索跑跳周期、起跳距离和水下划水深度。第二轮在遇阻前改变动作策略。最后测试站在管口时按下方向键、跳过先前若干次管口的选择。训练配置和所有候选成绩保存在 `models/stage-policies.json`。策略在独立的 37、79 步开局上评估，种子固定为 0，每局最多 500 次决策。

在「关卡实验 → 参数与路线 → 初始策略从哪里来」可展开该关的首轮候选，查看每组参数、每个开局的结局和最远 X。三个排序指标全部相同时，训练程序保留最先测试的一组。回放中的「决策检查器」按该局日志显示决策策略、模型版本摘要和当步使用的规则。新录制的 Laya 回合还记录了每一步是否调用模型评分。[查看 3-3 的首轮候选](http://127.0.0.1:8791/?stages=3-3)

**视觉训练。** 用模拟器 RGB 截图和 RAM 近似标注微调一个共享 YOLO，每关基础训练集各 48 张图。验证来自单独的开局和轨迹。训练与验证之间按去除记分栏后的游戏画面摘要排重，包含复用地图的不同世界。每关的 P / R 使用置信度 0.35 和 IoU 0.5，对同类别检测框与标注做一对一匹配。视觉回合在等待 37 步后使用共享 YOLO、角色精灵回退和该关训练策略，结束后逐条复验 NES 画面和动作。胜利以模拟器的 `flag_get` 为准，该标志也包含城堡终点。检测标注使用地上、地下、水下及城堡的图块表，旋转火棒和部分移动平台缺少几何标注。[SMB 地图与图块表](https://github.com/Xkeeper0/smb1/blob/master/src/prg.asm)

本次实验共记录 5,220 个候选策略训练回合。64 个 RAM 保留开局中有 9 次通关，涉及 1-1、1-4、3-2、4-1、6-1。每关使用共享视觉模型实跑一次，32 局中有 17 局死亡、14 局失去角色、1 局达到决策上限，通关数为 0。8-4 的两个 RAM 开局均到达 X=1188，视觉回合在 X=135 失去角色。全关卡检测器共训练 5 轮、964 批，最终在 525 张验证图上的六类 mAP50 为 0.747，mAP50–95 为 0.510。[逐关评估文件](../models/all-stages-evaluation.json) · [1-4 城堡通关回放](http://127.0.0.1:8791/?episode=stage-ram-1-4-79.jsonl) · [共享模型的 8-4 回放](http://127.0.0.1:8791/?episode=stage-vision-8-4.jsonl)

[最终数据集](../datasets/all-stages.zip)含 1,561 张训练图像、525 张验证图像、YOLO 标签及逐图来源清单。基础抽样缺少旗杆，最后一次微调补入 1-1 通关轨迹的 25 张训练图和 15 张验证图。每次开局的等待步数、采样帧、世界坐标和游戏画面摘要均可在 `manifest.jsonl` 中核对。

在项目根目录安装 `requirements/ai.txt` 后可重新训练。下面将结果写入新的实验目录，方便与随附权重对照。

```bash
source .venv/bin/activate
exp="$PWD/runs/reproduce-stages"
mkdir -p "$exp"
python -m mario_lab train_stages fit --report "$exp/policies.json"
python -m mario_lab train_stages collect --report "$exp/policies.json" --data "$exp/data"
python -m mario_lab train_stages flags --source "$exp/data" --data "$exp/with-flags"
python -m mario_lab train_stages refine --report "$exp/policies.json"
python -m mario_lab train_stages pipes --report "$exp/policies.json"
python -m mario_lab train_detector data="$exp/data/dataset.yaml" project="$exp" name=detector \
  epochs=4 batch=8 nbs=32 imgsz=256 freeze=16 cpu_threads=2 device=cpu workers=0 \
  optimizer=AdamW lr0=0.0008 warmup_epochs=0 mosaic=0 fliplr=0 scale=0.07 translate=0.035 plots=false
python -m mario_lab train_detector model="$exp/detector/weights/best.pt" data="$exp/with-flags/dataset.yaml" \
  project="$exp" name=detector-final epochs=1 batch=8 nbs=32 imgsz=256 freeze=22 \
  cpu_threads=2 device=cpu workers=0 optimizer=AdamW lr0=0.0004 warmup_epochs=0 \
  mosaic=0 fliplr=0 scale=0.07 translate=0.035 plots=false
python -m mario_lab evaluate_stages --report "$exp/policies.json" --data "$exp/with-flags" \
  --weights "$exp/detector-final/weights/best.pt" --logs "$exp/episodes" --output "$exp/evaluation.json"
```

### 连续 RGB 画面的几何校正

跑跳时，屏幕上画出的脚底和随镜头移动的地形可能比当前碰撞状态晚一个游戏步。校正器从连续两张 RGB 画面估计角色运动、地面位置与滚屏位移，并记住先前看见的图块，用于恢复被角色或敌人短暂挡住的地形。敌人框来自共享 YOLO。训练在 32 关各使用等待 0、11 步的两个开局，用 RAM 提供近似标签，共采集 12,850 次观测，学得 17 个角色姿态模板。运行时校正器只接收游戏画面。日志中的 `perception_ms` 统计决策帧的检测和状态构建耗时，前一张 RGB 画面的特征提取发生在两次决策之间，比较端到端耗时还需计入这部分时间。[训练所得模板](../models/rgb-geometry.npz)

两种视觉方案使用同一套逐关策略、同一组 YOLO 权重和相同的种子。每次按键持续 5 个游戏步，每关每种开局最多 500 次决策。37 步开局用于开发时对照，101 步用于固定校正器后的复测。128 局均已用模拟器回放，核对了 13,377 次图像摘要。表内每行覆盖全部 32 关。[逐关对照结果](../models/rgb-geometry-evaluation.json)

| 开局等待 | 原版 YOLO 通关 | 加入 RGB 校正后通关 | 校正后最远 X 增加 / 相同 / 减少的关数 |
| --- | --- | --- | --- |
| 37 步 | 0 / 32 | 3 / 32（1-1、1-4、4-1） | 18 / 11 / 3 |
| 101 步 | 0 / 32 | 1 / 32（4-1） | 14 / 14 / 4 |

这一轮的 8-4 在两个开局中都从 X=135 推进到 X=1188，随后失去角色，仍未通关。[4-1 等待 101 步通关](http://127.0.0.1:8791/?episode=stage-rgb-4-1-delay101.jsonl) · [1-4 城堡视觉通关](http://127.0.0.1:8791/?episode=stage-rgb-1-4-delay37.jsonl) · [8-4 终局](http://127.0.0.1:8791/?episode=stage-rgb-8-4-delay101.jsonl)

第一条命令用随附模型启动 4-1 实时模拟。其后的命令重新训练模板并在新目录生成全部 128 个回合。

```bash
.venv/bin/python -m mario_lab run_agent --stage 4-1 --policy trained --weights models/mario-all-stages.pt \
  --rgb-geometry --start-delay 101 --show
exp="$PWD/runs/reproduce-rgb"
.venv/bin/python -m mario_lab train_rgb_geometry --output "$exp/templates.npz"
.venv/bin/python -m mario_lab evaluate_rgb_geometry --templates "$exp/templates.npz" --delays 37 101 \
  --logs "$exp/episodes" --output "$exp/evaluation.json"
```

### 1-1 至 8-3 的路线搜索

每关从等待 0、11 步的开局分别搜索通关动作。每条候选路线都要从头重放，只有模拟器再次触发 `flag_get` 的路线才成为视觉策略的示范。31 关共搜索 46,333 个动作分支，19 关取得可复现的通关示范。这 19 个视觉策略在 38 个训练开局中通关 34 次，在 57 个独立开局中通关 21 次，独立开局至少通关一次的有 8 关。第 32 关 8-4 的专门实验见下节。

视觉控制器根据当前 RGB 画面匹配示范，每次给手柄发送 5 步动作。在「关卡实验」里点击「参数与路线」可分别查看训练开局和独立开局（等待 37、101、149 步）的实测结果，再点结果播放该局。已取得示范的关卡也可以在「新建模拟」里选择「逐关路线模仿」。

```bash
.venv/bin/python -m mario_lab train_routes
.venv/bin/python -m mario_lab evaluate_routes
.venv/bin/python -m mario_lab replay runs/route-2-1-delay101.jsonl --check-controller
```

### 补齐其余 12 关的通关回放

第二轮在首轮没有通关示范的 12 关上进行。搜索在相同决策步数下保留最多 8 条位置、垂直速度和落地状态不同的路线。已知障碍前的动作从正常开局重新执行。训练开局等待 0 和 11 步，每次按键持续 5 个模拟器步。

4-2 和 4-4 又各做了一次宽度 10 的专项搜索。4-2 从台阶起跳越过高管，再从侧面的出口离开地下。4-4 从中层向左折返，从一个砖块宽的开口落到下层，随后向右通过城堡的高度检查。各次搜索的动作、节点数和模型摘要保存在对应关卡的训练记录中。[4-2 训练记录](../models/stage-routes-refined/4-2/focused/fit.json) · [4-4 训练记录](../models/stage-routes-refined/4-4/focused/fit.json)

这 12 个视觉策略在 24 个训练开局里通关 22 次，在 36 个独立开局里通关 6 次。4-3 和 4-4 各通过三个独立开局。结合首轮和 8-4 的实验，首页的 32 关都有从头复现的通关回放。关卡实验表中的「路线模仿」可查看所选独立开局的实际结局。[逐关评估](../models/stage-routes-refined/evaluation.json) · [4-4 独立开局回放](http://127.0.0.1:8791/?episode=route-4-4-delay101.jsonl)

```bash
.venv/bin/python -m mario_lab beam_routes
.venv/bin/python -m mario_lab beam_routes --focus --width 10 --limit 560 --seed 4
.venv/bin/python -m mario_lab evaluate_routes --models models/stage-routes-refined
```

### 比较不同开局下的路线模仿

把 32 关的视觉控制器分别放到等待 0、11、22、33、51、73、117、161 个游戏步的开局中运行。在原控制器会失败的关卡，分别尝试单条通关示范，以及同一套按键在其他训练开局也通关时采集的 RGB 示范。候选控制器必须保住原本能通过的训练开局，并额外通过至少一个开局，才会入选。游戏运行时每次仍从当前 RGB 画面选择按键。

| 开局用途 | 等待步数 | 原路线控制器 | 筛选后的控制器 |
| --- | --- | ---: | ---: |
| 选择示范，32 关各 8 局 | 0、11、22、33、51、73、117、161 | 108 / 256 | 124 / 256 |
| 与既有实验对照，32 关各 3 局 | 37、101、149 | 27 / 96 | 31 / 96 |
| 新增独立评估，32 关各 3 局 | 43、97、173 | 25 / 96 | 29 / 96 |

1-3、2-1、3-3、4-1、4-4、5-1 更新了示范。新增独立评估中，3-3 从 0 / 3 提高到 3 / 3，4-1 从 2 / 3 提高到 3 / 3。另有 18 关在这三个开局均未通关。打开「关卡实验」选择开局等待，可查看每关的实际结果。点「参数与路线」可对照更新前后的结果，分别打开两次回放。[3-3 对照](http://127.0.0.1:8791/?stages=3-3) · [逐关评估记录](../models/stage-route-selection/evaluation.json)

```bash
.venv/bin/python -m mario_lab select_route_demos
.venv/bin/python -m mario_lab evaluate_routes --models models/stage-route-selection --heldout 37 101 149 43 97 173
.venv/bin/python -m mario_lab replay runs/selected-route-3-3-delay97.jsonl --check-controller
```

### 8-4 终点城堡的路线训练

8-4 的三个关键管口会改变房间或进入水道，跑过管口可能回到前段。搜索从原逐关策略出发，在真实 NES 状态的副本上试走不同长度的跑、跳、减速和向下进管动作。训练使用 RAM 确认进入的房间，按实际城堡布局奖励接近管口和高管前的隐藏踏脚砖。每房间最多展开 1,600 个节点，每局最多 800 次决策。开局等待 0、11、22、33 步，共搜索 71,051 个动作分支，4 个开局都找到了通关路线。

每条获胜路线从正常起点重新执行，采集了合计 2,092 对 RGB 画面和动作。运行时策略只用画面，在各示范上次匹配位置的前 5 步、后 6 步范围内比较去除记分栏的游戏图像。决策检查器显示选中示范的开局等待、决策序号和画面误差。即使进管时角色框暂时消失，策略仍可使用整幅画面选择按键。[路线训练记录](../models/castle-routes.json) · [视觉示范模型](../models/castle-visual.npz)

同一套冻结模型在 4 个训练开局全部通关。独立的 37、79、101、137、193 步开局共 0 / 5 局通关，其中 193 步开局穿过水道，到达最终房间后死亡。原逐关策略在相同的 9 个开局和相同上限下均未通关。两种策略均记录共享 YOLO 加 RGB 校正的检测框，18 个回合已逐一复验画面和控制器。[8-4 实验与参数](http://127.0.0.1:8791/?stages=8-4) · [训练开局通关回放](http://127.0.0.1:8791/?episode=castle-route-delay11.jsonl) · [独立开局最终房间](http://127.0.0.1:8791/?episode=castle-route-delay193.jsonl)

```bash
.venv/bin/python -m mario_lab run_agent --stage 8-4 --policy castle --weights models/mario-all-stages.pt \
  --rgb-geometry --start-delay 11 --max-decisions 800 --show
exp="$PWD/runs/reproduce-castle"
.venv/bin/python -m mario_lab train_castle --output "$exp/routes.json" --model-out "$exp/visual.npz"
.venv/bin/python -m mario_lab evaluate_castle --routes "$exp/routes.json" --model "$exp/visual.npz" \
  --logs "$exp/episodes" --output "$exp/evaluation.json"
```
