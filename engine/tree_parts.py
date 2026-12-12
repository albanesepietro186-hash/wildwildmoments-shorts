"""Drawing and sound helpers for the 'tree_too_big' template.

A cartoon Christmas tree built from scalloped tiers along a centre line ("spine"), so the same
code draws it lying in a doorway, tilting up, bent over under a ceiling, poking through floors
and grown into a giant; plus a star, string lights, debris bursts and clouds. Sounds are
synthesized (rustling branches, scissor snips, saw strokes, creaks, crunches).
"""
import math
import random

import cairocffi as cairo
import numpy as np

import audio as A
from core import clamp, hex_rgb

OUTLINE = hex_rgb("#1a1030")
NEEDLE = ("#0a4a2f", "#1f9a5a", "#0b5d3b")
LIGHT_COLS = ["#ff4d4d", "#ffd166", "#4ade80", "#60a5fa", "#f472b6"]
TAPER = 0.62


# ----------------------------------------------------------------------------- the tree
def spine(bx, by, L, phi=0.0, ceil=None, R=80.0, droop=0.55, side=-1, wob=0.0, wmax=400.0):
    """Centre line from the base (bx, by) to the tip as [(x, y, a, s)], a = direction in radians from
    straight up (+ leans right). The tree leans by phi; when a ceiling at y=ceil is in the way it bends
    over just under it (towards `side` when upright) and droops. wob adds a springy sway."""
    n = max(24, min(140, int(L / 10)))
    ds = L / n
    Ls = L + 1.0
    if ceil is not None and math.cos(phi) > 0.05:
        margin = 10.0
        for _ in range(3):   # keep the foliage, not just the centre line, under the ceiling
            Ls = max(0.0, (by - (ceil + margin + R * (1 - abs(math.sin(phi))))) / math.cos(phi))
            margin = 10.0 + 0.42 * min(wmax, TAPER * max(0.0, L - Ls))
    sgn = side if abs(phi) < 1e-3 else (1 if phi > 0 else -1)
    a_end = sgn * (math.pi / 2 + droop)
    x, y, a = bx, by, phi
    pts = []
    for i in range(n + 1):
        s = i * ds
        pts.append((x, y, a + wob * (s / L) ** 2, s))
        if s > Ls:
            a = min(a_end, a + ds / R) if sgn > 0 else max(a_end, a - ds / R)
        aa = a + wob * (s / L) ** 2
        x += math.sin(aa) * ds
        y -= math.cos(aa) * ds
    return pts


def at(pts, s):
    ds = pts[1][3] - pts[0][3]
    f = clamp(s / ds, 0, len(pts) - 1.0001)
    k = int(f)
    f -= k
    x0, y0, a0, _ = pts[k]
    x1, y1, a1, _ = pts[k + 1]
    return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, a0 + (a1 - a0) * f


def bent(pts):
    """True when the spine turns by more than ~10 degrees."""
    return abs(pts[-1][2] - pts[0][2]) > 0.18


def tree_width(s, L, wmax):
    return min(wmax, TAPER * (L - s))


def _tier(ctx, hw, th, light, dark):
    ctx.move_to(-hw, 0)
    ctx.curve_to(-hw * 0.55, -th * 0.38, -hw * 0.2, -th * 0.82, 0, -th * 1.15)
    ctx.curve_to(hw * 0.2, -th * 0.82, hw * 0.55, -th * 0.38, hw, 0)
    nb = 4
    for j in range(nb):
        x0 = hw - j * 2 * hw / nb
        x1 = x0 - 2 * hw / nb
        ctx.curve_to(x0 - (x0 - x1) * 0.2, th * 0.17, x1 + (x0 - x1) * 0.2, th * 0.17, x1, 0)
    ctx.close_path()
    g = cairo.LinearGradient(-hw, 0, hw, 0)
    g.add_color_stop_rgb(0, *dark)
    g.add_color_stop_rgb(0.45, *light)
    g.add_color_stop_rgb(1, *dark)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.02, 0.2, 0.12)
    ctx.set_line_width(max(2.5, hw * 0.025))
    ctx.stroke()


def tiers(L, wmax):
    """(s_bottom, half_width, tier_height) from the lowest tier to the top one."""
    th = clamp(0.3 * wmax, 50, 900)
    trunk = clamp(0.06 * L, 14, 0.45 * th)
    out = []
    k = 0
    while True:
        sb = L - th * (1.15 + 0.72 * k)
        if sb < trunk and k > 0:
            break
        sb = max(sb, trunk)
        out.append((sb, 0.5 * max(tree_width(sb, L, wmax), 24), th))
        if sb <= trunk:
            break
        k += 1
    return out[::-1], trunk, th


def draw_tree(ctx, pts, L, wmax, lights=0.0, t=0.0, snow=0.0, alpha=1.0, trunk_col="#6b3e1f"):
    """Draw the whole tree along `pts` (from spine())."""
    if alpha < 0.999:
        ctx.push_group()
    tl, trunk, th = tiers(L, wmax)
    # trunk
    x0, y0, a0 = at(pts, 0)
    x1, y1, a1 = at(pts, trunk + th * 0.3)
    tw = clamp(wmax * 0.13, 16, 420)
    ctx.set_line_cap(cairo.LINE_CAP_BUTT)
    ctx.move_to(x0, y0)
    ctx.line_to(x1, y1)
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(tw + 6)
    ctx.stroke()
    ctx.move_to(x0, y0)
    ctx.line_to(x1, y1)
    ctx.set_source_rgb(*hex_rgb(trunk_col))
    ctx.set_line_width(tw)
    ctx.stroke()
    light, dark = hex_rgb("#1f9a5a"), hex_rgb("#0b5233")
    for i, (sb, hw, h) in enumerate(tl):
        x, y, a = at(pts, sb)
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(a)
        k = 0.9 + 0.1 * ((i * 7) % 3) / 2
        _tier(ctx, hw, h, tuple(c * k for c in light), dark)
        if snow > 0.01:
            for j in range(4):
                cx = -hw * 0.75 + j * hw * 0.5
                ctx.new_sub_path()
                ctx.arc(cx, h * 0.04, hw * 0.13, math.pi, 2 * math.pi)
            ctx.set_source_rgba(1, 1, 1, 0.9 * snow)
            ctx.fill()
        ctx.restore()
    if lights > 0.01:
        draw_lights(ctx, pts, L, tl, lights, t)
    if alpha < 0.999:
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)


def draw_lights(ctx, pts, L, tl, amount, t):
    """String lights draped across each tier; `amount` switches them on from the bottom up."""
    n_t = len(tl)
    for i, (sb, hw, h) in enumerate(tl):
        on = clamp(amount * (n_t + 2) - i)
        if on <= 0:
            continue
        x, y, a = at(pts, sb)
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(a)
        yy = -h * (0.32 + 0.05 * (i % 2))
        p0, p3 = (-hw * 0.8, yy + h * 0.06), (hw * 0.8, yy - h * 0.06)
        ctx.move_to(*p0)
        ctx.curve_to(-hw * 0.3, yy + h * 0.3, hw * 0.3, yy + h * 0.22, *p3)
        ctx.set_source_rgba(0.95, 0.85, 0.4, 0.5 * on)
        ctx.set_line_width(max(2, hw * 0.02))
        ctx.stroke()
        nb = 5
        r = clamp(hw * 0.06, 5, 70)
        for j in range(nb):
            u = (j + 0.5) / nb
            bx = (1 - u) ** 3 * p0[0] + 3 * (1 - u) ** 2 * u * (-hw * 0.3) + 3 * (1 - u) * u ** 2 * (hw * 0.3) + u ** 3 * p3[0]
            by = ((1 - u) ** 3 * p0[1] + 3 * (1 - u) ** 2 * u * (yy + h * 0.3) + 3 * (1 - u) * u ** 2 * (yy + h * 0.22)
                  + u ** 3 * p3[1])
            col = hex_rgb(LIGHT_COLS[(i * 3 + j) % 5])
            tw = 0.6 + 0.4 * math.sin(t * 3.3 + i * 1.7 + j * 2.3)
            rg = cairo.RadialGradient(bx, by, 0, bx, by, r * 3.2)
            rg.add_color_stop_rgba(0, *col, 0.6 * tw * on)
            rg.add_color_stop_rgba(1, *col, 0)
            ctx.arc(bx, by, r * 3.2, 0, 2 * math.pi)
            ctx.set_source(rg)
            ctx.fill()
            ctx.arc(bx, by, r, 0, 2 * math.pi)
            ctx.set_source_rgba(*[min(1, c * 0.5 + 0.5 * tw) for c in col], on)
            ctx.fill()
        ctx.restore()


def star_path(ctx, x, y, r, rot=0.0, inner=0.45):
    for i in range(10):
        a = -math.pi / 2 + rot + i * math.pi / 5
        rr = r if i % 2 == 0 else r * inner
        (ctx.move_to if i == 0 else ctx.line_to)(x + rr * math.cos(a), y + rr * math.sin(a))
    ctx.close_path()


def draw_star(ctx, x, y, r, rot=0.0, glow=0.0, t=0.0):
    if glow > 0.01:
        g = glow * (0.8 + 0.2 * math.sin(t * 5))
        rg = cairo.RadialGradient(x, y, 0, x, y, r * 4)
        rg.add_color_stop_rgba(0, 1, 0.92, 0.45, 0.7 * g)
        rg.add_color_stop_rgba(1, 1, 0.92, 0.45, 0)
        ctx.arc(x, y, r * 4, 0, 2 * math.pi)
        ctx.set_source(rg)
        ctx.fill()
    star_path(ctx, x, y, r, rot)
    g = cairo.LinearGradient(x - r, y - r, x + r, y + r)
    g.add_color_stop_rgb(0, *hex_rgb("#fff3a3"))
    g.add_color_stop_rgb(1, *hex_rgb("#f5b400"))
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(*hex_rgb("#8a5a00"))
    ctx.set_line_width(max(2, r * 0.1))
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()


# ----------------------------------------------------------------------------- particles
class Burst:
    """A deterministic spray of particles: kind 'needle' (short green strokes), 'dust' (soft puffs),
    'chunk' (tumbling rectangles) or 'spark' (twinkles)."""

    def __init__(self, t0, x, y, n, kind, seed, ang=(-math.pi, 0.0), speed=(200, 700), g=1600.0,
                 life=(0.7, 1.4), size=(6, 14), cols=None, floor=None):
        r = random.Random(seed)
        self.t0, self.kind, self.g, self.floor = t0, kind, g, floor
        cols = cols or {"needle": NEEDLE, "dust": ("#e9e2d6", "#cfc6b8", "#f5f0e8"),
                        "chunk": ("#9a3412", "#7c2d12", "#b45309"), "spark": ("#fff7c2", "#ffd166")}[kind]
        self.p = []
        for _ in range(n):
            a = r.uniform(*ang)
            v = r.uniform(*speed)
            self.p.append((x + r.uniform(-12, 12), y + r.uniform(-12, 12), v * math.cos(a), v * math.sin(a),
                           r.uniform(*life), r.uniform(*size), r.choice(cols), r.uniform(-9, 9), r.uniform(0, 6.28)))

    def draw(self, ctx, t):
        tt = t - self.t0
        if tt <= 0:
            return
        for x0, y0, vx, vy, life, sz, col, spin, ph in self.p:
            if tt > life:
                continue
            a = 1 - (tt / life) ** 2
            if self.kind == "dust":
                x = x0 + vx * (1 - math.exp(-tt * 3)) / 3
                y = y0 + vy * (1 - math.exp(-tt * 3)) / 3 + 40 * tt
                r = sz * (1 + 2.2 * tt / life)
                ctx.arc(x, y, r, 0, 2 * math.pi)
                ctx.set_source_rgba(*hex_rgb(col), 0.55 * a)
                ctx.fill()
                continue
            x = x0 + vx * tt
            y = y0 + vy * tt + 0.5 * self.g * tt * tt
            if self.floor is not None and y > self.floor:
                y = self.floor
            if self.kind == "spark":
                from advent_calendar import sparkle
                sparkle(ctx, x, y, sz * (0.6 + 0.4 * math.sin(tt * 20 + ph)), a, hex_rgb(col))
                continue
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(ph + spin * tt)
            if self.kind == "needle":
                ctx.move_to(-sz, 0)
                ctx.line_to(sz, 0)
                ctx.set_source_rgba(*hex_rgb(col), a)
                ctx.set_line_width(max(2.5, sz * 0.3))
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.stroke()
            else:
                ctx.rectangle(-sz, -sz * 0.6, 2 * sz, 1.2 * sz)
                ctx.set_source_rgba(*hex_rgb(col), a)
                ctx.fill_preserve()
                ctx.set_source_rgba(*OUTLINE, 0.6 * a)
                ctx.set_line_width(max(1.5, sz * 0.12))
                ctx.stroke()
            ctx.restore()


CLOUD_PUFFS = ((-1.0, 0.1, 0.55), (-0.45, -0.25, 0.7), (0.25, -0.35, 0.8), (0.9, 0.0, 0.6), (0.2, 0.2, 0.7),
               (-0.6, 0.3, 0.5), (0.7, 0.3, 0.5))


def cloud(ctx, x, y, s, alpha=1.0, col=(1, 1, 1)):
    """A puffy cloud lit from above: a shaded underside, the body, then a soft highlight."""
    if alpha <= 0.01:
        return
    ctx.push_group()
    for k, (oy, sh, rk) in enumerate(((0.1, 0.72, 1.0), (0.0, 1.0, 1.0), (-0.16, 1.08, 0.62))):
        for dx, dy, r in CLOUD_PUFFS:
            ctx.new_sub_path()
            ctx.arc(x + dx * s, y + (dy + oy) * s, r * s * rk, 0, 2 * math.pi)
        ctx.set_source_rgb(*[min(1.0, c * sh) for c in col])
        ctx.fill()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(alpha)


# ----------------------------------------------------------------------------- sounds
def rustle(dur=0.6, seed=3):
    """Branches and needles brushing: crackly band-passed noise."""
    rng = np.random.default_rng(seed)
    t = A.t_arr(dur)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7
    grit = (rng.uniform(0, 1, len(t)) > 0.985) * rng.uniform(-1, 1, len(t))
    x = 0.7 * A.bp(rng.uniform(-1, 1, len(t)), 1800, 7000) + 1.6 * A.hp(grit, 2500)
    return x * env * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t) ** 2)


def snip(dur=0.16):
    t = A.t_arr(dur)
    out = np.zeros_like(t)
    for d, f in ((0.0, 3100), (0.05, 2500)):
        tt = np.clip(t - d, 0, None)
        out += (t >= d) * (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 90) + 0.6 * A.hp(A.noise(dur), 4000) * np.exp(-tt * 120))
    return out * 0.7


def saw_stroke(dur=0.22, up=True):
    t = A.t_arr(dur)
    rasp = A.bp(A.noise(dur), 900, 5200) * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * (60 if up else 52) * t)))
    return rasp * np.sin(np.pi * np.clip(t / dur, 0, 1)) * 0.9


def crunch(dur=0.9):
    """Plaster and roof boards breaking."""
    t = A.t_arr(dur)
    cr = np.zeros_like(t)
    rng = np.random.default_rng(11)
    for _ in range(14):
        d = rng.uniform(0, dur * 0.5)
        tt = np.clip(t - d, 0, None)
        cr += (t >= d) * A.bp(A.noise(dur), rng.uniform(500, 1800), 6000) * np.exp(-tt * rng.uniform(25, 60))
    return 0.6 * cr + A.boom(dur, 80) * 0.8


def groan(dur=1.0, f0=70):
    """Low wooden creak of something growing."""
    t = A.t_arr(dur)
    f = f0 * (1 + 0.5 * t / dur) + 6 * np.sin(2 * np.pi * 5 * t)
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    x = np.sign(np.sin(ph)) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t))
    return A.lp(x, 900) * np.sin(np.pi * np.clip(t / dur, 0, 1)) * 0.6
