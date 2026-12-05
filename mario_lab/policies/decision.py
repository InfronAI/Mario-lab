import argparse
import json
from pathlib import Path
from random import Random

from mario_lab.paths import PROJECT_ROOT
from mario_lab.simulation.game import ACTIONS
from mario_lab.vision.state_builder import near_bank

MODEL = "convaiinnovations/laya"
REVISION = "ed6524f5ce8961e6b8dbd25004fa9b8ac8e80ec5"
DESCRIPTIONS = {
    "no_op": "Release all buttons.",
    "right": "Walk right; release jump.",
    "right_jump": "Walk right holding jump.",
    "right_run": "Run right; release jump.",
    "right_run_jump": "Run right holding jump.",
    "left": "Walk left; release jump.",
}


def preferred(state):
    motion = state["motion"]
    if motion == "rising" and state["jump_held"] and not state.get("crossing_gap"):
        next_feet = state["feet_y"] + (state.get("velocity_y") or 0) * state["frames_per_action"]
        if next_feet <= 48:
            return ["right_run", "right"]
    if motion == "rising" and state.get("land_before_edge"):
        return ["right_run", "right"]
    if (
        motion == "rising"
        and state["jump_held"]
        and (
            state.get("enemy_below_ahead")
            or state.get("crossing_gap")
            or (state["obstacle_dx"] is not None and state["obstacle_dx"] <= 12)
        )
    ):
        return ["right_run_jump", "right_jump"]
    if motion == "rising":
        return ["right_run_jump", "right_run"] if state["jump_held"] else ["right_run", "right"]
    if motion == "falling":
        if state.get("enemy_below_landing"):
            # Right without B slows a running Mario. Releasing every button lets him coast off.
            return ["right"]
        return ["right_run", "right", "no_op", "left"]
    if motion == "grounded" and state.get("takeoff_pending"):
        return ["right_run_jump", "right_jump"]
    if motion == "grounded" and state["jump_held"]:
        return ["right_run", "right"]
    enemy, obstacle = state["enemy_dx"], state["obstacle_dx"]
    # At full speed the scene advances about three pixels per game step.
    lead = min(24, 3 * state["frames_per_action"])
    obstacle_lead = 44
    if "obstacle_height" in state:
        obstacle_lead = min(80, max(20, 8 + 0.75 * state["obstacle_height"] + lead))
    hazard = (enemy is not None and enemy <= 21 + lead) or (
        obstacle is not None and obstacle <= obstacle_lead
    )
    terrain = state["terrain"]
    if (
        state.get("ground_to_screen_edge")
        or state.get("enemy_beyond_low_block")
        or state.get("enemy_below_ledge")
        or hazard
        or near_bank(terrain, state["frames_per_action"])
    ):
        return ["right_run_jump", "right_jump"]
    if terrain["kind"] != "continuous" or motion == "unknown":
        return ["right", "no_op", "right_jump"]
    return ["right_run", "right"]


def question(state, candidates):
    return {
        "action": {
            "type": "choice",
            "instructions": f"Reach the flag alive. Choose buttons for the next {state['frames_per_action']} NES frames. Distances are in pixels; positive Y points down.",
            "criteria": {key: DESCRIPTIONS[key] for key in candidates},
        }
    }


class Policy:
    def __init__(self, policy, mode, seed=0, device="cpu", allow_downloads=False):
        self.name, self.mode = policy, mode
        self.device = None
        self.rng = Random(seed)
        if policy == "laya":
            import laya
            from huggingface_hub import snapshot_download
            from huggingface_hub.errors import LocalEntryNotFoundError

            try:
                path = snapshot_download(
                    MODEL,
                    revision=REVISION,
                    local_files_only=not allow_downloads,
                    allow_patterns=[
                        "encoder/*",
                        "tokenizer/*",
                        "rl_agent_config.json",
                        "model.safetensors",
                    ],
                )
            except LocalEntryNotFoundError as error:
                raise RuntimeError(
                    "Laya checkpoint unavailable. For first use, pass --allow-model-downloads with network access."
                ) from error
            self.agent = laya.Agent(path, device=device, vegaml=False)
            self.device = str(self.agent.device)

    def choose(self, state):
        ranked = preferred(state)
        candidates = ranked if self.mode == "filtered" else list(ACTIONS)
        probabilities = None
        trace = {}
        if self.name == "laya" and len(candidates) == 1:
            (choice,) = candidates
            probabilities = {choice: 1.0}
            trace["model_inferred"] = False
        elif self.name == "laya":
            result = self.agent.predict(
                state, question(state, candidates), max_len=1024, head_max_len=256
            )
            answer = result["answers"]["action"]
            choice, probabilities = answer["choice"], answer["probabilities"]
            trace["model_inferred"] = True
        elif self.name == "random":
            choice = self.rng.choice(candidates)
            probabilities = {name: 1 / len(candidates) for name in candidates}
        else:
            choice = ranked[0]
        if choice not in candidates:
            raise ValueError(f"Policy returned {choice!r} outside {candidates}")
        return {"candidates": candidates, "action": choice, "probabilities": probabilities, **trace}


def main():
    p = argparse.ArgumentParser(description="Inspect or score a single controller decision.")
    p.add_argument("--state", type=Path, default=PROJECT_ROOT / "examples/state.json")
    p.add_argument("--device", default="cpu")
    p.add_argument("--inspect", action="store_true")
    p.add_argument("--candidate-mode", choices=("all", "filtered"), default="filtered")
    p.add_argument("--allow-model-downloads", action="store_true")
    a = p.parse_args()
    state = json.loads(a.state.read_text())
    candidates = preferred(state) if a.candidate_mode == "filtered" else ACTIONS
    result = (
        {"state": state, "questions": question(state, candidates)}
        if a.inspect
        else Policy(
            "laya", a.candidate_mode, device=a.device, allow_downloads=a.allow_model_downloads
        ).choose(state)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
