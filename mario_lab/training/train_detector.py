"""Train a Mario YOLO detector and record batch metrics for the WebUI."""

import argparse
import ast

from mario_lab.paths import PROJECT_ROOT


def option(text):
    key, sep, value = text.partition("=")
    if not sep or not key or not value:
        raise argparse.ArgumentTypeError("expected key=value")
    literals = {"true": True, "false": False, "none": None}
    if value.lower() in literals:
        return key, literals[value.lower()]
    try:
        return key, ast.literal_eval(value)
    except (SyntaxError, ValueError):
        return key, value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "options",
        nargs="*",
        type=option,
        metavar="key=value",
        help="Ultralytics detection training arguments, e.g. data=configs/dataset.yaml batch=8",
    )
    args = parser.parse_args()
    from ultralytics import YOLO

    from mario_lab.training.batch_trainer import BatchDetectionTrainer

    root = PROJECT_ROOT
    settings = {
        "data": str(root / "configs/dataset.yaml"),
        "project": str(root / "runs/detect"),
        "name": "mario",
        "imgsz": 320,
        "batch": 8,
        **dict(args.options),
    }
    model = settings.pop("model", str(root / "models/mario-1-1.pt"))
    detector = YOLO(model, task="detect")
    threads = settings.pop("cpu_threads", None)
    if threads is not None:
        if type(threads) is not int or threads < 1:
            parser.error("cpu_threads must be a positive integer")
        import torch

        detector.add_callback(
            "on_pretrain_routine_start", lambda trainer: torch.set_num_threads(threads)
        )
    detector.train(trainer=BatchDetectionTrainer, **settings)


if __name__ == "__main__":
    main()
