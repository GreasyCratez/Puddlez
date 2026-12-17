# Puddlez: design notes

Modelled on the **Fairfield Circuitry Shallow Water** (the "K-Field Modulator", model KFM). The current and only version
on the maker's site on 2026-12-08 is the one modelled. Our own code, numbers and behaviour only: no text, artwork or
code of the original.

## Sources (read 2026-12-08)

- Product page, `fairfieldcircuitry.com/products/shallow-water` (random modulation of a short delay, "non cyclical
  vibrato / chorus / flanger-type" sound, "old tape flavours").
- The specifications sheet (`KFM-specs.pdf`, linked from the product page): block diagram, the PSEUDO RANDOM GENERATOR,
  INTEGRATOR AND DEPTH and ENVELOPE FOLLOWER AND RECOVERY FILTER paragraphs, the CONTROLS paragraphs for RATE, DAMP,
  DEPTH, LPG, MIX, VOLUME, and "MORE CONTROL INSIDE" (BOOST and PAD jumpers, LPG ADJUST trimpot).
- Product photo of the top face (reference only, `briefs/Puddlez-ref/top.jpg`, never shipped).

## What the pedal is (from the spec sheet)

Six knobs and one footswitch (true bypass), mono in / mono out, 9 V. No MIDI, no expression input, no presets, no
dip switches, no tap tempo. So Puddlez has no MIDI page, no CC map, no preset slots.
- A microcontroller makes "steps of random voltages, separated by random time intervals". **RATE** sets the range of
  those time intervals ("from rare to nervous").
- The steps go through a filter / integrator: **DAMP** sets the slope. At minimum the changes are quick and sudden; at
  high DAMP they are so slow they are not heard as pitch modulation but as chorus (needs some dry). At high RATE and high
  DAMP the quick variations "have trouble passing through the swampy filter", reducing the perceived modulation.
- **DEPTH** sets how much of that modulates the delay time of a bucket-brigade delay; "focused towards subtle
  variations, less is more". Strong interaction between RATE, DAMP and DEPTH.
- After the delay: an anti-aliasing filter, then a recovery filter and "some kind of gate": the INPUT's envelope is
  followed and drives the cutoff of a low-pass filter. **LPG** sets how much envelope reaches it: lower = darker, chokes
  subtle notes, less sustain; higher = brighter, more sustain, may reveal BBD noise.
- **MIX**: full wet is a vibrato, some dry gives chorus. **VOLUME**: unity around noon.
- Inside: BOOST (default on) and PAD (default off) jumpers, -6 dB each, for the input level; an LPG ADJUST trimpot that
  sets the recovery filter's lowest frequency.

## How Puddlez maps it

| Pedal | Puddlez |
|---|---|
| random voltages at random times | per-sample generator; each event picks a new target in [-1, 1] and a new hold time of mean x (0.25 + 1.5 u) |
| RATE | mean hold time, 6 s down to 30 ms, exponential (our reading: the manual gives no numbers) |
| DAMP | two cascaded one-pole integrators, total slew time 2 ms to 3 s (our reading) |
| DEPTH | peak delay swing 0 to +-9 ms, squared law ("subtle first"; our reading) |
| BBD delay | a 0.68 s fractional delay line (cubic read) around a base time of 5 to 40 ms (default 14 ms; the pedal's is fixed, ours is the DELAY knob) |
| anti-aliasing filter | 2-pole low-pass at 96 / delay-in-seconds Hz (a 512-stage BBD's clock bandwidth, clamped 1.5 to 12 kHz) |
| envelope follower + recovery filter + gate | peak follower on the L+R sum (2 ms attack, 40 ms release), a dB-law map to 0..1, scaled by LPG, into a **vactrol model** (8 ms attack; release 80 ms to 980 ms, slower the lower the light = a long tail) driving a 2-pole low-pass between LPG ADJ's resting cutoff and 9 kHz. The "gate" is the filter only (no extra level gating: our reading) |
| LPG ADJUST | LPG ADJ knob: resting cutoff 150 Hz to 1.2 kHz (ours, outboard) |
| BOOST / PAD | INPUT: Boost / Flat / Pad. Our reading: gain 1.6 / 0.8 / 0.4 into a soft clipper on the wet path, divided back out (the dry path is untouched) |
| MIX | `dry * (1 - m) + wet * m`, with a chorus-region wet makeup (+ up to 0.5 x at 50 %) so Init is level-matched |
| VOLUME | parameter 0, unity at 64 (the same law as the family's Level) |
| footswitch | ENGAGE: 4 ms crossfade to a bit-exact bypass |
| mono | stereo in / out: the left and right lines run side by side, sharing one envelope. A second generator feeds the right channel and **WIDTH** (ours) crossfades between the two generators (0 = both channels identical for a mono input; bit-exact test) |
| (none) | SYNC (ours): RATE steps the note divisions 1/16 ... 4 bars of the MPC tempo (mean hold time = the note value); free time otherwise |

## BENT (REV GC-41, duck-egg board, a rubber boot in the copper)

Eight appended parameters, inert while Bend is down (bit-identical, tested; also with Bend on and every bend at zero).
Their own random generators, so the stock sequence never changes.
- Flood: base delay x (1 + 2f): the clock crawls (longer, darker via the anti-aliasing filter).
- Wander: a second slow random walk (0.6 s smoothing) adds up to +-6 ms of drift, independent of DEPTH.
- Undertow: output fed back into the BBD input, gain up to 0.82, soft-clipped. Every filter in the loop is a low-pass, so
  loop gain < 1: tested that the tail dies at the longest delay.
- Silt: noise (own RNG) up to -26 dBFS added before the recovery filter, so only an open gate lets it through.
- Snap: vactrol release x1..x8 and a floor of 0.3 on the light, so the gate stays partly open.
- Surge: the input envelope adds up to 8 ms to the swing (louder = wobblier).
- Gen: Stock (random steps), Walk (reflecting random walk, +-0.55 steps), Rails (steps only to +-1).
Sources for bending ideas: circuitbenders.co.uk and the family's BENT guide; nothing copied.

## Measured (tests/dsp_test.cpp, 48 kHz)

See the README. Figures printed by the test: pitch deviation vs DEPTH, modulation-spectrum peakiness (random vs a 3.3 Hz
LFO), LPG cutoff range and vactrol attack / release, generator events per second free and synced, Init level against
bypass, CPU.

## Not modelled / doubtful

- The real circuit's BBD noise, companding-free clock whine and the exact microcontroller statistics are not known to us.
- Every time constant, curve and the "random interval" distribution are our reading of the spec sheet.
- Mono hardware; the stereo handling and WIDTH are ours. No MIDI, as the pedal has none.

## Pass 0.1.1 (2026-12-08): accuracy and the real panel

### Accuracy: spec sheet and FAQ read again against the code

Sources added: the maker's FAQ (`fairfieldcircuitry.com/pages/faq`, read 2026-12-08).
- FAQ: "a bit of white noise when the LPG knob is above Noon ... normal noise from the BBD". **Fixed:** the stock sound now
  carries a BBD noise floor that only exists with LPG above noon (0 at noon, -89 dBFS rms at full, shaped by the gate's
  resting filter; the same noise sample in both channels so a mono input stays mono-identical). Tested. Silence below noon
  is still exactly silent.
- FAQ: Boost and Pad are two jumpers (default Boost on, Pad off); spec sheet: Boost off = -6 dB, Pad on = another -6 dB.
  Four combinations exist; their gains are 0, -6, -6 and -12 dB, so our three INPUT positions (Boost, Flat, Pad = 0 / -6 /
  -12 dB) cover every distinct level. The jumpers' impedance change (Pad divides the input impedance by 10) is not modelled.
- Spec sheet: the clock driver is voltage controlled and the anti-aliasing filter belongs to the same BBD, so its bandwidth
  must follow the clock. **Fixed:** the anti-aliasing cutoff now follows the instantaneous modulated delay, not the base
  delay (the old code used the base).
- RATE / DAMP / DEPTH / LPG / MIX / VOLUME / footswitch / LPG ADJUST / true bypass: re-read, the code does what the sheet
  says (RATE = range of random time intervals, DAMP = integrator slope with the stated RATE x DAMP interaction, DEPTH
  subtle-first, LPG = envelope amount, unity VOLUME at noon, MIX full wet = vibrato).
- Still our reading, no source gives a number (looked at the product page, spec sheet, FAQ): the RATE range, DAMP slew
  times, DEPTH in ms, the BBD stage count, the vactrol time constants, the noise level. Stated as such in the README.
- The footswitch is latching true bypass (no momentary mode on this pedal), so nothing is stored-only.
- Not changed: no MIDI, no presets, no expression input exist on the pedal, so no CC-MAP.md is needed.

### The real panel: differences before the redraw (photo `briefs/Puddlez-ref/top.jpg` against 0.1.0)

1. Proportions: the real box is landscape 1.28 : 1 with a small corner radius (about 12 px at our scale); 0.1.0 was 1.18 : 1 with
   a 26 px radius.
2. Finish: the real face is stone-washed bare aluminium with a fine mottled grain; 0.1.0 was a smooth gradient.
3. Layout: the knobs sit at 13 % and 39 % of the box width and 15 / 48 / 81 % of its height (the right half is empty);
   0.1.0 spread three strips across the box.
4. LED: a separate domed LED right of centre (70 % / 59 %), not stacked on the footswitch.
5. Footswitch: bottom right (86 % / 80 %), large, a flat chrome cap in a dark ring.
6. Lettering: black hand-stamped capitals with uneven baseline and spacing, maker line top right, a model code bottom right;
   0.1.0 had clean tracked type, a large name in the middle and a motif.
7. Jacks: a black DC socket at 28 to 31 % and two chrome sockets at 63 to 70 % and 79 to 88 % on the top edge.
8. Knobs: larger, black, knurled skirt with a spike on the rim at 12 o'clock (kept).
Redone to match: all of the above. Ours in the real spots: "GREASYCRATEZ" where the maker line is, "PUDDLEZ" small under it,
"PDLZ 1208" where the model code is. The ripple motif and the big name left the face (no maker name, logo or product
name anywhere). Font: Barlow Semi Condensed SemiBold with per-letter jitter (the brief suggested Courier Prime Bold, which
is not on this machine and was not downloaded). Q-Links: column A and B follow the two knob columns; column C is the
footswitch alone (the LED is not a control); column D is the outboard strip.


## Pass 0.2.0 (2026-12-14): the 3D face

Skin only. Route of Junkz / Howlz 0.2.0 (handbook references/pedal-3d-process.md): `tools/face_geom.py` (positions, measured
from the reference photo), `tools/face_paint.py` (the flat print: stone-washed aluminium, stamped capitals, the Greasy.wtf mark,
ripples round the LED), `tools/render_pedal.py` (Blender 5.1, writes `tools/chassis/pedal.png` + `anchors.json`), `tools/make_skin.py`
(live pointers from the anchors, LED, footswitch, the control deck). Camera 17 degrees from straight down, 21.5 in, 70 mm lens,
shift_x 0.29. Q-Links.json is byte-identical to 0.1.3.
