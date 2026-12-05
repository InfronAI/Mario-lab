import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import numpy as np

from mario_lab.dashboard.server import live_options
from mario_lab.policies.castle_policy import CastlePolicy, VisualRoutePolicy, scene
from mario_lab.policies.route_models import ROUTE_ROOT, original_fit, route_checkpoint
from mario_lab.simulation.game import advance, frame_digest, make_env, start_episode
from mario_lab.simulation.replay import replay
from mario_lab.simulation.run_agent import run
from mario_lab.training.beam_routes import beam_opening, warm_start
from mario_lab.training.select_route_demos import measure
from mario_lab.training.train_castle import restore, snapshot
from mario_lab.training.train_routes import verify_route


class CastleTest(unittest.TestCase):
    def test_branch_restores_nes_reward_counters_and_time_limit(self):
        env = make_env("8-4")
        try:
            start_episode(env, 0, 11)
            advance(env, "right_run", 15)
            saved = snapshot(env)
            first = advance(env, "right_run_jump", 25)
            pixels = frame_digest(first[0])
            elapsed = env.env._elapsed_steps
            advance(env, "down", 8)
            restore(env, saved)
            repeated = advance(env, "right_run_jump", 25)
            self.assertEqual(pixels, frame_digest(repeated[0]))
            self.assertEqual(first[1:], repeated[1:])
            self.assertEqual(elapsed, env.env._elapsed_steps)
        finally:
            env.close()

    def test_replay_can_resolve_an_older_route_checkpoint_by_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            models = [root / part / "1-1/visual.npz" for part in ("selected", "refined", "original")]
            for i, path in enumerate(models):
                path.parent.mkdir(parents=True)
                path.write_bytes(bytes([i]))
            with (
                patch("mario_lab.policies.route_models.SELECTION_ROOT", root / "selected"),
                patch("mario_lab.policies.route_models.REFINED_ROOT", root / "refined"),
                patch("mario_lab.policies.route_models.ROUTE_ROOT", root / "original"),
            ):
                self.assertEqual(route_checkpoint("1-1", 5), models[0])
                for previous in models[1:]:
                    digest = sha256(previous.read_bytes()).hexdigest()
                    self.assertEqual(route_checkpoint("1-1", 5, digest=digest), previous)

    def test_3_3_screen_matching_uses_the_demonstration_that_survives_the_first_platform(self):
        _, previous = original_fit("3-3")
        current = route_checkpoint("3-3", 5)
        self.assertEqual(measure(previous, "3-3", [11], 640)[0]["reason"], "death")
        self.assertEqual(measure(current, "3-3", [11], 640)[0]["reason"], "flag_get")

    def test_focused_castle_opening_reaches_lower_passage_from_reset(self):
        initial = json.loads((ROUTE_ROOT / "4-4/fit.json").read_text())["routes"][0]
        env = make_env("4-4")
        try:
            prefix, info = warm_start("4-4", env, initial["delay"], initial, 560, True)
            self.assertTrue(prefix)
            self.assertTrue(2110 <= info["x_pos"] < 2130)
            self.assertEqual((env.unwrapped.ram[0xCE], env.unwrapped.ram[0x1D]), (176, 0))
        finally:
            env.close()
        short = beam_opening("4-4", 0, 2, 2, 4, initial, focused=True)
        self.assertLessEqual(sum(count for _, count in short["actions"]), 2)

    def test_stage_model_cannot_run_on_other_stage_or_cadence(self):
        model = route_checkpoint("5-1", 5)
        with self.assertRaises(ValueError):
            VisualRoutePolicy(model, "1-1")
        with self.assertRaises(ValueError):
            live_options({"stage": "5-1", "policy": "route", "cadence": 4})

    def test_branch_win_that_fails_from_reset_is_excluded(self):
        fit = json.loads((ROUTE_ROOT / "5-1/fit.json").read_text())
        failed = next(r for r in fit["routes"] if "branch_prediction" in r)
        predicted = failed["branch_prediction"]
        self.assertTrue(predicted["cleared"])
        checked = verify_route("5-1", {**predicted, "delay": failed["delay"]})
        self.assertFalse(checked["cleared"])
        self.assertEqual(checked["ending"], "death")
        self.assertEqual(checked["actions"], failed["actions"])
        self.assertNotIn(
            failed["delay"], VisualRoutePolicy(ROUTE_ROOT / "5-1/visual.npz", "5-1").delays
        )

    def test_policy_uses_playfield_and_runs_with_obscured_actor(self):
        frame = np.zeros((240, 256, 3), dtype=np.uint8)
        feature = scene(frame)
        frame[:32] = 255
        np.testing.assert_array_equal(scene(frame), feature)
        with self.assertRaises(ValueError):
            live_options({"stage": "1-1", "policy": "castle"})
        with self.assertRaises(ValueError):
            live_options({"stage": "8-4", "policy": "castle", "cadence": 1})
        args = live_options({"stage": "8-4", "policy": "castle", "limit": 3})
        env = make_env("8-4")
        try:
            with tempfile.TemporaryDirectory() as folder:
                log = Path(folder) / "castle.jsonl"
                with log.open("w") as stream:
                    reason = run(args, lambda _: [], CastlePolicy(), env, stream)
                self.assertEqual(reason, "decision_limit")
                records = list(map(json.loads, log.read_text().splitlines()))
                self.assertTrue(all(row["state"] is None for row in records[1:-1]))
                self.assertEqual(
                    replay(log, check_controller=True)["checked_controller_observations"], 3
                )
                records[1]["route_step"] += 1
                log.write_text("".join(json.dumps(row) + "\n" for row in records))
                with self.assertRaisesRegex(ValueError, "route_step"):
                    replay(log, check_controller=True)
        finally:
            env.close()
