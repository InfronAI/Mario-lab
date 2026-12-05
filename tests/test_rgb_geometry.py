import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock

import numpy as np

from mario_lab.dashboard.server import live_options
from mario_lab.evaluation.evaluate_stages import trajectory
from mario_lab.simulation.game import advance, frame_digest, make_env
from mario_lab.vision.rgb_geometry import ASSET, GeometryTemplates, TerrainMemory
from mario_lab.vision.state_builder import Box


class RGBGeometryTest(unittest.TestCase):
    def test_observes_exactly_the_frame_before_the_next_decision(self):
        env = make_env()
        try:
            env.reset(seed=0)
            observed, preceding = [], []
            advance(
                env,
                "right_run_jump",
                5,
                on_intermediate=lambda f, rgb, _: observed.append((f, frame_digest(rgb))),
                on_penultimate=lambda rgb: preceding.append(frame_digest(rgb)),
            )
            self.assertEqual([f for f, _ in observed], [1, 2, 3, 4])
            self.assertEqual(preceding, [observed[-1][1]])
            # A single-step hold uses the decision image the caller already possesses.
            advance(env, "right", 1, on_penultimate=lambda _: self.fail("unexpected extra frame"))
        finally:
            env.close()

    @unittest.skipUnless(find_spec("cv2"), "sprite matching requires OpenCV")
    def test_rgb_scroll_phase_and_player_match_preceding_collision_pose(self):
        templates = GeometryTemplates(ASSET, "1-1")
        env = make_env()
        try:
            env.reset(seed=0)
            _, info, *_ = advance(env, "right_run", 30)
            for _ in range(18):
                scroll = info["x_pos"] - info["left_x_pos"]
                left, top, right, feet = env.unwrapped.ram[0x4AC:0x4B0].tolist()
                im, info, *_ = advance(env, "right_run", 1)
                phase, labels, score = templates.tiles(im)
                self.assertGreater(score, 8)
                self.assertEqual(phase, (-scroll) % 16)
                self.assertTrue((labels[-1] == 1).all())
                player = templates.player(im)
                self.assertEqual(player.bottom, feet)
                # The palette fallback fits the visible running pose, a pixel shorter.
                self.assertEqual(player.top, top + (player.source == "sprite"))
                self.assertEqual(player.right - player.left, right - left)
                # Different running poses can shift the visible sprite by one pixel.
                self.assertLessEqual(abs(player.left - left), 1)
        finally:
            env.close()

    def test_occlusion_keeps_a_previously_visible_gap_in_world_coordinates(self):
        im = np.zeros((240, 256, 3), np.uint8)
        tiles = np.zeros((13, 16), np.int8)
        tiles[-2:] = 1
        tiles[-2:, 5] = 0
        memory = TerrainMemory()
        memory.boxes(im, [], (0, tiles, 30), None, 5)
        # Two pixels of rightward scroll put the old fifth cell at X=78.
        masked = tiles[:, 1:].copy()
        masked[-2:, 4] = -1
        hallucination = [Box("ground", 0, 208, 256, 240)]
        boxes = memory.boxes(im, hallucination, (14, masked, 30), 14, 5)
        self.assertFalse(any(b.left <= 85 < b.right and b.top <= 216 < b.bottom for b in boxes))
        self.assertTrue(any(b.left <= 65 < b.right and b.top == 208 for b in boxes))

    def test_baseline_cache_cannot_be_used_as_corrected_experiment(self):
        data = live_options({"perception": "geometry", "stage": "4-1"})
        self.assertTrue(data.rgb_geometry)
        self.assertEqual(data.weights.name, "mario-all-stages.pt")
        log = Path(__file__).resolve().parents[1] / "runs/stage-vision-4-1.jsonl"
        with log.open() as stream:
            header = json.loads(next(stream))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "episode.jsonl"
            path.write_text(json.dumps(header) + "\n")
            observer = Mock(
                metadata={"weights_sha256": header["weights_sha256"], "geometry_sha256": "new"}
            )
            with self.assertRaisesRegex(ValueError, "different settings"):
                trajectory(
                    "4-1",
                    {"params": header["policy_params"]},
                    {"cadence": 5, "decision_limit": 500},
                    data.weights,
                    path,
                    observer,
                    37,
                )
