# Mario Lab

**English** · [简体中文](README.zh-CN.md)

Train and inspect controllers for all 32 NES Super Mario Bros. stages. Follow each decision from the observed frame to the controller input, then replay the episode in the emulator.

## World 1 replays

Each preview shows five seconds of gameplay alongside the decision inspector. Select a preview for the full clear with game audio. Open its JSONL log in the local dashboard to step through individual decisions.

### 1-1 · Laya

[![Stage 1-1 gameplay and decision inspector](docs/media/world-1-1.gif)](docs/media/world-1-1.mp4)

[Full video with audio](docs/media/world-1-1.mp4) · [Replay log](runs/checked-laya-5.jsonl)

### 1-2 · Visual route imitation

[![Stage 1-2 gameplay and decision inspector](docs/media/world-1-2.gif)](docs/media/world-1-2.mp4)

[Full video with audio](docs/media/world-1-2.mp4) · [Replay log](runs/route-1-2-delay0.jsonl)

### 1-3 · Visual route imitation

[![Stage 1-3 gameplay and decision inspector](docs/media/world-1-3.gif)](docs/media/world-1-3.mp4)

[Full video with audio](docs/media/world-1-3.mp4) · [Replay log](runs/route-1-3-delay0.jsonl)

### 1-4 · Visual route imitation

[![Stage 1-4 gameplay and decision inspector](docs/media/world-1-4.gif)](docs/media/world-1-4.mp4)

[Full video with audio](docs/media/world-1-4.mp4) · [Replay log](runs/route-1-4-delay0.jsonl)

## Run the dashboard

From the repository root, install the emulator and dashboard dependencies in a Python 3.13 virtual environment.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements/web.txt
python -m mario_lab webui
```

Open the [local dashboard](http://127.0.0.1:8791/). The interface starts in Chinese. Choose **English** in the top bar to switch languages while keeping your position. The browser remembers your choice.

| Workspace | What you can inspect |
| --- | --- |
| Simulation | Select any stage from 1-1 to 8-4. Play a recorded episode with game audio, step by emulator frame or controller decision, toggle detection boxes, and inspect the selected action, candidate scores, timing and reward. Enable cleared-only playback to advance through winning replays in stage order. |
| Experiments | Follow the baseline, policy search, detector training, RGB geometry, route search, castle and demonstration-selection experiments. Open paired evaluation replays and inspect training or evaluation jobs launched through the CLI. |
| Stage experiments | Filter by world and starting delay. Inspect the initial policy candidates, chosen parameters, training and validation sample counts, detector precision/recall, outcomes and farthest X. |
| Training monitor | Select a training run and epoch to inspect losses, validation metrics and learning rates. Batch-level records, gradients and optimizer details are available for instrumented runs. |

Select **New simulation** to run a controller locally. Replaying a saved episode executes the recorded inputs in the emulator. Live visual inference, Laya scoring and detector training require the AI dependencies. The desktop viewer also requires the UI dependencies.

```bash
python -m pip install -r requirements/ai.txt -r requirements/ui.txt
python -m mario_lab run_agent --stage 1-1 --weights models/mario-1-1.pt \
  --policy laya --allow-model-downloads --show
```

## How the controllers work

The emulator supplies a 256 × 240 RGB frame. In the visual baseline, YOLOv8n detects Mario, enemies, pipes, blocks, ground and flags. The state builder estimates motion, obstacles and gaps. The controller chooses a combination of NES buttons and normally holds it for five emulator steps. Inference pauses the emulator. RAM perception is also available for comparisons.

| Controller | Where the decision comes from |
| --- | --- |
| Rules / random | Rules rank candidate button combinations using the observed state. The random policy samples from its candidate set. Both provide reproducible baselines. |
| Laya | The pinned `convaiinnovations/laya` model scores the available candidates. A single permitted action can be executed directly. The inspector shows the candidate set and probabilities when recorded. |
| Trained stage policy | Each stage starts with a parameter search over movement, jumping or swimming on two starting delays. Later rounds refine obstacle and pipe behavior. Candidate ranking compares clear count, then worst-case farthest X, then total farthest X. |
| Visual route imitation | Search finds action sequences in the emulator. Successful sequences are replayed from the start to collect RGB/action demonstrations. At inference, the controller matches the current image to a nearby point in a demonstration and emits its recorded input. World 8-4 has a dedicated castle search. |

Each JSONL episode records the observed state, candidates, selected input, executed steps and result. The dashboard pairs the current game frame with the last decision observation, so the inspector can stay on one decision while Mario continues moving.

## Training and evaluation

Every stage has at least one recorded clear from its own starting point. The experiments also measure how often a frozen policy clears the same stages after different initial waits. These are separate emulator resets for each stage.

| Starting delays in emulator steps | Original route controllers | After demonstration selection |
| --- | ---: | ---: |
| 0, 11, 22, 33, 51, 73, 117, 161 (selection) | 108 / 256 | 124 / 256 |
| 37, 101, 149 (comparison) | 27 / 96 | 31 / 96 |
| 43, 97, 173 (new held-out evaluation) | 25 / 96 | 29 / 96 |

Each denominator counts stage-and-delay episodes. In the new held-out evaluation, 18 stages had zero clears across their three starts. The bundled detector was trained on 1,561 images and evaluated on 525 validation images. Its six-class mAP50 was 0.747 and mAP50–95 was 0.510. Detector accuracy and gameplay clear rate measure different outcomes. [Per-stage route evaluation](models/stage-route-selection/evaluation.json) · [Detector and baseline evaluation](models/all-stages-evaluation.json)

A replay checks the recorded buttons, episode length, positions, reward and termination in the emulator. Newer logs also include RGB hashes. Use the controller check to reconstruct decisions from the saved observations. For Laya, the check verifies candidate membership. To inspect a failure, export its final observations or substitute a single input and compare the resulting trajectory.

```bash
python -m mario_lab replay runs/checked-laya-5.jsonl --check-controller
python -m mario_lab replay runs/vision-laya.jsonl --last 8 --out captures/laya-failure
python -m mario_lab compare_actions runs/vision-rules-hold-4.jsonl --decision 176 --horizon 6
python -m unittest discover -s tests
```

The [experiment notebook (Chinese)](docs/experiments.md) includes the commands, dataset splits, search budgets and outcomes for each training phase. The [technical design (Chinese)](docs/technical-design.md) traces the implementations and includes the [architecture](docs/figures/architecture.png) and [data-flow diagram](docs/figures/data-flow.png).

### How reward is calculated

The emulator sums seven contributions on each executed step, clips the result to [−15, +15], then accumulates the clipped values across the held action. Expand the reward breakdown in the decision inspector to see the contributions and clipping adjustment.

| Component | Contribution before clipping |
| --- | --- |
| Progress | +1 per pixel beyond the previous maximum X. A jump of more than five pixels updates the maximum and contributes zero on that step. |
| Time | −1 for each unit lost on the countdown. |
| Score | Positive score change divided by 100. |
| Coins | +5 per coin, including the counter rolling from 99 to 0. |
| Power-up | +5 per level gained or −5 per level lost across small, super and fire Mario. |
| Completion | +50 when the stage first triggers the completion flag. |
| Death | −25 when dying or death is detected. |

### Reproduce a training run

Use the included all-stage archive to train a detector and inspect the resulting epochs and batches. The archive includes RGB images, approximate RAM-derived YOLO labels and split manifests. Use a fresh output name for each run.

```bash
python -m pip install -r requirements/ai.txt
unzip -q datasets/all-stages.zip -d captures/all-stages
python -m mario_lab train_detector data="$PWD/captures/all-stages/dataset.yaml" \
  epochs=4 batch=8 imgsz=256 device=cpu workers=0 name=all-stages-demo
```

The command above starts a new fine-tuning run with the bundled initial weights. For the exact multi-phase experiment, follow the training commands in the experiment notebook. To collect your own data, run the rules controller with RAM annotation and review the generated boxes. Ground segments, partially visible enemies and flags deserve particular attention.

```bash
python -m mario_lab collect_frames --mode rules --ram-labels --out captures --every 6 --steps 1233
python -m mario_lab --help
```

## Repository guide

| Path | Contents |
| --- | --- |
| `mario_lab/simulation/` | NES environment, action execution, audio events, deterministic replay and verification |
| `mario_lab/vision/`, `mario_lab/policies/` | Visual observations, state construction, action selection and stage-specific controllers |
| `mario_lab/training/`, `mario_lab/evaluation/` | Policy fitting, detector training, demonstration search and evaluation |
| `mario_lab/dashboard/`, `web/` | Local HTTP server, replay streams and bilingual browser interface |
| `models/`, `datasets/` | Weights, demonstrations, training metrics, evaluation reports and labeled data |
| `runs/` | Recorded episodes, including the exact inputs behind the four videos above |
| `configs/`, `examples/`, `requirements/`, `tests/` | Dataset configuration, sample decision inputs, dependencies and regression tests |

The emulator soundtrack is reconstructed from NES audio-register events. The browser audio component includes code from JSNES. [Audio component license](web/vendor/jsnes-LICENSE.txt)
