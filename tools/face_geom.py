"""Puddlez face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 440 wide x 344 tall, origin top left, measured from the reference photo (briefs/Puddlez-ref, never shipped):
the landscape stone-washed aluminium box with six pointed knobs in two columns, a domed LED and one footswitch, seen
straight down. Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the
box's centre.
"""
FW, FH = 440, 344
PED_W = 4.40                         # inches across
PED_L = PED_W * FH / FW              # 3.44 deep
PED_H = 1.20                         # box height
UNIT = PED_W / FW                    # inches per face unit

KNOB_R = 31.5                        # knob skirt radius, face units
COL_A, COL_B = 59.0, 172.5
ROWS = (57.0, 168.0, 279.0)
# the six knobs, in the order of the print: name -> (u, v)
KNOBS = {"Rate": (COL_A, ROWS[0]), "Damp": (COL_A, ROWS[1]), "Depth": (COL_A, ROWS[2]),
         "LPG": (COL_B, ROWS[0]), "Mix": (COL_B, ROWS[1]), "Level": (COL_B, ROWS[2])}
LABELS = {"Rate": "RATE", "Damp": "DAMP", "Depth": "DEPTH", "LPG": "LPG", "Mix": "MIX", "Level": "VOLUME"}
LABEL_DY = 51.0                      # printed name below the knob's centre
LED = (309.0, 202.5)
LED_R = 13.5                         # the lens
FS = (378.0, 281.0)                  # footswitch
SCREWS = []


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
