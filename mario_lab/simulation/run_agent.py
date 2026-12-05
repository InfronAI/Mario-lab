import argparse
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from time import perf_counter

from mario_lab.policies.castle_policy import CastlePolicy, VisualRoutePolicy
from mario_lab.policies.decision import MODEL, REVISION, Policy
from mario_lab.policies.route_models import MODEL as CASTLE_MODEL
from mario_lab.policies.route_models import route_checkpoint, validate_castle
from mario_lab.policies.stage_policy import StagePolicy
from mario_lab.simulation.game import (
    ACTION_BUTTONS,
    STAGES,
    advance,
    env_id,
    frame_digest,
    make_env,
    positive,
    start_episode,
)
from mario_lab.vision.perception import YoloDetector, ram_boxes
from mario_lab.vision.rgb_geometry import RGBGeometryDetector
from mario_lab.vision.state_builder import SOLIDS, build_state


def render(image, boxes, decision, state, policy, frame, latency):
    import cv2

    rgb = cv2.resize(image, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    canvas = cv2.copyMakeBorder(rgb[:, :, ::-1].copy(), 0, 0, 0, 320, cv2.BORDER_CONSTANT)
    for b in boxes:
        x, y, right, bottom = (round(v * 2) for v in (b.left, b.top, b.right, b.bottom))
        color = (55, 220, 255) if b.label == "mario" else (150, 245, 125)
        cv2.rectangle(canvas, (x, y), (right, bottom), color, 1)
        cv2.putText(canvas, b.label, (x, max(12, y - 3)), 0, 0.42, color, 1)
    motion = f"{state['motion']} / {state['terrain']['kind']}" if state else "Player not visible"
    lines = [
        f"Frame {frame} | {policy}",
        motion,
        f"Decision {latency:.1f} ms",
        "",
        "Candidates",
    ]
    for name in decision["candidates"]:
        probability = (decision["probabilities"] or {}).get(name)
        score = "" if probability is None else f"  {probability:.3f}"
        lines.append(("> " if name == decision["action"] else "  ") + name + score)
    for idx, line in enumerate(lines + ["", "Esc / Q to stop"]):
        cv2.putText(
            canvas, line, (rgb.shape[1] + 12, 26 + idx * 25), 0, 0.52, (230, 230, 230), 1, cv2.LINE_AA
        )
    window = "Mario-lab"
    cv2.imshow(window, canvas)
    key = cv2.waitKey(max(1, round(1000 * (state["frames_per_action"] if state else 5) / 60))) & 255
    return key not in (27, ord("q")) and cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) >= 1


def show_result(image, reason, x):
    import cv2

    result = cv2.resize(image[:, :, ::-1], None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    canvas = cv2.copyMakeBorder(result, 0, 42, 0, 0, cv2.BORDER_CONSTANT)
    label = "Flag reached" if reason == "flag_get" else reason.replace("_", " ").capitalize()
    cv2.putText(
        canvas,
        f"{label}   |   World x {x}",
        (12, result.shape[0] + 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (240, 240, 240),
        1,
        cv2.LINE_AA,
    )
    cv2.imshow("Mario-lab", canvas)
    cv2.waitKey(1200)


def run(args, detect, policy, env, log, *, on_record=None, on_intermediate=None, should_stop=None):
    def record(event, rgb=None, **fields):
        row = dict(event=event, **fields)
        print(json.dumps(row, allow_nan=False), file=log, flush=True)
        if on_record is not None:
            on_record(row, rgb)

    opening_components = {}
    image, info, delay = start_episode(
        env, args.seed, getattr(args, "start_delay", 0), reward_components=opening_components
    )
    geometry = isinstance(detect, RGBGeometryDetector)
    if geometry:
        detect.reset_history(args.frames_per_action)
    perception = "ram"
    if args.weights:
        perception = "yolo+rgb-geometry" if geometry else "yolo+sprite"
        if args.ram_terrain:
            perception += "+ram_terrain"
    record(
        "start",
        log_version=3 if delay else 2,
        **({"start_delay": delay, "opening_reward_components": opening_components} if delay else {}),
        env=env_id(getattr(args, "stage", "1-1")),
        **({"policy_params": policy.params} if isinstance(policy, StagePolicy) else {}),
        **({"castle_sha256": policy.digest} if args.policy == "castle" else {}),
        **({"route_sha256": policy.digest, "policy_input": "rgb"} if args.policy == "route" else {}),
        seed=args.seed,
        policy=args.policy,
        mode="visual_match"
        if isinstance(policy, VisualRoutePolicy)
        else "trained"
        if isinstance(policy, StagePolicy)
        else args.candidate_mode,
        perception=perception,
        weights=str(args.weights) if args.weights else None,
        **(detect.metadata if isinstance(detect, YoloDetector) else {}),
        model=f"{MODEL}@{REVISION}" if args.policy == "laya" else None,
        decision_device=policy.device if isinstance(policy, Policy) else None,
        frames_per_action=args.frames_per_action,
        max_decisions=args.max_decisions,
        x=info["x_pos"],
    )
    frame = delay["frames"] if delay else 0
    elapsed = 0
    previous, last_action = None, "no_op"
    reason = delay["end_reason"] if delay else None
    for idx in range(0 if reason else args.max_decisions):
        if should_stop is not None and should_stop():
            reason = "user_exit"
            break
        start = perf_counter()
        boxes = detect(image) if detect else ram_boxes(image, info, env.unwrapped.ram)
        if args.ram_terrain:
            terrain = ram_boxes(image, info, env.unwrapped.ram)
            boxes = [b for b in boxes if b.label not in SOLIDS] + [
                b for b in terrain if b.label in SOLIDS
            ]
        state = build_state(
            boxes,
            image.shape[1],
            previous,
            elapsed,
            last_action,
            args.frames_per_action,
            pipe_entry=isinstance(policy, StagePolicy) and policy.pipe_entry,
        )
        perceived = perf_counter()
        observation = {
            "index": idx,
            "rgb_digest": frame_digest(image),
            "frame": frame,
            "x_before": info["x_pos"],
            "boxes": [asdict(b) for b in boxes],
            "perception_ms": round((perceived - start) * 1000, 3),
        }
        if state is None and not isinstance(policy, VisualRoutePolicy):
            reason = "mario_missing"
            from PIL import Image

            failure_frame = Path(log.name).with_suffix(".missing.png")
            Image.fromarray(image).save(failure_frame)
            record("perception_failure", image, **observation, image=failure_frame.name)
            break
        decision_start = perf_counter()
        decision = (
            policy.choose_image(image)
            if isinstance(policy, VisualRoutePolicy)
            else policy.choose(state)
        )
        latency = round((perf_counter() - decision_start) * 1000, 3)
        if args.show and not render(image, boxes, decision, state, args.policy, frame, latency):
            reason = "user_exit"
            break
        last_action = decision["action"]
        observed_image = image.copy() if on_record is not None else None
        if geometry and args.frames_per_action == 1:
            detect.observe_preceding(image)
        components = {}
        image, info, reward, elapsed, max_x, ending = advance(
            env,
            last_action,
            args.frames_per_action,
            start_frame=frame,
            on_intermediate=on_intermediate,
            on_penultimate=detect.observe_preceding if geometry else None,
            reward_components=components,
        )
        record(
            "step",
            observed_image,
            **observation,
            state=state,
            **decision,
            buttons=ACTION_BUTTONS[last_action],
            decision_ms=latency,
            frames=elapsed,
            x_after=info["x_pos"],
            max_x=max_x,
            y_after=info["y_pos"],
            reward=reward,
            reward_components=components,
            flag_get=info["flag_get"],
            end_reason=ending,
        )
        previous = state
        frame += elapsed
        if ending:
            reason = ending
            break
    if reason is None:
        reason = "decision_limit"
    record(
        "end",
        image,
        reason=reason,
        frames=frame,
        x=info["x_pos"],
        flag_get=info["flag_get"],
        rgb_digest=frame_digest(image),
    )
    if args.show and reason != "user_exit":
        show_result(image, reason, info["x_pos"])
    return reason


def load_detector(args):
    device = getattr(args, "detector_device", "cpu")
    if getattr(args, "rgb_geometry", False):
        return RGBGeometryDetector(args.weights, args.stage, device)
    if args.weights:
        return YoloDetector(args.weights, device, getattr(args, "sprite_first", False))
    return None


def load_policy(args):
    if args.policy == "route":
        return VisualRoutePolicy(
            route_checkpoint(args.stage, args.frames_per_action, getattr(args, "route_model", None)),
            args.stage,
        )
    if args.policy == "castle":
        validate_castle(args.stage, args.frames_per_action)
        return CastlePolicy(getattr(args, "castle_model", CASTLE_MODEL))
    if args.policy == "trained":
        return StagePolicy.load(args.stage)
    return Policy(
        args.policy,
        args.candidate_mode,
        args.seed,
        args.decision_device,
        getattr(args, "allow_model_downloads", False),
    )


def main():
    p = argparse.ArgumentParser(
        description="Play one synchronous NES episode; defaults to RAM + rules."
    )
    p.add_argument("--stage", choices=STAGES, default="1-1")
    p.add_argument("--weights", type=Path, help="Mario YOLO weights; omit for the SMB1 RAM baseline")
    p.add_argument(
        "--ram-terrain",
        action="store_true",
        help="Use RAM for ground, blocks and pipes alongside YOLO sprite detections",
    )
    p.add_argument(
        "--rgb-geometry", action="store_true", help="Use fitted RGB player and tile geometry with YOLO"
    )
    p.add_argument(
        "--policy", choices=("rules", "random", "laya", "trained", "castle", "route"), default="rules"
    )
    p.add_argument(
        "--castle-model", type=Path, default=CASTLE_MODEL, help="8-4 visual demonstration model"
    )
    p.add_argument("--route-model", type=Path, help="Fitted visual demonstration model for this stage")
    p.add_argument("--candidate-mode", choices=("filtered", "all"), default="filtered")
    p.add_argument("--detector-device", default="cpu")
    p.add_argument(
        "--sprite-first",
        action="store_true",
        help="Try the native sprite colors before YOLO at 416 pixels",
    )
    p.add_argument("--decision-device", default="cpu")
    p.add_argument("--allow-model-downloads", action="store_true")
    p.add_argument("--frames-per-action", type=positive, default=5)
    p.add_argument("--max-decisions", type=positive, default=500)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument(
        "--start-delay",
        type=int,
        default=0,
        metavar="STEPS",
        help="NES steps to wait before the first decision",
    )
    p.add_argument("--show", action="store_true")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if args.start_delay < 0:
        p.error("--start-delay must be nonnegative")
    if args.ram_terrain and not args.weights:
        p.error("--ram-terrain requires --weights")
    if args.sprite_first and not args.weights:
        p.error("--sprite-first requires --weights")
    if args.rgb_geometry and (not args.weights or args.sprite_first or args.ram_terrain):
        p.error("--rgb-geometry requires --weights and its own RGB terrain and player handling")
    if args.policy == "castle":
        try:
            validate_castle(args.stage, args.frames_per_action)
        except ValueError as exc:
            p.error(str(exc))
    detect = load_detector(args)
    policy = load_policy(args)
    output = args.output or Path("runs") / datetime.now().strftime("episode-%Y%m%d-%H%M%S-%f.jsonl")
    output.parent.mkdir(parents=True, exist_ok=True)
    env = make_env(args.stage)
    try:
        with output.open("x", encoding="utf-8") as log:
            reason = run(args, detect, policy, env, log)
    finally:
        env.close()
        if args.show:
            import cv2

            cv2.destroyAllWindows()
    print(f"{reason} | {output}")


if __name__ == "__main__":
    main()
