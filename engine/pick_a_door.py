"""'Pick a Door' template (60 s, 720x1280).

Hook -> two normal rounds (one safe door each) -> final round where every door is a trap
-> plot twist (the floor was the trap door) -> comment CTA that loops back to the start.
All content (texts, emoji, which door is safe) comes from the episode spec.
"""
import math
import random

import cairocffi as cairo

import audio as A
import core as C
from core import (H, W, clamp, ease_in_cubic, ease_out_back, ease_out_cubic, hex_rgb, lerp,
                  pop, prog)

DURATION = 60.0
DOOR_W, DOOR_H = 172, 300
DOOR_TOP, FLOOR_Y = 470, 770
DOOR_BOT = DOOR_TOP + DOOR_H
DOOR_CX = [160, 360, 560]
DOOR_COLORS = ["#ff4d6d", "#3a86ff", "#ffbe0b"]
PILL_Y, HEAD_Y, TIMER_Y, LABEL_Y = 172, 278, 384, 838
SAFE_C, TRAP_C = "#22c55e", "#ef4444"
SAFE_TXT, TRAP_TXT = "#86efac", "#fca5a5"

HOOK_END = 3.0
ROUND_T0 = [3.0, 16.0, 29.0]
TWIST_T0, OUTRO_T0 = 45.0, 53.0
# normal round (13 s): intro, countdown 1-4, time's up 4, reveals at 4.6/6.6/8.6, result 10.6
N_CD, N_TU, N_REV, N_RES, N_END = 1.0, 4.0, [4.6, 6.6, 8.6], 10.6, 13.0
# final round (16 s)
F_CD, F_TU, F_REV, F_ROLL, F_ALL, F_WAIT = 1.4, 4.4, [5.0, 7.0, 10.0], 9.0, 12.0, 14.4
PILL_COLORS = [("#ff4d8d", "#ff8c42"), ("#7b5cff", "#ff4d8d"), ("#ff2d2d", "#ff9f1c")]
CONFETTI = ["#ffd60a", "#ff4d6d", "#3a86ff", "#22c55e", "#ffffff", "#c084fc"]


def parse_marked(text, base="#ffffff", hi="#ffd60a"):
    """'ONLY *1* DOOR' -> segments with the starred part highlighted."""
    segs, on = [], False
    for part in text.split("*"):
        if part:
            segs.append((part, hi if on else base))
        on = not on
    return tuple(segs)


class PickADoor:
    def __init__(self, spec):
        self.spec = spec
        self.S = C.Sprites()
        self.rounds = spec["rounds"]
        assert len(self.rounds) == 3 and all(len(r["doors"]) == 3 for r in self.rounds)
        for r in self.rounds[:2]:
            assert sum(bool(d["safe"]) for d in r["doors"]) == 1, "normal rounds need 1 safe door"
        self.bg = self._stage_bg()
        self.void = self._void_bg()
        rnd = random.Random(spec.get("seed", 11))
        self.dust = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(14, 40), rnd.uniform(8, 26),
                      rnd.uniform(1.4, 3.4), rnd.uniform(0.07, 0.2), rnd.uniform(0, 6.28)) for _ in range(30)]
        self.confetti = []
        for ri in range(2):
            safe_i = [d["safe"] for d in self.rounds[ri]["doors"]].index(True)
            parts = []
            for _ in range(90):
                parts.append((DOOR_CX[safe_i] + rnd.uniform(-60, 60), DOOR_TOP + rnd.uniform(0, 60),
                              rnd.uniform(-380, 380), rnd.uniform(-1150, -450), rnd.uniform(-9, 9),
                              rnd.choice(CONFETTI), rnd.uniform(7, 12), rnd.uniform(0, 6.28)))
            self.confetti.append(parts)
        self.cracks = self._gen_cracks(rnd)
        self.lines = [(rnd.uniform(20, W - 20), rnd.uniform(0, H), rnd.uniform(90, 320), rnd.uniform(1.6, 4),
                       rnd.uniform(0.12, 0.4), rnd.uniform(0.7, 1.3)) for _ in range(46)]

    # ------------------------------------------------------------------ static layers
    def _stage_bg(self):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surf)
        g = cairo.LinearGradient(0, 0, 0, FLOOR_Y)
        g.add_color_stop_rgb(0, *hex_rgb("#12062e"))
        g.add_color_stop_rgb(0.55, *hex_rgb("#3b1478"))
        g.add_color_stop_rgb(1, *hex_rgb("#55209a"))
        c.rectangle(0, 0, W, FLOOR_Y)
        c.set_source(g)
        c.fill()
        for x in range(45, W, 90):
            c.rectangle(x, 0, 2, FLOOR_Y)
        c.set_source_rgba(1, 1, 1, 0.035)
        c.fill()
        c.move_to(290, 0)
        c.line_to(430, 0)
        c.line_to(720, FLOOR_Y)
        c.line_to(0, FLOOR_Y)
        c.close_path()
        lg = cairo.LinearGradient(0, 0, 0, FLOOR_Y)
        lg.add_color_stop_rgba(0, 1, 1, 1, 0.11)
        lg.add_color_stop_rgba(1, 1, 1, 1, 0.025)
        c.set_source(lg)
        c.fill()
        fg = cairo.LinearGradient(0, FLOOR_Y, 0, H)
        fg.add_color_stop_rgb(0, *hex_rgb("#5a45a8"))
        fg.add_color_stop_rgb(0.35, *hex_rgb("#33246f"))
        fg.add_color_stop_rgb(1, *hex_rgb("#150c33"))
        c.rectangle(0, FLOOR_Y, W, H - FLOOR_Y)
        c.set_source(fg)
        c.fill()
        c.save()
        c.rectangle(0, FLOOR_Y, W, H - FLOOR_Y)
        c.clip()
        for k in range(-14, 15):
            c.move_to(360, 430)
            c.line_to(360 + k * 115, H)
        c.set_source_rgba(1, 1, 1, 0.07)
        c.set_line_width(2)
        c.stroke()
        for j in range(1, 16):
            y = FLOOR_Y + (j ** 1.9) * 4.4
            c.move_to(0, y)
            c.line_to(W, y)
        c.set_source_rgba(1, 1, 1, 0.05)
        c.stroke()
        c.restore()
        rg = cairo.RadialGradient(360, 610, 20, 360, 610, 560)
        rg.add_color_stop_rgba(0, 1, 0.55, 0.9, 0.40)
        rg.add_color_stop_rgba(0.5, 0.75, 0.3, 1.0, 0.15)
        rg.add_color_stop_rgba(1, 0.4, 0.1, 0.8, 0)
        c.rectangle(0, 0, W, H)
        c.set_source(rg)
        c.fill()
        c.rectangle(0, FLOOR_Y - 2, W, 4)
        c.set_source_rgba(1, 0.85, 1, 0.3)
        c.fill()
        vg = cairo.RadialGradient(360, 640, 320, 360, 640, 900)
        vg.add_color_stop_rgba(0, 0, 0, 0, 0)
        vg.add_color_stop_rgba(1, 0, 0, 0, 0.6)
        c.rectangle(0, 0, W, H)
        c.set_source(vg)
        c.fill()
        return surf

    def _void_bg(self):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(surf)
        c.set_source_rgb(0, 0, 0)
        c.paint()
        rg = cairo.RadialGradient(360, 640, 30, 360, 640, 820)
        rg.add_color_stop_rgba(0, 0.35, 0.02, 0.12, 1)
        rg.add_color_stop_rgba(0.6, 0.12, 0.0, 0.05, 1)
        rg.add_color_stop_rgba(1, 0, 0, 0, 1)
        c.set_source(rg)
        c.paint()
        return surf

    def _gen_cracks(self, rnd):
        cracks = []
        ox, oy = 360, 985
        for k in range(9):
            ang = -math.pi / 2 + (k - 4) * 0.52 + rnd.uniform(-0.15, 0.15)
            if k % 2:
                ang += math.pi
            pts = [(ox + rnd.uniform(-8, 8), oy + rnd.uniform(-6, 6))]
            for _ in range(rnd.randint(8, 13)):
                ang += rnd.uniform(-0.5, 0.5)
                step = rnd.uniform(26, 44)
                x, y = pts[-1]
                pts.append((x + math.cos(ang) * step * 1.25, clamp(y + math.sin(ang) * step * 0.6, FLOOR_Y + 6, H)))
            cracks.append(pts)
        return cracks

    # ------------------------------------------------------------------ helpers
    def paint_bg(self, ctx, surf, alpha=1.0, dy=0.0):
        ctx.set_source_surface(surf, 0, dy)
        if alpha >= 0.999:
            ctx.paint()
        else:
            ctx.paint_with_alpha(alpha)

    def draw_dust(self, ctx, t, alpha=1.0):
        for x0, y0, sp, amp, r, a, ph in self.dust:
            y = (y0 - sp * t) % H
            x = x0 + amp * math.sin(t * 0.8 + ph)
            ctx.arc(x, y, r, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.9, 1, a * alpha)
            ctx.fill()

    def head(self, ctx, t, items, shake_keys=()):
        """items: list of (t_start, text, color, size). Shows the latest one with a pop."""
        cur = None
        for it in items:
            if t >= it[0]:
                cur = it
        if cur is None:
            return
        t0, text, color, size = cur[:4]
        p = prog(t, t0, 0.3)
        s = 0.55 + 0.45 * ease_out_back(p)
        dx, dy = C.shake_offset(t, 6 if text in shake_keys else 0, seed=3)
        spr = self.S.text(text, size, fill=color, stroke=8, max_w=640, shadow=5)
        C.draw_sprite(ctx, spr, 360 + dx, HEAD_Y + dy, s, clamp(p * 4))

    def round_pill(self, ctx, t, ri, t0):
        r = self.rounds[ri]
        p = pop(t, t0, 0.35)
        if p <= 0:
            return
        spr = self.S.text(r.get("pill", f"ROUND {ri + 1}"), 40, fill="#ffffff", stroke=0)
        w = spr.get_width() + 60
        ctx.save()
        ctx.translate(360, PILL_Y)
        ctx.scale(p, p)
        c1, c2 = PILL_COLORS[ri]
        C.pill(ctx, 0, 0, w, 66, c1, c2, outline="#ffffff")
        C.draw_sprite(ctx, spr, 0, 2)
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

    def pick_hint(self, ctx, t, t_cd):
        a = prog(t, t_cd, 0.25) * (1 - prog(t, t_cd + 2.9, 0.25))
        if a <= 0:
            return
        spr = self.S.text(self.spec.get("hint", "PAUSE & PICK: 1, 2 OR 3"), 37, font="inter",
                          fill="#f3e8ff", stroke=0, shadow=3)
        C.draw_sprite(ctx, spr, 360, 945, 0.9 + 0.1 * ease_out_back(prog(t, t_cd, 0.3)), a)

    def times_up(self, ctx, t, t0):
        if not (t0 <= t < t0 + 0.75):
            return
        p = pop(t, t0, 0.25)
        a = 1 - prog(t, t0 + 0.55, 0.2)
        dx, dy = C.shake_offset(t, 7, seed=9)
        spr = self.S.text("TIME'S UP!", 64, fill="#ff4757", stroke=7, shadow=4)
        C.draw_sprite(ctx, spr, 360 + dx, TIMER_Y + dy, p, a)

    # ------------------------------------------------------------------ doors
    def door_state(self, ri, i, t):
        """Open amount, stamp/label progress, dim and glow for door i of round ri at time t."""
        t0 = ROUND_T0[ri]
        final = ri == 2
        revs = F_REV if final else N_REV
        rt = t - (t0 + revs[i])
        st = {"open": 0.0, "wig": 0.0, "stamp": 0.0, "label": 0.0, "dim": 0.0, "glow": 0.0, "rt": rt}
        if final and i == 2:
            roll = t - (t0 + F_ROLL)
            if 0 <= roll < 1.0:
                st["wig"] = math.sin(roll * 55) * (0.02 + 0.06 * roll)
        if rt >= 0:
            if rt < 0.18:
                st["wig"] = math.sin(rt * 70) * 0.05
            st["open"] = ease_out_back(prog(rt, 0.18, 0.44), 1.2)
            st["stamp"] = prog(rt, 0.62, 0.22)
            st["label"] = prog(rt, 0.66, 0.3)
        if not final:
            res = t - (t0 + N_RES)
            if res >= 0:
                safe = self.rounds[ri]["doors"][i]["safe"]
                st["dim"] = 0.0 if safe else 0.62 * prog(res, 0, 0.3)
                st["glow"] = (0.75 + 0.25 * math.sin(res * 9)) * prog(res, 0, 0.25) if safe else 0
        return st

    def draw_door(self, ctx, ri, i, st, t, yoff=0.0, labels=True):
        d = self.rounds[ri]["doors"][i]
        safe = bool(d["safe"])
        cx = DOOR_CX[i]
        x0 = cx - DOOR_W / 2
        top = DOOR_TOP + yoff
        bot = top + DOOR_H
        # floor shadow
        ctx.save()
        ctx.translate(cx, FLOOR_Y + 6 + yoff * 0)
        ctx.scale(1, 0.18)
        ctx.arc(0, 0, DOOR_W * 0.68, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0, 0, 0, 0.32 * (1 - prog(yoff, 0, 200)))
        ctx.fill()
        if st["glow"] > 0:
            for k in range(4):
                e = 8 + k * 8
                C.rounded_rect(ctx, x0 - 12 - e, top - 14 - e, DOOR_W + 24 + 2 * e, DOOR_H + 14 + 2 * e, 18 + e)
                ctx.set_source_rgba(0.5, 1, 0.7, st["glow"] * (0.55 - k * 0.12))
                ctx.set_line_width(7)
                ctx.stroke()
        # frame (rounded top)
        fx, fy, fw, fh, r = x0 - 12, top - 14, DOOR_W + 24, DOOR_H + 14, 18
        ctx.move_to(fx, fy + fh)
        ctx.line_to(fx, fy + r)
        ctx.arc(fx + r, fy + r, r, math.pi, 1.5 * math.pi)
        ctx.line_to(fx + fw - r, fy)
        ctx.arc(fx + fw - r, fy + r, r, -0.5 * math.pi, 0)
        ctx.line_to(fx + fw, fy + fh)
        ctx.close_path()
        g = cairo.LinearGradient(fx, 0, fx + fw, 0)
        g.add_color_stop_rgb(0, *hex_rgb("#2a170c"))
        g.add_color_stop_rgb(0.5, *hex_rgb("#5b3a22"))
        g.add_color_stop_rgb(1, *hex_rgb("#2a170c"))
        ctx.set_source(g)
        ctx.fill()
        # interior
        ctx.rectangle(x0, top, DOOR_W, DOOR_H)
        ctx.set_source_rgb(*hex_rgb("#0d0718"))
        ctx.fill()
        op = st["open"]
        if op > 0.02:
            icy = top + DOOR_H * 0.42
            rg = cairo.RadialGradient(cx, icy, 8, cx, icy, DOOR_H * 0.8)
            stops = [("#e6fff0", "#2fd47a", "#0a4d2e")] if safe else [("#ffc2c2", "#e63946", "#3b0008")]
            a_in = clamp(op * 1.6)
            rg.add_color_stop_rgba(0, *hex_rgb(stops[0][0]), a_in)
            rg.add_color_stop_rgba(0.45, *hex_rgb(stops[0][1]), a_in)
            rg.add_color_stop_rgba(1, *hex_rgb(stops[0][2]), a_in)
            ctx.rectangle(x0, top, DOOR_W, DOOR_H)
            ctx.set_source(rg)
            ctx.fill()
            ep = pop(st["rt"], 0.3, 0.4, 2.2)
            bob = math.sin(t * 5 + i) * 5
            spr = self.S.emoji(d["emoji"], 118)
            C.draw_sprite(ctx, spr, cx, icy + bob, ep)
        # panel (swings on the left hinge)
        a = op * 1.38 + st["wig"]
        a = max(0.0, a)
        ca, sa = math.cos(a), math.sin(a)
        xf = x0 + DOOR_W * ca
        dd = DOOR_H * 0.11 * sa
        A_, B_, C_, D_ = (x0, top), (xf, top - dd), (xf, bot + dd), (x0, bot)

        def bil(u, v):
            return ((1 - u) * (1 - v) * A_[0] + u * (1 - v) * B_[0] + u * v * C_[0] + (1 - u) * v * D_[0],
                    (1 - u) * (1 - v) * A_[1] + u * (1 - v) * B_[1] + u * v * C_[1] + (1 - u) * v * D_[1])

        def quad(u0, v0, u1, v1):
            for k, (u, v) in enumerate(((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                (ctx.move_to if k == 0 else ctx.line_to)(*bil(u, v))
            ctx.close_path()

        if ca > 0.03:
            shade = 1 - 0.5 * sa
            base = hex_rgb(DOOR_COLORS[i])
            col_top = tuple(min(1, c * shade * 1.12) for c in base)
            col_bot = tuple(c * shade * 0.78 for c in base)
            quad(0, 0, 1, 1)
            pg = cairo.LinearGradient(0, top, 0, bot)
            pg.add_color_stop_rgb(0, *col_top)
            pg.add_color_stop_rgb(1, *col_bot)
            ctx.set_source(pg)
            ctx.fill()
            for (u0, v0, u1, v1) in ((0.14, 0.07, 0.86, 0.43), (0.14, 0.52, 0.86, 0.93)):
                quad(u0, v0, u1, v1)
                ctx.set_source_rgba(0, 0, 0, 0.12)
                ctx.fill_preserve()
                ctx.set_source_rgba(0, 0, 0, 0.28)
                ctx.set_line_width(4 * (0.4 + 0.6 * ca))
                ctx.stroke()
            kx, ky = bil(0.86, 0.6)
            ctx.save()
            ctx.translate(kx, ky)
            ctx.scale(max(0.15, ca), 1)
            ctx.arc(0, 0, 10, 0, 2 * math.pi)
            ctx.set_source_rgb(*hex_rgb("#ffd166"))
            ctx.fill()
            ctx.arc(-3, -3, 4, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 1, 1, 0.8)
            ctx.fill()
            ctx.restore()
            ba = clamp((ca - 0.35) / 0.3)
            if ba > 0:
                bx, by = bil(0.5, 0.25)
                ctx.save()
                ctx.translate(bx, by)
                ctx.scale(ca, 1)
                ctx.arc(0, 0, 34, 0, 2 * math.pi)
                ctx.set_source_rgba(1, 1, 1, ba)
                ctx.fill()
                C.draw_sprite(ctx, self.S.text(str(i + 1), 50, fill="#1b1033"), 0, 2, 1.0, ba)
                ctx.restore()
            # outline
            quad(0, 0, 1, 1)
            ctx.set_source_rgba(0, 0, 0, 0.35)
            ctx.set_line_width(3)
            ctx.stroke()
        if st["dim"] > 0:
            ctx.rectangle(fx - 4, fy - 4, fw + 8, fh + 8)
            ctx.set_source_rgba(0.02, 0, 0.06, st["dim"])
            ctx.fill()
        if st["stamp"] > 0:
            sp = st["stamp"]
            sc = lerp(2.3, 1.0, ease_out_cubic(sp))
            al = clamp(sp * 3) * (1 - 0.5 * (st["dim"] > 0.3))
            (C.check_mark if safe else C.x_mark)(ctx, cx, bot - 40, 30 * sc, SAFE_C if safe else TRAP_C, al)
        if labels and st["label"] > 0:
            lp_ = ease_out_back(st["label"])
            spr = self.S.text(d["label"], 34, fill=SAFE_TXT if safe else TRAP_TXT, stroke=5, max_w=192)
            C.draw_sprite(ctx, spr, cx, LABEL_Y + yoff, lp_, clamp(st["label"] * 3) * (1 - 0.6 * st["dim"]))

    def draw_doors(self, ctx, ri, t, yoffs=(0, 0, 0), labels=True, clip=False):
        if clip:
            ctx.save()
            ctx.rectangle(0, 0, W, FLOOR_Y + 1)
            ctx.clip()
        for i in range(3):
            st = self.door_state(ri, i, t)
            self.draw_door(ctx, ri, i, st, t, yoffs[i], labels)
        if clip:
            ctx.restore()

    def draw_confetti(self, ctx, ri, t):
        t_res = ROUND_T0[ri] + N_RES
        dt = t - t_res
        if dt < 0 or dt > 2.6:
            return
        for x0, y0, vx, vy, vr, col, sz, ph in self.confetti[ri]:
            x = x0 + vx * dt
            y = y0 + vy * dt + 0.5 * 1700 * dt * dt
            if y > H + 20:
                continue
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(ph + vr * dt)
            ctx.scale(1, 0.35 + 0.65 * abs(math.sin(ph + dt * 9)))
            ctx.rectangle(-sz / 2, -sz * 0.7, sz, sz * 1.4)
            ctx.set_source_rgb(*hex_rgb(col))
            ctx.fill()
            ctx.restore()

    # ------------------------------------------------------------------ scenes
    def scene_hook(self, ctx, t):
        h = self.spec["hook"]
        sx, sy = C.shake_offset(t, 14 * (1 - prog(t, 0.34, 0.3)) * (t >= 0.34)
                                + 10 * (1 - prog(t, 0.64, 0.3)) * (t >= 0.64), seed=1)
        C.apply_shake(ctx, sx, sy)
        self.paint_bg(ctx, self.bg)
        self.draw_dust(ctx, t)
        yoffs = [540 * (1 - ease_out_back(prog(t, 0.05 + 0.08 * i, 0.55), 1.4)) for i in range(3)]
        self.draw_doors(ctx, 0, -10.0 + t * 0, yoffs, clip=True)  # all closed
        out = prog(t, 2.62, 0.3)
        for k, (line, t0, y) in enumerate(((h["line1"], 0.12, 222), (h["line2"], 0.42, 345))):
            p = prog(t, t0, 0.22)
            if p <= 0:
                continue
            spr = self.S.rich(parse_marked(line), 116, stroke=9, shadow=6)
            sc = lerp(2.4, 1.0, ease_out_cubic(p)) * (1 + 0.25 * out)
            C.draw_sprite(ctx, spr, 360, y - 40 * out, sc, clamp(p * 3) * (1 - out))
        p = pop(t, 1.25, 0.35)
        if p > 0:
            spr = self.S.rich(((h["pill"], "#ffffff"), ("emoji", h["pill_emoji"])), 48)
            ctx.save()
            ctx.translate(360, 892)
            ctx.scale(p * (1 + 0.04 * math.sin(t * 10)), p)
            C.pill(ctx, 0, 0, spr.get_width() + 70, 82, "#ff4d8d", "#ff8c42", 1 - out, "#ffffff")
            C.draw_sprite(ctx, spr, 0, 2, 1, 1 - out)
            ctx.restore()
        fl = (1 - prog(t, 0.34, 0.16)) * (t >= 0.34) * 0.45 + (1 - prog(t, 0.64, 0.14)) * (t >= 0.64) * 0.3
        if fl > 0:
            ctx.rectangle(-40, -40, W + 80, H + 80)
            ctx.set_source_rgba(1, 1, 1, fl)
            ctx.fill()

    def scene_round(self, ctx, t, ri, overlay_extra=None):
        t0 = ROUND_T0[ri]
        final = ri == 2
        lt = t - t0
        r = self.rounds[ri]
        self.paint_bg(ctx, self.bg)
        self.draw_dust(ctx, t)
        if ri > 0:
            rise = [540 * (1 - ease_out_back(prog(lt, 0.02 + 0.08 * i, 0.5), 1.4)) for i in range(3)]
        else:
            rise = [0, 0, 0]
        if not final:
            sink = [540 * ease_in_cubic(prog(lt, N_END - 0.45 + 0.05 * i, 0.4)) for i in range(3)]
        else:
            sink = [0, 0, 0]
        yoffs = [a + b for a, b in zip(rise, sink)]
        self.draw_doors(ctx, ri, t, yoffs, clip=any(y > 0.5 for y in yoffs))
        if not final:
            self.draw_confetti(ctx, ri, t)
        self.round_pill(ctx, t, ri, t0 + 0.05)
        headline = r.get("headline", "PICK A DOOR!")
        if final:
            items = [(t0 + 0.25, r.get("intro", "NO SECOND CHANCES"), "#ffffff", 78),
                     (t0 + F_CD, headline, "#ffffff", 80),
                     (t0 + F_REV[0], "LET'S SEE...", "#ffffff", 80),
                     (t0 + F_ALL, self.spec["twist"]["all_traps"], "#ff4757", 82),
                     (t0 + F_WAIT, self.spec["twist"]["wait"], "#ffffff", 84)]
            self.head(ctx, t, items, shake_keys=(self.spec["twist"]["all_traps"],))
            self.timer(ctx, t, t0 + F_CD)
            self.times_up(ctx, t, t0 + F_TU)
            self.pick_hint(ctx, t, t0 + F_CD)
            dk = 0.28 * prog(lt, F_WAIT, 1.2)
            if dk > 0:
                ctx.rectangle(0, 0, W, H)
                ctx.set_source_rgba(0, 0, 0, dk)
                ctx.fill()
        else:
            safe_n = [d["safe"] for d in r["doors"]].index(True) + 1
            items = [(t0 + 0.25, headline, "#ffffff", 80),
                     (t0 + N_REV[0], "LET'S SEE...", "#ffffff", 80),
                     (t0 + N_RES, f"DOOR {safe_n} WAS SAFE!", "#4ade80", 80)]
            hide = prog(lt, N_END - 0.4, 0.3)
            ctx.save()
            if hide > 0:
                ctx.push_group()
            self.head(ctx, t, items)
            self.timer(ctx, t, t0 + N_CD)
            self.times_up(ctx, t, t0 + N_TU)
            self.pick_hint(ctx, t, t0 + N_CD)
            if hide > 0:
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(1 - hide)
            ctx.restore()

    def draw_floor_open(self, ctx, q):
        """Floor splits down the middle and both halves drop away."""
        ctx.save()
        ctx.rectangle(0, FLOOR_Y, W, H - FLOOR_Y)
        ctx.clip()
        self.paint_bg(ctx, self.void)
        ctx.restore()
        for side in (0, 1):
            ctx.save()
            hx = 0 if side == 0 else W
            ctx.translate(hx, FLOOR_Y + 520 * q * q)
            ctx.rotate((0.55 if side == 0 else -0.55) * q)
            ctx.translate(-hx, -FLOOR_Y)
            ctx.rectangle(0 if side == 0 else W / 2, FLOOR_Y, W / 2, H - FLOOR_Y)
            ctx.clip()
            self.paint_bg(ctx, self.bg)
            self.draw_cracks(ctx, 1.0)
            ctx.restore()

    def draw_cracks(self, ctx, p):
        if p <= 0:
            return
        for pts in self.cracks:
            n = len(pts) - 1
            m = p * n
            k = int(m)
            ctx.move_to(*pts[0])
            for j in range(1, min(k, n) + 1):
                ctx.line_to(*pts[j])
            if k < n:
                fx = m - k
                (xa, ya), (xb, yb) = pts[k], pts[k + 1]
                ctx.line_to(xa + (xb - xa) * fx, ya + (yb - ya) * fx)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        path = ctx.copy_path()
        ctx.set_source_rgba(1, 0.75, 0.95, 0.35)
        ctx.set_line_width(9)
        ctx.stroke()
        ctx.append_path(path)
        ctx.set_source_rgb(0.02, 0.0, 0.04)
        ctx.set_line_width(5)
        ctx.stroke()

    def speed_lines(self, ctx, t, speed=1.0, alpha=1.0):
        for x, y0, ln, w, a, sp in self.lines:
            y = (y0 - t * 2600 * sp * speed) % (H + 400) - 200
            ctx.rectangle(x - w / 2, y, w, ln)
            ctx.set_source_rgba(1, 1, 1, a * alpha)
            ctx.fill()

    def scene_twist(self, ctx, t):
        tw = self.spec["twist"]
        lt = t - TWIST_T0
        crack_p = prog(lt, 0.0, 1.5)
        open_q = ease_in_cubic(prog(lt, 1.6, 0.9))
        fall = prog(lt, 2.6, 1.0)
        amp = lerp(2, 11, crack_p) if lt < 1.6 else (16 * (1 - prog(lt, 1.6, 1.0)) if lt < 2.6 else 0)
        sx, sy = C.shake_offset(t, amp, seed=5)
        self.paint_bg(ctx, self.void)
        if lt >= 2.6:
            self.speed_lines(ctx, t, speed=lerp(1.0, 0.35, prog(lt, 4.2, 1.0)))
        dy = -1500 * ease_in_cubic(fall)
        if dy > -1450:
            ctx.save()
            C.apply_shake(ctx, sx, sy)
            ctx.translate(0, dy)
            ctx.rectangle(0, 0, W, FLOOR_Y)
            ctx.clip()
            self.paint_bg(ctx, self.bg)
            self.draw_dust(ctx, t)
            self.draw_doors(ctx, 2, TWIST_T0 - 0.01, labels=False)
            ctx.rectangle(0, 0, W, H)
            ctx.set_source_rgba(0, 0, 0, 0.28)
            ctx.fill()
            ctx.restore()
            ctx.save()
            C.apply_shake(ctx, sx, sy)
            ctx.translate(0, dy)
            if lt < 1.6:
                self.paint_floor(ctx)
                lab_a = 1 - prog(lt, 1.2, 0.3)
                if lab_a > 0:
                    ctx.push_group()
                    for i in range(3):
                        st = self.door_state(2, i, TWIST_T0 - 0.01)
                        d = self.rounds[2]["doors"][i]
                        spr = self.S.text(d["label"], 34, fill=TRAP_TXT, stroke=5, max_w=192)
                        C.draw_sprite(ctx, spr, DOOR_CX[i], LABEL_Y)
                    ctx.pop_group_to_source()
                    ctx.paint_with_alpha(lab_a)
                self.draw_cracks(ctx, crack_p)
                ctx.rectangle(0, FLOOR_Y, W, H - FLOOR_Y)
                ctx.set_source_rgba(0, 0, 0, 0.28)
                ctx.fill()
            elif lt < 2.6:
                self.draw_floor_open(ctx, open_q)
            ctx.restore()
            if lt < 2.6:
                spr = self.S.text(tw["floor"], 78, fill="#ffd60a", stroke=8, max_w=640, shadow=5)
                p = prog(lt, 0.25, 0.3)
                C.draw_sprite(ctx, spr, 360 + sx, HEAD_Y + sy, 0.55 + 0.45 * ease_out_back(p), clamp(p * 4))
        # falling viewer
        if 2.6 <= lt < 4.6:
            fp = ease_out_cubic(prog(lt, 2.65, 0.9))
            shrink = 1 - ease_in_cubic(prog(lt, 4.1, 0.45))
            spr = self.S.emoji(tw["faller"], 190)
            C.draw_sprite(ctx, spr, 360 + 18 * math.sin(lt * 7), lerp(-160, 640, fp), shrink,
                          rot=lt * 5.5)
        if lt >= 4.2:
            p = pop(t, TWIST_T0 + 4.2, 0.35)
            spr = self.S.text(tw["plot"], 96, fill="#ffd60a", stroke=8, shadow=6)
            C.draw_sprite(ctx, spr, 360, 455, p)
        if lt >= 5.4:
            p = pop(t, TWIST_T0 + 5.4, 0.4)
            spr = self.S.text(tw["reveal"], 98, fill="#ffffff", stroke=8, shadow=6, max_w=660)
            C.draw_sprite(ctx, spr, 360, 650, p * (1 + 0.02 * math.sin(lt * 6)))
        if lt >= 5.9:
            p = pop(t, TWIST_T0 + 5.9, 0.4)
            spr = self.S.emoji(tw["emoji"], 150)
            C.draw_sprite(ctx, spr, 360, 880 + 10 * math.sin(lt * 4), p, rot=0.12 * math.sin(lt * 3))
        fl = (1 - prog(lt, 1.6, 0.18)) * (lt >= 1.6) * 0.55
        if fl > 0:
            ctx.rectangle(0, 0, W, H)
            ctx.set_source_rgba(1, 1, 1, fl)
            ctx.fill()

    def paint_floor(self, ctx):
        ctx.save()
        ctx.rectangle(0, FLOOR_Y, W, H - FLOOR_Y)
        ctx.clip()
        self.paint_bg(ctx, self.bg)
        ctx.restore()

    def scene_outro(self, ctx, t):
        o = self.spec["outro"]
        lt = t - OUTRO_T0
        out = ease_in_cubic(prog(lt, 6.15, 0.55))
        self.paint_bg(ctx, self.bg)
        self.draw_dust(ctx, t)
        dim = 0.32 * (1 - prog(lt, 6.2, 0.6))
        ctx.rectangle(0, 0, W, H)
        ctx.set_source_rgba(0.03, 0, 0.08, dim)
        ctx.fill()
        if out < 1:
            ctx.save()
            ctx.translate(360, 640)
            ctx.scale(1 - 0.6 * out, 1 - 0.6 * out)
            ctx.translate(-360, -640)
            ctx.push_group()
            p = pop(t, OUTRO_T0 + 0.1, 0.4)
            spr = self.S.text(o["question"], 84, fill="#ffffff", stroke=8, shadow=6, max_w=660)
            C.draw_sprite(ctx, spr, 360, 300, p)
            for k, opt in enumerate(o["options"]):
                bp_ = pop(t, OUTRO_T0 + 1.0 + 0.25 * k, 0.4, 2.4)
                if bp_ <= 0:
                    continue
                n = len(o["options"])
                x = 360 + (k - (n - 1) / 2) * 170
                y = 535 + 8 * math.sin(t * 4 + k)
                ctx.save()
                ctx.translate(x, y)
                ctx.scale(bp_, bp_)
                ctx.arc(0, 0, 70, 0, 2 * math.pi)
                g = cairo.LinearGradient(-70, -70, 70, 70)
                g.add_color_stop_rgb(0, *hex_rgb(DOOR_COLORS[k % 3]))
                g.add_color_stop_rgb(1, *[c * 0.6 for c in hex_rgb(DOOR_COLORS[k % 3])])
                ctx.set_source(g)
                ctx.fill_preserve()
                ctx.set_source_rgb(1, 1, 1)
                ctx.set_line_width(6)
                ctx.stroke()
                C.draw_sprite(ctx, self.S.text(opt, 92, fill="#ffffff", stroke=6), 0, 3)
                ctx.restore()
            p = pop(t, OUTRO_T0 + 2.0, 0.35)
            spr = self.S.rich(((o["sub"], "#e9d5ff"), ("emoji", o["sub_emoji"]), (")", "#e9d5ff")),
                              36, font="inter", stroke=0, emoji_scale=1.2)
            C.draw_sprite(ctx, spr, 360, 668, p)
            p = pop(t, OUTRO_T0 + 2.6, 0.4)
            if p > 0:
                spr = self.S.rich(((o["cta"], "#ffffff"), ("emoji", o["cta_emoji"])), 50)
                ctx.save()
                ctx.translate(360, 800 + 6 * math.sin(t * 6))
                ctx.scale(p, p)
                C.pill(ctx, 0, 0, spr.get_width() + 76, 90, "#ff4d8d", "#ff8c42", 1, "#ffffff")
                C.draw_sprite(ctx, spr, 0, 2)
                ctx.restore()
            p = pop(t, OUTRO_T0 + 3.8, 0.4)
            spr = self.S.rich(((o["follow"], "#c7b8ff"), ("emoji", o["follow_emoji"])), 32, font="inter", emoji_scale=1.2)
            C.draw_sprite(ctx, spr, 360, 918, p)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(1 - out)
            ctx.restore()
        fl = (1 - prog(lt, 0.0, 0.2)) * 0.6
        if fl > 0:
            ctx.rectangle(0, 0, W, H)
            ctx.set_source_rgba(1, 1, 1, fl)
            ctx.fill()

    # ------------------------------------------------------------------ dispatch
    def draw(self, ctx, t):
        if t < HOOK_END:
            self.scene_hook(ctx, t)
        elif t < ROUND_T0[1]:
            self.scene_round(ctx, t, 0)
        elif t < ROUND_T0[2]:
            self.scene_round(ctx, t, 1)
        elif t < TWIST_T0:
            self.scene_round(ctx, t, 2)
        elif t < OUTRO_T0:
            self.scene_twist(ctx, t)
        else:
            self.scene_outro(ctx, t)

    def scenes(self):
        return [("hook", 0.0, HOOK_END), ("round1", ROUND_T0[0], ROUND_T0[1]),
                ("round2", ROUND_T0[1], ROUND_T0[2]), ("round3", ROUND_T0[2], TWIST_T0),
                ("twist", TWIST_T0, OUTRO_T0), ("outro", OUTRO_T0, DURATION)]

    # ------------------------------------------------------------------ sound
    def build_audio(self, path):
        m = A.Mix(DURATION)
        cd_windows = [(ROUND_T0[0] + N_CD, ROUND_T0[0] + N_TU), (ROUND_T0[1] + N_CD, ROUND_T0[1] + N_TU),
                      (ROUND_T0[2] + F_CD, ROUND_T0[2] + F_TU)]
        cut = ROUND_T0[2] + F_WAIT

        def inten(t):
            if t < HOOK_END:
                return 0.75
            if t < cut:
                return 0.55 if any(a <= t < b for a, b in cd_windows) else 1.0
            return 0.85 if t >= OUTRO_T0 else 0.0

        A.music_bed(m, 0.0, cut, intensity_fn=inten)
        A.music_bed(m, OUTRO_T0, DURATION, intensity_fn=inten)
        # hook
        m.add(0.0, A.whoosh(0.5), 0.5)
        m.add(0.12, A.boom(1.2, 62), 0.9)
        m.add(0.42, A.boom(0.9, 75), 0.6)
        m.add(1.25, A.pop_sfx(1.2), 0.5)
        m.add(2.8, A.whoosh(0.4), 0.45)
        for ri in range(3):
            t0 = ROUND_T0[ri]
            final = ri == 2
            m.add(t0 + 0.02, A.whoosh(0.35), 0.4)
            m.add(t0 + 0.05, A.pop_sfx(1.0), 0.45)
            if ri > 0:
                m.add(t0 + 0.02, A.whoosh(0.5, up=False), 0.35)
            if final:
                m.add(t0 + 0.05, A.boom(1.6, 48), 0.9)
                m.add(t0 + 0.05, A.crash(1.2), 0.25)
            cd = t0 + (F_CD if final else N_CD)
            for k in range(3):
                m.add(cd + k, A.tick(1 + 0.12 * k), 0.7)
            tu = t0 + (F_TU if final else N_TU)
            m.add(tu, A.boom(0.6, 95), 0.5)
            m.add(tu, A.clap(), 0.5)
            revs = F_REV if final else N_REV
            for i, rv in enumerate(revs):
                d = self.rounds[ri]["doors"][i]
                m.add(t0 + rv + 0.05, A.creak(0.45), 0.35, pan=(i - 1) * 0.5)
                m.add(t0 + rv + 0.18, A.whoosh(0.35), 0.3, pan=(i - 1) * 0.5)
                if d["safe"]:
                    m.add(t0 + rv + 0.6, A.bell([72, 76, 79, 84]), 0.75)
                else:
                    m.add(t0 + rv + 0.6, A.buzzer(0.5), 0.32)
                    m.add(t0 + rv + 0.6, A.boom(0.7, 58), 0.45)
            if final:
                m.add(t0 + F_ROLL, A.drumroll(1.0), 0.55)
                m.add(t0 + F_ALL, A.boom(1.8, 44), 1.0)
                m.add(t0 + F_ALL, A.buzzer(0.55), 0.3)
                m.add(t0 + F_ALL + 0.6, A.buzzer(0.55), 0.3)
                m.add(t0 + F_WAIT, A.drone(TWIST_T0 + 1.6 - (t0 + F_WAIT), 33), 0.7)
            else:
                m.add(t0 + N_RES, A.bell([72, 76, 79, 84, 88], 1.6), 0.9)
                rr = random.Random(ri)
                for k in range(8):
                    m.add(t0 + N_RES + 0.05 + k * 0.07, A.pop_sfx(rr.uniform(0.8, 1.8)), 0.12,
                          pan=rr.uniform(-0.8, 0.8))
                m.add(t0 + N_END - 0.45, A.whoosh(0.45, up=False), 0.35)
        T = TWIST_T0
        m.add(T, A.rumble(1.7), 0.9)
        m.add(T, A.crackle(1.6), 0.7)
        m.add(T + 0.25, A.pop_sfx(0.7), 0.3)
        m.add(T + 1.6, A.crash(2.2), 1.0)
        m.add(T + 2.6, A.fall_whistle(1.6), 0.6)
        m.add(T + 2.6, A.wind(1.9), 0.5)
        m.add(T + 4.2, A.boom(1.0, 80), 0.8)
        m.add(T + 4.2, A.pop_sfx(1.3), 0.4)
        m.add(T + 5.4, A.boom(1.2, 60), 0.8)
        m.add(T + 5.4, A.clap(), 0.6)
        m.add(T + 5.6, A.sad_trombone(2.0), 0.75)
        O = OUTRO_T0
        m.add(O, A.whoosh(0.4), 0.5)
        m.add(O, A.boom(0.8, 70), 0.6)
        m.add(O + 0.1, A.pop_sfx(1.0), 0.4)
        for k in range(3):
            m.add(O + 1.0 + 0.25 * k, A.pop_sfx(1.0 + 0.2 * k), 0.45)
        m.add(O + 2.0, A.pop_sfx(1.5), 0.25)
        m.add(O + 2.6, A.whoosh(0.35), 0.35)
        m.add(O + 2.6, A.pop_sfx(1.1), 0.45)
        m.add(O + 3.8, A.pop_sfx(1.3), 0.3)
        m.add(O + 6.1, A.whoosh(0.6), 0.45)

        def music_gain(tt):
            import numpy as np
            return np.clip((DURATION - tt) / 0.6, 0, 1)

        m.render(path, music_gain)
