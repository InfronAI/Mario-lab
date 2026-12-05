"""Local NES simulation, decision inspection and YOLO training dashboard."""

import argparse
import json
import sqlite3
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import yaml

from mario_lab.experiments.activity import activity
from mario_lab.paths import PROJECT_ROOT
from mario_lab.policies.route_models import route_limits
from mario_lab.simulation.game import STAGES, make_env
from mario_lab.simulation.replay import replay
from mario_lab.simulation.run_agent import load_detector, load_policy, run

from .episodes import episode_stream, live_options, packet
from .experiments import experiment
from .reports import DEFAULT_LOG, stage_data, stage_replays
from .training import training_data, training_runs

ROOT = PROJECT_ROOT
ASSETS = {
    "/": ("index.html", "text/html"),
    "/favicon.ico": ("favicon.ico", "image/x-icon"),
    "/mario-icon-32.png": ("mario-icon-32.png", "image/png"),
    "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
    "/mario-icon-192.png": ("mario-icon-192.png", "image/png"),
    "/mario-icon-512.png": ("mario-icon-512.png", "image/png"),
    "/site.webmanifest": ("site.webmanifest", "application/manifest+json"),
    "/sound.js": ("sound.js", "text/javascript"),
    "/vendor/nes-apu.js": ("vendor/nes-apu.js", "text/javascript"),
    "/vendor/jsnes-LICENSE.txt": ("vendor/jsnes-LICENSE.txt", "text/plain"),
    "/ui.js": ("ui.js", "text/javascript"),
    "/views/training.js": ("views/training.js", "text/javascript"),
    "/views/activity.js": ("views/activity.js", "text/javascript"),
    "/views/experiments.js": ("views/experiments.js", "text/javascript"),
    "/i18n.js": ("i18n.js", "text/javascript"),
    "/english.js": ("english.js", "text/javascript"),
    "/views/stages.js": ("views/stages.js", "text/javascript"),
    "/views/player.js": ("views/player.js", "text/javascript"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


class Dashboard(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, logs, roots):
        super().__init__(("127.0.0.1", port), Handler)
        self.logs = logs.resolve()
        self.roots = roots
        self.live_lock = threading.Lock()
        self.stop = threading.Event()

    def episodes(self):
        return {
            p.name: p for p in sorted(self.logs.glob("*.jsonl")) if p.is_file() and not p.is_symlink()
        }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if args and str(args[0]).startswith(("GET /api/training", "GET /api/activity")):
            return
        super().log_message(fmt, *args)

    def reply(self, data, mime="application/json", status=200):
        body = (
            data
            if isinstance(data, bytes)
            else json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        )
        self.send_response(status)
        self.send_header(
            "Content-Type", mime if mime.startswith("image/") else mime + "; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def emit(self, row, rgb=None):
        self.wfile.write(json.dumps(packet(row, rgb), allow_nan=False).encode() + b"\n")
        self.wfile.flush()

    def do_GET(self):
        url = urlsplit(self.path)
        key = parse_qs(url.query).get("id", [""])[0]
        try:
            if url.path in ASSETS:
                name, mime = ASSETS[url.path]
                return self.reply((ROOT / "web" / name).read_bytes(), mime)
            if url.path == "/api/catalog":
                episodes = self.server.episodes()
                limits = route_limits()
                return self.reply(
                    {
                        "episodes": list(episodes),
                        "replays": stage_replays(episodes),
                        "default": DEFAULT_LOG,
                        "stages": STAGES,
                        "route_stages": list(limits),
                        "route_limits": limits,
                        "training": list(training_runs(self.server.roots)),
                    }
                )
            if url.path == "/api/activity":
                return self.reply(activity(self.server.logs / "experiment-history.sqlite3", key))
            if url.path == "/api/experiment":
                if key not in {
                    "baseline",
                    "policy",
                    "detector",
                    "geometry",
                    "routes",
                    "refined",
                    "castle",
                    "selection",
                }:
                    return self.reply({"error": "未知实验阶段"}, status=404)
                return self.reply(experiment(key, self.server))
            if url.path == "/api/stages":
                return self.reply(stage_data())
            if url.path == "/api/training-runs":
                return self.reply(list(training_runs(self.server.roots)))
            if url.path == "/api/training":
                directory = training_runs(self.server.roots).get(key)
                if not directory:
                    return self.reply({"error": "找不到训练记录"}, status=404)
                query = parse_qs(url.query)
                batch = int(query["batch"][0]) if "batch" in query else None
                return self.reply(training_data(directory, batch))
            if url.path == "/api/replay":
                path = self.server.episodes().get(key)
                if not path:
                    return self.reply({"error": "找不到回合"}, status=404)
                query = parse_qs(url.query)
                return self.replay_log(
                    path, query.get("frames") == ["all"], query.get("audio") == ["1"]
                )
            self.reply({"error": "找不到资源"}, status=404)
        except (BrokenPipeError, ConnectionResetError):
            return
        except (ValueError, OSError, sqlite3.Error, yaml.YAMLError) as error:
            self.reply({"error": str(error)}, status=422)

    def replay_log(self, path, all_frames, audio):
        self.stream()
        try:
            record, motion = episode_stream(self.emit, all_frames)
            report = replay(
                path,
                on_record=record,
                on_audio=self.emit if audio else None,
                on_intermediate=motion,
            )
            self.emit({"event": "verified", **report})
        except (BrokenPipeError, ConnectionResetError):
            return
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            self.emit({"event": "error", "message": str(error)})

    def do_POST(self):
        # Browser-originated controls must come from this local dashboard.
        expected = f"127.0.0.1:{self.server.server_port}"
        allowed = {expected, f"localhost:{self.server.server_port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in allowed or (
            origin and origin not in {"http://" + h for h in allowed}
        ):
            return self.reply({"error": "仅接受本地控制台请求"}, status=403)
        if self.path == "/api/stop":
            self.server.stop.set()
            return self.reply({"ok": True})
        url = urlsplit(self.path)
        if url.path != "/api/live":
            return self.reply({"error": "找不到资源"}, status=404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                raise ValueError("请求体大小无效")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise TypeError("模拟参数应为对象")
            args = live_options(data)
        except (ValueError, TypeError) as error:
            return self.reply({"error": str(error)}, status=400)
        if not self.server.live_lock.acquire(blocking=False):
            return self.reply({"error": "已有实时模拟在运行"}, status=409)
        self.server.stop.clear()
        try:
            self.stream()
            query = parse_qs(url.query)
            self.play(args, query.get("frames") == ["all"], query.get("audio") == ["1"])
        except (BrokenPipeError, ConnectionResetError):
            return
        except (OSError, ValueError, RuntimeError, ImportError) as error:
            self.emit({"event": "error", "message": str(error)})
        finally:
            self.server.live_lock.release()

    def play(self, args, all_frames, audio):
        self.server.logs.mkdir(parents=True, exist_ok=True)
        path = self.server.logs / datetime.now().strftime("web-%Y%m%d-%H%M%S-%f.jsonl")
        temporary = path.with_suffix(".partial")
        detect = load_detector(args)
        policy = load_policy(args)
        connected = True

        def publish(row, rgb):
            nonlocal connected
            if connected:
                try:
                    self.emit(row, rgb)
                except (BrokenPipeError, ConnectionResetError):
                    connected = False
                    self.server.stop.set()

        env = make_env(args.stage)
        if audio:
            from mario_lab.simulation.nes_sound import SoundEnv

            env = SoundEnv(env, lambda packet: publish(packet, None))
        try:
            record, motion = episode_stream(publish, all_frames)
            with temporary.open("x", encoding="utf-8") as log:
                run(
                    args,
                    detect,
                    policy,
                    env,
                    log,
                    on_record=record,
                    on_intermediate=motion,
                    should_stop=self.server.stop.is_set,
                )
            if audio:
                env.flush()
            temporary.rename(path)
            publish({"event": "saved", "name": path.name}, None)
        finally:
            env.close()
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8791)
    parser.add_argument("--logs", type=Path, default=ROOT / "runs")
    parser.add_argument(
        "--training-dir",
        action="append",
        type=Path,
        default=[],
        help="Additional YOLO run or parent directory to monitor",
    )
    args = parser.parse_args()
    roots = [("随附训练", ROOT / "models/training"), ("本地训练", ROOT / "runs/detect")]
    roots.extend((f"外部训练{i}", root.resolve()) for i, root in enumerate(args.training_dir, 1))
    with Dashboard(args.port, args.logs, roots) as server:
        print(f"Mario Lab  http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
