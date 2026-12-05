import unittest

from mario_lab.policies.decision import Policy, preferred
from mario_lab.simulation.game import advance
from mario_lab.vision.state_builder import Box, build_state


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.mario = Box("mario", 36, 192, 52, 208)
        self.floor = Box("ground", 0, 208, 128, 240)

    def state(self, *others, **kwargs):
        return build_state(
            [self.mario, *others],
            256,
            kwargs.get("previous"),
            kwargs.get("elapsed", 5),
            kwargs.get("last_action", "right"),
            5,
        )

    def test_ground_evidence(self):
        near = Box("ground", 0, 208, 64, 240)
        far = Box("ground", 96, 208, 256, 240)
        self.assertEqual(self.state()["terrain"], {"kind": "unknown"})
        self.assertEqual(self.state(near)["terrain"], {"kind": "edge", "distance": 12})
        self.assertEqual(self.state(near, far)["terrain"], {"kind": "gap", "distance": 12, "width": 32})
        joined = Box("ground", 64, 208, 128, 240)
        self.assertEqual(self.state(near, joined)["terrain"]["kind"], "continuous")

    def test_jump_at_viewport_boundary_requires_ground_to_the_edge(self):
        mario = Box("mario", 239, 196, 249, 208)
        floor = Box("ground", 0, 208, 255, 240)
        state = build_state([mario, floor], 256, None, 0, "right", 5)
        self.assertEqual(state["terrain"]["kind"], "unknown")
        self.assertTrue(state["ground_to_screen_edge"])
        self.assertEqual(preferred(state)[0], "right_run_jump")
        unseen = build_state([mario], 256, None, 0, "right", 5)
        self.assertNotIn("ground_to_screen_edge", unseen)
        self.assertEqual(preferred(unseen)[0], "right")

    def test_velocity_uses_executed_frames_and_missing_player_stops(self):
        state = self.state(previous={"feet_y": 218}, elapsed=5)
        self.assertEqual((state["velocity_y"], state["motion"]), (-2, "rising"))
        self.assertIsNone(build_state([self.floor], 256, None, 0, "no_op", 5))

    def test_release_jump_before_next_takeoff(self):
        enemy = Box("enemy", 71, 192, 87, 208)
        self.assertEqual(self.state(self.floor, enemy)["enemy_dx"], 19)
        self.assertEqual(
            set(preferred(self.state(self.floor, enemy))), {"right_jump", "right_run_jump"}
        )
        state = self.state(self.floor, enemy, last_action="right_jump")
        self.assertTrue(set(preferred(state)).isdisjoint({"right_run_jump", "right_jump"}))
        result = Policy("random", "filtered", 1).choose(state)
        self.assertIn(result["action"], preferred(state))

    def test_shortens_jump_to_land_on_raised_near_bank(self):
        player = Box("mario", 36, 113, 46, 125)
        banks = [Box("ground", 0, 208, 80, 240), Box("ground", 112, 208, 256, 240)]
        ledge = Box("block", 48, 144, 80, 160)
        state = build_state([player, *banks, ledge], 256, {"feet_y": 135}, 5, "right_run_jump", 5)
        self.assertTrue(state["land_before_edge"])
        self.assertEqual(preferred(state), ["right_run", "right"])
        open_air = build_state([player, *banks], 256, {"feet_y": 135}, 5, "right_run_jump", 5)
        self.assertFalse(open_air.get("land_before_edge"))
        self.assertIn("right_run_jump", preferred(open_air))

    def test_preserves_jump_after_taking_off_from_the_bank(self):
        player = Box("mario", 36, 113, 46, 125)
        boxes = [
            player,
            Box("ground", 0, 208, 64, 240),
            Box("ground", 96, 208, 256, 240),
            Box("block", 32, 144, 64, 160),
        ]
        takeoff = {
            "feet_y": 144,
            "motion": "grounded",
            "terrain": {"kind": "gap", "distance": 18},
            "jump_held": False,
        }
        state = build_state(boxes, 256, takeoff, 5, "right_run_jump", 5)
        self.assertTrue(state["crossing_gap"])
        self.assertFalse(state.get("land_before_edge"))
        self.assertEqual(preferred(state), ["right_run_jump", "right_jump"])
        landed = self.state(self.floor, previous=state, last_action="right_run")
        self.assertFalse(landed.get("crossing_gap"))

    def test_shortens_jump_when_raised_bank_first_enters_view(self):
        boxes = [
            Box("mario", 136, 117, 146, 130),
            Box("ground", 0, 208, 192, 240),
            Box("ground", 224, 208, 256, 240),
            Box("block", 160, 144, 192, 160),
        ]
        state = build_state(boxes, 256, {"feet_y": 148}, 7, "right_run_jump", 7)
        self.assertEqual(state["terrain"]["distance"], 46)
        self.assertTrue(state["land_before_edge"])
        self.assertEqual(preferred(state)[0], "right_run")

    def test_bank_landing_requires_an_exposed_surface(self):
        player = Box("mario", 155, 142, 163, 154)
        banks = [Box("ground", 0, 208, 206, 240), Box("ground", 238, 208, 256, 240)]
        base = Box("block", 160, 160, 206, 176)
        upper = Box("block", 175, 144, 206, 160)
        floating = Box("block", 175, 96, 206, 112)
        for cap, expected in ((upper, False), (floating, True)):
            state = build_state(
                [player, *banks, base, cap], 256, {"feet_y": 174}, 5, "right_run_jump", 5
            )
            self.assertEqual(state["land_before_edge"], expected)

    def test_rising_past_buried_stair_does_not_release_jump(self):
        mario = Box("mario", 173, 162, 183, 174)
        lower = Box("block", 182.4, 176, 230, 192)
        covered = Box("block", 183.2, 160, 213, 176)
        exposed = Box("block", 199, 160, 213, 176)
        previous = {"feet_y": 192, "motion": "grounded", "jump_held": True}
        for upper, motion in ((covered, "rising"), (exposed, "grounded")):
            with self.subTest(upper=upper):
                state = build_state([mario, lower, upper], 256, previous, 5, "right_run_jump", 5)
                self.assertEqual(state["motion"], motion)
                self.assertEqual("right_run_jump" in preferred(state), motion == "rising")

    def test_landing_before_low_block_and_enemy_brings_jump_forward(self):
        enemy = Box("enemy", 106, 194, 116, 207)
        previous = {"motion": "falling", "feet_y": 194, "jump_held": False}
        low = Box("block", 72, 144, 88, 160)
        high = Box("block", 72, 80, 88, 96)
        for overhead, expected in ((low, True), (high, False)):
            with self.subTest(overhead=overhead):
                state = self.state(
                    self.floor, enemy, overhead, previous=previous, last_action="right_run"
                )
                self.assertEqual(bool(state.get("enemy_beyond_low_block")), expected)
                self.assertEqual("right_run_jump" in preferred(state), expected)
        clear = self.state(self.floor, low, previous=previous)
        self.assertNotIn("enemy_beyond_low_block", clear)
        self.assertEqual(preferred(clear)[0], "right_run")

    def test_maintains_jump_when_enemy_is_below_the_landing_path(self):
        state = self.state(
            Box("ground", 0, 235, 256, 240),
            Box("enemy", 75, 215, 87, 230),
            previous={"feet_y": 224},
            last_action="right_run_jump",
        )
        self.assertTrue(state["enemy_below_ahead"])
        self.assertEqual(preferred(state), ["right_run_jump", "right_jump"])

    def test_obstacle_height_and_cadence_change_launch_distance(self):
        tall = Box("pipe", 112, 160, 144, 208)
        low = Box("block", 112, 192, 128, 208)

        def candidates(obstacle, hold):
            state = build_state([self.mario, self.floor, obstacle], 256, None, 0, "right", hold)
            return preferred(state)

        self.assertEqual(candidates(tall, 6)[0], "right_run_jump")
        self.assertEqual(candidates(tall, 4)[0], "right_run")
        self.assertEqual(candidates(low, 6)[0], "right_run")

    def test_jumps_from_raised_ledge_over_enemy(self):
        mario = Box("mario", 36, 132, 46, 144)
        platform = Box("block", 25, 144, 52, 160)
        enemy = Box("enemy", 110, 196, 120, 208)
        state = build_state([mario, platform, self.floor, enemy], 256, None, 0, "right_run", 4)
        self.assertIsNone(state["enemy_dx"])
        self.assertTrue(state["enemy_below_ledge"])
        self.assertEqual(preferred(state)[0], "right_run_jump")

    def test_release_before_jumping_out_of_view(self):
        state = self.state(previous={"feet_y": 228}, last_action="right_run_jump")
        state.update(motion="rising", feet_y=57, velocity_y=-4)
        self.assertEqual(preferred(state), ["right_run", "right"])
        state["crossing_gap"] = True
        self.assertIn("right_run_jump", preferred(state))

    def test_slows_before_landing_on_narrow_platform_over_enemy(self):
        player = Box("mario", 136, 117, 146, 130)
        floor = Box("ground", 0, 208, 256, 240)
        platform = Box("block", 138, 144, 154, 160)
        enemy = Box("enemy", 233, 195, 243, 204)
        previous = {"feet_y": 100, "motion": "falling"}
        boxes = [player, floor, platform, enemy]
        state = build_state(boxes, 256, previous, 6, "right_run", 6)
        self.assertTrue(state["enemy_below_landing"])
        self.assertEqual(preferred(state), ["right"])
        policy = Policy.__new__(Policy)
        policy.name, policy.mode = "laya", "filtered"
        choice = policy.choose(state)
        self.assertEqual(choice["probabilities"], {"right": 1.0})
        self.assertFalse(choice["model_inferred"])
        safe = build_state(boxes[:-1], 256, previous, 6, "right_run", 6)
        self.assertEqual(preferred(safe)[0], "right_run")
        wide = Box("block", 138, 144, 164, 160)
        safe = build_state([player, floor, wide, enemy], 256, previous, 6, "right_run", 6)
        self.assertEqual(preferred(safe)[0], "right_run")
        crossing = build_state(boxes, 256, {**previous, "crossing_gap": True}, 6, "right_run", 6)
        self.assertNotIn("enemy_below_landing", crossing)

    def test_takeoff_at_wall_gets_one_extra_observation(self):
        wall = Box("pipe", 53, 144, 85, 208)
        grounded = self.state(self.floor, wall)
        held = self.state(self.floor, wall, previous=grounded, last_action="right_run_jump")
        self.assertTrue(held["takeoff_pending"])
        self.assertEqual(preferred(held)[0], "right_run_jump")
        still_grounded = self.state(self.floor, wall, previous=held, last_action="right_run_jump")
        self.assertFalse(still_grounded.get("takeoff_pending"))
        self.assertEqual(preferred(still_grounded)[0], "right_run")

    def test_delayed_takeoff_keeps_gap_crossing_intent(self):
        ground = Box("ground", 0, 208, 65, 240)
        far = Box("ground", 95, 208, 256, 240)
        takeoff = self.state(ground, far)
        pending = self.state(ground, far, previous=takeoff, last_action="right_run_jump")
        self.assertTrue(pending["takeoff_pending"])
        airborne = build_state(
            [Box("mario", 38, 170, 54, 182), ground, far], 256, pending, 3, "right_run_jump", 3
        )
        self.assertTrue(airborne["crossing_gap"])
        self.assertIn("right_run_jump", preferred(airborne))

    def test_button_hold_stops_at_death(self):
        class Env:
            calls = 0

            def step(self, action):
                self.calls += 1
                if self.calls > 2:
                    raise AssertionError("stepped after terminal frame")
                return None, 1, self.calls == 2, False, {"x_pos": self.calls, "death": self.calls == 2}

        _, _, reward, frames, max_x, reason = advance(Env(), "right_run", 5)
        self.assertEqual((reward, frames, max_x, reason), (2, 2, 2, "death"))


if __name__ == "__main__":
    unittest.main()
