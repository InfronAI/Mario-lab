"""Recognize SMB's native pixel geometry from RGB frames using training-time tile and sprite samples."""

from dataclasses import replace
from hashlib import file_digest
from pathlib import Path

import numpy as np

from mario_lab.paths import PROJECT_ROOT
from mario_lab.simulation.game import STAGES
from mario_lab.vision.perception import YoloDetector, find_player_sprite
from mario_lab.vision.state_builder import SOLIDS, Box

ASSET = PROJECT_ROOT / "models/rgb-geometry.npz"
TILE_LABELS = ("", "ground", "block", "pipe", "flag")
PLAYER_COLORS = ((172, 124, 0), (248, 56, 0), (252, 160, 68))
# Distinguish the floor from visually identical castle or underground wall tiles.
FLOOR_BIT = 1 << 32


def sprite_colors(image):
    import cv2

    result = np.zeros(image.shape[:2], dtype=np.uint8)
    for code, color in enumerate(PLAYER_COLORS, 1):
        result[cv2.inRange(image, color, color) != 0] = code
    return result


def tile_keys(image):
    """Hash 36 pixels per 16x16 tile, for all 16 horizontal phases of the NES scroll."""
    if image.shape != (240, 256, 3):
        raise ValueError("Native geometry needs a 256 × 240 RGB frame")
    rgb = image.astype(np.uint32)
    pixels = (rgb[:, :, 0] << 16) | (rgb[:, :, 1] << 8) | rgb[:, :, 2]
    keys = np.zeros((13, 241), dtype=np.uint32)
    textured = np.zeros_like(keys, dtype=bool)
    origin = pixels[32::16, :241]
    for y in (0, 2, 5, 9, 13, 15):
        for x in (0, 2, 5, 9, 13, 15):
            samples = pixels[32 + y :: 16, x : x + 241]
            textured |= samples != origin
            keys = (keys * 16777619) ^ samples
    keys = keys.astype(np.uint64)
    keys[11:] += FLOOR_BIT
    return keys, textured


class GeometryTemplates:
    def __init__(self, path, stage):
        with np.load(path, allow_pickle=False) as data:
            if data["version"].item() != 1 or tuple(data["stages"].tolist()) != STAGES:
                raise ValueError("Unsupported RGB geometry checkpoint")
            self.keys = data["keys"]
            self.classes = data["labels"][STAGES.index(stage)]
            self.patterns = []
            for sprite in data["sprites"]:
                ys, xs = np.where(sprite != 0)
                probes = []
                for code in (2, 1, 3):
                    py, px = np.where(sprite == code)
                    for i in (len(py) // 4, len(py) // 2, 3 * len(py) // 4):
                        probes.append((px[i], py[i], code))
                self.patterns.append((probes, ys, xs, sprite[ys, xs]))

    def player(self, image):
        colors = sprite_colors(image)
        red_y, red_x = np.where(colors == 2)
        matches = []
        for probes, ys, xs, expected in self.patterns:
            x, y = red_x - probes[0][0], red_y - probes[0][1]
            visible = (x >= 0) & (x <= 240) & (y >= 0) & (y <= 224)
            x, y = x[visible], y[visible]
            for dx, dy, color in probes[1:]:
                if not len(x):
                    break
                keep = colors[y + dy, x + dx] == color
                x, y = x[keep], y[keep]
            for left, top in zip(x.tolist(), y.tolist(), strict=True):
                agreement = np.mean(colors[top + ys, left + xs] == expected)
                if agreement >= 0.95:
                    matches.append((agreement, len(xs), left, top))
        if matches:
            _, _, left, top = max(matches)
            if all(abs(left - x) <= 3 and abs(top - y) <= 3 for _, _, x, y in matches):
                return Box("mario", left + 3, top + 3, left + 13, top + 15, source="rgb-template")
        return find_player_sprite(image)

    def tiles(self, image):
        keys, textured = tile_keys(image)
        index = np.searchsorted(self.keys, keys)
        labels = np.where(keys == self.keys[index], self.classes[index], -1)
        votes = (labels >= 0) * textured * (1 + 2 * (labels > 0))
        scores = [int(votes[:, phase::16].sum()) for phase in range(16)]
        phase = int(np.argmax(scores))
        return phase, labels[:, phase::16], scores[phase]


class TerrainMemory:
    def __init__(self):
        self.previous = None
        self.phase = 0
        self.scroll = 0
        self.cells = {}

    def align(self, image, phase, cadence):
        if self.previous is None:
            self.scroll = (-phase) % 16
        else:
            # The same phase can recur after a whole tile of motion between decisions.
            minimum = (self.phase - phase) % 16
            offsets = range(minimum, max(minimum, min(128, 4 * cadence)) + 1, 16)
            right = min(220, 256 - offsets[-1])
            sample = image[40:232:4, 20:right:3]
            errors = [
                np.count_nonzero(sample != self.previous[40:232:4, 20 + dx : right + dx : 3])
                for dx in offsets
            ]
            best = int(np.argmin(errors))
            if errors[best] > 0.4 * sample.size:
                self.cells.clear()
            self.scroll += offsets[best]
        self.previous = image.copy()
        self.phase = phase

    def boxes(self, image, detections, tiles, prior_phase, cadence):
        phase, grid, score = tiles
        if score < 8:
            self.previous = None
            self.cells.clear()
            return [
                replace(b, top=round(b.top / 16) * 16, bottom=round(b.bottom / 16) * 16)
                for b in detections
                if b.label in SOLIDS and round(b.bottom / 16) > round(b.top / 16)
            ]
        self.align(image, phase, cadence)
        shift = (prior_phase - phase) % 16 if prior_phase is not None else 0
        if shift > 4:
            shift = 0
        result, above = [], {}
        for i, row in enumerate(grid.tolist()):
            spans = []
            y = 32 + i * 16
            for j in range(-1, len(row) + 1):
                x = phase + j * 16
                if x + 16 <= 0 or x >= 256:
                    continue
                tile = row[j] if 0 <= j < len(row) else -1
                key = ((self.scroll + x) // 16, i)
                if tile >= 0:
                    self.cells[key] = tile
                else:
                    tile = self.cells.get(key, -1)
                if tile < 0:
                    center = max(0, min(255, x + 8))
                    tile = next(
                        (
                            TILE_LABELS.index(b.label)
                            for b in detections
                            if b.label in TILE_LABELS
                            and b.left - 1 <= center < b.right + 1
                            and b.top <= y + 8 < b.bottom
                        ),
                        0,
                    )
                left, right = max(0, x - shift), min(256, x + 16 - shift)
                if not tile or right <= left:
                    continue
                if spans and spans[-1][0] == tile and spans[-1][2] == left:
                    spans[-1] = (tile, spans[-1][1], right)
                else:
                    spans.append((tile, left, right))
            current = {}
            for span in spans:
                tile, left, right = span
                index = above.get(span)
                if index is None:
                    index = len(result)
                    result.append(Box(TILE_LABELS[tile], left, y, right, y + 16, source="rgb-terrain"))
                else:
                    result[index] = replace(result[index], bottom=y + 16)
                current[span] = index
            above = current
        return result


class RGBGeometryDetector(YoloDetector):
    def __init__(self, weights, stage, device="cpu", templates=ASSET):
        super().__init__(weights, device)
        self.templates = GeometryTemplates(templates, stage)
        with Path(templates).open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        self.metadata.update(
            geometry_version=1, geometry_sha256=digest, player_fallback="rgb-template+palette+yolo"
        )
        self.reset_history(5)

    def reset_history(self, cadence):
        self.cadence = cadence
        self.previous_player = self.previous_phase = None
        self.terrain = TerrainMemory()

    def observe_preceding(self, image):
        self.previous_player = self.templates.player(image)
        phase, _, score = self.templates.tiles(image)
        self.previous_phase = phase if score >= 8 else None

    def __call__(self, image):
        player = self.templates.player(image)
        boxes = self.detect(image[:, :, ::-1].copy(), 320) if player else super().__call__(image)
        terrain = self.terrain.boxes(
            image, boxes, self.templates.tiles(image), self.previous_phase, self.cadence
        )
        actors = [b for b in boxes if b.label == "enemy"]
        if player is None:
            return [*actors, *terrain, *(b for b in boxes if b.label == "mario")]
        dx = dy = 0
        if self.previous_player is not None:
            dx = player.left - self.previous_player.left
            dy = player.bottom - self.previous_player.bottom
            dx = dx if abs(dx) <= 5 else 0
            dy = dy if abs(dy) <= 5 else 0
        feet = player.bottom + dy
        if dy > 0:
            floors = [
                b.top
                for b in terrain
                if b.label in SOLIDS
                and b.left < player.right + dx
                and b.right > player.left + dx
                and player.bottom - 2 <= b.top <= feet
            ]
            feet = min(floors, default=feet)
        # Keep the measured body height when growing or partially clipped at the viewport.
        height = player.bottom - player.top
        predicted = replace(
            player,
            left=player.left + dx,
            right=player.right + dx,
            bottom=feet,
            top=feet - height,
            source="rgb-motion",
        )
        return [*actors, *terrain, predicted]
