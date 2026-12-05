"""Validate live episode options and stream emulator frames, audio and decisions."""

import base64
import io
from types import SimpleNamespace

from PIL import Image

from mario_lab.paths import PROJECT_ROOT
from mario_lab.policies.route_models import route_checkpoint, validate_castle
from mario_lab.simulation.game import STAGES

ROOT = PROJECT_ROOT
WEIGHTS = ROOT / "models/mario-all-stages.pt"
ORIGINAL_WEIGHTS = ROOT / "models/mario-1-1.pt"


def packet(row, image):
    if image is None:
        return row
    buffer = io.BytesIO()
    Image.fromarray(image).save(buffer, format="PNG", compress_level=1)
    return {**row, "rgb": base64.b64encode(buffer.getvalue()).decode("ascii")}


def episode_stream(emit, all_frames):
    # Action outcomes are known after the hold. Stream the decision image first,
    # then its interior frames, while keeping at most one hold in memory.
    pending = []

    def motion(frame, image, info):
        pending.append(packet({"event": "motion", "frame": frame, "x": info["x_pos"]}, image))

    def record(row, image):
        emit(row, image)
        if row["event"] == "step":
            for sample in pending:
                emit(sample, None)
            pending.clear()

    return record, motion if all_frames else None


def live_options(data):
    stage = data.get("stage", "1-1")
    policy = data.get("policy", "rules")
    perception = data.get("perception", "ram")
    device = data.get("device", "cpu")
    mode = data.get("mode", "filtered")
    if (
        stage not in STAGES
        or policy not in ("rules", "laya", "random", "trained", "castle", "route")
        or perception not in ("yolo", "ram", "joint", "legacy", "geometry")
        or device not in ("cpu", "mps")
        or mode not in ("filtered", "all")
    ):
        raise ValueError("模拟配置无效")

    def number(key, default, lo, hi):
        n = data.get(key, default)
        if type(n) is not int or not lo <= n <= hi:
            raise ValueError(f"{key} 应在 {lo}–{hi} 之间")
        return n

    cadence = number("cadence", 5, 1, 30)
    if policy == "castle":
        validate_castle(stage, cadence)
    if policy == "route":
        route_checkpoint(stage, cadence)
    return SimpleNamespace(
        stage=stage,
        policy=policy,
        candidate_mode=mode,
        weights={
            "yolo": ORIGINAL_WEIGHTS if stage == "1-1" else WEIGHTS,
            "joint": WEIGHTS,
            "geometry": WEIGHTS,
            "legacy": ORIGINAL_WEIGHTS,
        }.get(perception),
        rgb_geometry=perception == "geometry",
        ram_terrain=False,
        decision_device=device,
        show=False,
        seed=number("seed", 0, 0, 2**32 - 1),
        start_delay=number("delay", 0, 0, 12000),
        frames_per_action=cadence,
        max_decisions=number("limit", 500, 1, 2000),
    )
