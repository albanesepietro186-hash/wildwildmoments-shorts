"""Spoken narration for the narrated Shorts.

Default voice (since Dec 12 2026, the user asked for a vibrant narrator instead of a bland one): Kokoro-82M
(`pip install --break-system-packages kokoro-onnx`), an open-weight text-to-speech model with Apache-2.0
weights, trained only on permissively licensed / non-copyrighted audio, so its voices are generic synthetic
narrators, not copies of any real person. Its model (~325 MB) and voice pack (~28 MB) are fetched once from the
kokoro-onnx GitHub release into ~/.cache/wwm-voices. "af_bella" is the default (the user picked it from a sample
of three on Dec 12 2026): a bright, bubbly female voice. Every clip gets a light "broadcast" polish (presence lift + gentle compression) so it stays bright and
upfront over the music.

The older voice, still available with engine "piper": Piper (`pip install --break-system-packages piper-tts`) and its LibriTTS "high" voice,
a model trained on the LibriTTS audiobook corpus (CC BY 4.0, https://www.openslr.org/60/), so it is a
generic synthetic narrator, not a copy of any real person's voice. The voice files (~137 MB) are fetched
once from the Piper GitHub release into ~/.cache/wwm-voices. Speaker 296 is a deep, clean male narrator.
Synthesized clips are cached by text, speaker and speed, so stills and the full render share them.
"""
import hashlib
import io
import os
import re
import subprocess
import tarfile
import wave

import numpy as np
from scipy.signal import resample_poly

import audio as A

VOICE = "en-us-libritts-high"
VOICE_URL = "https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-en-us-libritts-high.tar.gz"
CACHE = os.path.expanduser("~/.cache/wwm-voices")
DEFAULT_SPEAKER = 296
KOKORO_DIR = "kokoro-v1.0"
KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}
DEFAULT_KOKORO_VOICE = "af_bella"
ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
        "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def two_digits(n):
    if n < 20:
        return ONES[n]
    return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")


def year_words(y):
    """1932 -> nineteen thirty-two, 1905 -> nineteen oh five, 1900 -> nineteen hundred, 2008 -> two thousand eight."""
    if 2000 <= y <= 2009:
        return "two thousand" + (" " + ONES[y % 10] if y % 10 else "")
    hi, lo = divmod(y, 100)
    if lo == 0:
        return two_digits(hi) + " hundred"
    return two_digits(hi) + " " + (("oh " + ONES[lo]) if lo < 10 else two_digits(lo))


def speakable(text):
    """What the narrator reads: no *highlight* marks, years read the way people say them."""
    t = text.replace("*", "")
    t = re.sub(r"(?<![\d,])\b(1[1-9]\d\d|20[0-2]\d)\b(?!,\d|\d)", lambda m: year_words(int(m.group(1))), t)
    t = t.replace("&", "and").replace("%", " percent").replace("~", "about ")
    return t


def pieces(text):
    """Split narration into sentences; '...' is a dramatic pause. -> [(caption text, pause after)]"""
    out = []
    for m in re.finditer(r"(.+?)(\.\.\.|[.!?]+|$)\s*", text.strip()):
        body, end = m.group(1).strip(), m.group(2)
        if not body:
            continue
        pause = 0.42 if end == "..." else 0.22 if end else 0.0
        out.append((body + (end if end != "..." else "..."), pause))
    return out


def ensure_voice():
    model = os.path.join(CACHE, VOICE, VOICE + ".onnx")
    if not os.path.exists(model):
        os.makedirs(os.path.join(CACHE, VOICE), exist_ok=True)
        tgz = os.path.join(CACHE, VOICE + ".tar.gz")
        subprocess.run(["curl", "-sSL", "--retry", "3", "-o", tgz, VOICE_URL], check=True)
        with tarfile.open(tgz) as tf:
            tf.extractall(os.path.join(CACHE, VOICE))
        os.remove(tgz)
    return model


def ensure_kokoro():
    d = os.path.join(CACHE, KOKORO_DIR)
    os.makedirs(d, exist_ok=True)
    out = []
    for name, url in KOKORO_FILES.items():
        path = os.path.join(d, name)
        if not os.path.exists(path):
            tmp = path + ".part"
            subprocess.run(["curl", "-sSL", "--retry", "3", "-o", tmp, url], check=True)
            os.replace(tmp, path)
        out.append(path)
    return out


def polish(x):
    """Brighter, more upfront voice: high-pass, presence lift, gentle 3:1 compression, peak 0.9."""
    x = A.hp(x, 85).astype(np.float32)
    x = x + 0.32 * A.bp(x, 2400, 6800).astype(np.float32)
    x = x / (np.max(np.abs(x)) + 1e-9)
    win = int(0.025 * A.SR)
    env = np.sqrt(np.convolve(x * x, np.ones(win) / win, mode="same") + 1e-9)
    thr = 0.14
    gain = np.where(env > thr, (thr * (env / thr) ** (1 / 3)) / env, 1.0)
    gain = np.convolve(gain, np.ones(win) / win, mode="same")
    x = x * gain
    return (x / (np.max(np.abs(x)) + 1e-9) * 0.9).astype(np.float32)


class Narrator:
    """engine "kokoro" (default; voice = a Kokoro voice name) or "piper" (voice = a LibriTTS speaker number).
    length_scale works the same for both: lower is faster (Kokoro speed = 1 / length_scale)."""

    def __init__(self, speaker=DEFAULT_SPEAKER, length_scale=0.92, engine="kokoro", voice=None, respell=None):
        self.engine = engine
        self.speaker, self.length_scale = speaker, length_scale
        self.kvoice = voice or DEFAULT_KOKORO_VOICE
        self.respell = dict(respell or {})   # {"Phaethon": "Fayethon"}: what the voice reads instead (captions keep the word)
        self.voice = None
        self.kokoro = None
        os.makedirs(os.path.join(CACHE, "clips"), exist_ok=True)

    def spoken(self, sentence):
        """The text the voice actually reads: speakable() plus the episode's respellings for names it gets wrong."""
        t = speakable(sentence)
        for word, say in self.respell.items():
            t = re.sub(r"\b%s\b" % re.escape(word), say, t)
        return t

    def _kokoro(self):
        if self.kokoro is None:
            import warnings
            warnings.filterwarnings("ignore")
            from kokoro_onnx import Kokoro
            self.kokoro = Kokoro(*ensure_kokoro())
        return self.kokoro

    def _load(self):
        if self.voice is None:
            import warnings
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            from piper import PiperVoice
            self.voice = PiperVoice.load(ensure_voice())
        return self.voice

    def clip(self, sentence, length_scale=None):
        """One sentence -> mono float array at audio.SR (44.1 kHz), cached on disk."""
        ls = round(length_scale or self.length_scale, 3)
        spoken = self.spoken(sentence)
        if self.engine == "kokoro":
            key = hashlib.sha1(f"kokoro-v1.0|{self.kvoice}|{ls}|polish1|{spoken}".encode()).hexdigest()[:20]
        else:
            key = hashlib.sha1(f"{VOICE}|{self.speaker}|{ls}|{spoken}".encode()).hexdigest()[:20]
        path = os.path.join(CACHE, "clips", key + ".npy")
        if os.path.exists(path):
            return np.load(path)
        if self.engine == "kokoro":
            y, sr = self._kokoro().create(spoken, voice=self.kvoice, speed=min(1.6, 1.0 / ls), lang="en-us")
            x = resample_poly(np.asarray(y, np.float32), A.SR, sr).astype(np.float32)
            env = np.abs(x) > 0.02
            if env.any():
                i0, i1 = np.argmax(env), len(x) - np.argmax(env[::-1])
                x = x[max(0, i0 - 400):min(len(x), i1 + 1200)]
            x = polish(x)
            np.save(path, x)
            return x
        from piper import SynthesisConfig
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            self._load().synthesize_wav(spoken, w,
                                        syn_config=SynthesisConfig(speaker_id=self.speaker, length_scale=ls))
        buf.seek(0)
        with wave.open(buf) as r:
            sr = r.getframerate()
            x = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(np.float32) / 32768.0
        x = resample_poly(x, A.SR, sr).astype(np.float32)
        # trim silence at both ends, then a gentle high-pass and peak level
        env = np.abs(x) > 0.02
        if env.any():
            i0, i1 = np.argmax(env), len(x) - np.argmax(env[::-1])
            x = x[max(0, i0 - 400):min(len(x), i1 + 1200)]
        x = A.hp(x, 70).astype(np.float32)
        x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
        np.save(path, x)
        return x

    def segment(self, text, length_scale=None):
        """A narration segment -> (audio, [(caption text, t0, t1)]) with sentence timings in seconds."""
        parts, t, outs = [], 0.0, []
        for body, pause in pieces(text):
            x = self.clip(body, length_scale)
            d = len(x) / A.SR
            parts.append((body, t, t + d))
            outs.append(x)
            t += d
            if pause:
                outs.append(np.zeros(int(pause * A.SR), np.float32))
                t += pause
        audio = np.concatenate(outs) if outs else np.zeros(1, np.float32)
        return audio, parts
