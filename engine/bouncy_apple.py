"""'Bouncy Apple' template (60 s, 720x1280).

The bouncy-apple (apple fork) trend at a lunch counter: plastic forks stuck into an apple become
springy legs, you slam it on the table and it bounces. Players take turns with more and more forks
while the camera follows the apple up; some turns go wrong (no forks: splat; the forks snap; it
won't stop bouncing and escapes; it sticks in the ceiling) -> the final apple has every fork in the
room, smashes through the ceiling into space, hangs there, falls back as a fireball and crashes onto
the counter -> plot twist: it came back as a baked pie -> comment CTA over the opening scene, so the
Short loops. Texts, turn order, fork counts, heights and events come from the spec.
"""
import math
import random

import cairocffi as cairo
import numpy as np

import audio as A
import core as C
from advent_calendar import glock, rays, rich_block, sparkle
from bottle_stack import hit, tock
from copy_the_monkey import (HUMAN, OUTLINE, POSES, P, dot, mirror, mix, music_box, parse_marked, party_bed,
                             shade, shifted, solve, stroke2)
from core import (H, W, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, hex_rgb, lerp, pop,
                  prog)

DURATION = 60.0
HOOK_END = 3.0
OUTRO_T0 = 52.0
TW_DUR = 6.4
TWIST_T0 = OUTRO_T0 - TW_DUR
G = 2600.0                       # gravity, px/s^2
FT = 100.0                       # one foot of bounce height, in px
SPACE_H = 9000.0                 # how high the final apple goes
T_SPACE = math.sqrt(2 * SPACE_H / G)
# the final (times from its start)
F_INTRO, F_GO, F_LIFT, F_SLAM, F_HIT, F_SQ = 0.1, 1.45, 2.05, 2.5, 2.66, 0.1
F_LAUNCH = F_HIT + F_SQ
F_APEX = F_LAUNCH + T_SPACE
F_HANG = 0.75
F_FALL0 = F_APEX + F_HANG
F_IMPACT = F_FALL0 + T_SPACE
F_DUCK = F_IMPACT - 1.0
F_DUR = F_IMPACT + 2.1
FINAL_T0 = TWIST_T0 - F_DUR
TW_PLOT, TW_REVEAL, TW_SUB, TW_POP = 0.25, 0.8, 1.5, 0.9

# world: x = 0 is the middle of the counter, y = 0 its front edge (y grows downward)
REST_Y = -14.0                   # where resting fork tips touch the counter top
TOP_BACK = -30.0                 # back edge of the counter top (players are hidden below it)
CEIL_Y, SLAB_TOP, ROOF_TOP = -1150.0, -1212.0, -1250.0
SKY_TOP = -9800.0
REST_CY = -330.0                 # camera centre at rest: the counter edge sits at screen y 970
HOME_X = [-220.0, 0.0, 220.0]
PSCALE = 1.45
PELVIS_Y = -12.0
AR, HL, SPK = 34.0, 28.0, 40.0   # apple radius, leg height and spike length at scale 1
LH = AR + HL                     # resting centre height above the fork tips
TS = 1.35                        # size of the apples in the turns
MEGA_S, MEGA_N = 1.8, 40
HOLE_W = 150.0
WAINSCOT_Y = -250.0
WIN_X0, WIN_X1, WIN_Y0, WIN_Y1 = 120.0, 322.0, -640.0, -392.0
CLOCK_X, CLOCK_Y = -40.0, -560.0
RULER_X = -322.0
LAMP_X = (-262.0, 262.0)
PILL_Y, HEAD_Y = 150, 262
SHIRT_DARK = "#1f2937"
PILL_FINAL = ("#be123c", "#f59e0b")
CONFETTI = ["#ffd60a", "#ff4d6d", "#3a86ff", "#22c55e", "#ffffff", "#c084fc"]
EVENTS = ("bounce", "splat", "snap", "multi", "ceiling")
LABELS = {"splat": "SPLAT!", "snap": "SNAP!", "multi": "IT WON'T STOP?!", "ceiling": "THE CEILING?!"}
RESULTS = {"splat": "APPLESAUCE...", "snap": "THE FORKS GAVE UP", "multi": "IT ESCAPED!",
           "ceiling": "IT'S STUCK UP THERE"}
E_REST = 0.38                    # how much of its speed a bouncing apple keeps
U_RAISE, U_SWING, SWING = 0.5, 0.86, 0.14
U_REL = U_SWING + 0.08
FALL = 0.06
HOOK_FACE = "😎"

# ----------------------------------------------------------------------------- poses
# Poses are written for a player who acts with the right-hand arm on screen; mirror() for the left.
KP = dict(POSES)
KP.update({
    "ready": P(la=82, le=-114, ra=82, re=-114),         # hands resting on the counter
    "show": P(la=82, le=-114, ra=118, re=-70),           # holding the apple up to show it
    "raise": P(lean=-4, tilt=-6, la=82, le=-114, ra=168, re=4),
    "slam": P(lean=5, tilt=8, la=82, le=-114, ra=12, re=-6),
    "cheer": P(la=150, le=14, ra=150, re=14),
    "look_up": P(tilt=-8, la=82, le=-114, ra=82, re=-114),
    "cover": P(la=150, le=120, ra=150, re=120),
    "facepalm": P(tilt=10, la=82, le=-114, ra=150, re=135),
    "mega_up": P(la=150, le=48, ra=150, re=48),
    "mega_slam": P(la=30, le=-60, ra=30, re=-60),
})


def side_pose(name, side):
    return KP[name] if side > 0 else mirror(KP[name])


def smin(a, b, k):
    m = min(a, b)
    return m - k * math.log(math.exp(-(a - m) / k) + math.exp(-(b - m) / k))


# ----------------------------------------------------------------------------- drawing helpers

def fork_handle(ctx, x0, y0, x1, y1, bow=0.0, tines=True):
    """A white plastic fork stuck tines-first into the apple at (x0, y0); its handle ends at (x1, y1)."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L < 1:
        return
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    c1 = (x0 + dx / 3 + nx * bow, y0 + dy / 3 + ny * bow)
    c2 = (x0 + 2 * dx / 3 + nx * bow, y0 + 2 * dy / 3 + ny * bow)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    if tines:   # three tines going into the apple, then the fork's head, then the handle
        for ow, col in ((6.0, None), (3.2, "#ffffff")):
            for k in (-1, 0, 1):
                ctx.move_to(x0 + nx * k * 4.6 - ux * 6, y0 + ny * k * 4.6 - uy * 6)
                ctx.line_to(x0 + nx * k * 4.6 + ux * 12, y0 + ny * k * 4.6 + uy * 12)
            ctx.set_source_rgb(*(OUTLINE if col is None else hex_rgb(col)))
            ctx.set_line_width(ow)
            ctx.stroke()
        for ow, col in ((17.0, None), (12.0, "#f3f6fa")):
            ctx.move_to(x0 + ux * 13, y0 + uy * 13)
            ctx.line_to(x0 + ux * 17, y0 + uy * 17)
            ctx.set_source_rgb(*(OUTLINE if col is None else hex_rgb(col)))
            ctx.set_line_width(ow)
            ctx.stroke()
        x0, y0 = x0 + ux * 16, y0 + uy * 16
        c1 = (x0 + (x1 - x0) / 3 + nx * bow, y0 + (y1 - y0) / 3 + ny * bow)
        c2 = (x0 + 2 * (x1 - x0) / 3 + nx * bow, y0 + 2 * (y1 - y0) / 3 + ny * bow)
    for w, col in ((12.5, None), (8.0, "#ffffff")):
        ctx.move_to(x0, y0)
        ctx.curve_to(c1[0], c1[1], c2[0], c2[1], x1, y1)
        if col is None:
            ctx.set_source_rgb(*OUTLINE)
        else:
            ctx.set_source_rgb(*hex_rgb(col))
        ctx.set_line_width(w)
        ctx.stroke()
    ctx.move_to(x0 + ux * 8, y0 + uy * 8)
    ctx.curve_to(c1[0], c1[1], c2[0], c2[1], x1 - ux * 4, y1 - uy * 4)
    ctx.set_source_rgba(0.62, 0.68, 0.78, 0.55)
    ctx.set_line_width(2.2)
    ctx.stroke()


def fork_layout(n, seed=0):
    """Angles of the fork legs (from straight down) and spikes (from straight up)."""
    if n <= 0:
        return [], []
    nl = min(n, 4) if n < 8 else (5 if n < 20 else 7)
    legs = [0.0] if nl == 1 else [math.radians(-42 + 84 * j / (nl - 1)) for j in range(nl)]
    ns = n - nl
    rnd = random.Random(seed * 31 + n)
    spikes = []
    if ns > 0:
        span = 250.0 if ns > 2 else 170.0
        off = 9.0 if ns % 2 == 1 else 0.0
        for j in range(ns):
            a = -span / 2 + span * (j + 0.5) / ns + off + rnd.uniform(-3, 3)
            spikes.append((math.radians(a), rnd.uniform(0.85, 1.05)))
    return legs, spikes


def apple_path(ctx, R):
    ctx.move_to(0, -0.70 * R)
    ctx.curve_to(0.32 * R, -1.04 * R, 1.06 * R, -0.98 * R, 1.02 * R, -0.12 * R)
    ctx.curve_to(0.99 * R, 0.56 * R, 0.56 * R, 1.0 * R, 0.0, 0.93 * R)
    ctx.curve_to(-0.56 * R, 1.0 * R, -0.99 * R, 0.56 * R, -1.02 * R, -0.12 * R)
    ctx.curve_to(-1.06 * R, -0.98 * R, -0.32 * R, -1.04 * R, 0.0, -0.70 * R)
    ctx.close_path()


def draw_apple(ctx, cx, cy, s, n, rot=0.0, comp=0.0, legs=True, seed=0, alpha=1.0, heat=0.0, squash=0.0,
               broken=False):
    """An apple with n plastic forks stuck in it: legs underneath, spikes elsewhere.
    comp (px at scale 1) is how far the legs are pressed down; heat makes it glow red-hot."""
    if alpha <= 0.01 or s <= 0.01:
        return
    if alpha < 0.995:
        ctx.push_group()
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(rot)
    ctx.scale(s, s)
    R = AR
    c = clamp(comp / HL)
    if legs and not broken:
        nl, spikes = fork_layout(n, seed)
        tip_y = R + HL - comp
        for phi in nl:
            ax, ay = R * 0.9 * math.sin(phi), R * 0.9 * math.cos(phi)
            psi = phi * 1.12
            tx = ax + max(4.0, tip_y - ay) * math.tan(psi)
            tx *= 1 + 0.55 * c
            sgn = 1 if phi > 0.01 else (-1 if phi < -0.01 else 0)
            fork_handle(ctx, ax, ay, tx, max(ay + 4, tip_y), bow=-8 * c * sgn)
        for th, k in spikes:
            ax, ay = R * 0.86 * math.sin(th), -R * 0.86 * math.cos(th)
            ln = R + SPK * k
            fork_handle(ctx, ax, ay, ln * math.sin(th), -ln * math.cos(th))
    if heat > 0.01:
        rg = cairo.RadialGradient(0, 0, R * 0.5, 0, 0, R * 2.6)
        rg.add_color_stop_rgba(0, 1, 0.55, 0.1, 0.75 * heat)
        rg.add_color_stop_rgba(1, 1, 0.3, 0.0, 0)
        ctx.arc(0, 0, R * 2.6, 0, 2 * math.pi)
        ctx.set_source(rg)
        ctx.fill()
    ctx.save()
    k = 0.15 * c + squash
    ctx.translate(0, R * 0.93)
    ctx.scale(1 + k, 1 - k)
    ctx.translate(0, -R * 0.93)
    # stem and leaf (behind the top dimple)
    ctx.move_to(0, -0.62 * R)
    ctx.curve_to(0.02 * R, -0.95 * R, 0.1 * R, -1.12 * R, 0.2 * R, -1.25 * R)
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(8)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    ctx.move_to(0, -0.62 * R)
    ctx.curve_to(0.02 * R, -0.95 * R, 0.1 * R, -1.12 * R, 0.2 * R, -1.25 * R)
    ctx.set_source_rgb(*hex_rgb("#7c4a1e"))
    ctx.set_line_width(4.5)
    ctx.stroke()
    ctx.save()
    ctx.translate(0.12 * R, -0.95 * R)
    ctx.rotate(-0.5)
    ctx.move_to(0, 0)
    ctx.curve_to(0.25 * R, -0.32 * R, 0.75 * R, -0.3 * R, 0.95 * R, 0)
    ctx.curve_to(0.7 * R, 0.24 * R, 0.25 * R, 0.25 * R, 0, 0)
    ctx.close_path()
    ctx.set_source_rgb(*hex_rgb("#43b047"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(2.5)
    ctx.stroke()
    ctx.move_to(0.08 * R, 0)
    ctx.line_to(0.8 * R, -0.02 * R)
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.set_line_width(1.6)
    ctx.stroke()
    ctx.restore()
    apple_path(ctx, R)
    path = ctx.copy_path()
    g = cairo.RadialGradient(-0.35 * R, -0.4 * R, R * 0.1, 0, 0, R * 1.15)
    g.add_color_stop_rgb(0, *hex_rgb("#ff7a7a"))
    g.add_color_stop_rgb(0.45, *hex_rgb("#e11d2e"))
    g.add_color_stop_rgb(1, *hex_rgb("#8f0a17"))
    ctx.set_source(g)
    ctx.fill()
    if heat > 0.01:
        ctx.append_path(path)
        hg = cairo.RadialGradient(0, R * 0.3, R * 0.2, 0, 0, R * 1.2)
        hg.add_color_stop_rgba(0, 1, 0.92, 0.4, 0.85 * heat)
        hg.add_color_stop_rgba(1, 1, 0.45, 0.05, 0.7 * heat)
        ctx.set_source(hg)
        ctx.fill()
    ctx.save()
    ctx.translate(-0.42 * R, -0.36 * R)
    ctx.rotate(-0.6)
    ctx.scale(1, 0.55)
    ctx.arc(0, 0, 0.26 * R, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.fill()
    ctx.arc(-0.12 * R, -0.62 * R, 0.07 * R, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 1, 1, 0.4)
    ctx.fill()
    ctx.append_path(path)
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(3.2)
    ctx.stroke()
    ctx.restore()
    ctx.restore()
    if alpha < 0.995:
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)


def draw_puddle(ctx, x, y, q, seed=0):
    """Applesauce where an apple without forks hit the counter; q grows it from 0 to 1."""
    if q <= 0:
        return
    rnd = random.Random(seed)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(q, 0.6 + 0.4 * q)
    pts = []
    for j in range(14):
        a = 2 * math.pi * j / 14
        r = 1 + rnd.uniform(-0.18, 0.2)
        pts.append((78 * r * math.cos(a), 15 * r * math.sin(a)))
    ctx.move_to(*pts[0])
    for j in range(14):
        p0, p1 = pts[j], pts[(j + 1) % 14]
        ctx.curve_to(p0[0] + (p1[0] - p0[0]) * 0.5, p0[1] - 6, p1[0] - (p1[0] - p0[0]) * 0.5, p1[1] - 6, *p1)
    ctx.close_path()
    ctx.set_source_rgb(*hex_rgb("#f2c75c"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(2.5)
    ctx.stroke()
    for j in range(6):   # peel bits
        px, py = rnd.uniform(-60, 60), rnd.uniform(-8, 6)
        ctx.save()
        ctx.translate(px, py)
        ctx.rotate(rnd.uniform(0, 3))
        ctx.rectangle(-7, -3, 14, 6)
        ctx.restore()
        ctx.set_source_rgb(*hex_rgb("#d62839"))
        ctx.fill()
    ctx.save()
    ctx.translate(-22, -4)
    ctx.scale(1, 0.35)
    ctx.arc(0, 0, 16, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.fill()
    ctx.restore()


def draw_pie(ctx, x, y, s, t, steam=1.0):
    """A big baked apple pie (with a few forks still in it) whose dish sits on (x, y)."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    # dish
    ctx.save()
    ctx.translate(0, -12)
    ctx.scale(1, 0.2)
    ctx.arc(0, 0, 150, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*hex_rgb("#cfe0f2"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(3)
    ctx.stroke()
    ctx.move_to(-150, -12)
    ctx.curve_to(-146, 6, -120, 14, -100, 14)
    ctx.line_to(100, 14)
    ctx.curve_to(120, 14, 146, 6, 150, -12)
    ctx.set_source_rgb(*hex_rgb("#a9c2dd"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.stroke()
    # crust dome
    ctx.move_to(-138, -20)
    ctx.curve_to(-132, -78, -64, -104, 0, -104)
    ctx.curve_to(64, -104, 132, -78, 138, -20)
    ctx.curve_to(90, -8, -90, -8, -138, -20)
    ctx.close_path()
    dome = ctx.copy_path()
    g = cairo.LinearGradient(0, -104, 0, -10)
    g.add_color_stop_rgb(0, *hex_rgb("#f7c873"))
    g.add_color_stop_rgb(1, *hex_rgb("#c27b2c"))
    ctx.set_source(g)
    ctx.fill()
    ctx.save()
    ctx.append_path(dome)
    ctx.clip()
    for k in range(-5, 6):   # lattice
        ctx.move_to(k * 34 - 60, -110)
        ctx.line_to(k * 34 + 60, -5)
        ctx.move_to(k * 34 + 60, -110)
        ctx.line_to(k * 34 - 60, -5)
    ctx.set_source_rgb(*hex_rgb("#8a4f1c"))
    ctx.set_line_width(16)
    ctx.stroke()
    for k in range(-5, 6):
        ctx.move_to(k * 34 - 60, -110)
        ctx.line_to(k * 34 + 60, -5)
        ctx.move_to(k * 34 + 60, -110)
        ctx.line_to(k * 34 - 60, -5)
    ctx.set_source_rgb(*hex_rgb("#fad48a"))
    ctx.set_line_width(11)
    ctx.stroke()
    for k in range(-4, 5):   # filling peeking through
        for j in range(3):
            ctx.arc(k * 34, -88 + j * 30 + (17 if k % 2 else 0), 4.5, 0, 2 * math.pi)
            ctx.set_source_rgb(*hex_rgb("#b5541a"))
            ctx.fill()
    ctx.restore()
    ctx.append_path(dome)
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(3.5)
    ctx.stroke()
    for k in range(-9, 10):   # crimped rim
        cx_ = k * 15.0
        cy_ = -18 + 0.0007 * cx_ * cx_ * 0.0
        ctx.arc(cx_, cy_, 9, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#e9a94f"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(2)
        ctx.stroke()
    ctx.save()
    ctx.translate(-56, -80)
    ctx.rotate(-0.35)
    ctx.scale(1, 0.35)
    ctx.arc(0, 0, 30, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(1, 1, 1, 0.35)
    ctx.fill()
    # three forks survived the trip
    for ang, ln in ((-0.62, 96), (0.12, 112), (0.7, 92)):
        bx, by = 70 * math.sin(ang), -96 + 40 * abs(math.sin(ang))
        fork_handle(ctx, bx, by, bx + ln * math.sin(ang), by - ln * math.cos(ang), tines=False)
    # steam
    if steam > 0.01:
        for j in range(4):
            x0 = -90 + j * 60
            ph = t * 1.3 + j * 0.9
            q = (ph % 1.6) / 1.6
            ctx.move_to(x0, -120 - 40 * q)
            for m in range(1, 9):
                yy = -120 - 40 * q - m * 14
                ctx.line_to(x0 + 10 * math.sin(m * 0.9 + ph * 3), yy)
            ctx.set_source_rgba(1, 1, 1, 0.55 * steam * math.sin(math.pi * q))
            ctx.set_line_width(7)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()
    ctx.restore()


def draw_cloud(ctx, x, y, s, alpha=1.0):
    blobs = ((-62, 6, 34), (-26, -14, 44), (18, -22, 52), (62, 0, 38), (2, 10, 42))
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    for bx, by, r in blobs:
        ctx.new_sub_path()
        ctx.arc(bx + 6, by + 8, r, 0, 2 * math.pi)
    ctx.set_source_rgba(0.55, 0.68, 0.85, 0.35 * alpha)
    ctx.fill()
    for bx, by, r in blobs:
        ctx.new_sub_path()
        ctx.arc(bx, by, r, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.fill()
    ctx.restore()


def draw_plane(ctx, x, y, s):
    """A plain, unbranded passenger plane flying right."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.move_to(-20, 0)
    ctx.line_to(-48, 36)
    ctx.line_to(-30, 36)
    ctx.line_to(14, 4)
    ctx.close_path()
    ctx.set_source_rgb(*hex_rgb("#cbd5e1"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(2.5)
    ctx.stroke()
    C.rounded_rect(ctx, -90, -14, 180, 28, 14)
    ctx.set_source_rgb(*hex_rgb("#f8fafc"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.stroke()
    ctx.move_to(-86, -10)
    ctx.line_to(-104, -42)
    ctx.line_to(-86, -42)
    ctx.line_to(-62, -12)
    ctx.close_path()
    ctx.set_source_rgb(*hex_rgb("#3b82f6"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.stroke()
    ctx.rectangle(-84, 2, 168, 5)
    ctx.set_source_rgb(*hex_rgb("#3b82f6"))
    ctx.fill()
    for k in range(7):
        ctx.arc(-50 + k * 18, -4, 3.2, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#334155"))
        ctx.fill()
    ctx.move_to(-10, 2)
    ctx.line_to(-34, -30)
    ctx.line_to(-20, -30)
    ctx.line_to(12, 0)
    ctx.close_path()
    ctx.set_source_rgb(*hex_rgb("#e2e8f0"))
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.stroke()
    ctx.restore()


def draw_fire(ctx, x, y, r, heat, t):
    """A flame trail streaming up from a falling fireball centred on (x, y)."""
    if heat <= 0.01:
        return
    L = r * (2.2 + 4.0 * heat)
    for k, (col, w, a) in enumerate((("#ff3d00", 1.25, 0.55), ("#ff9100", 1.0, 0.75), ("#ffe066", 0.62, 0.9))):
        fl = 1 + 0.08 * math.sin(t * 40 + k * 2)
        ww = r * w * fl
        ctx.move_to(x - ww, y)
        ctx.curve_to(x - ww, y - L * 0.35, x - ww * 0.35, y - L * 0.75 * fl, x + 6 * math.sin(t * 25 + k), y - L * fl)
        ctx.curve_to(x + ww * 0.35, y - L * 0.75 * fl, x + ww, y - L * 0.35, x + ww, y)
        ctx.arc(x, y, ww, 0, math.pi)
        ctx.close_path()
        ctx.set_source_rgba(*hex_rgb(col), a * heat)
        ctx.fill()
    rg = cairo.RadialGradient(x, y, r * 0.5, x, y, r * 3.2)
    rg.add_color_stop_rgba(0, 1, 0.7, 0.2, 0.55 * heat)
    rg.add_color_stop_rgba(1, 1, 0.4, 0.0, 0)
    ctx.arc(x, y, r * 3.2, 0, 2 * math.pi)
    ctx.set_source(rg)
    ctx.fill()


# ----------------------------------------------------------------------------- sound

def splat_sfx(dur=0.45):
    t = A.t_arr(dur)
    f = 180 * np.exp(-t * 9) + 45
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    wet = A.lp(A.noise(dur), 1800) * np.exp(-t * 11)
    return 0.7 * np.sin(ph) * np.exp(-t * 12) + 0.9 * wet + 0.3 * A.bp(A.noise(dur), 2500, 6000) * np.exp(-t * 30)


def snap_sfx(dur=0.25):
    out = np.zeros(int(dur * A.SR))
    for d, g in ((0.0, 1.0), (0.028, 0.8), (0.05, 0.65), (0.085, 0.4)):
        L = int(0.018 * A.SR)
        seg = A.bp(A.noise(0.018), 1800, 8000) * np.exp(-np.arange(L) / A.SR * 260) * g
        i = int(d * A.SR)
        out[i:i + L] += seg[: len(out) - i]
    return out * 1.4


def boing_p(pitch=1.0, dur=0.5):
    t = A.t_arr(dur)
    f = 170 * pitch * (1 + 0.6 * np.exp(-t * 7) * np.sin(2 * np.pi * 11 * t)) * (1 + 0.6 * t)
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    return np.sin(ph) * np.exp(-t * 5) * np.minimum(1, t / 0.005)


def hiss(dur=1.5):
    t = A.t_arr(dur)
    return A.hp(A.noise(dur), 3500) * np.minimum(1, t / 0.05) * np.exp(-t * 2.2) * 0.5


# ----------------------------------------------------------------------------- template

class BouncyApple:
    def __init__(self, spec):
        self.spec = spec
        self.S = C.Sprites()
        self.players = spec["players"]
        assert len(self.players) == 3, "bouncy_apple needs 3 players"
        seed = spec.get("seed", 7)
        self.seed = seed
        rnd = random.Random(seed)
        self._plan(spec, random.Random(seed + 1))
        self._final_plan(spec)
        self._scenery(rnd)

    # ------------------------------------------------------------------ planning
    def hand_at(self, i, side, pose, dy=0.0):
        S = solve(pose, HUMAN)
        hx, hy = S["hR" if side > 0 else "hL"]
        return HOME_X[i] + PSCALE * hx, PELVIS_Y + dy + PSCALE * hy

    def throw_pose(self, p, u, t):
        """The acting player's arm: show the apple, raise it, slam it down, back to ready."""
        sd = p["side"]
        rd = self.ready(p["i"], t)
        show, rise, slam = side_pose("show", sd), side_pose("raise", sd), side_pose("slam", sd)
        if u < U_RAISE:
            return mix(rd, show, ease_out_back(prog(u, 0.0, 0.35), 1.3))
        if u < U_SWING:
            return mix(show, rise, ease_in_out(prog(u, U_RAISE, 0.3)))
        if u < U_SWING + SWING:
            return mix(rise, slam, ease_in_cubic(prog(u, U_SWING, SWING)))
        return mix(slam, rd, ease_in_out(prog(u, U_SWING + SWING + 0.35, 0.45)))

    def _plan(self, spec, rnd):
        plans = []
        for k, tr in enumerate(spec["turns"]):
            i = int(tr["player"])
            assert 0 <= i < 3, f"turn {k + 1}: player must be 0, 1 or 2"
            ev = tr.get("event", "bounce")
            assert ev in EVENTS, f"turn {k + 1}: unknown event {ev}"
            n = int(tr.get("forks", 3))
            if ev == "splat":
                assert n == 0, f"turn {k + 1}: a splat is an apple with 0 forks"
            else:
                assert 3 <= n <= 24, f"turn {k + 1}: use 3-24 forks"
            side = 1 if i < 2 else -1
            p = dict(k=k, i=i, ev=ev, n=n, side=side, h=float(tr.get("height", 2.0)) * FT,
                     shout=tr.get("shout", ""), intro=tr.get("intro", ""),
                     label=tr.get("label", LABELS.get(ev, "")), result=tr.get("result", RESULTS.get(ev, "")),
                     record=bool(tr.get("record", False)), seed=rnd.randint(0, 999))
            if ev in ("bounce", "multi"):
                assert 0.5 <= p["h"] / FT <= 6.5, f"turn {k + 1}: height must be 0.5-6.5 ft"
            self._motion(p, rnd)
            plans.append(p)
        assert 6 <= len(plans) <= 10, "use 6-10 turns"
        total = FINAL_T0 - HOOK_END
        need = sum(p["Dmin"] for p in plans)
        extra = total - need
        assert extra >= 0, f"turns don't fit: they need {need:.1f} s of {total:.1f} s (fewer turns or lower heights)"
        assert extra / len(plans) <= 1.3, f"turns too short: {extra:.1f} s left over (add a turn)"
        t = HOOK_END
        for p in plans:
            p["D"] = p["Dmin"] + extra / len(plans)
            p["T0"] = t
            t += p["D"]
        self.plans = plans
        # things left behind for later turns: applesauce and the apple stuck in the ceiling
        self.stains = [(p["T0"] + p["U_HIT"], p["xr"], p["seed"]) for p in plans if p["ev"] == "splat"]
        self.stuck = [(p["T0"] + p["U_STICK"], p) for p in plans if p["ev"] == "ceiling"]

    def _motion(self, p, rnd):
        """Precompute the apple's path once it leaves the hand, as a list of phases."""
        legs = p["n"] > 0
        s = TS
        yr = REST_Y - (LH if legs else AR * 0.92) * s
        pose = self.throw_pose(p, U_REL, 0.0)
        hx, hy = self.hand_at(p["i"], p["side"], pose)
        xr = hx
        p["xr"] = xr
        p["yr"] = yr
        y_hand = hy - AR * 0.95 * s
        ph = [dict(k="fall", t0=U_REL, t1=U_REL + FALL, x=xr, y0=y_hand, y1=yr, legs=legs)]
        t = U_REL + FALL
        p["U_HIT"] = t
        ev = p["ev"]
        if ev == "splat":
            ph.append(dict(k="splat", t0=t, t1=1e9, x=xr, y=yr))
            p["drops"] = [(rnd.uniform(-1, 1) * 520, -rnd.uniform(300, 980), rnd.uniform(7, 15),
                           rnd.choice(("#f2c75c", "#f2c75c", "#d62839"))) for _ in range(24)]
            p["U_RES"] = t + 1.05
            p["Dmin"] = t + 2.25
        elif ev == "snap":
            ph.append(dict(k="squash", t0=t, t1=t + 0.09, x=xr, amp=27.0, half=True, legs=True))
            t += 0.09
            p["U_SNAP"] = t
            y_low = yr + 27.0 * s
            y_nl = REST_Y - AR * 0.92 * s
            ph.append(dict(k="drop", t0=t, t1=t + 0.07, x=xr, y0=y_low, y1=y_nl))
            t += 0.07
            tu = math.sqrt(2 * 22 / G)
            ph.append(dict(k="hop", t0=t, t1=t + 2 * tu, x0=xr, vx=0.0, v0=G * tu, r0=0.0, vr=1.2, yr=y_nl,
                           legs=False))
            t += 2 * tu
            ph.append(dict(k="rest", t0=t, t1=1e9, x=xr, y=y_nl, r=2 * tu * 1.2, legs=False, roll=True))
            p["pieces"] = [(rnd.uniform(-1, 1) * 520, -rnd.uniform(380, 820), rnd.uniform(-14, 14),
                            rnd.uniform(0, 6.28), rnd.uniform(-0.9, 0.9)) for _ in range(p["n"])]
            p["U_RES"] = p["U_SNAP"] + 1.0
            p["Dmin"] = p["U_SNAP"] + 2.25
        elif ev == "ceiling":
            ph.append(dict(k="squash", t0=t, t1=t + 0.08, x=xr, amp=22.0, legs=True))
            t += 0.08
            dist = yr - (CEIL_Y + LH * s - 8)
            v0 = math.sqrt(2 * G * dist * 1.7)
            d = (v0 - math.sqrt(v0 * v0 - 2 * G * dist)) / G
            ph.append(dict(k="hop", t0=t, t1=t + d, x0=xr, vx=0.0, v0=v0, r0=0.0, vr=math.pi / d, yr=yr,
                           legs=True))
            t += d
            p["U_STICK"] = t
            p["stick_y"] = CEIL_Y + LH * s - 8
            ph.append(dict(k="stuck", t0=t, t1=1e9, x=xr, y=p["stick_y"]))
            p["U_RES"] = t + 1.3
            p["Dmin"] = t + 2.55
        else:
            hops = [p["h"]] if ev == "bounce" else [p["h"], p["h"] * 1.45, p["h"] * 2.05]
            dirn = -1.0 if HOME_X[p["i"]] <= 0 else 1.0
            vxs = [0.0] if ev == "bounce" else [dirn * 90, dirn * 130, dirn * 180]
            amp = min(22.0, 9 + 0.018 * p["h"])
            ph.append(dict(k="squash", t0=t, t1=t + 0.07, x=xr, amp=amp, legs=True))
            t += 0.07
            x = xr
            for j, (hh, vx) in enumerate(zip(hops, vxs)):
                tu = math.sqrt(2 * hh / G)
                ph.append(dict(k="hop", t0=t, t1=t + 2 * tu, x0=x, vx=vx, v0=G * tu, r0=0.0, vr=0.0, yr=yr,
                               legs=True))
                if j == 0:
                    p["U_APEX"] = t + tu
                    p["apex"] = (x, yr - hh)
                t += 2 * tu
                x += vx * 2 * tu
                if j == 1:
                    p["U_LAND2"] = t
                ph.append(dict(k="squash", t0=t, t1=t + 0.06, x=x, amp=min(18.0, G * tu / 110), legs=True))
                t += 0.06
            if ev == "bounce":
                hh = hops[0] * E_REST ** 2
                while hh > 4:
                    tu = math.sqrt(2 * hh / G)
                    ph.append(dict(k="hop", t0=t, t1=t + 2 * tu, x0=x, vx=0.0, v0=G * tu, r0=0.0, vr=0.0, yr=yr,
                                   legs=True))
                    t += 2 * tu
                    ph.append(dict(k="squash", t0=t, t1=t + 0.05, x=x, amp=min(10.0, G * tu / 130), legs=True))
                    t += 0.05
                    hh *= E_REST ** 2
                ph.append(dict(k="rest", t0=t, t1=1e9, x=x, y=yr, r=0.0, legs=True))
                p["U_SETTLE"] = t
                p["Dmin"] = max(t + 0.75, p["U_APEX"] + 1.9)
            else:
                v0 = math.sqrt(2 * G * hops[-1] * 1.5)
                vx = dirn * 760
                ph.append(dict(k="free", t0=t, t1=1e9, x0=x, y0=yr, vx=vx, vy=-v0, r0=0.0, vr=dirn * 9.0))
                p["U_EXIT"] = t + (470 - abs(x)) / 760
                p["U_RES"] = p["U_EXIT"]
                p["Dmin"] = p["U_EXIT"] + 1.35
        p["ph"] = ph

    def _final_plan(self, spec):
        f = spec["final"]
        self.fi = int(f.get("player", 1))
        assert self.fi == 1, "the final is played by the middle player (player 1)"
        s = MEGA_S
        self.f_yr = REST_Y - LH * s
        self.f_v0 = G * T_SPACE
        # when the top of the apple reaches the ceiling on the way up
        top_off = (AR + SPK) * s
        dist = (self.f_yr - top_off) - CEIL_Y
        v0 = self.f_v0
        self.f_ceil = F_LAUNCH + (v0 - math.sqrt(v0 * v0 - 2 * G * dist)) / G

    def _scenery(self, rnd):
        self.clouds = [(rnd.uniform(-520, 520), rnd.uniform(-5200, -1500), rnd.uniform(0.7, 1.5),
                        rnd.uniform(-1, 1)) for _ in range(22)]
        self.stars = [(rnd.uniform(-700, 700), rnd.uniform(SKY_TOP, -5600), rnd.uniform(1.0, 2.6),
                       rnd.uniform(0, 6.28)) for _ in range(260)]
        self.birds = [(rnd.uniform(-380, 380), rnd.uniform(-1900, -1500), rnd.uniform(0.7, 1.1),
                       rnd.uniform(0, 6.28)) for _ in range(6)]
        self.smoke = [(rnd.gauss(0, 70), rnd.gauss(-70, 40), rnd.uniform(40, 82), rnd.uniform(-70, 70),
                       rnd.uniform(-90, -20), rnd.uniform(0, 6.28)) for _ in range(30)]
        self.debris = [(rnd.uniform(-HOLE_W, HOLE_W), rnd.uniform(-60, 60), rnd.uniform(-220, 220),
                        rnd.uniform(-200, 120), rnd.uniform(6, 16), rnd.uniform(0, 6.28), rnd.uniform(-9, 9))
                       for _ in range(26)]
        self.chips = [(rnd.uniform(-1, 1) * 600, -rnd.uniform(300, 1100), rnd.uniform(5, 12), rnd.uniform(0, 6.28),
                       rnd.uniform(-12, 12)) for _ in range(30)]
        self.confetti = [(rnd.uniform(20, 700), rnd.uniform(-420, -20), rnd.uniform(-90, 90),
                          rnd.uniform(160, 420), rnd.uniform(-9, 9), rnd.choice(CONFETTI), rnd.uniform(7, 12),
                          rnd.uniform(0, 6.28)) for _ in range(90)]
        self.lines = [(rnd.uniform(0, W), rnd.uniform(0, 1), rnd.uniform(80, 220)) for _ in range(22)]
        self.motes = [(rnd.uniform(-130, 130), rnd.uniform(0, 1), rnd.uniform(0, 6.28)) for _ in range(18)]

    # ------------------------------------------------------------------ motion
    def apple_at(self, p, u):
        """State of a turn's apple after release: (x, centre y, comp, rot, legs, extra)."""
        if u < U_REL:
            return None
        for ph in p["ph"]:
            if u < ph["t1"]:
                break
        d = u - ph["t0"]
        k = ph["k"]
        if k == "fall":
            q = clamp(d / (ph["t1"] - ph["t0"]))
            return dict(x=ph["x"], y=lerp(ph["y0"], ph["y1"], q ** 1.6), comp=0.0, rot=0.0, legs=ph["legs"])
        if k == "squash":
            q = clamp(d / (ph["t1"] - ph["t0"]))
            c = ph["amp"] * (math.sin(0.5 * math.pi * q) if ph.get("half") else math.sin(math.pi * q))
            return dict(x=ph["x"], y=p["yr"] + c * TS, comp=c, rot=0.0, legs=ph["legs"])
        if k == "drop":
            q = clamp(d / (ph["t1"] - ph["t0"]))
            return dict(x=ph["x"], y=lerp(ph["y0"], ph["y1"], q * q), comp=0.0, rot=0.0, legs=False, broken=True,
                        squash=0.12 * (1 - q))
        if k == "hop":
            y = ph["yr"] - (ph["v0"] * d - 0.5 * G * d * d)
            return dict(x=ph["x0"] + ph["vx"] * d, y=y, comp=0.0, rot=ph["r0"] + ph["vr"] * d, legs=ph["legs"],
                        broken=not ph["legs"] and p["n"] > 0)
        if k == "rest":
            r = ph["r"]
            if ph.get("roll"):
                r = ph["r"] * (1 + 0.6 * math.exp(-3 * d) * math.sin(9 * d))
            return dict(x=ph["x"], y=ph["y"], comp=0.0, rot=r, legs=ph["legs"], broken=not ph["legs"] and p["n"] > 0)
        if k == "free":
            return dict(x=ph["x0"] + ph["vx"] * d, y=ph["y0"] + ph["vy"] * d + 0.5 * G * d * d, comp=0.0,
                        rot=ph["r0"] + ph["vr"] * d, legs=True)
        if k == "stuck":
            return dict(x=ph["x"], y=ph["y"], comp=0.0, rot=math.pi + 0.3 * math.exp(-4 * d) * math.sin(20 * d),
                        legs=True)
        if k == "splat":
            q = ease_out_cubic(prog(d, 0.0, 0.16))
            return dict(x=ph["x"], y=ph["y"], comp=0.0, rot=0.0, legs=False, splat=q)
        return None

    def final_apple(self, u):
        """The mega apple in the final: (x, centre y, comp, heat, held)."""
        s = MEGA_S
        yr = self.f_yr
        if u < F_SLAM:
            return None   # held: drawn with the player
        if u < F_HIT:
            q = (u - F_SLAM) / (F_HIT - F_SLAM)
            y0 = self.mega_hold(F_SLAM)[0][1]
            return dict(x=0.0, y=lerp(y0, yr, q * q), comp=0.0, heat=0.0)
        if u < F_LAUNCH:
            q = (u - F_HIT) / F_SQ
            c = 24 * math.sin(math.pi * q)
            return dict(x=0.0, y=yr + c * s, comp=c, heat=0.0)
        if u < F_APEX:
            d = u - F_LAUNCH
            return dict(x=0.0, y=yr - (self.f_v0 * d - 0.5 * G * d * d), comp=0.0, heat=0.0)
        top = yr - SPACE_H
        if u < F_FALL0:
            d = u - F_APEX
            return dict(x=0.0, y=top + 10 * math.sin(d * 5), comp=0.0, heat=0.0, rot=0.15 * math.sin(d * 3))
        if u < F_IMPACT:
            d = u - F_FALL0
            v = G * d
            return dict(x=0.0, y=top + 0.5 * G * d * d, comp=0.0, heat=clamp((v - 2300) / 3600), rot=d * 2.5)
        return None

    def mega_hold(self, u):
        """Where the middle player holds the mega apple before the slam (centre), and the pose."""
        i = self.fi
        rd = self.ready(i, u)
        up, slam = KP["mega_up"], KP["mega_slam"]
        if u < F_SLAM:
            pose = mix(rd, up, ease_out_back(prog(u, F_INTRO, 0.4), 1.2))
            shiver = 1.5 + 2.5 * prog(u, F_GO, F_SLAM - F_GO)
            pose = shifted(pose, tilt=shiver * math.sin(u * 33) * prog(u, F_INTRO + 0.4, 0.3))
        else:
            pose = mix(up, slam, ease_in_cubic(prog(u, F_SLAM, F_HIT - F_SLAM)))
        S = solve(pose, HUMAN)
        hx = HOME_X[i] + PSCALE * (S["hL"][0] + S["hR"][0]) / 2
        hy = PELVIS_Y + PSCALE * (S["hL"][1] + S["hR"][1]) / 2
        return (hx, hy - (AR + HL * 0.6) * MEGA_S), pose

    # ------------------------------------------------------------------ timeline
    def segment(self, t):
        if t < HOOK_END:
            return "hook", None, t
        if t < FINAL_T0:
            for p in self.plans:
                if t < p["T0"] + p["D"]:
                    return "turn", p["k"], t - p["T0"]
            p = self.plans[-1]
            return "turn", p["k"], t - p["T0"]
        if t < TWIST_T0:
            return "final", None, t - FINAL_T0
        if t < OUTRO_T0:
            return "twist", None, t - TWIST_T0
        return "outro", None, t - OUTRO_T0

    def hook_apple(self, u):
        """The opening shot: a fork apple drops in and bounces in front of the middle player."""
        yr = REST_Y - LH * TS
        t0 = 0.25
        if u < t0:
            return None
        drop = 0.32
        if u < t0 + drop:
            q = (u - t0) / drop
            return dict(x=40.0, y=lerp(-900, yr, q * q), comp=0.0)
        t = t0 + drop
        for hh in (240.0, 240 * E_REST ** 2, 240 * E_REST ** 4):
            if u < t + 0.06:
                c = 14 * math.sin(math.pi * (u - t) / 0.06)
                return dict(x=40.0, y=yr + c * TS, comp=c)
            t += 0.06
            tu = math.sqrt(2 * hh / G)
            if u < t + 2 * tu:
                d = u - t
                return dict(x=40.0, y=yr - (G * tu * d - 0.5 * G * d * d), comp=0.0)
            t += 2 * tu
        return dict(x=40.0, y=yr, comp=0.0)

    def cam(self, t):
        seg, k, u = self.segment(t)
        if seg in ("hook", "outro"):
            return (1.0, 0.0, REST_CY)
        if seg == "turn":
            p = self.plans[k]
            st = self.apple_at(p, u)
            cy = REST_CY
            if st is not None and not st.get("splat"):
                off = 300.0
                if p["ev"] == "ceiling":
                    off = lerp(300.0, 190.0, ease_in_out(prog(u, p["U_HIT"] + 0.1, 0.45)))
                cy = smin(REST_CY, st["y"] + off, 90)
            back = ease_in_out(prog(u, p["D"] - 0.75, 0.6))
            return (1.0, 0.0, lerp(cy, REST_CY, back))
        if seg == "final":
            st = self.final_apple(u)
            if st is None or u < F_LAUNCH:
                return (1.0, 0.0, REST_CY)
            off = lerp(40.0, 230.0, ease_in_out(prog(u, F_APEX + 0.25, F_HANG)))
            return (1.0, 0.0, smin(REST_CY, st["y"] + off, 90))
        if seg == "twist":
            q = ease_in_out(prog(u, 0.3, 1.4))
            z = lerp(1.0, 1.2, q)
            cy = lerp(REST_CY, -62 + (640 - 862) / 1.2, q)
            return (z, 0.0, cy)
        return (1.0, 0.0, REST_CY)

    def shake(self, t):
        seg, k, u = self.segment(t)
        amp = 0.0
        if seg == "hook":
            amp = 14 * (1 - prog(t, 0.12, 0.3)) * (t >= 0.12) + 9 * (1 - prog(t, 0.42, 0.3)) * (t >= 0.42)
            if t >= 0.57:
                amp += 6 * (1 - prog(t, 0.57, 0.25))
        elif seg == "turn":
            p = self.plans[k]
            if u >= p["U_HIT"]:
                amp += (5 + (6 if p["ev"] == "splat" else 0)) * (1 - prog(u, p["U_HIT"], 0.25))
            if p["ev"] == "snap" and u >= p["U_SNAP"]:
                amp += 7 * (1 - prog(u, p["U_SNAP"], 0.3))
            if p["ev"] == "ceiling" and u >= p["U_STICK"]:
                amp += 12 * (1 - prog(u, p["U_STICK"], 0.4))
        elif seg == "final":
            if F_LIFT <= u < F_SLAM:
                amp += 2.5 * prog(u, F_LIFT, 0.4)
            if u >= F_HIT:
                amp += 16 * (1 - prog(u, F_HIT, 0.45))
            if u >= self.f_ceil:
                amp += 10 * (1 - prog(u, self.f_ceil, 0.4))
            if F_FALL0 + 1.2 <= u < F_IMPACT:
                amp += 6 * prog(u, F_FALL0 + 1.2, F_IMPACT - F_FALL0 - 1.2)
            if u >= F_IMPACT:
                amp += 30 * (1 - prog(u, F_IMPACT, 1.1))
        elif seg == "twist":
            amp += 4 * (1 - prog(u, 0.0, 0.4))
        return C.shake_offset(t, amp, seed=6)

    # ------------------------------------------------------------------ backdrop (world space)
    def hole_open(self, t):
        return t >= FINAL_T0 + self.f_ceil and t < OUTRO_T0

    def draw_sky(self, ctx, t, view):
        x0, y0, x1, y1 = view
        if y0 > ROOF_TOP:
            return
        g = cairo.LinearGradient(0, SKY_TOP, 0, ROOF_TOP)
        for q, col in ((0.0, "#010208"), (0.18, "#03061a"), (0.33, "#0d1a4d"), (0.52, "#2a5fc8"),
                       (0.78, "#61b2ff"), (1.0, "#a6e1ff")):
            g.add_color_stop_rgb(q, *hex_rgb(col))
        ctx.rectangle(x0 - 20, y0 - 20, x1 - x0 + 40, min(y1, ROOF_TOP) - y0 + 40)
        ctx.set_source(g)
        ctx.fill()
        if y0 < -5600:
            for sx, sy, r, ph in self.stars:
                if sx < x0 or sx > x1 or sy < y0 or sy > y1:
                    continue
                a = clamp((-5600 - sy) / 1400) * (0.45 + 0.55 * abs(math.sin(t * 1.4 + ph)))
                ctx.new_path()
                ctx.arc(sx, sy, r, 0, 2 * math.pi)
                ctx.set_source_rgba(1, 1, 0.95, a)
                ctx.fill()
            mx, my = -190.0, SKY_TOP + 380
            if my + 260 > y0 and my - 260 < y1:
                rg = cairo.RadialGradient(mx, my, 60, mx, my, 260)
                rg.add_color_stop_rgba(0, 1, 0.97, 0.85, 0.3)
                rg.add_color_stop_rgba(1, 1, 0.97, 0.85, 0)
                ctx.arc(mx, my, 260, 0, 2 * math.pi)
                ctx.set_source(rg)
                ctx.fill()
                ctx.arc(mx, my, 92, 0, 2 * math.pi)
                ctx.set_source_rgb(*hex_rgb("#f4efe1"))
                ctx.fill()
                for cx_, cy_, cr in ((-28, -20, 18), (30, 18, 13), (14, -40, 9), (-30, 36, 11)):
                    ctx.arc(mx + cx_, my + cy_, cr, 0, 2 * math.pi)
                    ctx.set_source_rgba(0.75, 0.72, 0.62, 0.45)
                    ctx.fill()
        for bx, by, s, ph in self.birds:
            if by < y0 - 40 or by > y1 + 40:
                continue
            x = bx + 40 * math.sin(t * 0.7 + ph)
            fl = 12 * math.sin(t * 9 + ph)
            ctx.move_to(x - 22 * s, by - fl * s)
            ctx.curve_to(x - 12 * s, by - 6 * s, x - 6 * s, by - 2 * s, x, by + 4 * s)
            ctx.curve_to(x + 6 * s, by - 2 * s, x + 12 * s, by - 6 * s, x + 22 * s, by - fl * s)
            ctx.set_source_rgba(0.1, 0.12, 0.2, 0.85)
            ctx.set_line_width(4)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()
        for cx_, cy_, s, ph in self.clouds:
            if cy_ < y0 - 200 or cy_ > y1 + 200:
                continue
            draw_cloud(ctx, cx_ + 14 * math.sin(t * 0.3 + ph), cy_, s, 0.95)
        py = -4300.0
        if py > y0 - 150 and py < y1 + 150:
            draw_plane(ctx, -230 + 95 * (t - FINAL_T0), py, 1.1)

    def draw_roof(self, ctx, t, view):
        x0, y0, x1, y1 = view
        if y0 > CEIL_Y + 20 or y1 < ROOF_TOP - 10:
            return
        hole = self.hole_open(t)

        def band(ya, yb, fill, outline=True):
            segs = [(x0 - 20, x1 + 20)]
            if hole:
                segs = [(x0 - 20, -HOLE_W * 0.82), (HOLE_W * 0.82, x1 + 20)]
            for a, b in segs:
                if b <= a:
                    continue
                ctx.rectangle(a, ya, b - a, yb - ya)
            ctx.set_source_rgb(*hex_rgb(fill))
            ctx.fill()

        if hole:   # daylight through the hole
            hw = HOLE_W * 0.82 + 2
            ctx.rectangle(-hw, ROOF_TOP - 2, 2 * hw, CEIL_Y - ROOF_TOP + 4)
            ctx.set_source_rgb(*hex_rgb("#bfe9ff"))
            ctx.fill()
            for j in range(5):
                xx = -hw + (j + 0.5) * 2 * hw / 5
                ctx.move_to(xx - 6, ROOF_TOP)
                ctx.line_to(xx + 6, ROOF_TOP)
                ctx.line_to(xx + 14, CEIL_Y)
                ctx.line_to(xx - 14, CEIL_Y)
                ctx.close_path()
            ctx.set_source_rgba(1, 1, 1, 0.35)
            ctx.fill()
        band(ROOF_TOP, SLAB_TOP, "#4b3a5a")
        band(SLAB_TOP, CEIL_Y, "#9aa3b5")
        band(CEIL_Y - 10, CEIL_Y, "#eef2f7")
        # shingle and slab texture
        for xx in np.arange(math.floor(x0 / 48) * 48, x1 + 48, 48):
            if hole and abs(xx) < HOLE_W * 0.82 + 30:
                continue
            ctx.move_to(xx, ROOF_TOP)
            ctx.line_to(xx, SLAB_TOP)
        ctx.set_source_rgba(0, 0, 0, 0.25)
        ctx.set_line_width(2)
        ctx.stroke()
        ctx.move_to(x0 - 20, ROOF_TOP + 0.5)
        ctx.line_to(x1 + 20, ROOF_TOP + 0.5)
        ctx.move_to(x0 - 20, CEIL_Y - 0.5)
        ctx.line_to(x1 + 20, CEIL_Y - 0.5)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        if hole:   # jagged broken edges around the hole
            for sgn in (-1, 1):
                ex = sgn * HOLE_W * 0.82
                ctx.move_to(ex, ROOF_TOP)
                for j in range(1, 9):
                    yy = ROOF_TOP + (CEIL_Y - ROOF_TOP) * j / 8
                    ctx.line_to(ex - sgn * (14 if j % 2 else -4), yy)
                ctx.line_to(ex + sgn * 30, CEIL_Y)
                ctx.line_to(ex + sgn * 30, ROOF_TOP)
                ctx.close_path()
                ctx.set_source_rgb(*hex_rgb("#7d8699"))
                ctx.fill_preserve()
                ctx.set_source_rgb(*OUTLINE)
                ctx.set_line_width(2.5)
                ctx.stroke()

    def draw_room(self, ctx, t, view):
        x0, y0, x1, y1 = view
        if y0 > 200 or y1 < CEIL_Y:
            return
        top = max(CEIL_Y, y0 - 20)
        g = cairo.LinearGradient(0, CEIL_Y, 0, WAINSCOT_Y)
        g.add_color_stop_rgb(0, *hex_rgb("#7fcfc0"))
        g.add_color_stop_rgb(1, *hex_rgb("#a9e4d8"))
        ctx.rectangle(x0 - 20, top, x1 - x0 + 40, WAINSCOT_Y - top)
        ctx.set_source(g)
        ctx.fill()
        for xx in np.arange(math.floor(x0 / 90) * 90, x1 + 90, 90):   # faint wallpaper stripes
            ctx.rectangle(xx, top, 34, WAINSCOT_Y - top)
        ctx.set_source_rgba(1, 1, 1, 0.07)
        ctx.fill()
        ctx.rectangle(x0 - 20, WAINSCOT_Y, x1 - x0 + 40, 200 - WAINSCOT_Y)
        ctx.set_source_rgb(*hex_rgb("#4f9e92"))
        ctx.fill()
        for xx in np.arange(math.floor(x0 / 60) * 60, x1 + 60, 60):
            ctx.move_to(xx, WAINSCOT_Y + 14)
            ctx.line_to(xx, 200)
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.set_line_width(3)
        ctx.stroke()
        C.rounded_rect(ctx, x0 - 20, WAINSCOT_Y - 6, x1 - x0 + 40, 14, 4)
        ctx.set_source_rgb(*hex_rgb("#f8fafc"))
        ctx.fill()
        self.draw_window(ctx, t)
        self.draw_clock(ctx, t)
        self.draw_ruler(ctx)
        # light through the hole after the final apple has gone through the roof
        if self.hole_open(t):
            q = clamp((t - FINAL_T0 - self.f_ceil) / 0.6)
            ctx.move_to(-HOLE_W * 0.8, CEIL_Y)
            ctx.line_to(HOLE_W * 0.8, CEIL_Y)
            ctx.line_to(230, REST_Y)
            ctx.line_to(-230, REST_Y)
            ctx.close_path()
            lg = cairo.LinearGradient(0, CEIL_Y, 0, REST_Y)
            lg.add_color_stop_rgba(0, 1, 0.98, 0.85, 0.42 * q)
            lg.add_color_stop_rgba(1, 1, 0.98, 0.85, 0.06 * q)
            ctx.set_source(lg)
            ctx.fill()
            for mx, ph0, ph1 in self.motes:
                yy = CEIL_Y + ((ph0 + t * 0.05) % 1) * (REST_Y - CEIL_Y)
                xx = mx * (0.6 + 0.4 * (yy - CEIL_Y) / (REST_Y - CEIL_Y)) + 8 * math.sin(t + ph1)
                ctx.arc(xx, yy, 2.4, 0, 2 * math.pi)
                ctx.set_source_rgba(1, 1, 0.9, 0.5 * q)
                ctx.fill()
        for lx in LAMP_X:
            self.draw_lamp(ctx, lx)

    def draw_window(self, ctx, t):
        C.rounded_rect(ctx, WIN_X0 - 12, WIN_Y0 - 12, WIN_X1 - WIN_X0 + 24, WIN_Y1 - WIN_Y0 + 24, 10)
        ctx.set_source_rgb(*hex_rgb("#f8fafc"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.save()
        ctx.rectangle(WIN_X0, WIN_Y0, WIN_X1 - WIN_X0, WIN_Y1 - WIN_Y0)
        ctx.clip()
        g = cairo.LinearGradient(0, WIN_Y0, 0, WIN_Y1)
        g.add_color_stop_rgb(0, *hex_rgb("#5fb0ff"))
        g.add_color_stop_rgb(1, *hex_rgb("#bfe8ff"))
        ctx.set_source(g)
        ctx.paint()
        draw_cloud(ctx, WIN_X0 + 60 + 10 * math.sin(t * 0.4), WIN_Y0 + 70, 0.55)
        for bx, by, r in ((WIN_X1 - 40, WIN_Y1 - 40, 70), (WIN_X1 - 100, WIN_Y1 - 10, 58), (WIN_X0 + 20, WIN_Y1, 50)):
            ctx.arc(bx, by, r, 0, 2 * math.pi)
            ctx.set_source_rgb(*hex_rgb("#3fa34d"))
            ctx.fill()
        ctx.restore()
        ctx.rectangle((WIN_X0 + WIN_X1) / 2 - 5, WIN_Y0, 10, WIN_Y1 - WIN_Y0)
        ctx.rectangle(WIN_X0, (WIN_Y0 + WIN_Y1) / 2 - 5, WIN_X1 - WIN_X0, 10)
        ctx.set_source_rgb(*hex_rgb("#f8fafc"))
        ctx.fill()
        C.rounded_rect(ctx, WIN_X0 - 22, WIN_Y1 + 8, WIN_X1 - WIN_X0 + 44, 16, 5)
        ctx.set_source_rgb(*hex_rgb("#e2e8f0"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(2.5)
        ctx.stroke()

    def draw_clock(self, ctx, t):
        x, y, r = CLOCK_X, CLOCK_Y, 52
        ctx.arc(x, y, r + 8, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#334155"))
        ctx.fill()
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#fffdf7"))
        ctx.fill()
        for j in range(12):
            a = j * math.pi / 6
            ctx.move_to(x + 0.78 * r * math.sin(a), y - 0.78 * r * math.cos(a))
            ctx.line_to(x + 0.92 * r * math.sin(a), y - 0.92 * r * math.cos(a))
        ctx.set_source_rgb(*hex_rgb("#334155"))
        ctx.set_line_width(3)
        ctx.stroke()
        for a, ln, w in ((-0.55, 0.5, 6), (2.2, 0.75, 4)):
            ctx.move_to(x, y)
            ctx.line_to(x + ln * r * math.sin(a), y - ln * r * math.cos(a))
            ctx.set_line_width(w)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()
        sa = math.floor(t) * math.pi / 30
        ctx.move_to(x, y)
        ctx.line_to(x + 0.85 * r * math.sin(sa), y - 0.85 * r * math.cos(sa))
        ctx.set_source_rgb(*hex_rgb("#e11d48"))
        ctx.set_line_width(2)
        ctx.stroke()
        ctx.arc(x, y, 5, 0, 2 * math.pi)
        ctx.fill()

    def draw_ruler(self, ctx):
        x = RULER_X
        ctx.rectangle(x - 18, CEIL_Y, 36, TOP_BACK - CEIL_Y)
        ctx.set_source_rgb(*hex_rgb("#fde68a"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(2.5)
        ctx.stroke()
        k = 1
        while REST_Y - k * FT / 2 > CEIL_Y + 10:
            yy = REST_Y - k * FT / 2
            full = k % 2 == 0
            ctx.move_to(x + 18, yy)
            ctx.line_to(x + (-6 if full else 6), yy)
            k += 1
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        for f in range(1, 11):
            yy = REST_Y - f * FT
            if yy < CEIL_Y + 20:
                break
            spr = self.S.text(f"{f}", 24, font="inter", fill="#1a1030")
            C.draw_sprite(ctx, spr, x - 4, yy - 16, 1.0)

    def draw_lamp(self, ctx, lx):
        ctx.move_to(lx, CEIL_Y)
        ctx.line_to(lx, CEIL_Y + 64)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        rg = cairo.RadialGradient(lx, CEIL_Y + 96, 4, lx, CEIL_Y + 96, 120)
        rg.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.45)
        rg.add_color_stop_rgba(1, 1, 0.95, 0.7, 0)
        ctx.arc(lx, CEIL_Y + 96, 120, 0, 2 * math.pi)
        ctx.set_source(rg)
        ctx.fill()
        ctx.move_to(lx - 44, CEIL_Y + 96)
        ctx.curve_to(lx - 40, CEIL_Y + 66, lx - 20, CEIL_Y + 60, lx, CEIL_Y + 60)
        ctx.curve_to(lx + 20, CEIL_Y + 60, lx + 40, CEIL_Y + 66, lx + 44, CEIL_Y + 96)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#f97316"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(2.5)
        ctx.stroke()
        ctx.arc(lx, CEIL_Y + 98, 9, 0, math.pi)
        ctx.set_source_rgb(*hex_rgb("#fff7c2"))
        ctx.fill()

    def draw_counter(self, ctx, view):
        x0, y0, x1, y1 = view
        if y1 < TOP_BACK:
            return
        ctx.move_to(x0 - 20, TOP_BACK)
        ctx.line_to(x1 + 20, TOP_BACK)
        ctx.line_to(x1 + 20, 0)
        ctx.line_to(x0 - 20, 0)
        ctx.close_path()
        g = cairo.LinearGradient(0, TOP_BACK, 0, 0)
        g.add_color_stop_rgb(0, *hex_rgb("#f6dfb4"))
        g.add_color_stop_rgb(1, *hex_rgb("#ecc98f"))
        ctx.set_source(g)
        ctx.fill()
        ctx.rectangle(x0 - 20, 0, x1 - x0 + 40, 16)
        ctx.set_source_rgb(*hex_rgb("#c98b4a"))
        ctx.fill()
        ctx.rectangle(x0 - 20, 16, x1 - x0 + 40, max(10, y1 - 16 + 20))
        fg = cairo.LinearGradient(0, 16, 0, 360)
        fg.add_color_stop_rgb(0, *hex_rgb("#9c5a2b"))
        fg.add_color_stop_rgb(1, *hex_rgb("#6e3b1a"))
        ctx.set_source(fg)
        ctx.fill()
        for xx in np.arange(math.floor(x0 / 120) * 120, x1 + 120, 120):
            C.rounded_rect(ctx, xx + 12, 40, 96, 210, 10)
        ctx.set_source_rgba(0, 0, 0, 0.16)
        ctx.fill()
        for xx in np.arange(math.floor(x0 / 120) * 120, x1 + 120, 120):
            C.rounded_rect(ctx, xx + 12, 40, 96, 210, 10)
        ctx.set_source_rgba(1, 1, 1, 0.08)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.move_to(x0 - 20, TOP_BACK)
        ctx.line_to(x1 + 20, TOP_BACK)
        ctx.move_to(x0 - 20, 0)
        ctx.line_to(x1 + 20, 0)
        ctx.move_to(x0 - 20, 16)
        ctx.line_to(x1 + 20, 16)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()

    # ------------------------------------------------------------------ characters
    def ready(self, i, t):
        return shifted(KP["ready"], tilt=3 * math.sin(t * 2.2 + i * 1.7), la=3 * math.sin(t * 2.2 + 2 * i),
                       ra=3 * math.sin(t * 2.2 + 2 * i + 1))

    def bystander(self, i, seg, k, u, t):
        """(pose, face, dy) of a player who isn't acting right now."""
        rd = self.ready(i, t)
        if seg in ("hook", "outro"):
            return rd, HOOK_FACE, 0.0
        if seg == "twist":
            if i == self.fi:
                return rd, "😋", lerp(150.0, 0.0, ease_out_back(prog(u, TW_POP, 0.35), 1.4))
            return shifted(rd, tilt=5 * math.sin(t * 3 + i)), "🤤", 0.0
        if seg == "final":
            if u < F_GO:
                return rd, "😨", 0.0
            if u < F_HIT:
                return shifted(rd, tilt=2 * math.sin(u * 30)), "😬", 0.0
            if u < F_LAUNCH + 0.9:
                return mix(rd, KP["look_up"], ease_in_out(prog(u, F_HIT, 0.3))), "😮", 0.0
            if u < F_FALL0 + 0.6:
                return KP["look_up"], "😳", 0.0
            if u < F_IMPACT:
                return mix(KP["look_up"], KP["cover"], ease_out_back(prog(u, F_FALL0 + 0.6, 0.35))), "😱", 0.0
            return mix(KP["cover"], rd, ease_in_out(prog(u, F_IMPACT + 0.9, 0.5))), "😵", 0.0
        p = self.plans[k]
        ev = p["ev"]
        face = "😐"
        pose = rd
        if u >= p["U_HIT"]:
            face = "😮"
            if ev in ("splat", "snap"):
                face = "😂" if u >= p["U_HIT"] + 0.25 else "😮"
            if ev == "multi":
                face = "😳" if u < p["U_EXIT"] else "😂"
            if ev == "ceiling":
                face = "😳"
                pose = mix(rd, KP["look_up"], ease_in_out(prog(u, p["U_HIT"], 0.3)))
                if u >= p["U_RES"]:
                    face = "😂"
            if ev == "bounce" and u >= p["U_APEX"]:
                face = "🤩" if p["record"] else "😮"
        if u >= p["D"] - 0.35:
            face = "😐"
        return pose, face, 0.0

    def actor(self, p, u, t):
        """(pose, face, holding) of the player taking a turn."""
        pose = self.throw_pose(p, u, t)
        ev = p["ev"]
        held = u < U_REL
        if u < U_RAISE:
            face = "😎" if ev == "splat" else "😏"
        elif u < p["U_HIT"]:
            face = "😤"
        else:
            face = "😆"
            if ev == "bounce":
                face = "🤩" if (p["record"] and u >= p["U_APEX"]) else "😆"
            if ev == "splat":
                face = "😳" if u < p["U_HIT"] + 0.6 else "😭"
                if u >= p["U_HIT"] + 0.6:
                    pose = mix(pose, side_pose("facepalm", p["side"]), ease_in_out(prog(u, p["U_HIT"] + 0.6, 0.3)))
            if ev == "snap":
                face = "😱" if u < p["U_SNAP"] + 0.7 else "😑"
            if ev == "multi":
                face = "😳" if u < p["U_EXIT"] else "😱"
            if ev == "ceiling":
                face = "😳" if u < p["U_RES"] else "😅"
                pose = mix(pose, KP["look_up"], ease_in_out(prog(u, p["U_HIT"] + 0.3, 0.3)))
        if u >= p["D"] - 0.35:
            face = "😐"
        return pose, face, held

    def draw_person(self, ctx, z, t, pose, col, face, px, dy=0.0, sq=0.0):
        S = solve(pose, HUMAN)
        ctx.save()
        ctx.translate(px, PELVIS_Y + dy)
        if sq:
            ctx.scale(1 + 0.2 * sq, 1 - 0.22 * sq)
        ctx.scale(PSCALE, PSCALE)
        R = HUMAN
        lw = R["limb_w"]
        self._torso(ctx, S, col)
        for kk, hd in (("L", "hL"), ("R", "hR")):
            stroke2(ctx, [S["s" + kk], S["e" + kk], S[hd]], lw, col)
        for hd in ("hL", "hR"):
            dot(ctx, S[hd], R["hand_r"], "#f8fafc")
        eff = PSCALE * z
        q = max(0.3, round(eff * 20) / 20)
        size = int(round(2 * R["head_r"] * 1.08 * q))
        spr = self.S.emoji(face, size)
        C.draw_sprite(ctx, spr, S["head"][0], S["head"][1], 1 / q, rot=math.radians(S["T"] + S["tilt"]))
        ctx.restore()
        return S

    def _torso(self, ctx, S, col):
        R = HUMAN
        w = R["torso_w"]
        h = R["torso_len"] + w * 0.3
        ctx.save()
        ctx.translate(*S["tc"])
        ctx.rotate(math.radians(S["T"]))
        C.rounded_rect(ctx, -w / 2, -h / 2, w, h, w * 0.42)
        path = ctx.copy_path()
        g = cairo.LinearGradient(-w / 2, -h / 2, w / 2, h / 2)
        g.add_color_stop_rgb(0, *shade(col, 1.15))
        g.add_color_stop_rgb(1, *shade(col, 0.8))
        ctx.set_source(g)
        ctx.fill()
        ctx.save()
        ctx.append_path(path)
        ctx.clip()
        ctx.arc(0, -h / 2 - 2, w * 0.26, 0, math.pi)
        ctx.set_source_rgb(*hex_rgb("#f8fafc"))
        ctx.fill()
        ctx.arc(0, -h / 2 - 2, w * 0.17, 0, math.pi)
        ctx.set_source_rgb(*shade(col, 0.7))
        ctx.fill()
        ctx.rectangle(-w, h * 0.18, 2 * w, h * 0.12)
        ctx.set_source_rgba(1, 1, 1, 0.85)
        ctx.fill()
        ctx.restore()
        ctx.append_path(path)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.restore()

    def held_center(self, p, pose):
        hx, hy = self.hand_at(p["i"], p["side"], pose)
        return hx, hy - AR * 0.95 * TS

    # ------------------------------------------------------------------ apples and effects in the world
    def draw_turn_apple(self, ctx, p, u, t, alpha=1.0):
        st = self.apple_at(p, u)
        if st is None:
            return
        if st.get("splat") is not None:
            q = st["splat"]
            if q < 1:
                draw_apple(ctx, st["x"], st["y"] + 14 * q * TS, TS, 0, legs=False, squash=0.75 * q, alpha=alpha)
            draw_puddle(ctx, st["x"], REST_Y + 2, clamp(q * 1.3) * TS, p["seed"])
            return
        draw_apple(ctx, st["x"], st["y"], TS, p["n"], rot=st["rot"], comp=st["comp"], legs=st["legs"],
                   seed=p["seed"], alpha=alpha, squash=st.get("squash", 0.0), broken=st.get("broken", False))

    def draw_particles(self, ctx, p, u):
        if p["ev"] == "splat":
            d = u - p["U_HIT"]
            if 0 <= d < 0.32:   # a splash burst
                q = d / 0.32
                ctx.save()
                ctx.translate(p["xr"], REST_Y - 30)
                ctx.scale(0.5 + 1.1 * ease_out_cubic(q), 0.5 + 0.9 * ease_out_cubic(q))
                for j in range(24):
                    a = j * math.pi / 12
                    r = 92 if j % 2 == 0 else 46
                    ctx.line_to(r * math.cos(a), r * 0.7 * math.sin(a) - (18 if math.sin(a) < 0 else 0))
                ctx.close_path()
                ctx.restore()
                ctx.set_source_rgba(*hex_rgb("#f2c75c"), 1 - q)
                ctx.fill_preserve()
                ctx.set_source_rgba(*OUTLINE, 1 - q)
                ctx.set_line_width(3)
                ctx.stroke()
            if 0 <= d < 1.0:
                for vx, vy, r, col in p["drops"]:
                    x = p["xr"] + vx * d
                    y = REST_Y - 10 + vy * d + 0.5 * G * d * d
                    if y > 400:
                        continue
                    ctx.arc(x, y, r, 0, 2 * math.pi)
                    ctx.set_source_rgb(*hex_rgb(col))
                    ctx.fill_preserve()
                    ctx.set_source_rgb(*OUTLINE)
                    ctx.set_line_width(2)
                    ctx.stroke()
        if p["ev"] == "snap":
            d = u - p["U_SNAP"]
            if 0 <= d < 1.4:
                for vx, vy, vr, r0, off in p["pieces"]:
                    x = p["xr"] + off * 50 + vx * d
                    y = REST_Y - 20 + vy * d + 0.5 * G * d * d
                    if y > 500:
                        continue
                    a = r0 + vr * d
                    dx, dy = 22 * math.cos(a), 22 * math.sin(a)
                    fork_handle(ctx, x - dx, y - dy, x + dx, y + dy, tines=False)

    def draw_impact(self, ctx, x, y, u0, u, scale=1.0):
        d = u - u0
        if d < 0 or d > 0.4:
            return
        a = 1 - d / 0.4
        for j in range(12):
            ang = math.pi + j * math.pi / 11
            r0, r1 = (40 + 160 * d) * scale, (70 + 260 * d) * scale
            ctx.move_to(x + r0 * math.cos(ang), y + r0 * 0.4 * math.sin(ang))
            ctx.line_to(x + r1 * math.cos(ang), y + r1 * 0.4 * math.sin(ang))
        ctx.set_source_rgba(1, 1, 1, 0.75 * a)
        ctx.set_line_width(5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

    def draw_stuck(self, ctx, t, seg, k):
        if seg in ("hook", "outro"):
            return
        for t_stick, p in self.stuck:
            if t < t_stick:
                continue
            if seg == "turn" and k == p["k"]:
                continue   # drawn by the turn itself
            draw_apple(ctx, p["xr"], p["stick_y"], TS, p["n"], rot=math.pi, seed=p["seed"])

    def draw_stains(self, ctx, t, seg, k):
        if seg in ("hook", "outro", "twist"):
            return
        if seg == "final" and t >= FINAL_T0 + F_IMPACT:
            return
        for t_hit, x, sd in self.stains:
            if t < t_hit + 0.2:
                continue
            if seg == "turn" and self.plans[k]["ev"] == "splat" and abs(self.plans[k]["T0"] + self.plans[k]["U_HIT"] - t_hit) < 1e-6:
                continue
            draw_puddle(ctx, x, REST_Y + 2, TS, sd)

    def draw_smoke(self, ctx, t):
        seg, k, u = self.segment(t)
        if seg == "final":
            d = u - F_IMPACT
            fade = 1.0
        elif seg == "twist":
            d = F_DUR - F_IMPACT + u
            fade = 1 - ease_in_out(prog(u, 0.05, 1.25))
        else:
            return
        if d < 0 or fade <= 0.01:
            return
        puffs = []
        for dx, dy, r0, vx, vy, ph in self.smoke:
            r = r0 * (0.6 + 0.9 * math.sqrt(min(d, 3.0))) * (1 + 0.6 * (1 - fade))
            x = dx * (1 + 0.6 * d) + vx * d * 0.3 + (1 - fade) * dx * 2.2
            y = REST_Y + dy + vy * d * 0.4 - (1 - fade) * 120
            puffs.append((x, y, r, ph))
        ctx.push_group()
        for x, y, r, ph in puffs:   # outline
            ctx.new_sub_path()
            ctx.arc(x, y, r + 4, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#4b4b5e"))
        ctx.fill()
        for x, y, r, ph in puffs:   # shade
            ctx.new_sub_path()
            ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#9a9aad"))
        ctx.fill()
        for x, y, r, ph in puffs:   # lit tops
            ctx.new_sub_path()
            ctx.arc(x - r * 0.12, y - r * 0.16, r * 0.82, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#d9d9e3"))
        ctx.fill()
        for x, y, r, ph in puffs:
            ctx.new_sub_path()
            ctx.arc(x - r * 0.3, y - r * 0.36, r * 0.32, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#f4f4f8"))
        ctx.fill()
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(fade)

    def draw_debris(self, ctx, t):
        seg, k, u = self.segment(t)
        if seg != "final":
            return
        d = u - self.f_ceil
        if 0 <= d < 2.2:
            for dx, dy, vx, vy, r, a0, va_ in self.debris:
                x = dx + vx * d
                y = CEIL_Y + dy + vy * d + 0.5 * G * 0.6 * d * d
                if y > REST_Y:
                    continue
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(a0 + va_ * d)
                ctx.rectangle(-r, -r * 0.6, 2 * r, 1.2 * r)
                ctx.restore()
                ctx.set_source_rgb(*hex_rgb("#9aa3b5"))
                ctx.fill_preserve()
                ctx.set_source_rgb(*OUTLINE)
                ctx.set_line_width(2)
                ctx.stroke()
        d = u - F_IMPACT
        if 0 <= d < 1.6:
            for vx, vy, r, a0, va_ in self.chips:
                x = vx * d
                y = REST_Y - 20 + vy * d + 0.5 * G * d * d
                if y > 400:
                    continue
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(a0 + va_ * d)
                ctx.rectangle(-r, -r * 0.5, 2 * r, r)
                ctx.restore()
                ctx.set_source_rgb(*hex_rgb("#c98b4a"))
                ctx.fill_preserve()
                ctx.set_source_rgb(*OUTLINE)
                ctx.set_line_width(2)
                ctx.stroke()

    def draw_world(self, ctx, t, z, view):
        seg, k, u = self.segment(t)
        self.draw_sky(ctx, t, view)
        self.draw_roof(ctx, t, view)
        self.draw_room(ctx, t, view)
        self.draw_stuck(ctx, t, seg, k)
        # who is acting
        actor = None
        if seg == "turn":
            actor = self.plans[k]["i"]
        elif seg == "final":
            actor = self.fi
        tags = []
        mega_behind = None
        mega_front = None
        if seg == "final" and u < F_SLAM + 0.08:
            c, _ = self.mega_hold(min(u, F_SLAM))
            if u >= F_SLAM:
                st = self.final_apple(u)
                c = (st["x"], st["y"]) if st else c
            glow = prog(u, F_INTRO, 0.6) * (1 - prog(u, F_SLAM, 0.2)) * (0.75 + 0.25 * prog(u, F_GO, 0.8))
            sc = ease_out_back(prog(u, F_INTRO, 0.4), 1.6)
            if c[1] < -170:
                mega_behind = (c, glow, sc)
            else:
                mega_front = (c, glow, sc)
        if mega_behind:
            self.draw_mega_held(ctx, t, *mega_behind)
        for i in range(3):
            col = self.players[i]["color"]
            if i == actor:
                continue
            pose, face, dy = self.bystander(i, seg, k, u, t)
            self.draw_person(ctx, z, t, pose, col, face, HOME_X[i], dy)
        if seg == "turn":
            p = self.plans[k]
            pose, face, held = self.actor(p, u, t)
            sq = 0.5 * (1 - prog(u, p["U_HIT"], 0.25)) if u >= p["U_HIT"] else 0.0
            S = self.draw_person(ctx, z, t, pose, self.players[p["i"]]["color"], face, HOME_X[p["i"]], sq=sq)
            self._held = (p, pose, S) if held else None
        elif seg == "final":
            pose, face, dy, sq = self.final_actor(u, t)
            self.draw_person(ctx, z, t, pose, self.players[self.fi]["color"], face, HOME_X[self.fi], dy, sq)
            self._held = None
        else:
            self._held = None
        self.draw_counter(ctx, view)
        self.draw_stains(ctx, t, seg, k)
        if seg == "hook":
            st = self.hook_apple(u)
            if st:
                draw_apple(ctx, st["x"], st["y"], TS, 4, comp=st["comp"], seed=3,
                           alpha=1 - prog(u, 2.55, 0.35))
                self.draw_impact(ctx, st["x"], REST_Y, 0.57, u, 0.8)
        if seg == "turn":
            p = self.plans[k]
            alpha = 1.0
            if p["ev"] not in ("ceiling", "splat"):
                alpha = 1 - prog(u, p["D"] - 0.3, 0.25)
            if self._held:
                pose = self._held[1]
                cx, cy = self.held_center(p, pose)
                pin = ease_out_back(prog(u, 0.0, 0.3), 1.6)
                draw_apple(ctx, cx, cy, TS * pin, p["n"], seed=p["seed"])
                hx, hy = self.hand_at(p["i"], p["side"], pose)
                dot(ctx, (hx, hy), HUMAN["hand_r"] * PSCALE, "#f8fafc")
            else:
                self.draw_turn_apple(ctx, p, u, t, alpha)
            self.draw_particles(ctx, p, u)
            self.draw_impact(ctx, p["xr"], REST_Y, p["U_HIT"], u, 0.9)
            if p["ev"] == "ceiling" and u >= p["U_STICK"]:
                self.draw_impact(ctx, p["xr"], CEIL_Y + 6, p["U_STICK"], u, 0.8)
            if p["ev"] == "bounce" and p["record"]:
                tags.append(("rec", p))
        if seg == "final":
            if mega_front:
                self.draw_mega_held(ctx, t, *mega_front)
            st = self.final_apple(u)
            if st and u >= F_SLAM + 0.08:
                heat = st["heat"]
                if heat > 0:
                    draw_fire(ctx, st["x"], st["y"], AR * MEGA_S * 1.2, heat, t)
                draw_apple(ctx, st["x"], st["y"], MEGA_S, MEGA_N, rot=st.get("rot", 0.0), comp=st["comp"],
                           seed=5, heat=heat)
                if F_APEX <= u < F_FALL0:
                    d = u - F_APEX
                    for j in range(4):
                        a = d * 2 + j * 1.57
                        sparkle(ctx, st["x"] + 190 * math.cos(a), st["y"] + 150 * math.sin(a), 14, 0.8)
            self.draw_impact(ctx, 0.0, REST_Y, F_HIT, u, 1.6)
            self.draw_debris(ctx, t)
            if u >= F_IMPACT - 0.02:
                self.draw_shockwave(ctx, u - F_IMPACT)
                draw_pie(ctx, 0.0, REST_Y + 4, 1.0, t, steam=0.0)
        if seg == "twist":
            draw_pie(ctx, 0.0, REST_Y + 4, 1.0, t, steam=1.0)
            if u < 2.0:
                for j in range(6):
                    a = j * 1.05 + u * 1.5
                    sparkle(ctx, 170 * math.cos(a), -70 + 60 * math.sin(a), 16 * (1 - prog(u, 1.2, 0.8)), 0.9)
        self.draw_smoke(ctx, t)
        return tags

    def draw_mega_held(self, ctx, t, c, glow, sc=1.0):
        if glow > 0.01:
            rays(ctx, c[0], c[1], 320 * glow, t * 1.4, "#ffd60a", min(1.0, glow * 1.3))
        draw_apple(ctx, c[0], c[1], MEGA_S * sc, MEGA_N, seed=5)

    def draw_shockwave(self, ctx, d):
        if d < 0 or d > 0.8:
            return
        r = 60 + 900 * d
        ctx.save()
        ctx.translate(0, REST_Y)
        ctx.scale(1, 0.35)
        ctx.arc(0, 0, r, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(1, 0.9, 0.6, 0.8 * (1 - d / 0.8))
        ctx.set_line_width(14 * (1 - d / 0.8) + 2)
        ctx.stroke()

    def final_actor(self, u, t):
        """The middle player in the final: (pose, face, dy, squash)."""
        if u < F_SLAM + 0.16:
            _, pose = self.mega_hold(u)
            face = "😤"
            if u < F_GO:
                face = "😏" if u < F_INTRO + 0.6 else "😤"
            return pose, face, 0.0, (0.4 * (1 - prog(u, F_HIT, 0.25)) if u >= F_HIT else 0.0)
        pose = mix(KP["mega_slam"], KP["look_up"], ease_in_out(prog(u, F_HIT + 0.2, 0.4)))
        face = "😮"
        if u >= F_LAUNCH + 1.0:
            face = "😳"
        if u >= F_FALL0 + 0.6:
            pose = mix(pose, KP["cover"], ease_out_back(prog(u, F_FALL0 + 0.6, 0.35)))
            face = "😱"
        dy = 0.0
        if u >= F_DUCK:
            dy = 170 * ease_in_cubic(prog(u, F_DUCK, 0.3))
        return pose, face, dy, 0.0

    # ------------------------------------------------------------------ screen-space effects
    def speed_lines(self, ctx, t):
        seg, k, u = self.segment(t)
        if seg != "final":
            return
        v = 0.0
        if F_LAUNCH <= u < F_APEX:
            v = self.f_v0 - G * (u - F_LAUNCH)
        elif F_FALL0 <= u < F_IMPACT:
            v = G * (u - F_FALL0)
        a = clamp((v - 1200) / 4000)
        if a <= 0.01:
            return
        up = u < F_APEX
        for x, ph, ln in self.lines:
            q = (ph + t * 2.6) % 1.0
            y = (q if not up else 1 - q) * (H + 400) - 200
            ctx.move_to(x, y)
            ctx.line_to(x, y + ln * (0.6 + a))
        ctx.set_source_rgba(1, 1, 1, 0.45 * a)
        ctx.set_line_width(4)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

    def draw_confetti(self, ctx, t):
        dt = t - (TWIST_T0 + TW_REVEAL)
        if dt < 0 or dt > 3.2:
            return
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

    def flash(self, ctx, a, rgb=(1, 1, 1)):
        if a > 0.003:
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source_rgba(*rgb, min(1.0, a))
            ctx.fill()

    # ------------------------------------------------------------------ UI
    def label(self, text, color, size=82):
        key = ("lab", text, color, size)

        def mk():
            hi = "#ffffff" if color.lower() == "#ffd60a" else "#ffd60a"
            plain = text.replace("*", "")
            for s in (size, size - 8, size - 16, size - 24):
                if C.pil_font("anton", s).getlength(plain) <= 630:
                    return rich_block(text, s, 640, base=color, hi=hi, stroke=8, shadow=5)
            return rich_block(text, size - 24, 640, base=color, hi=hi, stroke=8, shadow=5)

        return self.S.get(key, mk)

    def head(self, ctx, t, items, alpha=1.0):
        cur = None
        for it in items:
            if t >= it[0]:
                cur = it
        if cur is None or alpha <= 0.01 or not cur[1]:
            return
        t0, text, color = cur[:3]
        shake = cur[3] if len(cur) > 3 else 0
        p = prog(t, t0, 0.28)
        s = 0.55 + 0.45 * ease_out_back(p)
        dx, dy = C.shake_offset(t, shake, seed=3)
        C.draw_sprite(ctx, self.label(text, color), 360 + dx, HEAD_Y + dy, s, clamp(p * 4) * alpha)

    def round_pill(self, ctx, t, text, c1, c2, t0, alpha=1.0):
        p = pop(t, t0, 0.35)
        if p <= 0 or alpha <= 0.01:
            return
        spr = self.S.text(text, 40, fill="#ffffff", stroke=0)
        w = spr.get_width() + 60
        ctx.save()
        ctx.translate(360, PILL_Y)
        ctx.scale(p, p)
        C.pill(ctx, 0, 0, w, 66, c1, c2, alpha, outline="#ffffff")
        C.draw_sprite(ctx, spr, 0, 2, 1, alpha)
        ctx.restore()

    def height_tag(self, ctx, cam, x, y, text, t0, t, gold=False, alpha=1.0):
        p = pop(t, t0, 0.35, 2.2)
        if p <= 0 or alpha <= 0.01:
            return
        z, cx, cy = cam
        sx = 360 + (x - cx) * z
        sy = 640 + (y - cy) * z
        sx = clamp(sx + (120 if sx < 360 else -120), 110, 560)
        spr = self.S.text(text, 46, fill="#1a1030" if gold else "#ffffff", stroke=0)
        ctx.save()
        ctx.translate(sx, max(380, sy))
        ctx.scale(p, p)
        c1, c2 = ("#f59e0b", "#ffd60a") if gold else ("#0f172a", "#334155")
        C.pill(ctx, 0, 0, spr.get_width() + 46, 70, c1, c2, alpha, outline="#ffffff")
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
        if p > 0:
            spr = self.S.rich(((h["pill"], "#ffffff"), ("emoji", h["pill_emoji"])), 44)
            ctx.save()
            ctx.translate(360, 432)
            ctx.scale(p * (1 + 0.04 * math.sin(t * 10)), p)
            C.pill(ctx, 0, 0, spr.get_width() + 64, 78, "#ff4d8d", "#ff8c42", 1 - out, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 2, 1, 1 - out)
            ctx.restore()
        self.flash(ctx, (1 - prog(t, 0.12, 0.16)) * (t >= 0.12) * 0.45 + (1 - prog(t, 0.42, 0.14)) * (t >= 0.42) * 0.3)

    def lighter(self, col):
        return "#" + "".join(f"{int(clamp(c * 1.25) * 255):02x}" for c in hex_rgb(col))

    def darker(self, col):
        return "#" + "".join(f"{int(c * 255):02x}" for c in shade(col, 0.72))

    def ui_turn(self, ctx, t, k, u, cam):
        p = self.plans[k]
        T = p["T0"]
        pl = self.players[p["i"]]
        col = pl["color"]
        n = p["n"]
        self.round_pill(ctx, t, f"{pl['name']} · {n} FORK{'' if n == 1 else 'S'}", self.darker(col),
                        self.lighter(col), T + 0.02, 1 - prog(u, p["D"] - 0.2, 0.2))
        items = [(T, "", "#ffffff")]
        if p["intro"]:
            items.append((T + 0.12, p["intro"], "#ffffff", 3))
            items.append((T + p["U_HIT"] - 0.05, "", "#ffffff"))
        ev = p["ev"]
        if ev == "bounce":
            items.append((T + p["U_APEX"], p["shout"], "#ffd60a" if not p["record"] else "#4ade80", 3))
        elif ev == "splat":
            items += [(T + p["U_HIT"], p["label"], "#ff6b6b", 9), (T + p["U_RES"], p["result"], "#ffd60a", 3)]
        elif ev == "snap":
            items += [(T + p["U_SNAP"], p["label"], "#ff6b6b", 9), (T + p["U_RES"], p["result"], "#ffffff", 3)]
        elif ev == "multi":
            items += [(T + p["U_LAND2"], p["label"], "#ffffff", 6), (T + p["U_RES"], p["result"], "#ff6b6b", 5)]
        elif ev == "ceiling":
            items += [(T + p["U_STICK"], p["label"], "#ffd60a", 9), (T + p["U_RES"], p["result"], "#ffffff", 3)]
        self.head(ctx, t, items, 1 - prog(u, p["D"] - 0.15, 0.15))
        if ev == "bounce" and u >= p["U_APEX"]:
            ax, ay = p["apex"]
            hgt = p["h"] / FT
            txt = f"{hgt:g} FT"
            self.height_tag(ctx, cam, ax, ay - LH * TS - 40, txt, T + p["U_APEX"], t, gold=p["record"],
                            alpha=1 - prog(u, p["D"] - 0.3, 0.25))
        if u >= p["U_HIT"]:
            self.flash(ctx, 0.18 * (1 - prog(u, p["U_HIT"], 0.12)))

    def ui_final(self, ctx, t, u):
        f = self.spec["final"]
        F = FINAL_T0
        ui = 1 - prog(u, F_HIT - 0.1, 0.2)
        self.round_pill(ctx, t, f.get("pill", "FINAL BOUNCE"), PILL_FINAL[0], PILL_FINAL[1], F + 0.05, ui)
        items = [(F + F_INTRO, f.get("intro", "EVERY FORK IN THE ROOM"), "#ffffff"),
                 (F + F_GO, f.get("go", "SEND IT!!!"), "#ffd60a", 4),
                 (F + F_HIT, "", "#ffffff"),
                 (F + F_LAUNCH + 0.45, f["launch"], "#ffffff", 3),
                 (F + F_LAUNCH + 1.55, f["space"], "#ffffff"),
                 (F + F_APEX + 0.1, f["wait"], "#ffffff"),
                 (F + F_FALL0 + 0.25, f["uhoh"], "#ffd60a", 6),
                 (F + F_FALL0 + 1.55, f.get("incoming", f["uhoh"]), "#ff6b6b", 9),
                 (F + F_IMPACT, f["crash"], "#ff4757", 12)]
        self.head(ctx, t, items, 1 - prog(u, F_DUR - 0.3, 0.3))
        self.flash(ctx, 0.45 * (1 - prog(u, F_HIT, 0.2)) * (u >= F_HIT))
        self.flash(ctx, 0.95 * (1 - prog(u, F_IMPACT, 0.45)) * (u >= F_IMPACT))
        if F_APEX <= u < F_FALL0 + 0.3:   # a quiet, dark beat at the top
            dk = 0.35 * prog(u, F_APEX, 0.3) * (1 - prog(u, F_FALL0, 0.3))
            rg = cairo.RadialGradient(360, 640, 200, 360, 640, 760)
            rg.add_color_stop_rgba(0, 0, 0, 0, 0)
            rg.add_color_stop_rgba(1, 0, 0, 0.04, dk)
            ctx.rectangle(0, 0, W, H)
            ctx.set_source(rg)
            ctx.fill()
        if F_FALL0 + 0.9 <= u < F_IMPACT:   # red-hot glow at the edges
            a = 0.35 * prog(u, F_FALL0 + 0.9, F_IMPACT - F_FALL0 - 0.9)
            rg = cairo.RadialGradient(360, 640, 260, 360, 640, 820)
            rg.add_color_stop_rgba(0, 1, 0.3, 0, 0)
            rg.add_color_stop_rgba(1, 1, 0.3, 0, a)
            ctx.rectangle(0, 0, W, H)
            ctx.set_source(rg)
            ctx.fill()

    def ui_twist(self, ctx, t, u):
        tw = self.spec["twist"]
        rg = cairo.RadialGradient(360, 760, 260, 360, 760, 860)
        rg.add_color_stop_rgba(0, 0, 0, 0, 0)
        rg.add_color_stop_rgba(1, 0.03, 0, 0.08, 0.5)
        ctx.rectangle(0, 0, W, H)
        ctx.set_source(rg)
        ctx.fill()
        T = TWIST_T0
        p = pop(t, T + TW_PLOT, 0.35)
        if p > 0:
            spr = self.S.text(tw["plot"], 92, fill="#ffd60a", stroke=8, shadow=6)
            C.draw_sprite(ctx, spr, 360, 128, p)
        p = pop(t, T + TW_REVEAL, 0.4)
        if p > 0:
            spr = self.S.get(("rev", tw["reveal"]), lambda: rich_block(tw["reveal"], 96, 650, stroke=9, shadow=6))
            C.draw_sprite(ctx, spr, 360, 292, p * (1 + 0.02 * math.sin(u * 6)))
        p = pop(t, T + TW_SUB, 0.4)
        if p > 0:
            spr = self.S.rich(((tw["sub"], "#ffffff"), ("emoji", tw["sub_emoji"])), 56, stroke=6, shadow=4)
            if spr.get_width() > 660:
                spr = self.S.rich(((tw["sub"], "#ffffff"), ("emoji", tw["sub_emoji"])), 46, stroke=6, shadow=4)
            C.draw_sprite(ctx, spr, 360, 452, p)

    def ui_outro(self, ctx, t, u):
        o = self.spec["outro"]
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
        self.flash(ctx, 0.6 * (1 - prog(u, 0.0, 0.2)))

    def draw_chip(self, ctx, x, y, em, txt, i, sc):
        cols = [("#b91c1c", "#f87171"), ("#1d4ed8", "#60a5fa"), ("#15803d", "#4ade80"), ("#475569", "#94a3b8")]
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

    # ------------------------------------------------------------------ dispatch
    def draw(self, ctx, t):
        seg, k, u = self.segment(t)
        cam = self.cam(t)
        z, cx, cy = cam
        sx, sy = self.shake(t)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        ctx.save()
        ctx.translate(360 - cx * z, 640 - cy * z)
        ctx.scale(z, z)
        view = (cx - 360 / z, cy - 640 / z, cx + 360 / z, cy + 640 / z)
        self.draw_world(ctx, t, z, view)
        ctx.restore()
        self.speed_lines(ctx, t)
        self.draw_confetti(ctx, t)
        ctx.restore()
        if seg == "hook":
            self.ui_hook(ctx, t)
        elif seg == "turn":
            self.ui_turn(ctx, t, k, u, cam)
        elif seg == "final":
            self.ui_final(ctx, t, u)
        elif seg == "twist":
            self.ui_twist(ctx, t, u)
            self.flash(ctx, 0.5 * (1 - prog(u, 0.0, 0.3)))
        else:
            self.ui_outro(ctx, t, u)

    def scenes(self):
        out = [("hook", 0.0, HOOK_END)]
        starts = [p["T0"] for p in self.plans]
        cut1 = min(starts, key=lambda s: abs(s - (HOOK_END + (FINAL_T0 - HOOK_END) / 3)))
        cut2 = min(starts, key=lambda s: abs(s - (HOOK_END + 2 * (FINAL_T0 - HOOK_END) / 3)))
        cuts = sorted({HOOK_END, cut1, cut2, FINAL_T0})
        for j in range(len(cuts) - 1):
            out.append((f"turns{j + 1}", cuts[j], cuts[j + 1]))
        out += [("final", FINAL_T0, TWIST_T0), ("twist", TWIST_T0, OUTRO_T0), ("outro", OUTRO_T0, DURATION)]
        return out

    # ------------------------------------------------------------------ sound
    def build_audio(self, path):
        m = A.Mix(DURATION)
        F = FINAL_T0
        cut = F + F_HIT

        def inten(tt):
            if tt < HOOK_END:
                return 0.75
            if F + F_GO <= tt < F + F_HIT:
                return 0.45
            return 0.85 if tt >= OUTRO_T0 else 1.0

        party_bed(m, 0.0, cut, bpm=128, intensity_fn=inten, root=55)
        party_bed(m, OUTRO_T0, DURATION, bpm=128, intensity_fn=inten, root=55)
        # hook
        m.add(0.0, A.whoosh(0.5), 0.5)
        m.add(0.12, A.boom(1.2, 62), 0.9)
        m.add(0.12, hit(), 0.5)
        m.add(0.42, A.boom(0.9, 75), 0.6)
        m.add(0.5, A.whoosh(0.3, up=False), 0.35)
        m.add(0.57, tock(0.8), 0.6)
        m.add(0.62, boing_p(1.0, 0.6), 0.6)
        m.add(1.25, A.pop_sfx(1.2), 0.5)
        m.add(2.75, A.whoosh(0.4), 0.45)
        for p in self.plans:
            T = p["T0"]
            pan = HOME_X[p["i"]] / 300
            ev = p["ev"]
            m.add(T + 0.02, A.pop_sfx(1.0 + 0.03 * p["k"]), 0.4, pan=pan)
            m.add(T + U_RAISE, A.whoosh(0.3), 0.3, pan=pan)
            m.add(T + U_SWING, A.whoosh(0.2, up=False), 0.45, pan=pan)
            m.add(T + p["U_HIT"], hit(), 0.7, pan=pan)
            m.add(T + p["U_HIT"], tock(0.75), 0.45, pan=pan)
            if ev in ("bounce", "multi"):
                pitch = 0.85 + 0.12 * p["h"] / FT
                m.add(T + p["U_HIT"] + 0.05, boing_p(pitch, 0.6), 0.65, pan=pan)
                m.add(T + p["U_APEX"], glock(76 + int(2 * p["h"] / FT), 0.6), 0.35)
                for ph in p["ph"]:
                    if ph["k"] == "squash" and ph["t0"] > p["U_HIT"] + 0.05:
                        m.add(T + ph["t0"], tock(1.1, 0.08), clamp(0.12 + ph["amp"] / 30, 0, 0.6), pan=pan)
                        if ev == "multi":
                            m.add(T + ph["t0"], boing_p(1.1 + 0.15 * ph["t0"], 0.5), 0.5, pan=pan)
                if ev == "bounce" and p["record"]:
                    m.add(T + p["U_APEX"], A.bell([72, 76, 79, 84], 1.2), 0.55)
                if ev == "multi":
                    m.add(T + p["U_EXIT"] - 0.5, A.whoosh(0.6), 0.5, pan=-0.8 if HOME_X[p["i"]] <= 0 else 0.8)
                    m.add(T + p["U_EXIT"] + 0.2, A.sad_trombone(2.0), 0.45)
            if ev == "splat":
                m.add(T + p["U_HIT"], splat_sfx(), 0.9, pan=pan)
                m.add(T + p["U_RES"], A.sad_trombone(2.0), 0.5)
            if ev == "snap":
                m.add(T + p["U_HIT"] + 0.03, A.creak(0.25), 0.4, pan=pan)
                m.add(T + p["U_SNAP"], snap_sfx(), 0.9, pan=pan)
                m.add(T + p["U_SNAP"] + 0.08, tock(0.6), 0.6, pan=pan)
                m.add(T + p["U_RES"], A.sad_trombone(2.0), 0.45)
            if ev == "ceiling":
                m.add(T + p["U_HIT"] + 0.05, boing_p(0.7, 0.7), 0.65, pan=pan)
                m.add(T + p["U_HIT"] + 0.05, A.whoosh(0.5), 0.5)
                m.add(T + p["U_STICK"], A.boom(0.8, 70), 0.75)
                m.add(T + p["U_STICK"], tock(0.55), 0.7)
                m.add(T + p["U_STICK"] + 0.05, boing_p(1.6, 0.8), 0.4)
                m.add(T + p["U_RES"], A.bell([67, 64, 60], 1.0), 0.35)
        # the final
        m.add(F + 0.05, A.pop_sfx(1.0), 0.45)
        m.add(F + 0.05, A.boom(1.6, 48), 0.8)
        m.add(F + F_INTRO + 0.2, A.bell([79, 83, 86, 91], 1.4), 0.45)
        m.add(F + F_GO, A.drumroll(F_HIT - F_GO), 0.6)
        m.add(F + F_GO, A.riser(F_HIT - F_GO + 0.1), 0.4)
        m.add(F + F_SLAM, A.whoosh(0.25, up=False), 0.6)
        m.add(F + F_HIT, hit(), 1.0)
        m.add(F + F_HIT, A.boom(1.4, 45), 1.0)
        m.add(F + F_LAUNCH, boing_p(0.55, 1.0), 0.8)
        m.add(F + F_LAUNCH, A.whoosh(1.2), 0.7)
        m.add(F + F_LAUNCH + 0.1, A.wind(2.6), 0.6)
        m.add(F + self.f_ceil, A.crash(1.6), 0.8)
        m.add(F + self.f_ceil, A.boom(0.8, 65), 0.6)
        tt = F + F_LAUNCH + 0.5
        for j in range(5):   # clouds rushing past
            m.add(tt + j * 0.32, A.whoosh(0.3), 0.3, pan=(-0.6 if j % 2 else 0.6))
        music_box(m, F + F_APEX, [84, 88, 91, 96], step=0.16, gain=0.25)
        m.add(F + F_LAUNCH + 1.2, A.drone(F_FALL0 - F_LAUNCH - 0.9, 45), 0.35)
        m.add(F + F_FALL0, A.fall_whistle(T_SPACE + 0.1), 0.45)
        m.add(F + F_FALL0 + 0.6, A.crackle(T_SPACE - 0.5), 0.6)
        m.add(F + F_FALL0 + 1.0, A.rumble(T_SPACE - 0.9), 0.6)
        m.add(F + F_IMPACT, A.crash(2.4), 1.0)
        m.add(F + F_IMPACT, A.boom(2.0, 40), 1.0)
        m.add(F + F_IMPACT, hit(), 0.8)
        m.add(F + F_IMPACT + 0.4, hiss(1.6), 0.35)
        # plot twist
        T = TWIST_T0
        m.add(T, A.whoosh(0.8), 0.4)
        m.add(T + TW_PLOT, A.pop_sfx(1.3), 0.4)
        m.add(T + TW_REVEAL, A.bell([72, 76, 79, 84, 88], 1.8), 0.85)
        m.add(T + TW_REVEAL, A.clap(), 0.5)
        rr = random.Random(9)
        for j in range(10):
            m.add(T + TW_REVEAL + 0.05 + j * 0.07, A.pop_sfx(rr.uniform(0.8, 1.8)), 0.12, pan=rr.uniform(-0.8, 0.8))
        m.add(T + TW_POP, boing_p(1.3, 0.5), 0.45)
        m.add(T + TW_SUB, A.pop_sfx(1.1), 0.4)
        music_box(m, T + 1.8, [72, 76, 79, 84, 83, 79, 76, 79], step=0.4, gain=0.22)
        bar = 4 * 60.0 / 128
        party_bed(m, OUTRO_T0 - 3 * bar, OUTRO_T0, bpm=128, intensity_fn=lambda tt: 0.55, root=55)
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
