"""'Advent Calendar' template (60 s, 720x1280).

Hook -> doors 1-23 open in order, each surprise wilder than the last while a chaos meter fills
-> door 24 holds another advent calendar (an infinite zoom: the plot twist is that it starts
over) -> comment CTA over the fresh calendar, which is also the first frame, so the Short loops.
All texts and emoji come from the episode spec; where the numbers sit comes from its seed.
"""
import math
import random

import cairocffi as cairo
import numpy as np

import audio as A
import core as C
from core import (FPS, H, W, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic,
                  hex_rgb, lerp, pop, prog)

DURATION = 60.0
HOOK_END = 3.0
# the calendar board and its 4 x 6 grid of doors
BX, BY, BW, BH = 100, 446, 520, 562
COLS, ROWS, PAD_X, PAD_Y, GAP = 4, 6, 18, 18, 12
DW = (BW - 2 * PAD_X - (COLS - 1) * GAP) / COLS
DH = (BH - 2 * PAD_Y - (ROWS - 1) * GAP) / ROWS
BCX, BCY = BX + BW / 2, BY + BH / 2
FRAME = 14
PILL_Y, HEAD_Y, METER_Y = 138, 250, 352
METER_X0, METER_W, METER_H = 228, 316, 26
# days 1-23 speed up as they go; then door 24, the zoom into it, the twist and the outro
DUR = [2.5] * 5 + [2.0] * 5 + [1.7] * 5 + [1.2] * 8
T_DAY = [HOOK_END + sum(DUR[:k]) for k in range(23)]
BUILD_T0 = HOOK_END + sum(DUR)
OPEN24_T = BUILD_T0 + 2.6
ZOOM_T0, ZOOM_T1 = OPEN24_T + 1.1, OPEN24_T + 2.8
TWIST_T0 = ZOOM_T1 + 0.1
OUTRO_T0 = 52.2
SMALL_EMOJI, BIG_EMOJI = 50, 220

KIND_TXT = {"nice": "#c6f6d5", "odd": "#ffe066", "chaos": "#ff7a7a"}
KIND_GLOW = {"nice": ("#fff6d6", "#ffbf3c", "#5c3500"), "odd": ("#e6fffa", "#2ec4b6", "#053b37"),
             "chaos": ("#ffd6d6", "#ff3b3b", "#3d0009")}
KIND_RAY = {"nice": "#ffd166", "odd": "#5eead4", "chaos": "#ff4d4d"}
KIND_PILL = {"nice": ("#15803d", "#4ade80"), "odd": ("#ea580c", "#f59e0b"),
             "chaos": ("#be123c", "#ff4d79")}
GOLD_PILL = ("#a87500", "#f5c400")
DOOR_COLORS = ["#d62839", "#efe3c8", "#2a6fbd", "#e3a21a", "#9b2f7a", "#2f9e66"]
LIGHT_COLS = ["#ff4d4d", "#ffd166", "#4ade80", "#60a5fa"]
LIGHT_P = [(-30, 50), (220, 118), (500, 118), (750, 50)]


# ----------------------------------------------------------------------------- helpers

def marked_words(text, base, hi):
    """'GETS *WILDER* EVERY DAY' -> [(word, colour), ...] with the starred words highlighted."""
    out, on = [], False
    for part in text.split("*"):
        for w in part.split():
            out.append((w, hi if on else base))
        on = not on
    return out


def rich_block(text, size, max_w, base="#ffffff", hi="#ffd60a", stroke=8, shadow=5, font="anton"):
    """Word-wrapped text with *highlighted* words, centred; two lines are balanced."""
    words = marked_words(text, base, hi)
    f = C.pil_font(font, size)

    def width(ws):
        return f.getlength(" ".join(w for w, _ in ws))

    lines, cur = [], []
    for w in words:
        if cur and width(cur + [w]) > max_w:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    if len(lines) == 2 and len(words) > 2:
        best = None
        for k in range(1, len(words)):
            a, b = words[:k], words[k:]
            wm = max(width(a), width(b))
            if wm <= max_w and (best is None or wm < best[0]):
                best = (wm, [a, b])
        if best:
            lines = best[1]
    ims = []
    for ln in lines:
        segs = []
        for i, (w, col) in enumerate(ln):
            txt = w + (" " if i < len(ln) - 1 else "")
            if segs and segs[-1][1] == col:
                segs[-1] = (segs[-1][0] + txt, col)
            else:
                segs.append((txt, col))
        ims.append(C.rich_line(segs, size, font, base, stroke, "#000000", shadow))
    return C.stack(ims, gap=int(size * 0.04))


def bezier(p, u):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p
    a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
    return a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3


def sparkle(ctx, x, y, r, alpha, rgb=(1, 1, 0.88)):
    k = r * 0.16
    ctx.move_to(x, y - r)
    ctx.curve_to(x + k, y - k, x + k, y - k, x + r, y)
    ctx.curve_to(x + k, y + k, x + k, y + k, x, y + r)
    ctx.curve_to(x - k, y + k, x - k, y + k, x - r, y)
    ctx.curve_to(x - k, y - k, x - k, y - k, x, y - r)
    ctx.close_path()
    ctx.set_source_rgba(*rgb, alpha)
    ctx.fill()


def rays(ctx, x, y, r, rot, col, alpha, n=14):
    if r < 2 or alpha <= 0.01:
        return
    for i in range(n):
        a0 = rot + i * 2 * math.pi / n
        ctx.move_to(x, y)
        ctx.arc(x, y, r, a0, a0 + math.pi / n)
        ctx.close_path()
    rg = cairo.RadialGradient(x, y, 0, x, y, r)
    rg.add_color_stop_rgba(0, *hex_rgb(col), 0.6 * alpha)
    rg.add_color_stop_rgba(1, *hex_rgb(col), 0)
    ctx.set_source(rg)
    ctx.fill()


# ----------------------------------------------------------------------------- sound

_rng = np.random.default_rng(24)


def sleigh(dur=0.2):
    """A shake of small bells: inharmonic high partials plus a hiss, all synthesized."""
    t = A.t_arr(dur)
    out = np.zeros_like(t)
    for _ in range(7):
        f = _rng.uniform(2300, 7600)
        d = _rng.uniform(0, 0.03)
        tt = np.clip(t - d, 0, None)
        out += (t >= d) * np.sin(2 * np.pi * f * tt + _rng.uniform(0, 6.28)) * np.exp(-tt * _rng.uniform(22, 40))
    out += 0.5 * A.hp(A.noise(dur), 6500) * np.exp(-t * 35)
    return out * 0.22


def glock(midi, dur=0.5):
    t = A.t_arr(dur)
    f = A.note_hz(midi)
    x = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 10)
         + 0.15 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t * 16))
    return x * np.minimum(1, t / 0.002) * np.exp(-t * 5.5)


def boing(dur=0.5):
    t = A.t_arr(dur)
    f = 170 * (1 + 0.6 * np.exp(-t * 7) * np.sin(2 * np.pi * 11 * t)) * (1 + 0.6 * t)
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    return np.sin(ph) * np.exp(-t * 5) * np.minimum(1, t / 0.005)


def scratch(dur=0.4):
    """Record-scratch style gag: a tone and noise swept up and back down."""
    t = A.t_arr(dur)
    sw = np.abs(np.sin(np.pi * 2 * t / dur))
    f = 260 + 950 * sw
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    x = 0.45 * np.sign(np.sin(ph)) + 0.7 * A.bp(A.noise(dur), 700, 4200)
    env = np.minimum(1, t / 0.01) * np.minimum(1, (dur - t) / 0.05 + 0.001)
    return A.lp(x, 3600) * env * 0.8


def festive_bed(mix, t0, t1, bpm=120, intensity_fn=None, root=60):
    """Original major-key loop (I - V - vi - IV) with bells, glockenspiel arpeggios and drums."""
    beat = 60.0 / bpm
    chords = [(0, (0, 4, 7)), (7, (0, 4, 7)), (9, (0, 3, 7)), (5, (0, 4, 7))]
    arp = [0, 1, 2, 1, 2, 3, 2, 1]
    k, cl = A.kick(), A.clap()
    jingles = [sleigh(0.16) for _ in range(4)]
    t, step = t0, 0
    while t < t1 - 1e-6:
        lvl = intensity_fn(t) if intensity_fn else 1.0
        s16 = step % 16
        off, tones = chords[(step // 16) % 4]
        r = root + off
        if lvl > 0:
            if s16 in (0, 8, 11):
                mix.add(t, k, 0.8 * lvl, bus="music")
            if s16 in (4, 12):
                mix.add(t, cl, 0.42 * lvl, bus="music")
            if s16 % 2 == 0:
                mix.add(t, jingles[(step // 2) % 4], (0.55 if s16 % 4 == 2 else 0.3) * lvl, pan=0.25,
                        bus="music")
            if s16 in (0, 3, 6, 8, 11, 14):
                mix.add(t, A.bass_note(r - 24, beat * 0.8), 0.38 * lvl, bus="music")
            if s16 % 2 == 0:
                i = arp[(s16 // 2) % 8]
                n = r + 12 + (tones[i] if i < 3 else 12)
                mix.add(t, glock(n, 0.5), 0.13 * lvl, pan=-0.3 if s16 % 4 else 0.3, bus="music")
        t += beat / 4
        step += 1


# ----------------------------------------------------------------------------- template

class AdventCalendar:
    def __init__(self, spec):
        self.spec = spec
        self.S = C.Sprites()
        self.days = spec["days"]
        assert len(self.days) == 23, "advent_calendar needs 23 days (door 24 is the finale)"
        assert all(d["kind"] in KIND_TXT for d in self.days), "kind must be nice, odd or chaos"
        for n in spec["outro"]["picks"]:
            assert 1 <= n <= 23
        rnd = random.Random(spec.get("seed", 24))
        c24 = rnd.choice([(2, 1), (2, 2), (3, 1), (3, 2)])
        nums = list(range(1, 24))
        rnd.shuffle(nums)
        k0 = rnd.randrange(len(DOOR_COLORS))
        self.cells, self.colors = {}, {}
        for r in range(ROWS):
            for c in range(COLS):
                n = 24 if (r, c) == c24 else nums.pop()
                self.cells[n] = (BX + PAD_X + c * (DW + GAP), BY + PAD_Y + r * (DH + GAP))
                self.colors[n] = DOOR_COLORS[(2 * r + 3 * c + k0) % len(DOOR_COLORS)]
        weight = {"nice": 0.0, "odd": 0.5, "chaos": 1.0}
        acc, cum = 0.0, []
        for d in self.days:
            acc += weight[d["kind"]]
            cum.append(acc)
        self.levels = [0.95 * v / max(acc, 1e-6) for v in cum]
        self.items = [(T_DAY[k] + 0.08, d["label"], KIND_TXT[d["kind"]]) for k, d in enumerate(self.days)]
        fin = spec["finale"]
        self.items += [(BUILD_T0 + 0.1, fin["build"], "#ffffff"), (OPEN24_T + 0.12, fin["reveal"], "#ffe066")]
        self.bg_cozy = self._bg(("#07112a", "#12295a", "#1d4b80"), (1.0, 0.75, 0.42), ("#9db6d8", "#e9f1fb"))
        self.bg_chaos = self._bg(("#14031c", "#470a36", "#801231"), (1.0, 0.25, 0.3), ("#b0607e", "#f2c4d0"))
        self.snow = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(35, 95), rnd.uniform(1.8, 5.0),
                      rnd.uniform(8, 26), rnd.uniform(0, 6.28), rnd.uniform(0.35, 0.85)) for _ in range(80)]
        self.dots = [(rnd.uniform(BX + 8, BX + BW - 8), rnd.uniform(BY + 8, BY + BH - 8), rnd.uniform(1.5, 3.5))
                     for _ in range(70)]
        self.bulbs = [bezier(LIGHT_P, (i + 0.5) / 12) for i in range(12)]
        self.burst = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(260, 820), rnd.uniform(5, 11), rnd.uniform(0, 6.28))
                      for _ in range(46)]
        # door 24 holds a fresh calendar at scale z0; zooming about zoom_f by 1/z0 lands it exactly
        # where the full-size calendar sits
        x24, y24 = self.cells[24]
        self.c24 = (x24 + DW / 2, y24 + DH / 2)
        self.z0 = min(DW * 0.9 / (BW + 2 * FRAME), DH * 0.9 / 662)
        self.inner_c = (self.c24[0], self.c24[1] + 2)
        s1 = 1 / self.z0
        self.zoom_s1 = s1
        self.zoom_f = ((BCX - s1 * self.inner_c[0]) / (1 - s1), (BCY - s1 * self.inner_c[1]) / (1 - s1))
        # snow falls faster as the chaos rises: integrate its speed so it never jumps
        n = int(DURATION * FPS) + 2
        sp = np.array([1 + 1.6 * self.chaos_at(i / FPS) for i in range(n)])
        self.snow_tau = np.concatenate([[0.0], np.cumsum(sp[:-1]) / FPS])
        self.snow_ts = np.arange(n) / FPS

    # ------------------------------------------------------------------ static layers
    def _bg(self, cols, glow, hills):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surf)
        g = cairo.LinearGradient(0, 0, 0, H)
        for stop, col in zip((0, 0.55, 1), cols):
            g.add_color_stop_rgb(stop, *hex_rgb(col))
        c.rectangle(0, 0, W, H)
        c.set_source(g)
        c.fill()
        rg = cairo.RadialGradient(BCX, BCY - 40, 30, BCX, BCY - 40, 660)
        rg.add_color_stop_rgba(0, *glow, 0.32)
        rg.add_color_stop_rgba(0.5, *glow, 0.10)
        rg.add_color_stop_rgba(1, *glow, 0)
        c.rectangle(0, 0, W, H)
        c.set_source(rg)
        c.fill()
        for y0, amp, col, a in ((985, 46, hills[0], 0.55), (1052, 36, hills[1], 0.92)):
            c.move_to(0, H)
            c.line_to(0, y0)
            for k in range(4):
                x0 = k * 180
                hi1, hi2 = (1.0, 0.45) if k % 2 == 0 else (0.35, 0.9)
                c.curve_to(x0 + 60, y0 - amp * hi1, x0 + 120, y0 - amp * hi2, x0 + 180, y0 + (k % 2) * 8)
            c.line_to(W, H)
            c.close_path()
            hg = cairo.LinearGradient(0, y0 - amp, 0, H)
            rgb = hex_rgb(col)
            hg.add_color_stop_rgba(0, *rgb, a)
            hg.add_color_stop_rgba(1, *[v * 0.62 for v in rgb], a)
            c.set_source(hg)
            c.fill()
        vg = cairo.RadialGradient(360, 640, 330, 360, 640, 900)
        vg.add_color_stop_rgba(0, 0, 0, 0, 0)
        vg.add_color_stop_rgba(1, 0, 0, 0, 0.55)
        c.rectangle(0, 0, W, H)
        c.set_source(vg)
        c.fill()
        return surf

    # ------------------------------------------------------------------ timing
    def day_index(self, t):
        k = None
        for i, T in enumerate(T_DAY):
            if t >= T:
                k = i
        return k

    def land_t(self, n):
        return T_DAY[n - 1] + DUR[n - 1] - 0.04

    def meter_level(self, t):
        lvl = 0.0
        for k, T in enumerate(T_DAY):
            if t < T + 0.12:
                break
            prev = self.levels[k - 1] if k else 0.0
            lvl = lerp(prev, self.levels[k], ease_out_cubic(prog(t, T + 0.12, 0.35)))
        if t >= BUILD_T0:
            lvl = lerp(self.levels[-1], 1.12, ease_in_cubic(prog(t, BUILD_T0, OPEN24_T - BUILD_T0)))
        return lvl

    def chaos_at(self, t):
        if t < HOOK_END or t >= ZOOM_T1:
            return 0.0
        c = clamp(self.meter_level(t))
        if t >= ZOOM_T0:
            c *= 1 - ease_in_out(prog(t, ZOOM_T0, ZOOM_T1 - ZOOM_T0))
        return c

    # ------------------------------------------------------------------ scenery
    def paint_bg(self, ctx, chaos):
        ctx.set_source_surface(self.bg_cozy, 0, 0)
        ctx.paint()
        if chaos > 0.003:
            ctx.set_source_surface(self.bg_chaos, 0, 0)
            ctx.paint_with_alpha(clamp(chaos))

    def draw_snow(self, ctx, t, chaos):
        tau = float(np.interp(t, self.snow_ts, self.snow_tau))
        for x0, y0, v, r, amp, ph, a in self.snow:
            y = (y0 + v * tau) % (H + 20) - 10
            x = (x0 + amp * math.sin(t * 0.9 + ph)) % (W + 20) - 10
            ctx.new_sub_path()
            ctx.arc(x, y, r, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.96 - 0.25 * chaos, 1 - 0.2 * chaos, a)
            ctx.fill()

    def draw_lights(self, ctx, t, chaos):
        ctx.move_to(*LIGHT_P[0])
        ctx.curve_to(*LIGHT_P[1], *LIGHT_P[2], *LIGHT_P[3])
        ctx.set_source_rgba(0.04, 0.07, 0.05, 0.9)
        ctx.set_line_width(3)
        ctx.stroke()
        for i, (x, y) in enumerate(self.bulbs):
            base = hex_rgb(LIGHT_COLS[i % 4])
            col = tuple(lerp(b, r, 0.75 * chaos) for b, r in zip(base, (1.0, 0.18, 0.2)))
            tw = 0.55 + 0.45 * math.sin(t * (2.2 + 11 * chaos) + i * 1.7)
            by = y + 11
            rg = cairo.RadialGradient(x, by, 0, x, by, 28)
            rg.add_color_stop_rgba(0, *col, 0.55 * tw)
            rg.add_color_stop_rgba(1, *col, 0)
            ctx.arc(x, by, 28, 0, 2 * math.pi)
            ctx.set_source(rg)
            ctx.fill()
            ctx.save()
            ctx.translate(x, by)
            ctx.scale(0.72, 1)
            ctx.arc(0, 0, 9.5, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(*col, 0.65 + 0.35 * tw)
            ctx.fill()
            ctx.rectangle(x - 4, y - 1, 8, 6)
            ctx.set_source_rgb(0.22, 0.22, 0.18)
            ctx.fill()

    # ------------------------------------------------------------------ calendar
    def num_sprite(self, n):
        if n == 24:
            return self.S.text("24", 52, fill="#b3001b", stroke=5, stroke_fill="#fff4cc")
        return self.S.text(str(n), 46, fill="#ffffff", stroke=5, stroke_fill="#2b0a0f")

    def draw_board(self, ctx, t, live=True, jitter=0.0):
        """The whole calendar. live=False draws a fresh one with every door shut."""
        x0, y0, w0, h0 = BX - FRAME, BY - FRAME, BW + 2 * FRAME, BH + 2 * FRAME
        C.rounded_rect(ctx, x0 + 8, y0 + 14, w0, h0, 30)
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.fill()
        C.rounded_rect(ctx, x0, y0, w0, h0, 30)
        g = cairo.LinearGradient(x0, y0, x0 + w0, y0 + h0)
        g.add_color_stop_rgb(0, *hex_rgb("#ffe9a8"))
        g.add_color_stop_rgb(0.45, *hex_rgb("#d9a323"))
        g.add_color_stop_rgb(1, *hex_rgb("#9c6a0c"))
        ctx.set_source(g)
        ctx.fill()
        C.rounded_rect(ctx, BX, BY, BW, BH, 20)
        g = cairo.LinearGradient(0, BY, 0, BY + BH)
        g.add_color_stop_rgb(0, *hex_rgb("#13623d"))
        g.add_color_stop_rgb(1, *hex_rgb("#0a3a24"))
        ctx.set_source(g)
        ctx.fill()
        for x, y, r in self.dots:
            ctx.new_sub_path()
            ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.07)
        ctx.fill()
        for n in range(1, 25):
            self.draw_door(ctx, n, t, live, jitter)
        C.draw_sprite(ctx, self.S.emoji("🎀", 88), BCX, BY - 30)

    def open_amount(self, n, t):
        if n == 24:
            return ease_out_back(prog(t, OPEN24_T, 0.38), 1.3)
        return ease_out_back(prog(t, T_DAY[n - 1], 0.3), 1.25)

    def draw_door(self, ctx, n, t, live, jitter):
        x, y = self.cells[n]
        cx, cy = x + DW / 2, y + DH / 2
        op = self.open_amount(n, t) if live else 0.0
        wig = 0.0
        if live and n == 24 and BUILD_T0 <= t < ZOOM_T0:
            self.door24_glow(ctx, t, x, y)
            if t < OPEN24_T:
                wig = abs(math.sin(t * 38)) * 0.07 * prog(t, BUILD_T0, OPEN24_T - BUILD_T0)
        if op > 0.01:
            kind = "nice" if n == 24 else self.days[n - 1]["kind"]
            c0, c1, c2 = KIND_GLOW[kind]
            C.rounded_rect(ctx, x, y, DW, DH, 9)
            rg = cairo.RadialGradient(cx, cy, 3, cx, cy, DW * 0.72)
            rg.add_color_stop_rgb(0, *hex_rgb(c0))
            rg.add_color_stop_rgb(0.45, *hex_rgb(c1))
            rg.add_color_stop_rgb(1, *hex_rgb(c2))
            ctx.set_source(rg)
            ctx.fill()
            sg = cairo.LinearGradient(0, y, 0, y + 16)
            sg.add_color_stop_rgba(0, 0, 0, 0, 0.45)
            sg.add_color_stop_rgba(1, 0, 0, 0, 0)
            ctx.rectangle(x, y, DW, 16)
            ctx.set_source(sg)
            ctx.fill()
            if n == 24:
                self.draw_inner_board(ctx, t, x, y)
            elif t >= self.land_t(n):
                jx, jy = C.shake_offset(t, jitter * 5, seed=n * 13)
                bob = 2.5 * math.sin(t * 4.2 + n)
                C.draw_sprite(ctx, self.S.emoji(self.days[n - 1]["emoji"], SMALL_EMOJI),
                              cx + jx, cy + bob + jy, pop(t, self.land_t(n), 0.22, 2.2))
        a = max(0.0, op * 1.38 + wig)
        ca, sa = math.cos(a), math.sin(a)
        if ca > 0.03:
            self.draw_panel(ctx, n, x, y, ca, sa, t)

    def draw_panel(self, ctx, n, x, y, ca, sa, t):
        xf = x + DW * ca
        dd = DH * 0.12 * sa
        A_, B_, C_, D_ = (x, y), (xf, y - dd), (xf, y + DH + dd), (x, y + DH)

        def bil(u, v):
            return ((1 - u) * (1 - v) * A_[0] + u * (1 - v) * B_[0] + u * v * C_[0] + (1 - u) * v * D_[0],
                    (1 - u) * (1 - v) * A_[1] + u * (1 - v) * B_[1] + u * v * C_[1] + (1 - u) * v * D_[1])

        def quad(u0, v0, u1, v1):
            for k, (u, v) in enumerate(((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                (ctx.move_to if k == 0 else ctx.line_to)(*bil(u, v))
            ctx.close_path()

        gold = n == 24
        base = hex_rgb("#f2b705" if gold else self.colors[n])
        shade = 1 - 0.5 * sa
        top = tuple(min(1, c * shade * 1.15) for c in base)
        bot = tuple(c * shade * 0.8 for c in base)
        if sa < 0.01:
            C.rounded_rect(ctx, x, y, DW, DH, 9)
        else:
            quad(0, 0, 1, 1)
        g = cairo.LinearGradient(0, y, 0, y + DH)
        g.add_color_stop_rgb(0, *top)
        g.add_color_stop_rgb(1, *bot)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(0, 0, 0, 0.38)
        ctx.set_line_width(2.5)
        ctx.stroke()
        quad(0.07, 0.11, 0.93, 0.89)
        ctx.set_source_rgba(1, 1, 1, 0.3 if not gold else 0.55)
        ctx.set_line_width(2 * (0.4 + 0.6 * ca))
        ctx.stroke()
        kx, ky = bil(0.9, 0.5)
        ctx.save()
        ctx.translate(kx, ky)
        ctx.scale(max(0.15, ca), 1)
        ctx.arc(0, 0, 4.5, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(*hex_rgb("#ffe08a" if not gold else "#b3001b"))
        ctx.fill()
        ba = clamp((ca - 0.3) / 0.3)
        if ba > 0:
            nx, ny = bil(0.47, 0.52)
            ctx.save()
            ctx.translate(nx, ny)
            ctx.scale(ca, 1)
            C.draw_sprite(ctx, self.num_sprite(n), 0, 0, 1.0, ba)
            ctx.restore()
        if gold and ca > 0.6:
            for i, (u, v) in enumerate(((0.16, 0.24), (0.84, 0.76), (0.8, 0.22))):
                sx, sy = bil(u, v)
                tw = 0.5 + 0.5 * math.sin(t * 5 + i * 2.1)
                sparkle(ctx, sx, sy, 5 + 3 * tw, 0.55 + 0.45 * tw)

    def door24_glow(self, ctx, t, x, y):
        q = prog(t, BUILD_T0, 0.5)
        pulse = 0.65 + 0.35 * math.sin(t * 10)
        for k in range(4):
            e = 6 + k * 7
            C.rounded_rect(ctx, x - e, y - e, DW + 2 * e, DH + 2 * e, 10 + e)
            ctx.set_source_rgba(1, 0.85, 0.3, q * pulse * (0.62 - k * 0.13))
            ctx.set_line_width(6)
            ctx.stroke()

    def draw_inner_board(self, ctx, t, x, y):
        sc = ease_out_back(prog(t, OPEN24_T + 0.08, 0.42), 1.6)
        if sc <= 0.01:
            return
        ctx.save()
        C.rounded_rect(ctx, x + 1, y + 1, DW - 2, DH - 2, 8)
        ctx.clip()
        ctx.translate(*self.inner_c)
        ctx.scale(self.z0 * sc, self.z0 * sc)
        ctx.translate(-BCX, -BCY)
        self.draw_board(ctx, t, live=False)
        ctx.restore()

    def board_dim(self, ctx, a):
        if a <= 0.003:
            return
        C.rounded_rect(ctx, BX - FRAME, BY - FRAME, BW + 2 * FRAME, BH + 2 * FRAME, 30)
        ctx.set_source_rgba(0.02, 0.02, 0.07, a)
        ctx.fill()

    # ------------------------------------------------------------------ big reveal
    def big_params(self, k, t):
        T, D = T_DAY[k], DUR[k]
        lt = t - T
        fast = D < 1.5
        d_out = 0.22 if fast else 0.3
        d_back = 0.22 if fast else 0.28
        s_out = prog(lt, 0.05, d_out)
        s_back = prog(lt, D - d_back - 0.04, d_back)
        if s_out <= 0 or s_back >= 1:
            return None
        m = ease_out_cubic(s_out) * (1 - ease_in_cubic(s_back))
        n = k + 1
        x0, y0 = self.cells[n][0] + DW / 2, self.cells[n][1] + DH / 2
        x, y = lerp(x0, BCX, m), lerp(y0, BCY - 6, m)
        small = SMALL_EMOJI / BIG_EMOJI
        sc = lerp(small, 1.0, ease_out_back(s_out, 1.7))
        sc = lerp(sc, small, ease_in_cubic(s_back))
        rot = 0.09 * math.sin(lt * 9) * (1 - s_back) if self.days[k]["kind"] == "chaos" else 0.0
        return m, x, y, sc, rot

    def draw_big(self, ctx, t, k, bp):
        m, x, y, sc, rot = bp
        d = self.days[k]
        rays(ctx, x, y, 310 * m, t * 0.8, KIND_RAY[d["kind"]], m)
        C.draw_sprite(ctx, self.S.emoji(d["emoji"], BIG_EMOJI), x, y, sc, rot=rot)

    # ------------------------------------------------------------------ top UI
    def label_sprite(self, text, color):
        for size in (84, 76, 68):
            if C.pil_font("anton", size).getlength(text) <= 630:
                return self.S.text(text, size, fill=color, stroke=8, shadow=5)
        return self.S.text(text, 70, fill=color, stroke=8, max_w=630, shadow=5)

    def draw_head(self, ctx, t, alpha=1.0):
        cur = None
        for it in self.items:
            if t >= it[0]:
                cur = it
        if cur is None or alpha <= 0.01:
            return
        t0, text, color = cur
        p = prog(t, t0, 0.26)
        s = 0.55 + 0.45 * ease_out_back(p)
        spr = self.label_sprite(text, color)
        y = HEAD_Y + (14 if spr.get_height() > 110 else 0)  # a two-line label sits a bit lower
        C.draw_sprite(ctx, spr, 360, y, s, clamp(p * 4) * alpha)

    def draw_day_pill(self, ctx, t, alpha=1.0):
        if alpha <= 0.01:
            return
        if t >= BUILD_T0:
            text, cols, t0 = "DAY 24 OF 24", GOLD_PILL, BUILD_T0
        else:
            k = self.day_index(t)
            if k is None:
                return
            text, cols, t0 = f"DAY {k + 1} OF 24", KIND_PILL[self.days[k]["kind"]], T_DAY[k]
        if t0 == T_DAY[0]:
            s = pop(t, t0, 0.32)
        else:
            s = 1 + 0.16 * math.exp(-(t - t0) * 9)
        if s <= 0:
            return
        spr = self.S.text(text, 40, fill="#ffffff", stroke=4, stroke_fill="#000000")
        ctx.save()
        ctx.translate(360, PILL_Y)
        ctx.scale(s, s)
        C.pill(ctx, 0, 0, spr.get_width() + 56, 64, cols[0], cols[1], alpha, "#ffffff")
        C.draw_sprite(ctx, spr, 0, 2, 1, alpha)
        ctx.restore()

    def draw_meter(self, ctx, t, alpha):
        a_in = prog(t, HOOK_END - 0.25, 0.25)
        alpha *= a_in
        if alpha <= 0.01:
            return
        lvl = self.meter_level(t)
        over = t >= BUILD_T0
        sx, sy = C.shake_offset(t, 4 * prog(t, BUILD_T0, 1.5) if over else 0, seed=21)
        ctx.save()
        ctx.translate(sx, sy)
        ctx.push_group()
        x0, y0 = METER_X0, METER_Y - METER_H / 2
        C.draw_sprite(ctx, self.S.text("CHAOS", 32, fill="#ffffff", stroke=4), x0 - 58, METER_Y + 1)
        C.rounded_rect(ctx, x0 - 4, y0 - 4, METER_W + 8, METER_H + 8, (METER_H + 8) / 2)
        ctx.set_source_rgba(0, 0, 0, 0.55)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.9)
        ctx.set_line_width(3)
        ctx.stroke()
        fw = METER_W * lvl
        if fw > 2:
            C.rounded_rect(ctx, x0, y0, fw, METER_H, METER_H / 2)
            g = cairo.LinearGradient(x0, 0, x0 + METER_W, 0)
            g.add_color_stop_rgb(0, *hex_rgb("#22c55e"))
            g.add_color_stop_rgb(0.5, *hex_rgb("#facc15"))
            g.add_color_stop_rgb(1, *hex_rgb("#ef4444"))
            ctx.set_source(g)
            ctx.fill()
            if over and math.sin(t * 28) > 0:
                C.rounded_rect(ctx, x0, y0, fw, METER_H, METER_H / 2)
                ctx.set_source_rgba(1, 1, 1, 0.55)
                ctx.fill()
        face = "😇" if lvl < 0.15 else "😬" if lvl < 0.45 else "😱" if lvl < 0.8 else "🤯"
        fs = 1 + (0.16 * math.sin(t * 22) if over else 0)
        C.draw_sprite(ctx, self.S.emoji(face, 46), x0 + METER_W + 40, METER_Y, fs)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)
        ctx.restore()

    def flash(self, ctx, a):
        if a > 0.003:
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source_rgba(1, 1, 1, a)
            ctx.fill()

    def scenery(self, ctx, t, chaos):
        self.paint_bg(ctx, chaos)
        self.draw_snow(ctx, t, chaos)
        self.draw_lights(ctx, t, chaos)

    # ------------------------------------------------------------------ scenes
    def scene_hook(self, ctx, t):
        h = self.spec["hook"]
        amp = 14 * (1 - prog(t, 0.1, 0.3)) * (t >= 0.1) + 9 * (1 - prog(t, 0.42, 0.3)) * (t >= 0.42)
        sx, sy = C.shake_offset(t, amp, seed=1)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.scenery(ctx, t, 0.0)
        bs = 1 + 0.12 * (1 - ease_out_back(prog(t, 0.0, 0.45), 1.6))
        ctx.save()
        ctx.translate(BCX, BCY)
        ctx.scale(bs, bs)
        ctx.translate(-BCX, -BCY)
        self.draw_board(ctx, -1.0, live=False)
        ctx.restore()
        out = prog(t, 2.6, 0.3)
        self.board_dim(ctx, 0.45 * (1 - prog(t, 2.55, 0.4)))
        p = prog(t, 0.1, 0.22)
        if p > 0:
            spr = self.label_sprite(h["line1"], "#ffffff")
            sc = lerp(2.2, 1.0, ease_out_cubic(p)) * (1 + 0.25 * out)
            C.draw_sprite(ctx, spr, 360, 168 - 40 * out, sc, clamp(p * 3) * (1 - out))
        p = prog(t, 0.42, 0.22)
        if p > 0:
            spr = self.S.get(("hook2", h["line2"]), lambda: rich_block(h["line2"], 98, 640, stroke=9, shadow=6))
            sc = lerp(2.2, 1.0, ease_out_cubic(p)) * (1 + 0.25 * out)
            C.draw_sprite(ctx, spr, 360, 314 - 40 * out, sc, clamp(p * 3) * (1 - out))
        p = pop(t, 1.25, 0.35)
        if p > 0:
            spr = self.S.rich(((h["pill"], "#ffffff"), ("emoji", h["pill_emoji"])), 48)
            ctx.save()
            ctx.translate(360, 880)
            ctx.scale(p * (1 + 0.04 * math.sin(t * 10)), p)
            C.pill(ctx, 0, 0, spr.get_width() + 70, 84, "#be123c", "#ff8c42", 1 - out, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 2, 1, 1 - out)
            ctx.restore()
        self.draw_meter(ctx, t, 1.0)
        ctx.restore()
        self.flash(ctx, (1 - prog(t, 0.1, 0.16)) * (t >= 0.1) * 0.45 + (1 - prog(t, 0.42, 0.14)) * (t >= 0.42) * 0.3)

    def scene_days(self, ctx, t):
        k = self.day_index(t)
        d = self.days[k]
        lt = t - T_DAY[k]
        chaos = self.chaos_at(t)
        base = {"nice": 0.0, "odd": 3.5, "chaos": 7 + 5 * self.levels[k]}[d["kind"]]
        amp = base * (1 - prog(lt, 0.12, 0.45)) * (lt >= 0.12)
        sx, sy = C.shake_offset(t, amp, seed=7)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.scenery(ctx, t, chaos)
        self.draw_board(ctx, t, live=True)
        bp = self.big_params(k, t)
        if bp:
            self.board_dim(ctx, 0.58 * bp[0])
            self.draw_big(ctx, t, k, bp)
        self.draw_day_pill(ctx, t)
        self.draw_head(ctx, t)
        self.draw_meter(ctx, t, 1.0)
        ctx.restore()

    def scene_finale(self, ctx, t):
        q = prog(t, BUILD_T0, OPEN24_T - BUILD_T0)
        amp = 1.5 + 5 * q if t < OPEN24_T else 16 * (1 - prog(t, OPEN24_T, 0.6))
        sx, sy = C.shake_offset(t, amp, seed=11)
        zoom = ease_in_out(prog(t, ZOOM_T0, ZOOM_T1 - ZOOM_T0)) if t >= ZOOM_T0 else 0.0
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.scenery(ctx, t, self.chaos_at(t))
        jitter = q if t < OPEN24_T else 0.0
        if zoom > 0:
            fade = prog(t, ZOOM_T1 - 0.32, 0.3)
            if fade > 0:
                self.draw_board(ctx, -1.0, live=False)
            s = self.zoom_s1 ** zoom
            fx, fy = self.zoom_f
            ctx.save()
            ctx.push_group()
            ctx.translate(fx, fy)
            ctx.scale(s, s)
            ctx.translate(-fx, -fy)
            self.draw_board(ctx, t, live=True)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(1 - fade)
            ctx.restore()
        else:
            self.draw_board(ctx, t, live=True, jitter=jitter)
            spot = 0.68 * prog(t, BUILD_T0, 1.2) * (1 - prog(t, OPEN24_T, 0.5))
            if spot > 0.003:
                cx, cy = self.c24
                rg = cairo.RadialGradient(cx, cy, 50, cx, cy, 560)
                rg.add_color_stop_rgba(0, 0, 0, 0, 0)
                rg.add_color_stop_rgba(0.3, 0, 0, 0, 0.4 * spot)
                rg.add_color_stop_rgba(1, 0, 0, 0, spot)
                ctx.rectangle(-40, -40, W + 80, H + 80)
                ctx.set_source(rg)
                ctx.fill()
            self.draw_burst(ctx, t)
        ui = 1 - prog(t, ZOOM_T0 + 0.05, 0.3)
        self.draw_day_pill(ctx, t, ui)
        self.draw_head(ctx, t, ui)
        self.draw_meter(ctx, t, 1 - prog(t, OPEN24_T, 0.15))  # the overloaded meter bursts as door 24 opens
        ctx.restore()
        self.flash(ctx, 0.7 * (1 - prog(t, OPEN24_T, 0.25)) * (t >= OPEN24_T))

    def draw_burst(self, ctx, t):
        dt = t - OPEN24_T
        if dt < 0 or dt > 1.3:
            return
        cx, cy = self.c24
        a = 1 - prog(dt, 0.7, 0.6)
        for ang, v, r, ph in self.burst:
            d = v * (1 - math.exp(-dt * 3.2)) / 3.2
            x = cx + math.cos(ang) * d
            y = cy + math.sin(ang) * d + 260 * dt * dt
            sparkle(ctx, x, y, r * (1 - 0.4 * dt), a, (1, 0.86, 0.35))

    def scene_twist(self, ctx, t):
        fin = self.spec["finale"]
        lt = t - TWIST_T0
        self.scenery(ctx, t, 0.0)
        self.draw_board(ctx, -1.0, live=False)
        gone = prog(t, OUTRO_T0 - 0.25, 0.25)
        self.board_dim(ctx, 0.55 * prog(lt, 0.0, 0.25))
        a = 1 - gone
        p = pop(t, TWIST_T0, 0.35)
        if p > 0:
            spr = self.S.text(fin["plot"], 96, fill="#ffd60a", stroke=8, shadow=6)
            C.draw_sprite(ctx, spr, 360, 186, p, a)
        p = pop(t, TWIST_T0 + 0.45, 0.4)
        if p > 0:
            spr = self.label_sprite(fin["twist"], "#ffffff")
            C.draw_sprite(ctx, spr, 360, 300, p * (1 + 0.02 * math.sin(lt * 6)), a)
        p = pop(t, TWIST_T0 + 0.85, 0.4, 2.2)
        if p > 0:
            C.draw_sprite(ctx, self.S.emoji(fin["emoji"], 210), BCX, BCY - 10 + 10 * math.sin(lt * 4), p,
                          a, rot=0.12 * math.sin(lt * 3))

    def scene_outro(self, ctx, t):
        o = self.spec["outro"]
        lt = t - OUTRO_T0
        out = ease_in_cubic(prog(lt, 7.0, 0.6))
        self.scenery(ctx, t, 0.0)
        self.draw_board(ctx, -1.0, live=False)
        self.board_dim(ctx, 0.55 * (1 - prog(lt, 7.0, 0.6)))
        if out >= 1:
            return
        ctx.save()
        ctx.translate(360, 640)
        ctx.scale(1 - 0.5 * out, 1 - 0.5 * out)
        ctx.translate(-360, -640)
        ctx.push_group()
        p = pop(t, OUTRO_T0 + 0.1, 0.4)
        if p > 0:
            spr = self.S.get(("q", o["question"]), lambda: rich_block(o["question"], 82, 640))
            C.draw_sprite(ctx, spr, 360, 236, p)
        picks = o["picks"]
        for i, n in enumerate(picks):
            bp_ = pop(t, OUTRO_T0 + 0.9 + 0.22 * i, 0.4, 2.3)
            if bp_ <= 0:
                continue
            x = 228 if i % 2 == 0 else 492
            y = 520 + (i // 2) * 146 + 6 * math.sin(t * 4 + i)
            self.draw_chip(ctx, x, y, n, bp_)
        p = pop(t, OUTRO_T0 + 2.0, 0.4)
        if p > 0:
            spr = self.S.rich(((o["cta"], "#ffffff"), ("emoji", o["cta_emoji"])), 46)
            ctx.save()
            ctx.translate(360, 842 + 6 * math.sin(t * 6))
            ctx.scale(p, p)
            C.pill(ctx, 0, 0, spr.get_width() + 76, 90, "#ff4d8d", "#ff8c42", 1, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 2)
            ctx.restore()
        p = pop(t, OUTRO_T0 + 3.0, 0.4)
        if p > 0:
            spr = self.S.rich(((o["follow"], "#e0ecff"), ("emoji", o["follow_emoji"])), 27, font="inter",
                              stroke=4, emoji_scale=1.2)
            C.draw_sprite(ctx, spr, 360, 950, p)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(1 - out)
        ctx.restore()

    def draw_chip(self, ctx, x, y, n, sc):
        d = self.days[n - 1]
        c1, c2 = KIND_PILL[d["kind"]]
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(sc, sc)
        C.rounded_rect(ctx, -118, -56, 236, 112, 26)
        g = cairo.LinearGradient(-118, -56, 118, 56)
        g.add_color_stop_rgb(0, *hex_rgb(c1))
        g.add_color_stop_rgb(1, *hex_rgb(c2))
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgb(1, 1, 1)
        ctx.set_line_width(4)
        ctx.stroke()
        em = self.S.emoji(d["emoji"], 66)
        tx = self.S.text(f"DAY {n}", 48, fill="#ffffff", stroke=5)
        gap = 12
        x0 = -(em.get_width() + gap + tx.get_width()) / 2
        C.draw_sprite(ctx, em, x0 + em.get_width() / 2, 0)
        C.draw_sprite(ctx, tx, x0 + em.get_width() + gap + tx.get_width() / 2, 2)
        ctx.restore()

    # ------------------------------------------------------------------ dispatch
    def draw(self, ctx, t):
        if t < HOOK_END:
            self.scene_hook(ctx, t)
        elif t < BUILD_T0:
            self.scene_days(ctx, t)
        elif t < ZOOM_T1:
            self.scene_finale(ctx, t)
        elif t < OUTRO_T0:
            self.scene_twist(ctx, t)
        else:
            self.scene_outro(ctx, t)

    def scenes(self):
        cuts = [0.0, HOOK_END, T_DAY[5], T_DAY[10], T_DAY[15], BUILD_T0, ZOOM_T0, ZOOM_T1, OUTRO_T0, DURATION]
        names = ["hook", "days1", "days2", "days3", "days4", "build", "zoom", "twist", "outro"]
        return list(zip(names, cuts[:-1], cuts[1:]))

    # ------------------------------------------------------------------ sound
    def build_audio(self, path):
        m = A.Mix(DURATION)
        switch = T_DAY[4] + 0.25
        festive_bed(m, 0.0, switch - 0.12, intensity_fn=lambda tt: 0.75 if tt < HOOK_END else 1.0)
        A.music_bed(m, switch, BUILD_T0, intensity_fn=lambda tt: clamp(0.62 + 0.38 * (tt - switch) / 14))
        festive_bed(m, OUTRO_T0, DURATION, intensity_fn=lambda tt: 0.85)
        # hook
        m.add(0.0, A.whoosh(0.5), 0.5)
        m.add(0.08, A.boom(1.2, 62), 0.9)
        m.add(0.1, sleigh(0.3), 0.5)
        m.add(0.4, A.boom(0.9, 75), 0.6)
        m.add(1.25, A.pop_sfx(1.2), 0.5)
        m.add(2.75, A.whoosh(0.4), 0.45)
        # days
        m.add(T_DAY[4] + 0.1, scratch(0.4), 0.75)
        for k, d in enumerate(self.days):
            T, D = T_DAY[k], DUR[k]
            fast = D < 1.5
            n = k + 1
            pan = (self.cells[n][0] + DW / 2 - 360) / 360 * 0.6
            m.add(T, A.pop_sfx(1.25), 0.32, pan=pan)
            if not fast:
                m.add(T, A.creak(0.3), 0.16, pan=pan)
                m.add(T + 0.06, A.whoosh(0.3), 0.22)
            if d["kind"] == "nice":
                m.add(T + 0.12, A.bell([79, 84, 88], 1.0), 0.5)
                m.add(T + 0.12, sleigh(0.25), 0.4)
            elif d["kind"] == "odd":
                m.add(T + 0.12, boing(0.5), 0.45)
            else:
                m.add(T + 0.12, A.boom(0.7, 56), 0.55)
                m.add(T + 0.12, A.crash(0.6), 0.12 if fast else 0.2)
            m.add(self.land_t(n) - 0.05, A.pop_sfx(0.85), 0.18, pan=pan)
        # door 24
        B = BUILD_T0
        m.add(B, A.boom(1.0, 50), 0.6)
        m.add(B, A.drone(OPEN24_T - B + 0.1, 33), 0.55)
        m.add(B + 0.15, A.drumroll(OPEN24_T - B - 0.2), 0.6)
        m.add(B + 0.1, A.riser(OPEN24_T - B - 0.1), 0.35)
        m.add(OPEN24_T, A.boom(1.8, 46), 1.0)
        m.add(OPEN24_T, A.crash(2.0), 0.55)
        m.add(OPEN24_T + 0.05, A.bell([72, 76, 79, 84, 88], 1.8), 0.7)
        m.add(OPEN24_T + 0.05, sleigh(0.4), 0.5)
        m.add(ZOOM_T0, A.riser(ZOOM_T1 - ZOOM_T0), 0.5)
        m.add(ZOOM_T0, A.whoosh(ZOOM_T1 - ZOOM_T0), 0.55)
        m.add(ZOOM_T1, A.boom(0.9, 75), 0.7)
        m.add(ZOOM_T1, A.pop_sfx(1.0), 0.4)
        # twist
        m.add(TWIST_T0, A.boom(1.0, 80), 0.8)
        m.add(TWIST_T0, A.pop_sfx(1.3), 0.4)
        m.add(TWIST_T0 + 0.45, A.clap(), 0.5)
        m.add(TWIST_T0 + 0.45, A.boom(1.2, 60), 0.7)
        m.add(TWIST_T0 + 0.85, A.sad_trombone(2.0), 0.75)
        # outro
        O = OUTRO_T0
        m.add(O, A.whoosh(0.4), 0.5)
        m.add(O, A.boom(0.8, 70), 0.5)
        m.add(O + 0.1, A.pop_sfx(1.0), 0.4)
        for i in range(len(self.spec["outro"]["picks"])):
            m.add(O + 0.9 + 0.22 * i, A.pop_sfx(1.0 + 0.15 * i), 0.42)
        m.add(O + 2.0, A.whoosh(0.35), 0.35)
        m.add(O + 2.0, A.pop_sfx(1.1), 0.45)
        m.add(O + 3.0, A.pop_sfx(1.3), 0.3)
        m.add(O + 6.95, A.whoosh(0.6), 0.45)

        def music_gain(tt):
            return np.clip((DURATION - tt) / 0.6, 0, 1)

        m.render(path, music_gain)
