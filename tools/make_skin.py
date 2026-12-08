#!/usr/bin/env python3
"""Puddlez skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page is the pedal laid out upright, as it sits on the floor: a raw aluminium box with six black pointed
knobs in two vertical strips (RATE, DAMP, DEPTH | LPG, MIX, VOLUME), the footswitch and its LED in a third strip,
stamped black lettering. No brand, logo or product name of the real pedal anywhere; our name, GreasyCratez and a small
ripple motif of our own sit where theirs would. Things the pedal does not have (base delay, stereo width, the trimpot
and jumpers that live inside the box, tempo sync) go on an outboard panel on the right, labelled as ours.

Two tabs (function keys):
  PEDAL   strip A (RATE, DAMP, DEPTH), strip B (LPG, MIX, VOLUME), strip C (LED, footswitch), outboard strip D
          (DELAY, WIDTH, LPG ADJ, SYNC). Each strip is one Q-Link column, read top to bottom. The input jumpers
          (BOOST / FLAT / PAD) are touch buttons beside strip D.
  BENT    the circuit-bent k-field board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link
          columns: Flood, Wander, Undertow, Silt | Snap, Surge, Gen, BEND.

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_HEAVY = os.path.join(HERE, "fonts", "Barlow-BlackItalic.ttf")     # OFL

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/puddle_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Rate", "Damp", "Depth", "LPG", "Mix", "Engage", "Delay", "Width", "LPG Adj", "Input", "Sync",
          "Flood", "Wander", "Undertow", "Silt", "Snap", "Surge", "Gen", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Input": ["Boost", "Flat", "Pad"], "Gen": ["Stock", "Walk", "Rails"]}
BOOLS = ["Engage", "Sync", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette: raw aluminium, black knobs, stamped black print; duck-egg as the one accent
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (203, 204, 206)
BODY_LO = (186, 188, 191)
PRINT = (28, 28, 30)
PRINT_SOFT = (78, 80, 82)
EGG = (150, 214, 200)         # duck-egg: the LED, the ripple motif, the outboard panel's lines
EGG_DEEP = (84, 158, 148)
OUT_TOP, OUT_BOT = (34, 52, 54), (18, 30, 32)
OUT_LINE = (150, 214, 200)
OUT_TEXT = (236, 247, 243)
BG_TOP, BG_BOT = (30, 36, 38), (12, 15, 16)
W, HT = 1280, 628
SS = 4

PED_X, PED_Y, PED_W, PED_H = 10, 14, 778, 608     # landscape, 1.28 : 1 like the real box
CX_A, CX_B = 114, 315                     # the two knob columns (13 % and 39 % of the box width, as on the photo)
KNOB = 104
ROW_CY = (100, 298, 496)                  # rows at 15 %, 48 %, 81 % of the box height
NAME_DY = 16                              # stamped name centre below the knob's bottom edge
PILL_DY = 40                              # value pill top below the knob's bottom edge
VAL_H = 22
FS_CX, FS_CY, FS = 683, 500, 110          # footswitch, bottom right
LED_CX, LED_CY, LED = 557, 373, 46        # the LED, right of centre
OUT_X, OUT_W = 808, 462                   # the outboard panel
CX_D = 900
OB_KNOB = 76
OB_CY = (116, 256, 396)
OB_PILL_DY = 12
SYNC_Y = 524


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


HID_LINE = OUT_LINE
HID_TEXT = OUT_TEXT


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def text_width(text, fnt, track):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    return sum(tmp.textlength(ch, font=fnt) for ch in text) + track * (len(text) - 1)


def rotated_text(text, fnt, fill, track=1.5, pad=4):
    """Text rotated 90 degrees counter-clockwise (reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    im = Image.new("RGB", (size, size))
    px = im.load()
    cx, cy = centre[0] * size, centre[1] * size
    r = size / 2
    for y in range(size):
        for x in range(size):
            t = min(1.0, math.hypot(x - cx, y - cy) / r) ** power
            px[x, y] = mix(inner, outer, t)
    return im


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    im = Image.new("RGB", (w, h))
    px = im.load()
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    for y in range(h):
        for x in range(w):
            px[x, y] = mix(c1, c2, (x * dx + y * dy - lo) / (hi - lo))
    return im


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m



def chrome(big, r, cx, cy, light=(245, 245, 248), dark=(120, 118, 124)):
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    g = linear(big, big, light, dark, 60)
    layer.paste(g, (0, 0), circle_mask(big, r, cx, cy))
    return layer



def stomp(size, pressed=False):
    """3PDT footswitch from above: dark hex nut, chrome ring, domed chrome cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.04, big * 0.08, big * 0.98, big * 1.0], fill=(8, 16, 30, 140))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], fill=(28, 26, 30, 255))
    im = Image.alpha_composite(im, chrome(big, big * 0.40, c, c, (238, 238, 242), (96, 94, 102)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.40, c - big * 0.40, c + big * 0.40, c + big * 0.40], outline=(70, 68, 76, 255), width=SS)
    capr = big * (0.27 if not pressed else 0.255)
    im = Image.alpha_composite(im, chrome(big, capr, c, c + (SS * 2 if pressed else 0), (252, 252, 254), (140, 138, 146)))
    d = ImageDraw.Draw(im)
    for k, a in enumerate((0.22, 0.16)):
        d.ellipse([c - big * a, c - big * a, c + big * a, c + big * a], outline=(150, 148, 156, 160 - 40 * k), width=SS)
    d.ellipse([c - big * 0.15, c - big * 0.20, c - big * 0.02, c - big * 0.10], fill=(255, 255, 255, 170))
    return downsample(im, size, size)


def led_strip(size, colours):
    """LED: chrome bezel and a lens per frame (None = dark)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.48, c - big * 0.48, c + big * 0.48, c + big * 0.48], fill=rgba(col, 150))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.10)))
        im = Image.alpha_composite(im, chrome(big, big * 0.30, c, c, (70, 68, 72), (14, 13, 15)))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.30, c - big * 0.30, c + big * 0.30, c + big * 0.30], outline=(120, 118, 124, 255), width=SS)
        lens = col if col else (60, 44, 50)
        d.ellipse([c - big * 0.17, c - big * 0.17, c + big * 0.17, c + big * 0.17], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.09, c - big * 0.09, c + big * 0.09, c + big * 0.09], fill=rgba(mix(col, (255, 255, 255), 0.6)))
        d.ellipse([c - big * 0.10, c - big * 0.13, c - big * 0.01, c - big * 0.06], fill=(255, 255, 255, 150))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def label_button(text, on, w, h, colours, size=15):
    """A printed legend that lights up when its position is selected (touch to select)."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fg, hi_bg = colours
    fnt = font(FONT_SEMI, size)
    d = ImageDraw.Draw(im)
    if on:
        d.rounded_rectangle([1, 1, w - 2, h - 2], radius=min(w, h) // 2 - 1, fill=rgba(hi_bg, 235))
        col = (255, 255, 255, 255)
    else:
        col = rgba(fg, 255)
    tracked(d, (w / 2, h / 2), text, fnt, col, track=1.2)
    return im


def round_button(size, label, on, colour, ring=HID_LINE, off_fill=(22, 32, 48), off_text=None):
    """Hidden-panel buttons (RAMP, EXP)."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    if on:
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([big * 0.02, big * 0.02, big * 0.98, big * 0.98], fill=rgba(colour, 150))
        im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
    d = ImageDraw.Draw(im)
    d.ellipse([big * 0.08, big * 0.08, big * 0.92, big * 0.92], fill=rgba(colour) if on else rgba(off_fill),
              outline=rgba(ring), width=int(SS * 2.5))
    fnt = font(FONT_SEMI, int(big * 0.19))
    tracked(d, (c, c), label, fnt, (14, 24, 40, 255) if on else rgba(off_text or ring), track=SS)
    return downsample(im, size, size)


def pill_button(text, on, w, h, colour):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else (255, 255, 255, 70), outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.46)),
            ((255, 255, 255, 255) if sum(colour) < 500 else (44, 40, 38, 255)) if on else rgba(colour), track=SS * 1.2)
    return downsample(big, w, h)




FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_cell_def(strip, size, vcol, pill_dy, pw):
    """Knob + value readout. The cell is the knob plus a strip below it (the printed name is in the background)."""
    w = max(size + 40, 150)
    h = size + pill_dy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 21.0), "%d %d %d %d" % ((w - pw) // 2, size + pill_dy - 1, pw, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000"), w, h


def lever_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (size, size),
                      "No", "Show", "Always")]
    return component_definition(acts("menu overlay"), children, "00000000")


cell_defs_size = {}


def cell_name(wd):
    return "knob_%s_%d_%d_%d" % (wd["strip"].split(".")[0], wd["size"], wd["pill"], wd["pw"]) + ("_dark" if wd["vcol"] == HID_TEXT else "")




# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0):
    """The pedal's knob: a black skirt with fine knurling, a matte black dome and a teardrop pointer that sticks out of
    the rim. Fixed top-left lighting."""
    big = size * SS
    c, cy = big / 2, big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.12, big * 0.16, big * 0.90, big * 0.94], fill=(0, 0, 0, 120))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    skirt_r = big * 0.395
    sk = linear(big, big, (54, 54, 58), (14, 14, 16), 55)
    base.paste(sk, (0, 0), circle_mask(big, skirt_r, c, cy))
    d = ImageDraw.Draw(base)
    for k in range(72):
        a = 2 * math.pi * k / 72
        r0, r1 = skirt_r * 0.80, skirt_r * 0.985
        col = (120, 120, 126, 70) if math.cos(a + 0.8) > 0 else (0, 0, 0, 90)
        d.line([(c + math.cos(a) * r0, cy + math.sin(a) * r0), (c + math.cos(a) * r1, cy + math.sin(a) * r1)], fill=col, width=SS)
    d.ellipse([c - skirt_r, cy - skirt_r, c + skirt_r, cy + skirt_r], outline=(88, 88, 94, 200), width=int(SS * 1.2))
    top_r = big * 0.31
    top = radial(big, (58, 58, 62), (14, 14, 16), centre=(0.40, 0.34), power=0.9)
    base.paste(top, (0, 0), circle_mask(big, top_r, c, cy))
    d = ImageDraw.Draw(base)
    d.ellipse([c - top_r, cy - top_r, c + top_r, cy + top_r], outline=(70, 70, 76, 200), width=int(SS * 1.0))
    d.arc([c - top_r + SS * 3, cy - top_r + SS * 3, c + top_r - SS * 3, cy + top_r - SS * 3], 200, 300, fill=(255, 255, 255, 70), width=SS * 2)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux

        def pt(r, w):
            return (c + ux * r + nx * w, cy + uy * r + ny * w)

        spike = [pt(big * 0.12, big * 0.050), pt(big * 0.40, big * 0.046), pt(big * 0.49, big * 0.012), pt(big * 0.49, -big * 0.012),
                 pt(big * 0.40, -big * 0.046), pt(big * 0.12, -big * 0.050)]
        dd.polygon(spike, fill=(16, 16, 18, 255), outline=(92, 92, 98, 230))
        dd.line([pt(big * 0.20, -big * 0.018), pt(big * 0.46, -big * 0.006)], fill=(120, 120, 128, 200), width=int(SS * 1.4))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def ripple_motif(im, cx, cy, w, col, a=255):
    """Our small motif: three ripples of a puddle with a single drop (drawn 4x and scaled down, so it is smooth)."""
    k4 = 4
    bw, bh = int(w * 1.3), 90
    lay = Image.new("RGBA", (bw * k4, bh * k4), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    mx, my = bw * k4 / 2, bh * k4 / 2 + 14 * k4
    for k in range(3):
        rx, ry = w * (0.18 + 0.16 * k) * k4, w * (0.06 + 0.055 * k) * k4
        d.ellipse([mx - rx, my - ry, mx + rx, my + ry], outline=rgba(col, a - 40 * k), width=2 * k4)
    d.ellipse([mx - 3 * k4, my - 20 * k4, mx + 3 * k4, my - 11 * k4], fill=rgba(col, a))
    d.polygon([(mx - 3 * k4, my - 15 * k4), (mx + 3 * k4, my - 15 * k4), (mx, my - 28 * k4)], fill=rgba(col, a))
    im.alpha_composite(downsample(lay, bw, bh), (int(cx - bw / 2), int(cy - bh / 2 - 14)))


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
def rounded_box(im, x0, y0, w, h, top, bot, outline, radius=26, shadow=True, grain=False):
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 130))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    body = linear(w, h, top, bot, 90).convert("RGBA")
    if grain:
        body = stone_wash(body)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=rgba(outline, 220), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 60), width=1)


def stone_wash(img, seed=11):
    """A stone-washed aluminium finish: a fine mottled grain at three scales, very low contrast."""
    import numpy as np
    rng = np.random.default_rng(seed)
    w, h = img.size
    base = np.asarray(img.convert("RGB"), dtype=np.float32)
    acc = np.zeros((h, w), dtype=np.float32)
    for radius, amp in ((0.8, 2.6), (2.5, 2.2), (9.0, 1.6)):
        n = Image.fromarray(np.clip(rng.normal(128, 50, (h, w)), 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius))
        a = np.asarray(n, dtype=np.float32)
        acc += amp * (a - a.mean()) / (a.std() + 1e-6)
    # short brushed flecks
    fl = np.zeros((h, w), dtype=np.float32)
    for _ in range(int(w * h / 260)):
        x, y, ln = int(rng.integers(0, w)), int(rng.integers(0, h)), int(rng.integers(3, 9))
        fl[y, x:x + ln] += float(rng.choice((-3.0, 3.0)))
    out = base + (acc + fl)[:, :, None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def stamped(d, xy, text, fnt, fill, seed, track=2.0, anchor="mm", ghost=True):
    """Hand-stamped capitals: each letter a little off the baseline and the spacing, as if struck one at a time."""
    rnd = random.Random(seed)
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else xy[0]
    asc, desc = fnt.getmetrics()
    y0 = xy[1] - (asc + desc) / 2 + desc * 0.35
    for ch, w_ in zip(text, widths):
        dx, dy = rnd.uniform(-1.0, 1.0), rnd.uniform(-1.6, 1.6)
        if ghost:
            d.text((x + dx + 1, y0 + dy + 1), ch, font=fnt, fill=(255, 255, 255, 80))      # the lit edge of the stamp
        d.text((x + dx, y0 + dy), ch, font=fnt, fill=rgba(fill, int(rnd.uniform(215, 255))))
        x += w_ + track + rnd.uniform(-0.8, 1.2)


def knob_names():
    return (("RATE", "LPG"), ("DAMP", "MIX"), ("DEPTH", "VOLUME"))


def draw_pedal(im):
    # the jacks on the top edge: a dark DC socket, then two chrome sockets (positions from the photo)
    d0 = ImageDraw.Draw(im, "RGBA")
    d0.rounded_rectangle([PED_X + 215, 3, PED_X + 275, PED_Y + 6], radius=4, fill=(20, 20, 22, 255))
    for jx, jw in ((PED_X + 487, 60), (PED_X + 612, 76)):
        d0.rounded_rectangle([jx, 1, jx + jw, PED_Y + 6], radius=5, fill=(208, 210, 214, 255), outline=(110, 112, 118, 255), width=1)
    rounded_box(im, PED_X, PED_Y, PED_W, PED_H, BODY_HI, BODY_LO, (110, 112, 116), radius=12, grain=True)
    d = ImageDraw.Draw(im, "RGBA")
    lab = font(FONT_SEMI, 28)
    for r, cy in enumerate(ROW_CY):
        for col, cx in enumerate((CX_A, CX_B)):
            ny = cy + KNOB // 2 + NAME_DY
            stamped(d, (cx, ny), knob_names()[r][col], lab, PRINT, seed=100 + r * 7 + col * 31, track=3.0)
    # top right: our maker line, then our name small under it
    stamped(d, (PED_X + 0.69 * PED_W, PED_Y + 0.065 * PED_H), "GREASYCRATEZ", font(FONT_SEMI, 27), PRINT, seed=3, track=3.4)
    stamped(d, (PED_X + 0.69 * PED_W, PED_Y + 0.065 * PED_H + 34), "PUDDLEZ", font(FONT_SEMI, 20), PRINT_SOFT, seed=5, track=4.0)
    # bottom right: the model code, stamped
    stamped(d, (PED_X + 0.80 * PED_W, PED_Y + 0.93 * PED_H), "PDLZ 1208", font(FONT_SEMI, 25), PRINT, seed=9, track=3.0)


def draw_outboard(im, active=False):
    rounded_box(im, OUT_X, PED_Y, OUT_W, PED_H, OUT_TOP, OUT_BOT, OUT_LINE, radius=22)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (OUT_X + OUT_W / 2, 38), "OURS: OUTSIDE THE BOX", font(FONT_SEMI, 17), rgba(OUT_LINE), track=4)
    d.line([(OUT_X + 30, 56), (OUT_X + OUT_W - 30, 56)], fill=rgba(OUT_LINE, 90), width=1)
    lab = font(FONT_SEMI, 21)
    tiny = font(FONT_MED, 14)
    notes = (("DELAY", ("The line's base time,", "5 to 40 ms. Longer =", "deeper chorus, darker.")),
             ("WIDTH", ("How far the right side's", "random water differs from", "the left. 0 = mono-identical.")),
             ("LPG ADJ", ("The trimpot inside the box:", "the gate's lowest cutoff", "(150 Hz to 1.2 kHz).")))
    for cy, (nm, lines) in zip(OB_CY, notes):
        ny = cy + OB_KNOB // 2 + 12
        tracked(d, (CX_D, ny), nm, lab, rgba(OUT_TEXT), track=2)
        for j, t in enumerate(lines):
            d.text((992, cy - 22 + j * 20), t, font=tiny, fill=rgba(OUT_LINE, 190))
    d.line([(980, 80), (980, 500)], fill=rgba(OUT_LINE, 50), width=1)
    tracked(d, (CX_D, SYNC_Y + 50 + 22), "RATE STEPS THE TEMPO", tiny, rgba(OUT_LINE, 190), track=1.5)
    tracked(d, (1127, 474), "JUMPERS INSIDE THE BOX", font(FONT_SEMI, 17), rgba(OUT_TEXT), track=2)
    for k, txt in enumerate(("HOT", "-6 DB", "-12 DB")):
        tracked(d, (1127 + (k - 1) * 88, 560 + 12), txt, font(FONT_MED, 12), rgba(OUT_LINE, 190), track=1.2)
    tracked(d, (1127, 600), "VOLUME IS THE PEDAL'S OWN KNOB", font(FONT_MED, 12), rgba(OUT_LINE, 140), track=1.5)


def draw_pedal_tab():
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_pedal(im)
    draw_outboard(im)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def pedal_widgets():
    wg = []
    face = ((("Rate", "Damp", "Depth"), CX_A, "A"), (("LPG", "Mix", "Level"), CX_B, "B"))
    for names, cx, col in face:
        for r, p in enumerate(names):
            wg.append(dict(kind="knob", param=p, cx=cx, cy=ROW_CY[r], size=KNOB, strip="knob_face.png", pill=PILL_DY, pw=104,
                           vcol=PRINT, col=col))
    wg.append(dict(kind="led", param="Engage", cx=LED_CX, cy=LED_CY, size=LED, strip="led_egg.png", frames=2, col=""))
    wg.append(dict(kind="stomp", param="Engage", cx=FS_CX, cy=FS_CY, size=FS, col="C"))
    for r, p in enumerate(("Delay", "Width", "LPG Adj")):
        wg.append(dict(kind="knob", param=p, cx=CX_D, cy=OB_CY[r], size=OB_KNOB, strip="knob_small.png", pill=OB_PILL_DY + 24, pw=104,
                       vcol=OUT_TEXT, col="D"))
    wg.append(dict(kind="pill", param="Sync", idx=1, n=1, x=CX_D - 75, y=SYNC_Y, w=150, h=50, img="pill_sync", text="SYNC MPC", col="D"))
    for k, t in enumerate(("BOOST", "FLAT", "PAD")):
        wg.append(dict(kind="pill", param="Input", idx=k, n=3, x=997 + k * 88, y=500, w=84, h=52, img="pill_input_%d" % k, text=t,
                       col=""))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def build_tui(widgets, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff1c1816"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = cell_name(wd)
            cw, chh = cell_defs_size[name]
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
        elif k == "pill":
            bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            s = wd["size"]
            ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always",
                            remap=remap))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, "ff1c1816", bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, "ff1c1816", bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        cw = max(wd["size"] + 40, 150)
        return wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, wd["size"] + wd["pill"] + VAL_H
    if k in ("stomp", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(col, gap=10):
    boxes = [widget_box(wd) for wd in pedal_widgets() if wd.get("col") == col]
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in boxes) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in boxes) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def pedal_qrects():
    return [column_qrect(c) for c in "ABCD"]


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    face = [["Rate", "Damp", "Depth", None], ["LPG", "Mix", "Level", None], [None, None, None, "Engage"],
            ["Delay", "Width", "LPG Adj", "Sync"]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(face))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap([["Rate", "Damp", "Depth", "LPG"], ["Mix", "Level", "Delay", "Width"], ["LPG Adj", "Sync", "Engage", "Input"], [None] * 4])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 64, "Rate": 60, "Damp": 40, "Depth": 50, "LPG": 76, "Mix": 76, "Engage": 1, "Delay": 64, "Width": 40,
        "LPG Adj": 64, "Input": 0, "Sync": 0}
DEMO_TEXT = {"Level": "+0.0 dB", "Rate": "492 ms", "Damp": "20 ms", "Depth": "1.4 ms", "LPG": "60 %", "Mix": "60 %",
             "Delay": "14.3 ms", "Width": "31 %", "LPG Adj": "428 Hz"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return v / 127.0


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"], py_ + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "pill":
            if wd["n"] > 1:
                on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]
            else:
                on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            s = wd["size"]
            im.alpha_composite(assets["stomp_on.png" if norm_of(p) >= 0.5 else "stomp_off.png"], (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB))
    save("knob_small.png", knob_strip(OB_KNOB))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led_egg.png", led_strip(LED, [None, EGG]))
    for wd in pedal_widgets():
        if wd["kind"] == "pill":
            on_pill = pill_button(wd["text"], True, wd["w"], wd["h"], OUT_LINE)
            save(wd["img"] + "_on.png", on_pill)
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], OUT_LINE))

    def pill_img(pw, rgba_):
        big = Image.new("RGBA", (pw * SS, VAL_H * SS), (0, 0, 0, 0))
        ImageDraw.Draw(big).rounded_rectangle([0, 0, pw * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=rgba_)
        return downsample(big, pw, VAL_H)

    bg_pedal = draw_pedal_tab()
    # Value pills are printed into the background (an Image widget under the value label was not drawn on the MPC)
    for wd in pedal_widgets():
        if wd["kind"] == "knob":
            dark = wd["vcol"] == HID_TEXT
            pill = pill_img(wd["pw"], (255, 255, 255, 26) if dark else (255, 255, 255, 120))
            bg_pedal.alpha_composite(pill, (wd["cx"] - wd["pw"] // 2, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pill"]))
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in pedal_widgets():
        if wd["kind"] == "knob":
            name = cell_name(wd)
            if name not in cell_defs:
                cd, cw, chh = knob_cell_def(wd["strip"], wd["size"], wd["vcol"], wd["pill"], wd["pw"])
                cell_defs[name] = cd
                cell_defs_size[name] = (cw, chh)
    tui = build_tui(pedal_widgets(), cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, pedal_widgets(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Puddlez - PEDAL.png"))
        render_preview(bg_pedal, pedal_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Puddlez - PEDAL (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Puddlez - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
