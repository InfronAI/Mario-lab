"""Fit NES RGB tile and player templates using the stage controllers' training openings."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from mario_lab.experiments.activity import report_progress
from mario_lab.policies.stage_policy import REPORT, StagePolicy
from mario_lab.simulation.game import STAGES, advance, make_env, positive, start_episode
from mario_lab.vision.perception import ram_boxes, tile_label
from mario_lab.vision.rgb_geometry import ASSET, TILE_LABELS, sprite_colors, tile_keys
from mario_lab.vision.state_builder import build_state, select_player


def collect_stage(job):
    stage, settings, delays, cadence, limit = job
    tiles, sprites = Counter(), Counter()
    count = 0
    env = make_env(stage)
    try:
        for delay in delays:
            image, info, opening = start_episode(env, 0, delay)
            policy = StagePolicy(settings)
            state, action, elapsed = None, "no_op", 0
            ending = opening and opening["end_reason"]
            for _ in range(limit):
                if ending:
                    break
                ram = env.unwrapped.ram
                boxes = ram_boxes(image, info, ram)
                state = build_state(
                    boxes, image.shape[1], state, elapsed, action, cadence, pipe_entry=policy.pipe_entry
                )
                if state is None:
                    break
                action = policy.choose(state)["action"]
                scroll = info["x_pos"] - info["left_x_pos"]
                phase = (-scroll) % 16
                labels = []
                for row in range(13):
                    for x in range(phase, 241, 16):
                        page, offset = divmod(((scroll + x) // 16) % 32, 16)
                        tile = ram[0x500 + page * 0xD0 + row * 16 + offset]
                        labels.append(TILE_LABELS.index(tile_label(tile, ram[0x74E], row) or ""))
                # The next rendered frame shows the collision layout just sampled above.
                image, info, _, _, _, ending = advance(env, action, 1)
                keys, _ = tile_keys(image)
                tiles.update(zip(keys[:, phase::16].ravel().tolist(), labels, strict=True))
                player = select_player(boxes)
                x, y = player.left - 3, player.bottom - 15
                if 0 <= x <= 240 and 0 <= y <= 224 and player.bottom - player.top == 12:
                    mask = sprite_colors(image[y : y + 16, x : x + 16])
                    if min(np.bincount(mask.ravel(), minlength=4)) > 6:
                        sprites[mask.tobytes()] += 1
                count += 1
                if not ending and cadence > 1:
                    image, info, _, _, _, ending = advance(env, action, cadence - 1)
                elapsed = cadence
    finally:
        env.close()
    return tiles, sprites, count


def fit(args):
    source = args.policies.read_bytes()
    report = json.loads(source)
    jobs = [
        (
            s,
            report["stages"][s]["params"],
            report["train_delays"],
            report["cadence"],
            report["decision_limit"],
        )
        for s in STAGES
    ]
    with ProcessPoolExecutor(args.workers) as pool:
        samples = []
        for job, sample in zip(jobs, pool.map(collect_stage, jobs), strict=True):
            samples.append(sample)
            report_progress(job[0], "observations", sample[2])
    global_tiles, sprites = Counter(), Counter()
    for stage_tiles, stage_sprites, _ in samples:
        global_tiles.update(stage_tiles)
        sprites.update(stage_sprites)
    keys = sorted({key for key, _ in global_tiles})
    key_index = {key: i for i, key in enumerate(keys)}
    # A sentinel gives searchsorted a valid unknown entry beyond the largest training key.
    labels = np.full((len(STAGES), len(keys) + 1), -1, dtype=np.int8)
    for i, (local, _, _) in enumerate(samples):
        votes = defaultdict(Counter)
        for (key, label), n in global_tiles.items():
            votes[key][label] = n + 2 * local[key, label]
        for key, tally in votes.items():
            label, n = tally.most_common(1)[0]
            if n >= 5 and n > 0.9 * sum(tally.values()):
                labels[i, key_index[key]] = label
    patterns = [
        np.frombuffer(key, dtype=np.uint8).reshape(16, 16)
        for key, n in sprites.most_common()
        if n >= 20
    ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.output.parent, suffix=".npz", delete=False) as f:
        path = Path(f.name)
    try:
        np.savez_compressed(
            path,
            version=1,
            stages=STAGES,
            keys=np.array([*keys, 2**63], dtype=np.uint64),
            labels=labels,
            sprites=np.stack(patterns),
            train_delays=report["train_delays"],
            observations=[c for _, _, c in samples],
            policy_sha256=sha256(source).hexdigest(),
        )
        path.replace(args.output)
    finally:
        path.unlink(missing_ok=True)
    report_progress(
        f"{len(jobs)} stages, {sum(c for _, _, c in samples)} observations, {len(patterns)} sprite templates"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--policies", type=Path, default=REPORT)
    p.add_argument("--output", type=Path, default=ASSET)
    p.add_argument("--workers", type=positive, default=4)
    fit(p.parse_args())


if __name__ == "__main__":
    main()
