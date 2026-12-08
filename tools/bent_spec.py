"""bent_spec.py - Puddlez's BENT page: the k-field board after a circuit bender got to it (drawn by tools/bent_board.py,
the family's shared board; this file only says what is on Puddlez's board).

The board: a bucket-brigade delay (U1) with its clock driver (U3) and crystal (Y1), a little microcontroller that makes
the random voltages (U2) feeding two integrator caps (C4, C5), a vactrol (the LED and light-dependent resistor in a
heat-shrink sleeve) driven by an envelope follower (U5), and an output amp (U4). The bends:
  FLOOD      a pot spliced into the clock crystal's line         -> the clock crawls: a longer, darker delay
  WANDER     brass body contacts on the integrator caps          -> a finger on the cap: a second, slow drift
  UNDERTOW   a lead from the output amp back into the BBD input  -> feedback: the water comes back round
  SILT       a trimpot on the BBD's bias pin                     -> leaky buckets: hiss, which only the open gate lets through
  SNAP       hot glue round the vactrol                          -> a sticky lamp: the gate stays open, closes slowly
  SURGE      a bodge wire from the envelope follower to DEPTH    -> louder playing = wobblier water
  GEN        three jumpers on the microcontroller's firmware pins-> Stock / Walk (a drunk walk) / Rails (two-level)
  BEND       the toggle that switches all of it in (down = the stock pedal)
Duck-egg solder mask (a pale blue-green), a rubber boot in the copper, REV GC-41.

Q-Links in COLUMNS (the house direction): left column (bank 1) Flood, Wander, Undertow, Silt; right column (bank 2)
Snap, Surge, Gen, BEND. The two-column layout is registered here at import (the Lost Hertz way), so bent_board.py stays
identical to MoodRing's master. The duck-egg mask and the rubber boot are registered here too.
"""

import math

import bent_board as bb

# ---- Puddlez's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("duckegg", dict(sub=(24, 66, 62), pour=(104, 168, 160), hi=(124, 188, 178), hi2=(158, 214, 202),
                                    hatch=(150, 208, 196), panel=(12, 38, 36), line=(240, 252, 248),
                                    dim=(214, 238, 230), edge=(14, 44, 40), bevel=(132, 196, 184)))

_mascot_mask = bb.mascot_mask


def _boot_mask(kind, x, y, s=1.0):
    """A rubber boot standing in a puddle: tall shaft, turned-down cuff, heavy tread, ripples round the sole."""
    if kind != "rubber boot":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    poly([(34, 8), (96, 8), (100, 60), (104, 150), (34, 150)])                                  # the shaft
    poly([(28, 0), (104, 0), (108, 20), (26, 20)])                                              # the cuff
    poly([(30, 140), (104, 140), (112, 168), (150, 176), (196, 196), (206, 222), (194, 240), (24, 240), (16, 204)])   # the foot
    poly([(14, 226), (206, 226), (210, 250), (10, 250)])                                        # the sole
    for k in range(8):                                                                          # tread, cut out
        poly([(26 + k * 22, 232), (36 + k * 22, 232), (36 + k * 22, 244), (26 + k * 22, 244)], 0)
    poly([(44, 28), (52, 28), (54, 132), (44, 132)], 0)                                         # a highlight, cut out
    poly([(62, 168), (130, 176), (146, 198), (60, 196)], 0)                                     # the toe seam
    for k in range(3):                                                                          # ripples round the sole
        extras.append((bb.bezier(T(-12 - k * 14, 262 + k * 6), T(40, 276 + k * 10), T(170, 276 + k * 10), T(232 + k * 14, 262 + k * 6), 30), 1.8))
    dots.append((T(2, 258)[0], T(2, 258)[1], 4 * s))
    return m, extras, dots


bb.mascot_mask = _boot_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
U3 = (470, 100)          # clock driver
U1 = (700, 100)          # the bucket brigade
U4 = (870, 232)          # output amp
Y1 = (470, 214)          # clock crystal
RV1 = (420, 318)         # FLOOD pot spliced into the crystal's line
U2 = (600, 330)          # the random-voltage microcontroller
CAPS = ((730, 330), (790, 330))      # integrator caps
CONTACTS = ((730, 292), (790, 292))  # WANDER body contacts
VGG = (850, 100)         # SILT trimpot on the bias pin
VTL = (640, 460)         # the vactrol
U5 = (800, 460)          # envelope follower
DEPTHPOT = (880, 360)    # the DEPTH pot SURGE is wired to
JMP = (460, 450)         # firmware jumpers (GEN)


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U3[0], U3[1], 8, 96, 44, ["CLK DRV", "~100k"], print_size=13)
    bb.silk_text(d, (U3[0] - 70, U3[1] - 40), "U3", 14)
    bb.dip(d, U1[0], U1[1], 16, 176, 56, ["BBD  1024", "BUCKET BRIGADE"], print_size=14)
    bb.silk_text(d, (U1[0] - 110, U1[1] + 38), "U1", 14)
    bb.crystal(d, Y1[0], Y1[1], "4.000")
    bb.silk_text(d, (Y1[0] - 10, Y1[1] - 32), "Y1", 13)
    bb.ceramic(d, Y1[0] + 54, Y1[1] - 6, 9, "22p")
    bb.trimpot(d, RV1[0], RV1[1], 28, 60)
    bb.silk_text(d, (RV1[0] - 12, RV1[1] + 22), "RV1", 13)
    bb.dip(d, U2[0], U2[1], 8, 96, 44, ["RANDOM", "FIRMWARE"], print_size=13)
    bb.silk_text(d, (U2[0] - 74, U2[1] - 40), "U2", 14)
    for k, c in enumerate(CAPS):
        bb.film_box(d, c[0], c[1], 40, 22, "1u" if k == 0 else "470n")
        bb.silk_text(d, (c[0] - 12, c[1] + 18), "C%d" % (4 + k), 12)
    for c in CONTACTS:
        bb.body_contact(d, c[0], c[1])
    bb.trimpot(d, VGG[0], VGG[1], 26, 120)
    bb.silk_text(d, (VGG[0] - 14, VGG[1] + 20), "VGG", 12)
    bb.dip(d, U4[0], U4[1], 8, 90, 38, ["OUT", "NE5532"], print_size=13)
    bb.silk_text(d, (U4[0] + 54, U4[1] - 6), "U4", 14)
    bb.ldr(d, VTL[0], VTL[1], 18)
    bb.led(d, VTL[0] - 44, VTL[1], 9, (60, 200, 170))
    bb.silk_text(d, (VTL[0] - 34, VTL[1] + 26), "VTL1  VACTROL", 12)
    bb.dip(d, U5[0], U5[1], 8, 90, 38, ["ENV", "TL072"], print_size=13)
    bb.silk_text(d, (U5[0] + 54, U5[1] - 6), "U5", 14)
    bb.pot(d, DEPTHPOT[0], DEPTHPOT[1], 22, "DEPTH")
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 30 + k * 34 - 12, JMP[1] - 10, JMP[0] - 30 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 44, JMP[1] + 16), "JP1  STOCK WALK RAILS", 12)
    bb.film_box(d, 560, 540, 34, 18, "100n")
    bb.silk_text(d, (556, 564), "C7", 12)
    bb.resistor(d, 380, 450, 540)
    bb.silk_text(d, (410, 516), "R9", 13)
    bb.resistor(d, 700, 770, 540)


SPEC = dict(
    mask="duckegg",
    title="PUDDLEZ",
    rev="REV GC-41",
    mascot=("rubber boot", 560, 250, 0.84),
    seed=41,
    top=[
        dict(kind="knob", param="Flood", name="Flood", pad_dx=LPAD, to=(RV1[0] - 14, RV1[1] + 10),
             path=bb.route_hv(lpad(0), (RV1[0] - 14, RV1[1] + 10))),
        dict(kind="knob", param="Wander", name="Wander", pad_dx=LPAD, to=(CONTACTS[0][0], CONTACTS[0][1] - 12),
             path=bb.route_hv(lpad(1), (CONTACTS[0][0], CONTACTS[0][1] - 12))),
        dict(kind="knob", param="Undertow", name="Undertow", pad_dx=LPAD, to=(U1[0] - 70, U1[1] - 40),
             path=bb.route_hv(lpad(2), (U1[0] - 70, U1[1] - 40))),
        dict(kind="knob", param="Silt", name="Silt", pad_dx=LPAD, to=(VGG[0] - 14, VGG[1] + 10),
             path=bb.route_hv(lpad(3), (VGG[0] - 14, VGG[1] + 10))),
    ],
    bottom=[
        dict(kind="knob", param="Snap", name="Snap", pad_dx=RPAD, to=(VTL[0] + 20, VTL[1] - 6),
             path=bb.route_hv(rpad(0), (VTL[0] + 20, VTL[1] - 6))),
        dict(kind="knob", param="Surge", name="Surge", pad_dx=RPAD, to=(DEPTHPOT[0] + 20, DEPTHPOT[1]),
             path=bb.route_hv(rpad(1), (DEPTHPOT[0] + 20, DEPTHPOT[1]))),
        dict(kind="seg", param="Gen", name="Gen", options=["Stock", "Walk", "Rails"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U3[0] + 48, U3[1]), (U1[0] - 100, U1[1])],                                  # clock -> BBD
        [(U1[0] + 88, U1[1] + 12), (U4[0] - 46, U4[1] - 10)],                         # BBD -> out amp
        [(Y1[0] + 30, Y1[1]), (U3[0], U3[1] + 36)],                                   # crystal -> clock driver
        [(U2[0] + 48, U2[1]), (CAPS[0][0] - 22, CAPS[0][1])],                         # random -> caps
        [(CAPS[1][0] + 22, CAPS[1][1]), (880, 330), (U1[0] + 40, 190), (U1[0] + 40, U1[1] + 40)],   # caps -> clock mod
        [(U5[0] - 48, U5[1]), (VTL[0] + 20, VTL[1])],                                 # envelope -> vactrol
        [(VTL[0], VTL[1] - 18), (U2[0], U2[1] + 40)],                                 # vactrol -> LPG
    ],
    parts=parts,
    tape=[(520, 395, 70, 20, -8, 41)],
    wires=[
        ((VGG[0] - 12, VGG[1] - 6), (800, 60), (740, 60), (U1[0] + 70, U1[1] - 30), (226, 60, 60)),               # SILT -> bias pin
        ((U5[0] + 40, U5[1] - 10), (900, 430), (900, 400), (DEPTHPOT[0] + 4, DEPTHPOT[1] + 20), (240, 200, 40)),   # SURGE: env -> depth
        ((RV1[0] + 12, RV1[1] - 10), (440, 270), (456, 250), (Y1[0] - 20, Y1[1] + 8), (60, 160, 236)),            # FLOOD pot -> crystal
    ],
    leads=[((U4[0] + 40, U4[1] + 10), (U1[0] - 90, U1[1] + 26), 20, 160, (220, 40, 40), 50)],                    # UNDERTOW: out -> in
    glue=[(VTL[0], VTL[1], 40, 30)],
    kapton=[(JMP[0] + 6, JMP[1] - 30, 56, 14, 8, 21)],
    sticker=(1190, 396),
    notes=[
        (360, 360, "slow the clock", 19, -3),
        (740, 256, "touch the caps", 19, 3),
        (560, 40, "send it back", 19, -3),
        (910, 150, "let it leak", 19, 4),
        (700, 410, "glue the lamp", 19, -4),
        (884, 408, "wobblier", 19, 3),
        (440, 490, "pick a mood", 19, 4),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(360, 250), (944, 500)],
    tag=(840, 395),
    legend=(360, 570),
)

PRODUCT = "Puddlez"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Flood": (0.4, "40 %"), "Wander": (0.25, "25 %"), "Undertow": (0.0, "Off"), "Silt": (0.35, "35 %"),
        "Snap": (0.5, "50 %"), "Surge": (0.15, "15 %"), "Gen": (1, ""), "Bend": (1, "")}
