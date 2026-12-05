import json
import tempfile
import unittest
from pathlib import Path

from mario_lab.dashboard.server import live_options
from mario_lab.policies.stage_policy import StagePolicy
from mario_lab.simulation.game import STAGES, env_id, make_env, stage_from_env
from mario_lab.simulation.replay import replay
from mario_lab.simulation.run_agent import run
from mario_lab.simulation.summarize_log import summarize
from mario_lab.training.train_stages import CADENCE, candidates, episode
from mario_lab.vision.state_builder import Box, build_state


class StagesTest(unittest.TestCase):
    def test_campaign_maps_each_stage_to_its_actual_nes_start(self):
        self.assertEqual((len(STAGES), STAGES[0], STAGES[-1]), (32, "1-1", "8-4"))
        for stage in STAGES:
            with self.subTest(stage=stage):
                self.assertEqual(stage_from_env(env_id(stage)), stage)
                env = make_env(stage)
                try:
                    _, info = env.reset(seed=0)
                    self.assertEqual(f"{info['world']}-{info['stage']}", stage)
                finally:
                    env.close()
        self.assertEqual(live_options({"perception": "yolo"}).weights.name, "mario-1-1.pt")
        for data in ({"perception": "joint", "stage": "1-1"}, {"perception": "yolo", "stage": "8-4"}):
            self.assertEqual(live_options(data).weights.name, "mario-all-stages.pt")
        for invalid in ("8-5", "1-10", "9-1", None):
            with self.assertRaises(ValueError):
                live_options({"stage": invalid})
        with self.assertRaises(ValueError):
            stage_from_env("SuperMarioBros-v0")

    def test_fit_web_episode_and_verified_replay_use_the_same_stage_and_schedule(self):
        stage = "8-4"
        args = live_options({"stage": stage, "policy": "trained", "delay": 9, "limit": 14})
        self.assertEqual(args.frames_per_action, CADENCE)
        base, jump = list(candidates(stage))[:2]
        params = {**base, "skip_pipes": 1, "schedule": [{"at": 4, "params": jump}]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "castle.jsonl"
            env = make_env(stage)
            try:
                reference = episode(env, stage, params, args.start_delay, args.max_decisions)
                with path.open("x") as fh:
                    run(args, None, StagePolicy(params), env, fh)
            finally:
                env.close()
            header, *_, end = map(json.loads, path.read_text().splitlines())
            self.assertEqual(header["env"], env_id(stage))
            self.assertEqual(header["policy_params"], params)
            result = summarize(path)
            self.assertEqual(
                (end["reason"], end["frames"], result["max_x"]),
                (reference["reason"], reference["frames"], reference["max_x"]),
            )
            self.assertGreater(
                replay(path, check_controller=True)["checked_controller_observations"], 4
            )

    def test_pipe_entry_uses_one_press_when_centered_and_respects_skipped_entries(self):
        mario = Box("mario", 51, 85, 61, 100)
        pipe = Box("pipe", 40, 100, 72, 210)
        state = build_state([mario, pipe], 256, None, 0, "no_op", CADENCE, pipe_entry=True)
        self.assertTrue(state["pipe_aligned"])
        trained = StagePolicy({**next(candidates("8-4")), "skip_pipes": 1})
        self.assertNotEqual(trained.choose(state)["action"], "down")
        trained.choose({**state, "pipe_aligned": False})
        self.assertEqual(trained.choose(state)["action"], "down")
        self.assertNotEqual(trained.choose(state)["action"], "down")
