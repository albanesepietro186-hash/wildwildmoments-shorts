"""Spoken narration for the history Shorts.

Text-to-speech with Piper (`pip install --break-system-packages piper-tts`) and its LibriTTS "high" voice,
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


class Narrator:
    def __init__(self, speaker=DEFAULT_SPEAKER, length_scale=0.92):
        self.speaker, self.length_scale = speaker, length_scale
        self.voice = None
        os.makedirs(os.path.join(CACHE, "clips"), exist_ok=True)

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
        key = hashlib.sha1(f"{VOICE}|{self.speaker}|{ls}|{speakable(sentence)}".encode()).hexdigest()[:20]
        path = os.path.join(CACHE, "clips", key + ".npy")
        if os.path.exists(path):
            return np.load(path)
        from piper import SynthesisConfig
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            self._load().synthesize_wav(speakable(sentence), w,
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
