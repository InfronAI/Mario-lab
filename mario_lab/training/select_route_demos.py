"""Fit the visual route controller across opening times, retaining reproducible winning runs."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from mario_lab.experiments.activity import report_progress
from mario_lab.policies.castle_policy import VisualRoutePolicy
from mario_lab.policies.route_models import ROUTE_CADENCE as CADENCE
from mario_lab.policies.route_models import (
    SELECTION_ROOT,
    original_fit,
)
from mario_lab.simulation.game import STAGES, advance, make_env, positive, start_episode
from mario_lab.simulation.summarize_log import wins
from mario_lab.training.train_castle import compile_routes
from mario_lab.training.train_routes import verify_route

FIT_DELAYS = (0, 11, 22, 33, 51, 73, 117, 161)


def measure(model, stage, delays, limit):
    env = make_env(stage)
    episodes = []
    try:
        for delay in delays:
            policy = VisualRoutePolicy(model, stage)
            image, info, opening = start_episode(env, 0, delay)
            peak = opening["max_x"] if opening else info["x_pos"]
            reason = opening and opening["end_reason"]
            for _ in range(limit):
                if reason:
                    break
                action = policy.choose_image(image)["action"]
                image, _, _, _, x, reason = advance(env, action, CADENCE)
                peak = max(peak, x)
            episodes.append({"delay": delay, "reason": reason or "decision_limit", "max_x": peak})
    finally:
        env.close()
    return episodes


def transferred_routes(stage, source, delays, limit):
    # Only the teacher's final button may be held beyond its original finish time.
    actions = [list(pair) for pair in source["actions"]]
    actions[-1][1] += limit - sum(n for _, n in actions)
    routes = []
    for delay in delays:
        if delay == source["delay"]:
            routes.append(source)
            continue
        row = verify_route(
            stage, {"delay": delay, "actions": actions, "x": source["x"], "cleared": True}
        )
        if row["cleared"]:
            row.pop("branch_prediction", None)
            routes.append({**row, "transferred_from_delay": source["delay"], "branches": 0})
    return routes


def select(job):
    stage, output, delays = job
    fit_path, model = original_fit(stage)
    base = json.loads(fit_path.read_text())
    digest = sha256(model.read_bytes()).hexdigest()
    if digest != base["model_sha256"]:
        raise ValueError(f"Original checkpoint differs from report for {stage}")
    demos = [r for r in base["routes"] if r["cleared"]]
    if not {r["delay"] for r in base["routes"]} <= set(delays):
        raise ValueError(f"Include the original training openings of {stage}")
    dest = output / stage
    cfg = {
        "stage": stage,
        "method": "demo-selection",
        "train_delays": list(delays),
        "limit": base["limit"],
        "cadence": CADENCE,
        "source_sha256": digest,
    }
    if dest.exists():
        saved = json.loads((dest / "fit.json").read_text())
        if any(saved[k] != v for k, v in cfg.items()) or (dest / "visual.npz").is_file() != bool(
            saved["model_sha256"]
        ):
            raise ValueError(f"Existing selection in {dest} differs; use a new output folder")
        if (
            saved["model_sha256"]
            and sha256((dest / "visual.npz").read_bytes()).hexdigest() != saved["model_sha256"]
        ):
            raise ValueError(f"Corrupt checkpoint in {dest}")
        return saved
    base_episodes = measure(model, stage, delays, base["limit"])
    base_wins = wins(base_episodes)
    trials = []
    best_rank = (len(base_wins), 0)
    best_routes = []
    best_digest = None
    with TemporaryDirectory(dir=output) as tmp:
        staging = Path(tmp) / stage
        staging.mkdir()
        scratch = Path(tmp) / "candidate.npz"

        def trial(routes, origin):
            nonlocal best_rank, best_routes, best_digest
            candidate_digest = compile_routes({"stage": stage, "routes": routes}, scratch)
            episodes = measure(scratch, stage, delays, base["limit"])
            cleared = wins(episodes)
            rank = (len(cleared), -len(routes))
            trials.append(
                {
                    "origin": origin,
                    "demonstrations": [r["delay"] for r in routes],
                    "model_sha256": candidate_digest,
                    "episodes": episodes,
                }
            )
            if base_wins < cleared and rank > best_rank:
                best_rank, best_routes, best_digest = rank, routes, candidate_digest
                scratch.replace(staging / "visual.npz")

        if len(base_wins) < len(delays):
            for route in demos:
                if len(demos) > 1:
                    trial([route], route["delay"])
            # Matching one reference already covers every fitting start in some stages.
            if best_rank[0] < len(delays):
                seen_paths = set()
                for route in demos:
                    path = tuple(tuple(pair) for pair in route["actions"])
                    if path in seen_paths:
                        continue
                    seen_paths.add(path)
                    variants = transferred_routes(stage, route, delays, base["limit"])
                    if len(variants) > 1:
                        trial(variants, route["delay"])
        result = {
            **cfg,
            "baseline": base_episodes,
            "trials": trials,
            "routes": best_routes,
            "model_sha256": best_digest,
        }
        (staging / "fit.json").write_text(json.dumps(result, indent=2) + "\n")
        staging.rename(dest)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stages", choices=STAGES, nargs="+", default=list(STAGES))
    p.add_argument("--delays", type=int, nargs="+", default=list(FIT_DELAYS))
    p.add_argument("--workers", type=positive, default=5)
    p.add_argument("--output", type=Path, default=SELECTION_ROOT)
    args = p.parse_args()
    if (
        len(set(args.delays)) != len(args.delays)
        or min(args.delays) < 0
        or len(set(args.stages)) != len(args.stages)
    ):
        p.error("Use distinct stages and distinct nonnegative opening delays")
    args.output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(select, [(s, args.output, args.delays) for s in args.stages]):
            original = len(wins(result["baseline"]))
            best = next(
                (
                    len(wins(t["episodes"]))
                    for t in result["trials"]
                    if t["model_sha256"] == result["model_sha256"]
                ),
                original,
            )
            report_progress(result["stage"], original, "->", best, flush=True)


if __name__ == "__main__":
    main()
