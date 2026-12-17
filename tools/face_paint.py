"""The Puddlez face print (0.2.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

A raw stone-washed aluminium top with hand-stamped black capitals, after the real pedal's layout (briefs/Puddlez-ref,
never shipped): RATE, DAMP, DEPTH and LPG, MIX, VOLUME stamped under the six knobs, our Greasy.wtf mark with PUDDLEZ
small under it where the maker's name sits, "PDLZ 1208" where the model code sits, and our own motif, three ripples of
a puddle, round the LED. Everything is drawn from code with fixed seeds; nothing is traced or copied.
MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")

ALU = (186, 188, 191)                                # the metal (the 3D box uses the same colour)
INK = (18, 18, 20)


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def P(pts):
    return [(x * K, y * K) for x, y in pts]


def B(box):
    return [v * K for v in box]


class Ink:
    """The ink mask: 255 = black print, 0 = bare metal."""

    def __init__(self):
        self.m = Image.new("L", (G.FW * K, G.FH * K), 0)
        self.d = ImageDraw.Draw(self.m)

    def ring(self, cx, cy, r, w, v=255):
        self.d.ellipse(B([cx - r, cy - r, cx + r, cy + r]), outline=v, width=max(1, int(round(w * K))))

    def stamped(self, xy, s, size, seed, track=2.0, v=255):
        """Hand-stamped capitals: each letter a little off the baseline and the spacing, as if struck one at a time."""
        rnd = random.Random(seed)
        fnt = ImageFont.truetype(FONT_SEMI, int(round(size * K)))
        probe = ImageDraw.Draw(Image.new("L", (4, 4)))
        ws = [probe.textlength(ch, font=fnt) for ch in s]
        gaps = [track * K + rnd.uniform(-0.5, 0.8) * K for _ in s]
        total = sum(ws) + sum(gaps[:-1])
        asc, desc = fnt.getmetrics()
        x = xy[0] * K - total / 2
        y0 = xy[1] * K - (asc + desc) / 2 + desc * 0.30
        for ch, w_, g_ in zip(s, ws, gaps):
            dx, dy = rnd.uniform(-0.5, 0.5) * K, rnd.uniform(-0.9, 0.9) * K
            t = Image.new("L", (int(w_) + 8 * K, asc + desc + 4 * K), 0)
            ImageDraw.Draw(t).text((4 * K, 2 * K), ch, font=fnt, fill=int(rnd.uniform(225, 255)))
            self.m.paste(Image.new("L", t.size, v), (int(round(x + dx - 4 * K)), int(round(y0 + dy - 2 * K))), t)
            x += w_ + g_


def stone_wash():
    """Raw stone-washed aluminium: a fine mottled grain at several scales, short brushed flecks, a soft cloud."""
    w, h = G.FW * K, G.FH * K
    rng = np.random.default_rng(11)
    acc = np.zeros((h, w), np.float32)
    for cell, amp in ((1, 0.060), (2, 0.050), (5, 0.040), (14, 0.030)):
        n = value_noise(w, h, cell, rng) - 0.5
        acc += amp * n / (n.std() + 1e-6)
    fl = np.zeros((h, w), np.float32)
    for _ in range(int(w * h / 900)):
        x, y, ln = int(rng.integers(0, w - 14)), int(rng.integers(0, h)), int(rng.integers(4, 13))
        fl[y, x:x + ln] += float(rng.choice((-0.05, 0.05)))
    fl = np.asarray(Image.fromarray(np.clip(fl * 1500 + 128, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.7)),
                    np.float32)
    fl = (fl - 128) / 1500.0
    cloud = value_noise(w, h, 60 * K, rng) - 0.5
    lum = 1.0 + acc + fl + 0.07 * cloud
    return np.array(ALU, np.float32)[None, None, :] * lum[..., None]


def paint():
    w, h = G.FW * K, G.FH * K
    metal = stone_wash()
    ink = Ink()
    for name, (u, v) in G.KNOBS.items():
        ink.stamped((u, v + G.LABEL_DY), G.LABELS[name], 14.5, seed=hash(name) % 997 + len(name), track=2.4)
    # the maker's place, top right: our mark, then our name small
    mw = 138
    mh = mw / gc_mark.ASPECT
    m = gc_mark.mask(int(mw * K))
    ink.m.paste(Image.new("L", m.size, 255), (int((418 - mw) * K), int(16 * K)), m)
    ink.stamped((418 - mw / 2, 16 + mh + 15), "PUDDLEZ", 11, seed=5, track=3.4)
    # the model code, bottom right
    ink.stamped((356, 328), "PDLZ 1208", 12.5, seed=9, track=2.2)
    # our motif: ripples round the LED
    lu, lv = G.LED
    for k, (r, wd) in enumerate(((G.LED_R + 12, 1.1), (G.LED_R + 20, 0.9), (G.LED_R + 28, 0.7))):
        ink.ring(lu, lv, r, wd, v=int(255 - 35 * k))
    mk = np.asarray(ink.m.filter(ImageFilter.GaussianBlur(0.22 * K)), np.float32)[..., None] / 255.0
    rng = np.random.default_rng(9)
    black = np.array(INK, np.float32)[None, None, :] * (0.92 + 0.16 * value_noise(w, h, 7 * K, rng))[..., None]
    # the ink is stamped into the grain: let a little of the metal's mottle show through it
    col = metal * (1 - mk) + black * mk * (1.0 + 0.5 * (metal / 190.0 - 1.0))
    return Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
