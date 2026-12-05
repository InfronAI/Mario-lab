"""Compare new RGB detections with recorded detections on the same verified NES trajectory."""

import argparse
import json
import sys
from collections import Counter
from contextlib import redirect_stdout
from dataclasses import asdict
from pathlib import Path

from mario_lab.policies.decision import preferred
from mario_lab.simulation.replay import replay
from mario_lab.vision.perception import YoloDetector
from mario_lab.vision.state_builder import Box, build_state, select_player


def audit(path, detect, *, details=False):
    initial_forwards = detect.forward_counts.copy() if isinstance(detect, YoloDetector) else None
    previous_logged = previous_new = None
    last_action, elapsed = "no_op", 0
    logged_sources, new_sources = Counter(), Counter()
    field_changes = Counter()
    counts = dict.fromkeys(
        (
            "observations",
            "both_visible",
            "lost",
            "recovered",
            "disjoint_players",
            "state_changes",
            "candidate_changes",
            "rule_choice_changes",
        ),
        0,
    )
    first_change = None
    changes = []
    reference = None

    def observe(start, row, image):
        nonlocal previous_logged, previous_new, last_action, elapsed, first_change, reference
        if reference is None:
            reference = {
                k: start.get(k)
                for k in (
                    "perception",
                    "weights",
                    "weights_sha256",
                    "detector_device",
                    "player_fallback",
                    "player_enemy_check",
                )
            }
            reference["start_delay_frames"] = start.get("start_delay", {}).get("frames", 0)
        if row["event"] == "end":
            return
        logged_boxes = [Box(**b) for b in row["boxes"]]
        new_boxes = detect(image)
        logged_player, new_player = select_player(logged_boxes), select_player(new_boxes)
        for player, sources in ((logged_player, logged_sources), (new_player, new_sources)):
            sources[(player.source or "unattributed") if player else "missing"] += 1

        params = (elapsed, last_action, start["frames_per_action"])
        logged = build_state(logged_boxes, image.shape[1], previous_logged, *params)
        new = build_state(new_boxes, image.shape[1], previous_new, *params)
        counts["observations"] += 1
        difference = {}
        if (logged is None) != (new is None):
            change = "lost" if new is None else "recovered"
            counts[change] += 1
            difference["visibility"] = change
        elif logged is not None:
            counts["both_visible"] += 1
            if not logged_player.overlaps(new_player):
                counts["disjoint_players"] += 1
                difference["disjoint_players"] = {
                    "logged": asdict(logged_player),
                    "new": asdict(new_player),
                }
            if logged != new:
                fields = sorted(
                    k
                    for k in logged.keys() | new.keys()
                    if k not in logged or k not in new or logged[k] != new[k]
                )
                field_changes.update(fields)
                counts["state_changes"] += 1
                before, after = preferred(logged), preferred(new)
                counts["candidate_changes"] += before != after
                counts["rule_choice_changes"] += before[0] != after[0]
                difference["changed_fields"] = {
                    key: {
                        label: state[key]
                        for label, state in (("logged", logged), ("new", new))
                        if key in state
                    }
                    for key in fields
                }
                difference["logged_candidates"] = before
                difference["new_candidates"] = after
        if difference:
            location = {k: row[k] for k in ("index", "frame", "x_before")}
            change = {**location, **difference}
            if first_change is None:
                first_change = change
            if details:
                changes.append(change)
        # Both observers follow the recorded buttons. A miss breaks only that observer's history.
        previous_logged, previous_new = logged, new
        if row["event"] == "step":
            last_action, elapsed = row["action"], row["frames"]

    verified = replay(path, on_observation=observe)
    result = {
        "log": str(path),
        "replay": verified,
        "reference": reference,
        **counts,
        "logged_player_sources": dict(logged_sources),
        "new_player_sources": dict(new_sources),
        "changed_state_fields": dict(field_changes),
        "first_change": first_change,
    }
    if details:
        result["changes"] = changes
    if initial_forwards is not None:
        result["yolo_forwards"] = {
            size: detect.forward_counts[size] - initial_forwards[size] for size in (320, 416)
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path, nargs="+")
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--detector-device", default="cpu")
    parser.add_argument("--sprite-first", action="store_true")
    parser.add_argument(
        "--details",
        action="store_true",
        help="Include the index and differences for every changed observation",
    )
    args = parser.parse_args()
    # Third-party setup messages must not be mixed into the JSON report.
    with redirect_stdout(sys.stderr):
        detector = YoloDetector(args.weights, args.detector_device, args.sprite_first)
        result = {
            "weights": str(args.weights),
            **detector.metadata,
            "episodes": [audit(path, detector, details=args.details) for path in args.logs],
        }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
