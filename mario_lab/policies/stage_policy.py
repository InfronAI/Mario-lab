"""A controller whose jump timing and trigger distances are fitted by NES rollouts."""

import json

from mario_lab.paths import PROJECT_ROOT
from mario_lab.policies.decision import preferred

REPORT = PROJECT_ROOT / "models/stage-policies.json"
RUN, JUMP = "right_run", "right_run_jump"


def score(row):
    results = row["episodes"]
    return (
        sum(r["reason"] == "flag_get" for r in results),
        min(r["max_x"] for r in results),
        sum(r["max_x"] for r in results),
    )


class StagePolicy:
    def __init__(self, params):
        self.params = params
        self.tick = 0
        self.pipe_entry = "skip_pipes" in params
        self.aligned = False
        self.pipe_count = 0
        self.schedule = params.get("schedule", [])

    @classmethod
    def load(cls, stage):
        return cls(json.loads(REPORT.read_text())["stages"][stage]["params"])

    def choose(self, state):
        p = self.params
        for point in self.schedule:
            if self.tick < point["at"]:
                break
            p = point["params"]
        phase = (self.tick + p["offset"]) % p["period"]
        self.tick += 1
        if p["mode"] == "rules":
            candidates = preferred(state)
            action = candidates[0]
        else:
            candidates = [RUN, JUMP]
            jump = phase < p["hold"]
            if p["mode"] == "reactive":
                enemy, wall = state["enemy_dx"], state["obstacle_dx"]
                if state["motion"] == "grounded":
                    jump = not state["jump_held"] and (
                        (enemy is not None and enemy <= p["lead"])
                        or (wall is not None and wall <= p["lead"])
                        or state["terrain"].get("distance", 1000) <= p["lead"]
                        or (p["cruise_jump"] and jump)
                    )
                elif state["motion"] == "rising":
                    jump = state["jump_held"]
            if p["mode"] == "swim":
                jump = jump and state["feet_y"] >= p["depth"]
            if p.get("walk"):
                candidates = ["right", "right_jump"]
            action = candidates[int(jump)]
        if self.pipe_entry:
            aligned = state["pipe_aligned"]
            if aligned and not self.aligned:
                self.pipe_count += 1
                candidates = [*candidates, "down"]
                if self.pipe_count > self.params["skip_pipes"]:
                    action = "down"
            self.aligned = aligned
        return {"action": action, "candidates": candidates, "probabilities": None}
