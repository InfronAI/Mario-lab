"""Instrument the project's pinned Ultralytics detection trainer at its real batch boundaries."""

import math
from time import perf_counter

import torch
from ultralytics.models.yolo.detect import DetectionTrainer
from ultralytics.utils import RANK

from mario_lab.experiments.activity import record
from mario_lab.training.batch_history import BatchHistory


def finite(value):
    number = float(value)
    return number if math.isfinite(number) else None


class BatchDetectionTrainer(DetectionTrainer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.history = None
        self.step_hook = None
        if RANK in {-1, 0}:
            self.add_callback("on_train_start", self.start_monitor)
            self.add_callback("on_train_epoch_start", self.start_epoch_monitor)
            self.add_callback("on_train_batch_start", self.start_batch)
            self.add_callback("on_train_batch_end", self.record_batch)

    def train(self):
        try:
            return super().train()
        finally:
            if self.step_hook is not None:
                self.step_hook.remove()
            if self.history is not None:
                self.history.close()

    def start_monitor(self, trainer):
        self.history = BatchHistory(self.save_dir, self.start_epoch + 1)
        self.step_hook = self.optimizer.register_step_pre_hook(self.before_update)

    def start_epoch_monitor(self, trainer):
        record(f"Epoch {trainer.epoch + 1} / {trainer.epochs} · {trainer.save_dir}")
        self.batch_number = 0

    def start_batch(self, trainer):
        self.batch_number += 1
        self.batch_started = perf_counter()
        self.optimizer_stepped = False
        self.gradient_norm = None

    def before_update(self, optimizer, args, kwargs):
        # GradScaler has unscaled the gradients and Ultralytics has clipped them at this point.
        self.optimizer_stepped = True
        grads = [
            p.grad for group in optimizer.param_groups for p in group["params"] if p.grad is not None
        ]
        if grads:
            self.gradient_norm = torch.nn.utils.get_total_norm(grads).detach()

    def preprocess_batch(self, batch):
        prepared = super().preprocess_batch(batch)
        if self.history is not None:
            self.image_count, _, self.height, self.width = prepared["img"].shape
            self.object_count = prepared["cls"].shape[0]
        return prepared

    def record_batch(self, trainer):
        losses = dict(
            zip(self.loss_names, map(finite, self.loss_items.detach().cpu().tolist()), strict=True)
        )
        groups = []
        for group in self.optimizer.param_groups:
            settings = {k: finite(group[k]) for k in ("lr", "weight_decay", "momentum") if k in group}
            if "betas" in group:
                settings["betas"] = [finite(b) for b in group["betas"]]
            groups.append(settings)
        norm = finite(self.gradient_norm) if self.gradient_norm is not None else None
        self.history.append(
            {
                "epoch": self.epoch + 1,
                "batch": self.batch_number,
                "batches_in_epoch": len(self.train_loader),
                "images": self.image_count,
                "objects": self.object_count,
                "input_size": [self.width, self.height],
                "losses": losses,
                "optimizer": type(self.optimizer).__name__,
                "groups": groups,
                "accumulate": int(self.accumulate),
                "optimizer_step": self.optimizer_stepped,
                "clipped_grad_norm": norm,
                "batch_ms": (perf_counter() - self.batch_started) * 1000,
            }
        )
