import unittest

from mario_lab.simulation.game import PAD_ACTIONS, make_env
from mario_lab.simulation.nes_sound import SoundDriver


class NESSoundTest(unittest.TestCase):
    def test_local_driver_matches_game_music_state_and_jump_changes_the_registers(self):
        env = make_env()
        try:
            driver = SoundDriver(env.unwrapped._rom_path)
            traces = []
            for action in ("no_op", "right_run_jump"):
                env.reset(seed=0)
                trace = []
                for step in range(100):
                    ram = env.unwrapped.ram
                    before = ram.tobytes()
                    env.step(PAD_ACTIONS.index(action if 70 <= step < 80 else "no_op"))
                    after = ram.tobytes()
                    trace.append(driver.frame(before, ram))
                    self.assertEqual(after, ram.tobytes())
                    self.assertEqual(driver.bus[0x7B0:0x7D0], ram[0x7B0:0x7D0].tobytes())
                traces.append(trace)
            self.assertEqual(traces[0][:70], traces[1][:70])
            self.assertNotEqual(traces[0][70:], traces[1][70:])
        finally:
            env.close()
