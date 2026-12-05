"""Index replay logs and assemble per-stage experimental results."""

import json
from collections import Counter
from hashlib import sha256

from mario_lab.paths import PROJECT_ROOT
from mario_lab.policies.route_models import REFINED_ROOT, ROUTE_ROOT, SELECTION_ROOT
from mario_lab.policies.stage_policy import REPORT, score
from mario_lab.simulation.game import STAGES, stage_from_env

ROOT = PROJECT_ROOT
WEIGHTS = ROOT / "models/mario-all-stages.pt"
ORIGINAL_WEIGHTS = ROOT / "models/mario-1-1.pt"
COVERAGE = ROOT / "models/all-stages-evaluation.json"
CASTLE_RESULTS = ROOT / "models/castle-evaluation.json"
RGB_COMPARISON = ROOT / "models/rgb-geometry-evaluation.json"
DEFAULT_LOG = "checked-laya-5.jsonl"


def stage_replays(episodes):
    """Index completed NES recordings by their actual start header, including user-named logs."""
    groups = {stage: [] for stage in STAGES}
    for name, path in episodes.items():
        try:
            with path.open("rb") as f:
                start = json.loads(f.readline())
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 4096))
                end = json.loads(f.read().rstrip().splitlines()[-1])
            if start["event"] != "start" or end["event"] != "end":
                continue
            stage = stage_from_env(start["env"])
            groups[stage].append(
                {
                    "name": name,
                    "policy": start["policy"],
                    "perception": start.get("perception", ""),
                    "delay": start.get("start_delay", {}).get("requested_frames", 0),
                    "outcome": end["reason"],
                    "x": int(end["x"]),
                }
            )
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            # A live recording may still be growing while the catalog is requested.
            continue
    for recordings in groups.values():
        recordings.sort(
            key=lambda r: (
                r["outcome"] != "flag_get",
                r["name"] != DEFAULT_LOG,
                r["outcome"] == "flag_get" and r["perception"] == "ram",
                -r["x"],
                r["name"],
            )
        )
    return groups


def initial_candidates(fit):
    candidates = []
    for trial in sorted(fit.get("trials", []), key=score, reverse=True):
        clears, worst_x, total_x = score(trial)
        candidates.append(
            {
                "params": trial["params"],
                "clears": clears,
                "worst_x": worst_x,
                "total_x": total_x,
                "episodes": [
                    {k: e[k] for k in ("delay", "reason", "max_x")} for e in trial["episodes"]
                ],
            }
        )
    return candidates


def stage_data():
    if COVERAGE.is_file():
        report = json.loads(COVERAGE.read_text())
        if REPORT.is_file():
            source = REPORT.read_bytes()
            if sha256(source).hexdigest() == report.get("policy_sha256"):
                for stage, fit in json.loads(source)["stages"].items():
                    if stage in report["stages"]:
                        report["stages"][stage]["initial_candidates"] = initial_candidates(fit)
        if RGB_COMPARISON.is_file():
            comparison = json.loads(RGB_COMPARISON.read_text())
            if all(comparison[key] == report[key] for key in ("weights_sha256", "policy_sha256")):
                report["visual_delays"] = comparison["delays"]
                for stage, row in report["stages"].items():
                    row["visual_comparisons"] = comparison["stages"][stage]
                    row["geometry_train_frames"] = comparison["training_observations"][stage]
        for root in (ROUTE_ROOT, REFINED_ROOT):
            route_report = root / "evaluation.json"
            if route_report.is_file():
                for stage, fit in json.loads(route_report.read_text())["stages"].items():
                    if stage in report["stages"]:
                        row = report["stages"][stage]
                        if "route_fit" in row:
                            fit["previous_search"] = row["route_fit"]["search"]
                        row["route_fit"] = fit
        if CASTLE_RESULTS.is_file() and "8-4" in report["stages"]:
            report["stages"]["8-4"]["castle"] = json.loads(CASTLE_RESULTS.read_text())
        selection_file = SELECTION_ROOT / "evaluation.json"
        if selection_file.is_file():
            selection = json.loads(selection_file.read_text())
            report["selection_delays"] = selection["heldout"]
            for stage, comparison in selection["stages"].items():
                if stage in report["stages"]:
                    report["stages"][stage]["route_selection"] = comparison
        return report
    report = {"stages": {}}
    if not REPORT.is_file():
        return report
    policies = json.loads(REPORT.read_text())
    counts = Counter()
    manifest = ROOT / "captures/all-stages/manifest.jsonl"
    if manifest.is_file():
        with manifest.open() as rows:
            for line in rows:
                r = json.loads(line)
                counts[r["stage"], r["split"]] += 1
    for stage, result in policies["stages"].items():
        trials = result["trials"] + result.get("refinement", []) + result.get("pipe_trials", [])
        row = {
            "train_images": counts[stage, "train"],
            "val_images": counts[stage, "val"],
            "training_episodes": sum(len(t["episodes"]) for t in trials),
            "train_flag_episodes": sum(
                e["reason"] == "flag_get" for t in trials for e in t["episodes"]
            ),
            "ram_clears": sum(r["reason"] == "flag_get" for r in result["evaluation"]),
            "ram_evaluations": len(result["evaluation"]),
        }
        report["stages"][stage] = row
        row.update(
            initial_candidates=initial_candidates(result),
            params=result["params"],
            evaluation=result["evaluation"],
            train_delays=policies["train_delays"],
        )
    return report
