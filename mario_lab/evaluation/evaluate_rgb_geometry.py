"""Compare two RGB observers in identical held-out NES episodes, verifying every replay."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from mario_lab.evaluation.evaluate_stages import trajectory
from mario_lab.experiments.activity import report_progress
from mario_lab.policies.stage_policy import REPORT
from mario_lab.simulation.game import STAGES, positive
from mario_lab.vision.perception import YoloDetector
from mario_lab.vision.rgb_geometry import ASSET, RGBGeometryDetector


def compare_stage(job):
    import torch

    stage, fitted, settings, weights, templates, delays, logs = job
    torch.set_num_threads(2)
    baseline = YoloDetector(weights)
    geometry = RGBGeometryDetector(weights, stage, templates=templates)
    for model in (baseline.model, geometry.model):
        model.add_callback("on_predict_start", lambda _: torch.set_num_threads(2))
    results = []
    for delay in delays:
        # Use the original campaign log name for its first held-out opening.
        suffix = "" if delay == settings["test_delays"][0] else f"-delay{delay}"
        original = trajectory(
            stage,
            fitted,
            settings,
            weights,
            logs / f"stage-vision-{stage}{suffix}.jsonl",
            baseline,
            delay,
        )
        corrected = trajectory(
            stage,
            fitted,
            settings,
            weights,
            logs / f"stage-rgb-{stage}-delay{delay}.jsonl",
            geometry,
            delay,
        )
        results.append({"delay": delay, "baseline": original, "geometry": corrected})
    return stage, results


def evaluate(args):
    source = args.policies.read_bytes()
    fitted = json.loads(source)
    if len(set(args.delays)) != len(args.delays) or any(
        d < 1 or d in fitted["train_delays"] for d in args.delays
    ):
        raise ValueError("Select distinct positive delays outside the training openings")
    import numpy as np

    digest = sha256(source).hexdigest()
    with np.load(args.templates, allow_pickle=False) as data:
        if data["policy_sha256"].item() != digest:
            raise ValueError(
                "The geometry checkpoint and policy report belong to different training runs"
            )
        observations = dict(zip(STAGES, data["observations"].tolist(), strict=True))
    settings = {key: fitted[key] for key in ("test_delays", "decision_limit", "cadence")}
    result = {
        "weights_sha256": sha256(args.weights.read_bytes()).hexdigest(),
        "policy_sha256": digest,
        "geometry_sha256": sha256(args.templates.read_bytes()).hexdigest(),
        "training_observations": observations,
        "train_delays": fitted["train_delays"],
        "delays": args.delays,
        "stages": {},
    }
    args.logs.mkdir(parents=True, exist_ok=True)
    jobs = [
        (s, fitted["stages"][s], settings, args.weights, args.templates, args.delays, args.logs)
        for s in STAGES
    ]
    with ProcessPoolExecutor(args.workers) as pool:
        for stage, runs in pool.map(compare_stage, jobs):
            result["stages"][stage] = runs
            report_progress(
                stage,
                [(r["delay"], r["geometry"]["reason"], r["geometry"]["max_x"]) for r in runs],
                flush=True,
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=args.output.parent, delete=False) as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    Path(stream.name).replace(args.output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--policies", type=Path, default=REPORT)
    p.add_argument("--templates", type=Path, default=ASSET)
    p.add_argument("--weights", type=Path, default=Path("models/mario-all-stages.pt"))
    p.add_argument("--output", type=Path, default=Path("models/rgb-geometry-evaluation.json"))
    p.add_argument("--logs", type=Path, default=Path("runs"))
    p.add_argument("--delays", type=int, nargs="+", default=[37, 101])
    p.add_argument("--workers", type=positive, default=2)
    evaluate(p.parse_args())


if __name__ == "__main__":
    main()
