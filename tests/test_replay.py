import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gymnasium.wrappers import TimeLimit

from mario_lab.policies.decision import Policy
from mario_lab.simulation.compare_actions import compare_actions
from mario_lab.simulation.game import ACTIONS, frame_digest, make_env
from mario_lab.simulation.replay import replay
from mario_lab.simulation.run_agent import run
from mario_lab.simulation.summarize_log import summarize


class ReplayTest(unittest.TestCase):
    def test_old_replays_reconstruct_clipped_terminal_rewards(self):
        logs = Path(__file__).resolve().parents[1] / "runs"
        keys = {"progress", "time", "score", "coins", "powerup", "completion", "death"}
        steps = []

        def collect(row, _):
            if row["event"] == "step":
                steps.append(row)

        for name, reason, key, component, credited in (
            ("route-1-1-delay0.jsonl", "flag_get", "completion", 50, 21),
            ("route-8-3-delay37.jsonl", "death", "death", -25, -15),
        ):
            with self.subTest(name=name):
                steps.clear()
                report = replay(logs / name, on_record=collect)
                self.assertEqual(report["reason"], reason)
                self.assertTrue(all(set(s["reward_components"]) == keys for s in steps))
                last = steps[-1]
                self.assertEqual(last["reward_components"][key], component)
                self.assertEqual(last["reward"], credited)
                if reason == "flag_get":
                    self.assertEqual((last["frames"], sum(last["reward_components"].values())), (3, 56))

    def test_delayed_start_uses_emulator_frames_and_replays_all_alternatives(self):
        args = SimpleNamespace(
            seed=0,
            start_delay=61,
            policy="rules",
            candidate_mode="filtered",
            weights=None,
            ram_terrain=False,
            frames_per_action=4,
            max_decisions=5,
            show=False,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "delayed.jsonl"
            env = make_env()
            try:
                with path.open("x") as log:
                    run(args, None, Policy("rules", "filtered"), env, log)
                env.reset(seed=args.seed)
                for _ in range(args.start_delay):
                    image, *_ = env.step(ACTIONS.index("no_op"))
            finally:
                env.close()
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            start, first = rows[:2]
            self.assertEqual(start["log_version"], 3)
            self.assertEqual(start["start_delay"]["rgb_digest"], frame_digest(image))
            self.assertEqual(first["rgb_digest"], frame_digest(image))
            self.assertEqual(first["frame"], 61)
            stats = summarize(path)
            self.assertEqual(
                (stats["start_delay_frames"], stats["control_frames"], stats["frames"]), (61, 20, 81)
            )
            checked = replay(path, check_controller=True)
            self.assertEqual(checked["checked_images"], 7)
            self.assertEqual(checked["checked_controller_observations"], 5)
            compared = compare_actions(path, index=0, horizon=2)
            self.assertEqual(compared["frame"], 61)
            self.assertEqual(set(compared["outcomes"]), set(ACTIONS))
            self.assertEqual(compared["outcomes"][first["action"]]["final_x"], rows[2]["x_after"])
            changed = [{**row} for row in rows]
            changed[1]["reward_components"] = {**first["reward_components"], "coins": 5}
            path.write_text("".join(json.dumps(row) + "\n" for row in changed))
            with self.assertRaisesRegex(ValueError, "recorded reward_components"):
                replay(path)
            for change, message in (
                ({"opening_reward_components": {}}, "recorded opening_reward_components"),
                ({"start_delay": {**start["start_delay"], "frames": 62}}, "recorded start_delay"),
                (
                    {"start_delay": {**start["start_delay"], "rgb_digest": "wrong"}},
                    "recorded start_delay",
                ),
                ({"start_delay": {"requested_frames": True}}, "requires a positive start delay"),
                ({"start_delay": None}, "requires a positive start delay"),
                ({"log_version": 2}, "Unexpected start delay"),
            ):
                with self.subTest(change=change):
                    changed = [{**start, **change}, *rows[1:]]
                    path.write_text("".join(json.dumps(row) + "\n" for row in changed))
                    with self.assertRaisesRegex(ValueError, message):
                        replay(path)

    def test_terminal_during_opening_skips_detection_and_decision(self):
        args = SimpleNamespace(
            seed=0,
            start_delay=20,
            policy="rules",
            candidate_mode="filtered",
            weights=None,
            ram_terrain=False,
            frames_per_action=4,
            max_decisions=5,
            show=False,
        )

        def limited_env(stage="1-1"):
            return TimeLimit(make_env(stage), max_episode_steps=2)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "opening.jsonl"
            env = limited_env()
            detector, policy = Mock(), Mock()
            try:
                with path.open("x") as log:
                    self.assertEqual(run(args, detector, policy, env, log), "timeout")
            finally:
                env.close()
            detector.assert_not_called()
            policy.choose.assert_not_called()
            start, end = map(json.loads, path.read_text().splitlines())
            self.assertEqual(start["start_delay"]["requested_frames"], 20)
            self.assertEqual(start["start_delay"]["frames"], 2)
            self.assertEqual(end["frames"], 2)
            with patch("mario_lab.simulation.replay.make_env", side_effect=limited_env):
                verified = replay(path, check_controller=True)
            self.assertEqual(
                verified,
                {
                    "decisions": 0,
                    "frames": 2,
                    "reason": "timeout",
                    "checked_images": 2,
                    "checked_controller_observations": 0,
                },
            )
            stats = summarize(path)
            self.assertEqual((stats["start_delay_frames"], stats["control_frames"]), (2, 0))
            self.assertEqual(stats["actions"], {})

    def test_filtered_choices_can_be_compared_to_the_rule(self):
        start = {"event": "start", "x": 20, "mode": "filtered"}
        step = {
            "event": "step",
            "action": "right",
            "candidates": ["right_run", "right"],
            "frames": 1,
            "max_x": 20,
            "decision_ms": 1,
        }
        rows = [start, step, {**step, "action": "right_run"}]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "episode.jsonl"
            for mode in ("filtered", "all"):
                start["mode"] = mode
                path.write_text("".join(json.dumps(row) + "\n" for row in rows))
                comparison = summarize(path)["rule_comparison"]
                if mode == "filtered":
                    self.assertEqual(comparison, {"decisions": 2, "different": 1})
                else:
                    self.assertIsNone(comparison)

    def test_hashes_old_logs_and_divergence(self):
        args = SimpleNamespace(
            seed=1,
            policy="random",
            candidate_mode="all",
            weights=None,
            ram_terrain=False,
            frames_per_action=4,
            max_decisions=5,
            show=False,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "episode.jsonl"
            env = make_env()
            try:
                with path.open("x") as log:
                    run(args, None, Policy("random", "all", seed=1), env, log)
            finally:
                env.close()
            out = Path(directory) / "capture"
            summary = replay(path, out, last=3, check_controller=True)
            self.assertEqual(summary["checked_images"], 6)
            self.assertEqual(summary["checked_controller_observations"], 5)
            self.assertEqual(len(list((out / "images").glob("*.png"))), 3)
            self.assertEqual(len(list((out / "labels").glob("*.txt"))), 3)
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            changed = Path(directory) / "changed.jsonl"
            for key, value in (("state", {}), ("candidates", [])):
                modified = [rows[0], {**rows[1], key: value}, *rows[2:]]
                changed.write_text("".join(json.dumps(row) + "\n" for row in modified))
                self.assertEqual(replay(changed)["decisions"], 5)
                with self.assertRaisesRegex(ValueError, f"frame 0: recorded {key}"):
                    replay(changed, check_controller=True)
            comparison = compare_actions(path, index=3, horizon=10)
            self.assertEqual(comparison["window_frames"], 8)
            self.assertEqual(comparison["window_decisions"], 2)
            self.assertEqual(len(comparison["outcomes"]), 6)
            original = comparison["outcomes"][rows[4]["action"]]
            self.assertEqual(original["final_x"], rows[-1]["x"])
            self.assertEqual(original["end"], "window_end")
            rows[1]["rgb_digest"] = "wrong"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaisesRegex(ValueError, "frame 0.*rgb_digest"):
                replay(path)
            for row in rows:
                row.pop("rgb_digest", None)
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaisesRegex(ValueError, "missing RGB digest"):
                replay(path)
            rows[0].pop("log_version")
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            self.assertEqual(replay(path)["checked_images"], 0)
            path.write_text("".join(json.dumps(row) + "\n" for row in rows[:-1]))
            with self.assertRaisesRegex(ValueError, "Incomplete episode"):
                replay(path)
