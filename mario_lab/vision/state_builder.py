from dataclasses import dataclass

CLASSES = ("mario", "enemy", "pipe", "block", "ground", "flag")
SOLIDS = {"pipe", "block", "ground"}


@dataclass(frozen=True)
class Box:
    label: str
    left: float
    top: float
    right: float
    bottom: float
    confidence: float | None = None
    source: str | None = None

    def overlaps(self, other):
        return (
            self.left < other.right
            and other.left < self.right
            and self.top < other.bottom
            and other.top < self.bottom
        )


def ground_ahead(boxes, mario, width, lookahead=48):
    """Join touching ground boxes at the same height. A pit needs two banks."""
    cx = (mario.left + mario.right) / 2
    floors = [b for b in boxes if b.label == "ground"]
    beneath = [b for b in floors if b.left <= cx < b.right and b.top >= mario.bottom - 4]
    if not beneath:
        return {"kind": "unknown"}
    floor = min(beneath, key=lambda b: b.top)
    edge = floor.right
    for b in sorted(floors, key=lambda b: b.left):
        if abs(b.top - floor.top) <= 4 and b.left <= edge + 2:
            edge = max(edge, b.right)
    distance = max(0, edge - mario.right)
    if distance >= lookahead:
        return {"kind": "continuous"}
    if edge >= width - 2:
        return {"kind": "unknown"}
    far_banks = [b.left for b in floors if b.left > edge + 2 and abs(b.top - floor.top) <= 4]
    if far_banks:
        return {"kind": "gap", "distance": distance, "width": min(far_banks) - edge}
    return {"kind": "edge", "distance": distance}


def near_bank(terrain, frames):
    return terrain.get("kind") in {"edge", "gap"} and terrain["distance"] <= 12 + min(24, 3 * frames)


def select_player(boxes):
    return max((b for b in boxes if b.label == "mario"), key=lambda b: b.confidence or 0, default=None)


def can_land_on_bank(boxes, mario, edge):
    ledges = [
        b
        for b in boxes
        if b.label in {"block", "pipe"}
        and b.left < mario.right + 48
        and b.right > mario.left
        and abs(b.right - edge) <= 5
    ]
    # Stacked stair detections share a right edge. A buried tile is not a landing surface.
    return any(
        0 <= b.top - mario.bottom <= 24
        and not any(
            upper.top < b.top
            and upper.bottom >= b.top - 3
            and upper.left < b.right
            and upper.right > b.left
            for upper in ledges
        )
        for b in ledges
    )


def covered_step(mario, step, boxes):
    """An upper stair can cover the entire strip of block beneath Mario's feet."""
    left, right = max(mario.left, step.left), min(mario.right, step.right)
    return step.label == "block" and any(
        upper.label == "block"
        and upper.top < step.top
        and abs(upper.bottom - step.top) <= 3
        and upper.left <= left + 2
        and upper.right >= right - 2
        for upper in boxes
    )


def build_state(boxes, width, previous, elapsed, last_action, frames_per_action, *, pipe_entry=False):
    from mario_lab.simulation.game import ACTION_BUTTONS

    mario = select_player(boxes)
    if mario is None:
        return None
    feet = mario.bottom
    velocity = round((feet - previous["feet_y"]) / elapsed, 2) if previous and elapsed else None
    below = [
        b
        for b in boxes
        if b.label in SOLIDS and b.right > mario.left and b.left < mario.right and b.top >= feet - 4
    ]
    contacts = [b for b in below if abs(b.top - feet) <= 4]
    if velocity is not None and velocity < 0:
        contacts = [
            b for b in contacts if previous["feet_y"] <= b.top + 4 or not covered_step(mario, b, boxes)
        ]
    if contacts:
        motion = "grounded"
    elif velocity is not None and velocity != 0:
        motion = "rising" if velocity < 0 else "falling"
    else:
        motion = "unknown"

    def nearest(labels):
        return min(
            (
                b
                for b in boxes
                if b.label in labels
                and b.right > mario.left
                and b.bottom > mario.top
                and b.top < feet - 3
            ),
            key=lambda b: b.left,
            default=None,
        )

    enemy = nearest({"enemy"})
    obstacle = nearest({"pipe", "block"})
    state = {
        "feet_y": feet,
        "velocity_y": velocity,
        "motion": motion,
        "terrain": ground_ahead(boxes, mario, width),
        "enemy_dx": max(0, enemy.left - mario.right) if enemy else None,
        "obstacle_dx": max(0, obstacle.left - mario.right) if obstacle else None,
        "previous_action": last_action,
        "jump_held": "A" in ACTION_BUTTONS[last_action],
        "frames_per_action": frames_per_action,
    }
    if pipe_entry:
        center = (mario.left + mario.right) / 2
        state["pipe_aligned"] = any(
            b.label == "pipe" and abs(b.top - feet) <= 4 and abs((b.left + b.right) / 2 - center) <= 8
            for b in contacts
        )
    if previous:
        from_ground = previous.get("motion") == "grounded" and state["jump_held"]
        fresh_jump = from_ground and not previous["jump_held"]
        bank = near_bank(previous.get("terrain", {}), frames_per_action)
        at_wall = state["obstacle_dx"] is not None and state["obstacle_dx"] <= 3
        if motion == "grounded" and fresh_jump and (at_wall or bank):
            # The first observation after takeoff can still show feet on the ground.
            state["takeoff_pending"] = True
        leaving_bank = bank and (fresh_jump or (from_ground and previous.get("takeoff_pending")))
        if motion != "grounded" and (previous.get("crossing_gap") or leaving_bank):
            state["crossing_gap"] = True
    if obstacle and motion in {"grounded", "unknown"}:
        state["obstacle_height"] = feet - obstacle.top

    def enemy_below_surface(top):
        return any(
            b.label == "enemy" and 0 < b.left - mario.right <= 90 and 8 < b.top - top <= 96
            for b in boxes
        )

    if (
        motion == "falling"
        and state["terrain"]["kind"] == "continuous"
        and not state["jump_held"]
        and not state.get("crossing_gap")
    ):
        # At running speed Mario can land on a narrow block and leave it within one observation.
        landing_depth = min(24, velocity * frames_per_action)
        if any(
            b.label in {"block", "pipe"}
            and 4 < b.top - feet <= landing_depth
            and b.right - mario.left <= 3 * frames_per_action
            and enemy_below_surface(b.top)
            for b in below
        ):
            state["enemy_below_landing"] = True
    if motion == "grounded" and not state["jump_held"]:
        if (
            state["terrain"]["kind"] == "unknown"
            and width - mario.right <= 3 * frames_per_action
            and any(b.label == "ground" and b.right >= width - 2 for b in contacts)
        ):
            state["ground_to_screen_edge"] = True
        # On landing, a low overhead block can cut short the next jump over an approaching enemy.
        # If the next observation leaves less than one stride before it, start the jump now.
        running = 3 * frames_per_action
        if (
            previous
            and previous.get("motion") == "falling"
            and enemy
            and state["terrain"]["kind"] == "continuous"
            and state["enemy_dx"] <= 21 + min(24, running) + 4 * frames_per_action
            and any(
                b.label == "block"
                and running < b.left - mario.right <= 2 * running
                and b.right < enemy.left
                and 0 < mario.top - b.bottom <= 8 * frames_per_action
                for b in boxes
            )
        ):
            state["enemy_beyond_low_block"] = True
        # A drop can put Mario beside an enemy before the next ground-level decision.
        on_platform_edge = any(
            b.label in {"block", "pipe"} and 0 < b.right - mario.left <= 28 and abs(b.top - feet) <= 4
            for b in below
        )
        if on_platform_edge and enemy_below_surface(feet):
            state["enemy_below_ledge"] = True
    if motion == "rising" and any(
        b.label == "enemy" and 0 <= b.left - mario.right <= 80 and 0 <= b.top - feet <= 96
        for b in boxes
    ):
        state["enemy_below_ahead"] = True
    terrain = state["terrain"]
    if motion == "rising" and not state.get("crossing_gap") and terrain["kind"] in {"edge", "gap"}:
        # A raised platform ends over the near bank. Shorten the jump to land on its top.
        landing = can_land_on_bank(boxes, mario, mario.right + terrain["distance"])
        # Preserve the model's existing explicit negatives inside its original observation window.
        if landing or terrain["distance"] <= 44:
            state["land_before_edge"] = landing
    return state
