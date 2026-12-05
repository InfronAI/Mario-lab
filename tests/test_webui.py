import base64
import io
import json
import tempfile
import threading
import unittest
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from gymnasium.wrappers import TimeLimit
from PIL import Image

from mario_lab.dashboard.server import Dashboard, Handler
from mario_lab.simulation.game import ACTIONS, frame_digest, make_env
from mario_lab.training.batch_history import BatchHistory


class WebUITest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.training = self.root / "training/one"
        self.training.mkdir(parents=True)
        self.server = Dashboard(0, self.root / "runs", [("train", self.root / "training")])
        worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        quiet = patch.object(Handler, "log_message")
        quiet.start()
        self.addCleanup(quiet.stop)

    def request(self, endpoint, body=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=15)
        try:
            conn.request(
                "GET" if body is None else "POST", endpoint, None if body is None else json.dumps(body)
            )
            res = conn.getresponse()
            return res.status, res.read()
        finally:
            conn.close()

    def test_initial_candidates_follow_the_recorded_fit_and_keep_tie_order(self):
        coverage = self.root / "coverage.json"
        fit = self.root / "policies.json"
        episodes = [{"delay": 0, "max_x": 100, "reason": "death"}]
        trials = [{"params": {"mode": m}, "episodes": episodes} for m in ("rules", "periodic")]
        fit.write_text(json.dumps({"stages": {"3-3": {"trials": trials, "params": {"mode": "swim"}}}}))
        coverage.write_text(
            json.dumps(
                {
                    "policy_sha256": sha256(fit.read_bytes()).hexdigest(),
                    "weights_sha256": "weights",
                    "stages": {"3-3": {"params": {"mode": "swim"}}},
                }
            )
        )
        with (
            patch("mario_lab.dashboard.reports.COVERAGE", coverage),
            patch("mario_lab.dashboard.reports.REPORT", fit),
        ):
            row = json.loads(self.request("/api/stages")[1])["stages"]["3-3"]
            first, second = row["initial_candidates"]
            self.assertEqual((first["params"]["mode"], second["params"]["mode"]), ("rules", "periodic"))
            self.assertEqual((first["clears"], first["worst_x"], first["total_x"]), (0, 100, 100))
            self.assertEqual(second["episodes"], episodes)
            fit.write_text("{}")
            row = json.loads(self.request("/api/stages")[1])["stages"]["3-3"]
            self.assertNotIn("initial_candidates", row)

    def test_stage_catalog_and_audio_are_identical_for_live_and_saved_game(self):
        settings = {"stage": "8-4", "policy": "rules", "delay": 8, "limit": 3}
        status, data = self.request("/api/live?frames=all&audio=1", settings)
        self.assertEqual(status, 200)
        live = [json.loads(line) for line in data.splitlines()]
        name = live[-1]["name"]
        _, catalog = self.request("/api/catalog")
        stages = json.loads(catalog)["replays"]
        self.assertEqual(len(stages), 32)
        self.assertEqual([r["name"] for r in stages["8-4"]], [name])
        self.assertEqual(stages["1-1"], [])
        _, data = self.request("/api/replay?frames=all&audio=1&id=" + quote(name))
        saved = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(saved[-1]["event"], "verified")

        def audio(rows):
            return [row for row in rows if row["event"] == "audio"]

        self.assertEqual(audio(live), audio(saved))
        frames = 0
        for packet in audio(saved):
            self.assertEqual(packet["frame"], frames)
            frames += len(packet["writes"])
        self.assertEqual(frames, saved[-1]["frames"])
        self.assertGreater(frames, settings["delay"])

    def test_training_run_poll_does_not_scan_episode_logs(self):
        (self.training / "args.yaml").write_text("epochs: 1\n")
        names = json.loads(self.request("/api/catalog")[1])["training"]
        with patch.object(self.server, "episodes", side_effect=AssertionError("unexpected log scan")):
            status, body = self.request("/api/training-runs")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), names)
        self.assertEqual(names, ["train/one"])

    def test_homepage_and_manifest_serve_icons_at_declared_sizes(self):
        links = []

        class Links(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "link":
                    links.append(dict(attrs))

        status, html = self.request("/")
        self.assertEqual(status, 200)
        Links().feed(html.decode())
        manifest = next(link for link in links if link["rel"] == "manifest")
        status, body = self.request(manifest["href"])
        self.assertEqual(status, 200)
        icons = [(link["href"], link["sizes"]) for link in links if "icon" in link["rel"]]
        icons += [(icon["src"], icon["sizes"]) for icon in json.loads(body)["icons"]]
        declared = set()
        for path, sizes in icons:
            with self.subTest(path=path):
                status, image = self.request(path)
                self.assertEqual(status, 200)
                with Image.open(io.BytesIO(image)) as im:
                    available = im.ico.sizes() if im.format == "ICO" else {im.size}
                    self.assertEqual({f"{w}x{h}" for w, h in available}, set(sizes.split()))
                    declared.update(available)
        self.assertTrue({(n, n) for n in (16, 32, 180, 192, 512)} <= declared)

    def test_streamed_live_images_and_decisions_match_saved_replay(self):
        status, data = self.request(
            "/api/live", {"policy": "rules", "perception": "ram", "limit": 4, "delay": 7}
        )
        self.assertEqual(status, 200)
        live = [json.loads(line) for line in data.splitlines()]
        filename = live[-1]["name"]
        self.assertEqual(live[-2]["reason"], "decision_limit")
        self.assertEqual(live[1]["frame"], 7)
        for row in live[1:-1]:
            with Image.open(io.BytesIO(base64.b64decode(row["rgb"]))) as image:
                self.assertEqual(frame_digest(image), row["rgb_digest"])
        _, data = self.request("/api/replay?id=" + quote(filename))
        replayed = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(live[:-1], replayed[:-1])
        self.assertEqual(replayed[-1]["event"], "verified")
        self.assertEqual(replayed[-1]["decisions"], 4)
        self.assertIn(filename, json.loads(self.request("/api/catalog")[1])["episodes"])

    def test_training_snapshots_follow_newly_finished_epochs(self):
        (self.training / "args.yaml").write_text("optimizer: AdamW\nfreeze: [0, 1]\n")
        csv = self.training / "results.csv"
        csv.write_text("epoch,train/box_loss,lr/pg0\n1,2.1,0.001\n2,1.")
        url = "/api/training?id=train/one"
        first = json.loads(self.request(url)[1])
        self.assertIsNone(first["batches"])
        self.assertEqual(first["params"]["freeze"], [0, 1])
        self.assertEqual([r["epoch"] for r in first["epochs"]], [1])
        with csv.open("a") as log:
            log.write("2,0.0008\n")
        second = json.loads(self.request(url)[1])
        self.assertEqual(second["epochs"][-1]["train/box_loss"], 1.2)
        self.assertEqual(self.request("/api/live", {"limit": 0})[0], 400)
        self.assertEqual(self.request("/api/replay?id=../not-a-log")[0], 404)

    def test_batch_selection_during_training_and_after_checkpoint_resume(self):
        url = "/api/training?id=train/one"
        writer = BatchHistory(self.training, 1)

        def snapshot(index=None):
            route = url if index is None else f"{url}&batch={index}"
            status, data = self.request(route)
            self.assertEqual(status, 200)
            return json.loads(data)

        try:
            self.assertIsNone(snapshot()["batches"])
            writer.append({"epoch": 1, "batch": 1, "optimizer_step": False})
            writer.append({"epoch": 1, "batch": 2, "optimizer_step": True})
            latest = snapshot()
            self.assertEqual(latest["epochs"], [])
            self.assertEqual(latest["batches"]["last"], 2)
            self.assertTrue(latest["batches"]["sample"]["optimizer_step"])
            writer.append({"epoch": 2, "batch": 1, "loss": 99})
            pinned = snapshot(1)["batches"]
            self.assertEqual((pinned["index"], pinned["last"]), (1, 3))
            self.assertFalse(pinned["sample"]["optimizer_step"])
        finally:
            writer.close()
        writer = BatchHistory(self.training, 2)
        try:
            self.assertEqual(snapshot(3)["batches"]["index"], 2)
            writer.append({"epoch": 2, "batch": 1, "loss": 1.25})
            self.assertEqual(
                snapshot(3)["batches"],
                {"index": 3, "last": 3, "sample": {"epoch": 2, "batch": 1, "loss": 1.25}},
            )
        finally:
            writer.close()

    def test_every_streamed_game_step_matches_the_nes_in_live_and_replay(self):
        for cadence, limit in ((1, 4), (5, 40)):
            with self.subTest(cadence=cadence):

                def limited_env(stage="1-1"):
                    return TimeLimit(make_env(stage), max_episode_steps=24)

                # Start at frame 7. The 5-step case terminates two steps into its last hold.
                settings = {"delay": 7, "limit": limit, "cadence": cadence, "policy": "rules"}
                with patch("mario_lab.dashboard.server.make_env", limited_env):
                    status, data = self.request("/api/live?frames=all", settings)
                self.assertEqual(status, 200)
                live = [json.loads(line) for line in data.splitlines()]
                name = live[-1]["name"]
                with patch("mario_lab.simulation.replay.make_env", limited_env):
                    status, data = self.request("/api/replay?frames=all&id=" + quote(name))
                replayed = [json.loads(line) for line in data.splitlines()]
                self.assertEqual(status, 200)
                self.assertEqual(replayed[-1]["event"], "verified")
                self.assertEqual(live[:-1], replayed[:-1])
                # Recordings made before the reward breakdown carry just the clipped scalar.
                path = self.root / "runs" / name
                legacy = [json.loads(line) for line in path.read_text().splitlines()]
                legacy[0].pop("opening_reward_components")
                for row in legacy:
                    row.pop("reward_components", None)
                path.write_text("".join(json.dumps(row) + "\n" for row in legacy))
                with patch("mario_lab.simulation.replay.make_env", limited_env):
                    _, data = self.request("/api/replay?frames=all&id=" + quote(name))
                self.assertEqual([json.loads(line) for line in data.splitlines()], replayed)
                samples = live[1:-1]
                self.assertEqual(samples[-1]["reason"], "timeout" if cadence == 5 else "decision_limit")
                last_frame = samples[-1]["frames"]
                self.assertEqual(
                    [s.get("frame", s.get("frames")) for s in samples], list(range(7, last_frame + 1))
                )
                env = limited_env()
                try:
                    env.reset(seed=0)
                    for _ in range(7):
                        image, _, _, _, info = env.step(ACTIONS.index("no_op"))
                    action = None
                    for sample in samples:
                        with Image.open(io.BytesIO(base64.b64decode(sample["rgb"]))) as png:
                            self.assertEqual(png.tobytes(), image.tobytes())
                        self.assertEqual(sample.get("x_before", sample.get("x")), info["x_pos"])
                        if sample["event"] == "end":
                            break
                        if sample["event"] == "step":
                            action = ACTIONS.index(sample["action"])
                        else:
                            self.assertEqual(sample["event"], "motion")
                            self.assertNotIn("boxes", sample)
                        image, _, _, _, info = env.step(action)
                finally:
                    env.close()
                saved_rows = (self.root / "runs" / name).read_text().splitlines()
                self.assertNotIn("motion", [json.loads(line)["event"] for line in saved_rows])
