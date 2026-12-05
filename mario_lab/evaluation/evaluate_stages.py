"""Evaluate the shared detector and fitted controllers on the 32 original NES stages."""

import argparse
import json
from collections import Counter
from hashlib import file_digest, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from mario_lab.experiments.activity import report_progress
from mario_lab.paths import STAGE_CAPTURES as DATA
from mario_lab.policies.stage_policy import REPORT, StagePolicy
from mario_lab.simulation.game import STAGES, env_id, make_env
from mario_lab.simulation.replay import replay
from mario_lab.simulation.run_agent import run
from mario_lab.simulation.summarize_log import summarize
from mario_lab.vision.perception import YoloDetector
from mario_lab.vision.state_builder import CLASSES


def iou(a, b):
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - overlap
    return overlap / union if union else 0


def detections(data, records, detector):
    counts = {s: Counter() for s in STAGES}
    validation = [r for r in records if r["split"] == "val"]
    for start in range(0, len(validation), 8):
        group = validation[start : start + 8]
        results = detector.model.predict(
            [str(data / r["image"]) for r in group], imgsz=320, device="cpu", conf=0.35, verbose=False
        )
        for result, row in zip(results, group, strict=True):
            path = data / row["image"]
            labels = data / "labels/val" / path.with_suffix(".txt").name
            targets = []
            for line in labels.read_text().splitlines():
                cls, x, y, w, h = map(float, line.split())
                targets.append((int(cls), (x - w / 2, y - h / 2, x + w / 2, y + h / 2)))
            stats = counts[row["stage"]]
            stats["truth"] += len(targets)
            stats["predicted"] += len(result.boxes)
            for index in result.boxes.conf.argsort(descending=True).tolist():
                cls = CLASSES.index(result.names[int(result.boxes.cls[index])])
                box = result.boxes.xyxyn[index].tolist()
                overlap, match = max(
                    ((iou(box, b), j) for j, (c, b) in enumerate(targets) if c == cls),
                    default=(0, None),
                )
                if overlap >= 0.5:
                    stats["matched"] += 1
                    targets.pop(match)
    return counts


def trajectory(stage, fit, settings, weights, path, detector, delay):
    args = SimpleNamespace(
        stage=stage,
        seed=0,
        start_delay=delay,
        candidate_mode="trained",
        policy="trained",
        weights=weights,
        ram_terrain=False,
        show=False,
        frames_per_action=settings["cadence"],
        max_decisions=settings["decision_limit"],
    )
    metadata = detector.metadata if detector else {}
    if path.exists():
        expected_perception = "ram"
        if detector:
            expected_perception = (
                "yolo+rgb-geometry" if "geometry_sha256" in metadata else "yolo+sprite"
            )
        with path.open() as f:
            head = json.loads(next(f))
        if not (
            head["env"] == env_id(stage)
            and head.get("policy_params") == fit["params"]
            and head.get("perception") == expected_perception
            and head.get("weights_sha256") == metadata.get("weights_sha256")
            and head.get("geometry_sha256") == metadata.get("geometry_sha256")
            and all(head.get(k) == value for k, value in metadata.items())
            and head.get("policy") == "trained"
            and head.get("start_delay", {}).get("requested_frames", 0) == delay
            and head["seed"] == 0
            and head["frames_per_action"] == args.frames_per_action
            and head["max_decisions"] == args.max_decisions
        ):
            raise ValueError(
                f"Existing run has different settings: {path}. Select a new --logs directory."
            )
    else:
        env = make_env(stage)
        try:
            with TemporaryDirectory(dir=path.parent) as tmp:
                temporary = Path(tmp) / path.name
                with temporary.open("x") as f:
                    run(args, detector, StagePolicy(fit["params"]), env, f)
                failure = temporary.with_suffix(".missing.png")
                if failure.exists():
                    failure.replace(path.with_suffix(".missing.png"))
                temporary.replace(path)
        finally:
            env.close()
    verified = replay(path, check_controller=True)
    result = summarize(path)
    if result["reason"] != verified["reason"]:
        raise ValueError(f"Unverified trajectory {path}")
    return {
        "log": path.name,
        "delay": delay,
        "reason": result["reason"],
        "max_x": result["max_x"],
        "flag_get": result["flag_get"],
        "frames": verified["frames"],
        "checked_images": verified["checked_images"],
    }


def evaluate(args):
    import torch

    torch.set_num_threads(2)
    detector = YoloDetector(args.weights)
    detector.model.add_callback("on_predict_start", lambda _: torch.set_num_threads(2))
    fitted = json.loads(args.report.read_text())
    manifest = args.data / "manifest.jsonl"
    with manifest.open("rb") as f:
        digest = file_digest(f, "sha256").hexdigest()
    records = [json.loads(line) for line in manifest.read_text().splitlines()]
    counts = Counter((r["stage"], r["split"]) for r in records)
    detection = detections(args.data, records, detector)
    args.logs.mkdir(parents=True, exist_ok=True)
    report = {
        "weights_sha256": detector.metadata["weights_sha256"],
        "manifest_sha256": digest,
        "policy_sha256": sha256(args.report.read_bytes()).hexdigest(),
        "confidence": 0.35,
        "iou": 0.5,
        "stages": {},
    }
    for stage in STAGES:
        fit = fitted["stages"][stage]
        trials = fit["trials"] + fit.get("refinement", []) + fit.get("pipe_trials", [])
        stats = detection[stage]
        vision = trajectory(
            stage,
            fit,
            fitted,
            args.weights,
            args.logs / f"stage-vision-{stage}.jsonl",
            detector,
            fitted["test_delays"][0],
        )
        evaluations = []
        with TemporaryDirectory() as scratch:
            for opening in fit["evaluation"]:
                delay = opening["delay"]
                keep = opening["reason"] == "flag_get"
                directory = args.logs if keep else Path(scratch)
                attempt = trajectory(
                    stage,
                    fit,
                    fitted,
                    None,
                    directory / f"stage-ram-{stage}-{delay}.jsonl",
                    None,
                    delay,
                )
                if any(attempt[k] != opening[k] for k in ("reason", "frames", "max_x")):
                    raise ValueError(
                        f"RAM evaluation differed from fitted report: {stage}, delay {delay}"
                    )
                evaluations.append({**opening, **({"log": attempt["log"]} if keep else {})})
        report["stages"][stage] = {
            "train_images": counts[stage, "train"],
            "val_images": counts[stage, "val"],
            "training_episodes": sum(len(t["episodes"]) for t in trials),
            "train_flag_episodes": sum(
                e["reason"] == "flag_get" for t in trials for e in t["episodes"]
            ),
            "ram_evaluations": len(fit["evaluation"]),
            "ram_clears": sum(r["reason"] == "flag_get" for r in fit["evaluation"]),
            "detection": dict(stats),
            "precision": stats["matched"] / stats["predicted"] if stats["predicted"] else None,
            "recall": stats["matched"] / stats["truth"] if stats["truth"] else None,
            "vision": vision,
            "params": fit["params"],
            "evaluation": evaluations,
            "train_delays": fitted["train_delays"],
        }
        report_progress(stage, vision, flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_suffix(".tmp")
    temp.write_text(json.dumps(report, indent=2) + "\n")
    temp.replace(args.output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights", type=Path, default=Path("models/mario-all-stages.pt"))
    p.add_argument("--data", type=Path, default=DATA.with_name("all-stages-flags"))
    p.add_argument("--logs", type=Path, default=Path("runs"))
    p.add_argument("--output", type=Path, default=Path("models/all-stages-evaluation.json"))
    p.add_argument("--report", type=Path, default=REPORT)
    evaluate(p.parse_args())


if __name__ == "__main__":
    main()
