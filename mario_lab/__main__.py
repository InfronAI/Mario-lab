"""Run Mario Lab commands from the project root with python -m mario_lab."""

import argparse
import sys
from importlib import import_module

COMMANDS = {
    "audit_vision": "vision.audit_vision",
    "beam_routes": "training.beam_routes",
    "collect_frames": "vision.collect_frames",
    "compare_actions": "simulation.compare_actions",
    "decision": "policies.decision",
    "env_smoke": "simulation.env_smoke",
    "evaluate_castle": "evaluation.evaluate_castle",
    "evaluate_rgb_geometry": "evaluation.evaluate_rgb_geometry",
    "evaluate_routes": "evaluation.evaluate_routes",
    "evaluate_stages": "evaluation.evaluate_stages",
    "replay": "simulation.replay",
    "run_agent": "simulation.run_agent",
    "select_route_demos": "training.select_route_demos",
    "summarize_log": "simulation.summarize_log",
    "train_castle": "training.train_castle",
    "train_detector": "training.train_detector",
    "train_rgb_geometry": "training.train_rgb_geometry",
    "train_routes": "training.train_routes",
    "train_stages": "training.train_stages",
    "webui": "dashboard.server",
}


def main():
    parser = argparse.ArgumentParser(prog="python -m mario_lab", description="Mario Lab 项目命令")
    parser.add_argument("command", choices=COMMANDS, help="选定命令后加 --help 可查看参数")
    command = parser.parse_args(sys.argv[1:2]).command
    sys.argv = [f"{parser.prog} {command}", *sys.argv[2:]]
    module = COMMANDS[command]
    if module.startswith(("training.", "evaluation.")) and not {"-h", "--help"}.intersection(
        sys.argv[1:]
    ):
        from mario_lab.experiments.activity import track

        with track(command, sys.argv[1:]):
            return import_module(f"mario_lab.{module}").main()
    return import_module(f"mario_lab.{module}").main()


if __name__ == "__main__":
    raise SystemExit(main())
