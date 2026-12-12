"""'Copy the Monkey' template (60 s, 720x1280).

Hook -> three rounds: a plush monkey flies up and flops into a pose, the players copy it before the
3-2-1 runs out, and whoever gets it wrong is out -> final round with an 'impossible' pose -> plot
twist: the monkey starts copying the last player (it was alive the whole time, and it secretly
moved once in every round) -> comment CTA over the opening scene, so the Short loops.
Texts, poses, who fails and how, and the monkey's secret moves all come from the episode spec.
"""
import math
import random

import cairocffi as cairo
import numpy as np

import audio as A
import core as C
from advent_calendar import boing, glock, rich_block, scratch, sleigh, sparkle
from core import (H, W, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, hex_rgb,
                  lerp, pop, prog)

DURATION = 60.0
HOOK_END = 3.0
ROUND_T0 = [3.0, 13.3, 23.6]
FINAL_T0, TWIST_T0, OUTRO_T0 = 33.9, 45.5, 52.0
# one round (10.3 s; times from its start)
R_TITLE, R_LAUNCH, R_LAND, R_CD, R_FREEZE, R_RES, R_RESET = 0.15, 0.45, 1.75, 2.0, 5.0, 7.1, 9.2
R_MARK0, R_MARK_STEP = 5.55, 0.4   # marks pop left to right
R_SECRET, SECRET_DUR = 5.7, 0.9    # the monkey's secret move, while everyone watches the marks
# the final round (11.6 s)
F_INTRO, F_LAUNCH, F_LAND, F_CD, F_FREEZE, F_WIN = 0.2, 0.8, 2.35, 2.6, 5.6, 6.15
F_WAIT, F_FLIP0, F_FLIP1, F_COPYTXT, F_WAVE = 7.6, 7.85, 8.75, 9.85, 11.05
F_ACT = [(7.0, "victory"), (9.45, "shock"), (10.4, "tpose")]   # the winner...
F_COPY = [(8.95, "victory"), (9.8, "shock"), (10.65, "tpose")]  # ...and the monkey copying them
TW_PLOT, TW_REVEAL, TW_SUB, TW_GIGGLE0, TW_GIGGLE1, TW_ZOOM = 0.15, 0.65, 1.35, 3.0, 4.8, 1.7

PILL_Y, HEAD_Y, TIMER_Y = 150, 262, 374
WALL_Y = 600
CUSH_X, CUSH_Y = 360, 668          # the monkey sits and lands on this line
PX = [148, 360, 572]
PFLOOR, PSCALE = 990, 0.76         # the players' floor line and size
MARK_Y, OUT_Y, HINT_Y = 794, 808, 1052
APEX_Y = 300
OUTLINE = hex_rgb("#1a1030")
PILL_COLORS = [("#ff4d8d", "#ff8c42"), ("#7b5cff", "#ff4d8d"), ("#ff2d2d", "#ff9f1c"), ("#be123c", "#f59e0b")]
CONFETTI = ["#ffd60a", "#ff4d6d", "#3a86ff", "#22c55e", "#ffffff", "#c084fc"]
LIGHT_COLS = ["#ff4d4d", "#ffd166", "#4ade80", "#60a5fa"]
LIGHT_P = [(-30, 22), (220, 92), (500, 92), (750, 22)]
WIN_X0, WIN_Y0, WIN_X1, WIN_Y1 = 40, 412, 196, 572
TREE_X, TREE_BASE, TREE_H, TREE_W = 652, 606, 292, 214

# ----------------------------------------------------------------------------- rig and poses

HUMAN = dict(head_r=44, torso_len=74, torso_w=66, sh_half=24, sh_drop=10, hip_half=15, ua=42, fa=40,
             th=46, sh=44, limb_w=18, hand_r=11, foot_r=12, head_off=40, hat_base=0.74, hat_tip=(0.62, -1.72))
MONKEY = dict(head_r=42, torso_len=58, torso_w=56, sh_half=20, sh_drop=8, hip_half=12, ua=40, fa=40,
              th=32, sh=30, limb_w=14, hand_r=10, foot_r=11, head_off=32, hat_base=0.6, hat_tip=(-0.75, -1.85))
KEYS = ("rot", "lean", "tilt", "la", "le", "ra", "re", "ll", "lk", "rl", "rk")


def P(**kw):
    """A pose: whole-body rotation, torso lean, head tilt, then arm and leg angles in degrees.
    Limb angles are 'outward raise': 0 hangs down, 90 is straight out to that side, 180 is up;
    the elbow/knee angle bends further the same way (negative folds back in)."""
    p = dict.fromkeys(KEYS, 0.0)
    p.update(kw)
    return p


POSES = {
    "idle": P(la=12, le=8, ra=12, re=8, ll=6, lk=-2, rl=6, rk=-2),
    "stand": P(la=16, le=10, ra=16, re=10, ll=8, rl=8),
    "victory": P(la=150, le=14, ra=150, re=14, ll=12, rl=12),
    "shock": P(la=120, le=110, ra=120, re=110, ll=7, rl=7, tilt=-4),
    "tpose": P(la=92, le=4, ra=92, re=4, ll=10, rl=10),
    "plush_sit": P(tilt=8, la=26, le=-16, ra=26, re=-16, ll=74, lk=14, rl=74, rk=14),
    "sad_sit": P(lean=6, tilt=20, la=14, le=-6, ra=14, re=-6, ll=78, lk=62, rl=78, rk=62),
    "star": P(la=125, le=10, ra=125, re=10, ll=35, rl=35),
    # poses the monkey can land in
    "splits_sit": P(tilt=10, la=132, le=16, ra=132, re=16, ll=88, lk=2, rl=88, rk=2),
    "side_flop": P(rot=90, tilt=60, la=140, le=50, ra=60, re=-40, ll=40, lk=-80, rl=-10, rk=30),
    "headstand": P(rot=180, la=140, le=40, ra=140, re=40, ll=30, rl=30),
    "one_hand": P(rot=135, tilt=-45, la=95, le=10, ra=135, re=0, ll=90, rl=90),
    "star_flop": P(rot=90, tilt=-8, la=120, le=10, ra=130, re=-10, ll=30, lk=10, rl=40, rk=-10),
    "frog_sit": P(tilt=-6, la=30, le=40, ra=30, re=40, ll=60, lk=95, rl=60, rk=95),
}
LANDING_POSES = ("splits_sit", "side_flop", "headstand", "one_hand", "star_flop", "frog_sit")


def mirror(p):
    return dict(rot=-p["rot"], lean=-p["lean"], tilt=-p["tilt"], la=p["ra"], le=p["re"], ra=p["la"],
                re=p["le"], ll=p["rl"], lk=p["rk"], rl=p["ll"], rk=p["lk"])


def mix(a, b, k):
    return {key: a[key] + (b[key] - a[key]) * k for key in KEYS}


def shifted(p, **d):
    q = dict(p)
    for k, v in d.items():
        q[k] += v
    return q


def secret_pose(base, kind, t):
    """The monkey's secret moves, relative to whatever pose it is in."""
    if kind == "giggle":    # paws over its mouth
        return shifted(dict(base, la=118, le=150, ra=118, re=150), tilt=6 * math.sin(t * 18))
    if kind == "peek":      # paws over its eyes
        return dict(base, la=140, le=138, ra=140, re=138)
    # wave: raise the paw that points up on screen, whichever way up the monkey is
    upside = 90 < (base["rot"] % 360) < 270
    if upside:
        return dict(base, ra=28, re=-20 + 32 * math.sin(t * 15))
    return dict(base, ra=150, re=25 + 32 * math.sin(t * 15))


SECRET_FACE = {"giggle": "🙊", "peek": "🙈", "wave": "🐵"}


def rv(v, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def va(a, b):
    return (a[0] + b[0], a[1] + b[1])


def vm(a, k):
    return (a[0] * k, a[1] * k)


def solve(p, R):
    """Forward kinematics with the pelvis at the origin (y down)."""
    B = p["rot"]
    T = B + p["lean"]
    up, rt, rtb = rv((0, -1), T), rv((1, 0), T), rv((1, 0), B)
    neck = vm(up, R["torso_len"])
    sb = va(neck, vm(up, -R["sh_drop"]))
    S = {"T": T, "up": up, "tilt": p["tilt"], "neck": neck, "tc": vm(up, R["torso_len"] * 0.5)}
    S["sL"], S["sR"] = va(sb, vm(rt, -R["sh_half"])), va(sb, vm(rt, R["sh_half"]))
    S["pL"], S["pR"] = vm(rtb, -R["hip_half"]), vm(rtb, R["hip_half"])
    S["head"] = va(neck, vm(rv((0, -1), T + p["tilt"]), R["head_off"]))

    def limb(base, a1, a2, l1, l2):
        j = va(base, vm(rv((0, 1), a1), l1))
        return j, va(j, vm(rv((0, 1), a2), l2))

    S["eL"], S["hL"] = limb(S["sL"], T + p["la"], T + p["la"] + p["le"], R["ua"], R["fa"])
    S["eR"], S["hR"] = limb(S["sR"], T - p["ra"], T - p["ra"] - p["re"], R["ua"], R["fa"])
    S["kL"], S["fL"] = limb(S["pL"], B + p["ll"], B + p["ll"] + p["lk"], R["th"], R["sh"])
    S["kR"], S["fR"] = limb(S["pR"], B - p["rl"], B - p["rl"] - p["rk"], R["th"], R["sh"])
    return S


def head_pt(S, local):
    return va(S["head"], rv(local, S["T"] + S["tilt"]))


def torso_pt(S, local):
    return va(S["tc"], rv(local, S["T"]))


def circles(S, R, monkey=False):
    tw = R["torso_w"]
    hl = (R["torso_len"] + tw * 0.3) / 2 - tw / 2
    r = R["head_r"]
    out = [(va(S["tc"], vm(S["up"], hl)), tw / 2), (va(S["tc"], vm(S["up"], -hl)), tw / 2),
           (S["head"], r * 0.9),
           (head_pt(S, (0, -r * (R["hat_base"] + 0.4))), r * 0.4),
           (head_pt(S, (R["hat_tip"][0] * r, R["hat_tip"][1] * r)), r * 0.2)]
    for k in ("eL", "eR", "kL", "kR"):
        out.append((S[k], R["limb_w"] / 2))
    for k in ("hL", "hR"):
        out.append((S[k], R["hand_r"]))
    for k in ("fL", "fR"):
        out.append((S[k], R["foot_r"]))
    if monkey:
        h = R["torso_len"] + tw * 0.3
        out.append((torso_pt(S, (tw * 1.05, h * 0.25)), tw * 0.3))
    return out


def bounds(S, R, monkey=False):
    cs = circles(S, R, monkey)
    return (min(c[0][0] - c[1] for c in cs), min(c[0][1] - c[1] for c in cs),
            max(c[0][0] + c[1] for c in cs), max(c[0][1] + c[1] for c in cs))


# ----------------------------------------------------------------------------- drawing helpers

def _path(ctx, pts):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)


def stroke2(ctx, pts, w, col, ow=6):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    _path(ctx, pts)
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(w + ow)
    ctx.stroke()
    _path(ctx, pts)
    ctx.set_source_rgb(*hex_rgb(col))
    ctx.set_line_width(w)
    ctx.stroke()


def dot(ctx, c, r, col, ow=3.0):
    ctx.new_sub_path()
    ctx.arc(c[0], c[1], r, 0, 2 * math.pi)
    ctx.set_source_rgb(*hex_rgb(col))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(ow)
    ctx.stroke()


def shade(col, k):
    return tuple(clamp(c * k) for c in hex_rgb(col))


def parse_marked(text, base="#ffffff", hi="#ffd60a"):
    segs, on = [], False
    for part in text.split("*"):
        if part:
            segs.append((part, hi if on else base))
        on = not on
    return tuple(segs)


def bezier(p, u):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p
    a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
    return a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3


# ----------------------------------------------------------------------------- sound

def stab(midis, dur=0.2):
    """A short brassy chord stab: detuned saws through a low-pass."""
    t = A.t_arr(dur)
    x = sum(A.saw(A.note_hz(m) * d, t) for m in midis for d in (0.996, 1.004))
    x = A.lp(x, 2600) / (2 * len(midis))
    return x * np.minimum(1, t / 0.006) * np.exp(-t * 13)


def plop(dur=0.35):
    """Soft landing of a plush toy."""
    t = A.t_arr(dur)
    f = 150 * np.exp(-t * 9) + 55
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    return np.sin(ph) * np.exp(-t * 14) + 0.5 * A.lp(A.noise(dur), 900) * np.exp(-t * 30)


def party_bed(mix_, t0, t1, bpm=124, intensity_fn=None, root=53):
    """Original upbeat holiday-party loop (I - vi - IV - V): four-on-the-floor kick, tresillo bass,
    off-beat chord stabs, shaker and sleigh bells."""
    beat = 60.0 / bpm
    chords = [(0, (0, 4, 7)), (9, (0, 3, 7)), (5, (0, 4, 7)), (7, (0, 4, 7))]
    k, cl, ht = A.kick(), A.clap(), A.hat()
    bells = [sleigh(0.14) for _ in range(4)]
    stabs = {i: stab([root + 12 + off + x for x in tones]) for i, (off, tones) in enumerate(chords)}
    t, step = t0, 0
    while t < t1 - 1e-6:
        lvl = intensity_fn(t) if intensity_fn else 1.0
        s16 = step % 16
        ci = (step // 16) % 4
        off, tones = chords[ci]
        r = root + off
        if lvl > 0:
            if s16 % 4 == 0:
                mix_.add(t, k, 0.82 * lvl, bus="music")
            if s16 in (4, 12):
                mix_.add(t, cl, 0.45 * lvl, bus="music")
            mix_.add(t, ht, (0.2 if s16 % 4 == 2 else 0.09) * lvl, pan=0.3, bus="music")
            if s16 % 2 == 0 and lvl > 0.5:
                mix_.add(t, bells[(step // 2) % 4], (0.45 if s16 % 4 == 2 else 0.22) * lvl, pan=-0.25,
                         bus="music")
            if s16 in (0, 6, 12):
                mix_.add(t, A.bass_note(r - 24, beat * 1.2), 0.42 * lvl, bus="music")
            elif s16 == 14:
                mix_.add(t, A.bass_note(r - 17, beat * 0.5), 0.3 * lvl, bus="music")
            if s16 in (2, 10) or (s16 == 15 and ci == 3):
                mix_.add(t, stabs[ci], 0.34 * lvl, pan=0.15, bus="music")
            if lvl > 0.6 and (step // 16) % 2 == 1 and s16 in (0, 3, 6, 8, 11, 14):
                n = r + 24 + tones[(s16 // 3) % 3]
                mix_.add(t, glock(n, 0.4), 0.1 * lvl, pan=-0.3, bus="music")
        t += beat / 4
        step += 1


def music_box(mix_, t0, notes, step=0.42, gain=0.3):
    """A slow, slightly eerie music-box line with an echo."""
    for i, n in enumerate(notes):
        for d, g in ((0.0, 1.0), (0.21, 0.35), (0.42, 0.15)):
            mix_.add(t0 + i * step + d, glock(n, 0.9), gain * g, pan=0.2 * math.sin(i), bus="sfx")


# ----------------------------------------------------------------------------- template

class CopyTheMonkey:
    def __init__(self, spec):
        self.spec = spec
        self.S = C.Sprites()
        self.players = spec["players"]
        assert len(self.players) == 3, "copy_the_monkey needs 3 players"
        self.rounds = spec["rounds"]
        assert len(self.rounds) == 3, "copy_the_monkey needs 3 rounds before the final"
        self.final = spec["final"]
        for r in self.rounds + [self.final]:
            assert r["pose"] in POSES, f"unknown pose {r['pose']}"
        # who is still in at the start of each round, and how each player fails
        alive = [0, 1, 2]
        self.alive_at, self.fail = [], []
        for r in self.rounds:
            self.alive_at.append(list(alive))
            fails = {int(f["player"]): f for f in r.get("fails", [])}
            for i, f in fails.items():
                assert i in alive and f["how"] in ("mirror", "topple", "late")
            self.fail.append(fails)
            alive = [i for i in alive if i not in fails]
        assert len(alive) == 1, "exactly one player must reach the final"
        self.winner = alive[0]
        self.out_round = {}
        for ri, fails in enumerate(self.fail):
            for i in fails:
                self.out_round[i] = ri
        rnd = random.Random(spec.get("seed", 7))
        self.sway = [rnd.choice((-1, 1)) * rnd.uniform(25, 60) for _ in range(4)]
        self.spins = [rnd.choice((-1, 1)) for _ in range(4)]
        self.delays = [[rnd.uniform(0.05, 0.55) for _ in range(3)] for _ in range(4)]
        self.bg = self._room()
        self.snow = [(rnd.uniform(WIN_X0, WIN_X1), rnd.uniform(WIN_Y0, WIN_Y1), rnd.uniform(14, 34),
                      rnd.uniform(1.4, 3.2), rnd.uniform(4, 12), rnd.uniform(0, 6.28)) for _ in range(22)]
        self.bulbs = [bezier(LIGHT_P, (i + 0.5) / 12) for i in range(12)]
        self.dust = [(rnd.uniform(-1, 1), rnd.uniform(0.3, 1.0), rnd.uniform(10, 22)) for _ in range(12)]
        self.confetti = [(rnd.uniform(20, 700), rnd.uniform(-420, -20), rnd.uniform(-90, 90),
                          rnd.uniform(160, 420), rnd.uniform(-9, 9), rnd.choice(CONFETTI), rnd.uniform(7, 12),
                          rnd.uniform(0, 6.28)) for _ in range(110)]
        self.twinkles = [(rnd.uniform(-0.38, 0.38), rnd.uniform(0.15, 0.92), rnd.uniform(0, 6.28)) for _ in range(9)]
        # where the monkey's bounding box sits in each landing pose (for the flight path)
        self.mk_center = {k: self._monkey_center(POSES[k]) for k in POSES}

    # ------------------------------------------------------------------ static room
    def _room(self):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surf)
        g = cairo.LinearGradient(0, 0, 0, WALL_Y)
        g.add_color_stop_rgb(0, *hex_rgb("#160f38"))
        g.add_color_stop_rgb(0.6, *hex_rgb("#2c1f5e"))
        g.add_color_stop_rgb(1, *hex_rgb("#43307a"))
        c.rectangle(0, 0, W, WALL_Y)
        c.set_source(g)
        c.fill()
        for x in range(30, W, 60):
            c.rectangle(x, 0, 14, WALL_Y)
        c.set_source_rgba(1, 1, 1, 0.025)
        c.fill()
        # window with a snowy night outside
        c.save()
        C.rounded_rect(c, WIN_X0 - 12, WIN_Y0 - 12, WIN_X1 - WIN_X0 + 24, WIN_Y1 - WIN_Y0 + 24, 10)
        c.set_source_rgb(*hex_rgb("#f1e3c6"))
        c.fill()
        c.rectangle(WIN_X0, WIN_Y0, WIN_X1 - WIN_X0, WIN_Y1 - WIN_Y0)
        sg = cairo.LinearGradient(0, WIN_Y0, 0, WIN_Y1)
        sg.add_color_stop_rgb(0, *hex_rgb("#0a1636"))
        sg.add_color_stop_rgb(1, *hex_rgb("#23407a"))
        c.set_source(sg)
        c.fill()
        c.arc(WIN_X1 - 38, WIN_Y0 + 36, 16, 0, 2 * math.pi)
        c.set_source_rgba(1, 0.97, 0.85, 0.9)
        c.fill()
        c.move_to(WIN_X0, WIN_Y1)
        for k in range(7):
            x = WIN_X0 + (k + 1) * (WIN_X1 - WIN_X0) / 7
            c.curve_to(x - 14, WIN_Y1 - 30 - 8 * (k % 2), x - 8, WIN_Y1 - 30, x, WIN_Y1 - 22 - 6 * (k % 3))
        c.line_to(WIN_X1, WIN_Y1)
        c.close_path()
        c.set_source_rgb(*hex_rgb("#dbe7f7"))
        c.fill()
        c.restore()
        c.rectangle((WIN_X0 + WIN_X1) / 2 - 4, WIN_Y0, 8, WIN_Y1 - WIN_Y0)
        c.rectangle(WIN_X0, (WIN_Y0 + WIN_Y1) / 2 - 4, WIN_X1 - WIN_X0, 8)
        c.set_source_rgb(*hex_rgb("#f1e3c6"))
        c.fill()
        C.rounded_rect(c, WIN_X0 - 22, WIN_Y1 + 8, WIN_X1 - WIN_X0 + 44, 14, 5)
        c.set_source_rgb(*hex_rgb("#d8c7a4"))
        c.fill()
        # floor: wooden planks in perspective
        fg = cairo.LinearGradient(0, WALL_Y, 0, H)
        fg.add_color_stop_rgb(0, *hex_rgb("#8a5530"))
        fg.add_color_stop_rgb(0.45, *hex_rgb("#6a3d20"))
        fg.add_color_stop_rgb(1, *hex_rgb("#3d2111"))
        c.rectangle(0, WALL_Y, W, H - WALL_Y)
        c.set_source(fg)
        c.fill()
        c.save()
        c.rectangle(0, WALL_Y, W, H - WALL_Y)
        c.clip()
        for k in range(-12, 13):
            c.move_to(360 + k * 30, WALL_Y)
            c.line_to(360 + k * 150, H)
        c.set_source_rgba(0, 0, 0, 0.18)
        c.set_line_width(2)
        c.stroke()
        for j in range(1, 14):
            y = WALL_Y + (j ** 1.85) * 4.6
            c.move_to(0, y)
            c.line_to(W, y)
        c.set_source_rgba(0, 0, 0, 0.1)
        c.stroke()
        c.restore()
        c.rectangle(0, WALL_Y - 14, W, 16)
        c.set_source_rgb(*hex_rgb("#22163f"))
        c.fill()
        c.rectangle(0, WALL_Y - 16, W, 3)
        c.set_source_rgba(1, 1, 1, 0.12)
        c.fill()
        self._tree(c)
        # rug under the players
        for rx, ry, col in ((340, 86, "#7a1424"), (318, 74, "#b3263a"), (282, 60, "#8f1b2d")):
            c.save()
            c.translate(360, PFLOOR + 6)
            c.scale(1, ry / rx)
            c.arc(0, 0, rx, 0, 2 * math.pi)
            c.restore()
            c.set_source_rgb(*hex_rgb(col))
            c.fill()
        c.save()
        c.translate(360, PFLOOR + 6)
        c.scale(1, 67 / 300)
        c.arc(0, 0, 300, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(1, 0.92, 0.75, 0.55)
        c.set_line_width(3)
        c.set_dash([10, 9])
        c.stroke()
        c.set_dash([])
        self._cushion(c)
        # warm spotlight on the monkey's cushion, then a vignette
        rg = cairo.RadialGradient(CUSH_X, CUSH_Y - 120, 20, CUSH_X, CUSH_Y - 120, 520)
        rg.add_color_stop_rgba(0, 1, 0.85, 0.55, 0.26)
        rg.add_color_stop_rgba(0.5, 1, 0.7, 0.45, 0.08)
        rg.add_color_stop_rgba(1, 1, 0.6, 0.4, 0)
        c.rectangle(0, 0, W, H)
        c.set_source(rg)
        c.fill()
        vg = cairo.RadialGradient(360, 640, 330, 360, 640, 900)
        vg.add_color_stop_rgba(0, 0, 0, 0, 0)
        vg.add_color_stop_rgba(1, 0, 0, 0, 0.55)
        c.rectangle(0, 0, W, H)
        c.set_source(vg)
        c.fill()
        return surf

    def _tree(self, c):
        x, yb, h, w = TREE_X, TREE_BASE, TREE_H, TREE_W
        c.rectangle(x - 15, yb - 34, 30, 34)
        c.set_source_rgb(*hex_rgb("#5b3417"))
        c.fill()
        C.rounded_rect(c, x - 40, yb - 22, 80, 26, 6)
        c.set_source_rgb(*hex_rgb("#b91c1c"))
        c.fill()
        for k in range(4):
            ty = yb - 30 - k * h * 0.2
            tw = w * (1 - k * 0.21)
            c.move_to(x - tw / 2, ty)
            c.curve_to(x - tw / 4, ty + 14, x + tw / 4, ty + 14, x + tw / 2, ty)
            c.line_to(x, ty - h * 0.38)
            c.close_path()
            g = cairo.LinearGradient(x - tw / 2, 0, x + tw / 2, 0)
            g.add_color_stop_rgb(0, *hex_rgb("#0f5132"))
            g.add_color_stop_rgb(0.5, *hex_rgb("#1d8a4e"))
            g.add_color_stop_rgb(1, *hex_rgb("#0b3d26"))
            c.set_source(g)
            c.fill()
        for k in range(3):
            ty = yb - 70 - k * h * 0.2
            tw = w * (0.8 - k * 0.2)
            c.move_to(x - tw / 2, ty - 10)
            c.curve_to(x - tw / 6, ty + 16, x + tw / 6, ty - 4, x + tw / 2, ty - 30)
        c.set_source_rgba(1, 0.84, 0.3, 0.85)
        c.set_line_width(4)
        c.stroke()
        orn = [(-0.3, 0.2, "#ef4444"), (0.25, 0.25, "#facc15"), (-0.05, 0.42, "#60a5fa"), (0.3, 0.5, "#ef4444"),
               (-0.32, 0.62, "#facc15"), (0.12, 0.7, "#f472b6"), (-0.15, 0.85, "#ef4444"), (0.36, 0.88, "#60a5fa")]
        for ox, oy, col in orn:
            yy = yb - 30 - h * (1 - oy) * 0.8
            xx = x + ox * w * (0.35 + 0.65 * oy)
            c.arc(xx, yy, 9, 0, 2 * math.pi)
            c.set_source_rgb(*hex_rgb(col))
            c.fill()
            c.arc(xx - 3, yy - 3, 3, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.7)
            c.fill()
        sy = yb - 30 - h * 0.6 - h * 0.38 + 6
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            r = 26 if i % 2 == 0 else 11
            pts.append((x + r * math.cos(a), sy + r * math.sin(a)))
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.close_path()
        c.set_source_rgb(*hex_rgb("#ffd60a"))
        c.fill_preserve()
        c.set_source_rgb(*hex_rgb("#a16207"))
        c.set_line_width(2)
        c.stroke()
        self.tree_top = (x, sy)

    def _cushion(self, c):
        cx, cy, rx, ry, side = CUSH_X, CUSH_Y - 6, 152, 36, 44
        c.save()
        c.translate(cx, cy + side + 10)
        c.scale(1, 0.22)
        c.arc(0, 0, rx + 26, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(0, 0, 0, 0.32)
        c.fill()
        c.move_to(cx - rx, cy)
        c.line_to(cx - rx, cy + side)
        c.save()
        c.translate(cx, cy + side)
        c.scale(1, ry / rx)
        c.arc_negative(0, 0, rx, math.pi, 0)
        c.restore()
        c.line_to(cx + rx, cy)
        c.close_path()
        g = cairo.LinearGradient(cx - rx, 0, cx + rx, 0)
        g.add_color_stop_rgb(0, *hex_rgb("#7a1220"))
        g.add_color_stop_rgb(0.45, *hex_rgb("#c2283c"))
        g.add_color_stop_rgb(1, *hex_rgb("#6b0f1c"))
        c.set_source(g)
        c.fill()
        for k in range(15):
            a = math.pi * (k + 0.5) / 15
            x = cx - rx * math.cos(a)
            y = cy + side + ry * math.sin(a)
            c.arc(x, y + 6, 6, 0, 2 * math.pi)
            c.set_source_rgb(*hex_rgb("#f5c400"))
            c.fill()
        c.save()
        c.translate(cx, cy)
        c.scale(1, ry / rx)
        c.arc(0, 0, rx, 0, 2 * math.pi)
        c.restore()
        tg = cairo.RadialGradient(cx - 40, cy - 12, 10, cx, cy, rx)
        tg.add_color_stop_rgb(0, *hex_rgb("#f2546a"))
        tg.add_color_stop_rgb(1, *hex_rgb("#a81c30"))
        c.set_source(tg)
        c.fill()
        c.save()
        c.translate(cx, cy)
        c.scale(1, ry / rx)
        c.arc(0, 0, rx - 3, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(1, 0.85, 0.3, 0.8)
        c.set_line_width(3)
        c.stroke()

    # ------------------------------------------------------------------ dynamic scenery
    def draw_lights(self, ctx, t):
        ctx.move_to(*LIGHT_P[0])
        ctx.curve_to(*LIGHT_P[1], *LIGHT_P[2], *LIGHT_P[3])
        ctx.set_source_rgba(0.04, 0.07, 0.05, 0.9)
        ctx.set_line_width(3)
        ctx.stroke()
        for i, (x, y) in enumerate(self.bulbs):
            col = hex_rgb(LIGHT_COLS[i % 4])
            tw = 0.55 + 0.45 * math.sin(t * 2.6 + i * 1.7)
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

    def draw_window_snow(self, ctx, t):
        ctx.save()
        ctx.rectangle(WIN_X0, WIN_Y0, WIN_X1 - WIN_X0, WIN_Y1 - WIN_Y0 - 22)
        ctx.clip()
        hgt = WIN_Y1 - WIN_Y0
        for x0, y0, v, r, amp, ph in self.snow:
            y = WIN_Y0 + (y0 - WIN_Y0 + v * t) % hgt
            x = x0 + amp * math.sin(t * 0.9 + ph)
            ctx.new_sub_path()
            ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.85)
        ctx.fill()
        ctx.restore()

    def draw_tree_twinkle(self, ctx, t):
        for i, (ox, oy, ph) in enumerate(self.twinkles):
            tw = 0.5 + 0.5 * math.sin(t * 3.1 + ph)
            x = TREE_X + ox * TREE_W * (0.35 + 0.65 * oy)
            y = TREE_BASE - 30 - TREE_H * (1 - oy) * 0.8
            sparkle(ctx, x, y, 4 + 5 * tw, 0.3 + 0.6 * tw)
        x, y = self.tree_top
        rg = cairo.RadialGradient(x, y, 0, x, y, 46)
        rg.add_color_stop_rgba(0, 1, 0.9, 0.4, 0.35 + 0.15 * math.sin(t * 4))
        rg.add_color_stop_rgba(1, 1, 0.9, 0.4, 0)
        ctx.arc(x, y, 46, 0, 2 * math.pi)
        ctx.set_source(rg)
        ctx.fill()

    def scenery(self, ctx, t):
        ctx.set_source_surface(self.bg, 0, 0)
        ctx.paint()
        self.draw_window_snow(ctx, t)
        self.draw_tree_twinkle(ctx, t)
        self.draw_lights(ctx, t)

    # ------------------------------------------------------------------ characters
    def _monkey_center(self, pose):
        S = solve(pose, MONKEY)
        x0, y0, x1, y1 = bounds(S, MONKEY, True)
        return CUSH_X, CUSH_Y - (y1 - y0) / 2

    def draw_rig(self, ctx, pose, R, look, face, ax, scale, floor=None, cy=None, squash=0.0,
                 alpha=1.0, zoom=1.0, shadow=True):
        """Draw a character. With floor set it stands on that line (centred on ax); otherwise its
        bounding box is centred on (ax, cy) (in the air)."""
        monkey = look["kind"] == "monkey"
        S = solve(pose, R)
        x0, y0, x1, y1 = bounds(S, R, monkey)
        ox = ax - scale * (x0 + x1) / 2
        if floor is not None:
            oy = floor - scale * y1
            by = floor
        else:
            oy = cy - scale * (y0 + y1) / 2
            by = cy + scale * (y1 - y0) / 2
        if shadow and floor is not None:
            ctx.save()
            ctx.translate(ax, floor + 3)
            ctx.scale(1, 0.16)
            ctx.arc(0, 0, scale * (x1 - x0) * 0.42 + 20, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(0, 0, 0, 0.3 * alpha)
            ctx.fill()
        ctx.save()
        if squash:
            ctx.translate(ax, by)
            ctx.scale(1 + 0.32 * squash, 1 - 0.3 * squash)
            ctx.translate(-ax, -by)
        ctx.translate(ox, oy)
        ctx.scale(scale, scale)
        if alpha < 0.999:
            ctx.push_group()
        if monkey:
            self._monkey_parts(ctx, S, R, look, face, scale * zoom)
        else:
            self._human_parts(ctx, S, R, look, face, scale * zoom)
        if alpha < 0.999:
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(alpha)
        ctx.restore()

    def _face(self, ctx, S, R, face, eff):
        q = max(0.3, round(eff * 20) / 20)
        px = int(round(2 * R["head_r"] * 1.08 * q))
        spr = self.S.emoji(face, px)
        C.draw_sprite(ctx, spr, S["head"][0], S["head"][1], 1 / q, rot=math.radians(S["T"] + S["tilt"]))

    def _torso(self, ctx, S, R, col, deco):
        w = R["torso_w"]
        h = R["torso_len"] + w * 0.3
        ctx.save()
        ctx.translate(*S["tc"])
        ctx.rotate(math.radians(S["T"]))
        C.rounded_rect(ctx, -w / 2, -h / 2, w, h, w * 0.45)
        path = ctx.copy_path()
        g = cairo.LinearGradient(-w / 2, -h / 2, w / 2, h / 2)
        g.add_color_stop_rgb(0, *shade(col, 1.15))
        g.add_color_stop_rgb(1, *shade(col, 0.78))
        ctx.set_source(g)
        ctx.fill()
        ctx.save()
        ctx.append_path(path)
        ctx.clip()
        deco(ctx, w, h)
        ctx.restore()
        ctx.append_path(path)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.restore()

    def _human_parts(self, ctx, S, R, look, face, eff):
        lw = R["limb_w"]
        for k, f in (("L", "fL"), ("R", "fR")):
            stroke2(ctx, [S["p" + k], S["k" + k], S[f]], lw, look["pants"])
        for f in ("fL", "fR"):
            dot(ctx, S[f], R["foot_r"], "#3b2416")

        def sweater(c, w, h):
            y = -h * 0.06
            c.move_to(-w, y)
            n = 8
            for i in range(n + 1):
                c.line_to(-w + i * (2 * w / n), y + (-7 if i % 2 else 7))
            c.set_source_rgba(1, 1, 1, 0.9)
            c.set_line_width(6)
            c.stroke()
            for i in range(-2, 3):
                c.arc(i * w * 0.22, h * 0.24, 3.2, 0, 2 * math.pi)
                c.set_source_rgba(1, 1, 1, 0.75)
                c.fill()
            c.rectangle(-w, h / 2 - 9, 2 * w, 9)
            c.set_source_rgba(0, 0, 0, 0.22)
            c.fill()

        self._torso(ctx, S, R, look["body"], sweater)
        for k, hd in (("L", "hL"), ("R", "hR")):
            stroke2(ctx, [S["s" + k], S["e" + k], S[hd]], lw, look["body"])
        for hd in ("hL", "hR"):
            dot(ctx, S[hd], R["hand_r"], "#f8fafc")
        self._face(ctx, S, R, face, eff)
        self._santa_hat(ctx, S, R)

    def _santa_hat(self, ctx, S, R):
        r = R["head_r"]
        yb = -r * R["hat_base"]
        tx, ty = R["hat_tip"][0] * r, R["hat_tip"][1] * r
        ctx.save()
        ctx.translate(*S["head"])
        ctx.rotate(math.radians(S["T"] + S["tilt"]))
        ctx.move_to(-r * 0.78, yb)
        ctx.curve_to(-r * 0.62, yb - r * 0.9, tx - r * 0.55, ty - r * 0.25, tx, ty)
        ctx.curve_to(r * 0.45, yb - r * 0.62, r * 0.66, yb - r * 0.3, r * 0.78, yb)
        ctx.close_path()
        g = cairo.LinearGradient(-r, yb - r, r, yb)
        g.add_color_stop_rgb(0, *hex_rgb("#ef233c"))
        g.add_color_stop_rgb(1, *hex_rgb("#a4161a"))
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(4)
        ctx.stroke()
        C.rounded_rect(ctx, -r * 0.9, yb - r * 0.17, r * 1.8, r * 0.36, r * 0.17)
        ctx.set_source_rgb(*hex_rgb("#f8fafc"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3.5)
        ctx.stroke()
        dot(ctx, (tx, ty), r * 0.2, "#f8fafc", 3.5)
        ctx.restore()

    def _monkey_parts(self, ctx, S, R, look, face, eff):
        lw = R["limb_w"]
        fur, tan = look["body"], look["tan"]
        w = R["torso_w"]
        h = R["torso_len"] + w * 0.3
        ctx.save()
        ctx.translate(*S["tc"])
        ctx.rotate(math.radians(S["T"]))
        ctx.move_to(w * 0.25, h * 0.42)
        ctx.curve_to(w * 1.0, h * 0.75, w * 1.4, h * 0.2, w * 1.08, -h * 0.12)
        ctx.curve_to(w * 0.9, -h * 0.4, w * 0.6, -h * 0.2, w * 0.78, -h * 0.04)
        path = ctx.copy_path()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(15)
        ctx.stroke()
        ctx.append_path(path)
        ctx.set_source_rgb(*hex_rgb(fur))
        ctx.set_line_width(9)
        ctx.stroke()
        ctx.restore()
        for k, f in (("L", "fL"), ("R", "fR")):
            stroke2(ctx, [S["p" + k], S["k" + k], S[f]], lw, fur)
        for f in ("fL", "fR"):
            dot(ctx, S[f], R["foot_r"], tan)

        def belly(c, w_, h_):
            c.save()
            c.translate(0, h_ * 0.08)
            c.scale(1, 1.25)
            c.arc(0, 0, w_ * 0.32, 0, 2 * math.pi)
            c.restore()
            c.set_source_rgb(*hex_rgb(tan))
            c.fill()

        self._torso(ctx, S, R, fur, belly)
        for k, hd in (("L", "hL"), ("R", "hR")):
            stroke2(ctx, [S["s" + k], S["e" + k], S[hd]], lw, fur)
        for hd in ("hL", "hR"):
            dot(ctx, S[hd], R["hand_r"], tan)
        self._face(ctx, S, R, face, eff)
        r = R["head_r"]
        yb = -r * R["hat_base"]
        tx, ty = R["hat_tip"][0] * r, R["hat_tip"][1] * r
        ctx.save()
        ctx.translate(*S["head"])
        ctx.rotate(math.radians(S["T"] + S["tilt"]))
        ctx.move_to(-r * 0.6, yb)
        ctx.curve_to(-r * 0.5, yb - r * 0.75, tx + r * 0.35, ty + r * 0.2, tx, ty)
        ctx.curve_to(-r * 0.05, yb - r * 1.0, r * 0.42, yb - r * 0.55, r * 0.6, yb)
        ctx.close_path()
        g = cairo.LinearGradient(-r, yb - r, r, yb)
        g.add_color_stop_rgb(0, *hex_rgb("#22c55e"))
        g.add_color_stop_rgb(1, *hex_rgb("#15803d"))
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(4)
        ctx.stroke()
        C.rounded_rect(ctx, -r * 0.68, yb - r * 0.14, r * 1.36, r * 0.28, r * 0.14)
        ctx.set_source_rgb(*hex_rgb("#dc2626"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        dot(ctx, (tx, ty), r * 0.17, "#facc15", 3)
        ctx.restore()

    # ------------------------------------------------------------------ timeline: who is where
    def segment(self, t):
        if t < HOOK_END:
            return "hook", None, t
        for ri in range(3):
            end = ROUND_T0[ri + 1] if ri < 2 else FINAL_T0
            if t < end:
                return "round", ri, t - ROUND_T0[ri]
        if t < TWIST_T0:
            return "final", 3, t - FINAL_T0
        if t < OUTRO_T0:
            return "twist", None, t - TWIST_T0
        return "outro", None, t - OUTRO_T0

    def pose_of(self, ri):
        return POSES[(self.rounds[ri] if ri < 3 else self.final)["pose"]]

    def monkey_state(self, t):
        """(pose, face, air-centre or None, squash)"""
        seg, ri, lt = self.segment(t)
        if seg == "hook" or seg == "outro":
            return POSES["plush_sit"], "🐵", None, 0.0
        if seg == "twist":
            base = secret_pose(POSES["stand"], "wave", t)
            if TW_GIGGLE0 <= lt < TW_GIGGLE1:
                k = prog(lt, TW_GIGGLE0, 0.18) * (1 - prog(lt, TW_GIGGLE1 - 0.18, 0.18))
                return mix(base, secret_pose(POSES["stand"], "giggle", t), k), "🙊", None, 0.0
            return base, "🐵", None, 0.0
        final = seg == "final"
        launch, land = (F_LAUNCH, F_LAND) if final else (R_LAUNCH, R_LAND)
        prev = POSES["plush_sit"] if ri == 0 else self.pose_of(ri - 1)
        target = self.pose_of(ri)
        if lt < launch:
            sq = 0.6 * prog(lt, launch - 0.18, 0.18)
            return prev, "🐵", None, sq
        if lt < land:
            p = (lt - launch) / (land - launch)
            sx, sy = self.mk_center[(self.rounds[ri - 1]["pose"] if ri else "plush_sit")]
            ex, ey = self.mk_center[target_name(self, ri)]
            apex = APEX_Y - (60 if final else 0)
            hgt = min(sy, ey) - apex
            x = lerp(sx, ex, p) + self.sway[ri] * math.sin(math.pi * p)
            y = lerp(sy, ey, p) - 4 * hgt * p * (1 - p)
            spins = (2 if final else 1) * self.spins[ri]
            flail = shifted(POSES["star"], la=40 * math.sin(lt * 19), ra=40 * math.sin(lt * 17 + 1),
                            ll=30 * math.sin(lt * 15 + 2), rl=30 * math.sin(lt * 21), le=30 * math.sin(lt * 13))
            pose = mix(mix(prev, flail, ease_out_cubic(clamp(p * 4))), target, ease_in_cubic(p))
            pose["rot"] = lerp(prev["rot"], target["rot"] + 360 * spins, p)
            return pose, "🐵", (x, y), 0.0
        sq = 0.9 * (1 - prog(lt, land, 0.3)) if lt < land + 0.3 else 0.0
        if not final:
            kind = self.rounds[ri].get("secret")
            ts = R_SECRET + self.rounds[ri].get("secret_at", 0.0)
            if kind and ts <= lt < ts + SECRET_DUR:
                k = prog(lt, ts, 0.14) * (1 - prog(lt, ts + SECRET_DUR - 0.14, 0.14))
                face = SECRET_FACE[kind] if k > 0.5 else "🐵"
                return mix(target, secret_pose(target, kind, t), k), face, None, sq
            return target, "🐵", None, sq
        # final: it holds the impossible pose, then gets up on its own and starts copying
        if lt < F_FLIP0:
            return target, "🐵", None, sq
        if lt < F_FLIP1:
            k = ease_in_out(prog(lt, F_FLIP0, F_FLIP1 - F_FLIP0))
            return mix(target, POSES["stand"], k), "🐵", None, 0.0
        pose = POSES["stand"]
        for tc, name in F_COPY:
            if lt >= tc:
                pose = mix(pose, POSES[name], ease_out_back(prog(lt, tc, 0.22), 1.4))
        if lt >= F_WAVE:
            k = prog(lt, F_WAVE, 0.25)
            pose = mix(pose, secret_pose(POSES["stand"], "wave", t), k)
        return pose, "🐵", None, 0.0

    def player_state(self, i, t):
        """(pose, face, x offset, alpha-like 'out' flag)"""
        seg, ri, lt = self.segment(t)
        idle = shifted(POSES["idle"], tilt=3 * math.sin(t * 2.2 + i), la=4 * math.sin(t * 2.2 + i),
                       ra=4 * math.sin(t * 2.2 + i + 1))
        if seg in ("hook", "outro"):
            return idle, "😐", 0.0, False
        out_r = self.out_round.get(i)
        sad = shifted(POSES["sad_sit"], tilt=3 * math.sin(t * 1.7 + i))
        if seg in ("final", "twist") or (seg == "round" and out_r is not None and ri > out_r):
            if out_r is not None:
                face = "😬"
                if seg == "round" and ri == out_r + 1 and lt < 2.5:
                    face = "😭"
                if (seg == "final" and lt >= F_COPYTXT) or seg == "twist":
                    face = "😱"
                elif seg == "final" and lt >= F_WIN:
                    face = "😳"
                return sad, face, 0.0, True
        if seg == "twist":
            return shifted(POSES["shock"], tilt=4 * math.sin(t * 9)), "😱", 0.0, False
        final = seg == "final"
        target = self.pose_of(ri)
        how = None if final else (self.fail[ri].get(i) or {}).get("how")
        if how == "mirror":
            target = mirror(target)
        cd = F_CD if final else R_CD
        land = F_LAND if final else R_LAND
        start = cd + (2.35 if how == "late" else self.delays[ri][i])
        dur = 1.25 if final else 0.85
        face = "😐"
        if lt >= land - 0.25:
            face = "😳"
        if lt >= start:
            face = "😬"
        p = prog(lt, start, dur)
        k = ease_out_back(p, 1.25)
        pose = mix(idle, target, k)
        if 0 < p < 1:
            fl = 1 - p
            pose = shifted(pose, la=45 * math.sin(lt * 21 + i) * fl, ra=45 * math.sin(lt * 19 + i) * fl,
                           ll=25 * math.sin(lt * 17 + i) * fl, rl=25 * math.sin(lt * 23 + i) * fl)
        if final:
            return self._final_player(i, t, lt, pose, face)
        xoff = 0.0
        if how == "topple":
            wob = 3 + 11 * prog(lt, start + dur, R_FREEZE - start - dur)
            if lt < R_FREEZE + 0.2:
                pose = shifted(pose, rot=wob * math.sin(lt * 13 + i) * prog(lt, start + dur - 0.2, 0.3))
            else:
                q = ease_in_cubic(prog(lt, R_FREEZE + 0.2, 0.42))
                side = 1 if PX[i] >= 360 else -1
                pose = shifted(pose, rot=side * 95 * q)
                xoff = -side * 30 * q   # tips over in place, nudged inward, away from the buttons
                if q > 0.95:
                    face = "😵"
        elif lt >= start + dur:
            pose = shifted(pose, tilt=2 * math.sin(lt * 5 + i))
        mark_t = self.mark_time(ri, i)
        if lt >= mark_t:
            face = "😎" if how is None else ("😵" if how == "topple" else "😭")
        if lt >= R_RESET:
            k2 = ease_in_out(prog(lt, R_RESET, 0.5))
            dest = idle if how is None else sad
            pose = mix(pose, dest, k2)
            xoff *= 1 - k2
            if how is None and lt >= R_RESET + 0.3:
                face = "😐"
        return pose, face, xoff, False

    def _final_player(self, i, t, lt, pose, face):
        if lt < F_FREEZE + 0.3:
            env = 1 - prog(lt, F_FREEZE - 0.5, 0.8)
            near = 18 * math.exp(-((lt - 4.3) / 0.25) ** 2) - 14 * math.exp(-((lt - 3.5) / 0.22) ** 2)
            pose = shifted(pose, rot=(16 * math.sin(lt * 6.5) + near) * env * prog(lt, F_CD + 0.6, 0.4))
        if lt >= F_WIN:
            face = "🤩"
        cur = pose
        for ta, name in F_ACT:
            if lt >= ta:
                cur = mix(cur, POSES[name], ease_out_back(prog(lt, ta, 0.3), 1.3))
        if lt >= F_ACT[1][0]:
            face = "😳"
        if lt >= F_ACT[2][0]:
            face = "😱"
        return cur, face, 0.0, False

    def mark_time(self, ri, i):
        alive = self.alive_at[ri]
        return R_MARK0 + R_MARK_STEP * alive.index(i)

    # ------------------------------------------------------------------ drawing the cast
    def draw_monkey(self, ctx, t, zoom=1.0):
        pose, face, air, sq = self.monkey_state(t)
        look = {"kind": "monkey", "body": "#b08858", "tan": "#f5c68a"}
        bounce = 0.0
        seg, _, lt = self.segment(t)
        if seg == "twist" and TW_GIGGLE0 <= lt < TW_GIGGLE1:
            bounce = -abs(math.sin((lt - TW_GIGGLE0) * 9)) * 14
        if air is None:
            self.draw_rig(ctx, pose, MONKEY, look, face, CUSH_X, 1.0, floor=CUSH_Y + bounce, squash=sq, zoom=zoom)
        else:
            self.draw_rig(ctx, pose, MONKEY, look, face, air[0], 1.0, cy=air[1], zoom=zoom, shadow=False)
        self.draw_dust(ctx, t)

    def draw_dust(self, ctx, t):
        seg, ri, lt = self.segment(t)
        if seg not in ("round", "final"):
            return
        land = F_LAND if seg == "final" else R_LAND
        dt = lt - land
        if dt < 0 or dt > 0.7:
            return
        a = 1 - prog(dt, 0.2, 0.5)
        for dx, dy, r in self.dust:
            x = CUSH_X + dx * (60 + 160 * ease_out_cubic(prog(dt, 0, 0.6)))
            y = CUSH_Y - 6 - dy * 40 * ease_out_cubic(prog(dt, 0, 0.6))
            ctx.arc(x, y, r * (0.6 + dt), 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.95, 0.9, 0.45 * a)
            ctx.fill()

    def draw_players(self, ctx, t, zoom=1.0):
        for i, pl in enumerate(self.players):
            pose, face, xoff, out = self.player_state(i, t)
            look = {"kind": "human", "body": pl["color"], "pants": "#2b2d42"}
            self.draw_rig(ctx, pose, HUMAN, look, face, PX[i] + xoff, PSCALE, floor=PFLOOR, zoom=zoom)
            if out:
                self.out_tag(ctx, t, i)

    def out_tag(self, ctx, t, i):
        seg, ri, lt = self.segment(t)
        out_r = self.out_round[i]
        if seg == "round" and ri == out_r:
            return
        spr = self.S.text("OUT", 30, fill="#ffffff", stroke=0)
        ctx.save()
        ctx.translate(PX[i], OUT_Y)
        C.pill(ctx, 0, 0, spr.get_width() + 30, 40, "#52525b", "#27272a", 0.92, "#ffffff")
        C.draw_sprite(ctx, spr, 0, 1)
        ctx.restore()

    def draw_marks(self, ctx, t):
        seg, ri, lt = self.segment(t)
        if seg == "round":
            fade = 1 - prog(lt, R_RESET - 0.1, 0.3)
            for i in self.alive_at[ri]:
                tm = self.mark_time(ri, i)
                if lt < tm or fade <= 0:
                    continue
                f = self.fail[ri].get(i)
                sp = prog(lt, tm, 0.22)
                sc = lerp(2.3, 1.0, ease_out_cubic(sp))
                al = clamp(sp * 3) * fade
                (C.x_mark if f else C.check_mark)(ctx, PX[i], MARK_Y, 30 * sc, "#ef4444" if f else "#22c55e", al)
                if f and f.get("label"):
                    p = pop(lt, tm + 0.15, 0.3)
                    spr = self.S.text(f["label"], 32, fill="#fca5a5", stroke=5)
                    hw = spr.get_width() / 2
                    x = clamp(PX[i], 14 + hw, 626 - hw)   # keep clear of the Shorts buttons
                    C.draw_sprite(ctx, spr, x, MARK_Y + 48, p, fade)
        elif seg == "final" and lt >= F_WIN:
            sp = prog(lt, F_WIN, 0.22)
            fade = 1 - prog(lt, F_WAIT, 0.3)
            if fade > 0:
                C.check_mark(ctx, PX[self.winner], MARK_Y, 30 * lerp(2.3, 1.0, ease_out_cubic(sp)), "#22c55e",
                             clamp(sp * 3) * fade)

    def draw_confetti(self, ctx, t):
        for t0 in self.confetti_times():
            dt = t - t0
            if dt < 0 or dt > 3.0:
                continue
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

    def confetti_times(self):
        out = [ROUND_T0[ri] + R_RES for ri in range(3) if not self.fail[ri]]
        out.append(FINAL_T0 + F_WIN)
        return out

    # ------------------------------------------------------------------ UI
    def label(self, text, color, size=82):
        key = ("lab", text, color, size)

        def mk():
            hi = "#ffffff" if color.lower() == "#ffd60a" else "#ffd60a"
            plain = text.replace("*", "")
            for s in (size, size - 8, size - 16):
                if C.pil_font("anton", s).getlength(plain) <= 630:
                    return rich_block(text, s, 640, base=color, hi=hi, stroke=8, shadow=5)
            return rich_block(text, size - 6, 640, base=color, hi=hi, stroke=8, shadow=5)

        return self.S.get(key, mk)

    def head(self, ctx, t, items, alpha=1.0):
        cur = None
        for it in items:
            if t >= it[0]:
                cur = it
        if cur is None or alpha <= 0.01:
            return
        t0, text, color = cur[:3]
        shake = cur[3] if len(cur) > 3 else 0
        p = prog(t, t0, 0.28)
        s = 0.55 + 0.45 * ease_out_back(p)
        dx, dy = C.shake_offset(t, shake, seed=3)
        spr = self.label(text, color)
        C.draw_sprite(ctx, spr, 360 + dx, HEAD_Y + dy, s, clamp(p * 4) * alpha)

    def round_pill(self, ctx, t, text, ci, t0, alpha=1.0):
        p = pop(t, t0, 0.35)
        if p <= 0 or alpha <= 0.01:
            return
        spr = self.S.text(text, 40, fill="#ffffff", stroke=0)
        w = spr.get_width() + 60
        ctx.save()
        ctx.translate(360, PILL_Y)
        ctx.scale(p, p)
        c1, c2 = PILL_COLORS[ci]
        C.pill(ctx, 0, 0, w, 66, c1, c2, alpha, outline="#ffffff")
        C.draw_sprite(ctx, spr, 0, 2, 1, alpha)
        ctx.restore()

    def timer(self, ctx, t, t_cd):
        tr = t - t_cd
        if tr < 0 or tr >= 3.0:
            return
        sec = int(tr)
        frac = tr - sec
        n = 3 - sec
        col = ["#ff4757", "#ff9f1c", "#ffd60a"][n - 1]
        beat = 1 + 0.07 * math.exp(-frac * 6)
        ctx.save()
        ctx.translate(360, TIMER_Y)
        ctx.scale(beat, beat)
        ctx.arc(0, 0, 54, 0, 2 * math.pi)
        ctx.set_source_rgba(0, 0, 0, 0.45)
        ctx.fill()
        ctx.arc(0, 0, 50, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.18)
        ctx.set_line_width(9)
        ctx.stroke()
        ctx.arc(0, 0, 50, -math.pi / 2, -math.pi / 2 + 2 * math.pi * (1 - frac))
        ctx.set_source_rgb(*hex_rgb(col))
        ctx.set_line_width(9)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()
        spr = self.S.text(str(n), 70, fill="#ffffff", stroke=6)
        C.draw_sprite(ctx, spr, 0, 2, 0.7 + 0.3 * ease_out_back(prog(frac, 0, 0.25)))
        ctx.restore()

    def hint(self, ctx, t, t_cd, text, emoji):
        a = prog(t, t_cd, 0.25) * (1 - prog(t, t_cd + 2.9, 0.25))
        if a <= 0:
            return
        spr = self.S.rich(((text, "#fff7e6"), ("emoji", emoji)), 36, font="inter", stroke=5,
                          stroke_fill="#1a1030", emoji_scale=1.2)
        C.draw_sprite(ctx, spr, 360, HINT_Y, 0.9 + 0.1 * ease_out_back(prog(t, t_cd, 0.3)), a)

    def flash(self, ctx, a):
        if a > 0.003:
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source_rgba(1, 1, 1, a)
            ctx.fill()

    def shake(self, t):
        seg, ri, lt = self.segment(t)
        amp = 0.0
        if seg in ("round", "final"):
            land = F_LAND if seg == "final" else R_LAND
            if lt >= land:
                amp += (16 if seg == "final" else 9) * (1 - prog(lt, land, 0.35))
            fr = F_FREEZE if seg == "final" else R_FREEZE
            if lt >= fr:
                amp += 5 * (1 - prog(lt, fr, 0.3))
            if seg == "round":
                for i, f in self.fail[ri].items():
                    if f["how"] == "topple" and lt >= R_FREEZE + 0.6:
                        amp += 12 * (1 - prog(lt, R_FREEZE + 0.6, 0.45))
        if seg == "twist":
            amp += 10 * (1 - prog(lt, 0.0, 0.5))
        return C.shake_offset(t, amp, seed=5)

    # ------------------------------------------------------------------ scenes
    def scene_hook(self, ctx, t):
        h = self.spec["hook"]
        amp = 14 * (1 - prog(t, 0.12, 0.3)) * (t >= 0.12) + 9 * (1 - prog(t, 0.42, 0.3)) * (t >= 0.42)
        sx, sy = C.shake_offset(t, amp, seed=1)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.scenery(ctx, t)
        self.draw_monkey(ctx, t)
        self.draw_players(ctx, t)
        out = prog(t, 2.62, 0.3)
        for line, t0, y in ((h["line1"], 0.12, 196), (h["line2"], 0.42, 318)):
            p = prog(t, t0, 0.22)
            if p <= 0:
                continue
            spr = self.S.rich(parse_marked(line), 108, stroke=9, shadow=6)
            if spr.get_width() > 690:
                spr = self.S.rich(parse_marked(line), 92, stroke=9, shadow=6)
            sc = lerp(2.3, 1.0, ease_out_cubic(p)) * (1 + 0.25 * out)
            C.draw_sprite(ctx, spr, 360, y - 40 * out, sc, clamp(p * 3) * (1 - out))
        p = pop(t, 1.25, 0.35)
        if p > 0:
            spr = self.S.rich(((h["pill"], "#ffffff"), ("emoji", h["pill_emoji"])), 44)
            ctx.save()
            ctx.translate(360, 432)
            ctx.scale(p * (1 + 0.04 * math.sin(t * 10)), p)
            C.pill(ctx, 0, 0, spr.get_width() + 64, 78, "#ff4d8d", "#ff8c42", 1 - out, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 2, 1, 1 - out)
            ctx.restore()
        ctx.restore()
        self.flash(ctx, (1 - prog(t, 0.12, 0.16)) * (t >= 0.12) * 0.45 + (1 - prog(t, 0.42, 0.14)) * (t >= 0.42) * 0.3)

    def scene_round(self, ctx, t, ri):
        r = self.rounds[ri]
        t0 = ROUND_T0[ri]
        lt = t - t0
        sx, sy = self.shake(t)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.scenery(ctx, t)
        self.draw_monkey(ctx, t)
        self.draw_players(ctx, t)
        self.draw_marks(ctx, t)
        self.draw_confetti(ctx, t)
        ctx.restore()
        fails = self.fail[ri]
        if fails:
            col = self.players[next(iter(fails))]["color"]
            res_col = "#" + "".join(f"{int(clamp(c * 1.25) * 255):02x}" for c in hex_rgb(col))
        else:
            res_col = "#4ade80"
        items = [(t0 + R_TITLE, r.get("title", "TOSS IT!"), "#ffffff"),
                 (t0 + R_LAND, r.get("headline", "COPY IT!"), "#ffd60a"),
                 (t0 + R_FREEZE, r.get("freeze", "FREEZE!"), "#ff4757", 6),
                 (t0 + R_RES, r["result"], res_col, 5 if fails else 0)]
        ui = 1 - prog(lt, R_RESET + 0.4, 0.3)
        self.round_pill(ctx, t, r["pill"], ri, t0 + 0.05, ui)
        self.head(ctx, t, items, ui)
        self.timer(ctx, t, t0 + R_CD)
        self.hint(ctx, t, t0 + R_CD, self.spec.get("hint", "TRY IT TOO "), self.spec.get("hint_emoji", "🤸"))
        self.flash(ctx, 0.35 * (1 - prog(lt, R_LAND, 0.18)) * (lt >= R_LAND))

    def scene_final(self, ctx, t):
        f = self.final
        lt = t - FINAL_T0
        sx, sy = self.shake(t)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        self.scenery(ctx, t)
        dk = 0.38 * prog(lt, F_WAIT, 1.0)
        self.draw_monkey(ctx, t)
        self.draw_players(ctx, t)
        self.draw_marks(ctx, t)
        self.draw_confetti(ctx, t)
        if dk > 0:
            rg = cairo.RadialGradient(CUSH_X, CUSH_Y - 100, 120, CUSH_X, CUSH_Y - 100, 760)
            rg.add_color_stop_rgba(0, 0, 0, 0, 0)
            rg.add_color_stop_rgba(1, 0.02, 0, 0.06, dk * 1.6)
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source(rg)
            ctx.fill()
        ctx.restore()
        items = [(FINAL_T0 + F_INTRO, f.get("intro", "ONE LEFT..."), "#ffffff"),
                 (FINAL_T0 + F_LAND, f["headline"], "#ffffff", 4),
                 (FINAL_T0 + F_FREEZE, f.get("freeze", "FREEZE!"), "#ff4757", 6),
                 (FINAL_T0 + F_WIN, f["win"], "#4ade80"),
                 (FINAL_T0 + F_WAIT, f["wait"], "#ffffff"),
                 (FINAL_T0 + F_COPYTXT, f["copying"], "#ffd60a", 6)]
        ui = 1 - prog(lt, F_WAIT - 0.25, 0.25)
        self.round_pill(ctx, t, f["pill"], 3, FINAL_T0 + 0.05, ui)
        self.head(ctx, t, items)
        self.timer(ctx, t, FINAL_T0 + F_CD)
        self.hint(ctx, t, FINAL_T0 + F_CD, f.get("hint", "NO WAY... "), f.get("hint_emoji", "😬"))
        self.flash(ctx, 0.5 * (1 - prog(lt, F_LAND, 0.2)) * (lt >= F_LAND))

    def scene_twist(self, ctx, t):
        tw = self.spec["twist"]
        lt = t - TWIST_T0
        z = 1 + (TW_ZOOM - 1) * ease_in_out(prog(lt, 0.0, 0.9))
        sx, sy = self.shake(t)
        fx, fy = CUSH_X, CUSH_Y - 100
        ty = lerp(fy, 730, ease_in_out(prog(lt, 0.0, 0.9)))
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        ctx.translate(360, ty)
        ctx.scale(z, z)
        ctx.translate(-fx, -fy)
        self.scenery(ctx, t)
        self.draw_monkey(ctx, t, zoom=z)
        self.draw_players(ctx, t, zoom=z)
        ctx.restore()
        rg = cairo.RadialGradient(360, 730, 200, 360, 730, 820)
        rg.add_color_stop_rgba(0, 0, 0, 0, 0)
        rg.add_color_stop_rgba(1, 0.03, 0, 0.08, 0.7)
        ctx.rectangle(0, 0, W, H)
        ctx.set_source(rg)
        ctx.fill()
        p = pop(t, TWIST_T0 + TW_PLOT, 0.35)
        if p > 0:
            spr = self.S.text(tw["plot"], 92, fill="#ffd60a", stroke=8, shadow=6)
            C.draw_sprite(ctx, spr, 360, 128, p)
        p = pop(t, TWIST_T0 + TW_REVEAL, 0.4)
        if p > 0:
            spr = self.S.get(("rev", tw["reveal"]), lambda: rich_block(tw["reveal"], 96, 650, stroke=9, shadow=6))
            C.draw_sprite(ctx, spr, 360, 292, p * (1 + 0.02 * math.sin(lt * 6)))
        p = pop(t, TWIST_T0 + TW_SUB, 0.4)
        if p > 0:
            spr = self.S.rich(((tw["sub"], "#ffffff"), ("emoji", tw["sub_emoji"])), 56, stroke=6, shadow=4)
            C.draw_sprite(ctx, spr, 360, 452, p)
        self.flash(ctx, 0.6 * (1 - prog(lt, 0.0, 0.25)))

    def scene_outro(self, ctx, t):
        o = self.spec["outro"]
        lt = t - OUTRO_T0
        out = ease_in_cubic(prog(lt, 7.0, 0.6))
        self.scenery(ctx, t)
        self.draw_monkey(ctx, t)
        self.draw_players(ctx, t)
        dim = 0.55 * (1 - prog(lt, 7.0, 0.6))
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
            if p > 0:
                spr = self.S.get(("q", o["question"]), lambda: rich_block(o["question"], 84, 640))
                C.draw_sprite(ctx, spr, 360, 236, p)
            for i, (em, txt) in enumerate(o["picks"]):
                bp_ = pop(t, OUTRO_T0 + 0.9 + 0.22 * i, 0.4, 2.3)
                if bp_ <= 0:
                    continue
                x = 228 if i % 2 == 0 else 492
                y = 520 + (i // 2) * 146 + 6 * math.sin(t * 4 + i)
                self.draw_chip(ctx, x, y, em, txt, i, bp_)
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
        self.flash(ctx, 0.6 * (1 - prog(lt, 0.0, 0.2)))

    def draw_chip(self, ctx, x, y, em, txt, i, sc):
        cols = [("#15803d", "#4ade80"), ("#1d4ed8", "#60a5fa"), ("#be123c", "#ff4d79"), ("#7c3aed", "#c084fc")]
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
        e = self.S.emoji(em, 60)
        tx = self.S.text(txt, 44, fill="#ffffff", stroke=5)
        gap = 10
        x0 = -(e.get_width() + gap + tx.get_width()) / 2
        C.draw_sprite(ctx, e, x0 + e.get_width() / 2, 0)
        C.draw_sprite(ctx, tx, x0 + e.get_width() + gap + tx.get_width() / 2, 2)
        ctx.restore()

    # ------------------------------------------------------------------ dispatch
    def draw(self, ctx, t):
        seg, ri, lt = self.segment(t)
        if seg == "hook":
            self.scene_hook(ctx, t)
        elif seg == "round":
            self.scene_round(ctx, t, ri)
        elif seg == "final":
            self.scene_final(ctx, t)
        elif seg == "twist":
            self.scene_twist(ctx, t)
        else:
            self.scene_outro(ctx, t)

    def scenes(self):
        cuts = [0.0, HOOK_END] + ROUND_T0[1:] + [FINAL_T0, TWIST_T0, OUTRO_T0, DURATION]
        names = ["hook", "round1", "round2", "round3", "final", "twist", "outro"]
        return list(zip(names, cuts[:-1], cuts[1:]))

    # ------------------------------------------------------------------ sound
    def build_audio(self, path):
        m = A.Mix(DURATION)
        cds = [(ROUND_T0[ri] + R_CD, ROUND_T0[ri] + R_CD + 3) for ri in range(3)] + [(FINAL_T0 + F_CD, FINAL_T0 + F_CD + 3)]
        cut = FINAL_T0 + F_WAIT

        def inten(tt):
            if tt < HOOK_END:
                return 0.75
            if any(a <= tt < b for a, b in cds):
                return 0.5
            return 0.85 if tt >= OUTRO_T0 else 1.0

        party_bed(m, 0.0, cut, intensity_fn=inten)
        party_bed(m, OUTRO_T0, DURATION, intensity_fn=inten)
        # hook
        m.add(0.0, A.whoosh(0.5), 0.5)
        m.add(0.12, A.boom(1.2, 62), 0.9)
        m.add(0.12, sleigh(0.3), 0.45)
        m.add(0.42, A.boom(0.9, 75), 0.6)
        m.add(1.25, A.pop_sfx(1.2), 0.5)
        m.add(2.75, A.whoosh(0.4), 0.45)
        for ri in range(4):
            final = ri == 3
            t0 = FINAL_T0 if final else ROUND_T0[ri]
            launch, land, cd, fr = (F_LAUNCH, F_LAND, F_CD, F_FREEZE) if final else (R_LAUNCH, R_LAND, R_CD, R_FREEZE)
            m.add(t0 + 0.05, A.pop_sfx(1.0), 0.45)
            m.add(t0 + 0.02, A.whoosh(0.35), 0.35)
            if final:
                m.add(t0 + 0.05, A.boom(1.6, 48), 0.85)
            m.add(t0 + launch - 0.05, boing(0.5), 0.55)
            m.add(t0 + launch, A.whoosh(land - launch), 0.5)
            m.add(t0 + land, plop(), 0.9)
            m.add(t0 + land, A.boom(0.7, 70 if not final else 52), 0.6 if not final else 0.9)
            m.add(t0 + land + 0.03, A.bell([79, 83, 86], 0.8), 0.35)
            for k in range(3):
                m.add(t0 + cd + k, A.tick(1 + 0.12 * k), 0.7)
            if final:
                m.add(t0 + cd + 0.2, A.drumroll(2.8), 0.5)
            m.add(t0 + fr, A.boom(0.6, 95), 0.5)
            m.add(t0 + fr, A.clap(), 0.5)
            if not final:
                for i in self.alive_at[ri]:
                    m.add(t0 + cd + self.delays[ri][i], A.whoosh(0.4), 0.22, pan=(PX[i] - 360) / 300)
                    tm = t0 + self.mark_time(ri, i)
                    f = self.fail[ri].get(i)
                    pan = (PX[i] - 360) / 300
                    if f:
                        m.add(tm, A.buzzer(0.45), 0.3, pan=pan)
                        if f["how"] == "mirror":
                            m.add(tm + 0.05, scratch(0.4), 0.55, pan=pan)
                    else:
                        m.add(tm, A.bell([84, 88], 0.6), 0.45, pan=pan)
                    if f and f["how"] == "topple":
                        m.add(t0 + fr + 0.2, A.creak(0.4), 0.35, pan=pan)
                        m.add(t0 + fr + 0.6, A.crash(1.4), 0.75, pan=pan)
                        m.add(t0 + fr + 0.6, sleigh(0.3), 0.4, pan=pan)
                if self.fail[ri]:
                    m.add(t0 + R_RES, A.sad_trombone(2.0), 0.55)
                else:
                    m.add(t0 + R_RES, A.bell([72, 76, 79, 84, 88], 1.6), 0.8)
                    rr = random.Random(ri)
                    for k in range(8):
                        m.add(t0 + R_RES + 0.05 + k * 0.07, A.pop_sfx(rr.uniform(0.8, 1.8)), 0.12,
                              pan=rr.uniform(-0.8, 0.8))
                m.add(t0 + R_RESET, A.whoosh(0.45, up=False), 0.3)
                secret = self.rounds[ri].get("secret")
                if secret:  # a tiny, easy-to-miss cue
                    m.add(t0 + R_SECRET + self.rounds[ri].get("secret_at", 0.0) + 0.1, glock(96, 0.3), 0.08)
        F = FINAL_T0
        m.add(F + F_WIN, A.bell([72, 76, 79, 84, 88], 1.8), 0.9)
        m.add(F + F_WIN, A.crash(1.4), 0.3)
        rr = random.Random(9)
        for k in range(10):
            m.add(F + F_WIN + 0.05 + k * 0.07, A.pop_sfx(rr.uniform(0.8, 1.8)), 0.12, pan=rr.uniform(-0.8, 0.8))
        m.add(F + F_ACT[0][0], A.whoosh(0.4), 0.35)
        m.add(F + F_WAIT, A.boom(1.0, 45), 0.6)
        m.add(F + F_WAIT, A.drone(TWIST_T0 + 0.6 - (F + F_WAIT), 33), 0.65)
        music_box(m, F + F_WAIT + 0.1, [76, 72, 69, 71, 68, 69, 64, 65], step=0.46, gain=0.28)
        m.add(F + F_FLIP0, A.creak(0.6), 0.3)
        m.add(F + F_FLIP1 - 0.05, plop(0.3), 0.5)
        for tc, _ in F_COPY:
            m.add(F + tc, boing(0.5), 0.5)
            m.add(F + tc, A.pop_sfx(0.9), 0.3)
        for ta, _ in F_ACT[1:]:
            m.add(F + ta, A.whoosh(0.3), 0.3)
        m.add(F + F_COPYTXT, A.boom(0.8, 70), 0.55)
        m.add(F + F_WAVE, glock(84, 0.6), 0.25)
        T = TWIST_T0
        m.add(T, A.boom(1.6, 46), 1.0)
        m.add(T, A.crash(1.4), 0.45)
        m.add(T, A.whoosh(0.8), 0.5)
        m.add(T + TW_PLOT, A.pop_sfx(1.3), 0.4)
        m.add(T + TW_REVEAL, A.boom(1.2, 60), 0.8)
        m.add(T + TW_REVEAL, A.clap(), 0.6)
        m.add(T + TW_SUB, A.pop_sfx(1.1), 0.4)
        m.add(T + 0.3, A.drone(OUTRO_T0 - T - 0.2, 33), 0.45)
        music_box(m, T + 1.6, [69, 72, 76, 81, 80, 76, 72, 71], step=0.36, gain=0.3)
        for k in range(6):
            m.add(T + TW_GIGGLE0 + k * 0.17, glock(88 + (k % 2) * 3, 0.25), 0.2)
        music_box(m, T + 4.5, [76, 74, 72, 71, 69, 68, 69], step=0.3, gain=0.26)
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


def target_name(tpl, ri):
    return (tpl.rounds[ri] if ri < 3 else tpl.final)["pose"]
