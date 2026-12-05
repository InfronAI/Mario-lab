"""Reproduce a logged episode without model inference, optionally export its last observations."""

import argparse
import json
from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from mario_lab.policies.castle_policy import CastlePolicy, VisualRoutePolicy
from mario_lab.policies.decision import Policy
from mario_lab.policies.route_models import MODEL as CASTLE_MODEL
from mario_lab.policies.route_models import route_checkpoint
from mario_lab.policies.stage_policy import StagePolicy
from mario_lab.simulation.game import (
    ACTION_BUTTONS,
    advance,
    frame_digest,
    make_env,
    positive,
    stage_from_env,
    start_episode,
)
from mario_lab.simulation.run_agent import render, show_result
from mario_lab.vision.collect_frames import write_labels
from mario_lab.vision.perception import ram_boxes
from mario_lab.vision.state_builder import Box, build_state


def replay(
    path,
    out=None,
    last=8,
    show=False,
    *,
    on_observation=None,
    on_record=None,
    on_intermediate=None,
    on_audio=None,
    at_decision=None,
    check_controller=False,
    castle_model=CASTLE_MODEL,
    route_model=None,
):
    """Verify a trajectory. on_record streams verified records with reconstructed action rewards."""
    if at_decision is not None and (out is None or at_decision < 0):
        raise ValueError("at_decision requires an export directory and a nonnegative index")
    if out is not None and out.exists():
        raise FileExistsError(out)
    samples = deque(maxlen=last)
    frame = decisions = checked_images = 0
    expected_end = None
    finished = False
    previous_state, previous_action, elapsed = None, "no_op", 0
    checked_states = 0

    def check(row, **actual):
        for key, value in actual.items():
            if row[key] != value:
                raise ValueError(f"frame {frame}: recorded {key}={row[key]!r}, replay got {value!r}")

    def observe(row):
        nonlocal checked_images
        if version >= 2 and "rgb_digest" not in row:
            raise ValueError(f"frame {frame}: missing RGB digest in version {version} log")
        if "rgb_digest" in row:
            check(row, rgb_digest=frame_digest(image))
            checked_images += 1
        selected = at_decision is None or row.get("index") == at_decision
        if out is not None and selected and (not samples or samples[-1][0] != frame):
            samples.append((frame, image.copy(), ram_boxes(image, info, env.unwrapped.ram)))
        if on_observation is not None:
            on_observation(start, row, image)

    env = None
    try:
        with path.open(encoding="utf-8") as log:
            start = json.loads(log.readline())
            check(start, event="start")
            env = make_env(stage_from_env(start["env"]))
            if on_audio is not None:
                from mario_lab.simulation.nes_sound import SoundEnv

                env = SoundEnv(env, on_audio)
            rules = None
            if check_controller:
                if start["policy"] == "castle":
                    rules = CastlePolicy(castle_model)
                    check(start, castle_sha256=rules.digest)
                elif start["policy"] == "route":
                    stage = stage_from_env(start["env"])
                    rules = VisualRoutePolicy(
                        route_checkpoint(
                            stage, start["frames_per_action"], route_model, digest=start["route_sha256"]
                        ),
                        stage,
                    )
                    check(start, route_sha256=rules.digest)
                elif start["policy"] == "trained":
                    rules = StagePolicy(start["policy_params"])
                else:
                    rules = Policy("rules", start["mode"])
            version = start.get("log_version", 1)
            if version not in (1, 2, 3):
                raise ValueError(f"Unsupported episode log version: {version}")
            start_delay = 0
            if version == 3:
                opening = start.get("start_delay")
                start_delay = opening.get("requested_frames") if isinstance(opening, dict) else None
                if type(start_delay) is not int or start_delay < 1:
                    raise ValueError("Version 3 log requires a positive start delay")
            elif "start_delay" in start:
                raise ValueError("Unexpected start delay in a legacy log")
            opening_components = {}
            image, info, opening = start_episode(
                env, start["seed"], start_delay, reward_components=opening_components
            )
            if opening:
                check(start, start_delay=opening)
                if "opening_reward_components" in start:
                    check(start, opening_reward_components=opening_components)
                frame, expected_end = opening["frames"], opening["end_reason"]
                checked_images += 1
            check(start, x=info["x_pos"])
            if on_record is not None:
                on_record(
                    {**start, **({"opening_reward_components": opening_components} if opening else {})},
                    None,
                )
            for line in log:
                row = json.loads(line)
                event = row["event"]
                if finished:
                    raise ValueError("Unexpected data after end of episode")
                if event == "end":
                    check(row, x=info["x_pos"], frames=frame, flag_get=info["flag_get"])
                    if expected_end:
                        check(row, reason=expected_end)
                    elif row["reason"] == "decision_limit":
                        check(start, max_decisions=decisions)
                    elif row["reason"] != "user_exit":
                        raise ValueError(f"frame {frame}: unexpected ending {row['reason']!r}")
                    observe(row)
                    if on_record is not None:
                        on_record(row, image)
                    if show:
                        show_result(image, row["reason"], info["x_pos"])
                    finished = True
                    continue
                if expected_end or event not in {"step", "perception_failure"}:
                    raise ValueError(f"frame {frame}: unexpected {event!r}")
                check(row, index=decisions, frame=frame, x_before=info["x_pos"])
                observe(row)
                if rules or show:
                    boxes = [Box(**box) for box in row["boxes"]]
                if rules:
                    previous_state = build_state(
                        boxes,
                        image.shape[1],
                        previous_state,
                        elapsed,
                        previous_action,
                        start["frames_per_action"],
                        pipe_entry=isinstance(rules, StagePolicy) and rules.pipe_entry,
                    )
                    if isinstance(rules, VisualRoutePolicy):
                        check(row, event="step", state=previous_state, **rules.choose_image(image))
                    elif (previous_state is None) != (event == "perception_failure"):
                        raise ValueError(
                            f"frame {frame}: recorded player visibility differs from the controller"
                        )
                    elif previous_state is not None:
                        check(row, state=previous_state)
                        expected = rules.choose(previous_state)
                        check(row, candidates=expected["candidates"])
                        if start["policy"] == "laya" and "model_inferred" in row:
                            check(row, model_inferred=len(expected["candidates"]) > 1)
                        if start["policy"] in ("rules", "trained"):
                            check(row, action=expected["action"])
                        elif row["action"] not in expected["candidates"]:
                            raise ValueError(
                                f"frame {frame}: recorded action is outside the controller candidates"
                            )
                    checked_states += 1
                if event == "perception_failure":
                    expected_end = "mario_missing"
                    if on_record is not None:
                        on_record(row, image)
                    continue
                action = row["action"]
                check(row, buttons=ACTION_BUTTONS[action])
                if show:
                    show = render(
                        image,
                        boxes,
                        row,
                        row["state"],
                        f"Replay / {start['policy']}",
                        frame,
                        row["decision_ms"],
                    )
                    if not show:
                        import cv2

                        cv2.destroyAllWindows()
                observed_image = image.copy() if on_record is not None else None
                components = {} if on_record is not None or "reward_components" in row else None
                image, info, reward, count, max_x, expected_end = advance(
                    env,
                    action,
                    start["frames_per_action"],
                    start_frame=frame,
                    on_intermediate=on_intermediate,
                    reward_components=components,
                )
                check(
                    row,
                    frames=count,
                    x_after=info["x_pos"],
                    y_after=info["y_pos"],
                    reward=reward,
                    max_x=max_x,
                    flag_get=info["flag_get"],
                    end_reason=expected_end,
                )
                if "reward_components" in row:
                    check(row, reward_components=components)
                if on_record is not None:
                    on_record({**row, "reward_components": components}, observed_image)
                frame += count
                decisions += 1
                previous_action, elapsed = action, count
        if not finished:
            raise ValueError("Incomplete episode: missing end record")
    finally:
        if env is not None:
            env.close()
        if show:
            import cv2

            cv2.destroyAllWindows()

    if out is not None:
        if at_decision is not None and not samples:
            raise ValueError(f"No observation at decision {at_decision}")
        out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=out.parent) as temporary:
            dataset = Path(temporary) / "capture"
            (dataset / "images").mkdir(parents=True)
            for number, rgb, boxes in samples:
                Image.fromarray(rgb).save(dataset / "images" / f"{number:07d}.png")
                write_labels(dataset / "labels" / f"{number:07d}.txt", rgb.shape, boxes)
            dataset.rename(out)
    return {
        "decisions": decisions,
        "frames": frame,
        "reason": row["reason"],
        "checked_images": checked_images,
        **({"checked_controller_observations": checked_states} if check_controller else {}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument(
        "--out", type=Path, help="New directory for RGB frames and RAM-derived YOLO labels"
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--last", type=positive, default=8, help="Number of distinct final observations to export"
    )
    selection.add_argument(
        "--at-decision", type=int, help="Export only this zero-based observation index"
    )
    parser.add_argument("--show", action="store_true", help="Show the recorded choices while replaying")
    parser.add_argument(
        "--check-controller",
        action="store_true",
        help="Rebuild states and candidates from the recorded boxes with the current controller",
    )
    parser.add_argument("--castle-model", type=Path, default=CASTLE_MODEL)
    parser.add_argument("--route-model", type=Path, help="Visual route model for this stage")
    args = parser.parse_args()
    if args.at_decision is not None and (args.out is None or args.at_decision < 0):
        parser.error("--at-decision requires --out and a nonnegative index")
    print(
        json.dumps(
            replay(
                args.log,
                args.out,
                args.last,
                args.show,
                at_decision=args.at_decision,
                check_controller=args.check_controller,
                castle_model=args.castle_model,
                route_model=args.route_model,
            )
        )
    )


if __name__ == "__main__":
    main()
