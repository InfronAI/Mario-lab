"""Single-stage NES environments and their discrete controller."""

from argparse import ArgumentTypeError
from hashlib import blake2b

CASTLE_STAGE = "8-4"
STAGES = tuple(f"{world}-{level}" for world in range(1, 9) for level in range(1, 5))


def env_id(stage):
    if stage not in STAGES:
        raise ValueError(f"未知关卡 {stage!r}")
    return f"SuperMarioBros-{stage}-v0"


def stage_from_env(identifier):
    for stage in STAGES:
        if identifier == env_id(stage):
            return stage
    raise ValueError(f"未知模拟器环境 {identifier!r}")


ENV_ID = env_id("1-1")
ACTION_BUTTONS = {
    "no_op": ["NOOP"],
    "right": ["right"],
    "right_jump": ["right", "A"],
    "right_run": ["right", "B"],
    "right_run_jump": ["right", "A", "B"],
    "left": ["left"],
    "down": ["down"],
}
PAD_ACTIONS = tuple(ACTION_BUTTONS)
# Original six-choice policies and historical Laya prompts use this vocabulary.
ACTIONS = tuple(action for action in PAD_ACTIONS if action != "down")


def positive(value):
    number = int(value)
    if number < 1:
        raise ArgumentTypeError("expected a positive integer")
    return number


def make_env(stage="1-1"):
    import gym_super_mario_bros  # noqa: F401 - registers the NES environments
    import gymnasium as gym
    from nes_py.wrappers import JoypadSpace

    return JoypadSpace(gym.make(env_id(stage), render_mode="rgb_array"), list(ACTION_BUTTONS.values()))


def frame_digest(image):
    return blake2b(image.tobytes(), digest_size=16).hexdigest()


def scripted(frame):
    return "right_run_jump" if 20 <= frame % 55 < 44 else "right_run"


def outcome(info, terminated, truncated):
    if info.get("flag_get"):
        return "flag_get"
    if truncated or info.get("timeout"):
        return "timeout"
    if info.get("death") or info.get("is_dying") or info.get("is_dead"):
        return "death"
    if terminated:
        return "terminated"
    return None


def advance(
    env,
    action,
    count,
    *,
    start_frame=0,
    on_intermediate=None,
    on_penultimate=None,
    reward_components=None,
):
    reward_sum = 0.0
    max_x = 0
    for steps in range(1, count + 1):
        image, reward, terminated, truncated, info = env.step(PAD_ACTIONS.index(action))
        reward_sum += float(reward)
        if reward_components is not None:
            for key, raw_value in info["reward_components"].items():
                reward_components[key] = reward_components.get(key, 0.0) + raw_value
        max_x = max(max_x, info["x_pos"])
        reason = outcome(info, terminated, truncated)
        if reason:
            break
        if on_penultimate is not None and steps + 1 == count:
            on_penultimate(image)
        # The next observation (or end record) supplies the last image of the hold.
        if on_intermediate is not None and steps < count:
            on_intermediate(start_frame + steps, image, info)
    return image, info, reward_sum, steps, max_x, reason


def start_episode(env, seed, delay=0, *, reward_components=None):
    """Reset, then release all buttons for the requested number of emulator steps."""
    if type(delay) is not int or delay < 0:
        raise ValueError("start delay must be a nonnegative integer")
    image, info = env.reset(seed=seed)
    if delay == 0:
        return image, info, None
    initial_x = info["x_pos"]
    image, info, reward, frames, max_x, ending = advance(
        env, "no_op", delay, reward_components=reward_components
    )
    return (
        image,
        info,
        {
            "action": "no_op",
            "requested_frames": delay,
            "frames": frames,
            "x_before": initial_x,
            "max_x": max(initial_x, max_x),
            "reward": reward,
            "end_reason": ending,
            "rgb_digest": frame_digest(image),
        },
    )


def section(info, ram):
    """Identify the 8-4 room actually loaded. Merely passing a pipe can trigger a loopback."""
    if ram[0x74E] == 0:
        return 3  # water area
    x = info["x_pos"]
    if x >= 4096:
        return 4
    if x >= 3072:
        return 2
    return int(x >= 1792)


def stage_section(stage, info, ram):
    if stage == CASTLE_STAGE:
        return section(info, ram)
    # The exits of the two underground stages load a separate outdoor flag area.
    return int(stage in ("1-2", "4-2") and ram[0x74E] == 1)
