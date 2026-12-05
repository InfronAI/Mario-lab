"""Evaluate every fitted stage route from fresh resets and publish verified replays."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile

from mario_lab.evaluation.evaluate_castle import evaluate_episode
from mario_lab.experiments.activity import report_progress
from mario_lab.policies.castle_policy import CastlePolicy, VisualRoutePolicy
from mario_lab.policies.route_models import ROUTE_CADENCE as CADENCE
from mario_lab.policies.route_models import ROUTE_ROOT, original_fit, route_fit_folder
from mario_lab.simulation.game import STAGES, env_id, positive
from mario_lab.simulation.replay import replay
from mario_lab.simulation.summarize_log import summarize, wins
from mario_lab.vision.rgb_geometry import RGBGeometryDetector


def verified_episode(detector, weights, stage, model, digest, delay, limit, path, *, castle=False):
    policy = CastlePolicy(model) if castle else VisualRoutePolicy(model, stage)
    if policy.digest != digest:
        raise ValueError(f"Training report disagrees with model for {stage}")
    if path.is_file():
        with path.open() as stream:
            header = json.loads(stream.readline())
        expected = {
            "env": env_id(stage),
            "policy": "castle" if castle else "route",
            "seed": 0,
            "castle_sha256" if castle else "route_sha256": digest,
            "frames_per_action": CADENCE,
            "max_decisions": limit,
            **detector.metadata,
        }
        if (
            any(header.get(k) != v for k, v in expected.items())
            or header.get("start_delay", {}).get("requested_frames", 0) != delay
        ):
            raise ValueError(f"Existing replay uses different settings: {path}")
        checked = replay(path, check_controller=True, route_model=model, castle_model=model)
        result = {**summarize(path), **checked, "log": path.name}
    else:
        result = evaluate_episode(detector, policy, model, weights, delay, limit, path, stage=stage)
    return {
        "delay": delay,
        **{k: result[k] for k in ("log", "reason", "flag_get", "max_x", "frames", "checked_images")},
    }


def compare_selection(fit, folder, logs, detector, weights, heldout):
    stage = fit["stage"]
    _, original = original_fit(stage)
    castle = stage == "8-4"
    prefix = "castle-route" if castle else f"route-{stage}"
    winner = next((row for row in fit["trials"] if row["model_sha256"] == fit["model_sha256"]), None)
    report = {
        "selected": winner is not None,
        "fit_delays": fit["train_delays"],
        "source_sha256": fit["source_sha256"],
        "model_sha256": fit["model_sha256"] or fit["source_sha256"],
        "demonstrations": VisualRoutePolicy(
            folder / "visual.npz" if winner else original, stage
        ).delays,
        "baseline_fit_wins": len(wins(fit["baseline"])),
        "fit_wins": len(wins(winner["episodes"] if winner else fit["baseline"])),
        "results": [],
    }
    for delay in heldout:
        before = verified_episode(
            detector,
            weights,
            stage,
            original,
            fit["source_sha256"],
            delay,
            fit["limit"],
            logs / f"{prefix}-delay{delay}.jsonl",
            castle=castle,
        )
        after = (
            verified_episode(
                detector,
                weights,
                stage,
                folder / "visual.npz",
                fit["model_sha256"],
                delay,
                fit["limit"],
                logs / f"selected-route-{stage}-delay{delay}.jsonl",
            )
            if winner
            else before
        )
        report["results"].append({"delay": delay, "baseline": before, "current": after})
    report_progress(
        stage,
        report["baseline_fit_wins"],
        "->",
        report["fit_wins"],
        [r["delay"] for r in report["results"] if r["current"]["flag_get"]],
        flush=True,
    )
    return stage, report


def evaluate_stage(job):
    import torch

    folder, logs, weights, heldout = job
    fit = json.loads((folder / "fit.json").read_text())
    stage = fit["stage"]
    training = fit["train_delays"]
    if set(training) & set(heldout):
        raise ValueError(f"Training and evaluation openings overlap for {stage}")
    detector = None
    if fit["model_sha256"] or fit.get("method") == "demo-selection":
        torch.set_num_threads(1)
        detector = RGBGeometryDetector(weights, stage)
        detector.model.add_callback("on_predict_start", lambda _: torch.set_num_threads(1))
    if fit.get("method") == "demo-selection":
        return compare_selection(fit, folder, logs, detector, weights, heldout)
    report = {
        **{k: fit[k] for k in ("method", "width", "limit", "search_seed") if k in fit},
        "search": [
            {k: r[k] for k in ("delay", "branches", "cleared", "x", "ending")} for r in fit["routes"]
        ],
        "model_sha256": fit["model_sha256"],
        "episodes": [],
    }
    if folder.name == "focused":
        previous = json.loads((folder.parent / "fit.json").read_text())
        report["first_beam_search"] = [
            {k: r[k] for k in ("delay", "branches", "cleared", "x", "ending")}
            for r in previous["routes"]
        ]
    if fit["model_sha256"]:
        model = folder / "visual.npz"
        for delay in [*training, *heldout]:
            ep = verified_episode(
                detector,
                weights,
                stage,
                model,
                fit["model_sha256"],
                delay,
                fit["limit"],
                logs / f"route-{stage}-delay{delay}.jsonl",
            )
            report["episodes"].append({**ep, "training": delay in training})
    report_progress(stage, [e["delay"] for e in report["episodes"] if e["flag_get"]], flush=True)
    return stage, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=ROUTE_ROOT)
    parser.add_argument("--weights", type=Path, default=Path("models/mario-all-stages.pt"))
    parser.add_argument("--logs", type=Path, default=Path("runs"))
    parser.add_argument("--heldout", nargs="+", type=int, default=[37, 101, 149])
    parser.add_argument("--workers", type=positive, default=3)
    args = parser.parse_args()
    if min(args.heldout) < 0 or len(set(args.heldout)) != len(args.heldout):
        parser.error("Use distinct nonnegative held-out delays")
    args.logs.mkdir(parents=True, exist_ok=True)
    jobs = [
        (route_fit_folder(args.models, s), args.logs, args.weights, args.heldout)
        for s in STAGES
        if (args.models / s / "fit.json").is_file()
    ]
    if not jobs:
        parser.error("No trained stages in the specified model directory")
    with ProcessPoolExecutor(args.workers) as pool:
        report = {"heldout": args.heldout, "stages": dict(pool.map(evaluate_stage, jobs))}
    with NamedTemporaryFile("w", dir=args.models, delete=False) as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    Path(output.name).replace(args.models / "evaluation.json")


if __name__ == "__main__":
    main()
