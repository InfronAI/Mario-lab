import argparse
import json
from datetime import datetime
from pathlib import Path

from PIL import Image

from mario_lab.policies.decision import preferred
from mario_lab.simulation.game import STAGES, advance, make_env, positive, scripted
from mario_lab.vision.perception import ram_boxes
from mario_lab.vision.state_builder import CLASSES, build_state


def write_labels(path, shape, boxes):
    height, width = shape[:2]
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w") as output:
        for box in boxes:
            xywh = (
                (box.left + box.right) / (2 * width),
                (box.top + box.bottom) / (2 * height),
                (box.right - box.left) / width,
                (box.bottom - box.top) / height,
            )
            print(CLASSES.index(box.label), *(f"{value:.6f}" for value in xywh), file=output)


class Keyboard:
    def __init__(self):
        import pygame

        self.pg = pygame
        pygame.display.init()
        self.window = pygame.display.set_mode((768, 720))
        pygame.display.set_caption("Mario-lab | arrows + Z jump / X run | Esc quit")
        self.clock = pygame.time.Clock()

    def action(self, image):
        pg = self.pg
        surface = pg.image.frombytes(image.tobytes(), (image.shape[1], image.shape[0]), "RGB")
        self.window.blit(pg.transform.scale(surface, self.window.get_size()), (0, 0))
        pg.display.flip()
        self.clock.tick(60)
        for event in pg.event.get():
            if event.type == pg.QUIT or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
                return None
        keys = pg.key.get_pressed()
        if keys[pg.K_DOWN]:
            return "down"
        if keys[pg.K_RIGHT]:
            return "right" + ("_run" if keys[pg.K_x] else "") + ("_jump" if keys[pg.K_z] else "")
        return "left" if keys[pg.K_LEFT] else "no_op"


def main():
    p = argparse.ArgumentParser(description="Capture RGB frames grouped by session and episode.")
    p.add_argument("--mode", choices=("scripted", "human", "rules"), default="scripted")
    p.add_argument("--steps", type=positive, default=6000)
    p.add_argument("--every", type=positive, default=8)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", type=Path, default=Path("captures"))
    p.add_argument(
        "--ram-labels", action="store_true", help="Write approximate YOLO labels from SMB1 RAM."
    )
    p.add_argument(
        "--frames-per-action", type=positive, default=5, help="Decision interval for rules mode"
    )
    p.add_argument("--stage", choices=STAGES, default="1-1")
    args = p.parse_args()
    session = args.out / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    session.mkdir(parents=True)
    env = make_env(args.stage)
    keyboard = None
    try:
        keyboard = Keyboard() if args.mode == "human" else None
        image, info = env.reset(seed=args.seed)
        episode = frame = 0
        state, action = None, "no_op"
        with (session / "frames.jsonl").open("w") as manifest:
            for _ in range(args.steps):
                sample = frame % args.every == 0
                decide = args.mode == "rules" and frame % args.frames_per_action == 0
                boxes = (
                    ram_boxes(image, info, env.unwrapped.ram)
                    if decide or (sample and args.ram_labels)
                    else []
                )
                if decide:
                    state = build_state(
                        boxes,
                        image.shape[1],
                        state,
                        args.frames_per_action,
                        action,
                        args.frames_per_action,
                    )
                    action = preferred(state)[0] if state else "no_op"
                elif args.mode != "rules":
                    action = keyboard.action(image) if keyboard else scripted(frame)
                if action is None:
                    break
                if sample:
                    path = session / "images" / f"ep{episode:04d}" / f"{frame:07d}.png"
                    path.parent.mkdir(exist_ok=True, parents=True)
                    Image.fromarray(image).save(path)
                    if args.ram_labels:
                        labels = (
                            session
                            / "labels"
                            / path.relative_to(session / "images").with_suffix(".txt")
                        )
                        write_labels(labels, image.shape, boxes)
                    row = {
                        "image": str(path.relative_to(session)),
                        "episode": episode,
                        "stage": args.stage,
                        "frame": frame,
                        "next_action": action,
                        "x_pos": info["x_pos"],
                        "mode": args.mode,
                        "seed": args.seed,
                    }
                    print(json.dumps(row), file=manifest)
                image, info, _, _, _, reason = advance(env, action, 1)
                frame += 1
                if reason:
                    image, info = env.reset()
                    state, action = None, "no_op"
                    episode += 1
                    frame = 0
    finally:
        if keyboard:
            keyboard.pg.quit()
        env.close()
    print(session)


if __name__ == "__main__":
    main()
