"""Choose actions by matching the live RGB screen to successful demonstrations of the same stage."""

from hashlib import file_digest
from pathlib import Path

import numpy as np

from mario_lab.policies.route_models import (
    MODEL,
    REFINED_ROOT,
    ROUTE_CADENCE,
    ROUTE_ROOT,
    SELECTION_ROOT,
    route_checkpoint,
    route_fit_folder,
    route_limits,
    stage_models,
    validate_castle,
)
from mario_lab.simulation.game import CASTLE_STAGE, PAD_ACTIONS

# Keep the original policy module's checkpoint helpers available to existing callers.
__all__ = [
    "MATCH_AHEAD",
    "MATCH_BACK",
    "MODEL",
    "REFINED_ROOT",
    "ROUTE_ROOT",
    "SELECTION_ROOT",
    "STEP_COST",
    "SWITCH_COST",
    "CastlePolicy",
    "VisualRoutePolicy",
    "route_checkpoint",
    "route_fit_folder",
    "route_limits",
    "scene",
    "stage_models",
    "validate_castle",
]

MATCH_BACK = 5
MATCH_AHEAD = 6
STEP_COST = 0.8
SWITCH_COST = 0.5


def scene(image):
    # Average each 8x8 cell below the HUD. The fourth channel emphasizes red sprite pixels.
    field = image[32:240]
    rgb = field.reshape(26, 8, 32, 8, 3).sum(axis=(1, 3), dtype=np.uint16) // 64
    red = (field[:, :, 0] == 248) & (field[:, :, 1] == 56) & (field[:, :, 2] == 0)
    mask = red.reshape(26, 8, 32, 8).sum(axis=(1, 3), dtype=np.uint16) * 3
    return np.dstack((rgb, mask)).astype(np.uint8)


class VisualRoutePolicy:
    def __init__(self, model, stage):
        with Path(model).open("rb") as stream:
            self.digest = file_digest(stream, "sha256").hexdigest()
        with np.load(model, allow_pickle=False) as d:
            model_stage = d["stage"].item() if "stage" in d else CASTLE_STAGE
            if (
                model_stage != stage
                or d["version"].item() != 1
                or d["cadence"].item() != ROUTE_CADENCE
                or tuple(d["buttons"]) != PAD_ACTIONS
            ):
                raise ValueError(
                    f"Demonstration model does not match {stage} or uses an unsupported format"
                )
            self.delays = d["delays"].tolist()
            self.frames = np.split(d["scenes"].astype(np.int16), d["offsets"][1:-1])
            self.actions = np.split(d["actions"], d["offsets"][1:-1])
        self.positions = [0] * len(self.delays)
        self.current = None

    def choose_image(self, image):
        current = scene(image).astype(np.int16)
        choices = []
        for i, frames in enumerate(self.frames):
            expected = self.positions[i]
            lo, hi = max(0, expected - MATCH_BACK), min(len(frames), expected + MATCH_AHEAD + 1)
            ids = np.arange(lo, hi)
            diff = np.abs(frames[lo:hi] - current)
            # Most of a castle screen can be black. Include the cells with the largest
            # discrepancy so a moving actor influences the choice against a static wall.
            cells = diff.sum(axis=3).reshape(len(ids), -1)
            error = (cells.mean(axis=1) + np.partition(cells, -24, axis=1)[:, -24:].mean(axis=1)) / 4
            cost = error + STEP_COST * np.abs(ids - expected)
            slot = int(np.argmin(cost))
            step = int(ids[slot])
            self.positions[i] = min(step + 1, len(frames) - 1)
            score = float(cost[slot]) + (
                SWITCH_COST if self.current is not None and i != self.current else 0
            )
            choices.append((score, i, step, float(error[slot]), PAD_ACTIONS[self.actions[i][step]]))
        choices.sort()
        _, self.current, step, error, action = choices[0]
        return {
            "action": action,
            "candidates": list(dict.fromkeys(item[-1] for item in choices)),
            "probabilities": None,
            "route_delay": self.delays[self.current],
            "route_step": step,
            "route_error": round(error, 3),
        }


class CastlePolicy(VisualRoutePolicy):
    def __init__(self, model=MODEL):
        super().__init__(model, CASTLE_STAGE)
