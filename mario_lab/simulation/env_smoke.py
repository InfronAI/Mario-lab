import argparse
import json
from collections import Counter
from importlib.metadata import version
from pathlib import Path

from PIL import Image

from mario_lab.simulation.game import STAGES, advance, make_env, positive, scripted


def main():
    p = argparse.ArgumentParser(description="Exercise the NES and save a smoke report.")
    p.add_argument("--steps", type=positive, default=500)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", type=Path, default=Path("runs/smoke"))
    p.add_argument("--stage", choices=STAGES, default="1-1")
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    actions, endings = Counter(), Counter()
    env = make_env(args.stage)
    try:
        image, info = env.reset(seed=args.seed)
        Image.fromarray(image).save(args.out / "first.png")
        max_x = info["x_pos"]
        frame = 0
        for step in range(args.steps):
            action = scripted(frame)
            actions[action] += 1
            image, info, _, _, x, reason = advance(env, action, 1)
            max_x = max(x, max_x)
            frame += 1
            if reason:
                endings[reason] += 1
                if step + 1 < args.steps:
                    image, info = env.reset()
                    frame = 0
        Image.fromarray(image).save(args.out / "last.png")
    finally:
        env.close()
    report = {
        "stage": args.stage,
        "steps": args.steps,
        "actions": actions,
        "endings": endings,
        "max_x": max_x,
        "last_x": info["x_pos"],
        "seed": args.seed,
        "versions": {
            name: version(name) for name in ("gym-super-mario-bros", "gymnasium", "nes-py", "numpy")
        },
    }
    data = json.dumps(report, indent=2)
    (args.out / "report.json").write_text(data + "\n")
    print(data)


if __name__ == "__main__":
    main()
