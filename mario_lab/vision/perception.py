from collections import Counter
from dataclasses import replace
from hashlib import file_digest
from itertools import chain
from pathlib import Path

from mario_lab.vision.state_builder import CLASSES, Box, select_player


class YoloDetector:
    def __init__(self, weights, device="cpu", sprite_first=False):
        if not Path(weights).is_file():
            raise FileNotFoundError(
                f"Mario YOLO weights missing: {weights}. See README.md for training."
            )
        from ultralytics import YOLO

        with Path(weights).open("rb") as checkpoint:
            digest = file_digest(checkpoint, "sha256").hexdigest()
        self.model = YOLO(weights, task="detect")
        if set(self.model.names.values()) != set(CLASSES):
            raise ValueError(f"Expected six Mario classes {CLASSES}, got {self.model.names}")
        self.device = device
        self.sprite_first = sprite_first
        self.metadata = {
            "weights_sha256": digest,
            "detector_device": str(device),
            "player_fallback": "sprite-first" if sprite_first else "scale-first",
            "player_enemy_check": "sprite-overlap",
        }
        self.forward_counts = Counter()

    def detect(self, bgr, size):
        result = self.model.predict(bgr, imgsz=size, conf=0.35, device=self.device, verbose=False)[0]
        self.forward_counts[size] += 1
        return [
            Box(result.names[int(cls)], *xyxy, score, f"yolo-{size}")
            for *xyxy, score, cls in result.boxes.data.cpu().tolist()
        ]

    def __call__(self, image):
        # Keep terrain geometry at the training scale. Recheck small sprites on the same paused frame.
        bgr = image[:, :, ::-1].copy()
        boxes = self.detect(bgr, 320)
        if select_player(boxes) is not None:
            return resolve_player_enemy(image, boxes)
        if self.sprite_first:
            player = find_player_sprite(image)
            if player is not None:
                return [*boxes, player]
        retry = self.detect(bgr, 416)
        players = [b for b in retry if b.label == "mario"]
        if players:
            boxes.extend(players)
            # The sprite-first branch already tried the palette on this frame.
            return boxes if self.sprite_first else resolve_player_enemy(image, boxes, retry)
        if not self.sprite_first:
            player = find_player_sprite(image)
            if player is not None:
                return [*boxes, player]
        return boxes


def resolve_player_enemy(image, boxes, retry=()):
    """Disambiguate a YOLO player box that is also occupied by an enemy detection."""
    player = select_player(boxes)
    if player is None or not any(
        b.label == "enemy" and b.overlaps(player) for b in chain(boxes, retry)
    ):
        return boxes
    sprite = find_player_sprite(image)
    if sprite is None or sprite.overlaps(player):
        return boxes
    matching = [b for b in boxes if b.label == "mario" and b.overlaps(sprite)]
    return [b for b in boxes if b.label != "mario"] + (
        matching or [replace(sprite, source="sprite-conflict")]
    )


def find_player_sprite(image):
    """Recover a single visible SMB1 overworld player using its native RGB sprite palette."""
    import cv2

    colors = ((172, 124, 0), (248, 56, 0), (252, 160, 68))
    masks = [cv2.inRange(image, color, color) for color in colors]
    # Question blocks share the skin color. Only include it near the distinctive cap and shoes.
    cap_and_shoes = masks[0] | masks[1]
    nearby = cv2.dilate(cap_and_shoes, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))
    foreground = cap_and_shoes | (masks[2] & nearby)
    _, components, stats, _ = cv2.connectedComponentsWithStats(foreground)
    player = None
    for index, (x, y, width, height, _) in enumerate(stats[1:].tolist(), 1):
        # The NES image can clip the cap at its top scanlines during a high jump.
        min_height = 6 if y <= 8 else 10
        if not (8 <= width <= 18 and min_height <= height <= 34):
            continue
        region = (slice(y, y + height), slice(x, x + width))
        component = components[region] == index
        if any(cv2.countNonZero(mask[region] * component) < 5 for mask in masks):
            continue
        if player is not None:
            return None
        center = x + width // 2
        feet = y + height - 1
        player = Box("mario", center - 5, y + 3, center + 5, feet, source="sprite")
    return player


def tile_label(tile, area_type=None, row=None):
    # The underground brick and castle wall double as ceiling, platforms and floor.
    if tile in (0x52, 0x62, 0x69) and area_type in (0, 2, 3) and row is not None and row >= 11:
        return "ground"
    if tile in (0x62, 0x69, 0x63, 0x88, 0x89) or 0x16 <= tile <= 0x1B or 0x64 <= tile <= 0x66:
        return "block"
    if 0x1C <= tile <= 0x21 or tile in (0x6B, 0x6C):
        return "pipe"
    if tile == 0x54:
        return "ground"
    if 0x10 <= tile <= 0x15:
        return "pipe"
    if tile in (0x24, 0x25):
        return "flag"
    if tile in (0x51, 0x52, 0x61, 0xC0, 0xC1, 0xC4) or 0x55 <= tile <= 0x5E:
        return "block"
    return None


# Actor IDs exclude lifts, powerups, vines, effect objects and duplicate actor slots.
ENEMY_IDS = frozenset((*range(0x13), 0x15, 0x2D))


def ram_boxes(image, info, ram):
    """Approximate visible terrain and actor collision boxes in the original SMB."""
    width = image.shape[1]
    scroll = info["x_pos"] - info["left_x_pos"]
    start = scroll // 16
    stop = (scroll + width - 1) // 16 + 1
    boxes = []
    # Collapse adjacent like tiles into horizontal surfaces and stack matching rows.
    above = {}
    for row in range(13):
        spans = []
        for column in range(start, stop):
            page, offset = divmod(column % 32, 16)
            label = tile_label(ram[0x500 + page * 0xD0 + row * 16 + offset], ram[0x74E], row)
            left = max(0, column * 16 - scroll)
            right = min(width, (column + 1) * 16 - scroll)
            if label:
                if spans and spans[-1][0] == label and spans[-1][2] == left:
                    spans[-1] = (label, spans[-1][1], right)
                else:
                    spans.append((label, left, right))
        current = {}
        y = 32 + row * 16
        for key in spans:
            label, left, right = key
            index = above.get(key)
            if index is None:
                index = len(boxes)
                boxes.append(Box(label, left, y, right, y + 16))
            else:
                boxes[index] = Box(label, left, boxes[index].top, right, y + 16)
            current[key] = index
        above = current
    # Collision boxes are screen-relative, four bytes (left, top, right, bottom).
    for slot in range(6):
        if slot and (not 0 < ram[0x0F + slot - 1] < 0x80 or int(ram[0x16 + slot - 1]) not in ENEMY_IDS):
            continue
        left, top, right, bottom = map(int, ram[0x4AC + slot * 4 : 0x4B0 + slot * 4])
        if left < right and 0 < top < bottom <= image.shape[0]:
            boxes.append(Box("enemy" if slot else "mario", left, top, right, bottom))
    return boxes
