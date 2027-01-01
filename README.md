# Puddlez

A random-modulation vibrato / chorus with a low-pass gate, for Akai MPC standalones. A short delay line whose time is
pushed around by **random, non-periodic** voltages (so the pitch wobbles like a worn tape or a drowning chorus, never
like an LFO), followed by a recovery filter that opens with your playing. Modelled on the Shallow Water pedal by
Fairfield Circuitry (a GreasyCratez recreation: our own code, no brand, logo or text of the original anywhere in the
plugin). It adds MPC tempo sync, stereo width, a base-delay knob, input jumpers and a BENT page of circuit bends.

![Puddlez, PEDAL page and options](docs/screenshots/puddlez.png)

- uid `Pdlz`, version 0.2.1, effect (stereo in / stereo out), BENT rev GC-41 (duck-egg board, a rubber boot in the copper).
- Needs MPC OS 3.10.1 or later with External Plugin Support on. On the MPC Sample it runs as Knob FX (see below).

## Controls

The pedal's own: six knobs in two vertical strips and the footswitch.

| Strip | Controls |
|---|---|
| A | RATE, DAMP, DEPTH |
| B | LPG, MIX, VOLUME (parameter 0) |
| C | the footswitch (ENGAGE, true bypass) with its LED |
| D (ours) | DELAY, WIDTH, LPG ADJ, SYNC MPC; the INPUT jumpers BOOST / FLAT / PAD are touch buttons beside it |

- **RATE** how often the random voltage changes: a mean of 6 s (rare) down to 30 ms (nervous). With SYNC on and the MPC
  playing, RATE steps the note values 1/16, 1/8, 1/4, 1/2, 1 bar, 2 bars, 4 bars (the mean time between changes).
- **DAMP** the slope between steps: 2 ms (sudden) to 3 s (so slow it is a chorus, not a pitch change). At high RATE and
  DAMP the quick variations are smoothed away, as on the pedal.
- **DEPTH** the swing of the delay time: 0 to +-9 ms, squared, so the first half of the knob is subtle.
- **LPG** how much of your playing's envelope opens the recovery filter: low is dark and chokes quiet notes, high is
  bright with more sustain (and more bucket noise on the bends). The filter's release is slow and non-linear, like a vactrol.
- **MIX** dry against wet: full wet is a vibrato, with some dry a chorus. **VOLUME** unity at noon (parameter 0).
- **DELAY** (ours) base time of the line, 5 to 40 ms (the pedal's is fixed). **WIDTH** (ours) how far the right
  channel's random modulation differs from the left; 0 is mono-identical. **LPG ADJ** (ours) the trimpot inside the
  pedal: the gate's lowest cutoff, 150 Hz to 1.2 kHz. **INPUT** the BOOST / PAD jumpers: a soft clip on the wet path.

## Pages and Q-Links (MPC Key 61)

Function keys: **PEDAL**, **BENT**. Q-Links are vertical columns of four, read top to bottom:

| Column | Q-Links 13 / 9 / 5 / 1 style | Controls |
|---|---|---|
| A | 13, 9, 5 | RATE, DAMP, DEPTH |
| B | 14, 10, 6 | LPG, MIX, VOLUME |
| C | 3 | ENGAGE (the footswitch, at the bottom of its strip) |
| D | 16, 12, 8, 4 | DELAY, WIDTH, LPG ADJ, SYNC |

BENT: two columns, 13 / 9 / 5 / 1 = Flood, Wander, Undertow, Silt; 14 / 10 / 6 / 2 = Snap, Surge, Gen, BEND.

## BENT (REV GC-41)

All inert while BEND is down (bit-identical to the stock pedal, tested). Flood: the clock crawls, a longer darker delay.
Wander: a finger on the integrator cap, a second slow drift. Undertow: the output fed back into the delay input.
Silt: leaky buckets, hiss that only the open gate lets through. Snap: a sticky vactrol, the gate stays open and closes
slowly. Surge: louder playing makes the water wobblier. Gen: Stock (random steps), Walk (a drunk walk), Rails (steps
only to the extremes).

## Programs (18)

Init, Duck Pond, Warped Tape, Drowning Chorus, Rubber Boot, Slow Lagoon, Wet Cardboard, Pluck Splash, Puddle Jump
(synced), Rainy Day, Seasick, Glass Pond, Mudflat, and five "Bent:" programs (Flooded, Undertow, Silty Water, Sticky
Lamp, Rails).

## MPC Sample (Knob FX)

shortName `PUDDLEZ`. On the MPC Sample there is no screen: these six are the whole pedal; everything else stays at
program 0's value.

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Depth: the swing of the delay time | Damp: the slope between random steps |
| 2 | Rate: how often it changes | LPG: how much your playing opens the filter |
| 3 | Mix | Delay: base time of the line |

Program 0 on the MPC Sample: engaged, a moderate wobble (about 20 cents rms, a change every half second), LPG gentle at
60 %, Sync off (so RATE is a free time and always sweeps), Width 31 %, Input Boost. Nothing waits for a footswitch.

## How it works, and what is measured

See `docs/DESIGN.md` (sources, every "our reading, the manual gives no number"). Measured offline by `tests/dsp_test.cpp`
(48 kHz, 1 kHz test tone, wet only):
- Pitch deviation vs DEPTH (peak / rms, cents): 0 gives 0.2 / 0.2; 20 gives 19.5 / 3.6; 45 gives 99 / 18; 64 gives 207 / 36;
  90 gives 437 / 72; 127 gives 1014 / 145.
- The modulation is not periodic: its spectrum's strongest peak is 1.8 times its neighbourhood, where a 3.3 Hz LFO reads 239.
- LPG cutoff at rest (quiet input) 160 / 460 / 1293 Hz for LPG ADJ 0 / 64 / 127; fully open on loud input 6.5 kHz
  (the delay's anti-aliasing filter and the 9 kHz top). Vactrol: 0 to 90 % in 19 ms; release to 50 / 10 / 1 % in
  387 / 1604 / 3780 ms.
- Random-step interval: 5.5 s mean at RATE 0 (6 s nominal), 31 ms at 127; synced, within 10 % of the note value at 120 bpm.
- MIX 0 and bypass are bit-exact dry; WIDTH 0 gives identical channels; Bend Off is bit-identical with every bend at 70 %.
- Init sits at -0.17 dB against bypass on a plucked saw. Every program renders finite, under full scale and not silent.
  18 random-parameter stress runs of 25 s (bend off / on, every Gen, every Input) stay finite and bounded.

## CPU and memory

About 0.3 % of one PC core with every bend on (PC figure; the MPC is slower and has not been measured). Memory: two delay
lines of 32768 floats = 256 KB per instance, allocated once in the constructor. Nothing is allocated, locked, logged or
read from disk in `process()`; no threads.

## Not implemented / our reading

- No MIDI, expression input or presets: the pedal has none.
- Every time constant and curve is our reading of the spec sheet (it gives no numbers). The real BBD noise and the real
  microcontroller's statistics are not modelled; the "gate" is the low-pass only. The BBD noise floor (above LPG noon, as the
  FAQ says) is our level: -89 dBFS rms at full LPG.
- The pedal is mono; the stereo handling, WIDTH, DELAY, SYNC, LPG ADJ and INPUT are ours.

## Look

0.2.0: the PEDAL page is a 3D picture of the pedal (path-traced in Blender from our own model, art in `tools/`): a
landscape stone-washed aluminium box (1.28 : 1), six black knurled knobs with a pointer in two columns on the left, hand-stamped
capital labels, a frosted duck-egg LED in a ripple motif of ours, one chrome footswitch bottom right. The Greasy.wtf mark
sits where the maker's name is on the real box, "PUDDLEZ" small under it, "PDLZ 1208" where the model code sits. The knob
pointers, the LED (lit while engaged) and the footswitch are live on the picture. The Q-Link columns, names and values sit
on a control deck beside the pedal (WATER, GATE + OUT, FOOT + INPUT, OURS: DELAY, WIDTH, LPG ADJ, SYNC); the three input
jumpers are touch buttons in the third column. No maker logo or name anywhere. The BENT page is unchanged.

## Status

0.1.2 (2026-12-10): skin only: the status LEDs glow when on and stay dark when off, so a footswitch's state reads at a glance (`tools/led_glow.py`). Built and tested offline 2026-12-10 (validator 0 errors / 0 warnings, host_sim PASS, Q-Links unchanged), released on GitHub 2026-12-10; tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10.

0.1.1 released 2026-12-08, tested on the MPC Key 61 (MPC OS 3.10.1.12). Built and tested offline the same day
(python tools/build_all.py: DSP tests, validator 0 errors / 0 warnings, native + arm32 + arm64, host_sim PASS); the
released zips carry the same bytes as the copy on the Key 61. Not tried on an MPC Sample or a 64-bit MPC yet.

## Changes

- 0.2.1 (2027-01-01): the pedal and the control deck lie on a butcher-block desk with wood showing round them. Skin only: sound, parameters, presets and Q-Links are unchanged. Tested on the MPC Key 61.
- 0.2.0 (2026-12-14): new 3D pedal face on the PEDAL page and a control deck for the Q-Links. Skin only: sound, parameters, presets and Q-Links are unchanged. Built and checked offline (validator 0 errors / 0 warnings, host_sim PASS); Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-17.
- 0.1.3 (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
- 0.1.2 (2026-12-10): The status LED now glows when the pedal is on and stays dark when it is off, so the footswitch's
  state reads at a glance on the MPC screen. Skin only: sound, parameters and Q-Links unchanged.
- 0.1.1 (2026-12-08): first release. BBD noise floor above LPG noon (from the maker's FAQ), an anti-aliasing filter
  that follows the modulated delay, and a face drawn from the real pedal's photo.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; Barlow Semi Condensed, Barlow Black Italic and
Sedgwick Ave (OFL) are used for the skin art (licences in tools/fonts).
