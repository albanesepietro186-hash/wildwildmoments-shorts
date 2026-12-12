"""'Tree Too Big' template (60 s, 720x1280).

The real-Christmas-tree fail ("it looked small at the tree farm"): a cut-away two-storey house at
night. The family pulls a huge tree through the front door (POP!), stands it up and it bends under
the ceiling, trims the top and it grows back, cuts a hole in the ceiling and it pops up next to
the sleeping person upstairs, then it goes through the roof. Final: someone climbs onto the roof
and tosses the star on top, the lights come on... and the tree keeps growing, lifting the whole
house into the sky -> plot twist over a giant glowing tree with the house in its branches ->
comment CTA over the opening scene, so the Short loops. All texts come from the episode spec.
"""
import math
import random

import cairocffi as cairo
import numpy as np

import audio as A
import core as C
import tree_parts as TP
from advent_calendar import glock, rich_block, scratch
from bottle_stack import hit, tock
from copy_the_monkey import HUMAN, POSES, CopyTheMonkey, P, bounds, mirror, mix, music_box, parse_marked, \
    party_bed, solve
from core import H, W, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, hex_rgb, lerp, pop, prog

DURATION = 60.0
HOOK_END = 3.0
T_DOOR, T_STAND, T_TRIM, T_HOLE, T_ROOF, T_FINAL, T_TWIST, T_OUTRO = 3.0, 9.4, 15.6, 22.4, 29.4, 36.0, 45.8, 52.0
# step timings (seconds from the step's start)
D_POP, D_RES, D_AFTER = 2.9, 3.6, 4.9
S_SLIDE0, S_SLIDE1, S_RAISE0, S_RAISE1, S_RES, S_AFTER = 0.3, 1.0, 1.0, 2.8, 3.0, 4.6
R_WALK0, R_WALK1, R_UP, R_SNIP1, R_SNIP, R_LAND, R_RES, R_GROW0, R_GROW1, R_AFTER = \
    0.2, 0.8, 0.8, 1.35, 1.6, 2.25, 2.5, 3.9, 4.9, 4.25
H_CLIMB0, H_CLIMB1, H_SAW0, H_SAW1, H_PLUG, H_LAND, H_GROW0, H_GROW1, H_PAN0, H_PAN1 = \
    0.3, 0.9, 1.0, 2.2, 2.2, 2.55, 2.45, 3.5, 2.5, 3.5
H_WAKE, H_SCREAM, H_RES, H_CREEP0, H_CREEP1, H_AFTER = 3.35, 3.75, 3.9, 4.8, 6.8, 5.3
O_GROW0, O_GROW1, O_ZOOM0, O_ZOOM1, O_EXT0, O_EXT1, O_AFTER = 0.6, 2.6, 0.9, 2.5, 1.0, 2.0, 4.3
F_CLIMB0, F_CLIMB1, F_WALK1, F_THROW, F_LAND, F_DONE, F_WAIT, F_UHOH, F_JOLT, F_END = \
    0.4, 2.2, 2.8, 3.3, 4.0, 4.1, 5.3, 6.3, 7.3, 9.8
TW_PLOT, TW_REVEAL, TW_SUB = 0.25, 0.8, 1.5

# world: x = 0 is the middle of the house, y = 0 the ground-floor floor (y grows downward)
FT = 60.0
WALL_IN, WALL_OUT = 340.0, 372.0
CEIL1, FLOOR2, CEIL2, ATTIC = -480.0, -520.0, -940.0, -960.0
EAVE_X, EAVE_Y, PEAK_Y, ROOF_T = 470.0, -930.0, -1260.0, 34.0
DOOR_TOP = -420.0
TX, STAND_Y = 120.0, -36.0
WMAX = 400.0
L_FARM, L_FIT, L_REGROW, L_HOLE, L_CREEP, L_ROOF = 660.0, 426.0, 600.0, 820.0, 870.0, 1560.0
GIANT_TIP = 7600.0
LIFT_END = 3900.0
STEP_X, STEP_H = 22.0, 130.0                    # the stepladder in the living room
LADDER_B, LADDER_T = (612.0, 0.0), (492.0, -950.0)
BED_X0, BED_X1 = 146.0, 328.0
SLEEPER = (292.0, -634.0)                       # the sleeper's head on the pillow upstairs
PS = 1.0                                        # people scale
PILL_Y, HEAD_Y, TAG_Y = 150, 262, 372
CAM_LR, CAM_UP, CAM_EXT, CAM_EXT2, CAM_LIFT = (0.95, 0.0, -330.0), (0.9, 40.0, -640.0), (0.44, 30.0, -830.0), \
    (0.5, 90.0, -1000.0), (0.27, TX, -1600.0)
CAM_GIANT = (0.11, TX, -(LIFT_END + 630.0) - 240 / 0.11)   # the house sits at screen y ~880
STEP_PILLS = [("#ff4d8d", "#ff8c42"), ("#7b5cff", "#ff4d8d"), ("#0ea5e9", "#22c55e"), ("#f59e0b", "#ef4444"),
              ("#a855f7", "#3b82f6")]
PILL_FINAL = ("#be123c", "#f59e0b")
CONFETTI = ["#ffd60a", "#ff4d6d", "#3a86ff", "#22c55e", "#ffffff", "#c084fc"]
LIGHT_COLS = ["#ff4d4d", "#ffd166", "#4ade80", "#60a5fa"]
PANTS = "#2b2d42"

# ----------------------------------------------------------------------------- poses
FP = dict(POSES)
FP.update({
    "pull_a": P(lean=14, tilt=6, la=72, le=8, ra=-46, re=-22, ll=26, lk=-8, rl=-6, rk=10),
    "pull_b": P(lean=24, tilt=10, la=80, le=0, ra=-38, re=-28, ll=32, lk=-12, rl=-12, rk=14),
    "lift": P(la=152, le=-8, ra=152, re=-8, ll=10, rl=10),
    "push_up": P(lean=-5, la=168, le=0, ra=168, re=0, ll=14, rl=6),
    "sit": P(tilt=10, la=44, le=-22, ra=44, re=-22, ll=82, lk=8, rl=82, rk=8),
    "reach": P(tilt=-6, la=22, le=10, ra=170, re=4, ll=8, rl=8),
    "saw_a": P(tilt=-8, la=150, le=24, ra=172, re=8, ll=8, rl=8),
    "saw_b": P(tilt=-8, lean=-4, la=140, le=34, ra=158, re=22, ll=8, rl=8),
    "shrug": P(tilt=8, la=40, le=-112, ra=40, re=-112, ll=8, rl=8),
    "climb_a": P(la=165, le=10, ra=128, re=42, ll=22, lk=-72, rl=4, rk=-6),
    "wind": P(lean=-8, la=30, le=10, ra=122, re=-84, ll=10, rl=6),
    "throw": P(lean=6, la=40, le=10, ra=166, re=8, ll=6, rl=14),
    "look": P(tilt=-12, la=16, le=10, ra=16, re=10, ll=8, rl=8),
    "hang": P(la=172, le=0, ra=172, re=0, ll=14, lk=10, rl=-8, rk=-14),
})
FP["climb_b"] = mirror(FP["climb_a"])


def roof_y(x):
    """y of the roof's top surface above x."""
    return PEAK_Y + min(1.0, abs(x) / EAVE_X) * (EAVE_Y - PEAK_Y)


def roof_line(x):
    """The roof's outline, continued past the eaves."""
    return PEAK_Y + abs(x) / EAVE_X * (EAVE_Y - PEAK_Y)


def seg_lerp(keys, t):
    """keys: [(t, value_tuple)], eased between neighbours; the zoom (first value) moves in log space."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t < t1:
            p = ease_in_out(prog(t, t0, t1 - t0))
            z = math.exp(lerp(math.log(a[0]), math.log(b[0]), p))
            return (z,) + tuple(lerp(x, y, p) for x, y in zip(a[1:], b[1:]))
    return keys[-1][1]


class TreeTooBig:
    # the people rig and its drawing come from copy_the_monkey
    _face = CopyTheMonkey._face
    _torso = CopyTheMonkey._torso
    _human_parts = CopyTheMonkey._human_parts
    _santa_hat = CopyTheMonkey._santa_hat

    def __init__(self, spec):
        self.spec = spec
        self.S = C.Sprites()
        self.fam = spec["family"]
        assert len(self.fam) == 3, "tree_too_big needs a family of 3"
        st = spec["steps"]
        for k in ("door", "stand", "trim", "hole", "roof"):
            assert k in st, f"missing step {k}"
        self.st = st
        self.final = spec["final"]
        self.trimmer = int(st["trim"].get("who", 0))
        self.sawyer = int(st["hole"].get("who", 1))
        self.climber = int(self.final.get("who", 0))
        rnd = random.Random(spec.get("seed", 11))
        self.rnd_seed = spec.get("seed", 11)
        self.stars = [(rnd.uniform(-1, 1), rnd.uniform(0, 1), rnd.uniform(0.6, 2.2), rnd.uniform(0, 6.28))
                      for _ in range(90)]
        self.snow = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(40, 110), rnd.uniform(2, 5),
                      rnd.uniform(10, 30), rnd.uniform(0, 6.28)) for _ in range(70)]
        self.clouds = [(rnd.uniform(-2600, 2900), rnd.uniform(-3000, -1800), rnd.uniform(260, 520)) for _ in range(16)]
        self.hi_clouds = [(rnd.uniform(-3400, 3600), rnd.uniform(-8800, -5600), rnd.uniform(300, 700))
                          for _ in range(10)]
        self.confetti = [(rnd.uniform(20, 700), rnd.uniform(-420, -20), rnd.uniform(-90, 90), rnd.uniform(160, 420),
                          rnd.uniform(-9, 9), rnd.choice(CONFETTI), rnd.uniform(7, 12), rnd.uniform(0, 6.28))
                         for _ in range(110)]
        self.bulbs = [(-WALL_IN + 20 + i * (2 * WALL_IN - 40) / 13, i) for i in range(14)]
        # when things happen (found by scanning the motion)
        self.s_touch = self.o_ceil = self.o_crash = 1e9
        self.trim_x = -170.0
        self.s_touch = self._scan(T_STAND + S_RAISE0, T_STAND + S_RAISE1, lambda t: TP.bent(self.tree_pts(t)))
        self.o_ceil = self._scan(T_ROOF, T_ROOF + O_GROW1, lambda t: self.tip(t)[1] < CEIL2)
        self.o_crash = self._scan(T_ROOF, T_ROOF + O_GROW1, lambda t: self.tip(t)[1] < roof_line(TX) + 40)
        self.trim_x = clamp(self.cut_point()[0] - 70, -300, 40)
        self._bursts()
        self.throw_from = self.hand_pos(self.climber, T_FINAL + F_THROW - 1e-3)

    def _scan(self, t0, t1, cond):
        t = t0
        while t < t1:
            if cond(t):
                return t
            t += 1 / 60
        return t1

    # ------------------------------------------------------------------ timeline: the tree
    def lift(self, t):
        if t < T_FINAL + F_JOLT or t >= T_OUTRO:
            return 0.0
        if t < T_TWIST:
            u = t - T_FINAL
            return 34 * ease_out_back(prog(u, F_JOLT, 0.25)) + 1100 * ease_in_cubic(prog(u, F_JOLT + 0.3, 2.2))
        return lerp(1134.0, LIFT_END, ease_out_cubic(prog(t - T_TWIST, 0, 3.0)))

    def door_x(self, t):
        """Base (trunk end) of the tree while it is pulled in through the door, lying down."""
        if t >= T_OUTRO:
            t = (t - T_OUTRO) % 3.0
        tp = T_DOOR + D_POP
        if t < tp:
            k = t / 0.75
            jerk = math.floor(k) + ease_out_cubic(clamp((k % 1) / 0.35))
            return -140 + 9 * jerk
        return lerp(-140 + 9 * (tp / 0.75), 300, ease_out_back(prog(t, tp, 0.45), 1.2))

    def tree_state(self, t):
        """(bx, by, L, phi, ceil, wmax, wob)"""
        if t < T_STAND or t >= T_OUTRO:
            bx = self.door_x(t)
            wob = 0.0
            return bx, -WMAX / 2 - 4, L_FARM, -math.pi / 2, None, WMAX, wob
        if t < T_TRIM:
            u = t - T_STAND
            bx = lerp(300, TX, ease_in_out(prog(u, S_SLIDE0, S_SLIDE1 - S_SLIDE0)))
            p = ease_in_out(prog(u, S_RAISE0, S_RAISE1 - S_RAISE0))
            phi = -math.pi / 2 * (1 - p)
            by = lerp(-WMAX / 2 - 4, STAND_Y, p)
            wob = 0.0
            if t >= self.s_touch:
                wob = 0.1 * math.sin((t - self.s_touch) * 16) * math.exp(-(t - self.s_touch) * 3.5)
            return bx, by, L_FARM, phi, CEIL1, WMAX, wob
        if t < T_HOLE:
            u = t - T_TRIM
            L = L_FARM if u < R_SNIP else L_FIT
            wob = 0.0
            if u >= R_SNIP:
                wob = 0.12 * math.sin((u - R_SNIP) * 15) * math.exp(-(u - R_SNIP) * 4)
            if u >= R_GROW0:
                L = lerp(L_FIT, L_REGROW, ease_out_cubic(prog(u, R_GROW0, R_GROW1 - R_GROW0)))
            return TX, STAND_Y, L, 0.0, CEIL1, WMAX, wob
        if t < T_ROOF:
            u = t - T_HOLE
            ceil = lerp(CEIL1, CEIL2 - 200, ease_out_cubic(prog(u, H_PLUG + 0.05, 0.3)))
            L = L_REGROW
            if u >= H_GROW0:
                L = lerp(L_REGROW, L_HOLE, ease_out_back(prog(u, H_GROW0, H_GROW1 - H_GROW0), 1.2))
            if u >= H_CREEP0:
                L = lerp(L_HOLE, L_CREEP, ease_in_out(prog(u, H_CREEP0, H_CREEP1 - H_CREEP0)))
            wob = 0.0
            if u >= H_PLUG + 0.05:
                wob = 0.14 * math.sin((u - H_PLUG) * 12) * math.exp(-(u - H_PLUG) * 3)
            return TX, STAND_Y, L, 0.0, ceil, WMAX, wob
        if t < T_FINAL:
            u = t - T_ROOF
            L = lerp(L_CREEP, L_ROOF, ease_in_out(prog(u, O_GROW0, O_GROW1 - O_GROW0)))
            return TX, STAND_Y, L, 0.0, None, WMAX, 0.0
        if t < T_TWIST:
            u = t - T_FINAL
            wob = 0.0
            if u >= F_WAIT:
                wob = 0.02 * math.sin(u * 23) * prog(u, F_WAIT, 1.5)
            lf = self.lift(t)
            if u < F_JOLT:
                return TX, STAND_Y, L_ROOF, 0.0, None, WMAX, wob
            return TX, 0.0, -STAND_Y + lf + L_ROOF + 0.3 * lf, 0.0, None, WMAX + 0.25 * lf, wob
        u = t - T_TWIST
        p = ease_out_cubic(prog(u, 0, 3.0))
        L0 = -STAND_Y + 1134 + L_ROOF + 0.3 * 1134
        return TX, 0.0, lerp(L0, GIANT_TIP, p), 0.0, None, lerp(WMAX + 0.25 * 1134, 2600, p), \
            0.012 * math.sin(u * 2.1)

    def tree_pts(self, t):
        bx, by, L, phi, ceil, wmax, wob = self.tree_state(t)
        return TP.spine(bx, by, L, phi, ceil=ceil, side=-1, wob=wob, wmax=wmax)

    def tip(self, t):
        pts = self.tree_pts(t)
        return pts[-1][0], pts[-1][1], pts[-1][2]

    def lights_on(self, t):
        if T_FINAL <= t < T_OUTRO:
            return prog(t - T_FINAL, F_LAND, 0.6)
        return 0.0

    # ------------------------------------------------------------------ timeline: camera, house
    def cam(self, t):
        if t >= T_OUTRO:
            return CAM_LR
        punch = 0.0
        for tp, a in ((T_DOOR + D_POP, 0.05), (T_ROOF + 0.0, 0.0)):
            if t >= tp:
                punch += a * math.exp(-(t - tp) * 5) * (t - tp < 1.2)
        keys = [(0.0, CAM_LR), (T_HOLE + H_PAN0, CAM_LR), (T_HOLE + H_PAN1, CAM_UP),
                (T_ROOF + O_ZOOM0, CAM_UP), (T_ROOF + O_ZOOM1, CAM_EXT), (T_FINAL + F_CLIMB0, CAM_EXT),
                (T_FINAL + F_WALK1, CAM_EXT2), (T_FINAL + F_JOLT, CAM_EXT2), (T_FINAL + F_END + 0.2, CAM_LIFT),
                (T_TWIST + 3.4, CAM_GIANT)]
        z, cx, cy = seg_lerp(keys, t)
        return z * (1 + punch), cx, cy

    def ext(self, t):
        if t >= T_OUTRO:
            return 0.0
        return prog(t, T_ROOF + O_EXT0, O_EXT1 - O_EXT0)

    def holes(self, t):
        """(living-room ceiling, upstairs ceiling, roof) broken?"""
        if t >= T_OUTRO:
            return False, False, False
        return t >= T_HOLE + H_PLUG, t >= self.o_ceil, t >= self.o_crash

    # ------------------------------------------------------------------ timeline: people
    def _pull_pose(self, t):
        k = (t / 0.75) % 1
        f = ease_in_out(clamp(k / 0.35)) if k < 0.35 else 1 - ease_in_out(clamp((k - 0.35) / 0.65))
        return mix(FP["pull_a"], FP["pull_b"], f)

    def person(self, i, t):
        """Where family member i is and what they do: dict(x, floor, pose, face, tool, out, roof)."""
        d = dict(tool=None, out=False, roof=False)
        if t < T_DOOR + D_POP or t >= T_OUTRO:
            tt = t if t < T_OUTRO else (t - T_OUTRO) % 3.0
            d.update(x=self.door_x(t) + 62 + 112 * i, floor=0.0, pose=self._pull_pose(tt), face=("😤", "😬", "😣")[i])
            return d
        sit_x = (110.0, 215.0, 305.0)
        if t < T_STAND:
            u = t - (T_DOOR + D_POP)
            x0 = self.door_x(T_DOOR + D_POP - 1e-3) + 62 + 112 * i
            p = ease_out_cubic(prog(u, 0, 0.5))
            face = ("😵", "😲", "😆")[i] if u < D_RES - D_POP + 0.2 else ("😅", "😮", "😆")[i]
            if u > D_AFTER - D_POP:
                face = ("😳", "😮", "😬")[i]
            d.update(x=lerp(x0, sit_x[i], p), floor=-90 * math.sin(math.pi * clamp(u / 0.5)),
                     pose=mix(FP["pull_b"], FP["sit"], prog(u, 0.05, 0.35)), face=face)
            return d
        lift_x = (-230.0, -20.0, 262.0)
        if t < T_TRIM:
            u = t - T_STAND
            p = ease_in_out(prog(u, 0.2, 0.7))
            pose = mix(FP["sit"], FP["lift"], p)
            face = ("😤", "😬", "😣")[i]
            if S_RAISE0 <= u < S_RES:
                pose = mix(FP["lift"], FP["push_up"], 0.5 + 0.5 * math.sin(u * 9 + i))
            if t >= self.s_touch:
                face = ("😳", "😮", "😬")[i]
            if u >= S_RES:
                pose, face = (FP["shock"], FP["look"], FP["shock"])[i], ("😩", "😑", "😮")[i]
            if u >= S_AFTER:
                pose, face = FP["shrug"], ("🤔", "😑", "🤔")[i]
            d.update(x=lerp(sit_x[i], lift_x[i], p), floor=-30 * math.sin(math.pi * p), pose=pose, face=face)
            return d
        others = [j for j in range(3) if j != self.trimmer]
        side_x = {others[0]: min(300.0, self.trim_x + 230), others[1]: min(300.0, self.trim_x + 345)}
        side_x[self.trimmer] = self.trim_x
        if t < T_HOLE:
            u = t - T_TRIM
            x, pose, face = lift_x[i], FP["look"], ("😬", "🤔", "😮")[i]
            if i != self.trimmer:
                x = lerp(lift_x[i], side_x[i], ease_in_out(prog(u, R_WALK0, R_WALK1 - R_WALK0)))
            if i == self.trimmer:
                x = lerp(lift_x[i], self.trim_x, ease_in_out(prog(u, R_WALK0, R_WALK1 - R_WALK0)))
                face = "😤"
                if R_UP <= u < R_LAND:
                    pose = mix(FP["idle"], FP["reach"], ease_out_back(prog(u, R_UP, 0.35)))
                    sn = max(math.exp(-max(0, u - R_SNIP1) * 14) * (u >= R_SNIP1),
                             math.exp(-max(0, u - R_SNIP) * 14) * (u >= R_SNIP))
                    d["tool"] = ("✂", 118 * (1 + 0.25 * sn), -0.9 + 0.5 * sn)
                elif u < R_UP:
                    pose = FP["idle"]
            if u >= R_RES:
                pose, face = FP["victory"], ("😎", "🤩", "😄")[i]
            if u >= R_GROW0 + 0.15:
                pose, face = FP["shock"], ("😳", "😮", "😨")[i]
            d.update(x=x, floor=0.0, pose=pose, face=face)
            return d
        trim_x = tuple(side_x[j] for j in range(3))
        if t < T_ROOF or (t < T_FINAL and self.ext(t) < 0.5):
            u = t - T_HOLE
            x, floor, pose, face = trim_x[i], 0.0, FP["look"], ("😬", "😮", "😬")[i]
            if i == self.sawyer:
                p = ease_in_out(prog(u, H_CLIMB0, H_CLIMB1 - H_CLIMB0))
                x = lerp(trim_x[i], STEP_X, p)
                floor = -STEP_H * p - 60 * math.sin(math.pi * p)
                face = "😤"
                if H_SAW0 <= u < H_PLUG:
                    k = 0.5 + 0.5 * math.sin(u * 2 * math.pi * 3.2)
                    pose = mix(FP["saw_a"], FP["saw_b"], k)
                    d["tool"] = ("🪚", 104, -1.25 + 0.25 * k)
                elif u < H_SAW0:
                    pose = FP["idle"]
            if u >= H_PLUG + 0.1:
                pose, face = FP["shock"], ("😱", "😲", "😨")[i]
            if t >= T_ROOF:
                pose, face = FP["shock"], ("😱", "😲", "😨")[i]
            d.update(x=x, floor=floor, pose=pose, face=face)
            return d
        out_x = {self.climber: LADDER_B[0] + 40}
        lefts = [j for j in range(3) if j != self.climber]
        out_x[lefts[0]], out_x[lefts[1]] = -480.0, -360.0
        d["out"] = True
        if t < T_FINAL:
            u = t - T_ROOF
            pose, face = FP["shock"], ("😱", "😲", "😨")[i]
            if u >= O_AFTER:
                pose, face = (FP["shrug"], FP["idle"], FP["shrug"])[i], ("😅", "😐", "😑")[i]
            d.update(x=out_x[i], floor=0.0, pose=pose, face=face)
            return d
        u = t - T_FINAL
        lf = self.lift(t)
        if i != self.climber:
            pose, face = FP["look"], ("😬", "😮", "😬")[i]
            if u >= F_DONE:
                pose, face = FP["victory"], ("🤩", "😍", "🤩")[i]
            if u >= F_WAIT:
                pose, face = FP["look"], ("😐", "🤔", "😐")[i]
            if u >= F_UHOH:
                pose, face = FP["shock"], ("😨", "😧", "😨")[i]
            if u >= F_JOLT:
                face = ("😱", "😲", "😱")[i]
            d.update(x=out_x[i], floor=0.0, pose=pose, face=face)
            return d
        # the climber: up the ladder, onto the roof, star, and up into the sky with the house
        if u < F_CLIMB0:
            d.update(x=LADDER_B[0] + 40 - 40 * prog(u, 0, F_CLIMB0), floor=0.0, pose=FP["look"], face="😤")
            return d
        if u < F_CLIMB1:
            p = prog(u, F_CLIMB0, F_CLIMB1 - F_CLIMB0)
            fx = lerp(LADDER_B[0], LADDER_T[0], 0.97 * p)
            fy = lerp(LADDER_B[1], LADDER_T[1], 0.97 * p)
            k = int(u / 0.22) % 2
            d.update(x=fx - 8, floor=fy, pose=FP["climb_a"] if k else FP["climb_b"], face="😤")
            return d
        if u < F_WALK1:
            p = ease_in_out(prog(u, F_CLIMB1, F_WALK1 - F_CLIMB1))
            x = lerp(LADDER_T[0] - 10, 330.0, p)
            d.update(x=x, floor=roof_y(x) - 4 * abs(math.sin(u * 12)), pose=FP["idle"], face="😅", roof=True)
            return d
        x = 330.0
        pose, face = FP["wind"], "😎"
        if u < F_THROW:
            d["tool"] = ("star", 34, 0.0)
        if u >= F_THROW:
            pose = mix(FP["wind"], FP["throw"], ease_out_cubic(prog(u, F_THROW, 0.18)))
        if u >= F_DONE:
            pose, face = FP["victory"], "🤩"
        if u >= F_WAIT:
            pose, face = FP["look"], "😐"
        if u >= F_UHOH:
            pose, face = FP["shock"], "😨"
        if u >= F_JOLT:
            pose, face = FP["hang"], "😱"
        if t >= T_TWIST:
            pose, face = FP["victory"], "🤩"
        d.update(x=x, floor=roof_y(x) - lf, pose=pose, face=face, roof=True)
        return d

    def sleeper(self, t):
        """(face, sit 0..1) of the person asleep upstairs."""
        if T_HOLE <= t < T_OUTRO:
            u = t - T_HOLE
            if t >= T_ROOF or u >= H_SCREAM:
                return "😱", ease_out_back(prog(u, H_SCREAM, 0.3)) if t < T_ROOF else 1.0
            if u >= H_WAKE:
                return "😳", 0.15
        return "😴", 0.0

    # ------------------------------------------------------------------ things that fall and fly
    def _bursts(self):
        B = TP.Burst
        s = self.rnd_seed * 100
        bs = []
        # a few needles at every pull, then the big POP
        for base in (0.0, T_OUTRO):
            for k in range(10):
                tk = base + 0.75 * k + 0.08
                if (base == 0.0 and tk < T_DOOR + D_POP) or (base > 0 and tk < DURATION):
                    bs.append(B(tk, -352, -120 - 60 * (k % 3), 5, "needle", s + k, ang=(-1.3, 0.6), speed=(150, 400),
                                life=(0.5, 0.9), floor=0))
        tp = T_DOOR + D_POP
        bs.append(B(tp, -350, -210, 80, "needle", s + 20, ang=(-1.4, 1.0), speed=(300, 1000), life=(0.9, 1.7),
                    size=(7, 14), floor=0))
        bs.append(B(tp, -352, -200, 12, "dust", s + 21, ang=(-1.2, 1.2), speed=(80, 260), size=(16, 30)))
        # the tip meets the ceiling
        pts = self.tree_pts(self.s_touch + 0.05)
        top = min(pts, key=lambda q: q[1])
        bs.append(B(self.s_touch, top[0], CEIL1 + 8, 12, "dust", s + 22, ang=(0.3, 2.8), speed=(60, 200),
                    size=(12, 24)))
        # the snip
        cx, cy, _ = self.cut_point()
        bs.append(B(T_TRIM + R_SNIP, cx, cy, 26, "needle", s + 23, ang=(-math.pi, math.pi), speed=(120, 420),
                    life=(0.6, 1.1), floor=0))
        lx, ly = self.cut_land()
        bs.append(B(T_TRIM + R_LAND, lx - 90, -20, 18, "needle", s + 24, ang=(-2.8, -0.3), speed=(100, 380),
                    life=(0.5, 1.0), floor=0))
        # saw dust, the plug landing
        k = 0
        tt = T_HOLE + H_SAW0
        while tt < T_HOLE + H_PLUG:
            bs.append(B(tt, TX - 40 + 70 * ((k * 0.37) % 1), CEIL1 + 6, 3, "dust", s + 30 + k, ang=(1.2, 1.9),
                        speed=(40, 120), size=(8, 14), life=(0.6, 1.0)))
            k += 1
            tt += 0.1
        bs.append(B(T_HOLE + H_PLUG, TX, CEIL1 + 4, 14, "dust", s + 60, ang=(0.2, 2.9), speed=(60, 240),
                    size=(14, 26)))
        px, py, _ = self.plug(T_HOLE + H_LAND + 0.01)
        bs.append(B(T_HOLE + H_LAND, px, -14, 14, "dust", s + 61, ang=(-2.9, -0.2), speed=(80, 260), size=(14, 26)))
        # through the upstairs ceiling and the roof
        plaster = ("#efe7da", "#d6cbb8", "#bfb39f")
        bs.append(B(self.o_ceil, TX, CEIL2, 22, "chunk", s + 62, ang=(-2.6, -0.5), speed=(200, 520), cols=plaster,
                    size=(7, 13), floor=FLOOR2))
        bs.append(B(self.o_ceil, TX, CEIL2 + 8, 10, "dust", s + 63, ang=(0.3, 2.8), speed=(60, 200), size=(14, 26)))
        shingles = ("#7c2d12", "#9a3412", "#5b1d0c")
        ry = roof_y(TX) + 40
        bs.append(B(self.o_crash, TX, ry, 46, "chunk", s + 64, ang=(-2.9, -0.25), speed=(450, 1250), cols=shingles,
                    size=(12, 24), life=(1.2, 2.2), g=1900))
        bs.append(B(self.o_crash, TX, ry, 12, "dust", s + 65, ang=(-2.9, -0.2), speed=(150, 420),
                    cols=("#ffffff", "#e6eefc"), size=(12, 22), life=(0.5, 0.9)))
        # star lands; the ground cracks
        tl = T_FINAL + F_LAND
        sx_, sy_, _ = self.tip(tl)
        bs.append(B(tl, sx_, sy_ - 26, 34, "spark", s + 66, ang=(-math.pi, math.pi),
                    speed=(160, 520), g=260, life=(0.7, 1.4), size=(10, 22)))
        tj = T_FINAL + F_JOLT
        dirt = ("#5b3a1e", "#7a4a26", "#3f2a16")
        for sx in (-1, 1):
            bs.append(B(tj, sx * 380, 0, 22, "chunk", s + 70 + sx, ang=(-2.6, -0.5), speed=(300, 800), cols=dirt,
                        size=(10, 22), life=(1.0, 1.8), g=1800))
            bs.append(B(tj, sx * 400, -10, 12, "dust", s + 72 + sx, ang=(-2.9, -0.2), speed=(120, 360),
                        cols=("#ffffff", "#e6eefc"), size=(26, 50)))
        self.bursts = bs

    def cut_point(self):
        """Where the scissors cut the bent tree (x, y, direction)."""
        pts = self.tree_pts(T_TRIM + R_SNIP - 0.02)
        return TP.at(pts, L_FIT)

    def cut_land(self):
        cx, cy, _ = self.cut_point()
        return cx - 30, -0.5 * TP.TAPER * (L_FARM - L_FIT) - 3

    def cut_piece(self, t):
        """(base x, base y, phi) of the snipped-off top, or None."""
        if not (T_TRIM + R_SNIP <= t < T_ROOF + O_EXT1):
            return None
        cx, cy, a = self.cut_point()
        lx, ly = self.cut_land()
        p = prog(t, T_TRIM + R_SNIP, R_LAND - R_SNIP)
        q = ease_in_cubic(p)
        bounce = 26 * math.sin(math.pi * prog(t, T_TRIM + R_LAND, 0.3))
        return lerp(cx, lx, ease_out_cubic(p)), lerp(cy, ly, q) - bounce, lerp(a, -math.pi / 2, ease_in_out(p))

    def plug(self, t):
        """(x, y, rot) of the piece of ceiling that falls out, or None."""
        if not (T_HOLE + H_PLUG <= t < T_ROOF + O_EXT1):
            return None
        p = prog(t, T_HOLE + H_PLUG, H_LAND - H_PLUG)
        bounce = 30 * math.sin(math.pi * prog(t, T_HOLE + H_LAND, 0.28))
        return lerp(TX, TX - 165, ease_out_cubic(p)), lerp(-500, -22, ease_in_cubic(p)) - bounce, 0.35 * p

    def star_pos(self, t):
        """(x, y, rot, scale, where) of the star: 'hand', 'air' or 'tip'; None if not out yet."""
        if not (T_FINAL <= t < T_OUTRO):
            return None
        u = t - T_FINAL
        if u < F_WALK1:
            return None
        if u < F_THROW:
            return None
        hx, hy = self.throw_from
        tx_, ty_, ta = self.tip(t)
        if u < F_LAND:
            p = prog(u, F_THROW, F_LAND - F_THROW)
            x = lerp(hx, tx_, p)
            y = lerp(hy, ty_ - 26, p) - 260 * math.sin(math.pi * p)
            return x, y, p * 4 * math.pi, 1.0, "air"
        sc = 1.0
        if t >= T_FINAL + F_JOLT:
            sc = max(1.0, self.tree_state(t)[5] / WMAX)
        return tx_ + math.sin(ta) * 26 * sc, ty_ - math.cos(ta) * 26 * sc, 0.0, sc, "tip"

    # ------------------------------------------------------------------ drawing: people
    def place(self, pose, x, floor):
        S = solve(pose, HUMAN)
        x0, y0, x1, y1 = bounds(S, HUMAN)
        return S, x - PS * (x0 + x1) / 2, floor - PS * y1

    def hand_pos(self, i, t, which="hR"):
        d = self.person(i, t)
        S, ox, oy = self.place(d["pose"], d["x"], d["floor"])
        return ox + PS * S[which][0], oy + PS * S[which][1]

    def draw_person(self, ctx, i, d, z, alpha=1.0):
        if alpha <= 0.01:
            return
        S, ox, oy = self.place(d["pose"], d["x"], d["floor"])
        if alpha < 0.999:
            ctx.push_group()
        if d["floor"] > -2 and not d["roof"]:
            ctx.save()
            ctx.translate(d["x"], 4)
            ctx.scale(1, 0.14)
            ctx.arc(0, 0, 70, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(0, 0, 0, 0.28)
            ctx.fill()
        look = {"kind": "human", "body": self.fam[i]["color"], "pants": PANTS}
        ctx.save()
        ctx.translate(ox, oy)
        ctx.scale(PS, PS)
        self._human_parts(ctx, S, HUMAN, look, d["face"], PS * z)
        if d["tool"]:
            ch, size, rot = d["tool"]
            hx, hy = S["hR"]
            if ch == "star":
                TP.draw_star(ctx, hx + 6, hy - 30, size, 0.0, 0.6)
            else:
                q = max(0.3, round(PS * z * 10) / 10)
                spr = self.S.emoji(ch, int(size * q))
                C.draw_sprite(ctx, spr, hx, hy - size * 0.3, 1 / q, rot=rot)
        ctx.restore()
        if alpha < 0.999:
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(alpha)

    def draw_sleeper(self, ctx, t, z):
        face, sit = self.sleeper(t)
        x0, x1, fl = BED_X0, BED_X1, FLOOR2
        wood = hex_rgb("#7a4a26")
        ctx.set_source_rgb(*wood)
        ctx.rectangle(x0, fl - 74, 14, 74)
        ctx.rectangle(x1 - 16, fl - 74, 14, 74)
        ctx.fill()
        C.rounded_rect(ctx, x1 - 20, fl - 200, 22, 200, 8)
        ctx.set_source_rgb(*hex_rgb("#8b5a2b"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        C.rounded_rect(ctx, x0 - 4, fl - 112, x1 - x0 - 10, 44, 12)
        ctx.set_source_rgb(*hex_rgb("#f1f5f9"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.stroke()
        ctx.save()
        ctx.translate(x1 - 58, fl - 120)
        ctx.scale(1, 0.5)
        ctx.arc(0, 0, 42, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(*hex_rgb("#ffffff"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.stroke()
        hx, hy = SLEEPER[0] - 22 * sit, SLEEPER[1] - 78 * sit
        if sit > 0.01:   # pyjama top when sitting up
            C.rounded_rect(ctx, hx - 40, hy + 24, 80, 100 * sit + 20, 22)
            ctx.set_source_rgb(*hex_rgb("#60a5fa"))
            ctx.fill_preserve()
            ctx.set_source_rgb(*TP.OUTLINE)
            ctx.stroke()
        q = max(0.3, round(z * 10) / 10)
        bob = 3 * math.sin(t * 2.2) if sit == 0 else 0
        C.draw_sprite(ctx, self.S.emoji(face, int(80 * q)), hx, hy + bob, 1 / q, rot=-0.35 * (1 - sit))
        # nightcap
        ctx.save()
        ctx.translate(hx, hy + bob)
        ctx.rotate(-0.35 * (1 - sit) - 0.2)
        ctx.move_to(-34, -26)
        ctx.curve_to(-30, -70, 20, -80, 62, -46)
        ctx.curve_to(30, -50, 18, -40, 34, -26)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#2563eb"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.arc(64, -44, 9, 0, 2 * math.pi)
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill()
        ctx.restore()
        # blanket
        ctx.move_to(x0 - 6, fl - 70)
        ctx.line_to(x0 - 6, fl - 118)
        ctx.curve_to(x0 + 40, fl - 150, x1 - 120, fl - 150, x1 - 84, fl - 118 - 10 * (1 - sit))
        ctx.line_to(x1 - 84, fl - 70)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#dc2626"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        for k in range(4):
            ctx.move_to(x0 + 8 + k * 26, fl - 132 + (k % 2) * 4)
            ctx.line_to(x0 + 8 + k * 26, fl - 74)
        ctx.set_source_rgba(1, 1, 1, 0.5)
        ctx.set_line_width(5)
        ctx.stroke()
        if face == "😴":
            for k in range(2):
                ph = (t * 0.6 + k * 0.5) % 1
                C.draw_sprite(ctx, self.S.emoji("💤", int(44 * q)), hx - 30 - 30 * ph, hy - 70 - 90 * ph,
                              (0.6 + 0.5 * ph) / q, alpha=math.sin(math.pi * ph))

    # ------------------------------------------------------------------ drawing: the house
    def _jag(self, ctx, hx, hw, y0, y1, seed=0):
        r = random.Random(seed)
        n = 5
        ctx.move_to(hx - hw, y0)
        for k in range(1, n + 1):
            ctx.line_to(hx - hw + r.uniform(-14, 14), y0 + (y1 - y0) * k / n)
        for k in range(n, -1, -1):
            ctx.line_to(hx + hw + r.uniform(-14, 14), y0 + (y1 - y0) * k / n)
        ctx.close_path()

    def _clip_out(self, ctx, hx, hw, y0, y1, seed):
        ctx.rectangle(-5000, -20000, 10000, 40000)
        self._jag(ctx, hx, hw, y0, y1, seed)
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        ctx.clip()
        ctx.set_fill_rule(cairo.FILL_RULE_WINDING)

    def _slab(self, ctx, y0, y1, hole=None, seed=1):
        ctx.save()
        if hole:
            self._clip_out(ctx, hole[0], hole[1], y0 - 6, y1 + 6, seed)
        ctx.rectangle(-WALL_OUT, y0, 2 * WALL_OUT, y1 - y0)
        ctx.set_source_rgb(*hex_rgb("#e7d9bf"))
        ctx.fill()
        ctx.rectangle(-WALL_OUT, y0, 2 * WALL_OUT, 8)
        ctx.set_source_rgb(*hex_rgb("#8a5530"))
        ctx.fill()
        ctx.rectangle(-WALL_OUT, y1 - 5, 2 * WALL_OUT, 5)
        ctx.set_source_rgb(*hex_rgb("#fbf7ef"))
        ctx.fill()
        ctx.rectangle(-WALL_OUT, y0, 2 * WALL_OUT, y1 - y0)
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.restore()

    def draw_window(self, ctx, x0, y0, w, h, t, moon=True):
        C.rounded_rect(ctx, x0 - 12, y0 - 12, w + 24, h + 24, 8)
        ctx.set_source_rgb(*hex_rgb("#f1e3c6"))
        ctx.fill()
        ctx.save()
        ctx.rectangle(x0, y0, w, h)
        ctx.clip()
        g = cairo.LinearGradient(0, y0, 0, y0 + h)
        g.add_color_stop_rgb(0, *hex_rgb("#0a1636"))
        g.add_color_stop_rgb(1, *hex_rgb("#2a4a86"))
        ctx.rectangle(x0, y0, w, h)
        ctx.set_source(g)
        ctx.fill()
        if moon:
            ctx.arc(x0 + w - 30, y0 + 30, 14, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.97, 0.85, 0.95)
            ctx.fill()
        ctx.move_to(x0, y0 + h)
        for k in range(6):
            xx = x0 + (k + 1) * w / 6
            ctx.curve_to(xx - 12, y0 + h - 26 - 6 * (k % 2), xx - 6, y0 + h - 26, xx, y0 + h - 18 - 5 * (k % 3))
        ctx.line_to(x0 + w, y0 + h)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#dbe7f7"))
        ctx.fill()
        for k in range(9):
            fx = x0 + (k * 37.7 % w)
            fy = y0 + ((k * 53.1 + t * (30 + 6 * k)) % h)
            ctx.new_sub_path()
            ctx.arc(fx + 5 * math.sin(t + k), fy, 2.6, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.85)
        ctx.fill()
        ctx.restore()
        ctx.rectangle(x0 + w / 2 - 4, y0, 8, h)
        ctx.rectangle(x0, y0 + h / 2 - 4, w, 8)
        ctx.set_source_rgb(*hex_rgb("#f1e3c6"))
        ctx.fill()

    def draw_garland(self, ctx, t, y, x0, x1, sag=46, n=14):
        p = [(x0, y), (x0 + (x1 - x0) * 0.33, y + sag), (x0 + (x1 - x0) * 0.67, y + sag), (x1, y)]
        ctx.move_to(*p[0])
        ctx.curve_to(*p[1], *p[2], *p[3])
        ctx.set_source_rgba(0.05, 0.08, 0.06, 0.9)
        ctx.set_line_width(3)
        ctx.stroke()
        for i in range(n):
            u = (i + 0.5) / n
            a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
            bx = a * p[0][0] + b * p[1][0] + c * p[2][0] + d * p[3][0]
            by = a * p[0][1] + b * p[1][1] + c * p[2][1] + d * p[3][1] + 10
            col = hex_rgb(LIGHT_COLS[i % 4])
            tw = 0.55 + 0.45 * math.sin(t * 2.6 + i * 1.7)
            rg = cairo.RadialGradient(bx, by, 0, bx, by, 26)
            rg.add_color_stop_rgba(0, *col, 0.5 * tw)
            rg.add_color_stop_rgba(1, *col, 0)
            ctx.arc(bx, by, 26, 0, 2 * math.pi)
            ctx.set_source(rg)
            ctx.fill()
            ctx.save()
            ctx.translate(bx, by)
            ctx.scale(0.72, 1)
            ctx.arc(0, 0, 9, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(*col, 0.65 + 0.35 * tw)
            ctx.fill()

    def draw_interior(self, ctx, t):
        g = cairo.LinearGradient(0, CEIL1, 0, 0)
        g.add_color_stop_rgb(0, *hex_rgb("#8e3a3f"))
        g.add_color_stop_rgb(1, *hex_rgb("#6a2532"))
        ctx.rectangle(-WALL_IN, CEIL1, 2 * WALL_IN, -CEIL1)
        ctx.set_source(g)
        ctx.fill()
        for x in range(int(-WALL_IN) + 14, int(WALL_IN), 46):
            ctx.rectangle(x, CEIL1, 16, -CEIL1)
        ctx.set_source_rgba(1, 1, 1, 0.045)
        ctx.fill()
        ctx.rectangle(-WALL_IN, -150, 2 * WALL_IN, 150)
        ctx.set_source_rgb(*hex_rgb("#4a1d26"))
        ctx.fill()
        ctx.rectangle(-WALL_IN, -156, 2 * WALL_IN, 8)
        ctx.set_source_rgb(*hex_rgb("#d9b38c"))
        ctx.fill()
        self.draw_window(ctx, -296, -392, 150, 190, t)
        # wreath
        for k in range(18):
            a = k * 2 * math.pi / 18
            ctx.new_sub_path()
            ctx.arc(-40 + 46 * math.cos(a), -300 + 46 * math.sin(a), 17, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#166534"))
        ctx.fill()
        for k in range(6):
            a = k * 2 * math.pi / 6 + 0.3
            ctx.new_sub_path()
            ctx.arc(-40 + 46 * math.cos(a), -300 + 46 * math.sin(a), 6, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#ef4444"))
        ctx.fill()
        ctx.move_to(-40, -250)
        ctx.line_to(-62, -232)
        ctx.line_to(-18, -232)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#dc2626"))
        ctx.fill()
        self.draw_garland(ctx, t, CEIL1 + 6, -WALL_IN, WALL_IN)
        # upstairs bedroom (night)
        g = cairo.LinearGradient(0, CEIL2, 0, FLOOR2)
        g.add_color_stop_rgb(0, *hex_rgb("#1c2750"))
        g.add_color_stop_rgb(1, *hex_rgb("#283a6e"))
        ctx.rectangle(-WALL_IN, CEIL2, 2 * WALL_IN, FLOOR2 - CEIL2)
        ctx.set_source(g)
        ctx.fill()
        for x in range(int(-WALL_IN) + 14, int(WALL_IN), 46):
            ctx.rectangle(x, CEIL2, 16, FLOOR2 - CEIL2)
        ctx.set_source_rgba(1, 1, 1, 0.03)
        ctx.fill()
        self.draw_window(ctx, -276, -846, 120, 150, t)
        C.rounded_rect(ctx, -70, -830, 90, 70, 6)
        ctx.set_source_rgb(*hex_rgb("#d4a373"))
        ctx.fill()
        C.rounded_rect(ctx, -62, -822, 74, 54, 4)
        ctx.set_source_rgb(*hex_rgb("#7dd3fc"))
        ctx.fill()
        ctx.move_to(-62, -768)
        ctx.line_to(-35, -800)
        ctx.line_to(-12, -778)
        ctx.line_to(12, -805)
        ctx.line_to(12, -768)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#15803d"))
        ctx.fill()
        # attic
        ctx.move_to(-WALL_OUT, ATTIC)
        ctx.line_to(-WALL_OUT, roof_line(WALL_OUT) + ROOF_T)
        ctx.line_to(0, PEAK_Y + ROOF_T)
        ctx.line_to(WALL_OUT, roof_line(WALL_OUT) + ROOF_T)
        ctx.line_to(WALL_OUT, ATTIC)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#24160f"))
        ctx.fill()
        for x in range(-300, 320, 100):
            ctx.move_to(x, ATTIC)
            ctx.line_to(x, roof_line(x) + ROOF_T)
        ctx.set_source_rgba(0.45, 0.3, 0.18, 0.6)
        ctx.set_line_width(10)
        ctx.stroke()

    def draw_structure(self, ctx, t):
        h1, h2, h3 = self.holes(t)
        ctx.rectangle(-WALL_OUT, 0, 2 * WALL_OUT, 26)
        ctx.set_source_rgb(*hex_rgb("#7a4a26"))
        ctx.fill()
        ctx.rectangle(-WALL_OUT, 0, 2 * WALL_OUT, 6)
        ctx.set_source_rgb(*hex_rgb("#a66a3a"))
        ctx.fill()
        self._slab(ctx, FLOOR2, CEIL1, (TX, 74) if h1 else None, 3)
        self._slab(ctx, ATTIC, CEIL2, (TX, 66) if h2 else None, 4)
        wall = hex_rgb("#efe4cf")
        ctx.set_source_rgb(*wall)
        ctx.rectangle(-WALL_OUT, ATTIC, WALL_OUT - WALL_IN, DOOR_TOP - ATTIC)
        ctx.rectangle(WALL_IN, ATTIC, WALL_OUT - WALL_IN, -ATTIC + 26)
        ctx.fill()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(3)
        ctx.rectangle(-WALL_OUT, ATTIC, WALL_OUT - WALL_IN, DOOR_TOP - ATTIC)
        ctx.rectangle(WALL_IN, ATTIC, WALL_OUT - WALL_IN, -ATTIC + 26)
        ctx.stroke()
        ctx.rectangle(-WALL_OUT - 6, DOOR_TOP, WALL_OUT - WALL_IN + 12, 16)
        ctx.set_source_rgb(*hex_rgb("#5b3417"))
        ctx.fill()
        # roof, cut away
        ctx.save()
        if h3:
            self._clip_out(ctx, TX, 78, roof_line(TX) - 40, roof_line(TX) + ROOF_T + 30, 5)
        X = EAVE_X + 14
        ctx.move_to(-X, roof_line(X))
        ctx.line_to(0, PEAK_Y)
        ctx.line_to(X, roof_line(X))
        ctx.line_to(X, roof_line(X) + ROOF_T)
        ctx.line_to(0, PEAK_Y + ROOF_T)
        ctx.line_to(-X, roof_line(X) + ROOF_T)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#7c2d12"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        self._snow_cap(ctx, X, 16)
        ctx.restore()

    def _snow_cap(self, ctx, X, th):
        ctx.move_to(-X - 4, roof_line(X) + 4)
        ctx.line_to(0, PEAK_Y - th)
        ctx.line_to(X + 4, roof_line(X) + 4)
        n = 12
        for k in range(n, -1, -1):
            x = -X + 2 * X * k / n
            ctx.line_to(x, roof_line(x) + (6 if k % 2 else 12))
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#f3f7ff"))
        ctx.fill()

    def draw_stand(self, ctx):
        ctx.move_to(TX - 58, STAND_Y)
        ctx.line_to(TX + 58, STAND_Y)
        ctx.line_to(TX + 70, 0)
        ctx.line_to(TX - 70, 0)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#b91c1c"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.rectangle(TX - 63, STAND_Y + 12, 126, 8)
        ctx.set_source_rgb(*hex_rgb("#f5c400"))
        ctx.fill()

    def draw_stepladder(self, ctx, sc):
        if sc <= 0.01:
            return
        ctx.save()
        ctx.translate(STEP_X, 0)
        ctx.scale(sc, sc)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for a, b in (((-52, 0), (-24, -STEP_H)), ((52, 0), (24, -STEP_H))):
            ctx.move_to(*a)
            ctx.line_to(*b)
        for k in range(1, 3):
            y = -STEP_H * k / 3
            w = 52 - 28 * k / 3
            ctx.move_to(-w, y)
            ctx.line_to(w, y)
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(13)
        ctx.stroke_preserve()
        ctx.set_source_rgb(*hex_rgb("#cbd5e1"))
        ctx.set_line_width(7)
        ctx.stroke()
        C.rounded_rect(ctx, -34, -STEP_H - 10, 68, 14, 4)
        ctx.set_source_rgb(*hex_rgb("#94a3b8"))
        ctx.fill()
        ctx.restore()

    def draw_exterior(self, ctx, t):
        h3 = self.holes(t)[2]
        ctx.rectangle(-WALL_OUT, ATTIC, 2 * WALL_OUT, -ATTIC + 26)
        g = cairo.LinearGradient(0, ATTIC, 0, 0)
        g.add_color_stop_rgb(0, *hex_rgb("#a9bcd8"))
        g.add_color_stop_rgb(1, *hex_rgb("#8aa1c4"))
        ctx.set_source(g)
        ctx.fill()
        for y in range(int(ATTIC) + 30, 0, 34):
            ctx.move_to(-WALL_OUT, y)
            ctx.line_to(WALL_OUT, y)
        ctx.set_source_rgba(0.1, 0.15, 0.3, 0.18)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.rectangle(-WALL_OUT - 8, -30, 2 * WALL_OUT + 16, 56)
        ctx.set_source_rgb(*hex_rgb("#6b7280"))
        ctx.fill()
        ctx.rectangle(-WALL_OUT, ATTIC, 2 * WALL_OUT, -ATTIC + 26)
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(4)
        ctx.stroke()
        for x0, y0, w, h in ((-310, -400, 130, 160), (180, -400, 130, 160), (-270, -850, 120, 140), (150, -850, 120, 140)):
            C.rounded_rect(ctx, x0 - 10, y0 - 10, w + 20, h + 20, 6)
            ctx.set_source_rgb(*hex_rgb("#f8fafc"))
            ctx.fill()
            rg = cairo.LinearGradient(0, y0, 0, y0 + h)
            rg.add_color_stop_rgb(0, *hex_rgb("#ffe08a"))
            rg.add_color_stop_rgb(1, *hex_rgb("#ffa94d"))
            ctx.rectangle(x0, y0, w, h)
            ctx.set_source(rg)
            ctx.fill()
            ctx.rectangle(x0 + w / 2 - 4, y0, 8, h)
            ctx.rectangle(x0, y0 + h / 2 - 4, w, 8)
            ctx.set_source_rgb(*hex_rgb("#f8fafc"))
            ctx.fill()
        C.rounded_rect(ctx, -70, -300, 110, 300, 10)
        ctx.set_source_rgb(*hex_rgb("#b91c1c"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.arc(-15, -200, 30, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#166534"))
        ctx.set_line_width(14)
        ctx.stroke()
        ctx.arc(16, -140, 7, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#f5c400"))
        ctx.fill()
        # roof face, chimney, snow, hole
        X = EAVE_X + 14
        ctx.rectangle(-312, roof_line(-282) - 150, 66, 170)
        ctx.set_source_rgb(*hex_rgb("#9f3a24"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(4)
        ctx.stroke()
        C.rounded_rect(ctx, -320, roof_line(-282) - 166, 82, 22, 9)
        ctx.set_source_rgb(*hex_rgb("#f3f7ff"))
        ctx.fill()
        ctx.move_to(-X, roof_line(X) + 14)
        ctx.line_to(0, PEAK_Y)
        ctx.line_to(X, roof_line(X) + 14)
        ctx.close_path()
        g = cairo.LinearGradient(0, PEAK_Y, 0, EAVE_Y)
        g.add_color_stop_rgb(0, *hex_rgb("#8f3418"))
        g.add_color_stop_rgb(1, *hex_rgb("#6b230f"))
        ctx.set_source(g)
        ctx.fill_preserve()
        path = ctx.copy_path()
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.save()
        ctx.append_path(path)
        ctx.clip()
        for y in range(int(PEAK_Y) + 40, int(EAVE_Y) + 20, 38):
            ctx.move_to(-X, y)
            ctx.line_to(X, y)
        ctx.set_source_rgba(0, 0, 0, 0.22)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.restore()
        self._snow_cap(ctx, X, 20)
        if h3:
            hy = roof_line(TX) + 40
            self._jag(ctx, TX, 86, hy - 40, hy + 34, 7)
            ctx.set_source_rgb(*hex_rgb("#1a0d08"))
            ctx.fill()
        self.draw_garland(ctx, t, EAVE_Y + 16, -X + 10, X - 10, sag=18, n=18)

    def draw_ground(self, ctx, t, view, lf):
        vx0, vy0, vx1, vy1 = view
        if vy1 < -400:
            return
        for cx, w, h, col in ((-1500, 1300, 420, "#c7d5ee"), (1300, 1500, 360, "#bccbe6"), (-300, 1900, 220, "#d7e2f5")):
            ctx.move_to(cx - w, 2)
            ctx.curve_to(cx - w * 0.5, -h, cx + w * 0.5, -h, cx + w, 2)
            ctx.close_path()
            ctx.set_source_rgb(*hex_rgb(col))
            ctx.fill()
        for k, x in enumerate((-1250, -1080, -900, 720, 900, 1120, 1320, -2000, 1800)):
            hgt = 170 + 50 * (k % 3)
            ctx.move_to(x - hgt * 0.32, -hgt * 0.05 - 60 * (k % 2))
            ctx.line_to(x, -hgt - 60 * (k % 2))
            ctx.line_to(x + hgt * 0.32, -hgt * 0.05 - 60 * (k % 2))
            ctx.close_path()
            ctx.set_source_rgb(*hex_rgb("#2f5d50"))
            ctx.fill()
        ctx.rectangle(vx0 - 20, -4, vx1 - vx0 + 40, 34)
        ctx.set_source_rgb(*hex_rgb("#eef4ff"))
        ctx.fill()
        g = cairo.LinearGradient(0, 30, 0, 700)
        g.add_color_stop_rgb(0, *hex_rgb("#4a3020"))
        g.add_color_stop_rgb(1, *hex_rgb("#24160d"))
        ctx.rectangle(vx0 - 20, 30, vx1 - vx0 + 40, max(10, vy1 - 30 + 20))
        ctx.set_source(g)
        ctx.fill()
        for k in range(16):
            x = -1500 + k * 197.0
            y = 90 + (k * 61) % 220
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(1, 0.6)
            ctx.arc(0, 0, 16 + (k % 4) * 6, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(0.55, 0.45, 0.38, 0.5)
            ctx.fill()
        if lf > 0:
            a = clamp(lf / 120)
            ctx.save()
            ctx.translate(0, 8)
            ctx.scale(1, 0.12)
            ctx.arc(0, 0, 430 * a, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgb(*hex_rgb("#2b1a0e"))
            ctx.fill()

    def draw_sky(self, ctx, t, cam):
        z, cx, cy = cam
        alt = clamp((-cy - 700) / 5500)
        top = [lerp(a, b, alt) for a, b in zip(hex_rgb("#0b1a3f"), hex_rgb("#03060f"))]
        bot = [lerp(a, b, alt) for a, b in zip(hex_rgb("#2c437e"), hex_rgb("#0c1a3c"))]
        g = cairo.LinearGradient(0, 0, 0, H)
        g.add_color_stop_rgb(0, *top)
        g.add_color_stop_rgb(1, *bot)
        ctx.rectangle(0, 0, W, H)
        ctx.set_source(g)
        ctx.fill()
        for sx, sy, r, ph in self.stars:
            a = (0.35 + 0.65 * alt) * (0.55 + 0.45 * math.sin(t * 2.3 + ph))
            ctx.new_sub_path()
            ctx.arc(360 + sx * 380, sy * 1100, r, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 1, 0.95, a)
            ctx.fill()
        mx, my = 580, 200 + 80 * alt
        rg = cairo.RadialGradient(mx, my, 20, mx, my, 150)
        rg.add_color_stop_rgba(0, 1, 0.97, 0.85, 0.35)
        rg.add_color_stop_rgba(1, 1, 0.97, 0.85, 0)
        ctx.arc(mx, my, 150, 0, 2 * math.pi)
        ctx.set_source(rg)
        ctx.fill()
        ctx.arc(mx, my, 44, 0, 2 * math.pi)
        ctx.set_source_rgb(1, 0.97, 0.86)
        ctx.fill()

    def draw_ladder(self, ctx, t):
        if not (T_FINAL <= t < T_OUTRO):
            return
        u = t - T_FINAL
        sc = ease_out_back(prog(u, 0.0, 0.3))
        if sc <= 0.01:
            return
        (bx, by), (tx_, ty_) = LADDER_B, LADDER_T
        ang = math.atan2(tx_ - bx, -(ty_ - by))
        fall = ease_in_cubic(prog(u, F_JOLT + 0.2, 0.7)) * (math.pi / 2 - ang + 0.05)
        Ln = math.hypot(tx_ - bx, ty_ - by)
        ctx.save()
        ctx.translate(bx, by)
        ctx.rotate(ang + fall)
        ctx.scale(sc, sc)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for x in (-30, 30):
            ctx.move_to(x, 0)
            ctx.line_to(x, -Ln)
        for k in range(1, int(Ln / 70)):
            ctx.move_to(-30, -k * 70)
            ctx.line_to(30, -k * 70)
        ctx.set_source_rgb(*TP.OUTLINE)
        ctx.set_line_width(14)
        ctx.stroke_preserve()
        ctx.set_source_rgb(*hex_rgb("#d97706"))
        ctx.set_line_width(8)
        ctx.stroke()
        ctx.restore()

    def draw_clouds(self, ctx, layer, view):
        vx0, vy0, vx1, vy1 = view
        for x, y, s in (self.clouds if layer == "low" else self.hi_clouds):
            if x + 2 * s < vx0 or x - 2 * s > vx1 or y + s < vy0 or y - s > vy1:
                continue
            TP.cloud(ctx, x, y, s, 0.92 if layer == "low" else 0.55, (0.86, 0.9, 1.0))

    def draw_world(self, ctx, t, z, view):
        ex = self.ext(t)
        lf = self.lift(t)
        bx, by, L, phi, ceil, wmax, wob = self.tree_state(t)
        pts = TP.spine(bx, by, L, phi, ceil=ceil, side=-1, wob=wob, wmax=wmax)
        lights = self.lights_on(t)
        self.draw_ground(ctx, t, view, lf)
        if lf > 0:
            self.draw_clouds(ctx, "high", view)
            rg = cairo.RadialGradient(TX, -L * 0.55, 100, TX, -L * 0.55, L * 0.75)
            rg.add_color_stop_rgba(0, 1, 0.8, 0.4, 0.28 * clamp(lf / 1500))
            rg.add_color_stop_rgba(1, 1, 0.8, 0.4, 0)
            ctx.arc(TX, -L * 0.55, L * 0.75, 0, 2 * math.pi)
            ctx.set_source(rg)
            ctx.fill()
        if ex < 0.999:
            self.draw_interior(ctx, t)
        TP.draw_tree(ctx, pts, L, wmax, lights=lights, t=t, snow=0.8 * clamp(lf / 600))
        if ex < 0.999:
            cp = self.cut_piece(t)
            if cp:
                Lp = L_FARM - L_FIT
                TP.draw_tree(ctx, TP.spine(cp[0], cp[1], Lp, cp[2]), Lp, TP.TAPER * Lp)
            pl = self.plug(t)
            if pl:
                ctx.save()
                ctx.translate(pl[0], pl[1])
                ctx.rotate(pl[2])
                ctx.rectangle(-72, -20, 144, 40)
                ctx.set_source_rgb(*hex_rgb("#e7d9bf"))
                ctx.fill_preserve()
                ctx.set_source_rgb(*TP.OUTLINE)
                ctx.set_line_width(3)
                ctx.stroke()
                ctx.restore()
            self.draw_structure(ctx, t)
            if t >= T_STAND + S_RAISE0 + 0.4 or t < T_STAND:
                self.draw_stand(ctx)
            if T_HOLE <= t < T_OUTRO:
                self.draw_stepladder(ctx, ease_out_back(prog(t, T_HOLE + 0.05, 0.3)))
            self.draw_sleeper(ctx, t, z)
            for i in range(3):
                d = self.person(i, t)
                if not d["out"]:
                    self.draw_person(ctx, i, d, z)
        if ex > 0.001:
            ctx.save()
            ctx.translate(0, -lf)
            if ex < 0.999:
                ctx.push_group()
            self.draw_exterior(ctx, t)
            if ex < 0.999:
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(ex)
            ctx.restore()
            if self.holes(t)[2] and lf <= 0:
                ctx.save()
                ctx.rectangle(-30000, -40000, 60000, 40000 + roof_line(TX) + 40 - lf - 10)
                ctx.clip()
                TP.draw_tree(ctx, pts, L, wmax, lights=lights, t=t, snow=0.8 * clamp(lf / 600), alpha=ex)
                ctx.restore()
        sp = self.star_pos(t)
        if sp:
            x, y, rot, sc, where = sp
            TP.draw_star(ctx, x, y, 34 * sc, rot, 1.0 if where == "tip" else 0.5, t)
        if ex > 0.001:
            self.draw_ladder(ctx, t)
            for i in range(3):
                d = self.person(i, t)
                if d["out"]:
                    self.draw_person(ctx, i, d, z, ex)
        for b in self.bursts:
            b.draw(ctx, t)
        if t >= T_TWIST:
            self.draw_clouds(ctx, "low", view)

    # ------------------------------------------------------------------ screen-space effects
    def draw_snowfall(self, ctx, t):
        a = 0.85 * self.ext(t)
        if a <= 0.01:
            return
        for x0, y0, v, r, amp, ph in self.snow:
            y = (y0 + v * t) % (H + 40) - 20
            x = (x0 + amp * math.sin(t * 0.8 + ph)) % W
            ctx.new_sub_path()
            ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, a)
        ctx.fill()

    def draw_confetti(self, ctx, t):
        for t0 in (T_TRIM + R_RES, T_FINAL + F_DONE):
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

    def flash(self, ctx, a, rgb=(1, 1, 1)):
        if a > 0.003:
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source_rgba(*rgb, min(1.0, a))
            ctx.fill()

    def shake(self, t):
        amp = 0.0
        for t0, a, d in ((T_DOOR + D_POP, 12, 0.45), (self.s_touch, 7, 0.35), (T_TRIM + R_LAND, 4, 0.3),
                         (T_HOLE + H_PLUG, 6, 0.3), (T_HOLE + H_LAND, 8, 0.3), (self.o_ceil, 7, 0.35),
                         (self.o_crash, 16, 0.6), (T_FINAL + F_LAND, 4, 0.3), (T_FINAL + F_JOLT, 18, 0.6),
                         (T_TWIST, 10, 0.5)):
            if t0 <= t < t0 + d:
                amp += a * (1 - prog(t, t0, d))
        if T_FINAL + F_WAIT <= t < T_TWIST:
            amp += lerp(2, 7, prog(t, T_FINAL + F_WAIT, F_JOLT - F_WAIT))
        return C.shake_offset(t, amp, seed=5)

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
        if p <= 0.01 or alpha <= 0.01:
            return
        spr = self.S.text(text, 40, fill="#ffffff", stroke=0)
        ctx.save()
        ctx.translate(360, PILL_Y)
        ctx.scale(p, p)
        C.pill(ctx, 0, 0, spr.get_width() + 60, 66, c1, c2, alpha, outline="#ffffff")
        C.draw_sprite(ctx, spr, 0, 2, 1, alpha)
        ctx.restore()

    def tag(self, ctx, t, text, t0, style="dark", y=TAG_Y, alpha=1.0, x=360):
        p = pop(t, t0, 0.35, 2.2)
        if p <= 0.01 or alpha <= 0.01:
            return
        fill = "#1a1030" if style == "gold" else "#ffffff"
        spr = self.S.text(text, 42, fill=fill, stroke=0)
        c1, c2 = {"gold": ("#f59e0b", "#ffd60a"), "red": ("#b91c1c", "#ef4444"), "green": ("#15803d", "#22c55e"),
                  "dark": ("#0f172a", "#334155")}[style]
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(p, p)
        C.pill(ctx, 0, 0, spr.get_width() + 46, 66, c1, c2, alpha, outline="#ffffff")
        C.draw_sprite(ctx, spr, 0, 2, 1, alpha)
        ctx.restore()

    def ft(self, L):
        return f"{self.spec.get('tag', 'TREE')}: {int(round(L / FT))} FT"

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
        if p > 0.01:
            spr = self.S.rich(((h["pill"], "#ffffff"), ("emoji", h["pill_emoji"])), 44)
            ctx.save()
            ctx.translate(360, 432)
            ctx.scale(p * (1 + 0.04 * math.sin(t * 10)), p)
            C.pill(ctx, 0, 0, spr.get_width() + 64, 78, "#ff4d8d", "#ff8c42", 1 - out, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 2, 1, 1 - out)
            ctx.restore()
        self.flash(ctx, (1 - prog(t, 0.12, 0.16)) * (t >= 0.12) * 0.45 + (1 - prog(t, 0.42, 0.14)) * (t >= 0.42) * 0.3)

    def ui_step(self, ctx, t):
        names = ("door", "stand", "trim", "hole", "roof")
        starts = (T_DOOR, T_STAND, T_TRIM, T_HOLE, T_ROOF, T_FINAL)
        k = max(i for i in range(5) if t >= starts[i])
        T, T1 = starts[k], starts[k + 1]
        s = self.st[names[k]]
        fade = 1 - prog(t, T1 - 0.2, 0.2)
        c1, c2 = STEP_PILLS[k % len(STEP_PILLS)]
        self.round_pill(ctx, t, s.get("pill", f"STEP {k + 1}"), c1, c2, T + 0.02, fade)
        items = [(T + 0.12, s["plan"], "#ffffff")]
        if k == 0:
            items += [(T + D_POP, s.get("pop", "POP!"), "#ff6b6b", 9), (T + D_RES, s["result"], "#ffd60a", 3)]
            if s.get("after"):
                items.append((T + D_AFTER, s["after"], "#ffffff", 2))
        elif k == 1:
            items += [(self.s_touch, s.get("bonk", "BONK!"), "#ff6b6b", 6), (T + S_RES, s["result"], "#ff6b6b", 6)]
            if s.get("after"):
                items.append((T + S_AFTER, s["after"], "#ffffff"))
            a = fade
            self.tag(ctx, t, self.ft(L_FARM), T + S_RES + 0.15, "red", TAG_Y, a)
            self.tag(ctx, t, f"{s.get('ceiling', 'CEILING')}: 8 FT", T + S_RES + 0.45, "dark", TAG_Y + 82, a)
        elif k == 2:
            items += [(T + R_SNIP, s.get("snip", "SNIP!"), "#ffd60a", 4), (T + R_RES, s["result"], "#4ade80", 3),
                      (T + R_AFTER, s["after"], "#ffd60a", 7)]
            if t < T + R_AFTER:
                self.tag(ctx, t, self.ft(L_FIT), T + R_RES + 0.15, "green", TAG_Y, fade)
            else:
                self.tag(ctx, t, self.ft(L_REGROW), T + R_AFTER + 0.2, "red", TAG_Y, fade)
        elif k == 3:
            items += [(T + H_PLUG, s.get("crack", "CRACK!"), "#ffd60a", 6), (T + H_RES, s["result"], "#ffd60a", 4),
                      (T + H_AFTER, s["after"], "#ff6b6b", 6)]
            self.tag(ctx, t, self.ft(L_HOLE), T + H_AFTER + 0.2, "red", TAG_Y, fade)
        else:
            items += [(self.o_crash, s["result"], "#ff4757", 10), (T + O_AFTER, s["after"], "#ffffff")]
            self.tag(ctx, t, self.ft(L_ROOF), self.o_crash + 0.35, "red", TAG_Y, fade, x=190)
        self.head(ctx, t, items, fade)

    def ui_final(self, ctx, t):
        f = self.final
        T = T_FINAL
        self.round_pill(ctx, t, f.get("pill", "FINAL STEP"), PILL_FINAL[0], PILL_FINAL[1], T + 0.02,
                        1 - prog(t, T + F_JOLT - 0.2, 0.2))
        items = [(T + 0.12, f["plan"], "#ffffff"), (T + F_DONE, f["done"], "#4ade80", 3),
                 (T + F_WAIT, f["wait"], "#ffffff"), (T + F_UHOH, f["uhoh"], "#ffd60a", 5),
                 (T + F_JOLT, f["grow"], "#ff4757", 12)]
        self.head(ctx, t, items, 1 - prog(t, T_TWIST - 0.25, 0.25))
        if t >= T + F_JOLT + 0.3:
            L = self.tree_state(t)[2]
            self.tag(ctx, t, self.ft(L), T + F_JOLT + 0.3, "red", TAG_Y, 1 - prog(t, T_TWIST - 0.25, 0.25), x=190)
        self.flash(ctx, 0.35 * (1 - prog(t, T + F_LAND, 0.25)) * (t >= T + F_LAND))
        self.flash(ctx, 0.5 * (1 - prog(t, T + F_JOLT, 0.3)) * (t >= T + F_JOLT))
        if t >= T + F_WAIT:   # a dark, tense edge
            a = 0.4 * prog(t, T + F_WAIT, 1.5)
            rg = cairo.RadialGradient(360, 640, 260, 360, 640, 820)
            rg.add_color_stop_rgba(0, 0, 0, 0, 0)
            rg.add_color_stop_rgba(1, 0.05, 0, 0, a)
            ctx.rectangle(0, 0, W, H)
            ctx.set_source(rg)
            ctx.fill()

    def ui_twist(self, ctx, t):
        tw = self.spec["twist"]
        u = t - T_TWIST
        rg = cairo.RadialGradient(360, 760, 260, 360, 760, 860)
        rg.add_color_stop_rgba(0, 0, 0, 0, 0)
        rg.add_color_stop_rgba(1, 0.02, 0, 0.08, 0.45)
        ctx.rectangle(0, 0, W, H)
        ctx.set_source(rg)
        ctx.fill()
        p = pop(t, T_TWIST + TW_PLOT, 0.35)
        if p > 0:
            C.draw_sprite(ctx, self.S.text(tw["plot"], 92, fill="#ffd60a", stroke=8, shadow=6), 360, 128, p)
        p = pop(t, T_TWIST + TW_REVEAL, 0.4)
        if p > 0:
            spr = self.S.get(("rev", tw["reveal"]), lambda: rich_block(tw["reveal"], 96, 650, stroke=9, shadow=6))
            C.draw_sprite(ctx, spr, 360, 292, p * (1 + 0.02 * math.sin(u * 6)))
        p = pop(t, T_TWIST + TW_SUB, 0.4)
        if p > 0:
            segs = ((tw["sub"], "#ffffff"), ("emoji", tw["sub_emoji"]))
            spr = self.S.rich(segs, 56, stroke=6, shadow=4)
            if spr.get_width() > 660:
                spr = self.S.rich(segs, 46, stroke=6, shadow=4)
            C.draw_sprite(ctx, spr, 360, 452, p)
        self.flash(ctx, 0.85 * (1 - prog(u, 0.0, 0.4)))

    def ui_outro(self, ctx, t):
        o = self.spec["outro"]
        u = t - T_OUTRO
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
            p = pop(t, T_OUTRO + 0.1, 0.4)
            if p > 0:
                spr = self.S.get(("q", o["question"]), lambda: rich_block(o["question"], 84, 640))
                C.draw_sprite(ctx, spr, 360, 236, p)
            for i, (em, txt) in enumerate(o["picks"]):
                bp_ = pop(t, T_OUTRO + 0.9 + 0.22 * i, 0.4, 2.3)
                if bp_ <= 0.01:
                    continue
                x = 228 if i % 2 == 0 else 492
                y = 520 + (i // 2) * 146 + 6 * math.sin(t * 4 + i)
                self.draw_chip(ctx, x, y, em, txt, i, bp_)
            p = pop(t, T_OUTRO + 2.0, 0.4)
            if p > 0.01:
                spr = self.S.rich(((o["cta"], "#ffffff"), ("emoji", o["cta_emoji"])), 46)
                ctx.save()
                ctx.translate(360, 842 + 6 * math.sin(t * 6))
                ctx.scale(p, p)
                C.pill(ctx, 0, 0, spr.get_width() + 76, 90, "#ff4d8d", "#ff8c42", 1, "#ffffff")
                C.draw_sprite(ctx, spr, 0, 2)
                ctx.restore()
            p = pop(t, T_OUTRO + 3.0, 0.4)
            if p > 0:
                spr = self.S.rich(((o["follow"], "#e0ecff"), ("emoji", o["follow_emoji"])), 27, font="inter",
                                  stroke=4, emoji_scale=1.2)
                C.draw_sprite(ctx, spr, 360, 950, p)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(1 - out)
            ctx.restore()
        self.flash(ctx, 0.6 * (1 - prog(u, 0.0, 0.2)))

    def draw_chip(self, ctx, x, y, em, txt, i, sc):
        cols = [("#b91c1c", "#f87171"), ("#1d4ed8", "#60a5fa"), ("#15803d", "#4ade80"), ("#7c3aed", "#c084fc")]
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
        cam = self.cam(t)
        z, cx, cy = cam
        self.draw_sky(ctx, t, cam)
        sx, sy = self.shake(t)
        ctx.save()
        C.apply_shake(ctx, sx, sy)
        ctx.save()
        ctx.translate(360 - cx * z, 640 - cy * z)
        ctx.scale(z, z)
        view = (cx - 360 / z, cy - 640 / z, cx + 360 / z, cy + 640 / z)
        self.draw_world(ctx, t, z, view)
        ctx.restore()
        self.draw_snowfall(ctx, t)
        self.draw_confetti(ctx, t)
        ctx.restore()
        if t < HOOK_END:
            self.ui_hook(ctx, t)
        elif t < T_FINAL:
            self.ui_step(ctx, t)
        elif t < T_TWIST:
            self.ui_final(ctx, t)
        elif t < T_OUTRO:
            self.ui_twist(ctx, t)
        else:
            self.ui_outro(ctx, t)

    def scenes(self):
        return [("hook", 0.0, HOOK_END), ("door", T_DOOR, T_STAND), ("stand", T_STAND, T_TRIM),
                ("trim", T_TRIM, T_HOLE), ("hole", T_HOLE, T_ROOF), ("roof", T_ROOF, T_FINAL),
                ("final", T_FINAL, T_TWIST), ("twist", T_TWIST, T_OUTRO), ("outro", T_OUTRO, DURATION)]

    # ------------------------------------------------------------------ sound
    def build_audio(self, path):
        from advent_calendar import boing
        m = A.Mix(DURATION)
        TF = T_FINAL

        def inten(tt):
            if tt < HOOK_END:
                return 0.75
            if TF + F_WAIT <= tt < TF + F_JOLT:
                return 0.4
            return 0.85 if tt >= T_OUTRO else 1.0

        party_bed(m, 0.0, TF + F_JOLT, bpm=120, intensity_fn=inten, root=57)
        party_bed(m, T_OUTRO, DURATION, bpm=120, intensity_fn=inten, root=57)
        # hook
        m.add(0.0, A.whoosh(0.5), 0.5)
        m.add(0.12, A.boom(1.2, 62), 0.9)
        m.add(0.12, hit(), 0.5)
        m.add(0.42, A.boom(0.9, 75), 0.6)
        m.add(1.25, A.pop_sfx(1.2), 0.5)
        m.add(2.75, A.whoosh(0.4), 0.45)
        # pulls (and again under the outro, which shows the opening scene)
        for base, end in ((0.0, T_DOOR + D_POP), (T_OUTRO, DURATION)):
            k = 0
            while base + 0.75 * k + 0.05 < end:
                tk = base + 0.75 * k + 0.05
                m.add(tk, TP.rustle(0.35, k), 0.45, pan=-0.6)
                m.add(tk, hit(0.25), 0.25, pan=-0.3)
                k += 1
        # step 1: the door
        T = T_DOOR
        m.add(T + 0.02, A.pop_sfx(1.0), 0.4)
        m.add(T + D_POP, A.boom(1.1, 70), 0.9)
        m.add(T + D_POP, A.pop_sfx(0.7), 0.8)
        m.add(T + D_POP, TP.rustle(0.9, 5), 0.9, pan=-0.5)
        m.add(T + D_POP + 0.05, A.whoosh(0.5, up=False), 0.6)
        for j in range(3):
            m.add(T + D_POP + 0.45 + 0.07 * j, hit(), 0.55, pan=-0.2 + 0.3 * j)
        m.add(T + D_RES, A.bell([72, 76, 79], 1.0), 0.45)
        m.add(T + D_AFTER, glock(76, 0.4), 0.3)
        m.add(T + D_AFTER + 0.14, glock(71, 0.5), 0.3)
        # step 2: stand it up
        T = T_STAND
        m.add(T + 0.02, A.pop_sfx(1.05), 0.4)
        m.add(T + S_SLIDE0, TP.rustle(0.7, 6), 0.5)
        m.add(T + S_RAISE0, A.whoosh(1.2), 0.45)
        m.add(T + S_RAISE0 + 0.2, TP.rustle(1.2, 7), 0.45)
        m.add(self.s_touch, tock(0.5), 0.8)
        m.add(self.s_touch, hit(), 0.7)
        m.add(self.s_touch + 0.05, A.creak(0.5), 0.5)
        m.add(T + S_RES, A.sad_trombone(2.0), 0.5)
        m.add(T + S_AFTER, glock(74, 0.4), 0.3)
        m.add(T + S_AFTER + 0.16, glock(77, 0.5), 0.3)
        # step 3: trim the top
        T = T_TRIM
        m.add(T + 0.02, A.pop_sfx(1.1), 0.4)
        m.add(T + R_UP, A.whoosh(0.3), 0.3)
        m.add(T + R_SNIP1, TP.snip(), 0.8)
        m.add(T + R_SNIP, TP.snip(), 0.9)
        m.add(T + R_SNIP + 0.05, A.whoosh(0.5, up=False), 0.45)
        m.add(T + R_LAND, hit(), 0.6)
        m.add(T + R_LAND, TP.rustle(0.4, 8), 0.5)
        m.add(T + R_RES, A.bell([72, 76, 79, 84], 1.2), 0.55)
        m.add(T + R_RES, A.clap(), 0.4)
        m.add(T + R_GROW0, TP.groan(1.0, 80), 0.7)
        m.add(T + R_GROW0, TP.rustle(1.0, 9), 0.5)
        m.add(T + R_AFTER, scratch(0.4), 0.55)
        # step 4: cut a hole
        T = T_HOLE
        m.add(T + 0.02, A.pop_sfx(1.15), 0.4)
        m.add(T + 0.08, A.pop_sfx(0.8), 0.35)
        m.add(T + H_CLIMB0 + 0.25, tock(0.7), 0.4)
        m.add(T + H_CLIMB1 - 0.1, tock(0.8), 0.4)
        k = 0
        while T + H_SAW0 + k * 0.156 < T + H_PLUG - 0.05:
            m.add(T + H_SAW0 + k * 0.156, TP.saw_stroke(0.15, k % 2 == 0), 0.55)
            k += 1
        m.add(T + H_PLUG, TP.crunch(0.6), 0.8)
        m.add(T + H_PLUG + 0.08, boing(0.5), 0.5)
        m.add(T + H_PLUG + 0.08, TP.rustle(0.6, 10), 0.55)
        m.add(T + H_LAND, hit(), 0.7)
        m.add(T + H_LAND, A.boom(0.5, 90), 0.4)
        m.add(T + H_GROW0, TP.groan(1.0, 75), 0.65)
        m.add(T + H_WAKE, glock(88, 0.3), 0.35)
        m.add(T + H_SCREAM, A.riser(0.35), 0.5)
        m.add(T + H_SCREAM + 0.3, boing(0.5), 0.45)
        m.add(T + H_CREEP0, TP.groan(2.0, 60), 0.5)
        m.add(T + H_AFTER, A.drumroll(0.6), 0.25)
        # step 5: the roof
        T = T_ROOF
        m.add(T + 0.02, A.pop_sfx(1.2), 0.4)
        m.add(T + O_GROW0, TP.groan(2.0, 65), 0.7)
        m.add(T + O_GROW0, A.rumble(2.0), 0.5)
        m.add(self.o_ceil, TP.crunch(0.6), 0.7)
        m.add(self.o_crash, A.crash(1.6), 0.95)
        m.add(self.o_crash, TP.crunch(0.9), 0.8)
        rr = random.Random(4)
        for j in range(8):
            m.add(self.o_crash + 0.5 + 0.1 * j + rr.uniform(0, 0.05), tock(rr.uniform(0.5, 0.9)), 0.3,
                  pan=rr.uniform(-0.7, 0.7))
        m.add(T + O_AFTER, glock(72, 0.4), 0.3)
        m.add(T + O_AFTER + 0.16, glock(67, 0.6), 0.3)
        # the final: ladder, star, lights... and it keeps growing
        T = TF
        m.add(T + 0.02, A.pop_sfx(1.0), 0.45)
        m.add(T + 0.05, A.boom(1.4, 50), 0.6)
        k = 0
        while T + F_CLIMB0 + 0.22 * k < T + F_CLIMB1:
            m.add(T + F_CLIMB0 + 0.22 * k, tock(0.6 + 0.02 * k), 0.3, pan=0.6)
            k += 1
        for j in range(3):
            m.add(T + F_CLIMB1 + 0.2 * j, tock(1.1), 0.2, pan=0.4)
        m.add(T + F_THROW, A.whoosh(0.6), 0.6)
        m.add(T + F_LAND, A.bell([79, 83, 86, 91], 1.4), 0.7)
        for j, n in enumerate((84, 88, 91, 96, 100)):
            m.add(T + F_LAND + 0.1 + 0.07 * j, glock(n, 0.5), 0.3)
        m.add(T + F_DONE, A.clap(), 0.45)
        m.add(T + F_WAIT, A.rumble(2.0), 0.55)
        m.add(T + F_UHOH, TP.groan(1.0, 55), 0.75)
        m.add(T + F_UHOH, A.rumble(1.2), 0.6)
        m.add(T + F_JOLT, A.boom(1.6, 45), 1.0)
        m.add(T + F_JOLT, A.crash(1.2), 0.7)
        m.add(T + F_JOLT, hit(), 0.8)
        m.add(T + F_JOLT + 0.3, A.rumble(F_END - F_JOLT), 0.8)
        m.add(T + F_JOLT + 0.3, A.riser(F_END - F_JOLT - 0.3), 0.55)
        m.add(T + F_JOLT + 0.6, TP.groan(1.8, 50), 0.6)
        m.add(T + F_JOLT + 1.2, A.wind(1.4), 0.5)
        # plot twist
        T = T_TWIST
        m.add(T, A.whoosh(0.8), 0.5)
        m.add(T, A.boom(1.4, 55), 0.6)
        m.add(T + 0.2, A.wind(2.4), 0.45)
        m.add(T + TW_PLOT, A.pop_sfx(1.3), 0.4)
        m.add(T + TW_REVEAL, A.bell([72, 76, 79, 84, 88], 1.8), 0.85)
        m.add(T + TW_REVEAL, A.clap(), 0.5)
        rr = random.Random(9)
        for j in range(10):
            m.add(T + TW_REVEAL + 0.05 + j * 0.07, A.pop_sfx(rr.uniform(0.8, 1.8)), 0.12, pan=rr.uniform(-0.8, 0.8))
        m.add(T + TW_SUB, A.pop_sfx(1.1), 0.4)
        music_box(m, T + 1.8, [72, 76, 79, 84, 83, 79, 76, 79], step=0.4, gain=0.22)
        bar = 4 * 60.0 / 120
        party_bed(m, T_OUTRO - 3 * bar, T_OUTRO, bpm=120, intensity_fn=lambda tt: 0.5, root=57)
        m.add(T_OUTRO - 1.1, A.riser(1.1), 0.4)
        O = T_OUTRO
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
