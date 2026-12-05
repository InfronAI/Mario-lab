"""Search stage-specific routes and compile verified winning trajectories into RGB exemplars."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from mario_lab.experiments.activity import report_progress
from mario_lab.policies.route_models import ROUTE_CADENCE as CADENCE
from mario_lab.policies.route_models import ROUTE_ROOT
from mario_lab.policies.stage_policy import REPORT
from mario_lab.simulation.game import (
    STAGES,
    advance,
    make_env,
    positive,
    stage_section,
    start_episode,
)
from mario_lab.training.train_castle import compile_routes, fit_opening


def verify_route(stage, route):
    """Score only the portion reproducible from a fresh NES reset."""
    env = make_env(stage)
    verified = []
    reason = None
    try:
        _, info, _ = start_episode(env, 0, route["delay"])
        for action, holds in route["actions"]:
            executed = 0
            for _ in range(holds):
                _, info, _, _, _, reason = advance(env, action, CADENCE)
                executed += 1
                if reason:
                    break
            verified.append([action, executed])
            if reason:
                break
        cleared = reason == "flag_get"
        if (route["cleared"], route["x"], route["actions"]) != (cleared, info["x_pos"], verified):
            route["branch_prediction"] = {k: route[k] for k in ("cleared", "x", "actions")}
        route.update(
            actions=verified,
            cleared=cleared,
            x=info["x_pos"],
            section=stage_section(stage, info, env.unwrapped.ram),
            decisions=sum(n for _, n in verified),
            ending=reason or "search_horizon",
        )
    finally:
        env.close()
    return route


def train(job):
    stage, delays, budget, limit, seed, root, source_hash = job
    cfg = {
        "stage": stage,
        "train_delays": delays,
        "budget": budget,
        "limit": limit,
        "cadence": CADENCE,
        "search_seed": seed,
        "base_policy_sha256": source_hash,
    }
    folder = root / stage
    if folder.exists():
        saved = json.loads((folder / "fit.json").read_text())
        if not all(saved[k] == v for k, v in cfg.items()):
            raise ValueError(f"{folder} uses different training settings; select a fresh --output")
        if (
            saved["model_sha256"]
            and sha256((folder / "visual.npz").read_bytes()).hexdigest() != saved["model_sha256"]
        ):
            raise ValueError(f"Corrupted route checkpoint in {folder}")
        return stage, [r["cleared"] for r in saved["routes"]]
    routes = [verify_route(stage, fit_opening((delay, budget, limit, seed), stage)) for delay in delays]
    result = {**cfg, "routes": routes, "model_sha256": None}
    save_fit(folder, result)
    return stage, [r["cleared"] for r in routes]


def save_fit(folder, result):
    # Publish the per-stage model and its training history together.
    with TemporaryDirectory(dir=folder.parent) as temporary:
        staged = Path(temporary) / folder.name
        staged.mkdir()
        if any(r["cleared"] for r in result["routes"]):
            result["model_sha256"] = compile_routes(result, staged / "visual.npz")
        (staged / "fit.json").write_text(json.dumps(result, indent=2) + "\n")
        staged.rename(folder)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stages", choices=STAGES, nargs="+", default=list(STAGES[:-1]))
    p.add_argument("--delays", type=int, nargs="+", default=[0, 11])
    p.add_argument("--budget", type=positive, default=200)
    p.add_argument("--limit", type=positive, default=500)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--workers", type=positive, default=4)
    p.add_argument("--output", type=Path, default=ROUTE_ROOT)
    args = p.parse_args()
    if (
        min(args.delays) < 0
        or len(args.delays) != len(set(args.delays))
        or len(set(args.stages)) != len(args.stages)
    ):
        p.error("Use distinct stages and distinct nonnegative training delays")
    args.output.mkdir(parents=True, exist_ok=True)
    digest = sha256(REPORT.read_bytes()).hexdigest()
    with ProcessPoolExecutor(args.workers) as pool:
        for stage, wins in pool.map(
            train,
            [
                (s, args.delays, args.budget, args.limit, args.seed, args.output, digest)
                for s in args.stages
            ],
        ):
            report_progress(stage, wins, flush=True)


if __name__ == "__main__":
    main()
