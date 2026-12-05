import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean


def wins(episodes):
    return {e["delay"] for e in episodes if e["reason"] == "flag_get"}


def summarize(path):
    actions = Counter()
    player_sources = Counter()
    filtered = False
    compared = disagreements = 0
    frames = stall = max_stall = max_x = 0
    delay_frames = 0
    perception, decisions = [], []
    reason, death_x, flag = "incomplete", None, False
    with path.open(encoding="utf-8") as log:
        for line in log:
            row = json.loads(line)
            if "perception_ms" in row:
                perception.append(row["perception_ms"])
            if row["event"] == "start":
                delay = row.get("start_delay", {})
                delay_frames = delay.get("frames", 0)
                max_x = max(row["x"], delay.get("max_x", row["x"]))
                filtered = row.get("mode") == "filtered"
            elif row["event"] == "end":
                reason = row["reason"]
                flag = row["flag_get"]
                if reason == "death":
                    death_x = row["x"]
            elif row["event"] == "step":
                actions[row["action"]] += 1
                if filtered and row.get("candidates"):
                    compared += 1
                    disagreements += row["action"] != row["candidates"][0]
                players = [box for box in row.get("boxes", ()) if box["label"] == "mario"]
                if players:
                    chosen = max(players, key=lambda box: box.get("confidence") or 0)
                    if chosen.get("source"):
                        player_sources[chosen["source"]] += 1
                frames += row["frames"]
                stall = 0 if row["max_x"] > max_x else stall + row["frames"]
                max_stall = max(max_stall, stall)
                max_x = max(max_x, row["max_x"])
                decisions.append(row["decision_ms"])
    return {
        "log": str(path),
        "reason": reason,
        "flag_get": flag,
        "max_x": max_x,
        "death_x": death_x,
        "frames": delay_frames + frames,
        "start_delay_frames": delay_frames,
        "control_frames": frames,
        "decisions": len(decisions),
        "actions": dict(actions),
        "rule_comparison": {"decisions": compared, "different": disagreements} if compared else None,
        "player_sources": dict(player_sources),
        "longest_frames_without_new_max": max_stall,
        "mean_perception_ms": round(mean(perception), 2) if perception else None,
        "mean_decision_ms": round(mean(decisions), 2) if decisions else None,
    }


def main():
    p = argparse.ArgumentParser(description="Summarize one or more Mario-lab trajectories.")
    p.add_argument("logs", type=Path, nargs="+")
    for path in p.parse_args().logs:
        print(json.dumps(summarize(path), indent=2))


if __name__ == "__main__":
    main()
