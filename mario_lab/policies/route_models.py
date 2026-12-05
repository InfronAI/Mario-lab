"""Locate fitted route artifacts and validate their stage and action cadence."""

import json
from hashlib import file_digest
from pathlib import Path

from mario_lab.paths import PROJECT_ROOT
from mario_lab.simulation.game import CASTLE_STAGE, STAGES

ROUTE_CADENCE = 5
CASTLE_ROUTES = PROJECT_ROOT / "models/castle-routes.json"
MODEL = PROJECT_ROOT / "models/castle-visual.npz"
ROUTE_ROOT = MODEL.parent / "stage-routes"
REFINED_ROOT = MODEL.parent / "stage-routes-refined"
SELECTION_ROOT = MODEL.parent / "stage-route-selection"


def route_fit_folder(root, stage):
    primary = root / stage
    focused = primary / "focused"
    return focused if (focused / "fit.json").is_file() else primary


def stage_models(stage):
    folders = (
        SELECTION_ROOT / stage,
        REFINED_ROOT / stage / "focused",
        REFINED_ROOT / stage,
        ROUTE_ROOT / stage,
    )
    return [path for folder in folders if (path := folder / "visual.npz").is_file()]


def route_limits():
    limits = {}
    for stage in STAGES:
        models = stage_models(stage)
        if models:
            fit = models[0].with_name("fit.json")
            limits[stage] = json.loads(fit.read_text())["limit"]
    return limits


def route_checkpoint(stage, cadence, model=None, *, digest=None):
    if stage not in STAGES or cadence != ROUTE_CADENCE:
        raise ValueError("逐关路线模仿使用每次按键 5 步")
    paths = stage_models(stage) if model is None else [Path(model)]
    if not paths or not paths[0].is_file():
        raise ValueError(f"{stage} 尚无可用的路线示范模型")
    if digest is not None and len(paths) > 1:
        for path in paths:
            with path.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() == digest:
                    return path
    return paths[0]


def validate_castle(stage, cadence):
    if stage != CASTLE_STAGE or cadence != ROUTE_CADENCE:
        raise ValueError("终点城堡路线策略使用 8-4 和每次按键 5 步")


def original_fit(stage):
    if stage == CASTLE_STAGE:
        return CASTLE_ROUTES, MODEL
    for root in (REFINED_ROOT, ROUTE_ROOT):
        folder = route_fit_folder(root, stage)
        if (folder / "visual.npz").is_file():
            return folder / "fit.json", folder / "visual.npz"
    raise ValueError(f"No winning demonstration for {stage}")
