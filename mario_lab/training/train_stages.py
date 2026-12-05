"""Fit a parameterized controller per NES stage, then capture balanced detector data."""

import argparse
import json
import random
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml
from PIL import Image

from mario_lab.experiments.activity import report_progress
from mario_lab.paths import STAGE_CAPTURES as DATA
from mario_lab.policies.stage_policy import REPORT, StagePolicy, score
from mario_lab.simulation.game import (
    STAGES,
    advance,
    frame_digest,
    make_env,
    positive,
    start_episode,
)
from mario_lab.vision.collect_frames import write_labels
from mario_lab.vision.perception import ram_boxes
from mario_lab.vision.state_builder import CLASSES, build_state

CADENCE = 5
TRAIN_DELAYS = (0, 11)
TEST_DELAYS = (37, 79)


def candidates(stage):
    base = {
        "mode": "rules",
        "period": 9,
        "hold": 5,
        "offset": 0,
        "lead": 40,
        "cruise_jump": False,
        "depth": 100,
    }
    yield base
    for period, hold, offset in [(6, 3, 2), (9, 6, 0), (11, 8, 5), (13, 9, 7), (7, 5, 3)]:
        yield dict(base, mode="periodic", period=period, hold=hold, offset=offset)
    for lead in (22, 38, 58, 76):
        yield dict(base, mode="reactive", lead=lead)
        yield dict(base, mode="reactive", lead=lead, cruise_jump=True)
    if stage in ("2-2", "7-2", "8-4"):
        for depth in (60, 110, 155):
            yield dict(base, mode="swim", period=5, hold=2, depth=depth)


def episode(env, stage, params, delay, limit, observe=None, *, cadence=CADENCE):
    image, info, opening = start_episode(env, 0, delay)
    if f"{info['world']}-{info['stage']}" != stage:
        raise RuntimeError(f"Unexpected environment for {stage}: {info}")
    policy = StagePolicy(params)
    state, elapsed, action = None, 0, "no_op"
    frames = delay
    peak = info["x_pos"]
    peak_step = 0
    reason = opening and opening["end_reason"]
    for step in range(limit):
        if reason:
            break
        boxes = ram_boxes(image, info, env.unwrapped.ram)
        state = build_state(
            boxes, image.shape[1], state, elapsed, action, cadence, pipe_entry=policy.pipe_entry
        )
        if state is None:
            reason = "mario_missing"
            break
        if observe:
            observe(image, boxes, frames, info["x_pos"])
        action = policy.choose(state)["action"]
        image, info, _, elapsed, max_x, reason = advance(env, action, cadence)
        if max_x > peak:
            peak, peak_step = max_x, step
        frames += elapsed
    return {
        "delay": delay,
        "max_x": peak,
        "peak_step": peak_step,
        "frames": frames,
        "reason": reason or "decision_limit",
    }


def fit_stage(job):
    stage, limit = job
    env = make_env(stage)
    try:
        trials = [
            {"params": p, "episodes": [episode(env, stage, p, d, limit) for d in TRAIN_DELAYS]}
            for p in candidates(stage)
        ]
        winner = max(trials, key=score)["params"]
        tests = [episode(env, stage, winner, d, limit) for d in TEST_DELAYS]
    finally:
        env.close()
    return stage, {"params": winner, "trials": trials, "evaluation": tests}


def fit(args):
    report = {
        "cadence": CADENCE,
        "decision_limit": args.limit,
        "train_delays": TRAIN_DELAYS,
        "test_delays": TEST_DELAYS,
        "stages": {},
    }
    with ProcessPoolExecutor(args.workers) as pool:
        for stage, result in pool.map(fit_stage, [(s, args.limit) for s in STAGES]):
            report["stages"][stage] = result
            report_progress(stage, result["evaluation"], flush=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.report.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, separators=(",", ":")) + "\n")
    temporary.replace(args.report)


def refine_stage(job):
    stage, record, limit, rounds = job
    if "refinement" in record:
        raise ValueError(f"{stage} already refined; start from a fresh fit report")
    env = make_env(stage)
    try:
        baseline = record["params"]

        def evaluate(params):
            return {
                "params": params,
                "episodes": [episode(env, stage, params, d, limit) for d in TRAIN_DELAYS],
            }

        best = evaluate(baseline)
        history = []
        variants = list(candidates(stage))
        for period, hold in ((5, 1), (8, 4), (12, 9)):
            variants.append(
                dict(baseline, mode="periodic", period=period, hold=hold, offset=0, walk=True)
            )
        for margin in (10, 18, 5, 26, 13, 8)[:rounds]:
            failed = [r for r in best["episodes"] if r["reason"] != "flag_get"]
            if not failed:
                break
            weakest = min(failed, key=lambda r: r["max_x"])
            at = max(0, weakest["peak_step"] - margin)
            prefix = [p for p in best["params"].get("schedule", []) if p["at"] < at]
            incumbent = best
            for variant in variants:
                params = dict(baseline, schedule=[*prefix, {"at": at, "params": variant}])
                candidate = evaluate(params)
                history.append(candidate)
                if score(candidate) > score(incumbent):
                    incumbent = candidate
            best = incumbent
        record["base_params"] = baseline
        record["base_evaluation"] = record["evaluation"]
        record["params"] = best["params"]
        record["refinement"] = history
        record["evaluation"] = [episode(env, stage, best["params"], d, limit) for d in TEST_DELAYS]
    finally:
        env.close()
    return stage, record


def fit_pipes(job):
    stage, record, limit = job
    if "pipe_trials" in record:
        raise ValueError(f"{stage} pipe-entry search has already run")
    env = make_env(stage)
    try:
        current = record["params"]
        variants = [current, *(dict(current, skip_pipes=k) for k in (0, 1, 2))]
        trials = [
            {"params": p, "episodes": [episode(env, stage, p, d, limit) for d in TRAIN_DELAYS]}
            for p in variants
        ]
        record["pipe_trials"] = trials
        winner = max(trials, key=score)["params"]
        record["params"] = winner
        record["evaluation"] = [episode(env, stage, winner, d, limit) for d in TEST_DELAYS]
    finally:
        env.close()
    return stage, record


def refine(args):
    report = json.loads(args.report.read_text())
    jobs = [(s, report["stages"][s], report["decision_limit"]) for s in STAGES]
    worker = fit_pipes
    if args.command == "refine":
        worker = refine_stage
        jobs = [(*job, args.rounds) for job in jobs]
    with ProcessPoolExecutor(args.workers) as pool:
        for stage, result in pool.map(worker, jobs):
            report["stages"][stage] = result
            report_progress(stage, result["evaluation"], flush=True)
    temporary = args.report.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, separators=(",", ":")) + "\n")
    temporary.replace(args.report)


def capture_stage(job):
    stage, record, limit, root, train_count, val_count = job
    env = make_env(stage)
    rng = random.Random(stage)
    ranked = sorted(record["trials"], key=score, reverse=True)
    samples = []
    # First reserve evaluation images. The HUD is excluded from the deduplication key.
    seen = set()
    try:
        for split, count, delays in (
            ("val", val_count, (47, 89, 127)),
            ("train", train_count, (0, 11, 19, 23, 29, 33)),
        ):
            pool = []
            extra = tuple(range(141 if split == "val" else 260, 249 if split == "val" else 368, 7))
            for index, delay in enumerate(delays + extra):
                if index >= len(delays) and len(pool) >= count:
                    break
                params = ranked[index % len(ranked)]["params"]

                def observe(image, boxes, frame, x, seen=seen, pool=pool, delay=delay):
                    key = frame_digest(image[32:])
                    if key not in seen:
                        seen.add(key)
                        pool.append((image.copy(), boxes, key, delay, frame, x))

                episode(env, stage, params, delay, limit, observe)
            if len(pool) < count:
                raise RuntimeError(f"{stage} {split} only {len(pool)} distinct frames")
            for image, boxes, key, delay, frame, x in rng.sample(pool, count):
                name = f"{stage}_{delay}_{frame}"
                path = Path("images") / split / (name + ".png")
                Image.fromarray(image).save(root / path)
                write_labels(root / "labels" / split / (name + ".txt"), image.shape, boxes)
                samples.append(
                    {
                        "stage": stage,
                        "split": split,
                        "image": str(path),
                        "content_digest": key,
                        "delay": delay,
                        "frame": frame,
                        "x": x,
                    }
                )
            # A discarded image can still be used for training.
            seen = {r["content_digest"] for r in samples}
    finally:
        env.close()
    return stage, samples


def collect(args):
    root = args.data.resolve()
    if root.exists():
        raise FileExistsError(f"Use a new output directory: {root}")
    root.parent.mkdir(parents=True, exist_ok=True)
    report = json.loads(args.report.read_text())
    with TemporaryDirectory(dir=root.parent) as temporary:
        build = Path(temporary) / "dataset"
        for split in ("val", "train"):
            (build / "images" / split).mkdir(parents=True)
        jobs = [
            (
                s,
                report["stages"][s],
                report["decision_limit"],
                build,
                args.train_images,
                args.val_images,
            )
            for s in STAGES
        ]
        with ProcessPoolExecutor(args.workers) as pool:
            records = []
            for stage, rows in pool.map(capture_stage, jobs):
                records.extend(rows)
                report_progress("captured", stage, len(rows), flush=True)
        # Some later worlds reuse earlier levels. Keep exact playfield duplicates out of validation.
        train = {r["content_digest"] for r in records if r["split"] == "train"}
        kept = []
        for row in records:
            if row["split"] == "val" and row["content_digest"] in train:
                path = Path(row["image"])
                (build / path).unlink()
                (build / "labels" / "val" / path.with_suffix(".txt").name).unlink()
            else:
                kept.append(row)
        for stage in STAGES:
            if not any(r["stage"] == stage and r["split"] == "val" for r in kept):
                raise ValueError(f"{stage} has no independent validation images")
        (build / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kept))
        (build / "dataset.yaml").write_text(
            yaml.safe_dump({"train": "images/train", "val": "images/val", "names": list(CLASSES)})
        )
        build.rename(root)


def supplement_flags(args):
    """Keep the original splits and add distinct positive flagpole frames from solved 1-1."""
    root = args.data.resolve()
    if root.exists():
        raise FileExistsError(f"Use a new output directory: {root}")
    root.parent.mkdir(parents=True, exist_ok=True)
    records = [json.loads(line) for line in (args.source / "manifest.jsonl").read_text().splitlines()]
    seen = {r["content_digest"] for r in records}
    with TemporaryDirectory(dir=root.parent) as temp:
        build = Path(temp) / "dataset"
        shutil.copytree(args.source, build, ignore=shutil.ignore_patterns("*.cache"))
        env = make_env("1-1")
        try:
            for split, openings in (
                ("val", [(41, 4), (83, 6)]),
                ("train", [(61, 3), (7, 5), (13, 4), (53, 6), (28, 3), (17, 5)]),
            ):
                before = len(records)
                for delay, cadence in openings:

                    def capture(rgb, boxes, frame, x, split=split, delay=delay, cadence=cadence):
                        if not any(b.label == "flag" for b in boxes):
                            return
                        digest = frame_digest(rgb[32:])
                        if digest in seen:
                            return
                        seen.add(digest)
                        name = f"1-1_flag_{delay}_{cadence}_{frame}"
                        path = Path("images") / split / (name + ".png")
                        Image.fromarray(rgb).save(build / path)
                        write_labels(build / "labels" / split / (name + ".txt"), rgb.shape, boxes)
                        records.append(
                            {
                                "stage": "1-1",
                                "split": split,
                                "image": str(path),
                                "content_digest": digest,
                                "delay": delay,
                                "frame": frame,
                                "x": x,
                                "cadence": cadence,
                            }
                        )

                    episode(env, "1-1", next(candidates("1-1")), delay, 1000, capture, cadence=cadence)
                if len(records) == before:
                    raise ValueError(f"No new {split} flagpole examples")
                report_progress(split, "added", len(records) - before, flush=True)
        finally:
            env.close()
        (build / "manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        build.rename(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("fit", "collect", "refine", "pipes"):
        p = sub.add_parser(command)
        p.add_argument("--report", type=Path, default=REPORT)
        p.add_argument("--workers", type=positive, default=4)
        if command == "fit":
            p.add_argument("--limit", type=positive, default=500)
        elif command == "refine":
            p.add_argument("--rounds", type=int, choices=range(1, 7), default=4)
        elif command == "collect":
            p.add_argument("--data", type=Path, default=DATA)
            p.add_argument("--train-images", type=positive, default=48)
            p.add_argument("--val-images", type=positive, default=16)
    p = sub.add_parser("flags", help="Supplement the splits with flagpole observations")
    p.add_argument("--source", type=Path, default=DATA)
    p.add_argument("--data", type=Path, default=DATA.with_name("all-stages-flags"))
    args = parser.parse_args()
    {"fit": fit, "collect": collect, "refine": refine, "pipes": refine, "flags": supplement_flags}[
        args.command
    ](args)


if __name__ == "__main__":
    main()
