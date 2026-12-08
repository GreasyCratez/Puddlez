// puddle_engine.h - Puddlez DSP: a k-field modulator (random modulation of a short bucket-brigade-style delay line,
// followed by an envelope-driven low-pass gate), modelled on the Shallow Water pedal's block diagram.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (per channel):
//   in -> input stage (BOOST / PAD jumpers: soft clip) -> [+ BENT undertow feedback] -> anti-aliasing low-pass (cutoff
//      follows the delay, like a BBD's clock) -> delay line (read with a cubic interpolator at the modulated time)
//      -> [+ BENT silt noise] -> recovery filter = LOW-PASS GATE (2-pole low-pass, cutoff driven by a vactrol model that
//      follows the INPUT's envelope; LPG sets how much envelope reaches it, LPG ADJ the resting cutoff) -> wet
//   out = dry * (1 - mix) + wet * mix, then VOLUME, then the footswitch (crossfaded true bypass).
// Modulation: a pseudo-random generator makes random voltages held for random times (RATE = the mean time), which pass
// through two cascaded one-pole integrators (DAMP = their slope) and scale the delay swing (DEPTH). The right channel
// runs a second generator; WIDTH crossfades the two (0 = mono-identical).
// BENT: six bends + a generator switch, all gated by the Bend master. They use their own random generators, so the stock
// path is bit-identical while Bend is Off (and with Bend on and every bend at zero).
//
// Realtime: nothing is allocated in process(); buffers are sized once in the constructor. Per-block (16 samples)
// control work: one log10, one pow, two tan.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace pdl {

constexpr float kPi = 3.14159265358979f;
constexpr int kMaxDelay = 32768;      // samples per channel (power of two): 0.68 s at 48 kHz
constexpr int kBlk = 16;              // control-rate step

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }
inline float levelGain(float v) { v = clamp127(v); return v <= 64.0f ? std::pow(v / 64.0f, 1.6f) : 1.0f + (v - 64.0f) / 63.0f; }

// --- parameter maps (shared by the plugin's value text and the tests) -------------------------------------------------
inline float rateIntervalSec(float r) { return 6.0f * std::pow(0.005f, clamp127(r) / 127.0f); }        // 6 s .. 30 ms (mean)
inline float dampTauSec(float d) { return 0.002f * std::pow(1500.0f, clamp127(d) / 127.0f); }          // 2 ms .. 3 s
inline float depthMs(float d) { const float x = clamp127(d) / 127.0f; return 9.0f * x * x; }           // +- ms of swing
inline float delayBaseMs(float d) { return 5.0f * std::pow(8.0f, clamp127(d) / 127.0f); }              // 5 .. 40 ms
inline float lpgRestHz(float a) { return 150.0f * std::pow(8.0f, clamp127(a) / 127.0f); }              // 150 .. 1200 Hz
constexpr int kNumDiv = 7;
constexpr float kDivBeats[kNumDiv] = { 0.25f, 0.5f, 1.0f, 2.0f, 4.0f, 8.0f, 16.0f };
inline const char* divName(int i) { static const char* n[kNumDiv] = { "1/16", "1/8", "1/4", "1/2", "1 bar", "2 bars", "4 bars" }; return n[i]; }
inline int divIndex(float r) { return std::min(kNumDiv - 1, (int)(clamp127(r) / 127.0f * kNumDiv)); }
constexpr float kInputGain[3] = { 1.6f, 0.8f, 0.4f };    // Boost, Flat, Pad

struct Settings
{
    float level = 64, rate = 64, damp = 40, depth = 50, lpg = 76, mix = 76;
    bool engage = true;
    float delay = 64, width = 40, lpgAdj = 64;
    int input = 0;
    bool sync = false;
    double bpm = 0.0;               // > 0 while a tempo is known
    bool bend = false;
    float bFlood = 0, bWander = 0, bUndertow = 0, bSilt = 0, bSnap = 0, bSurge = 0;
    int bGen = 0;                   // 0 stock random, 1 walk, 2 rails
};

class Engine
{
public:
    Engine() { buf_[0].assign(kMaxDelay, 0.0f); buf_[1].assign(kMaxDelay, 0.0f); prepare(48000.0f); }

    // Only sets the sample rate: no allocation (the plugin calls this on the audio thread).
    void prepare(float fs)
    {
        fs_ = fs < 8000.0f ? 8000.0f : fs;
        cS_ = 1.0f - std::exp(-1.0f / (0.02f * fs_));
        cBase_ = 1.0f - std::exp(-1.0f / (0.06f * fs_));
        cEng_ = 1.0f - std::exp(-1.0f / (0.004f * fs_));
        cEnvA_ = 1.0f - std::exp(-1.0f / (0.002f * fs_));
        cEnvR_ = 1.0f - std::exp(-1.0f / (0.04f * fs_));
        dt_ = (float)kBlk / fs_;
        reset();
    }

    void reset()
    {
        for (auto& b : buf_) std::fill(b.begin(), b.end(), 0.0f);
        wpos_ = 0;
        for (int c = 0; c < 2; ++c) { pre_[c] = Svf(); lpg_[c] = Svf(); wetPrev_[c] = 0.0f; }
        gA_ = Gen(0x1234567u); gB_ = Gen(0x9E3779B9u); wan_ = Gen(0x7F4A7C15u); noiseS_ = 0xC0FFEE11u; stockS_ = 0x2545F491u;
        env_ = 0.0f; v_ = 0.0f; hz_ = 400.0f; envN_ = 0.0f;
        engF_ = tgtEngage_; first_ = true; blkLeft_ = 0; events_ = 0;
    }

    void set(const Settings& s)
    {
        s_ = s;
        tgtEngage_ = s.engage ? 1.0f : 0.0f;
        tgtLvl_ = levelGain(s.level);
        tgtMix_ = clamp127(s.mix) / 127.0f;
        tgtDepth_ = depthMs(s.depth);
        tgtBase_ = delayBaseMs(s.delay);
        tgtWidth_ = clamp127(s.width) / 127.0f;
        if (first_)
        {
            lvl_ = tgtLvl_; mix_ = tgtMix_; depth_ = tgtDepth_; base_ = tgtBase_; width_ = tgtWidth_; engF_ = tgtEngage_;
            first_ = false;
        }
    }

    // Test / screen readouts
    float lpgHz() const { return hz_; }
    float vactrol() const { return v_; }
    float envNorm() const { return envN_; }
    long events() const { return events_; }
    float modValueL() const { return modL_; }
    float delayMsL() const { return delayMsL_; }
    float intervalSec() const { return curInterval_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kBlk, n - i);
            controlStep(inL + i, inR + i, m);
            for (int k = 0; k < m; ++k) sample(inL[i + k], inR[i + k], outL[i + k], outR[i + k]);
            i += m;
        }
    }

private:
    struct Svf
    {
        float ic1 = 0.0f, ic2 = 0.0f;
        inline float lp(float x, float a1, float a2, float a3)
        {
            const float v3 = x - ic2;
            const float v1 = a1 * ic1 + a2 * v3;
            const float v2 = ic2 + a2 * ic1 + a3 * v3;
            ic1 = 2.0f * v1 - ic1;
            ic2 = 2.0f * v2 - ic2;
            return v2;
        }
        void flush() { if (std::fabs(ic1) < 1e-18f) ic1 = 0.0f; if (std::fabs(ic2) < 1e-18f) ic2 = 0.0f; }
    };
    struct Coef { float a1 = 0.0f, a2 = 0.0f, a3 = 0.0f; };
    static Coef coefFor(float hz, float fs, float k)
    {
        const float g = std::tan(kPi * std::min(hz, 0.47f * fs) / fs);
        Coef c; c.a1 = 1.0f / (1.0f + g * (g + k)); c.a2 = g * c.a1; c.a3 = g * c.a2;
        return c;
    }
    // random voltages held for random times, through two one-pole integrators
    struct Gen
    {
        uint32_t s = 1; float tgt = 0, p1 = 0, p2 = 0, walk = 0; int cnt = 1;
        explicit Gen(uint32_t seed = 1) : s(seed ? seed : 1) {}
        float rnd() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s >> 8) * (1.0f / 16777216.0f); }
        void event(float meanSamples, int src)
        {
            const float u = rnd();
            cnt = std::max(8, (int)(meanSamples * (0.25f + 1.5f * rnd())));
            if (src == 1)
            {
                walk += (2.0f * u - 1.0f) * 0.55f;
                if (walk > 1.0f) walk = 2.0f - walk;
                if (walk < -1.0f) walk = -2.0f - walk;
                walk = std::clamp(walk, -1.0f, 1.0f);
                tgt = walk;
            }
            else if (src == 2) tgt = u < 0.5f ? -1.0f : 1.0f;
            else tgt = 2.0f * u - 1.0f;
        }
        inline float step(float meanSamples, int src, float a1, float a2, long& ev)
        {
            if (--cnt <= 0) { event(meanSamples, src); ++ev; }
            p1 += a1 * (tgt - p1);
            p2 += a2 * (p1 - p2);
            return p2;
        }
    };

    static inline float readH(const float* b, int w, float delay)
    {
        const int i = (int)delay;
        const float t = delay - (float)i;
        const int m = kMaxDelay - 1;
        const float p0 = b[(w - i + 1) & m], p1 = b[(w - i) & m], p2 = b[(w - i - 1) & m], p3 = b[(w - i - 2) & m];
        const float c1 = 0.5f * (p2 - p0), c2 = p0 - 2.5f * p1 + 2.0f * p2 - 0.5f * p3, c3 = 0.5f * (p3 - p0) + 1.5f * (p1 - p2);
        return ((c3 * t + c2) * t + c1) * t + p1;
    }

    void controlStep(const float* l, const float* r, int m)
    {
        // envelope of the input (mono sum), peak follower
        for (int k = 0; k < m; ++k)
        {
            const float a = std::fabs(0.5f * (l[k] + r[k]));
            env_ += (a > env_ ? cEnvA_ : cEnvR_) * (a - env_);
        }
        if (!(env_ < 1e6f)) env_ = 0.0f;
        const float db = 20.0f * std::log10(env_ + 1e-5f);
        envN_ = std::clamp((db + 55.0f) / 45.0f, 0.0f, 1.0f);

        const bool bd = s_.bend;
        const float snap = bd ? clamp127(s_.bSnap) / 127.0f : 0.0f;
        // vactrol: fast attack, release slower the lower the light (non-linear), stretched by SNAP
        const float lpgAmt = clamp127(s_.lpg) / 127.0f;
        float tgt = std::clamp(lpgAmt * 1.6f * envN_, 0.0f, 1.0f);
        if (tgt > v_) v_ += (dt_ / (0.008f + dt_)) * (tgt - v_);
        else
        {
            const float tauRel = (0.08f + 0.9f * (1.0f - v_)) * (1.0f + 7.0f * snap);
            v_ += (dt_ / (tauRel + dt_)) * (tgt - v_);
        }
        const float vEff = std::max(v_, 0.3f * snap);
        const float fRest = lpgRestHz(s_.lpgAdj);
        const float fMax = std::min(9000.0f, 0.45f * fs_);
        hz_ = fRest * std::pow(fMax / fRest, vEff);
        cLpg_ = coefFor(hz_, fs_, 1.3f);
        // anti-aliasing filter follows the (flooded) base delay, like a BBD's clock
        const float flood = bd ? clamp127(s_.bFlood) / 127.0f : 0.0f;
        baseEff_ = base_ * (1.0f + 2.0f * flood);
        const float fPre = std::clamp(96.0f / (std::max(delayMsL_, 1.0f) * 0.001f), 1500.0f, std::min(12000.0f, 0.45f * fs_));
        cPre_ = coefFor(fPre, fs_, 1.4142f);

        // stock BBD noise: the maker's FAQ calls the white noise audible with LPG above noon normal
        lpgNoise_ = 0.0004f * std::max(0.0f, 2.0f * lpgAmt - 1.0f);

        // generator timing
        double T;
        if (s_.sync && s_.bpm > 0.0) T = (double)kDivBeats[divIndex(s_.rate)] * 60.0 / s_.bpm;
        else T = rateIntervalSec(s_.rate);
        curInterval_ = (float)T;
        meanSamples_ = (float)(T * fs_);
        const float tau = dampTauSec(s_.damp) / 1.5f;
        a1_ = 1.0f - std::exp(-1.0f / (tau * fs_));
        a2_ = a1_;
        gen_ = (s_.bend ? s_.bGen : 0);
        if (gen_ < 0 || gen_ > 2) gen_ = 0;
        const float wanTau = 0.6f;
        aWan_ = 1.0f - std::exp(-1.0f / (wanTau * fs_));
        for (int c = 0; c < 2; ++c) { pre_[c].flush(); lpg_[c].flush(); }
        if (std::fabs(wetPrev_[0]) < 1e-18f) wetPrev_[0] = 0.0f;
        if (std::fabs(wetPrev_[1]) < 1e-18f) wetPrev_[1] = 0.0f;
    }

    inline void sample(float inL, float inR, float& outL, float& outR)
    {
        // smoothing
        depth_ += cS_ * (tgtDepth_ - depth_);
        base_ += cBase_ * (tgtBase_ - base_);
        width_ += cS_ * (tgtWidth_ - width_);
        lvl_ += cS_ * (tgtLvl_ - lvl_); if (std::fabs(tgtLvl_ - lvl_) < 1e-6f) lvl_ = tgtLvl_;
        mix_ += cS_ * (tgtMix_ - mix_); if (std::fabs(tgtMix_ - mix_) < 1e-6f) mix_ = tgtMix_;
        engF_ += cEng_ * (tgtEngage_ - engF_); if (std::fabs(tgtEngage_ - engF_) < 1e-5f) engF_ = tgtEngage_;

        const float mA = gA_.step(meanSamples_, gen_, a1_, a2_, events_);
        long dummy = 0;
        const float mB = gB_.step(meanSamples_, gen_, a1_, a2_, dummy);
        const float mL = mA, mR = mA + width_ * (mB - mA);
        modL_ = mL;

        const bool bd = s_.bend;
        float swing = std::min(depth_, 0.85f * baseEff_);
        float wanderMs = 0.0f, fb = 0.0f, silt = 0.0f;
        if (bd)
        {
            const float surge = clamp127(s_.bSurge) / 127.0f;
            swing = std::min(depth_ + surge * 8.0f * envN_, 0.85f * baseEff_ + 8.0f * surge);
            const float w = clamp127(s_.bWander) / 127.0f;
            const float wv = wan_.step(0.7f * fs_, 1, aWan_, aWan_, dummy);
            wanderMs = 6.0f * w * wv;
            fb = 0.82f * clamp127(s_.bUndertow) / 127.0f;
            silt = 0.05f * clamp127(s_.bSilt) / 127.0f;
        }
        float dMsL = baseEff_ + swing * mL + wanderMs;
        float dMsR = baseEff_ + swing * mR + wanderMs;
        const float lim = (float)(kMaxDelay - 8) * 1000.0f / fs_;
        dMsL = std::clamp(dMsL, 0.8f, lim);
        dMsR = std::clamp(dMsR, 0.8f, lim);
        delayMsL_ = dMsL;
        const float dsL = dMsL * 0.001f * fs_, dsR = dMsR * 0.001f * fs_;

        float noise = 0.0f;
        if (bd && silt > 0.0f)
        {
            noiseS_ ^= noiseS_ << 13; noiseS_ ^= noiseS_ >> 17; noiseS_ ^= noiseS_ << 5;
            noise = silt * ((float)(noiseS_ >> 8) * (1.0f / 8388608.0f) - 1.0f);
        }

        float stockNoise = 0.0f;
        if (lpgNoise_ > 0.0f)
        {
            stockS_ ^= stockS_ << 13; stockS_ ^= stockS_ >> 17; stockS_ ^= stockS_ << 5;
            stockNoise = lpgNoise_ * ((float)(stockS_ >> 8) * (1.0f / 8388608.0f) - 1.0f);   // same sample both channels: mono stays identical
        }

        const float g = kInputGain[std::clamp(s_.input, 0, 2)];
        float dry[2] = { inL, inR }, wet[2], out[2];
        const float ds[2] = { dsL, dsR };
        for (int c = 0; c < 2; ++c)
        {
            float u = dry[c] * g;
            float x = u / std::sqrt(1.0f + u * u) / g;
            if (fb > 0.0f) x += fb * wetPrev_[c];
            x = pre_[c].lp(x, cPre_.a1, cPre_.a2, cPre_.a3);
            buf_[c][(size_t)wpos_] = x;
            float y = readH(buf_[c].data(), wpos_, ds[c]);
            y += stockNoise;
            if (noise != 0.0f) y += noise;
            y = lpg_[c].lp(y, cLpg_.a1, cLpg_.a2, cLpg_.a3);
            const float yc = y / (1.0f + std::fabs(y));      // keeps a fed-back loop bounded
            wetPrev_[c] = fb > 0.0f ? yc * 1.0f : 0.0f;
            wet[c] = y;
        }
        wpos_ = (wpos_ + 1) & (kMaxDelay - 1);

        const float wetMk = 1.0f + kWetMakeup * 4.0f * mix_ * (1.0f - mix_);   // chorus-region makeup: the comb costs level
        for (int c = 0; c < 2; ++c)
        {
            if (engF_ <= 0.0f) { out[c] = dry[c]; continue; }
            float y = dry[c] * (1.0f - mix_) + wet[c] * wetMk * mix_;
            y *= lvl_;
            out[c] = engF_ >= 1.0f ? y : dry[c] * (1.0f - engF_) + y * engF_;
        }
        outL = out[0]; outR = out[1];
    }

public:
    static constexpr float kWetMakeup = 0.5f;   // tuned by the level test (see tests/dsp_test.cpp)

private:
    float fs_ = 48000.0f, cS_ = 0, cBase_ = 0, cEng_ = 0, cEnvA_ = 0, cEnvR_ = 0, dt_ = 0;
    Settings s_;
    std::vector<float> buf_[2];
    int wpos_ = 0;
    Svf pre_[2], lpg_[2];
    Coef cPre_, cLpg_;
    float wetPrev_[2] = { 0, 0 };
    Gen gA_, gB_, wan_;
    uint32_t noiseS_ = 1, stockS_ = 0x2545F491u;
    float lpgNoise_ = 0.0f;
    float env_ = 0, envN_ = 0, v_ = 0, hz_ = 400;
    float lvl_ = 1, mix_ = 0.5f, depth_ = 1, base_ = 14, width_ = 0, engF_ = 1;
    float tgtLvl_ = 1, tgtMix_ = 0.5f, tgtDepth_ = 1, tgtBase_ = 14, tgtWidth_ = 0, tgtEngage_ = 1;
    float baseEff_ = 14, meanSamples_ = 24000, a1_ = 0.01f, a2_ = 0.01f, aWan_ = 0.0f, curInterval_ = 1.0f;
    int gen_ = 0, blkLeft_ = 0;
    bool first_ = true;
    long events_ = 0;
    float modL_ = 0, delayMsL_ = 14;
};

}  // namespace pdl
