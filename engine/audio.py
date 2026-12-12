"""Original synthesized music and sound effects (numpy only, no samples)."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 44100
_rng = np.random.default_rng(7)


def t_arr(dur):
    return np.arange(int(dur * SR)) / SR


def lp(x, hz, order=2):
    return sosfilt(butter(order, hz, "low", fs=SR, output="sos"), x)


def hp(x, hz, order=2):
    return sosfilt(butter(order, hz, "high", fs=SR, output="sos"), x)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "band", fs=SR, output="sos"), x)


def noise(dur):
    return _rng.uniform(-1, 1, int(dur * SR))


def note_hz(n):
    """MIDI note -> Hz."""
    return 440.0 * 2 ** ((n - 69) / 12)


# ----------------------------------------------------------------------------- drums

def kick(dur=0.42):
    t = t_arr(dur)
    f = 44 + 120 * np.exp(-t * 32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 7.5) + 0.25 * noise(dur) * np.exp(-t * 180)


def snare(dur=0.28):
    t = t_arr(dur)
    body = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 22)
    nz = bp(noise(dur), 1500, 9000) * np.exp(-t * 16)
    return 0.6 * body + 0.9 * nz


def clap(dur=0.3):
    t = t_arr(dur)
    env = np.zeros_like(t)
    for d in (0.0, 0.011, 0.022):
        env += (t >= d) * np.exp(-np.clip(t - d, 0, None) * 120)
    env += (t >= 0.03) * np.exp(-np.clip(t - 0.03, 0, None) * 14) * 0.6
    return bp(noise(dur), 900, 6000) * env


def hat(dur=0.07, open_=False):
    t = t_arr(dur if not open_ else 0.25)
    return hp(_rng.uniform(-1, 1, len(t)), 7000) * np.exp(-t * (55 if not open_ else 12))


# ----------------------------------------------------------------------------- tones

def saw(f, t):
    return 2 * ((f * t) % 1.0) - 1


def bass_note(midi, dur):
    t = t_arr(dur)
    f = note_hz(midi)
    x = 0.6 * saw(f, t) + 0.4 * np.sin(2 * np.pi * f * t)
    x = lp(x, 900)
    env = np.minimum(1, t / 0.005) * np.exp(-t * 4.5)
    return x * env


def pluck(midi, dur=0.5, bright=1.0):
    t = t_arr(dur)
    f = note_hz(midi)
    x = (np.sin(2 * np.pi * f * t) + 0.45 * bright * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6)
         + 0.2 * bright * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 10))
    return x * np.minimum(1, t / 0.003) * np.exp(-t * 7)


def bell(midis, dur=1.4):
    t = t_arr(dur)
    out = np.zeros_like(t)
    for i, m in enumerate(midis):
        f = note_hz(m)
        d = i * 0.06
        tt = np.clip(t - d, 0, None)
        on = t >= d
        out += on * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.76 * f * tt) * np.exp(-tt * 6)) \
            * np.exp(-tt * 3.2)
    return out / max(1, len(midis)) * 1.6


def buzzer(dur=0.55):
    t = t_arr(dur)
    x = np.sign(np.sin(2 * np.pi * 98 * t)) + np.sign(np.sin(2 * np.pi * 103.5 * t))
    x = lp(x, 2200) * 0.5
    return x * np.minimum(1, t / 0.01) * np.where(t > dur - 0.08, (dur - t) / 0.08, 1)


def boom(dur=1.2, f0=70):
    t = t_arr(dur)
    f = f0 * (0.5 + 0.5 * np.exp(-t * 4))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 2.6) + 0.5 * lp(noise(dur), 400) * np.exp(-t * 5)


def tick(pitch=1.0):
    t = t_arr(0.12)
    return (np.sin(2 * np.pi * 1250 * pitch * t) * np.exp(-t * 70)
            + 0.6 * np.sin(2 * np.pi * 620 * pitch * t) * np.exp(-t * 40))


def pop_sfx(pitch=1.0):
    t = t_arr(0.12)
    f = 380 * pitch * (1 + 1.6 * (t / 0.12))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 32)


def whoosh(dur=0.5, up=True):
    t = t_arr(dur)
    n = noise(dur)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    lo = bp(n, 300, 1400)
    hi = bp(n, 1400, 6000)
    mix = np.clip(t / dur, 0, 1)
    if not up:
        mix = 1 - mix
    return (lo * (1 - mix) + hi * mix) * env * 1.4


def riser(dur=1.0):
    t = t_arr(dur)
    f = 220 * 2 ** (2.2 * t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (0.35 * np.sin(ph) + 0.6 * bp(noise(dur), 2000, 8000)) * (t / dur) ** 2


def creak(dur=0.45):
    t = t_arr(dur)
    f = 240 + 90 * np.sin(2 * np.pi * 3 * t) + 60 * t / dur
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sign(np.sin(ph)) * (0.5 + 0.5 * np.sin(2 * np.pi * 37 * t))
    return lp(x, 1800) * np.sin(np.pi * t / dur) * 0.5


def drumroll(dur=1.0):
    out = np.zeros(int(dur * SR))
    s = snare(0.12)
    t = 0.0
    while t < dur - 0.05:
        i = int(t * SR)
        g = 0.35 + 0.65 * t / dur
        seg = s[: len(out) - i] * g
        out[i:i + len(seg)] += seg
        t += 0.085 - 0.05 * t / dur
    return out


def crackle(dur=1.6):
    out = np.zeros(int(dur * SR))
    t = 0.0
    while t < dur:
        i = int(t * SR)
        L = int(SR * _rng.uniform(0.01, 0.04))
        seg = bp(_rng.uniform(-1, 1, L), 1500, 7000) * np.exp(-np.arange(L) / SR * 90) * _rng.uniform(0.3, 1.0)
        seg = seg[: len(out) - i]
        out[i:i + len(seg)] += seg
        t += _rng.uniform(0.02, 0.12) * (1.2 - 0.8 * t / dur)
    return out


def rumble(dur=2.0):
    t = t_arr(dur)
    return lp(noise(dur), 120, 4) * 6 * np.minimum(1, t / 0.4) * np.minimum(1, (dur - t) / 0.2 + 0.001)


def crash(dur=2.0):
    t = t_arr(dur)
    return 0.9 * hp(noise(dur), 2500) * np.exp(-t * 2.2) + boom(dur, 60)


def fall_whistle(dur=1.6):
    t = t_arr(dur)
    f = 1700 * (1 - 0.78 * t / dur) + 25 * np.sin(2 * np.pi * 6 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.minimum(1, t / 0.05) * np.minimum(1, (dur - t) / 0.1 + 0.001) * 0.6


def wind(dur=1.6):
    t = t_arr(dur)
    return bp(noise(dur), 200, 1200) * np.sin(np.pi * t / dur) * 1.2


def sad_trombone(dur=2.0):
    """Generic descending 'wah wah wah waaah' gag, synthesized."""
    out = np.zeros(int(dur * SR))
    notes = [(55, 0.0, 0.38), (54, 0.42, 0.38), (53, 0.84, 0.38), (52, 1.26, 0.74)]
    for midi, st, ln in notes:
        t = t_arr(ln)
        vib = 1 + 0.012 * np.sin(2 * np.pi * 5.5 * t) * (t / ln)
        ph = 2 * np.pi * np.cumsum(note_hz(midi) * vib) / SR
        x = 2 * ((ph / (2 * np.pi)) % 1.0) - 1
        wah = 600 + 1400 * np.sin(np.pi * np.clip(t / ln, 0, 1))
        y = np.zeros_like(x)
        # crude time-varying low-pass: blend two fixed filters by the wah curve
        lo, hi = lp(x, 700), lp(x, 2200)
        m = (wah - 600) / 1400
        y = lo * (1 - m) + hi * m
        env = np.minimum(1, t / 0.03) * np.minimum(1, (ln - t) / 0.06 + 0.001)
        i = int(st * SR)
        seg = (y * env)[: len(out) - i]
        out[i:i + len(seg)] += seg
    return out * 0.7


def drone(dur, midi=33):
    t = t_arr(dur)
    f = note_hz(midi)
    x = saw(f, t) + saw(f * 1.006, t)
    return lp(x, 300) * 0.4 * np.minimum(1, t / 0.5) * np.minimum(1, (dur - t) / 0.3 + 0.001)


# ----------------------------------------------------------------------------- mixer

class Mix:
    def __init__(self, dur):
        self.n = int(dur * SR)
        self.music = np.zeros((self.n, 2))
        self.sfx = np.zeros((self.n, 2))

    def add(self, t, sig, gain=1.0, pan=0.0, bus="sfx"):
        i = int(t * SR)
        if i >= self.n or len(sig) == 0:
            return
        sig = sig[: self.n - i] * gain
        l = np.cos((pan + 1) * np.pi / 4)
        r = np.sin((pan + 1) * np.pi / 4)
        buf = self.music if bus == "music" else self.sfx
        buf[i:i + len(sig), 0] += sig * l * 1.414
        buf[i:i + len(sig), 1] += sig * r * 1.414

    def render(self, path, music_gain_fn=None):
        m = self.music
        if music_gain_fn is not None:
            g = music_gain_fn(np.arange(self.n) / SR)[:, None]
            m = m * g
        out = m + self.sfx
        out = np.tanh(out * 0.9)
        peak = np.max(np.abs(out)) or 1.0
        out = out / peak * 0.89
        wavfile.write(path, SR, (out * 32767).astype(np.int16))


def music_bed(mix, t0, t1, bpm=120, intensity_fn=None, key_root=57):
    """Four-bar minor loop (i - VI - III - VII) with drums, bass and plucks."""
    beat = 60.0 / bpm
    bar = 4 * beat
    prog = [0, -4, 3, -2]  # semitone offsets from root: Am F C G in A minor
    chord_tones = {0: [0, 3, 7], -4: [0, 4, 7], 3: [0, 4, 7], -2: [0, 4, 7]}
    k, sn, cl, ht = kick(), snare(), clap(), hat()
    t = t0
    step = 0
    while t < t1 - 1e-6:
        lvl = intensity_fn(t) if intensity_fn else 1.0
        bar_i = int((t - t0) // bar) % 4
        s16 = step % 16
        root = key_root + prog[bar_i]
        if lvl > 0:
            if s16 in (0, 6, 8) or (lvl > 0.8 and s16 == 14):
                mix.add(t, k, 0.95 * lvl, bus="music")
            if s16 in (4, 12):
                mix.add(t, cl, 0.55 * lvl, bus="music")
                mix.add(t, sn, 0.30 * lvl, bus="music")
            if s16 % 2 == 0:
                mix.add(t, ht, (0.16 if s16 % 4 else 0.24) * lvl, pan=0.3, bus="music")
            if s16 in (0, 3, 6, 8, 10, 11, 14):
                b = root - 24 + (12 if s16 in (10, 14) else 0)
                mix.add(t, bass_note(b, beat * 0.9), 0.42 * lvl, bus="music")
            if lvl > 0.5:
                tones = chord_tones[prog[bar_i]]
                n = root + tones[(step // 1) % 3] + (12 if (step // 3) % 2 else 0)
                mix.add(t, pluck(n, 0.35, bright=0.8), 0.12 * lvl, pan=-0.35 if s16 % 2 else 0.35,
                        bus="music")
        t += beat / 4
        step += 1
