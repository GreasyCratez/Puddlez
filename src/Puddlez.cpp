// Puddlez.cpp - Puddlez: a k-field random modulator (random-time delay + low-pass gate) insert effect for standalone
// MPCs, modelled on the Shallow Water pedal.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/puddle_engine.h (signal flow in its header), the parameter list in src/puddle_params.h, the
// defaults / settings map / factory programs in src/puddle_map.h (shared with the tests). This file feeds the engine,
// follows the MPC tempo and formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Puddlez never calls the host, never writes its own parameters and starts no
// threads. prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a
// flag and the engine is reset at the start of the next block, on the audio thread. The footswitch LED is drawn by the
// skin straight from the Engage parameter.
//
// MIDI: the MPC gives effects no MIDI and the real pedal has none, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "puddle_engine.h"
#include "puddle_map.h"
#include "puddle_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace pdp;

class Puddlez : public mpc::Plugin
{
public:
    Puddlez() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("level", "Level", kLevel);
        // pedal face
        knob("rate", "Rate", kRate);
        knob("damp", "Damp", kDamp);
        knob("depth", "Depth", kDepth);
        knob("lpg", "LPG", kLpg);
        knob("mix", "Mix", kMix);
        sw("engage", "Engage", kEngage);
        // ours
        knob("delay", "Delay", kDelay);
        knob("width", "Width", kWidth);
        knob("lpgadj", "LPG Adj", kLpgAdj);
        addParam(choiceParam("input", "Input", { "Boost", "Flat", "Pad" }, (int)kDef[kInput]));
        sw("sync", "Sync", kSync);
        // BENT page: circuit bends on the k-field board. Plugin-only; inert while Bend is down.
        knob("b_flood", "Flood", kBFlood);          // finger on the BBD clock crystal: a longer, darker delay
        knob("b_wander", "Wander", kBWander);       // finger on the integrator cap: a slow second drift
        knob("b_undertow", "Undertow", kBUndertow); // output bodged back into the BBD input
        knob("b_silt", "Silt", kBSilt);             // leaky buckets: hiss, which only the open gate lets through
        knob("b_snap", "Snap", kBSnap);             // a sticky vactrol: the gate stays open and closes slowly
        knob("b_surge", "Surge", kBSurge);          // envelope follower wired to the depth: louder = wobblier
        addParam(choiceParam("b_gen", "Gen", { "Stock", "Walk", "Rails" }, 0));   // the random generator's firmware
        addParam(boolParam("b_bend", "Bend", false));                              // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Puddlez: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        pdl::Settings s = toSettings(v);
        // tempo: the MPC's while it plays, else free
        double bpm = 0.0;
        if (s.sync && ctx.transport.playing && ctx.transport.tempoValid) bpm = std::clamp(ctx.transport.bpm, 20.0, 400.0);
        s.bpm = bpm;
        lastBpm_.store((float)bpm, std::memory_order_relaxed);
        engine_.set(s);

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        switch (index)
        {
            case kLevel:
            {
                const float g = pdl::levelGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kRate:
            {
                if (getBool(kSync) && lastBpm_.load(std::memory_order_relaxed) > 0.0f) { out = pdl::divName(pdl::divIndex(v)); return true; }
                const float t = pdl::rateIntervalSec(v);
                if (t < 1.0f) std::snprintf(buf, sizeof buf, "%.0f ms", t * 1000.0f);
                else std::snprintf(buf, sizeof buf, "%.1f s", t);
                out = buf; return true;
            }
            case kDamp:
            {
                const float t = pdl::dampTauSec(v);
                if (t < 1.0f) std::snprintf(buf, sizeof buf, "%.0f ms", t * 1000.0f);
                else std::snprintf(buf, sizeof buf, "%.1f s", t);
                out = buf; return true;
            }
            case kDepth:
                std::snprintf(buf, sizeof buf, "%.1f ms", (double)pdl::depthMs(v)); out = buf; return true;
            case kLpg: case kMix: case kWidth:
                out = pct(v); return true;
            case kDelay:
                std::snprintf(buf, sizeof buf, "%.1f ms", (double)pdl::delayBaseMs(v)); out = buf; return true;
            case kLpgAdj:
                std::snprintf(buf, sizeof buf, "%.0f Hz", (double)pdl::lpgRestHz(v)); out = buf; return true;
            case kBFlood: case kBWander: case kBUndertow: case kBSilt: case kBSnap: case kBSurge:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Puddlez";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('P', 'd', 'l', 'z');   // == "uid" in plugin.json
        i.version = 1030;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    pdl::Engine engine_;
    double fs_ = 48000.0;
    std::atomic<float> lastBpm_{ 0.0f };
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Puddlez)
