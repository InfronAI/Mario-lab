import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from mario_lab.policies.decision import Policy
from mario_lab.simulation.game import make_env
from mario_lab.simulation.replay import replay
from mario_lab.simulation.run_agent import run
from mario_lab.vision.audit_vision import audit
from mario_lab.vision.state_builder import Box


class VisionAuditTest(unittest.TestCase):
    def test_compares_independent_histories_on_recorded_buttons(self):
        floor = Box("ground", 0, 208, 256, 240)
        actor = Box("mario", 36, 192, 52, 208, source="sprite")
        visible = [floor, actor]
        args = SimpleNamespace(
            seed=0,
            start_delay=30,
            policy="rules",
            candidate_mode="filtered",
            weights="test",
            ram_terrain=False,
            frames_per_action=5,
            max_decisions=5,
            show=False,
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "episode.jsonl"
            env = make_env()
            try:
                with path.open("x") as log:
                    run(
                        args,
                        Mock(side_effect=[visible, visible, visible, [floor]]),
                        Policy("rules", "filtered"),
                        env,
                        log,
                    )
            finally:
                env.close()
            moved = Box("mario", 5, 192, 20, 208, source="sprite")
            candidate = Mock(
                side_effect=[visible, [floor], [floor, moved, Box("enemy", 24, 192, 37, 208)], visible]
            )
            result = audit(path, candidate, details=True)
            self.assertEqual(candidate.call_count, 4)
            self.assertEqual(result["replay"]["checked_images"], 6)
            self.assertEqual(result["reference"]["start_delay_frames"], 30)
            self.assertEqual(result["observations"], 4)
            self.assertEqual((result["lost"], result["recovered"], result["both_visible"]), (1, 1, 2))
            self.assertEqual(result["rule_choice_changes"], 1)
            self.assertEqual(result["disjoint_players"], 1)
            self.assertEqual(result["first_change"]["index"], 1)
            self.assertEqual(result["changes"][2]["visibility"], "recovered")
            # After the miss the new observer has no previous feet position.
            self.assertIn("velocity_y", result["changes"][1]["changed_fields"])
            out = Path(temp) / "observation"
            replayed = replay(path, out, at_decision=3, check_controller=True)
            self.assertEqual(replayed["checked_controller_observations"], 4)
            self.assertEqual([p.name for p in (out / "images").iterdir()], ["0000045.png"])
            self.assertTrue((out / "labels" / "0000045.txt").is_file())
            missing = Path(temp) / "missing"
            with self.assertRaisesRegex(ValueError, "No observation"):
                replay(path, missing, at_decision=4)
            self.assertFalse(missing.exists())
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            rows[-1]["rgb_digest"] = "bad"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaisesRegex(ValueError, "rgb_digest"):
                audit(path, lambda image: visible)
