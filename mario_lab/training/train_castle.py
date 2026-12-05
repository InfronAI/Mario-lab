"""Train an 8-4 action route by branching from NES snapshots at five-step decision boundaries."""

import argparse
import heapq
import json
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from itertools import count, groupby
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from mario_lab.experiments.activity import report_progress
from mario_lab.policies.castle_policy import scene
from mario_lab.policies.route_models import CASTLE_ROUTES as ROUTES
from mario_lab.policies.route_models import MODEL
from mario_lab.policies.route_models import ROUTE_CADENCE as CADENCE
from mario_lab.policies.stage_policy import REPORT as STAGE_POLICIES
from mario_lab.policies.stage_policy import StagePolicy
from mario_lab.simulation.game import CASTLE_STAGE as STAGE
from mario_lab.simulation.game import (
    PAD_ACTIONS,
    advance,
    make_env,
    positive,
    section,  # noqa: F401  (legacy train_castle import)
    stage_section,
    start_episode,
)
from mario_lab.vision.perception import ram_boxes
from mario_lab.vision.state_builder import build_state

# Native snapshots contain the console. The Python SMB reward counters and Gym's time
# limit live outside it and must travel with the console for a branch to be repeatable.
REWARD_FIELDS = (
    "_time_last",
    "_x_position_max",
    "_score_last",
    "_coins_last",
    "_status_last",
    "_completion_rewarded",
    "_last_reward_components",
    "_last_reward_unclipped",
    "_last_reward_clipped",
)


def snapshot(env):
    game = env.unwrapped
    return game.dump_state(), tuple(getattr(game, k) for k in REWARD_FIELDS), env.env._elapsed_steps


def restore(env, saved):
    native, counters, elapsed = saved
    game = env.unwrapped
    game.load_state(native)
    for key, value in zip(REWARD_FIELDS, counters, strict=True):
        setattr(game, key, value)
    env.env._elapsed_steps = elapsed


def tile_at(ram, column, row):
    page, offset = divmod(column % 32, 16)
    return int(ram[0x500 + page * 208 + row * 16 + offset])


def priority(room, info, ram):
    """Shape the training reward around the three pipe mouths and the hidden step in room two."""
    x, feet = info["x_pos"], int(ram[0x4AF])
    if room >= 3:
        return x
    goal, top = ((1304, 128), (2440, 96), (3656, 128))[room]
    direct = goal - abs(x - goal) * 1.1 - max(0, feet - top) * 1.4
    if room != 1 or not 2250 < x < 2690 or tile_at(ram, 150, 7) == 0x5F:
        return direct
    # Once revealed, the block at world X=2400 is the foothold under the elevated pipe.
    if feet <= 100 and x > 2404:
        return 3000 - abs(x - goal) * 2 - abs(feet - top) * 0.3
    if ram[0x1D] == 0 and feet == 144 and 2385 < x < 2420:
        return 2930 - abs(x - 2402) * 0.3
    if feet <= 148 and 2335 < x < 2480:
        return 2850 - abs(x - goal) * 1.4 - max(0, feet - top) * 1.5
    return 2700 - abs(x - 2364) * 1.4 - max(0, feet - 144) * 0.9


def moves(room, x, stage=STAGE):
    yield from (
        ("right_run", 1),
        ("right_run", 3),
        ("right_run", 7),
        ("right_run_jump", 1),
        ("right_run_jump", 3),
        ("right_run_jump", 8),
    )
    if stage != STAGE:
        if stage in ("2-2", "7-2"):
            yield from (("right_run_jump", 2), ("right_run", 2))
        return
    if room < 3 and abs(x - (1304, 2440, 3656)[room]) <= 125:
        yield from (("down", 2), ("down", 9), ("right", 2), ("left", 3), ("no_op", 5))
    if room == 1 and 2280 < x < 2510:
        yield from (("left", 2), ("left", 6), ("no_op", 7), ("right", 3))
    if room == 3:
        yield from (("right_run_jump", 2), ("right_run", 2))


@dataclass
class Node:
    state: tuple
    path: bytes
    info: dict


def encode(path):
    return [[PAD_ACTIONS[k], sum(1 for _ in group)] for k, group in groupby(path)]


def fit_opening(job, stage=STAGE):
    delay, budget, limit, seed = job
    rng = random.Random(seed)
    env = make_env(stage)
    sequence = count()
    ram = env.unwrapped.ram
    expanded, branches = Counter(), 0
    heap, seen = [], {}
    best = (0, -1)
    best_path = b""

    def offer(node, room):
        distance = priority(room, node.info, ram) if stage == STAGE else node.info["x_pos"]
        value = distance - len(node.path) * 0.25
        heapq.heappush(heap, (-value + rng.uniform(0, 24), next(sequence), node))

    try:
        image, info, opening = start_episode(env, 0, delay)
        if opening and opening["end_reason"]:
            raise ValueError("Opening ended before the search")
        offer(Node(snapshot(env), b"", info), 0)
        teacher = StagePolicy.load(stage)
        observation, action, path = None, "no_op", b""
        for tick in range(limit):
            boxes = ram_boxes(image, info, ram)
            observation = build_state(
                boxes,
                256,
                observation,
                CADENCE if tick else 0,
                action,
                CADENCE,
                pipe_entry=teacher.pipe_entry,
            )
            if observation is None:
                break
            action = teacher.choose(observation)["action"]
            path += bytes([PAD_ACTIONS.index(action)])
            image, info, _, _, _, end = advance(env, action, CADENCE)
            if stage != STAGE:
                progress = (5 if end == "flag_get" else stage_section(stage, info, ram), info["x_pos"])
                if progress > best:
                    best, best_path = progress, path
                if end == "flag_get":
                    heap.clear()
            if end:
                break
            if tick % 2 == 0:
                offer(Node(snapshot(env), path, info), stage_section(stage, info, ram))
        room = 0
        while heap and expanded[room] < budget:
            _, _, node = heapq.heappop(heap)
            expanded[room] += 1
            for action, requested in moves(room, node.info["x_pos"], stage):
                holds = min(requested, limit - len(node.path))
                if not holds:
                    continue
                restore(env, node.state)
                _, info, _, steps, _, end = advance(env, action, CADENCE * holds)
                branches += 1
                path = node.path + bytes([PAD_ACTIONS.index(action)]) * (
                    (steps + CADENCE - 1) // CADENCE
                )
                next_room = stage_section(stage, info, ram)
                cleared = end == "flag_get"
                progress = (5 if cleared else next_room, info["x_pos"])
                if progress > best:
                    best, best_path = progress, path
                if cleared:
                    heap.clear()
                    break
                if end or len(path) >= limit or next_room < room:
                    continue
                if next_room > room:
                    report_progress(
                        f"delay {delay}, room {next_room + 1}, decision {len(path)}, branches {branches}",
                        flush=True,
                    )
                    room = next_room
                    heap.clear()
                    seen.clear()
                    offer(Node(snapshot(env), path, info), room)
                    break
                key = (
                    info["x_pos"] // 8,
                    info["y_pixel"] // 8,
                    int(ram[0x57]) // 8,
                    int(ram[0x9F]),
                    int(ram[0x1D]),
                    action,
                    info["player_state"],
                    tile_at(ram, 150, 7) if stage == STAGE and room == 1 else 0,
                )
                if seen.get(key, limit + 1) > len(path):
                    seen[key] = len(path)
                    offer(Node(snapshot(env), path, info), room)
            if len(heap) > 160:
                heap = heapq.nsmallest(115, heap)
                heapq.heapify(heap)
        return {
            "delay": delay,
            "expanded": dict(expanded),
            "branches": branches,
            "cleared": best[0] == 5,
            "section": min(4, best[0]),
            "x": best[1],
            "actions": encode(best_path),
        }
    finally:
        env.close()


def compile_routes(report, target):
    """Re-run each route from reset; only verified wins supply RGB/action pairs."""
    stage = report["stage"]
    env = make_env(stage)
    delays, frames, actions, offsets = [], [], [], [0]
    try:
        for route in report["routes"]:
            image, info, _ = start_episode(env, 0, route["delay"])
            ending = None
            room = 0
            visits = []
            route_frames, route_actions = [], []
            decisions = 0
            for action, count in route["actions"]:
                for _ in range(count):
                    if ending:
                        raise ValueError("Route contains inputs after the terminal event")
                    if route["cleared"]:
                        route_frames.append(scene(image))
                        route_actions.append(PAD_ACTIONS.index(action))
                    image, info, _, _, _, ending = advance(env, action, CADENCE)
                    decisions += 1
                    current = stage_section(stage, info, env.unwrapped.ram)
                    if current != room:
                        visits.append({"decision": decisions, "room": current, "x": info["x_pos"]})
                        room = current
            if info["x_pos"] != route["x"] or (ending == "flag_get") != route["cleared"]:
                raise ValueError("Fresh NES run differs from the training branch")
            route["decisions"] = decisions
            route["transitions"] = visits
            if route["cleared"]:
                delays.append(route["delay"])
                frames.extend(route_frames)
                actions.extend(route_actions)
                offsets.append(len(frames))
    finally:
        env.close()
    if not frames:
        raise ValueError("Search found no winning demonstration; visual model cannot be fitted")
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as f:
        np.savez_compressed(
            f,
            **({"stage": stage} if stage != STAGE else {}),
            version=1,
            cadence=CADENCE,
            buttons=PAD_ACTIONS,
            delays=delays,
            offsets=offsets,
            scenes=np.stack(frames),
            actions=np.array(actions, np.uint8),
        )
    Path(f.name).replace(target)
    return sha256(target.read_bytes()).hexdigest()


def fit(args):
    if len(set(args.delays)) != len(args.delays) or min(args.delays) < 0:
        raise ValueError("Training delays must be distinct nonnegative integers")
    jobs = [(d, args.budget, args.limit, args.seed) for d in args.delays]
    with ProcessPoolExecutor(args.workers) as pool:
        routes = []
        for route in pool.map(fit_opening, jobs):
            routes.append(route)
            report_progress({k: v for k, v in route.items() if k != "actions"}, flush=True)
    report = {
        "stage": STAGE,
        "cadence": CADENCE,
        "limit": args.limit,
        "budget_per_room": args.budget,
        "search_seed": args.seed,
        "routes": routes,
    }
    report["base_policy_sha256"] = sha256(STAGE_POLICIES.read_bytes()).hexdigest()
    report["model_sha256"] = compile_routes(report, args.model_out)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=args.output.parent, delete=False) as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    Path(f.name).replace(args.output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--delays", type=int, nargs="+", default=[0, 11, 22, 33])
    p.add_argument("--budget", type=positive, default=1600)
    p.add_argument("--limit", type=positive, default=800)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--workers", type=positive, default=2)
    p.add_argument("--model-out", type=Path, default=MODEL)
    p.add_argument("--output", type=Path, default=ROUTES)
    fit(p.parse_args())


if __name__ == "__main__":
    main()
