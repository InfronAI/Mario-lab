"""Search equal-length controller prefixes from NES snapshots, retaining distinct movement states."""

import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

from mario_lab.experiments.activity import report_progress
from mario_lab.policies.route_models import REFINED_ROOT, ROUTE_ROOT
from mario_lab.policies.route_models import ROUTE_CADENCE as CADENCE
from mario_lab.simulation.game import (
    PAD_ACTIONS,
    STAGES,
    advance,
    make_env,
    positive,
    start_episode,
)
from mario_lab.training.train_castle import encode, restore, snapshot
from mario_lab.training.train_routes import save_fit, verify_route

RUN, JUMP = "right_run", "right_run_jump"
PATTERNS = (
    (RUN,) * 4,
    (JUMP,) * 4,
    (RUN, JUMP, JUMP, JUMP),
    (JUMP, JUMP, RUN, RUN),
    ("right",) * 4,
    ("no_op",) * 4,
    ("left",) * 4,
)
WATER = {"2-2", "7-2"}
PIPE_EXITS = WATER | {"1-2", "4-2"}
PLATFORMS = {"1-3", "3-3", "4-3", "5-3", "6-3"}
# Page and grounded Y checks from SMB's LoopCmdPageNumber / LoopCmdYPosition tables.
MAZE_HEIGHTS = {
    "4-4": {5: 64, 9: 176},
    "7-4": {4: 176, 5: 128, 6: 64, 8: 64, 9: 128, 10: 64},
}


# Resume before the obstacle seen in the first search. The maze prefixes stop after
# the first valid passage. The remaining decisions still run from a real reset.
RESUME_X = {"1-2": 670, "4-2": 1900, "4-3": 375, "6-3": 880, "4-4": 1150, "7-4": 1370, "8-1": 5300}


def castle_lower_passage(env, path, limit):
    # At the middle platform, turn back into the one-tile opening. After dropping,
    # run beneath the overhang until the game's second height check has passed.
    ram = env.unwrapped.ram
    for action, max_steps in (("left", 38), (RUN, 100)):
        for _ in range(min(max_steps, limit - len(path))):
            _, info, _, _, _, end = advance(env, action, CADENCE)
            path.append(PAD_ACTIONS.index(action))
            if end:
                return None
            if action == "left" and ram[0xCE] >= 164:
                break
            if action == RUN and 2110 <= info["x_pos"] < 32768:
                return bytes(path), info
        else:
            return None
    return None


def warm_start(stage, env, delay, baseline, limit, focused):
    _, info, opening = start_episode(env, 0, delay)
    if opening and opening["end_reason"]:
        raise ValueError("Opening ended before the search")
    start_x = RESUME_X.get(stage)
    if not start_x or not baseline:
        return b"", info
    path = bytearray()
    for action, count in baseline["actions"]:
        for _ in range(count):
            _, info, _, _, _, end = advance(env, action, CADENCE)
            path.append(PAD_ACTIONS.index(action))
            if end or len(path) >= limit:
                break
            if focused and stage == "4-4":
                ram = env.unwrapped.ram
                if 1550 <= info["x_pos"] < 1650 and ram[0xCE] == 128 and ram[0x1D] == 0:
                    corridor = castle_lower_passage(env, path, limit)
                    if corridor:
                        return corridor
                    _, info, _ = start_episode(env, 0, delay)
                    return b"", info
            elif start_x <= info["x_pos"] < 32768:
                return bytes(path), info
        if end or len(path) >= limit:
            break
    _, info, _ = start_episode(env, 0, delay)
    return b"", info


def position_score(stage, x, y, grounded, outside, focused=False):
    if focused and stage == "4-2" and not outside:
        if 2780 <= x < 2914:
            return x - max(0, y - 70) * 2.5
        if 2914 <= x < 3050:
            return 3100 - abs(x - 3005) * 1.8 - abs(y - 128) * 1.2
    score = x + outside * 10000
    if stage in WATER and not outside:
        score -= max(0, y - 95) * 1.15
    elif stage not in WATER:
        score -= max(0, y - 176) * 2.6
    if stage in PLATFORMS:
        score += 24 * grounded - max(-30, y - 80) * 0.95
    if stage == "1-2" and 750 < x < 1150 and not outside:
        score -= max(0, 176 - y) * 2.8
    if stage == "4-2" and x > 2440 and not outside:
        score -= max(0, 100 - y) * 3.5
    if stage == "8-1" and 5670 < x < 5990:
        score += 30 * grounded - max(0, y - 75) * 1.2
    for page, wanted in MAZE_HEIGHTS.get(stage, {}).items():
        distance = (page - 1) * 256 + 37 - x
        if -3 <= distance <= 300:
            score += 28 * (grounded and y == wanted) - abs(y - wanted) * 2.5
            break
    return score


def next_layer(candidates, width, diverse):
    ranked = sorted(candidates.values(), key=lambda item: item[0], reverse=True)
    if diverse:
        # Keep alternative takeoff points and platform elevations in the beam.
        buckets = {}
        for key, item in candidates.items():
            bucket = (key[0], key[1] // 2, key[2] // 2, key[3])
            if bucket not in buckets or item[0] > buckets[bucket][0]:
                buckets[bucket] = item
        leaders = sorted(buckets.values(), key=lambda item: item[0], reverse=True)[:width]
        used = {item[2] for item in leaders}
        ranked = leaders + [item for item in ranked if item[2] not in used]
    return [(state, path) for _, state, path in ranked[:width]]


def beam_opening(stage, delay, width, limit, seed, baseline=None, *, focused=False):
    rng = random.Random(seed)
    env = make_env(stage)
    ram = env.unwrapped.ram
    patterns = (*PATTERNS, (RUN, RUN, RUN, JUMP)) if stage in WATER else PATTERNS
    stride = 3 if stage in RESUME_X else 4
    if stride == 3:
        patterns = (
            (RUN,) * 3,
            (JUMP,) * 3,
            (RUN, JUMP, JUMP),
            (JUMP, RUN, RUN),
            (RUN, RUN, JUMP),
            ("right",) * 3,
            ("right_jump",) * 3,
            ("no_op",) * 3,
            ("left",) * 3,
        )
    world, level = map(int, stage.split("-"))
    branches = 0
    expanded = 0
    try:
        prefix, info = warm_start(stage, env, delay, baseline, limit, focused)
        layer = [(snapshot(env), prefix)]
        best, best_path = (0, info["x_pos"]), prefix
        for tick in range(len(prefix), limit, stride):
            candidates = {}
            for state, path in layer:
                expanded += 1
                for pattern in patterns:
                    restore(env, state)
                    branch = path
                    for action in pattern[: limit - tick]:
                        _, info, _, _, _, end = advance(env, action, CADENCE)
                        branch += bytes((PAD_ACTIONS.index(action),))
                        if end:
                            break
                    branches += 1
                    x = info["x_pos"]
                    if (info["world"], info["stage"]) != (world, level):
                        continue
                    if end == "flag_get":
                        return {
                            "delay": delay,
                            "x": x,
                            "cleared": True,
                            "actions": encode(branch),
                            "branches": branches,
                            "nodes": expanded,
                            "warmup_decisions": len(prefix),
                        }
                    if end or x > 32767:
                        continue
                    # The exit pipe in water and underground levels leads back to the outdoor flag.
                    outside = int(stage in PIPE_EXITS and ram[0x74E] == 1)
                    if stage == "7-4" and ram[0x6D9] != ram[0x6DA]:
                        continue
                    if (outside, x) > best:
                        best, best_path = (outside, x), branch
                    y = int(ram[0xCE]) + (int(ram[0xB5]) - 1) * 256
                    grounded = bool(ram[0x1D] == 0)
                    score = position_score(stage, x, y, grounded, outside, focused)
                    score += rng.uniform(0, 24)
                    speed = int(ram[0x57])
                    if speed >= 128:
                        speed -= 256
                    key = (
                        outside,
                        x // 20,
                        y // 14,
                        grounded,
                        int(ram[0x9F]),
                        max(-1, speed // 16),
                        action == JUMP,
                    )
                    if key not in candidates or score > candidates[key][0]:
                        candidates[key] = (score, snapshot(env), branch)
            if not candidates:
                break
            layer = next_layer(candidates, width, stage in RESUME_X)
        return {
            "delay": delay,
            "x": best[1],
            "cleared": False,
            "actions": encode(best_path),
            "branches": branches,
            "nodes": expanded,
            "warmup_decisions": len(prefix),
        }
    finally:
        env.close()


def refine_stage(job):
    stage, baseline_root, output, delays, width, limit, seed, focused = job
    source = baseline_root / stage / "fit.json"
    prior = json.loads(source.read_text())
    if prior["model_sha256"]:
        raise ValueError(f"{stage} already has winning demonstrations in the first search")
    cfg = {
        "stage": stage,
        "method": "beam",
        "cadence": CADENCE,
        "limit": limit,
        "width": width,
        "train_delays": delays,
        "search_seed": seed,
        "base_fit_sha256": sha256(source.read_bytes()).hexdigest(),
    }
    folder = output / stage
    if focused:
        first_fit = folder / "fit.json"
        if stage not in ("4-2", "4-4") or json.loads(first_fit.read_text())["model_sha256"]:
            raise ValueError("Focused search applies to unresolved 4-2 and 4-4 passages")
        cfg.update(
            method="beam-focused", previous_fit_sha256=sha256(first_fit.read_bytes()).hexdigest()
        )
        folder = folder / "focused"
    if folder.is_dir():
        saved = json.loads((folder / "fit.json").read_text())
        if any(saved.get(k) != v for k, v in cfg.items()):
            raise ValueError(f"{folder} was trained with different settings")
        if (
            saved["model_sha256"]
            and sha256((folder / "visual.npz").read_bytes()).hexdigest() != saved["model_sha256"]
        ):
            raise ValueError(f"Corrupted checkpoint in {folder}")
        return stage, [r["cleared"] for r in saved["routes"]]
    routes = []
    for delay in delays:
        route = None
        for demo in [] if focused else routes:
            if demo["cleared"]:
                candidate = verify_route(
                    stage,
                    {
                        "delay": delay,
                        "cleared": True,
                        "x": demo["x"],
                        "actions": demo["actions"],
                        "branches": 0,
                        "nodes": 0,
                    },
                )
                if candidate["cleared"]:
                    route = {**candidate, "transferred_from_delay": demo["delay"]}
                    break
        if route is None:
            base = next((r for r in prior["routes"] if r["delay"] == delay), None)
            route = verify_route(
                stage, beam_opening(stage, delay, width, limit, seed, base, focused=focused)
            )
        routes.append(route)
        report_progress(stage, delay, route["cleared"], route["x"], route["branches"], flush=True)
    save_fit(folder, {**cfg, "routes": routes, "model_sha256": None})
    return stage, [r["cleared"] for r in routes]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stages", choices=STAGES, nargs="+")
    parser.add_argument("--focus", action="store_true", help="Train the unresolved world 4 passages")
    parser.add_argument("--baseline", type=Path, default=ROUTE_ROOT)
    parser.add_argument("--output", type=Path, default=REFINED_ROOT)
    parser.add_argument("--width", type=positive, default=8)
    parser.add_argument("--limit", type=positive, default=640)
    parser.add_argument("--delays", type=int, nargs="+", default=[0, 11])
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--workers", type=positive, default=5)
    args = parser.parse_args()
    stages = args.stages or [
        p.parent.name
        for p in sorted(args.baseline.glob("*/fit.json"))
        if not json.loads(p.read_text())["model_sha256"]
    ]
    if args.focus and not args.stages:
        stages = [
            s
            for s in ("4-2", "4-4")
            if (args.output / s / "fit.json").is_file()
            and not json.loads((args.output / s / "fit.json").read_text())["model_sha256"]
        ]
    if (
        len(set(stages)) != len(stages)
        or min(args.delays) < 0
        or len(set(args.delays)) != len(args.delays)
    ):
        parser.error("Use distinct stages and distinct nonnegative training delays")
    args.output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.workers) as pool:
        list(
            pool.map(
                refine_stage,
                [
                    (
                        s,
                        args.baseline,
                        args.output,
                        args.delays,
                        args.width,
                        args.limit,
                        args.seed,
                        args.focus,
                    )
                    for s in stages
                ],
            )
        )


if __name__ == "__main__":
    main()
