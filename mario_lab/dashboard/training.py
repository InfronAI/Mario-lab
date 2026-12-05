"""Read detector run metrics, optimizer parameters and batch observations."""

import csv
import math

import yaml

from mario_lab.training.batch_history import FILENAME as BATCH_LOG
from mario_lab.training.batch_history import batch_snapshot


def training_runs(roots):
    runs = {}
    for group, root in roots:
        if not root.is_dir():
            continue
        dirs = {
            p.parent
            for filename in ("args.yaml", "results.csv", BATCH_LOG)
            for p in root.rglob(filename)
        }
        for directory in sorted(dirs):
            relative = directory.relative_to(root).as_posix()
            key = f"{group}/{relative}" if relative != "." else group
            runs[key] = directory
    return runs


def training_data(directory, batch=None):
    config = directory / "args.yaml"
    params = yaml.safe_load(config.read_text(encoding="utf-8")) if config.is_file() else {}
    result = directory / "results.csv"
    rows = []
    if result.is_file():
        # A trainer can be appending its last line while this snapshot is read.
        with result.open(encoding="utf-8-sig", newline="") as stream:
            complete_lines = (line for line in stream if line.endswith(("\n", "\r")))
            for row in csv.DictReader(complete_lines):
                try:
                    values = {k.strip(): float(v) for k, v in row.items()}
                except (AttributeError, TypeError, ValueError):
                    continue
                if "epoch" in values and all(math.isfinite(v) for v in values.values()):
                    rows.append(values)
    return {"params": params or {}, "epochs": rows, "batches": batch_snapshot(directory, batch)}
