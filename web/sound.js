import PAPU from "./vendor/nes-apu.js";

const SAMPLE_RATE = 24000;
const CLOCK_HZ = 1789772.5;
const SAMPLES_PER_FRAME = SAMPLE_RATE / 60;

// Render register events once, in order, so seeking can play the correct waveform immediately.
export class GameSound {
  constructor() {
    this.enabled = localStorage.getItem("mario-sound") !== "off";
    this.sources = new Set();
    this.reset();
  }

  reset() {
    this.stop();
    this.frames = [];
    this.samples = [];
    // SMB uses pulse, triangle, noise and direct DAC. It never requests a DMC sample DMA.
    this.cpu = { cycles: 0, nextEvent: Infinity, setIrqSource() {}, stopDmcDma() {} };
    this.apu = new PAPU({
      cpu: this.cpu,
      opts: {
        sampleRate: SAMPLE_RATE,
        emulateSound: true,
        onAudioSample: (left, right) => this.samples.push((left + right) * 0.32),
      },
    });
  }

  append(packet) {
    if (packet.frame !== this.frames.length) throw Error("声音时间轴不连续");
    for (const writes of packet.writes) {
      this.samples = [];
      const start = Math.round((this.frames.length * CLOCK_HZ) / 60);
      for (let i = 0; i < writes.length; i += 3) {
        this.cpu.cycles = start + writes[i];
        this.apu.writeReg(0x4000 + writes[i + 1], writes[i + 2]);
      }
      this.cpu.cycles = Math.round(((this.frames.length + 1) * CLOCK_HZ) / 60);
      this.apu.catchUp(this.cpu.cycles);
      const samples = new Float32Array(SAMPLES_PER_FRAME);
      // A discrete sample boundary can fall on either side of a video frame.
      samples.set(this.samples.slice(0, SAMPLES_PER_FRAME));
      if (this.samples.length && this.samples.length < samples.length)
        samples.fill(this.samples.at(-1), this.samples.length);
      this.frames.push(samples);
    }
  }

  async unlock() {
    if (!this.enabled) return;
    if (!this.context) this.context = new AudioContext();
    if (this.context.state !== "running") await this.context.resume();
  }

  stop() {
    for (const source of this.sources) source.stop();
    this.sources.clear();
    this.next = null;
  }

  schedule(frame, through, rate) {
    const ctx = this.context;
    if (!this.enabled || ctx?.state !== "running") return;
    const now = ctx.currentTime;
    const estimated = this.next - (this.when - now) * 60 * rate;
    if (this.next === null || rate !== this.rate || Math.abs(estimated - frame) > 4 * rate) {
      this.stop();
      this.next = frame;
      this.when = now + 0.025;
      this.rate = rate;
    }
    const until = Math.min(this.frames.length, through, frame + Math.ceil(10 * rate));
    if (until <= this.next) return;
    const count = until - this.next;
    const buffer = ctx.createBuffer(1, count * SAMPLES_PER_FRAME, SAMPLE_RATE);
    const wave = buffer.getChannelData(0);
    for (let i = 0; i < count; i++) wave.set(this.frames[this.next + i], i * SAMPLES_PER_FRAME);
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.playbackRate.value = rate;
    source.connect(ctx.destination);
    source.onended = () => {
      this.sources.delete(source);
      source.disconnect();
    };
    this.sources.add(source);
    this.when = Math.max(this.when, now);
    source.start(this.when);
    this.when += count / (60 * rate);
    this.next = until;
  }
}
