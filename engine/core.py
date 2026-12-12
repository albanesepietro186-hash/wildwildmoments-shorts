"""Shared helpers for WildWildMoments Shorts: canvas, easing, text/emoji sprites, encoding.

Everything is drawn at 720x1280, 30 fps. Shapes use cairo; text and emoji are rendered
once with Pillow into sprites, converted to cairo surfaces and cached.
"""
import functools
import math
import os
import random
import subprocess

import cairocffi as cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 720, 1280, 30
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")
FONTS = {
    "anton": "Anton-Regular.ttf",
    "inter": "Inter-Black.otf",
    "inter_xb": "Inter-ExtraBold.otf",
    "emoji": "NotoColorEmoji-noflags.ttf",
}

# ----------------------------------------------------------------------------- easing

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, p):
    return a + (b - a) * p


def prog(t, t0, dur):
    return clamp((t - t0) / dur) if dur > 0 else (1.0 if t >= t0 else 0.0)


def ease_out_cubic(p):
    return 1 - (1 - p) ** 3


def ease_in_cubic(p):
    return p ** 3


def ease_in_out(p):
    return p * p * (3 - 2 * p)


def ease_out_back(p, s=1.9):
    p -= 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def pop(t, t0, dur=0.35, s=1.9):
    """0 before t0, overshooting spring to 1 after."""
    p = prog(t, t0, dur)
    return 0.0 if p <= 0 else ease_out_back(p, s)


def fade(t, t_in, t_out=None, d_in=0.2, d_out=0.2):
    a = prog(t, t_in, d_in)
    if t_out is not None:
        a *= 1 - prog(t, t_out, d_out)
    return a


def hex_rgb(h, a=None):
    h = h.lstrip("#")
    c = tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return c if a is None else c + (a,)


def hex255(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ----------------------------------------------------------------------------- sprites

@functools.lru_cache(maxsize=None)
def pil_font(key, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, FONTS[key]), size)


@functools.lru_cache(maxsize=None)
def emoji_pil(ch, px):
    """Colour emoji as a PIL RGBA image whose larger side is px."""
    f = pil_font("emoji", 109)  # the only bitmap size Noto Color Emoji ships
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((30, 30), ch, font=f, embedded_color=True)
    bb = im.getbbox()
    if bb is None:
        raise ValueError(f"emoji not in font: {ch!r}")
    im = im.crop(bb)
    s = px / max(im.size)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def is_emoji(seg):
    return isinstance(seg, tuple) and len(seg) == 2 and seg[0] == "emoji"


def rich_line(segments, size, font="anton", fill="#ffffff", stroke=0, stroke_fill="#000000",
              shadow=0, emoji_scale=1.0):
    """One line of mixed text/emoji. segments: str | (text, hexcolor) | ('emoji', ch)."""
    f = pil_font(font, size)
    asc, desc = f.getmetrics()
    cap = -f.getbbox("H", anchor="ls")[1]  # cap height above the baseline
    pad = stroke + abs(shadow) + 6
    parts, x = [], 0
    prev_text = ""
    for seg in segments:
        if isinstance(seg, str):
            seg = (seg, fill)
        if is_emoji(seg):
            if prev_text and not prev_text.endswith(" "):
                x += size * 0.16
            em = emoji_pil(seg[1], int(cap * 1.45 * emoji_scale))
            parts.append(("emoji", em, x))
            x += em.width + int(size * 0.08)
            prev_text = ""
        else:
            text, col = seg
            parts.append(("text", (text, col), x))
            x += f.getlength(text)
            prev_text = text
    width = int(math.ceil(x)) + 2 * pad
    height = asc + desc + 2 * pad
    im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    base = pad + asc
    if shadow:
        for kind, obj, px in parts:
            if kind == "text":
                d.text((pad + px + shadow, base + shadow), obj[0], font=f, fill=(0, 0, 0, 150),
                       stroke_width=stroke, stroke_fill=(0, 0, 0, 150), anchor="ls")
    for kind, obj, px in parts:
        if kind == "text":
            d.text((pad + px, base), obj[0], font=f, fill=hex255(obj[1]), stroke_width=stroke,
                   stroke_fill=hex255(stroke_fill), anchor="ls")
        else:
            em = obj
            cy = base - cap / 2
            im.alpha_composite(em, (int(pad + px), int(cy - em.height / 2)))
    bb = im.getbbox()
    return im.crop(bb) if bb else im


def wrap_words(text, size, font, max_w):
    """Greedy wrap to max_w; a two-line result is re-split so both lines are balanced."""
    f = pil_font(font, size)
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if cur and f.getlength(trial) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    if len(lines) == 2 and len(words) > 2:
        best = None
        for k in range(1, len(words)):
            a, b = " ".join(words[:k]), " ".join(words[k:])
            wmax = max(f.getlength(a), f.getlength(b))
            if wmax <= max_w and (best is None or wmax < best[0]):
                best = (wmax, [a, b])
        if best:
            lines = best[1]
    return lines


def stack(images, gap=0, align="center"):
    w = max(i.width for i in images)
    h = sum(i.height for i in images) + gap * (len(images) - 1)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    y = 0
    for i in images:
        x = (w - i.width) // 2 if align == "center" else 0
        out.alpha_composite(i, (x, y))
        y += i.height + gap
    return out


def text_block(text, size, font="anton", fill="#ffffff", stroke=0, stroke_fill="#000000",
               max_w=None, gap=None, shadow=0):
    """Plain text, word-wrapped to max_w, centred. '\n' forces a break."""
    lines = []
    for para in text.split("\n"):
        lines += wrap_words(para, size, font, max_w) if max_w else [para]
    ims = [rich_line([ln], size, font, fill, stroke, stroke_fill, shadow) for ln in lines]
    return stack(ims, gap=int(size * 0.06) if gap is None else gap)


_SURF_KEEP = []


def to_surface(im):
    """PIL RGBA -> cairo ARGB32 (premultiplied) surface."""
    a = np.asarray(im.convert("RGBA"), dtype=np.uint16)
    h, w = a.shape[:2]
    al = a[..., 3:4]
    pre = (a[..., :3] * al + 127) // 255
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, w)
    buf = np.zeros((h, stride // 4, 4), np.uint8)
    buf[:, :w, 0] = pre[..., 2]
    buf[:, :w, 1] = pre[..., 1]
    buf[:, :w, 2] = pre[..., 0]
    buf[:, :w, 3] = a[..., 3]
    data = bytearray(buf.tobytes())
    surf = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, w, h, stride)
    _SURF_KEEP.append(data)
    return surf


class Sprites:
    """Cache of cairo surfaces keyed by a description."""

    def __init__(self):
        self.cache = {}

    def get(self, key, maker):
        if key not in self.cache:
            self.cache[key] = to_surface(maker())
        return self.cache[key]

    def text(self, text, size, font="anton", fill="#ffffff", stroke=0, stroke_fill="#000000",
             max_w=None, shadow=0):
        key = ("t", text, size, font, fill, stroke, stroke_fill, max_w, shadow)
        return self.get(key, lambda: text_block(text, size, font, fill, stroke, stroke_fill,
                                                max_w, shadow=shadow))

    def rich(self, segments, size, font="anton", fill="#ffffff", stroke=0, stroke_fill="#000000",
             shadow=0, emoji_scale=1.0):
        key = ("r", tuple(segments), size, font, fill, stroke, stroke_fill, shadow, emoji_scale)
        return self.get(key, lambda: rich_line(list(segments), size, font, fill, stroke,
                                               stroke_fill, shadow, emoji_scale))

    def emoji(self, ch, px):
        return self.get(("e", ch, px), lambda: emoji_pil(ch, px))


def draw_sprite(ctx, surf, x, y, scale=1.0, alpha=1.0, rot=0.0, ax=0.5, ay=0.5):
    if alpha <= 0.002 or scale <= 0.002:
        return
    w, h = surf.get_width(), surf.get_height()
    ctx.save()
    ctx.translate(x, y)
    if rot:
        ctx.rotate(rot)
    if scale != 1.0:
        ctx.scale(scale, scale)
    ctx.set_source_surface(surf, -w * ax, -h * ay)
    if alpha >= 0.999:
        ctx.paint()
    else:
        ctx.paint_with_alpha(alpha)
    ctx.restore()


# ----------------------------------------------------------------------------- shapes

def rounded_rect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def pill(ctx, cx, cy, w, h, c1, c2, alpha=1.0, outline=None):
    x, y = cx - w / 2, cy - h / 2
    rounded_rect(ctx, x, y, w, h, h / 2)
    g = cairo.LinearGradient(x, y, x + w, y + h)
    g.add_color_stop_rgba(0, *hex_rgb(c1), alpha)
    g.add_color_stop_rgba(1, *hex_rgb(c2), alpha)
    ctx.set_source(g)
    ctx.fill_preserve()
    if outline:
        ctx.set_source_rgba(*hex_rgb(outline), alpha)
        ctx.set_line_width(4)
        ctx.stroke()
    else:
        ctx.new_path()


def check_mark(ctx, cx, cy, r, color, alpha=1.0):
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.set_source_rgba(*hex_rgb(color), alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.set_line_width(5)
    ctx.stroke()
    ctx.set_line_width(r * 0.28)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(cx - r * 0.45, cy + r * 0.02)
    ctx.line_to(cx - r * 0.12, cy + r * 0.36)
    ctx.line_to(cx + r * 0.48, cy - r * 0.34)
    ctx.stroke()


def x_mark(ctx, cx, cy, r, color, alpha=1.0):
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.set_source_rgba(*hex_rgb(color), alpha)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.set_line_width(5)
    ctx.stroke()
    ctx.set_line_width(r * 0.28)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    k = r * 0.38
    ctx.move_to(cx - k, cy - k)
    ctx.line_to(cx + k, cy + k)
    ctx.move_to(cx + k, cy - k)
    ctx.line_to(cx - k, cy + k)
    ctx.stroke()


def apply_shake(ctx, sx, sy):
    """Translate by the shake offset, zooming in just enough that no edge shows."""
    mag = max(abs(sx), abs(sy))
    if mag <= 0.01:
        return
    z = 1 + (2 * mag + 4) / 720
    ctx.translate(W / 2, H / 2)
    ctx.scale(z, z)
    ctx.translate(-W / 2 + sx, -H / 2 + sy)


def shake_offset(t, amp, seed=0, freq=30.0):
    if amp <= 0:
        return 0.0, 0.0
    i = int(t * freq)
    r1 = random.Random(i * 7919 + seed)
    r2 = random.Random((i + 1) * 7919 + seed)
    f = t * freq - i
    a = (r1.uniform(-1, 1) * (1 - f) + r2.uniform(-1, 1) * f) * amp
    b = (r1.uniform(-1, 1) * (1 - f) + r2.uniform(-1, 1) * f) * amp
    return a, b


# ----------------------------------------------------------------------------- encoding

def new_frame():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    return surf, cairo.Context(surf)


def encode_scene(path, t0, t1, draw, crf=23):
    """Render frames for [t0, t1) with draw(ctx, t) and encode to path (.mp4)."""
    tmp = path[:-4] + ".part.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
           "-tune", "animation", "-crf", str(crf), "-pix_fmt", "yuv420p", "-g", "60", tmp]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    surf, ctx = new_frame()
    n0, n1 = round(t0 * FPS), round(t1 * FPS)
    for n in range(n0, n1):
        ctx.save()
        draw(ctx, n / FPS)
        ctx.restore()
        surf.flush()
        proc.stdin.write(bytes(surf.get_data()))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {path}")
    os.replace(tmp, path)


def save_still(path, t, draw):
    surf, ctx = new_frame()
    draw(ctx, t)
    surf.flush()
    surf.write_to_png(path)
