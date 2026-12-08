// puddle_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "puddle_engine.h"
#include "puddle_params.h"

#include <cmath>
#include <initializer_list>

namespace pdp {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    64,                       // Level (VOLUME): unity
    60, 40, 50,               // Rate, Damp, Depth
    76, 76,                   // LPG, Mix
    1,                        // Engage on
    64, 40, 64, 0, 0,         // Delay, Width, LPG Adj, Input (Boost), Sync off
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline pdl::Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    pdl::Settings s;
    s.level = v[kLevel]; s.rate = v[kRate]; s.damp = v[kDamp]; s.depth = v[kDepth]; s.lpg = v[kLpg]; s.mix = v[kMix];
    s.engage = b(kEngage);
    s.delay = v[kDelay]; s.width = v[kWidth]; s.lpgAdj = v[kLpgAdj];
    s.input = std::clamp(i(kInput), 0, 2);
    s.sync = b(kSync);
    s.bend = b(kBend);
    s.bFlood = v[kBFlood]; s.bWander = v[kBWander]; s.bUndertow = v[kBUndertow]; s.bSilt = v[kBSilt];
    s.bSnap = v[kBSnap]; s.bSurge = v[kBSurge];
    s.bGen = std::clamp(i(kBGen), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different part of the pedal. The last five carry bends.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Duck Pond", { { kRate, 50 }, { kDamp, 60 }, { kDepth, 30 }, { kMix, 64 }, { kLpg, 90 } } },
        { "Warped Tape", { { kRate, 40 }, { kDamp, 70 }, { kDepth, 80 }, { kMix, 127 }, { kDelay, 90 }, { kLpg, 100 } } },
        { "Drowning Chorus", { { kRate, 80 }, { kDamp, 100 }, { kDepth, 70 }, { kMix, 64 }, { kWidth, 100 }, { kDelay, 80 } } },
        { "Rubber Boot", { { kRate, 110 }, { kDamp, 10 }, { kDepth, 40 }, { kMix, 127 }, { kLpg, 90 } } },
        { "Slow Lagoon", { { kRate, 10 }, { kDamp, 110 }, { kDepth, 100 }, { kMix, 70 }, { kDelay, 100 }, { kWidth, 90 } } },
        { "Wet Cardboard", { { kRate, 55 }, { kDamp, 40 }, { kDepth, 50 }, { kMix, 127 }, { kLpg, 20 }, { kLpgAdj, 30 } } },
        { "Pluck Splash", { { kRate, 30 }, { kDamp, 25 }, { kDepth, 25 }, { kMix, 110 }, { kLpg, 110 }, { kLpgAdj, 20 } } },
        { "Puddle Jump", { { kSync, 1 }, { kRate, 40 }, { kDamp, 20 }, { kDepth, 90 }, { kMix, 100 }, { kLpg, 100 } } },
        { "Rainy Day", { { kRate, 90 }, { kDamp, 30 }, { kDepth, 20 }, { kMix, 80 }, { kWidth, 110 } } },
        { "Seasick", { { kRate, 25 }, { kDamp, 80 }, { kDepth, 120 }, { kMix, 90 }, { kDelay, 110 } } },
        { "Glass Pond", { { kLpg, 127 }, { kLpgAdj, 127 }, { kDepth, 15 }, { kMix, 60 }, { kInput, 1 } } },
        { "Mudflat", { { kDelay, 120 }, { kDepth, 90 }, { kDamp, 90 }, { kLpg, 40 }, { kMix, 90 } } },
        { "Bent: Flooded", { { kBend, 1 }, { kBFlood, 90 }, { kBWander, 40 }, { kMix, 90 }, { kDepth, 60 } } },
        { "Bent: Undertow", { { kBend, 1 }, { kBUndertow, 80 }, { kDelay, 30 }, { kMix, 80 }, { kLevel, 50 } } },
        { "Bent: Silty Water", { { kBend, 1 }, { kBSilt, 90 }, { kBSnap, 60 }, { kLpg, 100 }, { kMix, 100 } } },
        { "Bent: Sticky Lamp", { { kBend, 1 }, { kBSnap, 100 }, { kBSurge, 60 }, { kLpg, 100 }, { kMix, 90 } } },
        { "Bent: Rails", { { kBend, 1 }, { kBGen, 2 }, { kBSurge, 80 }, { kBWander, 50 }, { kDepth, 50 }, { kMix, 100 } } },
    };
    return p;
}

}  // namespace pdp
