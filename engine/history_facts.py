"""'History Facts' template (60 s, 720x1280), narrated.

One TRUE story or set of cool facts (any subject) told by a text-to-speech narrator (narrator.py) with big captions:
a hook, 4-8 beats and a twist. Each part is a camera view of one original flat-vector SVG illustration of
the story (episodes/<slug>.svg), with an optional place/date stamp and a big kinetic fact ("20,000 EMUS").
Then the narrator asks the comment question over the opening view, so the Short loops.

Timing follows the narration: the template speeds the narrator up a little (or adds pauses) so the story
ends about 52 s in, and fails loudly if the script is too long. Texts and views come from the episode spec;
words wrapped in *stars* are highlighted in the captions and big texts.
"""
import math
import random
import re

import cairocffi as cairo
import numpy as np

import audio as A
import core as C
from advent_calendar import rich_block
from narrator import Narrator
from reveal_explore import PARTICLES, RevealExplore, build_levels, svg_size
from core import H, W, clamp, ease_in_out, ease_out_back, hex_rgb, lerp, pop, prog

DURATION = 60.0
START, GAP, HOLD = 0.35, 0.32, 1.7
OUT_MIN, OUT_MAX = 50.8, 53.6
FLY = 0.75
PILL_Y, BIG_Y, CAP_Y = 150, 292, 912
STAMP_COLS = ("#1f2937", "#475569")


def words_marked(text):
    """'About *20,000 emus* raided' -> [(word, highlighted?)]"""
    out, on = [], False
    for part in text.split("*"):
        for w in part.split():
            if out and not re.search(r"[A-Za-z0-9]", w):   # stray punctuation sticks to the word before
                out[-1] = (out[-1][0] + w, out[-1][1])
            else:
                out.append((w, on))
        on = not on
    return out


STOP = {"a", "an", "the", "of", "in", "on", "at", "to", "and", "or", "with", "for", "by", "from", "his", "her",
        "their", "its", "was", "were", "is", "but", "so"}


def syllables(word):
    w = re.sub(r"[^a-z0-9]", "", word.lower())
    if not w:
        return 0.5
    if w.isdigit():
        return 2.5 * len(w.replace(",", "")) / 2
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and n > 1:
        n -= 1
    return max(1, n)


def chunks(text, max_words=4, max_chars=22):
    """Caption chunks: short groups of words, breaking after punctuation."""
    ws = words_marked(text)
    out, cur = [], []
    for w, hi in ws:
        trial = " ".join(x for x, _ in cur + [(w, hi)])
        if cur and (len(cur) >= max_words or len(trial) > max_chars):
            out.append(cur)
            cur = []
        cur.append((w, hi))
        if re.search(r"[,;:!?]$|\.\.\.$|\.$", w) and len(cur) >= 2:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    # don't end a chunk on a little word ("raiding farms in"): move it to the next chunk
    for k in range(len(out) - 1):
        while len(out[k]) >= 3 and re.sub(r"[^a-z]", "", out[k][-1][0].lower()) in STOP \
                and not re.search(r"[,;:.!?]$", out[k][-1][0]):
            out[k + 1].insert(0, out[k].pop())
    return out


def cine_bed(mix, t0, t1, bpm=86, root=50):
    """Original dark cinematic loop (i - VI - III - VII): string-like pad, low drum pulse, soft arpeggio."""
    beat = 60.0 / bpm
    bar = 4 * beat
    prog_ = [(0, (0, 3, 7)), (-4, (0, 4, 7)), (3, (0, 4, 7)), (-2, (0, 4, 7))]
    t, k = t0, 0
    while t < t1 - 1e-6:
        off, tones = prog_[k % 4]
        r = root + off
        d = min(bar + 0.3, t1 - t + 0.3)
        tt = A.t_arr(d)
        pad = np.zeros_like(tt)
        for n in [r - 12] + [r + x for x in tones]:
            f = A.note_hz(n)
            pad += A.saw(f * 0.997, tt) + A.saw(f * 1.003, tt)
        pad = A.lp(pad, 900) * np.minimum(1, tt / 0.5) * np.minimum(1, (d - tt) / 0.3 + 0.001) / 8
        mix.add(t, pad, 0.42, bus="music")
        for b in range(4):
            tb = t + b * beat
            if tb >= t1:
                break
            if b in (0, 2):
                mix.add(tb, A.boom(0.55, 52), 0.5, bus="music")
            mix.add(tb + beat / 2, A.hat(), 0.07, pan=0.3, bus="music")
            for j in range(2):
                n = r + 12 + tones[(b * 2 + j) % 3]
                mix.add(tb + j * beat / 2, A.pluck(n, 0.4, bright=0.6), 0.06, pan=-0.3 if j else 0.3, bus="music")
        t += bar
        k += 1


class HistoryFacts(RevealExplore):
    def __init__(self, spec):
        self.spec = spec
        self.S = C.Sprites()
        import os
        self.svg = os.path.join(spec.get("_dir") or os.path.join(C.ROOT, "episodes"), spec["svg"])
        self.WW, self.WH = svg_size(self.svg)
        self.segs = [spec["hook"]] + spec["beats"] + [spec["twist"]]
        assert 4 <= len(spec["beats"]) <= 8, "history_facts needs 4-8 beats"
        for s in self.segs + [spec["outro"]]:
            assert s.get("say"), "every part needs narration ('say')"
        for s in self.segs:
            v = s["view"]
            assert len(v) == 3 and 0.7 <= v[2] <= 4.5, f"bad view {v}: zoom must be 0.7-4.5"
        assert spec.get("sources") and len(spec["sources"]) >= 2, "list at least two sources for the facts"
        self.levels, self.edge = build_levels(self.svg, self.WW, self.WH, max(s["view"][2] for s in self.segs))
        self.particles = spec.get("particles", "none")
        assert self.particles in PARTICLES
        rnd = random.Random(spec.get("seed", 5))
        self.parts = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(0.6, 1.4), rnd.uniform(0, 6.28),
                       rnd.uniform(4, 9)) for _ in range(60)]
        self.confetti = [(rnd.uniform(20, 700), rnd.uniform(-420, -20), rnd.uniform(-90, 90), rnd.uniform(160, 420),
                          rnd.uniform(-9, 9), rnd.choice(["#ffd60a", "#ff4d6d", "#3a86ff", "#22c55e", "#ffffff"]),
                          rnd.uniform(7, 12), rnd.uniform(0, 6.28)) for _ in range(90)]
        vo = spec.get("voice", {})
        engine = vo.get("engine", "kokoro")
        self.nar = Narrator(speaker=vo.get("speaker", 296), engine=engine, voice=vo.get("voice"),
                            length_scale=vo.get("speed", 0.9 if engine == "kokoro" else 0.92),
                            respell=spec.get("pronounce"))
        self._plan()

    # ------------------------------------------------------------------ timing from the narration
    def _plan(self):
        n = len(self.segs)
        ls = self.nar.length_scale
        for _ in range(5):
            clips = [self.nar.segment(s["say"], ls) for s in self.segs]
            speech = sum(len(a) / A.SR for a, _ in clips)
            end = START + speech + GAP * (n - 1) + HOLD
            if end <= OUT_MAX or ls <= 0.8:
                break
            ls = max(0.8, ls * (OUT_MAX - START - HOLD - GAP * (n - 1)) / speech - 0.004)
        assert end <= OUT_MAX + 0.01, f"the narration is too long ({end:.1f} s to the outro, max {OUT_MAX}): cut words"
        extra = max(0.0, OUT_MIN - end)
        gap = GAP + min(0.9, extra / max(1, n - 1))
        hold = HOLD + max(0.0, OUT_MIN - (end + (gap - GAP) * (n - 1)))
        self.ls = ls
        self.starts, self.clips, self.caps = [], [], []
        t = START
        for i, (audio, parts) in enumerate(clips):
            self.starts.append(t)
            self.clips.append(audio)
            for body, p0, p1 in parts:
                cs = chunks(body)
                wts = [sum(syllables(w) for w, _ in c) + 0.6 for c in cs]
                tot = sum(wts)
                a = t + p0
                for c, wt in zip(cs, wts):
                    d = (p1 - p0) * wt / tot
                    self.caps.append((a, a + d, c, i))
                    a += d
            t += len(audio) / A.SR + gap
        self.twist_end = self.starts[-1] + len(self.clips[-1]) / A.SR
        self.outro_t0 = self.twist_end + hold
        oa, oparts = self.nar.segment(self.spec["outro"]["say"], ls)
        self.outro_clip = oa
        self.outro_say_t0 = self.outro_t0 + 0.35
        assert self.outro_say_t0 + len(oa) / A.SR <= DURATION - 0.5, "the outro question is too long"
        for body, p0, p1 in oparts:
            cs = chunks(body)
            wts = [sum(syllables(w) for w, _ in c) + 0.6 for c in cs]
            a = self.outro_say_t0 + p0
            for c, wt in zip(cs, wts):
                d = (p1 - p0) * wt / sum(wts)
                self.caps.append((a, a + d, c, -1))
                a += d
        # the punchline: the twist's last sentence
        tw_parts = clips[-1][1]
        self.punch_t = self.starts[-1] + (tw_parts[-1][1] if tw_parts else 0.0)

    def seg_at(self, t):
        k = 0
        for i, s0 in enumerate(self.starts):
            if t >= s0 - 0.25:
                k = i
        return k

    # ------------------------------------------------------------------ camera
    def seg_view(self, i):
        return self.clamp_view(*self.segs[i]["view"])

    def view(self, t):
        if t >= self.outro_t0 or t < self.starts[1] - 0.25:
            if t >= self.outro_t0:
                return self.seg_view(0)
            return self.drift(self.seg_view(0), prog(t, 0, self.starts[1]) * 0.6)
        i = self.seg_at(t)
        t0 = self.starts[i] - 0.25
        t1 = self.starts[i + 1] - 0.25 if i + 1 < len(self.starts) else self.outro_t0
        prev = self.drift(self.seg_view(i - 1), 1.0 if i > 1 else 0.6)
        cur = self.seg_view(i)
        u = t - t0
        if u < FLY:
            return self.lerp_view(prev, cur, ease_in_out(u / FLY))
        return self.drift(cur, prog(u, FLY, t1 - t0 - FLY))

    # ------------------------------------------------------------------ UI
    def big_sprite(self, text, color="#ffffff"):
        def mk():
            plain = text.replace("*", "")
            for s in (96, 88, 80, 72, 64):
                if C.pil_font("anton", s).getlength(plain) <= 640:
                    return rich_block(text, s, 650, base=color, stroke=9, shadow=6)
            return rich_block(text, 64, 650, base=color, stroke=9, shadow=6)

        return self.S.get(("big", text, color), mk)

    def cap_sprite(self, chunk):
        key = ("cap",) + tuple(chunk)

        def mk():
            segs = []
            for j, (w, hi) in enumerate(chunk):
                segs.append((w.upper() + (" " if j < len(chunk) - 1 else ""), "#ffd60a" if hi else "#ffffff"))
            im = None
            for s in (70, 64, 58, 52):
                im = C.rich_line(segs, s, stroke=9, shadow=5)
                if im.width <= 660:
                    break
            return im

        return self.S.get(key, mk)

    def stamp(self, t):
        cur, t0 = None, 0.0
        for i, s in enumerate(self.segs):
            if t >= self.starts[i] - 0.1 and "stamp" in s:
                cur, t0 = s["stamp"], self.starts[i]
        return cur, t0

    def draw_stamp(self, ctx, t, alpha=1.0):
        st, t0 = self.stamp(t)
        if not st or alpha <= 0.01:
            return
        p = pop(t, t0, 0.35)
        if p <= 0.01:
            return
        em = self.spec.get("stamp_emoji", "📍")
        spr = self.S.rich((("emoji", em), (" " + st, "#ffffff")) if em else ((st, "#ffffff"),), 38)
        ctx.save()
        ctx.translate(360, PILL_Y)
        ctx.scale(p, p)
        C.pill(ctx, 0, 0, spr.get_width() + 56, 64, STAMP_COLS[0], STAMP_COLS[1], 0.92 * alpha, outline="#ffd60a")
        C.draw_sprite(ctx, spr, 0, 2, 1, alpha)
        ctx.restore()

    def draw_caption(self, ctx, t):
        for a, b, c, i in self.caps:
            if a <= t < b + 0.12:
                p = prog(t, a, 0.12)
                C.draw_sprite(ctx, self.cap_sprite(c), 360, CAP_Y, 0.9 + 0.1 * ease_out_back(p), clamp(p * 3))
                return

    def ui_hook(self, ctx, t):
        h = self.spec["hook"]
        a = 1 - prog(t, self.starts[1] - 0.45, 0.3)
        for line, t0, y in ((h["line1"], 0.12, 200), (h["line2"], 0.42, 322)):
            p = prog(t, t0, 0.22)
            if p <= 0:
                continue
            C.draw_sprite(ctx, self.hook_line(line), 360, y, lerp(2.3, 1.0, ease_out_back(p, 1.2)), clamp(p * 3) * a)
        self.flash(ctx, (1 - prog(t, 0.12, 0.16)) * (t >= 0.12) * 0.45 + (1 - prog(t, 0.42, 0.14)) * (t >= 0.42) * 0.3)

    def ui_story(self, ctx, t):
        i = self.seg_at(t)
        s = self.segs[i]
        t0 = self.starts[i]
        t1 = self.starts[i + 1] - 0.25 if i + 1 < len(self.starts) else self.outro_t0
        fade = 1 - prog(t, t1 - 0.2, 0.2)
        last = i == len(self.segs) - 1
        if not last:
            self.draw_stamp(ctx, t, fade)
        if last:
            tw = self.spec["twist"]
            if tw.get("label"):
                self.round_pill(ctx, t, tw["label"], 3, t0 + 0.05, fade)
            if t >= self.punch_t:
                self.show(ctx, self.big_sprite(tw["reveal"], "#ffffff"), 360, BIG_Y, t, self.punch_t, fade, shake=3)
                self.flash(ctx, 0.55 * (1 - prog(t, self.punch_t, 0.3)))
                dt = t - self.punch_t
                if dt <= 3.0:
                    for x0, y0, vx, vy, vr, col, sz, ph in self.confetti:
                        x = x0 + vx * dt + 18 * math.sin(dt * 3 + ph)
                        y = y0 + vy * dt + 0.5 * 260 * dt * dt
                        if y > H + 20 or y < -30:
                            continue
                        ctx.save()
                        ctx.translate(x, y)
                        ctx.rotate(ph + vr * dt)
                        ctx.scale(1, 0.35 + 0.65 * abs(math.sin(ph + dt * 9)))
                        ctx.rectangle(-sz / 2, -sz * 0.7, sz, sz * 1.4)
                        ctx.set_source_rgb(*hex_rgb(col))
                        ctx.fill()
                        ctx.restore()
        elif s.get("big"):
            self.show(ctx, self.big_sprite(s["big"]), 360, BIG_Y, t, t0 + s.get("big_at", 0.35), fade)
        self.draw_caption(ctx, t)

    def draw(self, ctx, t):
        v = self.view(t)
        sx, sy = self.shake(t)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.draw_picture(ctx, v)
        self.draw_glows(ctx, t, v)
        self.draw_particles(ctx, t)
        ctx.restore()
        # a soft dark band behind the captions and the top texts, so they read on any picture
        for y0, y1, a in ((0, 420, 0.32), (820, 1010, 0.3)):
            g = cairo.LinearGradient(0, y0, 0, y1)
            g.add_color_stop_rgba(0, 0, 0, 0, a if y0 == 0 else 0)
            g.add_color_stop_rgba(0.5, 0, 0, 0, a)
            g.add_color_stop_rgba(1, 0, 0, 0, 0 if y0 == 0 else a * 0.6)
            ctx.rectangle(0, y0, W, y1 - y0)
            ctx.set_source(g)
            ctx.fill()
        if t < self.starts[1] - 0.25:
            self.ui_hook(ctx, t)
            self.draw_caption(ctx, t)
        elif t < self.outro_t0:
            self.ui_story(ctx, t)
        else:
            self.ui_outro_h(ctx, t)

    def ui_outro_h(self, ctx, t):
        import reveal_explore as R
        saved = R.OUTRO_T0
        R.OUTRO_T0 = self.outro_t0   # the shared outro layout keys off this time
        try:
            RevealExplore.ui_outro(self, ctx, t)
        finally:
            R.OUTRO_T0 = saved

    def shake(self, t):
        amp = 0.0
        for t0, a, d in ((self.punch_t, 10, 0.5),):
            if t0 <= t < t0 + d:
                amp += a * (1 - prog(t, t0, d))
        return C.shake_offset(t, amp, seed=5)

    def still_times(self):
        ts = [1.0, self.starts[0] + 1.6]
        for i in range(1, len(self.starts)):
            nxt = self.starts[i + 1] if i + 1 < len(self.starts) else self.outro_t0
            ts.append(round((self.starts[i] + nxt) / 2, 2))
        ts += [round(self.punch_t + 0.6, 2), round(self.outro_t0 + 2.5, 2), 59.97]
        return ts

    def scenes(self):
        cuts = [0.0] + [round(s, 3) for s in self.starts[1:]] + [round(self.outro_t0, 3), DURATION]
        cuts = sorted(set(round(c * 30) / 30 for c in cuts))
        return [(f"part{i:02d}", a, b) for i, (a, b) in enumerate(zip(cuts, cuts[1:])) if b > a]

    # ------------------------------------------------------------------ sound
    def build_audio(self, path):
        m = A.Mix(DURATION)
        mus = self.spec.get("music", {})
        cine_bed(m, 0.0, DURATION, bpm=mus.get("bpm", 86), root=mus.get("root", 50))
        for i, clip in enumerate(self.clips):
            m.add(self.starts[i], clip.astype(np.float64), 1.0)
        m.add(self.outro_say_t0, self.outro_clip.astype(np.float64), 1.0)
        m.add(0.0, A.whoosh(0.5), 0.35)
        m.add(0.12, A.boom(1.2, 62), 0.6)
        for i in range(1, len(self.segs)):
            m.add(self.starts[i] - 0.3, A.whoosh(0.6), 0.22, pan=-0.3 if i % 2 else 0.3)
            if self.segs[i].get("big"):
                m.add(self.starts[i] + self.segs[i].get("big_at", 0.35), A.boom(0.6, 80), 0.3)
            if "stamp" in self.segs[i]:
                m.add(self.starts[i], A.tick(0.9), 0.25)
        m.add(self.punch_t, A.boom(1.6, 48), 0.7)
        m.add(self.punch_t, A.bell([72, 76, 79, 84], 1.6), 0.35)
        m.add(self.outro_t0, A.whoosh(0.4), 0.3)
        for k in range(len(self.spec["outro"]["picks"])):
            m.add(self.outro_t0 + 0.9 + 0.22 * k, A.pop_sfx(1.0 + 0.15 * k), 0.25)
        m.add(DURATION - 1.05, A.whoosh(0.6), 0.3)
        # duck the music under the narrator
        spans = [(s, s + len(c) / A.SR) for s, c in zip(self.starts, self.clips)]
        spans.append((self.outro_say_t0, self.outro_say_t0 + len(self.outro_clip) / A.SR))

        def music_gain(tt):
            g = np.full_like(tt, 0.85)
            for a, b in spans:
                inside = np.clip(np.minimum((tt - a + 0.15) / 0.15, (b + 0.3 - tt) / 0.3), 0, 1)
                g = np.minimum(g, 0.85 - 0.6 * inside)
            return g * np.clip((DURATION - tt) / 0.6, 0, 1)

        m.render(path, music_gain)
