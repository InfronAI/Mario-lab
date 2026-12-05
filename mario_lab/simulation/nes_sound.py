"""Recover SMB's APU writes from the live console RAM without modifying the game."""

import gymnasium as gym

# Start of the original NTSC SMB1 sound subroutine, in the installed local iNES ROM.
# Identify it once instead of copying any music data into this project.
DRIVER_SIGNATURE = bytes.fromhex("ad7007d0048d154060a9ff8d1740a90f8d1540")
RETURN_PC = 0x6000


class SoundBus(bytearray):
    def __setitem__(self, address, value):
        if isinstance(address, int) and 0x4000 <= address <= 0x4017:
            self.events.extend((self.cpu.processorCycles, address - 0x4000, value))
        super().__setitem__(address, value)


class SoundDriver:
    def __init__(self, rom_path):
        from py65.devices.mpu6502 import MPU

        with open(rom_path, "rb") as rom:
            header = rom.read(16)
            if header[:4] != b"NES\x1a" or header[4] != 2:
                raise ValueError("Unrecognized SMB sound ROM")
            if header[6] & 4:
                rom.read(512)
            prg = rom.read(32768)
        if prg.count(DRIVER_SIGNATURE) != 1:
            raise ValueError("SMB sound driver not found")
        self.entry = 0x8000 + prg.index(DRIVER_SIGNATURE)
        self.bus = SoundBus(65536)
        self.bus[0x8000:] = prg
        self.cpu = MPU(memory=self.bus)
        self.bus.cpu = self.cpu

    def execute(self, before, queues):
        cpu, bus = self.cpu, self.bus
        bus[:2048] = before
        for address, value in queues:
            bus[address] = value
        bus[0x1FE:0x200] = (RETURN_PC - 1).to_bytes(2, "little")
        cpu.pc, cpu.sp, cpu.a, cpu.x, cpu.y, cpu.p = self.entry, 0xFD, 0, 0, 0, 0x24
        cpu.processorCycles = 0
        bus.events = []
        while cpu.pc != RETURN_PC:
            if cpu.processorCycles >= 29781:
                raise ValueError("SMB sound driver exceeded one frame")
            cpu.step()
        return bus.events

    def frame(self, before, after):
        writes = self.execute(before, ())
        # A sound request can be queued and consumed between two exposed video frames.
        # The NES leaves the accepted effect ID and its remaining duration in RAM.
        queues = []
        for queue, active, timer in (
            (0xFF, 0xF1, 0x7BB),
            (0xFE, 0xF2, 0x7BD),
            (0xFD, 0xF3, 0x7BF),
            (0xFA, 0x7B2, None),
            (0xFB, 0xF4, None),
            (0xFC, 0x7B1, None),
        ):
            value = int(after[active])
            restarted = timer is not None and after[timer] > self.bus[timer]
            if value and (self.bus[active] != value or restarted):
                queues.append((queue, value))
        return self.execute(before, queues) if queues else writes


class SoundEnv(gym.Wrapper):
    def __init__(self, env, emit):
        super().__init__(env)
        self.driver = SoundDriver(self.unwrapped._rom_path)
        self.emit = emit
        self.start_frame = 0
        self.pending = []

    def reset(self, **kwargs):
        self.pending = []
        self.start_frame = 0
        return self.env.reset(**kwargs)

    def step(self, action):
        before = self.unwrapped.ram.tobytes()
        result = self.env.step(action)
        self.pending.append(self.driver.frame(before, self.unwrapped.ram))
        if len(self.pending) == 5:
            self.flush()
        return result

    def flush(self):
        if self.pending:
            self.emit({"event": "audio", "frame": self.start_frame, "writes": self.pending})
            self.start_frame += len(self.pending)
            self.pending = []

    def close(self):
        try:
            self.flush()
        finally:
            super().close()
