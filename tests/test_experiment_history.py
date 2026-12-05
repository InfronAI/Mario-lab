import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mario_lab.dashboard.experiments import selection
from mario_lab.experiments.activity import SESSION, activity, track


class ExperimentHistoryTest(unittest.TestCase):
    def test_worker_messages_and_terminal_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "history.sqlite3"
            env = os.environ.get(SESSION)
            with track("train_routes", ["--workers", "2"], db):
                run = activity(db)["jobs"][0]
                self.assertEqual(run["status"], "running")
                subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "from mario_lab.experiments.activity import record; record('1-1 complete')",
                    ],
                    check=True,
                )
            with self.assertRaises(ValueError), track("evaluate_routes", [], db):
                raise ValueError("invalid report")
            with self.assertRaises(KeyboardInterrupt), track("train_castle", [], db):
                raise KeyboardInterrupt
            self.assertEqual(os.environ.get(SESSION), env)
            result = activity(db, run["id"])
            self.assertEqual(
                [r["status"] for r in result["jobs"]], ["interrupted", "failed", "completed"]
            )
            self.assertEqual(result["jobs"][1]["error"], "invalid report")
            self.assertEqual(result["events"][0]["message"], "1-1 complete")
            self.assertEqual(activity(db)["events"], [])

    def test_paired_selection_keeps_openings_and_replays_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "stage-route-selection"
            folder.mkdir()
            ref = root / "stage-routes"
            ref.mkdir()
            (ref / "evaluation.json").write_text('{"heldout":[37]}')
            before = {"reason": "death", "max_x": 25, "flag_get": False, "log": "a.jsonl"}
            after = {"reason": "flag_get", "max_x": 1300, "flag_get": True, "log": "b.jsonl"}
            row = {
                "baseline_fit_wins": 1,
                "fit_wins": 2,
                "fit_delays": [0, 11],
                "selected": True,
                "results": [
                    {"delay": 37, "baseline": before, "current": before},
                    {"delay": 43, "baseline": before, "current": after},
                ],
            }
            (folder / "evaluation.json").write_text(json.dumps({"stages": {"2-1": row}}))
            result = selection(root)
            self.assertEqual(
                [b[2:] for b in result["comparisons"]], [[1, 2], [2, 2], [0, 1], [0, 1], [0, 1], [1, 1]]
            )
            self.assertEqual(result["tables"][0]["rows"][1][5]["episode"], "b.jsonl")
