"""'Bottle Stack' template (60 s, 720x1280).

The kung-fu bottle-stack challenge on a snowy rooftop: players take turns leaping up to balance one
more water bottle on the tower (every other one upside down) and land in a kung-fu pose, while the
camera pulls back as the tower grows. Some turns wobble; a player who gets bonked by their own
bottle or slips on the landing is out -> the last player tops the tower with a giant leap -> a
pigeon lands on the top bottle and the whole tower comes down (the plot twist) -> comment CTA over
the opening scene, so the Short loops. Texts, turn order, poses and fails come from the spec.
"""
import math
import random

import cairocffi as cairo
import numpy as np

import audio as A
import core as C
from advent_calendar import boing, glock, rays, rich_block, scratch, sparkle
from copy_the_monkey import (HUMAN, OUTLINE, POSES, P, bezier, dot, mirror, mix, music_box,
                             parse_marked, shade, shifted, solve, stroke2, va, vm)
from core import (H, W, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, hex_rgb,
                  lerp, pop, prog)

DURATION = 60.0
HOOK_END = 3.0
FINAL_T0 = 32.6
OUTRO_T0 = 52.0
# the final (times from its start)
F_INTRO, F_GO, F_JUMP, F_PLACE, F_DROP, F_LAND, F_WIN = 0.1, 1.0, 2.2, 3.35, 3.5, 4.35, 4.75
F_WAIT, F_PG0, F_PGLAND, F_UHOH, F_FALL = 6.5, 6.7, 8.3, 8.85, 9.35
F_PGT0, F_PGTABLE, F_DUR = 10.3, 11.3, 12.4
TWIST_T0 = FINAL_T0 + F_DUR
TW_PLOT, TW_REVEAL, TW_SUB, TW_BAND, TW_CHOPS = 0.15, 0.65, 1.35, 0.55, (2.4, 4.0, 5.5)

# world: x = 0 is the tower, y = 0 is the roof line the players stand on (y grows downward)
FLOOR_SY, TOP_SY = 1030, 350
TABLE_TOP, TABLE_FOOT, TABLE_HW = -270.0, -66.0, 118.0
BH, BW = 88.0, 38.0
HOLD_K = 0.3                     # the hand holds a bottle this far below its centre
PARAPET_TOP, PARAPET_BOT = -178.0, -120.0
BOTTLE_FLOOR = -24.0             # where fallen bottles come to rest
HOME_X = [-210.0, 0.0, 210.0]
PSCALE = 0.88
PG_S = 1.45                      # pigeon size
PG_TABLE_X = 88.0
PILL_Y, HEAD_Y = 150, 262
G = 2400.0
G_FALL, BREAK_TH, LEAN_TOP = 5200.0, 0.32, 26.0
PANTS = "#262a40"
PILL_FINAL = ("#be123c", "#f59e0b")
CONFETTI = ["#ffd60a", "#ff4d6d", "#3a86ff", "#22c55e", "#ffffff", "#c084fc"]
LIGHT_COLS = ["#ff4d4d", "#ffd166", "#4ade80", "#60a5fa"]
EVENTS = ("ok", "wobble", "bonk", "slip")
SHOUTS = ["HI-YAH!", "HUAH!", "EASY!", "SMOOTH!", "HAI!", "NAILED IT!"]
LABELS = {"wobble": "IT'S WOBBLING...", "bonk": "BONK!", "slip": "SLIPPED!"}
RESULTS = {"wobble": "STILL STANDING?!"}
HOLDS = {"wobble": 2.05, "bonk": 2.15, "slip": 2.1}

# ----------------------------------------------------------------------------- poses

KP = dict(POSES)
KP.update({
    "ready": P(la=36, le=-138, ra=36, re=-138, ll=13, lk=-12, rl=13, rk=-12),
    "show": P(la=36, le=-138, ra=165, re=4, ll=13, lk=-12, rl=13, rk=-12),
    "crouch": P(la=24, le=-62, ra=24, re=-62, ll=42, lk=-84, rl=42, rk=-84),
    "crouch_carry": P(la=24, le=-62, ra=160, re=4, ll=42, lk=-84, rl=42, rk=-84),
    "reach": P(la=80, le=16, ra=132, re=10, ll=14, lk=-36, rl=18, rk=-60),
    "tuck": P(la=46, le=-134, ra=46, re=-134, ll=60, lk=-144, rl=60, rk=-144),
    "crane": P(tilt=-4, la=124, le=36, ra=124, re=36, ll=4, rl=98, rk=-112),
    "high_kick": P(lean=-12, tilt=8, la=104, le=8, ra=42, re=-136, ll=5, rl=116, rk=2),
    "horse_chop": P(la=30, le=-132, ra=94, re=-4, ll=44, lk=-60, rl=44, rk=-60),
    "tiger": P(la=152, le=-48, ra=152, re=-48, ll=32, lk=-44, rl=32, rk=-44),
    "lying": P(rot=90, tilt=-12, la=150, le=24, ra=36, re=12, ll=18, lk=12, rl=38, rk=-12),
    "dizzy": P(lean=6, tilt=24, la=20, le=-10, ra=20, re=-10, ll=78, lk=62, rl=78, rk=62),
})
LAND_POSES = ("crane", "high_kick", "horse_chop", "tiger")


def lowest(S):
    """Lowest point of a solved figure (its feet, usually), pelvis at the origin."""
    R = HUMAN
    tw = R["torso_w"]
    hl = (R["torso_len"] + tw * 0.3) / 2 - tw / 2
    pts = [(va(S["tc"], vm(S["up"], hl)), tw / 2), (va(S["tc"], vm(S["up"], -hl)), tw / 2),
           (S["head"], R["head_r"] * 1.05)]
    pts += [(S[k], R["limb_w"] / 2) for k in ("eL", "eR", "kL", "kR")]
    pts += [(S[k], R["hand_r"]) for k in ("hL", "hR")]
    pts += [(S[k], R["foot_r"]) for k in ("fL", "fR")]
    return max(c[0][1] + c[1] for c in pts)


# ----------------------------------------------------------------------------- bottles

def bottle_path(ctx):
    ctx.move_to(-7.5, -44)
    ctx.line_to(7.5, -44)
    ctx.line_to(7.5, -36)
    ctx.line_to(9.5, -36)
    ctx.line_to(9.5, -31)
    ctx.curve_to(11, -25, 19, -23, 19, -14)
    ctx.line_to(19, 38)
    ctx.curve_to(19, 42, 16, 44, 12, 44)
    ctx.line_to(-12, 44)
    ctx.curve_to(-16, 44, -19, 42, -19, 38)
    ctx.line_to(-19, -14)
    ctx.curve_to(-19, -23, -11, -25, -9.5, -31)
    ctx.line_to(-9.5, -36)
    ctx.line_to(-7.5, -36)
    ctx.close_path()


def draw_bottle(ctx, x, y, ang, inv, col, s=1.0):
    """A plain, unbranded water bottle centred on (x, y); upside down when inv."""
    if s <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang + (math.pi if inv else 0.0))
    ctx.scale(s, s)
    bottle_path(ctx)
    path = ctx.copy_path()
    ctx.set_source_rgb(*hex_rgb("#dff2ff"))
    ctx.fill()
    ctx.save()
    ctx.append_path(path)
    ctx.clip()
    if inv:   # the water settles at whichever end is down
        ctx.rectangle(-30, -50, 60, 50)
    else:
        ctx.rectangle(-30, 0, 60, 50)
    ctx.set_source_rgba(*hex_rgb("#4aa8f0"), 0.85)
    ctx.fill()
    ctx.rectangle(-30, 8, 60, 17)
    ctx.set_source_rgb(*hex_rgb(col))
    ctx.fill()
    ctx.rectangle(-30, 8, 60, 3)
    ctx.set_source_rgba(1, 1, 1, 0.35)
    ctx.fill()
    ctx.rectangle(-13, -18, 5, 54)
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.fill()
    ctx.restore()
    ctx.rectangle(-7.5, -44, 15, 8)
    ctx.set_source_rgb(*hex_rgb("#f8fafc"))
    ctx.fill()
    ctx.append_path(path)
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(3)
    ctx.stroke()
    ctx.restore()


# ----------------------------------------------------------------------------- sound

def tock(pitch=1.0, dur=0.14):
    """A hollow plastic-bottle knock."""
    t = A.t_arr(dur)
    f = 1150 * pitch
    body = np.sin(2 * np.pi * f * t) * np.exp(-t * 45) + 0.5 * np.sin(2 * np.pi * f * 1.53 * t) * np.exp(-t * 60)
    click = A.bp(A.noise(dur), 2000, 7000) * np.exp(-t * 120)
    hollow = 0.6 * np.sin(2 * np.pi * 240 * pitch * t) * np.exp(-t * 30)
    return (0.6 * body + 0.5 * click + hollow) * np.minimum(1, t / 0.001)


def hit(dur=0.35):
    """A punchy landing thump."""
    t = A.t_arr(dur)
    f = 60 + 160 * np.exp(-t * 40)
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    return np.sin(ph) * np.exp(-t * 9) + 0.6 * A.lp(A.noise(dur), 3500) * np.exp(-t * 28)


def coo(dur=0.5, f0=360):
    """A soft two-tone pigeon coo, synthesized."""
    t = A.t_arr(dur)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    f = f0 * (1 + 0.08 * np.sin(2 * np.pi * 7 * t)) * (1 - 0.12 * t / dur)
    ph = 2 * np.pi * np.cumsum(f) / A.SR
    x = np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.15 * A.lp(A.noise(dur), 900)
    return A.lp(x, 1200) * env * 0.7


def flap(dur=0.09):
    t = A.t_arr(dur)
    return A.bp(A.noise(dur), 400, 2600) * np.sin(np.pi * np.clip(t / dur, 0, 1)) * 0.9


# ----------------------------------------------------------------------------- camera helpers

def floor_cam(z, fsy=FLOOR_SY):
    """Camera (zoom, world x, world y at the screen centre) with the roof line at screen y fsy."""
    return (z, 0.0, (640 - fsy) / z)


def focus_cam(z, x, y, sx=360, sy=640):
    return (z, x + (360 - sx) / z, y + (640 - sy) / z)


def blend_cam(a, b, p):
    if p <= 0:
        return a
    if p >= 1:
        return b
    return (math.exp(lerp(math.log(a[0]), math.log(b[0]), p)), lerp(a[1], b[1], p), lerp(a[2], b[2], p))


def z_for(n):
    """Zoom that keeps a tower of n bottles (and the roof) under the headline."""
    return min(1.0, (FLOOR_SY - TOP_SY) / (-TABLE_TOP + n * BH + 70))


# ----------------------------------------------------------------------------- template

class BottleStack:
    def __init__(self, spec):
        self.spec = spec
        self.S = C.Sprites()
        self.players = spec["players"]
        assert len(self.players) == 3, "bottle_stack needs 3 players"
        seed = spec.get("seed", 7)
        rnd = random.Random(seed)
        self._plan(spec)
        self._simulate_collapse(random.Random(seed + 1))
        self.stars = [(rnd.uniform(-1500, 1500), rnd.uniform(-3000, -330), rnd.uniform(0.9, 2.3),
                       rnd.uniform(0, 6.28)) for _ in range(300)]
        self._skyline(rnd)
        self.snow = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(40, 95), rnd.uniform(1.6, 4.2),
                      rnd.uniform(8, 26), rnd.uniform(0, 6.28)) for _ in range(70)]
        self.confetti = [(rnd.uniform(20, 700), rnd.uniform(-420, -20), rnd.uniform(-90, 90),
                          rnd.uniform(160, 420), rnd.uniform(-9, 9), rnd.choice(CONFETTI), rnd.uniform(7, 12),
                          rnd.uniform(0, 6.28)) for _ in range(110)]
        self.patches = [(rnd.uniform(-1500, 1500), rnd.uniform(-100, 500), rnd.uniform(40, 140)) for _ in range(26)]

    # ------------------------------------------------------------------ planning
    def _leap(self, i, side, slot, name):
        """Where player i has to be to put a bottle in `slot`, and how long the jump takes."""
        hx = HOME_X[i]
        rp = KP["reach"] if side < 0 else mirror(KP["reach"])
        show = KP["show"] if side < 0 else mirror(KP["show"])
        crouch = KP["crouch_carry"] if side < 0 else mirror(KP["crouch_carry"])
        hand = "hR" if side < 0 else "hL"
        S = solve(rp, HUMAN)
        slot_cy = TABLE_TOP - (slot + 0.5) * BH
        tx = 0.0 - PSCALE * S[hand][0]
        ty = slot_cy + BH * HOLD_K - PSCALE * S[hand][1]
        cy0 = -PSCALE * lowest(solve(crouch, HUMAN))
        lp = KP[name] if hx <= 0 else mirror(KP[name])
        ly = -PSCALE * lowest(solve(lp, HUMAN))
        rise = cy0 - ty
        la = 0.4 + 0.00045 * rise
        ld = 0.38 + 0.00035 * rise
        u_jump = 0.28
        u_place = u_jump + la
        u_fall = u_place + 0.12
        return dict(i=i, hx=hx, side=side, slot=slot, inv=slot % 2 == 1, rp=rp, show=show, crouch=crouch,
                    hand=hand, tx=tx, ty=ty,
                    cy0=cy0, lp=lp, ly=ly, U_JUMP=u_jump, U_PLACE=u_place, U_FALL=u_fall,
                    U_LAND=u_fall + ld, name=name)

    def _plan(self, spec):
        alive = [0, 1, 2]
        count = 0
        plans = []
        self.out_k = {}
        for k, tr in enumerate(spec["turns"]):
            i = int(tr["player"])
            assert i in alive, f"turn {k + 1}: player {i} is already out"
            ev = tr.get("event", "ok")
            assert ev in EVENTS, f"turn {k + 1}: unknown event {ev}"
            name = tr.get("pose", LAND_POSES[k % len(LAND_POSES)])
            assert name in LAND_POSES, f"turn {k + 1}: unknown pose {name}"
            hx = HOME_X[i]
            side = -1 if hx < 0 else (1 if hx > 0 else (-1 if k % 2 == 0 else 1))
            p = self._leap(i, side, count, name)
            p.update(k=k, ev=ev, spin=1 if k >= 3 else 0,
                     shout=tr.get("shout", SHOUTS[k % len(SHOUTS)]),
                     label=tr.get("label", LABELS.get(ev, "")),
                     result=tr.get("result", RESULTS.get(ev, "")))
            if ev in ("bonk", "slip"):
                assert p["result"], f"turn {k + 1}: a {ev} needs a result text"
                alive.remove(i)
                self.out_k[i] = k
            if ev == "bonk":
                p["U_BONK"] = p["U_LAND"] + 0.5
                p["U_TIP"] = p["U_BONK"] - 0.62
                lpS = solve(p["lp"], HUMAN)
                hx_, hy_ = lpS["head"]
                p["head"] = (p["hx"] + PSCALE * hx_, p["ly"] + PSCALE * (hy_ - HUMAN["head_r"] * 1.05))
                p["away"] = 1 if p["hx"] > 0 else -1
            if ev == "slip":
                p["U_SLIP"] = p["U_LAND"] + 0.6
                p["fall_dir"] = -1 if p["hx"] <= 0 else 1
            plans.append(p)
            if ev != "bonk":
                count += 1
        assert len(alive) == 1, "exactly one player must be left for the final"
        self.winner = alive[0]
        total = FINAL_T0 - HOOK_END
        fixed = sum(p["U_LAND"] for p in plans) + sum(HOLDS[p["ev"]] for p in plans if p["ev"] != "ok")
        # plain turns share the rest, a little quicker early on and slower as the tower gets scary
        nt = max(1, len(plans) - 1)
        wts = {p["k"]: 0.8 + 0.4 * p["k"] / nt for p in plans if p["ev"] == "ok"}
        unit = (total - fixed) / max(1e-6, sum(wts.values()))
        holds = {k: unit * w for k, w in wts.items()}
        assert holds and 0.7 <= min(holds.values()) and max(holds.values()) <= 2.0, \
            f"turns don't fit: plain turns would hold {min(holds.values()):.2f}-{max(holds.values()):.2f} s (use 9-11 turns)"
        t = HOOK_END
        for p in plans:
            p["D"] = p["U_LAND"] + (HOLDS[p["ev"]] if p["ev"] != "ok" else holds[p["k"]])
            p["T0"] = t
            t += p["D"]
            p["z"] = z_for(p["slot"] + 1)
        self.plans = plans
        self.bottles = [dict(slot=p["slot"], col=self.players[p["i"]]["color"], t=p["T0"] + p["U_PLACE"])
                        for p in plans if p["ev"] != "bonk"]
        # the final
        f = spec["final"]
        name = f.get("pose", "crane")
        assert name in LAND_POSES
        hx = HOME_X[self.winner]
        side = -1 if hx <= 0 else 1
        fp = self._leap(self.winner, side, count, name)
        S = solve(fp["rp"], HUMAN)
        fp.update(U_JUMP=F_JUMP, U_PLACE=F_PLACE, U_FALL=F_DROP, U_LAND=F_LAND)
        self.fplan = fp
        self.bottles.append(dict(slot=count, col=self.players[self.winner]["color"], t=FINAL_T0 + F_PLACE))
        self.n_final = count + 1
        self.z_final = z_for(self.n_final)
        self.top_y = TABLE_TOP - self.n_final * BH
        # the tower sways a little with every bottle, a lot on a 'wobble'
        imp = []
        for p in plans:
            n_after = p["slot"] + 1
            imp.append((p["T0"] + p["U_PLACE"] + 0.02, 5 + 1.1 * n_after, 1.5, 2.4))
            if p["ev"] == "wobble":
                imp.append((p["T0"] + p["U_PLACE"] + 0.25, 60 + 3 * n_after, 0.9, 0.85))
            if p["ev"] == "slip":
                imp.append((p["T0"] + p["U_SLIP"] + 0.34, 12, 1.4, 2.0))
            if p["ev"] == "bonk":
                imp.append((p["T0"] + p["U_TIP"], 9, 1.6, 2.2))
        imp.append((FINAL_T0 + F_PLACE + 0.02, 26, 1.0, 1.4))
        imp.append((FINAL_T0 + F_PGLAND, 8, 1.3, 1.8))
        self.impulses = imp

    def _simulate_collapse(self, rnd):
        """The final tower falls over to the left: a rigid topple, then every bottle flies free."""
        n = self.n_final
        L = n * BH
        kk = 3 * G_FALL / (2 * L)
        th = math.asin(min(0.3, LEAN_TOP / L))
        om = 2 * LEAN_TOP / (F_FALL - F_UHOH) / L
        dt = 1 / 600
        frames, bodies, phase = [], None, 1
        self.impacts = []
        crash = None
        nfr = int((F_DUR - F_FALL) * 30) + 3
        for fi in range(nfr):
            if phase == 1:
                frames.append([(-(k + 0.5) * BH * math.sin(th), TABLE_TOP - (k + 0.5) * BH * math.cos(th), -th)
                               for k in range(n)])
            else:
                frames.append([(b[0], b[1], b[4]) for b in bodies])
            for s in range(20):
                tt = fi / 30 + s * dt
                if phase == 1:
                    om += kk * math.sin(th) * dt
                    th += om * dt
                    if th >= BREAK_TH:
                        phase = 2
                        bodies = []
                        for k in range(n):
                            r = (k + 0.5) * BH
                            x, y = -r * math.sin(th), TABLE_TOP - r * math.cos(th)
                            vx = -om * r * math.cos(th) * 0.62 + rnd.uniform(-110, 110)
                            vy = om * r * math.sin(th) * 0.62 + rnd.uniform(-220, 30)
                            av = -om * rnd.uniform(0.8, 3.2) * rnd.choice((1, 1, -1))
                            bodies.append([x, y, vx, vy, -th, av, False])
                    continue
                for b in bodies:
                    hit_v = self._step(b, dt)
                    if hit_v > 220:
                        self.impacts.append((tt, hit_v))
                        if crash is None:
                            crash = tt
        self.collapse = frames
        self.crash_u = F_FALL + (crash if crash is not None else 1.2)

    @staticmethod
    def _step(b, dt):
        x, y, vx, vy, a, av, _ = b
        vy += G * dt
        x += vx * dt
        y += vy * dt
        a += av * dt
        ext = 44 * abs(math.cos(a)) + 19 * abs(math.sin(a))
        floor = TABLE_TOP if (abs(x) < TABLE_HW and y < TABLE_TOP) else BOTTLE_FLOOR
        impact = 0.0
        if y + ext > floor:
            y = floor - ext
            if vy > 0:
                impact = vy
                vy = -vy * 0.3 if vy > 120 else 0.0
                vx *= 0.72
                av *= 0.6
            vx *= 1 - 2.5 * dt
            flat = math.pi / 2 + math.pi * round((a - math.pi / 2) / math.pi)
            a += (flat - a) * min(1.0, 7 * dt)
            av *= 1 - 5 * dt
        b[:] = [x, y, vx, vy, a, av, False]
        return impact

    # ------------------------------------------------------------------ static scenery data
    def _skyline(self, rnd):
        self.buildings, self.windows, self.blinkers = [], [], []
        x = -1600.0
        while x < 1600:
            w = rnd.uniform(80, 170)
            far = abs(x + w / 2) / 1600
            top = PARAPET_TOP - rnd.uniform(70, 300) - 260 * far * rnd.uniform(0.4, 1.0)
            self.buildings.append((x, top, w))
            for wy in np.arange(top + 18, PARAPET_TOP - 10, 24):
                for wx in np.arange(x + 12, x + w - 16, 20):
                    if rnd.random() < 0.28:
                        self.windows.append((wx, wy))
            if rnd.random() < 0.25:
                self.blinkers.append((x + w / 2, top - 36, rnd.uniform(0, 6.28)))
            x += w + rnd.uniform(-10, 18)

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

    def cam(self, t):
        seg, k, u = self.segment(t)
        if seg in ("hook", "outro"):
            return floor_cam(1.0)
        if seg == "turn":
            z0 = self.plans[k - 1]["z"] if k > 0 else 1.0
            z1 = self.plans[k]["z"]
            return floor_cam(math.exp(lerp(math.log(z0), math.log(z1), ease_in_out(prog(u, 0.0, 0.55)))))
        wide = (0.58, -170.0, (640 - 1000) / 0.58)
        if seg == "final":
            z0 = self.plans[-1]["z"]
            base = floor_cam(math.exp(lerp(math.log(z0), math.log(self.z_final), ease_in_out(prog(u, 0.0, 0.6)))))
            top = focus_cam(1.3, 0.0, self.top_y + 10, sy=650)
            c = blend_cam(base, top, ease_in_out(prog(u, F_WAIT + 0.15, F_PGLAND - F_WAIT - 0.1)))
            return blend_cam(c, wide, ease_in_out(prog(u, F_UHOH + 0.3, F_FALL - F_UHOH + 0.2)))
        if seg == "twist":
            near = focus_cam(1.45, 40.0, TABLE_TOP, sy=720)
            return blend_cam(wide, near, ease_in_out(prog(u, 0.0, 0.9)))
        return floor_cam(1.0)

    def shake(self, t):
        seg, k, u = self.segment(t)
        amp = 0.0
        if seg == "hook":
            amp = 14 * (1 - prog(t, 0.12, 0.3)) * (t >= 0.12) + 9 * (1 - prog(t, 0.42, 0.3)) * (t >= 0.42)
        elif seg == "turn":
            p = self.plans[k]
            if u >= p["U_LAND"]:
                amp += 6 * (1 - prog(u, p["U_LAND"], 0.3))
            if p["ev"] == "bonk" and u >= p["U_BONK"]:
                amp += 10 * (1 - prog(u, p["U_BONK"], 0.35))
            if p["ev"] == "slip" and u >= p["U_SLIP"] + 0.32:
                amp += 12 * (1 - prog(u, p["U_SLIP"] + 0.32, 0.4))
        elif seg == "final":
            if u >= F_LAND:
                amp += 12 * (1 - prog(u, F_LAND, 0.35))
            if F_UHOH <= u < F_FALL + 0.4:
                amp += 2.5 * prog(u, F_UHOH, 0.4)
            if u >= self.crash_u:
                amp += 24 * (1 - prog(u, self.crash_u, 0.9))
        elif seg == "twist":
            amp += 10 * (1 - prog(u, 0.0, 0.5))
            for c in TW_CHOPS:
                if u >= c:
                    amp += 6 * (1 - prog(u, c, 0.25))
        return C.shake_offset(t, amp, seed=4)

    # ------------------------------------------------------------------ backdrop (world space)
    def draw_backdrop(self, ctx, t, z, view):
        x0, y0, x1, y1 = view
        g = cairo.LinearGradient(0, -2700, 0, PARAPET_TOP)
        g.add_color_stop_rgb(0, *hex_rgb("#050716"))
        g.add_color_stop_rgb(0.45, *hex_rgb("#0c1235"))
        g.add_color_stop_rgb(0.8, *hex_rgb("#1d1a52"))
        g.add_color_stop_rgb(1, *hex_rgb("#3b2768"))
        ctx.rectangle(x0 - 20, y0 - 20, x1 - x0 + 40, y1 - y0 + 40)
        ctx.set_source(g)
        ctx.fill()
        for sx, sy, r, ph in self.stars:
            if sx < x0 or sx > x1 or sy < y0 or sy > y1:
                continue
            a = 0.35 + 0.65 * abs(math.sin(t * 1.3 + ph))
            ctx.new_path()
            ctx.arc(sx, sy, r / z, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 1, 0.95, a)
            ctx.fill()
        mx, my = -235.0, -905.0
        rg = cairo.RadialGradient(mx, my, 30, mx, my, 170)
        rg.add_color_stop_rgba(0, 1, 0.95, 0.8, 0.35)
        rg.add_color_stop_rgba(1, 1, 0.95, 0.8, 0)
        ctx.arc(mx, my, 170, 0, 2 * math.pi)
        ctx.set_source(rg)
        ctx.fill()
        ctx.arc(mx, my, 44, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#fff3d1"))
        ctx.fill()
        for cx_, cy_, cr in ((-12, -10, 9), (14, 12, 6), (8, -18, 4)):
            ctx.arc(mx + cx_, my + cy_, cr, 0, 2 * math.pi)
            ctx.set_source_rgba(0.85, 0.78, 0.6, 0.45)
            ctx.fill()
        # city skyline behind the roof
        for bx, top, w in self.buildings:
            if bx + w < x0 or bx > x1:
                continue
            ctx.rectangle(bx, top, w, PARAPET_BOT - top)
        ctx.set_source_rgb(*hex_rgb("#141433"))
        ctx.fill()
        for bx, top, w in self.buildings:
            if bx + w < x0 or bx > x1:
                continue
            ctx.rectangle(bx, top, 3, PARAPET_BOT - top)
        ctx.set_source_rgba(1, 1, 1, 0.05)
        ctx.fill()
        for wx, wy in self.windows:
            if wx < x0 - 20 or wx > x1:
                continue
            ctx.rectangle(wx, wy, 9, 11)
        ctx.set_source_rgba(1, 0.82, 0.48, 0.5)
        ctx.fill()
        for bx, by, ph in self.blinkers:
            ctx.move_to(bx, by + 36)
            ctx.line_to(bx, by)
            ctx.set_source_rgba(0.5, 0.5, 0.6, 0.6)
            ctx.set_line_width(3)
            ctx.stroke()
            on = 0.5 + 0.5 * math.sin(t * 3 + ph)
            ctx.arc(bx, by, 5, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.25, 0.25, 0.4 + 0.6 * on)
            ctx.fill()
        # roof floor
        fg = cairo.LinearGradient(0, PARAPET_BOT, 0, 700)
        fg.add_color_stop_rgb(0, *hex_rgb("#3a3f5c"))
        fg.add_color_stop_rgb(0.35, *hex_rgb("#2c3048"))
        fg.add_color_stop_rgb(1, *hex_rgb("#1a1c2c"))
        ctx.rectangle(x0 - 20, PARAPET_BOT, x1 - x0 + 40, max(10, y1 - PARAPET_BOT + 20))
        ctx.set_source(fg)
        ctx.fill()
        ctx.save()
        ctx.rectangle(x0 - 20, PARAPET_BOT, x1 - x0 + 40, max(10, y1 - PARAPET_BOT + 20))
        ctx.clip()
        for kx in range(-30, 31):
            ctx.move_to(kx * 60, PARAPET_BOT)
            ctx.line_to(kx * 170, 700)
        ctx.set_source_rgba(0, 0, 0, 0.16)
        ctx.set_line_width(2)
        ctx.stroke()
        for j in range(1, 14):
            yy = PARAPET_BOT + (j ** 1.8) * 6.0
            ctx.move_to(x0 - 20, yy)
            ctx.line_to(x1 + 20, yy)
        ctx.set_source_rgba(0, 0, 0, 0.1)
        ctx.stroke()
        for px_, py_, pr in self.patches:
            ctx.save()
            ctx.translate(px_, py_)
            ctx.scale(1, 0.22)
            ctx.arc(0, 0, pr, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(0.92, 0.96, 1, 0.13)
            ctx.fill()
        ctx.restore()
        # props: a vent box (left) and a chimney (right)
        for vx, vw, vh in ((-560.0, 150.0, 90.0), (-1150.0, 120.0, 130.0)):
            C.rounded_rect(ctx, vx - vw / 2, PARAPET_BOT + 30 - vh, vw, vh, 6)
            ctx.set_source_rgb(*hex_rgb("#5b6283"))
            ctx.fill_preserve()
            ctx.set_source_rgb(*OUTLINE)
            ctx.set_line_width(3)
            ctx.stroke()
            for j in range(4):
                ctx.move_to(vx - vw / 2 + 16, PARAPET_BOT + 30 - vh + 18 + j * 16)
                ctx.line_to(vx + vw / 2 - 16, PARAPET_BOT + 30 - vh + 18 + j * 16)
            ctx.set_source_rgba(0, 0, 0, 0.3)
            ctx.set_line_width(5)
            ctx.stroke()
            C.rounded_rect(ctx, vx - vw / 2 - 4, PARAPET_BOT + 30 - vh - 8, vw + 8, 14, 7)
            ctx.set_source_rgb(*hex_rgb("#eef4ff"))
            ctx.fill()
        for cxh in (560.0, 1120.0):
            ctx.rectangle(cxh - 36, PARAPET_TOP - 120, 72, 150)
            ctx.set_source_rgb(*hex_rgb("#7a3b2e"))
            ctx.fill_preserve()
            ctx.set_source_rgb(*OUTLINE)
            ctx.set_line_width(3)
            ctx.stroke()
            C.rounded_rect(ctx, cxh - 44, PARAPET_TOP - 132, 88, 18, 6)
            ctx.set_source_rgb(*hex_rgb("#eef4ff"))
            ctx.fill()
        # parapet with a snow cap and string lights
        ctx.rectangle(x0 - 20, PARAPET_TOP, x1 - x0 + 40, PARAPET_BOT - PARAPET_TOP)
        ctx.set_source_rgb(*hex_rgb("#4a4f70"))
        ctx.fill()
        for bxk in range(int(x0 // 64) - 1, int(x1 // 64) + 2):
            ctx.move_to(bxk * 64, PARAPET_TOP + 4)
            ctx.line_to(bxk * 64, PARAPET_BOT)
        ctx.move_to(x0 - 20, (PARAPET_TOP + PARAPET_BOT) / 2)
        ctx.line_to(x1 + 20, (PARAPET_TOP + PARAPET_BOT) / 2)
        ctx.set_source_rgba(0, 0, 0, 0.18)
        ctx.set_line_width(2)
        ctx.stroke()
        ctx.rectangle(x0 - 20, PARAPET_BOT - 6, x1 - x0 + 40, 6)
        ctx.set_source_rgba(0, 0, 0, 0.25)
        ctx.fill()
        ctx.move_to(x0 - 20, PARAPET_TOP + 6)
        xs = np.arange(math.floor(x0 / 30) * 30 - 30, x1 + 60, 30)
        for xx in xs:
            ctx.line_to(xx, PARAPET_TOP - 9 - 4 * math.sin(xx * 0.05) - 3 * math.sin(xx * 0.13))
        ctx.line_to(x1 + 20, PARAPET_TOP + 6)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#eef4ff"))
        ctx.fill()
        self.draw_lights(ctx, t, x0, x1)

    def draw_lights(self, ctx, t, x0, x1):
        span = 180.0
        y_hook = PARAPET_TOP + 8
        k0, k1 = int(x0 // span) - 1, int(x1 // span) + 1
        for k in range(k0, k1 + 1):
            a, b = k * span, (k + 1) * span
            ctx.move_to(a, y_hook)
            ctx.curve_to(a + span * 0.3, y_hook + 26, b - span * 0.3, y_hook + 26, b, y_hook)
        ctx.set_source_rgba(0.05, 0.08, 0.06, 0.9)
        ctx.set_line_width(2.5)
        ctx.stroke()
        for k in range(k0, k1 + 1):
            for j in range(4):
                u = (j + 0.5) / 4
                a = k * span
                bx = a + span * u
                by = y_hook + 26 * 4 * u * (1 - u) * 0.75 + 9
                idx = k * 4 + j
                col = hex_rgb(LIGHT_COLS[idx % 4])
                tw = 0.55 + 0.45 * math.sin(t * 2.6 + idx * 1.7)
                rg = cairo.RadialGradient(bx, by, 0, bx, by, 24)
                rg.add_color_stop_rgba(0, *col, 0.5 * tw)
                rg.add_color_stop_rgba(1, *col, 0)
                ctx.arc(bx, by, 24, 0, 2 * math.pi)
                ctx.set_source(rg)
                ctx.fill()
                ctx.save()
                ctx.translate(bx, by)
                ctx.scale(0.72, 1)
                ctx.arc(0, 0, 8, 0, 2 * math.pi)
                ctx.restore()
                ctx.set_source_rgba(*col, 0.65 + 0.35 * tw)
                ctx.fill()

    def draw_table(self, ctx):
        ctx.save()
        ctx.translate(0, TABLE_FOOT + 4)
        ctx.scale(1, 0.14)
        ctx.arc(0, 0, TABLE_HW + 40, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.fill()
        for lx in (-TABLE_HW + 22, TABLE_HW - 22):
            ctx.rectangle(lx - 9, TABLE_TOP + 20, 18, TABLE_FOOT - TABLE_TOP - 20)
        ctx.rectangle(-TABLE_HW + 22, TABLE_TOP + 70, 2 * TABLE_HW - 44, 12)
        ctx.set_source_rgb(*hex_rgb("#6b3f1f"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        C.rounded_rect(ctx, -TABLE_HW, TABLE_TOP, 2 * TABLE_HW, 24, 6)
        g = cairo.LinearGradient(0, TABLE_TOP, 0, TABLE_TOP + 24)
        g.add_color_stop_rgb(0, *hex_rgb("#c27a3e"))
        g.add_color_stop_rgb(1, *hex_rgb("#8a4f24"))
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3.5)
        ctx.stroke()
        for sxs in (-TABLE_HW + 4, TABLE_HW - 34):
            C.rounded_rect(ctx, sxs, TABLE_TOP - 5, 30, 8, 4)
            ctx.set_source_rgb(*hex_rgb("#eef4ff"))
            ctx.fill()

    # ------------------------------------------------------------------ the tower
    def sway(self, t):
        s = 0.0
        for t0, amp, f, dec in self.impulses:
            if t >= t0:
                dt = t - t0
                if dt < 8:
                    s += amp * math.exp(-dec * dt) * math.sin(2 * math.pi * f * dt)
        u = t - FINAL_T0
        if F_UHOH <= u < F_FALL:
            q = (u - F_UHOH) / (F_FALL - F_UHOH)
            s += -LEAN_TOP * q * q + 2.0 * math.sin(u * 40) * q
        return s

    def tower(self, t):
        """(x, y, angle, inverted, colour) of each bottle standing on the tower right now."""
        bl = [b for b in self.bottles if b["t"] <= t]
        n = len(bl)
        if n == 0:
            return []
        top = self.sway(t)
        out, prev = [], 0.0
        for k, b in enumerate(bl):
            d = top * ((k + 1) / n) ** 1.5
            out.append(((prev + d) / 2, TABLE_TOP - (k + 0.5) * BH, math.atan2(d - prev, BH), k % 2 == 1, b["col"]))
            prev = d
        return out

    def top_point(self, t):
        tw = self.tower(t)
        if not tw:
            return 0.0, TABLE_TOP, 0.0
        x, y, a, inv, _ = tw[-1]
        return x + math.sin(a) * BH / 2, y - math.cos(a) * BH / 2, a

    def collapse_state(self, u):
        j = clamp((u - F_FALL) * 30, 0, len(self.collapse) - 1.001)
        j0 = int(j)
        w = j - j0
        a, b = self.collapse[j0], self.collapse[j0 + 1]
        return [(lerp(p[0], q[0], w), lerp(p[1], q[1], w), lerp(p[2], q[2], w)) for p, q in zip(a, b)]

    def draw_tower(self, ctx, t):
        seg, k, u = self.segment(t)
        cols = [b["col"] for b in self.bottles]
        if (seg == "final" and u >= F_FALL) or seg == "twist":
            uu = u if seg == "final" else F_DUR
            for kk, (x, y, a) in enumerate(self.collapse_state(uu)):
                draw_bottle(ctx, x, y, a, kk % 2 == 1, cols[kk])
            return
        if seg in ("hook", "outro"):
            return
        for x, y, a, inv, col in self.tower(t):
            draw_bottle(ctx, x, y, a, inv, col)
        if seg == "turn":
            p = self.plans[k]
            bb = self.bonk_bottle(p, u, t)
            if bb:
                draw_bottle(ctx, bb[0], bb[1], bb[2], p["inv"], self.players[p["i"]]["color"])

    def bonk_bottle(self, p, u, t):
        """Where the bottle that won't stay is: rocking on top, falling, then bouncing away."""
        if p["ev"] != "bonk" or u < p["U_PLACE"]:
            return None
        slot_cy = TABLE_TOP - (p["slot"] + 0.5) * BH
        tw = self.tower(t)
        base_x = 0.0
        if tw:
            x, y, a, inv, _ = tw[-1]
            base_x = x + math.sin(a) * BH / 2
        if u < p["U_TIP"]:
            r = 0.05 + 0.2 * prog(u, p["U_PLACE"], p["U_TIP"] - p["U_PLACE"])
            a = r * math.sin((u - p["U_PLACE"]) * 17)
            return (base_x + math.sin(a) * BH / 2, slot_cy + (1 - math.cos(a)) * BH / 2, a)
        sx, sy = base_x, slot_cy
        ex, ey = p["head"][0], p["head"][1] - BW / 2
        if u < p["U_BONK"]:
            q = (u - p["U_TIP"]) / (p["U_BONK"] - p["U_TIP"])
            x = lerp(sx, ex, q)
            y = sy + (ey - sy) * q * q - 60 * q * (1 - q)
            return (x, y, p["away"] * 2.6 * math.pi * q)
        q = u - p["U_BONK"]
        vx = p["away"] * 380
        x = ex + vx * q
        y = ey - 520 * q + 0.5 * G * q * q
        if y > BOTTLE_FLOOR - BW / 2:
            y = BOTTLE_FLOOR - BW / 2
        return (x, y, p["away"] * (2.6 * math.pi + 9 * q))

    # ------------------------------------------------------------------ characters
    def ready(self, i, t):
        return shifted(KP["ready"], tilt=3 * math.sin(t * 2.4 + i), la=5 * math.sin(t * 2.4 + 2 * i),
                       ra=5 * math.sin(t * 2.4 + 2 * i + 1))

    def sad(self, i, t):
        return shifted(KP["sad_sit"], tilt=3 * math.sin(t * 1.7 + i))

    def is_out(self, i, seg, k, u):
        ok = self.out_k.get(i)
        if ok is None:
            return False
        if seg == "turn":
            return k > ok
        return seg in ("final", "twist")

    def jump_state(self, p, u, t, spin_deg, face_air="😤"):
        """Crouch -> leap to the top with the bottle -> hang -> backflip home. None once landed."""
        rd = self.ready(p["i"], t)
        if u < p["U_JUMP"]:
            k = ease_out_cubic(prog(u, 0.0, p["U_JUMP"]))
            return dict(pose=mix(rd, p["crouch"], k), face="😤", px=p["hx"], carry=True, pop_in=pop(u, 0.0, 0.2))
        if u < p["U_PLACE"]:
            q = (u - p["U_JUMP"]) / (p["U_PLACE"] - p["U_JUMP"])
            pose = mix(p["crouch"], p["rp"], ease_out_cubic(clamp(q * 1.4)))
            if spin_deg:
                pose = shifted(pose, rot=-p["side"] * spin_deg * ease_in_out(clamp(q / 0.8)))
            return dict(pose=pose, face=face_air, px=lerp(p["hx"], p["tx"], ease_in_out(q)),
                        py=lerp(p["cy0"], p["ty"], ease_out_cubic(q)), carry=True,
                        sq=-0.3 * (1 - prog(u, p["U_JUMP"], 0.18)))
        if u < p["U_FALL"]:
            return dict(pose=p["rp"], face=face_air, px=p["tx"],
                        py=p["ty"] - 5 * math.sin(math.pi * prog(u, p["U_PLACE"], p["U_FALL"] - p["U_PLACE"])))
        if u < p["U_LAND"]:
            q = (u - p["U_FALL"]) / (p["U_LAND"] - p["U_FALL"])
            pose = mix(p["rp"], KP["tuck"], ease_out_cubic(clamp(q * 2.2)))
            pose = mix(pose, p["lp"], ease_in_out(clamp((q - 0.55) / 0.45)))
            pose = shifted(pose, rot=p["side"] * 360 * ease_in_out(clamp(q / 0.9)))
            return dict(pose=pose, face="😆" if q < 0.7 else "😎", px=lerp(p["tx"], p["hx"], ease_in_out(q)),
                        py=lerp(p["ty"], p["ly"], ease_in_cubic(q)))
        return None

    def turn_state(self, p, u, t):
        js = self.jump_state(p, u, t, 360 * p["spin"])
        if js is not None:
            return js
        ev = p["ev"]
        pose = shifted(p["lp"], tilt=2 * math.sin(u * 5))
        face = "😎"
        sq = 0.8 * (1 - prog(u, p["U_LAND"], 0.25))
        out = False
        if ev == "wobble" and u >= p["U_PLACE"] + 0.3:
            face = "😳" if u < p["U_LAND"] + 1.15 else "😅"
        if ev == "bonk" and u >= p["U_BONK"]:
            out = True
            face = "😵"
            pose = mix(pose, KP["dizzy"], ease_in_out(prog(u, p["U_BONK"] + 0.12, 0.4)))
            pose = shifted(pose, tilt=10 * math.sin(u * 7))
        if ev == "slip":
            us = p["U_SLIP"]
            if u < us:
                pose = shifted(pose, rot=(3 + 9 * prog(u, p["U_LAND"] + 0.15, 0.45)) * math.sin(u * 15)
                               * prog(u, p["U_LAND"] + 0.1, 0.2))
                if u >= p["U_LAND"] + 0.3:
                    face = "😬"
            else:
                out = True
                q = ease_in_cubic(prog(u, us, 0.32))
                lying = KP["lying"] if p["fall_dir"] > 0 else mirror(KP["lying"])
                pose = mix(pose, lying, q)
                face = "😵" if q > 0.6 else "😱"
        ue = p["D"] - 0.45
        if u >= ue:
            dest = self.sad(p["i"], t) if out else self.ready(p["i"], t)
            pose = mix(pose, dest, ease_in_out(prog(u, ue, 0.4)))
            if not out:
                face = "😐" if u >= ue + 0.25 else face
        return dict(pose=pose, face=face, px=p["hx"], sq=sq)

    def final_state(self, u, t):
        p = self.fplan
        rd = self.ready(p["i"], t)
        show = shifted(p["show"], tilt=3 * math.sin(t * 2.4))
        if u < F_GO:
            return dict(pose=mix(rd, show, ease_out_back(prog(u, F_INTRO, 0.35), 1.3)), face="😤", px=p["hx"],
                        carry=True, pop_in=pop(u, F_INTRO, 0.3))
        if u < F_JUMP:
            k = ease_out_cubic(prog(u, F_GO, 0.6))
            shiv = 1.6 * math.sin(u * 60) * prog(u, F_GO + 0.4, 0.5)
            return dict(pose=shifted(mix(show, p["crouch"], k), tilt=shiv), face="😤", px=p["hx"] + shiv,
                        carry=True, glow=prog(u, F_GO, 0.9))
        js = self.jump_state(p, u, t, 720, face_air="😤")
        if js is not None:
            if u < F_PLACE:
                js["trail"] = True
            return js
        pose = shifted(p["lp"], tilt=2 * math.sin(u * 5))
        face = "😎"
        sq = 0.9 * (1 - prog(u, F_LAND, 0.3))
        if u >= F_WIN:
            v = shifted(KP["victory"], la=10 * math.sin(u * 9), ra=10 * math.sin(u * 9 + 1))
            pose = mix(pose, v, ease_out_back(prog(u, F_WIN, 0.3), 1.3))
            face = "🤩"
        if u >= F_WAIT:
            pose = mix(pose, KP["stand"], ease_in_out(prog(u, F_WAIT, 0.4)))
            face = "😳"
        if u >= F_UHOH:
            pose = mix(pose, shifted(KP["shock"], tilt=4 * math.sin(u * 9)), ease_out_back(prog(u, F_UHOH, 0.3), 1.3))
            face = "😱"
        if u >= self.crash_u + 0.3:
            pose = mix(pose, self.sad(p["i"], t), ease_in_out(prog(u, self.crash_u + 0.3, 0.4)))
            face = "😭"
        return dict(pose=pose, face=face, px=p["hx"], sq=sq)

    def bystander_face(self, i, seg, k, u):
        if seg in ("hook", "outro"):   # the same faces at both ends, so the loop is seamless
            return "😤"
        if seg == "twist":
            return "😭" if i == self.winner else "😂"
        if seg == "final":
            if u < F_GO:
                return "😑"
            if u < F_LAND:
                return "😬"
            if u < F_WAIT:
                return "🤩"
            return "😳" if u < F_UHOH else "😱"
        p = self.plans[k]
        if self.is_out(i, seg, k, u):
            return "😭" if (k == self.out_k[i] + 1 and u < 2.0) else "😑"
        if p["ev"] == "wobble" and u >= p["U_PLACE"] + 0.3:
            return "😳" if u < p["U_LAND"] + 1.15 else "😅"
        if p["ev"] == "bonk" and u >= p["U_BONK"] + 0.1:
            return "😂"
        if p["ev"] == "slip" and u >= p["U_SLIP"] + 0.3:
            return "😂"
        if p["U_LAND"] <= u < p["U_LAND"] + 0.8:
            return "😮"
        return "😐"

    def cast(self, t):
        """[(player, state)] in draw order: bystanders first, the one jumping last."""
        seg, k, u = self.segment(t)
        active = None
        if seg == "turn":
            active = self.plans[k]["i"]
        elif seg == "final":
            active = self.winner
        out = []
        for i in range(3):
            if i == active:
                continue
            if self.is_out(i, seg, k, u):
                st = dict(pose=self.sad(i, t), px=HOME_X[i], out=True)
            elif seg == "twist" and i == self.winner:
                st = dict(pose=self.sad(i, t), px=HOME_X[i])
            else:
                st = dict(pose=self.ready(i, t), px=HOME_X[i])
            st["face"] = self.bystander_face(i, seg, k, u)
            out.append((i, st))
        if seg == "turn":
            p = self.plans[k]
            st = self.turn_state(p, u, t)
            if p["ev"] in ("bonk", "slip") and st.get("pose") is not None:
                if (p["ev"] == "bonk" and u >= p["U_BONK"] + 0.9) or (p["ev"] == "slip" and u >= p["U_SLIP"] + 1.0):
                    st["out"] = True
            out.append((active, st))
        elif seg == "final":
            out.append((active, self.final_state(u, t)))
        return out

    def draw_char(self, ctx, z, t, st, col):
        S = solve(st["pose"], HUMAN)
        px = st["px"]
        py = st.get("py")
        on_floor = py is None
        if on_floor:
            py = -PSCALE * lowest(S)
        feet = py + PSCALE * lowest(S)
        hgt = max(0.0, -feet)
        k = clamp(1 - hgt / 700, 0.25, 1)
        ctx.save()
        ctx.translate(px, 2)
        ctx.scale(1, 0.16)
        ctx.arc(0, 0, 62 * k, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0, 0, 0, 0.32 * k)
        ctx.fill()
        if st.get("glow", 0) > 0:
            g = st["glow"]
            rg = cairo.RadialGradient(px, py - 30, 10, px, py - 30, 200)
            rg.add_color_stop_rgba(0, 1, 0.85, 0.2, 0.55 * g)
            rg.add_color_stop_rgba(1, 1, 0.85, 0.2, 0)
            ctx.arc(px, py - 30, 200, 0, 2 * math.pi)
            ctx.set_source(rg)
            ctx.fill()
            rays(ctx, px, py - 30, 250 * g, t * 1.6, "#ffd60a", min(1.0, g * 1.4))
        if st.get("trail"):
            for j in range(3):
                xx = px + (j - 1) * 26
                ctx.move_to(xx, py + 60 + j * 10)
                ctx.line_to(xx, py + 190 + j * 30)
            ctx.set_source_rgba(1, 1, 1, 0.35)
            ctx.set_line_width(6)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()
        carry = st.get("carry")
        if carry:
            p = st.get("plan")
            hx, hy = S[p["hand"]]
            bx = px + PSCALE * hx
            by = py + PSCALE * hy - BH * HOLD_K
            draw_bottle(ctx, bx, by, 0.0, p["inv"], col, st.get("pop_in", 1.0))
        ctx.save()
        sq = st.get("sq", 0.0)
        if sq:
            ctx.translate(px, feet)
            ctx.scale(1 + 0.22 * sq, 1 - 0.24 * sq)
            ctx.translate(-px, -feet)
        ctx.translate(px, py)
        ctx.scale(PSCALE, PSCALE)
        self._gi(ctx, S, col, st["face"], PSCALE * z, t)
        ctx.restore()
        return S, px, py

    def _gi(self, ctx, S, col, face, eff, t):
        R = HUMAN
        lw = R["limb_w"]
        self._band_tails(ctx, S, t)
        for k, f in (("L", "fL"), ("R", "fR")):
            stroke2(ctx, [S["p" + k], S["k" + k], S[f]], lw + 2, PANTS)
        for f in ("fL", "fR"):
            dot(ctx, S[f], R["foot_r"], "#3b2416")
        self._torso(ctx, S, col)
        for k, hd in (("L", "hL"), ("R", "hR")):
            stroke2(ctx, [S["s" + k], S["e" + k], S[hd]], lw, col)
        for hd in ("hL", "hR"):
            dot(ctx, S[hd], R["hand_r"], "#f8fafc")
        q = max(0.3, round(eff * 20) / 20)
        px = int(round(2 * R["head_r"] * 1.08 * q))
        spr = self.S.emoji(face, px)
        C.draw_sprite(ctx, spr, S["head"][0], S["head"][1], 1 / q, rot=math.radians(S["T"] + S["tilt"]))
        self._band(ctx, S)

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
        g.add_color_stop_rgb(1, *shade(col, 0.78))
        ctx.set_source(g)
        ctx.fill()
        ctx.save()
        ctx.append_path(path)
        ctx.clip()
        ctx.move_to(-w * 0.36, -h / 2 - 2)
        ctx.line_to(w * 0.08, h * 0.2)
        ctx.move_to(w * 0.36, -h / 2 - 2)
        ctx.line_to(-w * 0.02, h * 0.04)
        ctx.set_source_rgba(1, 1, 1, 0.9)
        ctx.set_line_width(7)
        ctx.stroke()
        ctx.rectangle(-w, h * 0.22, 2 * w, h * 0.15)
        ctx.set_source_rgb(*hex_rgb("#151515"))
        ctx.fill()
        ctx.restore()
        ctx.rectangle(-7, h * 0.2, 14, h * 0.19)
        ctx.set_source_rgb(*hex_rgb("#151515"))
        ctx.fill()
        for sgn in (-1, 1):
            ctx.move_to(sgn * 3, h * 0.36)
            ctx.line_to(sgn * 11, h * 0.6)
        ctx.set_source_rgb(*hex_rgb("#151515"))
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.append_path(path)
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(5)
        ctx.stroke()
        ctx.restore()

    def _band(self, ctx, S):
        r = HUMAN["head_r"]
        ctx.save()
        ctx.translate(*S["head"])
        ctx.rotate(math.radians(S["T"] + S["tilt"]))
        ctx.save()
        ctx.arc(0, 0, r * 1.04, 0, 2 * math.pi)
        ctx.clip()
        ctx.rectangle(-r * 1.3, -r * 0.7, r * 2.6, r * 0.3)
        ctx.set_source_rgb(*hex_rgb("#f8fafc"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.restore()
        ctx.restore()

    def _band_tails(self, ctx, S, t):
        r = HUMAN["head_r"]
        ctx.save()
        ctx.translate(*S["head"])
        ctx.rotate(math.radians(S["T"] + S["tilt"]))
        for j, (ln, ph) in enumerate(((1.0, 0.0), (0.8, 1.7))):
            x0, y0 = r * 0.92, -r * 0.55
            pts = []
            for s in range(6):
                q = s / 5
                pts.append((x0 + r * ln * 1.05 * q,
                            y0 + r * (0.2 + 0.4 * j) * q + r * 0.14 * math.sin(t * 14 + ph + q * 4) * q))
            stroke2(ctx, pts, r * 0.2, "#f8fafc", 4)
        ctx.restore()

    def draw_cast(self, ctx, t, z):
        seg, k, u = self.segment(t)
        tags = []
        for i, st in self.cast(t):
            col = self.players[i]["color"]
            if st.get("carry"):
                st["plan"] = self.fplan if seg == "final" else self.plans[k]
            S, px, py = self.draw_char(ctx, z, t, st, col)
            if st.get("out"):
                hx, hy = S["head"]
                tags.append((px, py + PSCALE * (hy - HUMAN["head_r"] * 1.6)))
            # dizzy stars after a bonk
            if seg == "turn":
                p = self.plans[k]
                if i == p["i"] and p["ev"] == "bonk" and u >= p["U_BONK"]:
                    hx, hy = S["head"]
                    cxs, cys = px + PSCALE * hx, py + PSCALE * (hy - HUMAN["head_r"] * 1.1)
                    for j in range(3):
                        a = u * 7 + j * 2.094
                        sparkle(ctx, cxs + 40 * math.cos(a), cys + 12 * math.sin(a), 11, 0.95, (1, 0.85, 0.2))
        return tags

    def draw_impacts(self, ctx, t):
        seg, k, u = self.segment(t)
        if seg == "turn":
            p = self.plans[k]
            t0, x = p["U_LAND"], p["hx"]
        elif seg == "final":
            t0, x = F_LAND, self.fplan["hx"]
        else:
            return
        dt = u - t0
        if dt < 0 or dt > 0.4:
            return
        a = 1 - dt / 0.4
        for j in range(10):
            ang = math.pi + j * math.pi / 9
            r0, r1 = 40 + 160 * dt, 70 + 260 * dt
            ctx.move_to(x + r0 * math.cos(ang), r0 * 0.35 * math.sin(ang))
            ctx.line_to(x + r1 * math.cos(ang), r1 * 0.35 * math.sin(ang))
        ctx.set_source_rgba(1, 1, 1, 0.7 * a)
        ctx.set_line_width(5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

    # ------------------------------------------------------------------ the pigeon
    def pigeon_state(self, t):
        seg, k, u = self.segment(t)
        tx0, ty0 = 0.0, self.top_y
        if seg == "final":
            if u < F_PG0:
                return None
            if u < F_PGLAND:
                q = (u - F_PG0) / (F_PGLAND - F_PG0)
                pts = [(tx0 + 560, ty0 - 430), (tx0 + 330, ty0 - 560), (tx0 + 150, ty0 - 170), (tx0, ty0)]
                x, y = bezier(pts, 1 - (1 - q) ** 1.6)
                return dict(x=x, y=y, face=-1, flap=55 * math.sin(u * 32) if q < 0.88 else -35, legs=q > 0.8)
            if u < F_FALL + 0.05:
                x, y, a = self.top_point(t)
                bob = 6 * max(0.0, math.sin((u - F_PGLAND) * 9)) if u < F_UHOH else 0.0
                return dict(x=x, y=y, face=-1, bob=bob, rot=a, sq=0.8 * (1 - prog(u, F_PGLAND, 0.25)),
                            look=-1 if u >= F_UHOH else 0)
            hx, hy = tx0 + 130, ty0 + 70
            if u < F_PGT0:
                q = ease_out_cubic(prog(u, F_FALL + 0.05, 0.6))
                x = lerp(tx0 - LEAN_TOP, hx, q)
                y = lerp(ty0, hy, q) + 6 * math.sin(u * 7)
                return dict(x=x, y=y, face=-1, flap=55 * math.sin(u * 34), legs=False)
            if u < F_PGTABLE:
                q = (u - F_PGT0) / (F_PGTABLE - F_PGT0)
                pts = [(hx, hy), (hx + 150, hy + 260), (PG_TABLE_X + 120, TABLE_TOP - 170), (PG_TABLE_X, TABLE_TOP)]
                x, y = bezier(pts, ease_in_out(q))
                return dict(x=x, y=y, face=-1, flap=45 * math.sin(u * 30) if q < 0.85 else -35, legs=q > 0.75)
            return dict(x=PG_TABLE_X, y=TABLE_TOP, face=-1, sq=0.8 * (1 - prog(u, F_PGTABLE, 0.25)),
                        bob=5 * max(0.0, math.sin((u - F_PGTABLE) * 8)))
        if seg == "twist":
            chop = 0.0
            for c in TW_CHOPS:
                chop = max(chop, prog(u, c - 0.12, 0.12) * (1 - prog(u, c + 0.45, 0.2)))
            return dict(x=PG_TABLE_X, y=TABLE_TOP, face=-1, band=pop(u, TW_BAND, 0.35),
                        bob=4 * max(0.0, math.sin(u * 8)) * (chop < 0.1), chop=chop)
        return None

    def draw_pigeon(self, ctx, t):
        st = self.pigeon_state(t)
        if st is None:
            return
        ctx.save()
        ctx.translate(st["x"], st["y"])
        if st.get("rot"):
            ctx.rotate(st["rot"])
        sq = st.get("sq", 0.0)
        if sq:
            ctx.scale(1 + 0.2 * sq, 1 - 0.25 * sq)
        ctx.scale(st["face"] * PG_S, PG_S)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        flying = st.get("flap") is not None
        bob = st.get("bob", 0.0)
        look = st.get("look", 0)
        ol = OUTLINE
        if not flying or st.get("legs"):
            for lx, fx in ((-5, -8), (6, 8)):
                ctx.move_to(lx, -14)
                ctx.line_to(fx, 0)
                ctx.move_to(fx - 6, 0)
                ctx.line_to(fx + 7, 0)
            ctx.set_source_rgb(*hex_rgb("#e26d6d"))
            ctx.set_line_width(3.5)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()
        # tail
        ctx.move_to(-22, -30)
        ctx.line_to(-50, -40)
        ctx.line_to(-52, -27)
        ctx.line_to(-22, -20)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#59607a"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*ol)
        ctx.set_line_width(2.5)
        ctx.stroke()
        if flying:   # the far wing
            self._wing(ctx, st["flap"] * 0.8 - 10, far=True)
        # body
        ctx.save()
        ctx.translate(0, -30)
        ctx.scale(1, 18 / 27)
        ctx.arc(0, 0, 27, 0, 2 * math.pi)
        ctx.restore()
        g = cairo.LinearGradient(0, -48, 0, -12)
        g.add_color_stop_rgb(0, *hex_rgb("#aab3c6"))
        g.add_color_stop_rgb(1, *hex_rgb("#7d879e"))
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgb(*ol)
        ctx.set_line_width(2.5)
        ctx.stroke()
        # neck: the shiny green-purple patch
        hx = 20 + bob
        ctx.save()
        ctx.translate(14 + bob * 0.5, -42)
        ctx.scale(1, 0.9)
        ctx.arc(0, 0, 11, 0, 2 * math.pi)
        ctx.restore()
        ng = cairo.LinearGradient(6, -50, 22, -34)
        ng.add_color_stop_rgb(0, *hex_rgb("#34c38f"))
        ng.add_color_stop_rgb(1, *hex_rgb("#8b5cf6"))
        ctx.set_source(ng)
        ctx.fill()
        # head
        hy = -54 + (4 if look else 0)
        ctx.arc(hx, hy, 11, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#98a2b8"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*ol)
        ctx.set_line_width(2.5)
        ctx.stroke()
        ctx.arc(hx + 4, hy - 2 + (2 if look else 0), 3.6, 0, 2 * math.pi)
        ctx.set_source_rgb(*hex_rgb("#f59e0b"))
        ctx.fill()
        ctx.arc(hx + 4.6, hy - 1.6 + (2 if look else 0), 1.8, 0, 2 * math.pi)
        ctx.set_source_rgb(0, 0, 0)
        ctx.fill()
        ctx.move_to(hx + 9, hy - 1)
        ctx.line_to(hx + 19, hy + 2 + (3 if look else 0))
        ctx.line_to(hx + 9, hy + 4)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#3f3f46"))
        ctx.fill()
        ctx.save()
        ctx.translate(hx + 10, hy - 1)
        ctx.scale(1, 0.6)
        ctx.arc(0, 0, 3.2, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(*hex_rgb("#eee6d8"))
        ctx.fill()
        band = st.get("band", 0.0)
        if band > 0:
            ctx.save()
            ctx.translate(hx, hy)
            ctx.scale(band, band)
            for j, ph in enumerate((0.0, 1.6)):
                ctx.move_to(-9, -6)
                ctx.curve_to(-20, -4 + j * 6, -26, 2 + j * 8 + 3 * math.sin(t * 12 + ph),
                             -34, 6 + j * 10 + 4 * math.sin(t * 12 + ph))
            ctx.set_source_rgb(*hex_rgb("#ef4444"))
            ctx.set_line_width(4)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.stroke()
            ctx.save()
            ctx.arc(0, 0, 11.5, 0, 2 * math.pi)
            ctx.clip()
            ctx.rectangle(-14, -10, 28, 6)
            ctx.set_source_rgb(*hex_rgb("#ef4444"))
            ctx.fill()
            ctx.restore()
            ctx.restore()
        # near wing: folded, flapping, or raised for a karate chop
        if flying:
            self._wing(ctx, st["flap"])
        elif st.get("chop", 0) > 0:
            self._wing(ctx, lerp(0, -100, st["chop"]), chop=True)
        else:
            self._wing(ctx, None)
        ctx.restore()

    def _wing(self, ctx, ang, far=False, chop=False):
        ctx.save()
        if ang is None:
            ctx.translate(-4, -32)
            ctx.rotate(math.radians(-10))
            ctx.save()
            ctx.scale(1, 0.52)
            ctx.arc(0, 0, 21, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgb(*hex_rgb("#8b95ab"))
            ctx.fill_preserve()
            ctx.set_source_rgb(*OUTLINE)
            ctx.set_line_width(2.2)
            ctx.stroke()
            for bx in (-8, -14):
                ctx.move_to(bx, -6)
                ctx.line_to(bx + 4, 6)
            ctx.set_source_rgba(0.1, 0.1, 0.15, 0.75)
            ctx.set_line_width(3)
            ctx.stroke()
            ctx.restore()
            return
        ctx.translate(4, -38)
        ctx.rotate(math.radians(ang))
        ctx.move_to(0, 0)
        ctx.curve_to(-10, -14, -34, -26, -50, -22)
        ctx.line_to(-44, -14)
        ctx.line_to(-48, -8)
        ctx.line_to(-38, -4)
        ctx.curve_to(-24, 4, -8, 6, 0, 0)
        ctx.close_path()
        ctx.set_source_rgb(*hex_rgb("#6f7892" if far else "#8b95ab"))
        ctx.fill_preserve()
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(2.2)
        ctx.stroke()
        if chop:
            ctx.move_to(-52, -28)
            ctx.line_to(-62, -36)
            ctx.move_to(-54, -16)
            ctx.line_to(-66, -18)
            ctx.set_source_rgba(1, 1, 1, 0.8)
            ctx.set_line_width(3)
            ctx.stroke()
        ctx.restore()

    # ------------------------------------------------------------------ screen-space effects
    def draw_snow(self, ctx, t):
        for x0, y0, v, r, amp, ph in self.snow:
            y = (y0 + v * t) % (H + 20) - 10
            x = x0 + amp * math.sin(t * 0.9 + ph)
            ctx.new_sub_path()
            ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.8)
        ctx.fill()

    def draw_confetti(self, ctx, t):
        dt = t - (FINAL_T0 + F_WIN)
        if dt < 0 or dt > 3.0:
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

    def flash(self, ctx, a):
        if a > 0.003:
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source_rgba(1, 1, 1, a)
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

    def out_tags(self, ctx, tags, z, cam):
        _, cx, cy = cam
        spr = self.S.text("OUT", 30, fill="#ffffff", stroke=0)
        k = clamp(z * 1.15, 0.62, 1.0)
        for x, y in tags:
            sx = 360 + (x - cx) * z
            sy = 640 + (y - cy) * z - 22 * k
            sx = clamp(sx, 50, 610)
            ctx.save()
            ctx.translate(sx, sy)
            ctx.scale(k, k)
            C.pill(ctx, 0, 0, spr.get_width() + 30, 40, "#52525b", "#27272a", 0.92, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 1)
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

    def ui_turn(self, ctx, t, k, u):
        p = self.plans[k]
        T = p["T0"]
        col = self.players[p["i"]]["color"]
        self.round_pill(ctx, t, f"BOTTLE {p['slot'] + 1}", "#" + "".join(f"{int(c * 255):02x}" for c in shade(col, 0.75)),
                        self.lighter(col), T + 0.02, 1 - prog(u, p["D"] - 0.2, 0.2))
        items = [(T, "", "#ffffff")]
        ev = p["ev"]
        if ev == "wobble":
            items += [(T + p["U_PLACE"] + 0.3, p["label"], "#ffffff", 6),
                      (T + p["U_LAND"] + 1.15, p["result"], "#4ade80")]
        else:
            items.append((T + p["U_LAND"], p["shout"], "#ffd60a", 3))
        if ev == "bonk":
            items += [(T + p["U_BONK"], p["label"], "#ff6b6b", 9),
                      (T + p["U_BONK"] + 0.85, p["result"], self.lighter(col), 5)]
        if ev == "slip":
            items += [(T + p["U_SLIP"] + 0.2, p["label"], "#ff6b6b", 9),
                      (T + p["U_SLIP"] + 1.0, p["result"], self.lighter(col), 5)]
        self.head(ctx, t, items, 1 - prog(u, p["D"] - 0.15, 0.15))
        if u >= p["U_LAND"]:
            self.flash(ctx, 0.25 * (1 - prog(u, p["U_LAND"], 0.15)))

    def ui_final(self, ctx, t, u):
        f = self.spec["final"]
        F = FINAL_T0
        ui = 1 - prog(u, F_WAIT - 0.25, 0.25)
        self.round_pill(ctx, t, f.get("pill", "FINAL BOTTLE"), PILL_FINAL[0], PILL_FINAL[1], F + 0.05, ui)
        items = [(F + F_INTRO, f.get("intro", "THE LAST BOTTLE..."), "#ffffff"),
                 (F + F_GO, f.get("go", "ALL THE WAY UP?!"), "#ffd60a", 4),
                 (F + F_PLACE, "", "#ffffff"),
                 (F + F_WIN, f["win"], "#4ade80"),
                 (F + F_WAIT, f["wait"], "#ffffff"),
                 (F + F_UHOH, f["uhoh"], "#ffd60a", 7),
                 (F + self.crash_u - 0.05, f["crash"], "#ff4757", 12)]
        self.head(ctx, t, items, 1 - prog(u, F_DUR - 0.3, 0.3))
        self.flash(ctx, 0.4 * (1 - prog(u, F_LAND, 0.2)) * (u >= F_LAND)
                   + 0.35 * (1 - prog(u, self.crash_u, 0.25)) * (u >= self.crash_u))
        if u >= F_WAIT:   # darken the edges while everyone stares at the pigeon
            dk = 0.5 * prog(u, F_WAIT, 1.0) * (1 - prog(u, F_FALL, 0.5))
            if dk > 0.003:
                rg = cairo.RadialGradient(360, 620, 180, 360, 620, 760)
                rg.add_color_stop_rgba(0, 0, 0, 0, 0)
                rg.add_color_stop_rgba(1, 0.02, 0, 0.06, dk)
                ctx.rectangle(0, 0, W, H)
                ctx.set_source(rg)
                ctx.fill()

    def ui_twist(self, ctx, t, u):
        tw = self.spec["twist"]
        rg = cairo.RadialGradient(360, 700, 220, 360, 700, 820)
        rg.add_color_stop_rgba(0, 0, 0, 0, 0)
        rg.add_color_stop_rgba(1, 0.03, 0, 0.08, 0.6)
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
        self.flash(ctx, 0.6 * (1 - prog(u, 0.0, 0.25)))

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
        self.draw_backdrop(ctx, t, z, view)
        self.draw_table(ctx)
        self.draw_tower(ctx, t)
        tags = self.draw_cast(ctx, t, z)
        self.draw_impacts(ctx, t)
        self.draw_pigeon(ctx, t)
        ctx.restore()
        self.draw_snow(ctx, t)
        if seg in ("turn", "final"):
            self.out_tags(ctx, tags, z, cam)
        self.draw_confetti(ctx, t)
        ctx.restore()
        if seg == "hook":
            self.ui_hook(ctx, t)
        elif seg == "turn":
            self.ui_turn(ctx, t, k, u)
        elif seg == "final":
            self.ui_final(ctx, t, u)
        elif seg == "twist":
            self.ui_twist(ctx, t, u)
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
        cut = F + F_WAIT

        def inten(tt):
            if tt < HOOK_END:
                return 0.75
            if F + F_GO <= tt < F + F_LAND:
                return 0.5
            return 0.85 if tt >= OUTRO_T0 else 1.0

        A.music_bed(m, 0.0, cut, bpm=124, intensity_fn=inten, key_root=57)
        A.music_bed(m, OUTRO_T0, DURATION, bpm=124, intensity_fn=inten, key_root=57)
        m.add(0.0, A.whoosh(0.5), 0.5)
        m.add(0.12, A.boom(1.2, 62), 0.9)
        m.add(0.12, hit(), 0.6)
        m.add(0.42, A.boom(0.9, 75), 0.6)
        m.add(0.42, tock(0.9), 0.5)
        m.add(1.25, A.pop_sfx(1.2), 0.5)
        m.add(2.75, A.whoosh(0.4), 0.45)
        for p in self.plans:
            T = p["T0"]
            pan = HOME_X[p["i"]] / 300
            m.add(T + 0.02, A.pop_sfx(1.0 + 0.04 * p["slot"]), 0.4)
            m.add(T + p["U_JUMP"] - 0.05, A.whoosh(p["U_PLACE"] - p["U_JUMP"] + 0.1), 0.45, pan=pan)
            m.add(T + p["U_PLACE"], tock(1.0 + 0.03 * p["slot"]), 0.85)
            m.add(T + p["U_PLACE"], glock(84 + p["slot"] % 5, 0.4), 0.16)
            m.add(T + p["U_FALL"], A.whoosh(p["U_LAND"] - p["U_FALL"], up=False), 0.4, pan=pan)
            m.add(T + p["U_LAND"], hit(), 0.75, pan=pan)
            m.add(T + p["U_LAND"], A.clap(), 0.35, pan=pan)
            ev = p["ev"]
            if ev == "wobble":
                m.add(T + p["U_PLACE"] + 0.25, A.creak(0.9), 0.55)
                m.add(T + p["U_PLACE"] + 1.05, A.creak(0.7), 0.45)
                m.add(T + p["U_LAND"] + 1.15, A.bell([72, 76, 79, 84], 1.2), 0.6)
            if ev == "bonk":
                for j in range(3):
                    m.add(T + p["U_PLACE"] + 0.12 + j * 0.18, tock(1.3, 0.08), 0.3)
                m.add(T + p["U_TIP"], A.whoosh(0.6, up=False), 0.35)
                m.add(T + p["U_BONK"], tock(0.7), 1.0)
                m.add(T + p["U_BONK"], boing(0.6), 0.7)
                m.add(T + p["U_BONK"] + 0.5, tock(0.85), 0.4)
                m.add(T + p["U_BONK"] + 0.85, A.sad_trombone(2.0), 0.5)
            if ev == "slip":
                m.add(T + p["U_SLIP"], scratch(0.4), 0.55)
                m.add(T + p["U_SLIP"] + 0.32, A.boom(0.7, 60), 0.85)
                m.add(T + p["U_SLIP"] + 0.32, hit(), 0.6)
                m.add(T + p["U_SLIP"] + 1.0, A.sad_trombone(2.0), 0.5)
        # the final leap
        m.add(F + 0.05, A.pop_sfx(1.0), 0.45)
        m.add(F + 0.05, A.boom(1.6, 48), 0.8)
        m.add(F + F_GO, A.drumroll(F_JUMP - F_GO), 0.55)
        m.add(F + F_GO, A.riser(F_JUMP - F_GO + 0.2), 0.35)
        m.add(F + F_JUMP - 0.05, A.whoosh(F_PLACE - F_JUMP + 0.1), 0.55)
        m.add(F + F_JUMP + 0.3, A.whoosh(0.5), 0.35)
        m.add(F + F_PLACE, tock(0.95), 0.95)
        m.add(F + F_PLACE, A.bell([79, 83, 86], 0.8), 0.35)
        m.add(F + F_DROP, A.whoosh(F_LAND - F_DROP, up=False), 0.45)
        m.add(F + F_LAND, hit(), 0.9)
        m.add(F + F_LAND, A.boom(0.9, 55), 0.7)
        m.add(F + F_WIN, A.bell([72, 76, 79, 84, 88], 1.8), 0.9)
        m.add(F + F_WIN, A.crash(1.4), 0.3)
        rr = random.Random(9)
        for j in range(10):
            m.add(F + F_WIN + 0.05 + j * 0.07, A.pop_sfx(rr.uniform(0.8, 1.8)), 0.12, pan=rr.uniform(-0.8, 0.8))
        # wait... a pigeon
        m.add(F + F_WAIT, A.boom(1.0, 45), 0.6)
        m.add(F + F_WAIT, A.drone(F_FALL + 0.3 - F_WAIT, 33), 0.6)
        music_box(m, F + F_WAIT + 0.1, [76, 72, 69, 71, 68, 69], step=0.5, gain=0.22)
        tt = F + F_PG0
        while tt < F + F_PGLAND - 0.25:
            m.add(tt, flap(), 0.35, pan=0.4)
            tt += 0.13
        m.add(F + F_PGLAND, tock(1.4, 0.08), 0.35)
        m.add(F + F_PGLAND + 0.3, coo(0.45, 380), 0.55)
        m.add(F + F_PGLAND + 0.8, coo(0.6, 340), 0.55)
        m.add(F + F_UHOH, A.creak(0.8), 0.6)
        m.add(F + F_UHOH + 0.25, A.creak(0.6), 0.5)
        m.add(F + F_FALL, A.whoosh(1.0, up=False), 0.6)
        m.add(F + F_FALL, A.fall_whistle(1.0), 0.35)
        tt = F + F_FALL + 0.05
        while tt < F + F_FALL + 0.8:
            m.add(tt, flap(), 0.3, pan=-0.2)
            tt += 0.11
        m.add(F + self.crash_u, A.crash(2.2), 0.95)
        m.add(F + self.crash_u, A.boom(1.4, 50), 0.8)
        rr = random.Random(5)
        for ti, v in self.impacts[:40]:
            m.add(F + F_FALL + ti, tock(rr.uniform(0.7, 1.35), 0.12), min(0.75, 0.15 + v / 2500),
                  pan=rr.uniform(-0.7, 0.3))
        tt = F + F_PGT0
        while tt < F + F_PGTABLE - 0.2:
            m.add(tt, flap(), 0.28, pan=0.2)
            tt += 0.14
        m.add(F + F_PGTABLE + 0.35, coo(0.5, 360), 0.5)
        # plot twist
        T = TWIST_T0
        m.add(T, A.boom(1.6, 46), 1.0)
        m.add(T, A.crash(1.4), 0.4)
        m.add(T, A.whoosh(0.8), 0.5)
        m.add(T + TW_PLOT, A.pop_sfx(1.3), 0.4)
        m.add(T + TW_REVEAL, A.boom(1.2, 60), 0.8)
        m.add(T + TW_REVEAL, A.clap(), 0.6)
        m.add(T + TW_BAND, A.pop_sfx(1.5), 0.4)
        m.add(T + TW_SUB, A.pop_sfx(1.1), 0.4)
        m.add(T + 0.3, A.drone(OUTRO_T0 - T - 0.2, 33), 0.4)
        music_box(m, T + 1.6, [69, 72, 76, 81, 80, 76, 72, 71], step=0.36, gain=0.26)
        for c in TW_CHOPS:
            m.add(T + c - 0.12, A.whoosh(0.25), 0.45)
            m.add(T + c, hit(), 0.6)
            m.add(T + c + 0.15, coo(0.35, 420), 0.4)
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
