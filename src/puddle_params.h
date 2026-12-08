// puddle_params.h - Puddlez parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real pedal has no MIDI, no expression jack and no presets, so there is no CC map. Every knob parameter is
// 0..127 (like the rest of the family); the value text on the screen shows the real unit (ms, Hz, %).

#pragma once

namespace pdp {

enum P
{
    kLevel,                                     // VOLUME knob (pedal strip B, bottom). Parameter 0 is nudged by the host on load.
    // --- pedal face: strip A (RATE, DAMP, DEPTH), strip B (LPG, MIX, VOLUME), strip C (the footswitch) ----------------
    kRate, kDamp, kDepth,                       // strip A: RATE, DAMP, DEPTH
    kLpg, kMix,                                 // strip B: LPG, MIX (VOLUME is parameter 0)
    kEngage,                                    // strip C: the footswitch (true bypass)
    // --- ours, on the outboard column / panel ------------------------------------------------------------------------
    kDelay,                                     // base delay of the bucket brigade (the pedal's is fixed)
    kWidth,                                     // how much the right channel's random modulation differs from the left
    kLpgAdj,                                    // the trimpot inside the pedal: the recovery filter's lowest frequency
    kInput,                                     // the BOOST / PAD jumpers inside the pedal: Boost, Flat, Pad
    kSync,                                      // RATE steps note divisions of the MPC tempo
    // --- BENT page: circuit bends on the k-field board, all inert while Bend is down -------------------------------------
    kBFlood, kBWander, kBUndertow, kBSilt, kBSnap, kBSurge, kBGen, kBend,
    kNumParams
};

}  // namespace pdp
