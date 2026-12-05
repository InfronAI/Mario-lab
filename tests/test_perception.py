import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from mario_lab.vision.perception import (
    YoloDetector,
    find_player_sprite,
    resolve_player_enemy,
)
from mario_lab.vision.state_builder import Box, select_player


class FallbackTest(unittest.TestCase):
    def test_player_touching_enemy_requires_independent_evidence_to_relabel(self):
        enemy = Box("enemy", 140, 190, 154, 205)
        mistaken = Box("mario", 142, 191, 152, 203, 0.8, "yolo-320")
        airborne = Box("mario", 140, 60, 153, 72, 0.4, "yolo-320")
        boxes = [enemy, airborne, mistaken]
        for evidence, expected in ((None, mistaken), (mistaken, mistaken), (airborne, airborne)):
            with self.subTest(evidence=evidence):
                with patch("mario_lab.vision.perception.find_player_sprite", return_value=evidence):
                    resolved = resolve_player_enemy(None, boxes)
                self.assertEqual(select_player(resolved), expected)
                self.assertIn(enemy, resolved)

    def test_takes_first_available_player_and_preserves_primary_terrain(self):
        rgb = np.zeros((16, 16, 3), dtype=np.uint8)
        floor = Box("ground", 0, 14, 16, 16)
        retry_floor = Box("ground", 0, 13, 16, 16)
        retry_player = Box("mario", 1, 2, 12, 14, source="yolo-416")
        sprite = Box("mario", 1, 3, 12, 13, source="sprite")
        for sprite_first, color_match, retry_match, expected, sizes in (
            (True, sprite, True, sprite, [320]),
            (True, None, True, retry_player, [320, 416]),
            (True, None, False, None, [320, 416]),
            (False, sprite, True, retry_player, [320, 416]),
            (False, sprite, False, sprite, [320, 416]),
        ):
            with self.subTest(sprite_first=sprite_first, expected=expected):
                detector = YoloDetector.__new__(YoloDetector)
                detector.sprite_first = sprite_first
                retry = [retry_floor, retry_player] if retry_match else [retry_floor]
                detector.detect = Mock(side_effect=[[floor], retry])
                with patch(
                    "mario_lab.vision.perception.find_player_sprite", return_value=color_match
                ) as colors:
                    self.assertEqual(detector(rgb), [floor, expected] if expected else [floor])
                self.assertEqual([call.args[1] for call in detector.detect.call_args_list], sizes)
                self.assertEqual(colors.call_count, int(sprite_first or not retry_match))


@unittest.skipUnless(find_spec("cv2"), "visual detector requires OpenCV")
class SpriteTest(unittest.TestCase):
    def test_cloud_jump_separates_player_from_koopa_on_the_ground(self):
        path = Path(__file__).resolve().parents[1] / "runs" / "cadence-laya-5-frame-660.png"
        with Image.open(path) as image:
            rgb = np.asarray(image.convert("RGB"))
        enemy = Box("enemy", 145, 193, 156, 206)
        misplaced_player = Box("mario", 146, 192, 154, 203, 0.38, "yolo-416")
        detector = YoloDetector.__new__(YoloDetector)
        detector.sprite_first = False
        for primary, retry in (([enemy], [misplaced_player]), ([], [enemy, misplaced_player])):
            with self.subTest(primary=primary):
                detector.detect = Mock(side_effect=[primary.copy(), retry])
                boxes = detector(rgb)
                player = select_player(boxes)
                self.assertEqual((player.bottom, player.source), (71, "sprite-conflict"))
                self.assertFalse(player.overlaps(enemy))
                self.assertEqual([b for b in boxes if b.label == "enemy"], primary)

    def test_requires_one_full_palette_even_at_scoreboard_height(self):
        image = np.zeros((240, 256, 3), dtype=np.uint8)
        sprite = image[150:165, 60:73]
        sprite[:5] = (248, 56, 0)
        sprite[5:8] = (252, 160, 68)
        sprite[8:] = (172, 124, 0)
        image[2:17, 20:33] = (252, 252, 252)  # HUD lettering
        # A touching question block shares the skin color.
        image[155:160, 73:100] = (252, 160, 68)
        box = find_player_sprite(image)
        self.assertEqual(box.source, "sprite")
        self.assertLess(abs(box.left - 61), 3)
        image[160:175, 90:103] = sprite.copy()
        self.assertIsNone(find_player_sprite(image))
        image[2:17, 20:33] = sprite.copy()
        image[32:] = 0
        self.assertEqual(find_player_sprite(image).bottom, 16)
        image[:32] = 0
        image[7:15, 150:166] = (172, 124, 0)
        image[7:11, 150:166] = (248, 56, 0)
        image[10:12, 152:160] = (252, 160, 68)
        self.assertEqual(find_player_sprite(image).bottom, 14)
        image[:32] = (252, 252, 252)
        self.assertIsNone(find_player_sprite(image))
