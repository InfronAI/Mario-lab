"""Compare the previous controller and RGB route matching on 8-4 from fresh NES resets."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from types import SimpleNamespace

from mario_lab.experiments.activity import report_progress
from mario_lab.paths import PROJECT_ROOT
from mario_lab.policies.castle_policy import (
    MATCH_AHEAD,
    MATCH_BACK,
    STEP_COST,
    SWITCH_COST,
    CastlePolicy,
    VisualRoutePolicy,
)
from mario_lab.policies.route_models import CASTLE_ROUTES as ROUTES
from mario_lab.policies.route_models import MODEL
from mario_lab.policies.route_models import ROUTE_CADENCE as CADENCE
from mario_lab.policies.stage_policy import REPORT as STAGE_POLICIES
from mario_lab.policies.stage_policy import StagePolicy
from mario_lab.simulation.game import CASTLE_STAGE as STAGE
from mario_lab.simulation.game import make_env, stage_section
from mario_lab.simulation.replay import replay
from mario_lab.simulation.run_agent import run
from mario_lab.simulation.summarize_log import summarize
from mario_lab.vision.rgb_geometry import RGBGeometryDetector

REPORT = PROJECT_ROOT / "models/castle-evaluation.json"


def log_path(directory, name, delay):
    prefix = "castle-route" if name == "castle" else "castle-baseline"
    return directory / f"{prefix}-delay{delay}.jsonl"


def evaluate_episode(detector, policy, model, weights, delay, limit, path, *, stage=STAGE):
    policy_name = "trained"
    if isinstance(policy, VisualRoutePolicy):
        policy_name = "castle" if isinstance(policy, CastlePolicy) else "route"
    args = SimpleNamespace(
        stage=stage,
        policy=policy_name,
        weights=weights,
        seed=0,
        start_delay=delay,
        frames_per_action=CADENCE,
        max_decisions=limit,
        candidate_mode="filtered",
        ram_terrain=False,
        show=False,
    )
    env = make_env(stage)
    visits = []
    room = 0

    def trace(row, _):
        nonlocal room
        if row["event"] == "step":
            reached = stage_section(stage, {"x_pos": row["x_after"]}, env.unwrapped.ram)
            if reached != room:
                visits.append({"decision": row["index"] + 1, "room": reached, "x": row["x_after"]})
                room = reached

    try:
        with TemporaryDirectory(dir=path.parent) as tmp:
            log = Path(tmp) / path.name
            with log.open("x") as out:
                reason = run(args, detector, policy, env, out, on_record=trace)
            verified = replay(log, check_controller=True, castle_model=model, route_model=model)
            stats = summarize(log)
            if verified["reason"] != reason or stats["reason"] != reason:
                raise ValueError("Outcome differs between run and replay")
            if path.exists():
                raise FileExistsError(f"Log already exists: {path}. Use a fresh --logs directory.")
            failure = log.with_suffix(".missing.png")
            if failure.exists():
                failure.replace(path.with_suffix(".missing.png"))
            log.replace(path)
    finally:
        env.close()
    return {
        "log": path.name,
        "reason": reason,
        "max_x": stats["max_x"],
        "transitions": visits,
        "flag_get": stats["flag_get"],
        "frames": verified["frames"],
        "checked_images": verified["checked_images"],
    }


def evaluate(args):
    import torch

    torch.set_num_threads(2)
    search = json.loads(args.routes.read_text())
    if sha256(STAGE_POLICIES.read_bytes()).hexdigest() != search["base_policy_sha256"]:
        raise ValueError("Original 8-4 policy differs from the search initialization")
    training = [route["delay"] for route in search["routes"]]
    if (
        set(training) & set(args.delays)
        or min(args.delays) < 0
        or len(set(args.delays)) != len(args.delays)
    ):
        raise ValueError("Select distinct evaluation openings outside the training set")
    model = CastlePolicy(args.model)
    if model.digest != search["model_sha256"]:
        raise ValueError("Demonstration model digest differs from the training report")
    if model.delays != [r["delay"] for r in search["routes"] if r["cleared"]]:
        raise ValueError("Training routes and demonstration model have different successful openings")
    observer = RGBGeometryDetector(args.weights, STAGE)
    observer.model.add_callback("on_predict_start", lambda _: torch.set_num_threads(2))
    args.logs.mkdir(parents=True, exist_ok=True)
    for delay in [*training, *args.delays]:
        for name in ("baseline", "castle"):
            path = log_path(args.logs, name, delay)
            if path.exists():
                raise FileExistsError(f"Log already exists: {path}. Use a fresh --logs directory.")
    results = []
    for delay in [*training, *args.delays]:
        row = {"delay": delay, "training": delay in training}
        for name, policy in (
            ("baseline", StagePolicy.load(STAGE)),
            ("castle", CastlePolicy(args.model)),
        ):
            row[name] = evaluate_episode(
                observer,
                policy,
                args.model,
                args.weights,
                delay,
                search["limit"],
                log_path(args.logs, name, delay),
            )
        results.append(row)
        report_progress(
            delay,
            row["baseline"]["reason"],
            row["castle"]["reason"],
            row["castle"]["max_x"],
            flush=True,
        )
    report = {
        "stage": STAGE,
        "cadence": CADENCE,
        "limit": search["limit"],
        "castle_sha256": model.digest,
        "base_policy_sha256": search["base_policy_sha256"],
        "budget_per_room": search["budget_per_room"],
        "search_seed": search["search_seed"],
        "match": {
            "back": MATCH_BACK,
            "ahead": MATCH_AHEAD,
            "step_cost": STEP_COST,
            "switch_cost": SWITCH_COST,
        },
        "routes_sha256": sha256(args.routes.read_bytes()).hexdigest(),
        **observer.metadata,
        "training": [{k: v for k, v in r.items() if k != "actions"} for r in search["routes"]],
        "results": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=args.output.parent, delete=False) as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    Path(f.name).replace(args.output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--routes", type=Path, default=ROUTES)
    p.add_argument("--model", type=Path, default=MODEL)
    p.add_argument("--weights", type=Path, default=Path("models/mario-all-stages.pt"))
    p.add_argument("--logs", type=Path, default=Path("runs"))
    p.add_argument("--output", type=Path, default=REPORT)
    p.add_argument("--delays", type=int, nargs="+", default=[37, 79, 101, 137, 193])
    evaluate(p.parse_args())


if __name__ == "__main__":
    main()
