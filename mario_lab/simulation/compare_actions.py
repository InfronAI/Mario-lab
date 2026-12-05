"""Change one decision in a verified NES replay and compare equal-length continuations."""

import argparse
import json
from pathlib import Path

from mario_lab.simulation.game import (
    ACTIONS,
    PAD_ACTIONS,
    advance,
    frame_digest,
    make_env,
    positive,
    stage_from_env,
    start_episode,
)
from mario_lab.simulation.replay import replay


def compare_actions(path, index, horizon):
    replay(path)
    with path.open(encoding="utf-8") as log:
        start = json.loads(next(log))
        rows = (json.loads(line) for line in log)
        steps = [row for row in rows if row["event"] == "step"]
    if not 0 <= index < len(steps):
        raise ValueError(f"decision index {index} outside 0..{len(steps) - 1}")
    if horizon < 1:
        raise ValueError("horizon must be positive")
    prefix = steps[:index]
    window = steps[index : index + horizon]
    first = window[0]
    budget = sum(row["frames"] for row in window)
    outcomes = {}
    start_delay = start.get("start_delay", {}).get("requested_frames", 0)
    env = make_env(stage_from_env(start["env"]))
    try:
        for alternative in (
            PAD_ACTIONS if start.get("policy_params", {}).get("skip_pipes") is not None else ACTIONS
        ):
            image, info, _ = start_episode(env, start["seed"], start_delay)
            for row in prefix:
                image, info, *_ = advance(env, row["action"], row["frames"])
            if info["x_pos"] != first["x_before"] or (
                "rgb_digest" in first and frame_digest(image) != first["rgb_digest"]
            ):
                raise ValueError(f"Could not reproduce decision {index}")
            frames = 0
            peak = info["x_pos"]
            for offset, row in enumerate(window):
                action = row["action"] if offset else alternative
                _, info, _, elapsed, max_x, reason = advance(env, action, row["frames"])
                frames += elapsed
                peak = max(peak, max_x)
                if reason:
                    break
            if alternative == first["action"] and (
                frames != budget
                or info["x_pos"] != window[-1]["x_after"]
                or reason != window[-1]["end_reason"]
            ):
                raise ValueError("Original action did not reproduce the recorded continuation")
            outcomes[alternative] = {
                "frames": frames,
                "end": reason or "window_end",
                "final_x": info["x_pos"],
                "max_x": peak,
            }
    finally:
        env.close()
    return {
        "index": index,
        "frame": first["frame"],
        "x_before": first["x_before"],
        "original_action": first["action"],
        "original_candidates": first["candidates"],
        "window_decisions": len(window),
        "window_frames": budget,
        "outcomes": outcomes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument(
        "--decision", required=True, type=int, help="Zero-based index from the trajectory"
    )
    parser.add_argument(
        "--horizon",
        type=positive,
        default=12,
        help="Maximum recorded decisions, including the replacement",
    )
    args = parser.parse_args()
    print(json.dumps(compare_actions(args.log, args.decision, args.horizon), indent=2))


if __name__ == "__main__":
    main()
