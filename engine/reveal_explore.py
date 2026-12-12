"""'Reveal & Explore' template (60 s, 720x1280).

The format of the channel's first Shorts ("A Secret Base in the JUNGLE?!", "A Zebra WARSHIP?!"): one
unbelievable thing is hidden behind clouds or leaves, revealed, then explored part by part. The camera flies
to each stop, a ring marks the spot and a label says what you are looking at. Then the camera pulls all the
way back for the twist (the full picture shows something bigger), and the comment question plays over the
opening view so the Short loops. No game rounds, no characters.

The picture is an original flat-vector SVG drawn for each episode (episodes/<slug>.svg, rendered once with
rsvg-convert); the stops, texts and twist come from the episode spec. Coordinates in the spec are SVG
viewBox units; a view is [x, y, zoom] where zoom 1 fits the picture's full width on screen.
"""
import math
import os
import random
import re
import shutil
import subprocess
import tempfile

import cairocffi as cairo
import numpy as np
from PIL import Image

import audio as A
import core as C
import tree_parts as TP
from advent_calendar import glock, rich_block, sparkle
from copy_the_monkey import music_box, parse_marked
from core import H, W, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, hex_rgb, lerp, pop, prog

DURATION = 60.0
HOOK_END, REVEAL_END = 3.0, 7.0
STOPS_T0, STOPS_END = 7.0, 42.0
WAIT_T0, TWIST_T0, OUTRO_T0 = 42.0, 44.0, 52.0
OPEN0, OPEN1 = 3.25, 4.9            # the cover parts
FLY = 0.85                          # camera flight to a stop
TW_PULL, TW_PLOT, TW_REVEAL, TW_SUB = 1.3, 0.3, 0.85, 1.55
PILL_Y, LABEL_Y, INFO_Y, STOP_Y = 150, 262, 356, 790
RING_R = 56
PARTICLES = ("snow", "leaves", "bubbles", "fireflies", "embers", "none")
RING_COLS = ["#ffd60a", "#4ade80", "#38bdf8", "#f472b6", "#fb923c", "#a78bfa", "#facc15", "#22d3ee"]
PILLS = [("#ff4d8d", "#ff8c42"), ("#7b5cff", "#ff4d8d"), ("#0ea5e9", "#22c55e"), ("#f59e0b", "#ef4444")]


def svg_size(path):
    with open(path, encoding="utf-8") as f:
        head = f.read(4000)
    m = re.search(r'viewBox\s*=\s*"\s*([-\d.]+)[ ,]+([-\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)\s*"', head)
    assert m, "the SVG needs a viewBox"
    assert float(m.group(1)) == 0 and float(m.group(2)) == 0, "the viewBox must start at 0 0"
    return float(m.group(3)), float(m.group(4))


def rasterize(svg, w, h):
    """SVG -> PIL RGBA image of w x h px (rsvg-convert, or cairosvg if that is missing)."""
    out = tempfile.mktemp(suffix=".png")
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", out, svg], check=True)
    else:
        import cairosvg  # pip install --break-system-packages cairosvg
        cairosvg.svg2png(url=svg, write_to=out, output_width=w, output_height=h)
    im = Image.open(out).convert("RGBA")
    os.remove(out)
    return im


def build_levels(svg, ww, wh, max_zoom):
    """Raster pyramid of the SVG: enough pixels for the closest view, then 1/2 and 1/4 for wide ones.
    -> ([(px per unit, cairo surface)], average colour used outside the picture)"""
    max_s = max_zoom * 1.06 * W / ww
    rs = min(max_s, 5200 / max(ww, wh))
    full = rasterize(svg, int(round(ww * rs)), int(round(wh * rs)))
    levels, im, k = [], full, rs
    for _ in range(3):
        levels.append((k, C.to_surface(im)))
        k /= 2
        im = im.resize((max(1, im.width // 2), max(1, im.height // 2)), Image.LANCZOS)
    return levels, tuple(np.asarray(full.resize((1, 1), Image.BOX))[0, 0, :3] / 255.0)


class RevealExplore:
    def __init__(self, spec, spec_dir=None):
        self.spec = spec
        self.S = C.Sprites()
        spec_dir = spec_dir or spec.get("_dir") or os.path.join(C.ROOT, "episodes")
        self.svg = os.path.join(spec_dir, spec["svg"])
        self.WW, self.WH = svg_size(self.svg)
        self.stops = spec["stops"]
        n = len(self.stops)
        assert 5 <= n <= 8, "reveal_explore needs 5-8 stops"
        self.D = (STOPS_END - STOPS_T0) / n
        views = [spec["start"], spec["overview"], spec["twist"]["view"]] + [s["at"] + [s["zoom"]] for s in self.stops]
        for v in views:
            assert len(v) == 3 and 0.7 <= v[2] <= 4.5, f"bad view {v}: zoom must be 0.7-4.5"
        for s in self.stops:
            assert s.get("label") and s.get("info"), "every stop needs a label and an info line"
        self.particles = spec.get("particles", "snow")
        assert self.particles in PARTICLES
        self.cover = spec.get("reveal", {}).get("cover", "clouds")
        assert self.cover in ("clouds", "leaves")
        self.levels, self.edge = build_levels(self.svg, self.WW, self.WH, max(v[2] for v in views))
        rnd = random.Random(spec.get("seed", 5))
        self.cover_bits = [(rnd.uniform(-60, 780), rnd.uniform(-80, 1360), rnd.uniform(150, 260), rnd.uniform(0, 6.28))
                           for _ in range(26)]
        self.parts = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(0.6, 1.4), rnd.uniform(0, 6.28),
                       rnd.uniform(4, 9)) for _ in range(60)]
        self.confetti = [(rnd.uniform(20, 700), rnd.uniform(-420, -20), rnd.uniform(-90, 90), rnd.uniform(160, 420),
                          rnd.uniform(-9, 9), rnd.choice(["#ffd60a", "#ff4d6d", "#3a86ff", "#22c55e", "#ffffff"]),
                          rnd.uniform(7, 12), rnd.uniform(0, 6.28)) for _ in range(90)]

    # ------------------------------------------------------------------ camera
    def scale(self, z):
        return z * W / self.WW

    def clamp_view(self, x, y, z):
        s = self.scale(z)
        hw, hh = 360 / s, 640 / s
        x = clamp(x, hw, self.WW - hw) if self.WW > 2 * hw else self.WW / 2
        y = clamp(y, hh, self.WH - hh) if self.WH > 2 * hh else self.WH / 2
        return x, y, z

    def stop_view(self, k):
        st = self.stops[k]
        x, y = st["at"]
        z = st["zoom"]
        s = self.scale(z)
        return self.clamp_view(x, y - (STOP_Y - 640) / s, z)

    def lerp_view(self, a, b, p):
        z = math.exp(lerp(math.log(a[2]), math.log(b[2]), p))
        # keep the motion smooth on screen: interpolate the centre in the zoom-weighted space
        return lerp(a[0], b[0], p), lerp(a[1], b[1], p), z

    def view(self, t):
        start = self.clamp_view(*self.spec["start"])
        over = self.clamp_view(*self.spec["overview"])
        if t < HOOK_END or t >= OUTRO_T0:
            return start
        if t < STOPS_T0:
            return self.lerp_view(start, over, ease_in_out(prog(t, OPEN0 + 0.2, REVEAL_END - OPEN0 - 0.3)))
        if t < STOPS_END:
            k = min(len(self.stops) - 1, int((t - STOPS_T0) / self.D))
            u = t - (STOPS_T0 + k * self.D)
            prev = over if k == 0 else self.drift(self.stop_view(k - 1), 1.0)
            target = self.stop_view(k)
            if u < FLY:
                return self.lerp_view(prev, target, ease_in_out(u / FLY))
            return self.drift(target, prog(u, FLY, self.D - FLY))
        last = self.drift(self.stop_view(len(self.stops) - 1), 1.0)
        if t < TWIST_T0:
            wv = self.clamp_view(last[0], last[1], last[2] * 0.88)
            return self.lerp_view(last, wv, ease_in_out(prog(t, WAIT_T0, TWIST_T0 - WAIT_T0)))
        wv = self.clamp_view(last[0], last[1], last[2] * 0.88)
        tw = self.clamp_view(*self.spec["twist"]["view"])
        if t < TWIST_T0 + TW_PULL:
            return self.lerp_view(wv, tw, ease_in_out(prog(t, TWIST_T0, TW_PULL)))
        x, y, z = tw
        return self.clamp_view(x, y, z * (1 - 0.06 * prog(t, TWIST_T0 + TW_PULL, OUTRO_T0 - TWIST_T0 - TW_PULL)))

    def drift(self, v, p):
        x, y, z = v
        return self.clamp_view(x, y, z * (1 + 0.05 * ease_in_out(p)))

    def to_screen(self, v, x, y):
        cx, cy, z = v
        s = self.scale(z)
        return 360 + (x - cx) * s, 640 + (y - cy) * s

    # ------------------------------------------------------------------ drawing
    def draw_picture(self, ctx, v):
        cx, cy, z = v
        s = self.scale(z)
        ctx.set_source_rgb(*self.edge)
        ctx.paint()
        k, surf = self.levels[0]
        for lk, ls in self.levels:
            if lk >= s * 0.98:
                k, surf = lk, ls
        ctx.save()
        ctx.translate(360 - cx * s, 640 - cy * s)
        ctx.scale(s / k, s / k)
        pat = cairo.SurfacePattern(surf)
        pat.set_extend(cairo.EXTEND_PAD)
        pat.set_filter(cairo.FILTER_GOOD)
        ctx.set_source(pat)
        ctx.paint()
        ctx.restore()

    def draw_glows(self, ctx, t, v):
        s = self.scale(v[2])
        for i, g in enumerate(self.spec.get("glows", [])):
            x, y = self.to_screen(v, *g["at"])
            r = g.get("r", 30) * s * (1 + 0.12 * math.sin(t * 3 + i * 1.7))
            if x < -3 * r or x > W + 3 * r or y < -3 * r or y > H + 3 * r or r < 1:
                continue
            col = hex_rgb(g.get("color", "#ffd166"))
            rg = cairo.RadialGradient(x, y, 0, x, y, r * 3)
            rg.add_color_stop_rgba(0, *col, 0.55)
            rg.add_color_stop_rgba(1, *col, 0)
            ctx.arc(x, y, r * 3, 0, 2 * math.pi)
            ctx.set_source(rg)
            ctx.fill()
            if g.get("twinkle", True):
                sparkle(ctx, x, y, max(3, r * (0.6 + 0.4 * math.sin(t * 5 + i))), 0.8)

    def draw_particles(self, ctx, t):
        kind = self.particles
        if kind == "none":
            return
        for i, (x0, y0, sp, ph, sz) in enumerate(self.parts):
            if kind == "snow":
                x, y = (x0 + 30 * math.sin(t * 0.7 + ph)) % W, (y0 + 70 * sp * t) % (H + 20) - 10
                ctx.arc(x, y, sz * 0.5, 0, 2 * math.pi)
                ctx.set_source_rgba(1, 1, 1, 0.85)
                ctx.fill()
            elif kind == "bubbles":
                x, y = (x0 + 18 * math.sin(t * 1.3 + ph)) % W, (y0 - 60 * sp * t) % (H + 20) - 10
                ctx.arc(x, y, sz * 0.8, 0, 2 * math.pi)
                ctx.set_source_rgba(0.85, 0.95, 1, 0.55)
                ctx.set_line_width(2)
                ctx.stroke()
            elif kind in ("fireflies", "embers"):
                rise = 0 if kind == "fireflies" else 50 * sp * t
                x = (x0 + 40 * math.sin(t * 0.6 * sp + ph)) % W
                y = (y0 - rise + 30 * math.cos(t * 0.5 + ph)) % (H + 20) - 10
                col = (1, 0.95, 0.45) if kind == "fireflies" else (1, 0.55, 0.15)
                a = 0.5 + 0.5 * math.sin(t * 3 + ph)
                rg = cairo.RadialGradient(x, y, 0, x, y, sz * 2.2)
                rg.add_color_stop_rgba(0, *col, 0.9 * a)
                rg.add_color_stop_rgba(1, *col, 0)
                ctx.arc(x, y, sz * 2.2, 0, 2 * math.pi)
                ctx.set_source(rg)
                ctx.fill()
            else:   # leaves
                x, y = (x0 + 60 * math.sin(t * 0.8 + ph)) % W, (y0 + 55 * sp * t) % (H + 40) - 20
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(ph + t * sp)
                ctx.scale(1, 0.45)
                ctx.arc(0, 0, sz * 1.4, 0, 2 * math.pi)
                ctx.restore()
                ctx.set_source_rgba(0.2 + 0.1 * (i % 3), 0.55, 0.2, 0.85)
                ctx.fill()

    def cover_amount(self, t):
        if t >= OUTRO_T0:
            return 1.0
        return 1 - ease_in_out(prog(t, OPEN0, OPEN1 - OPEN0))

    def draw_cover(self, ctx, t):
        c = self.cover_amount(t)
        if c <= 0.001:
            return
        breathe = 0.06 * math.sin(t * 1.3)
        for i, (x, y, r, ph) in enumerate(self.cover_bits):
            dx, dy = x - 360, y - 640
            d = math.hypot(dx, dy) + 1e-6
            push = (1 - c) * 900 + (14 + 10 * math.sin(t * 0.9 + ph)) * (1 + breathe)
            px, py = x + dx / d * push, y + dy / d * push
            if self.cover == "clouds":
                shade = 0.82 + 0.12 * ((i * 7) % 5) / 4
                TP.cloud(ctx, px, py, r * 0.62, 0.97 * min(1.0, c * 1.4), (shade, shade + 0.03, min(1, shade + 0.1)))
            else:
                ctx.save()
                ctx.translate(px, py)
                ctx.rotate(math.atan2(dy, dx) + 0.4 * math.sin(ph))
                ctx.move_to(-r, 0)
                ctx.curve_to(-r * 0.4, -r * 0.55, r * 0.5, -r * 0.5, r * 1.1, 0)
                ctx.curve_to(r * 0.5, r * 0.5, -r * 0.4, r * 0.55, -r, 0)
                ctx.close_path()
                g = 0.35 + 0.25 * ((i * 5) % 4) / 3
                ctx.set_source_rgba(0.08, g, 0.15, min(1.0, c * 1.4))
                ctx.fill_preserve()
                ctx.set_source_rgba(0.02, 0.18, 0.06, min(1.0, c * 1.4))
                ctx.set_line_width(4)
                ctx.stroke()
                ctx.move_to(-r * 0.9, 0)
                ctx.line_to(r, 0)
                ctx.set_source_rgba(0.6, 0.85, 0.4, 0.7 * min(1.0, c * 1.4))
                ctx.set_line_width(5)
                ctx.stroke()
                ctx.restore()

    def draw_ring(self, ctx, t, k, v):
        st = self.stops[k]
        T = STOPS_T0 + k * self.D
        u = t - T
        p = pop(t, T + FLY - 0.05, 0.4, 2.2)
        if p <= 0.01:
            return
        x, y = self.to_screen(v, *st["at"])
        col = hex_rgb(RING_COLS[k % len(RING_COLS)])
        fade = 1 - prog(u, self.D - 0.25, 0.25)
        r = RING_R * p * (1 + 0.05 * math.sin(t * 6))
        for j in range(2):   # sonar ripples
            q = ((u - FLY) * 0.8 + j * 0.5) % 1
            ctx.arc(x, y, r * (1 + 1.2 * q), 0, 2 * math.pi)
            ctx.set_source_rgba(*col, 0.5 * (1 - q) * fade)
            ctx.set_line_width(4)
            ctx.stroke()
        ctx.set_dash([10, 10], -t * 40)
        ctx.move_to(360, INFO_Y + 40)
        ctx.line_to(x, y - r - 8)
        ctx.set_source_rgba(1, 1, 1, 0.85 * fade * clamp(p))
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.set_dash([])
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(0, 0, 0, 0.35 * fade)
        ctx.set_line_width(13)
        ctx.stroke()
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(*col, fade)
        ctx.set_line_width(7)
        ctx.stroke()
        ctx.arc(x, y, 7, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, fade)
        ctx.fill()
        if st.get("emoji"):
            C.draw_sprite(ctx, self.S.emoji(st["emoji"], 64), x + r * 0.95, y - r * 0.95, p, fade)

    # ------------------------------------------------------------------ UI
    def label(self, text, color, size=82):
        def mk():
            hi = "#ffffff" if color.lower() == "#ffd60a" else "#ffd60a"
            plain = text.replace("*", "")
            for s in (size, size - 8, size - 16, size - 24):
                if C.pil_font("anton", s).getlength(plain) <= 630:
                    return rich_block(text, s, 640, base=color, hi=hi, stroke=8, shadow=5)
            return rich_block(text, size - 24, 640, base=color, hi=hi, stroke=8, shadow=5)

        return self.S.get(("lab", text, color, size), mk)

    def info(self, text):
        def mk():
            for s in (38, 34, 30):
                im = C.text_block(text, s, font="inter", fill="#ffffff", stroke=6, stroke_fill="#0b1020", max_w=640,
                                  shadow=3)
                if im.height < 120:
                    return im
            return im

        return self.S.get(("info", text), mk)

    def show(self, ctx, spr, x, y, t, t0, alpha=1.0, shake=0):
        p = prog(t, t0, 0.28)
        if p <= 0 or alpha <= 0.01:
            return
        dx, dy = C.shake_offset(t, shake, seed=3)
        C.draw_sprite(ctx, spr, x + dx, y + dy, 0.55 + 0.45 * ease_out_back(p), clamp(p * 4) * alpha)

    def round_pill(self, ctx, t, text, k, t0, alpha=1.0):
        p = pop(t, t0, 0.35)
        if p <= 0.01 or alpha <= 0.01:
            return
        spr = self.S.text(text, 40, fill="#ffffff", stroke=0)
        c1, c2 = PILLS[k % len(PILLS)]
        ctx.save()
        ctx.translate(360, PILL_Y)
        ctx.scale(p, p)
        C.pill(ctx, 0, 0, spr.get_width() + 60, 66, c1, c2, alpha, outline="#ffffff")
        C.draw_sprite(ctx, spr, 0, 2, 1, alpha)
        ctx.restore()

    def hook_line(self, text):
        def mk():
            im = None
            for s in (108, 100, 92, 84, 76):
                im = C.rich_line(list(parse_marked(text)), s, stroke=9, shadow=6)
                if im.width <= 680:
                    break
            return im

        return self.S.get(("hook", text), mk)

    def flash(self, ctx, a):
        if a > 0.003:
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source_rgba(1, 1, 1, min(1.0, a))
            ctx.fill()

    def ui_hook(self, ctx, t):
        h = self.spec["hook"]
        out = prog(t, 2.62, 0.3)
        for line, t0, y in ((h["line1"], 0.12, 196), (h["line2"], 0.42, 318)):
            p = prog(t, t0, 0.22)
            if p <= 0:
                continue
            sc = lerp(2.3, 1.0, ease_out_cubic(p)) * (1 + 0.25 * out)
            C.draw_sprite(ctx, self.hook_line(line), 360, y - 40 * out, sc, clamp(p * 3) * (1 - out))
        p = pop(t, 1.25, 0.35)
        if p > 0.01:
            spr = self.S.rich(((h["pill"], "#ffffff"), ("emoji", h["pill_emoji"])), 44)
            ctx.save()
            ctx.translate(360, 432)
            ctx.scale(p * (1 + 0.04 * math.sin(t * 10)), p)
            C.pill(ctx, 0, 0, spr.get_width() + 64, 78, "#ff4d8d", "#ff8c42", 1 - out, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 2, 1, 1 - out)
            ctx.restore()
        self.flash(ctx, (1 - prog(t, 0.12, 0.16)) * (t >= 0.12) * 0.45 + (1 - prog(t, 0.42, 0.14)) * (t >= 0.42) * 0.3)

    def ui_reveal(self, ctx, t):
        r = self.spec["reveal"]
        a = 1 - prog(t, REVEAL_END - 0.25, 0.25)
        if t < OPEN0 + 1.1:
            self.show(ctx, self.label(r["before"], "#ffffff"), 360, LABEL_Y, t, HOOK_END + 0.05, a)
        else:
            self.show(ctx, self.label(r["after"], "#ffd60a"), 360, LABEL_Y, t, OPEN0 + 1.1, a, shake=3)
        self.flash(ctx, 0.25 * (1 - prog(t, OPEN0 + 0.5, 0.5)) * (t >= OPEN0 + 0.5))

    def ui_stop(self, ctx, t, v):
        n = len(self.stops)
        k = min(n - 1, int((t - STOPS_T0) / self.D))
        T = STOPS_T0 + k * self.D
        st = self.stops[k]
        fade = 1 - prog(t, T + self.D - 0.22, 0.22)
        self.draw_ring(ctx, t, k, v)
        self.round_pill(ctx, t, st.get("pill", f"{k + 1} / {n}"), k, T + 0.05, fade)
        self.show(ctx, self.label(st["label"], "#ffffff"), 360, LABEL_Y, t, T + FLY - 0.05, fade)
        self.show(ctx, self.info(st["info"]), 360, INFO_Y, t, T + FLY + 0.35, fade)

    def ui_twist(self, ctx, t):
        tw = self.spec["twist"]
        if t < TWIST_T0:
            self.show(ctx, self.label(tw.get("wait", "WAIT..."), "#ffffff"), 360, LABEL_Y, t, WAIT_T0 + 0.1,
                      1 - prog(t, TWIST_T0 - 0.15, 0.15), shake=2)
            a = 0.35 * prog(t, WAIT_T0, TWIST_T0 - WAIT_T0)
            rg = cairo.RadialGradient(360, 640, 260, 360, 640, 820)
            rg.add_color_stop_rgba(0, 0, 0, 0, 0)
            rg.add_color_stop_rgba(1, 0.02, 0, 0.06, a)
            ctx.rectangle(0, 0, W, H)
            ctx.set_source(rg)
            ctx.fill()
            return
        u = t - TWIST_T0
        rg = cairo.RadialGradient(360, 760, 260, 360, 760, 860)
        rg.add_color_stop_rgba(0, 0, 0, 0, 0)
        rg.add_color_stop_rgba(1, 0.02, 0, 0.08, 0.4)
        ctx.rectangle(0, 0, W, H)
        ctx.set_source(rg)
        ctx.fill()
        p = pop(t, TWIST_T0 + TW_PLOT, 0.35)
        if p > 0.01:
            C.draw_sprite(ctx, self.S.text(tw["plot"], 92, fill="#ffd60a", stroke=8, shadow=6), 360, 128, p)
        p = pop(t, TWIST_T0 + TW_REVEAL, 0.4)
        if p > 0.01:
            spr = self.S.get(("rev", tw["reveal"]), lambda: rich_block(tw["reveal"], 96, 650, stroke=9, shadow=6))
            C.draw_sprite(ctx, spr, 360, 292, p * (1 + 0.02 * math.sin(u * 6)))
        p = pop(t, TWIST_T0 + TW_SUB, 0.4)
        if p > 0.01:
            segs = ((tw["sub"], "#ffffff"), ("emoji", tw["sub_emoji"]))
            spr = self.S.rich(segs, 56, stroke=6, shadow=4)
            if spr.get_width() > 660:
                spr = self.S.rich(segs, 46, stroke=6, shadow=4)
            C.draw_sprite(ctx, spr, 360, 452, p)
        self.flash(ctx, 0.8 * (1 - prog(u, 0.0, 0.35)))
        dt = u - TW_REVEAL
        if 0 <= dt <= 3.0:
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

    def ui_outro(self, ctx, t):
        o = self.spec["outro"]
        u = t - OUTRO_T0
        out = ease_in_cubic(prog(u, 7.0, 0.6))
        dim = 0.55 * (1 - prog(u, 7.0, 0.6))
        if dim > 0.003:
            ctx.rectangle(0, 0, W, H)
            ctx.set_source_rgba(0.03, 0.01, 0.08, dim)
            ctx.fill()
        if out < 1:
            ctx.save()
            ctx.translate(360, 640)
            ctx.scale(1 - 0.5 * out, 1 - 0.5 * out)
            ctx.translate(-360, -640)
            ctx.push_group()
            p = pop(t, OUTRO_T0 + 0.1, 0.4)
            if p > 0.01:
                spr = self.S.get(("q", o["question"]), lambda: rich_block(o["question"], 84, 640))
                C.draw_sprite(ctx, spr, 360, 236, p)
            picks = o["picks"]
            for i, (em, txt) in enumerate(picks):
                bp_ = pop(t, OUTRO_T0 + 0.9 + 0.22 * i, 0.4, 2.3)
                if bp_ <= 0.01:
                    continue
                x = 228 if i % 2 == 0 else 492
                y = 540 + (i // 2) * 146 + 6 * math.sin(t * 4 + i)
                self.draw_chip(ctx, x, y, em, txt, i, bp_)
            p = pop(t, OUTRO_T0 + 2.0, 0.4)
            if p > 0.01:
                spr = self.S.rich(((o["cta"], "#ffffff"), ("emoji", o["cta_emoji"])), 46)
                ctx.save()
                ctx.translate(360, 842 + 6 * math.sin(t * 6))
                ctx.scale(p, p)
                C.pill(ctx, 0, 0, spr.get_width() + 76, 90, "#ff4d8d", "#ff8c42", 1, "#ffffff")
                C.draw_sprite(ctx, spr, 0, 2)
                ctx.restore()
            p = pop(t, OUTRO_T0 + 3.0, 0.4)
            if p > 0.01:
                spr = self.S.rich(((o["follow"], "#e0ecff"), ("emoji", o["follow_emoji"])), 27, font="inter",
                                  stroke=4, emoji_scale=1.2)
                C.draw_sprite(ctx, spr, 360, 950, p)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(1 - out)
            ctx.restore()
        self.flash(ctx, 0.6 * (1 - prog(u, 0.0, 0.2)))

    def draw_chip(self, ctx, x, y, em, txt, i, sc):
        cols = [("#15803d", "#4ade80"), ("#b91c1c", "#f87171"), ("#1d4ed8", "#60a5fa"), ("#7c3aed", "#c084fc")]
        c1, c2 = cols[i % 4]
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
        e = self.S.emoji(em, 56)
        tx = self.S.text(txt, 44, fill="#ffffff", stroke=5)
        s = min(1.0, 200 / (e.get_width() + 10 + tx.get_width()))
        x0 = -(e.get_width() + 10 + tx.get_width()) * s / 2
        C.draw_sprite(ctx, e, x0 + e.get_width() * s / 2, 0, s)
        C.draw_sprite(ctx, tx, x0 + (e.get_width() + 10 + tx.get_width() / 2) * s, 2, s)
        ctx.restore()

    def shake(self, t):
        amp = 0.0
        for t0, a, d in ((OPEN0 + 0.3, 5, 0.5), (TWIST_T0, 12, 0.6)):
            if t0 <= t < t0 + d:
                amp += a * (1 - prog(t, t0, d))
        if WAIT_T0 <= t < TWIST_T0:
            amp += 2.5 * prog(t, WAIT_T0, 2.0)
        return C.shake_offset(t, amp, seed=5)

    # ------------------------------------------------------------------ dispatch
    def draw(self, ctx, t):
        v = self.view(t)
        sx, sy = self.shake(t)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.draw_picture(ctx, v)
        self.draw_glows(ctx, t, v)
        self.draw_particles(ctx, t)
        self.draw_cover(ctx, t)
        ctx.restore()
        if t < HOOK_END:
            self.ui_hook(ctx, t)
        elif t < STOPS_T0:
            self.ui_reveal(ctx, t)
        elif t < STOPS_END:
            self.ui_stop(ctx, t, v)
        elif t < OUTRO_T0:
            self.ui_twist(ctx, t)
        else:
            self.ui_outro(ctx, t)

    def still_times(self):
        """Frames worth checking: hook, reveal, every stop once it has landed, the twist and the outro."""
        ts = [1.9, 4.0, 6.6] + [round(STOPS_T0 + k * self.D + 2.5, 2) for k in range(len(self.stops))]
        return ts + [43.0, 45.4, 50.0, 54.0, 59.97]

    def scenes(self):
        mid = STOPS_T0 + self.D * (len(self.stops) // 2)
        return [("hook", 0.0, HOOK_END), ("reveal", HOOK_END, STOPS_T0), ("stops1", STOPS_T0, mid),
                ("stops2", mid, STOPS_END), ("twist", STOPS_END, OUTRO_T0), ("outro", OUTRO_T0, DURATION)]

    # ------------------------------------------------------------------ sound
    def build_audio(self, path):
        m = A.Mix(DURATION)
        mus = self.spec.get("music", {})
        bpm, root = mus.get("bpm", 100), mus.get("root", 57)

        def inten(tt):
            if tt < HOOK_END:
                return 0.7
            if tt < STOPS_T0:
                return 0.55 + 0.45 * prog(tt, OPEN0, 1.5)
            if WAIT_T0 <= tt < TWIST_T0 + 0.2:
                return 0.0
            return 0.8 if tt >= OUTRO_T0 else 0.9

        A.music_bed(m, 0.0, DURATION, bpm=bpm, intensity_fn=inten, key_root=root)
        m.add(0.0, A.whoosh(0.5), 0.5)
        m.add(0.12, A.boom(1.2, 62), 0.9)
        m.add(0.42, A.boom(0.9, 75), 0.6)
        m.add(1.25, A.pop_sfx(1.2), 0.5)
        m.add(2.75, A.whoosh(0.4), 0.45)
        # the reveal
        m.add(HOOK_END + 0.05, A.wind(2.2), 0.5)
        m.add(OPEN0, A.whoosh(1.4), 0.75)
        m.add(OPEN0 + 0.4, A.bell([69, 72, 76, 81], 1.6), 0.55)
        for j, n in enumerate((81, 84, 88, 93)):
            m.add(OPEN0 + 0.9 + 0.08 * j, glock(n, 0.6), 0.25)
        m.add(OPEN0 + 1.1, A.boom(1.0, 70), 0.5)
        # the stops
        for k in range(len(self.stops)):
            T = STOPS_T0 + k * self.D
            m.add(T, A.whoosh(FLY), 0.55, pan=-0.3 if k % 2 else 0.3)
            m.add(T + FLY - 0.05, A.pop_sfx(1.0 + 0.04 * k), 0.5)
            m.add(T + FLY - 0.05, glock(76 + 2 * (k % 4), 0.7), 0.35)
            m.add(T + FLY + 0.35, A.tick(1.2), 0.35)
        # wait... then the twist
        m.add(WAIT_T0, A.riser(TWIST_T0 - WAIT_T0), 0.5)
        m.add(WAIT_T0 + 0.6, A.drumroll(TWIST_T0 - WAIT_T0 - 0.6), 0.35)
        m.add(WAIT_T0, A.drone(TWIST_T0 - WAIT_T0 + 0.3, 33), 0.5)
        m.add(TWIST_T0, A.boom(1.8, 45), 1.0)
        m.add(TWIST_T0, A.whoosh(1.2, up=False), 0.7)
        m.add(TWIST_T0 + 0.1, A.wind(2.0), 0.4)
        m.add(TWIST_T0 + TW_PLOT, A.pop_sfx(1.3), 0.4)
        m.add(TWIST_T0 + TW_REVEAL, A.bell([72, 76, 79, 84, 88], 1.8), 0.85)
        m.add(TWIST_T0 + TW_REVEAL, A.clap(), 0.5)
        rr = random.Random(9)
        for j in range(10):
            m.add(TWIST_T0 + TW_REVEAL + 0.05 + j * 0.07, A.pop_sfx(rr.uniform(0.8, 1.8)), 0.12,
                  pan=rr.uniform(-0.8, 0.8))
        m.add(TWIST_T0 + TW_SUB, A.pop_sfx(1.1), 0.4)
        music_box(m, TWIST_T0 + 2.0, [72, 76, 79, 84, 83, 79, 76, 79], step=0.4, gain=0.2)
        m.add(OUTRO_T0 - 1.1, A.riser(1.1), 0.4)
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
