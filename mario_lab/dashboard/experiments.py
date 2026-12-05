"""Read one experiment phase at a time, retaining the trial and opening behind each result."""

import json

from mario_lab.dashboard.reports import stage_replays
from mario_lab.dashboard.training import training_data, training_runs
from mario_lab.paths import PROJECT_ROOT


def read(path):
    return json.loads(path.read_bytes())


def table(name, columns, rows):
    return {"name": name, "columns": columns.split("|"), "rows": list(rows)}


def result(metrics, tables, sources, comparisons=()):
    return {"metrics": metrics, "tables": tables, "sources": sources, "comparisons": comparisons}


def fraction(wins, count):
    return f"{wins:,} / {count:,}"


def details(label, data):
    return {"label": label, "details": data}


def replay_cell(ep):
    return {"label": ep["reason"], "episode": ep.get("log")}


def episode_row(stage, group, delay, ep):
    return [
        stage,
        group,
        delay,
        replay_cell(ep),
        ep["max_x"],
        ep.get("frames"),
        ep.get("checked_images"),
    ]


EP_COLUMNS = "关卡|分组|等待步数|结局|最远 X|游戏步|核对画面"


def baseline(episodes):
    records = [r for r in stage_replays(episodes)["1-1"] if r["policy"] in ("rules", "random", "laya")]
    rows = []
    for r in records:
        with episodes[r["name"]].open() as stream:
            header = json.loads(stream.readline())
        rows.append(
            [
                "1-1",
                r["policy"],
                r["perception"],
                header.get("frames_per_action"),
                r["delay"],
                {"label": r["outcome"], "episode": r["name"]},
                r["x"],
                r["name"],
            ]
        )
    return result(
        {"已记录回合": len(rows), "通关回合": sum(r["outcome"] == "flag_get" for r in records)},
        [table("基线回合", "关卡|策略|感知|每次按键步数|等待步数|结局|终局 X|回放文件", rows)],
        ["runs/*.jsonl"],
    )


def policies(root):
    fit = read(root / "stage-policies.json")
    rows, held = [], []
    rounds = (("trials", "初始搜索"), ("refinement", "策略切换"), ("pipe_trials", "管口搜索"))
    training_count = 0
    for stage, row in fit["stages"].items():
        for key, name in rounds:
            for i, trial in enumerate(row.get(key, []), 1):
                eps = trial["episodes"]
                training_count += len(eps)
                rows.append(
                    [
                        stage,
                        name,
                        i,
                        trial["params"]["mode"],
                        fraction(sum(e["reason"] == "flag_get" for e in eps), len(eps)),
                        min(e["max_x"] for e in eps),
                        details("参数与开局", trial),
                    ]
                )
    coverage = read(root / "all-stages-evaluation.json")
    for stage, row in coverage["stages"].items():
        held.extend(episode_row(stage, "RAM 保留开局", e["delay"], e) for e in row["evaluation"])
        if row.get("vision"):
            e = row["vision"]
            held.append(episode_row(stage, "原版 YOLO", e["delay"], e))
    return result(
        {"候选参数组": len(rows), "训练回合": training_count, "评测回合": len(held)},
        [
            table("候选训练", "关卡|搜索轮次|候选编号|模式|通关 / 回合|最差开局 X|记录", rows),
            table("RAM 与视觉评测", EP_COLUMNS, held),
        ],
        ["models/stage-policies.json", "models/all-stages-evaluation.json"],
    )


def detector(root, runs):
    report = read(root / "all-stages-evaluation.json")
    rows = [
        [
            stage,
            r["train_images"],
            r["val_images"],
            r["detection"]["truth"],
            r["detection"]["matched"],
            r["precision"],
            r["recall"],
        ]
        for stage, r in report["stages"].items()
    ]
    history = []
    for name, directory in runs.items():
        data = training_data(directory)
        last = data["epochs"][-1] if data["epochs"] else {}
        history.append(
            [
                {"label": name, "training": name},
                len(data["epochs"]),
                (data["batches"] or {}).get("last"),
                data["params"].get("optimizer"),
                last.get("metrics/mAP50(B)"),
                last.get("metrics/mAP50-95(B)"),
            ]
        )
    return result(
        {
            "训练图像": sum(r[1] for r in rows),
            "验证图像": sum(r[2] for r in rows),
            "检测置信度": report["confidence"],
            "匹配 IoU": report["iou"],
        },
        [
            table("检测器训练", "训练记录|已记录轮次|已记录批次|优化器|mAP50|mAP50–95", history),
            table("逐关验证", "关卡|训练图像|验证图像|真实目标|匹配目标|精确率|召回率", rows),
        ],
        ["models/all-stages-evaluation.json", "args.yaml · results.csv · batches.sqlite3"],
    )


def geometry(root):
    report = read(root / "rgb-geometry-evaluation.json")
    samples = report["training_observations"]
    rows, comparisons = [], []
    for delay in report["delays"]:
        paired = [
            (stage, p)
            for stage, pairs in report["stages"].items()
            for p in pairs
            if p["delay"] == delay
        ]
        for key, name in (("baseline", "原版 YOLO"), ("geometry", "RGB 校正")):
            comparisons.append([name, delay, sum(p[key]["flag_get"] for _, p in paired), len(paired)])
            rows.extend(episode_row(stage, name, delay, p[key]) for stage, p in paired)
    return result(
        {"模板训练观测": sum(samples.values()), "训练关卡": len(samples), "配对评测回合": len(rows)},
        [
            table("视觉对照", EP_COLUMNS, rows),
            table(
                "模板训练",
                "关卡|训练观测|训练等待步数",
                ([s, n, report["train_delays"]] for s, n in samples.items()),
            ),
        ],
        ["models/rgb-geometry-evaluation.json"],
        comparisons,
    )


def routes(root, folder):
    report = read(root / folder / "evaluation.json")
    search, episodes, fit_search = [], [], []
    outcomes = {"训练开局": [], "独立开局": []}
    for stage, r in report["stages"].items():
        for e in r["search"]:
            search.append(
                [
                    stage,
                    r.get("method", "route-search"),
                    e["delay"],
                    e["branches"],
                    e["x"],
                    e["cleared"],
                    r.get("width"),
                    r.get("limit"),
                ]
            )
        for e in r.get("episodes", []):
            group = "训练开局" if e["training"] else "独立开局"
            outcomes[group].append(e["flag_get"])
            episodes.append(episode_row(stage, group, e["delay"], e))
        for path in [root / folder / stage / "fit.json", root / folder / stage / "focused/fit.json"]:
            if path.is_file():
                fit = read(path)
                for e in fit["routes"]:
                    fit_search.append(
                        [
                            stage,
                            fit.get("method", "route-search"),
                            e["delay"],
                            e["cleared"],
                            details("搜索记录", e),
                        ]
                    )
    return result(
        {
            "搜索关卡": len(report["stages"]),
            "找到示范的关卡": sum(
                any(e["cleared"] for e in r["search"]) for r in report["stages"].values()
            ),
            "报告中的搜索分支": sum(r[3] for r in search),
            "评测回合": len(episodes),
        },
        [
            table("路线搜索", "关卡|方法|等待步数|分支数|最远 X|可复现通关|搜索宽度|决策上限", search),
            table("路线评测", EP_COLUMNS, episodes),
            table("分轮搜索记录", "关卡|方法|等待步数|可复现通关|记录", fit_search),
        ],
        [f"models/{folder}/evaluation.json", f"models/{folder}/*/fit.json"],
        [["路线模仿", group, sum(flags), len(flags)] for group, flags in outcomes.items() if flags],
    )


def castle(root):
    report = read(root / "castle-evaluation.json")
    stage = report["stage"]
    fits = report["training"]
    rows = []
    comparisons = []
    for training, name in ((True, "训练开局"), (False, "独立开局")):
        samples = [e for e in report["results"] if e["training"] == training]
        for key, policy in (("baseline", "逐关策略"), ("castle", "城堡路线模仿")):
            comparisons.append([policy, name, sum(e[key]["flag_get"] for e in samples), len(samples)])
            rows.extend(episode_row(stage, name + " · " + policy, e["delay"], e[key]) for e in samples)
    return result(
        {
            "搜索分支": sum(e["branches"] for e in fits),
            "每房间搜索上限": report["budget_per_room"],
            "决策上限": report["limit"],
        },
        [
            table("城堡评测", EP_COLUMNS, rows),
            table(
                "房间搜索",
                "关卡|等待步数|分支数|可复现通关|房间轨迹",
                (
                    [stage, e["delay"], e["branches"], e["cleared"], details("搜索记录", e)]
                    for e in fits
                ),
            ),
        ],
        ["models/castle-evaluation.json", "models/castle-routes.json"],
        comparisons,
    )


def selection(root):
    folder = root / "stage-route-selection"
    report = read(folder / "evaluation.json")
    reference = root / "stage-routes" / "evaluation.json"
    previous = set(read(reference)["heldout"]) if reference.is_file() else None
    phases = ("筛选开局", "既有独立开局", "新增独立开局")
    totals = {p: [0, 0, 0] for p in phases}
    rows, trials = [], []
    for stage, r in report["stages"].items():
        t = totals[phases[0]]
        t[0] += r["baseline_fit_wins"]
        t[1] += r["fit_wins"]
        t[2] += len(r["fit_delays"])
        for e in r["results"]:
            group = (
                "独立开局" if previous is None else (phases[1] if e["delay"] in previous else phases[2])
            )
            b, c = e["baseline"], e["current"]
            t = totals.setdefault(group, [0, 0, 0])
            t[0] += b["flag_get"]
            t[1] += c["flag_get"]
            t[2] += 1
            rows.append(
                [
                    stage,
                    group,
                    e["delay"],
                    replay_cell(b),
                    b["max_x"],
                    replay_cell(c),
                    c["max_x"],
                    r["selected"],
                ]
            )
        path = folder / stage / "fit.json"
        if path.is_file():
            fit = read(path)
            candidates = [("原路线", fit["baseline"], None)] + [
                (e["demonstrations"], e["episodes"], e["model_sha256"]) for e in fit["trials"]
            ]
            for demos, eps, digest in candidates:
                trials.append(
                    [
                        stage,
                        demos,
                        fraction(sum(e["reason"] == "flag_get" for e in eps), len(eps)),
                        (r["selected"] and digest == r["model_sha256"])
                        if digest
                        else not r["selected"],
                        details("各开局结果", eps),
                    ]
                )
    bars = [
        [policy, p, v[i], v[2]]
        for p, v in totals.items()
        if v[2]
        for i, policy in enumerate(("原路线", "筛选后"))
    ]
    return result(
        {
            "参与筛选的关卡": len(report["stages"]),
            "更新策略的关卡": sum(r["selected"] for r in report["stages"].values()),
            "独立开局对照组数": len(rows),
        },
        [
            table(
                "独立开局对照",
                "关卡|分组|等待步数|原路线结局|原路线 X|筛选后结局|筛选后 X|更新策略",
                rows,
            ),
            table("示范候选", "关卡|示范开局|通关 / 回合|采用|记录", trials),
        ],
        ["models/stage-route-selection/evaluation.json", "models/stage-route-selection/*/fit.json"],
        bars,
    )


def experiment(phase, server):
    root = PROJECT_ROOT / "models"
    if phase == "baseline":
        return baseline(server.episodes())
    if phase == "detector":
        return detector(root, training_runs(server.roots))
    if phase in ("routes", "refined"):
        return routes(root, "stage-routes" if phase == "routes" else "stage-routes-refined")
    return {"policy": policies, "geometry": geometry, "castle": castle, "selection": selection}[phase](
        root
    )
