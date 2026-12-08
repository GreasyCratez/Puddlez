// DSP tests for src/puddle_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
//
// Measures the core effect (pitch deviation vs DEPTH, non-periodic modulation, the low-pass gate's cutoff range and
// release time, generator timing free and synced), checks bypass / Mix 0 bit-exactness, mono compatibility and Bend
// Off, level-matches Init against bypass, renders every factory program and stresses every mode with random parameters.
#include "puddle_map.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <vector>

using namespace pdl;
using pdp::kDef;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    Engine e;
    std::vector<float> L, R;
    Run() { e.prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const std::function<Settings(int)>& g)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) a[k] = f(i + k);
            e.set(g(i));
            e.process(a.data(), a.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    void feed(int n, const std::function<float(int)>& f, const Settings& s) { feed(n, f, [&](int) { return s; }); }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = from; i < to && i < (int)L.size(); ++i) { s += (double)L[i] * L[i] + (double)R[i] * R[i]; c += 2; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    bool finite(float lim) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static Settings base()
{
    Settings s = pdp::toSettings(kDef);
    s.mix = 127;     // wet only: the measurement sees the effect alone
    s.width = 0;
    return s;
}

static std::function<float(int)> sine(float hz, float amp) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static float noiseAt(int i) { uint32_t x = (uint32_t)i * 2654435761u; x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; return (float)(x & 0xFFFF) / 32768.0f - 1.0f; }

// a plucked saw: four notes a second, each decaying
static std::function<float(int)> pluck(float amp = 0.45f)
{
    return [=](int i) {
        static const float notes[4] = { 110.0f, 146.83f, 196.0f, 130.81f };
        const int per = (int)FS / 2;
        const int n = i / per;
        const float t = (float)(i % per) / FS;
        const float f = notes[n & 3];
        float ph = std::fmod(f * t, 1.0f);
        return amp * (2.0f * ph - 1.0f) * std::exp(-t * 5.0f);
    };
}

// instantaneous frequency deviation of a 1 kHz tone, in cents, decimated to 200 Hz
static std::vector<float> centsTrace(const std::vector<float>& x, float f0, int skipS)
{
    std::vector<float> out;
    double lr = 0, li = 0, lr2 = 0, li2 = 0;
    const double a = 1.0 - std::exp(-2.0 * 3.14159265 * 200.0 / FS);
    double prev = 0; bool have = false;
    double acc = 0; int cnt = 0;
    const int dec = (int)FS / 200;
    for (size_t n = 0; n < x.size(); ++n)
    {
        const double ph = -2.0 * 3.14159265358979 * f0 * (double)n / FS;
        const double re = x[n] * std::cos(ph), im = x[n] * std::sin(ph);
        lr += a * (re - lr); li += a * (im - li);
        lr2 += a * (lr - lr2); li2 += a * (li - li2);
        const double p = std::atan2(li2, lr2);
        if (have)
        {
            double d = p - prev;
            while (d > 3.14159265) d -= 6.2831853;
            while (d < -3.14159265) d += 6.2831853;
            const double dev = d * FS / 6.2831853;           // Hz
            if ((int)n > skipS)
            {
                acc += 1200.0 * std::log2(1.0 + dev / f0);
                if (++cnt == dec) { out.push_back((float)(acc / dec)); acc = 0; cnt = 0; }
            }
        }
        prev = p; have = true;
    }
    return out;
}

// peak of the modulation spectrum against its local neighbourhood (Welch, 5 s segments, 0.2 .. 20 Hz)
static double peakiness(const std::vector<float>& c)
{
    const int seg = 1000, nseg = (int)c.size() / seg;
    std::vector<double> pw(101, 0.0);
    for (int s = 0; s < nseg; ++s)
        for (int k = 1; k <= 100; ++k)
        {
            double re = 0, im = 0;
            for (int n = 0; n < seg; ++n)
            {
                const double w = 0.5 - 0.5 * std::cos(6.2831853 * n / seg);
                const double ph = 6.2831853 * k * n / seg;
                re += w * c[(size_t)s * seg + n] * std::cos(ph); im -= w * c[(size_t)s * seg + n] * std::sin(ph);
            }
            pw[k] += re * re + im * im;
        }
    double best = 0;
    for (int k = 2; k <= 99; ++k)
    {
        double loc = 0; int cnt = 0;
        for (int j = std::max(1, k - 6); j <= std::min(100, k + 6); ++j) if (std::abs(j - k) > 1) { loc += pw[j]; ++cnt; }
        best = std::max(best, pw[k] / (loc / cnt));
    }
    return best;
}

static bool same(const Run& a, const Run& b)
{
    for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != b.L[i] || a.R[i] != b.R[i]) return false;
    return true;
}

int main()
{
    std::printf("== Puddlez DSP tests (fs %.0f)\n", FS);

    // ---- 1. pitch deviation vs DEPTH --------------------------------------------------------------------------------
    {
        std::printf("-- pitch deviation of a 1 kHz tone (wet only, RATE 90, DAMP 40, LPG open), 40 s\n");
        double prevPeak = -1, prevRms = -1;
        const float depths[] = { 0, 20, 45, 64, 90, 127 };
        for (float d : depths)
        {
            Settings s = base(); s.rate = 90; s.damp = 40; s.depth = d; s.lpg = 127; s.lpgAdj = 127;
            Run r; r.feed((int)(40 * FS), sine(1000.0f, 0.3f), s);
            const std::vector<float> c = centsTrace(r.L, 1000.0f, (int)(2 * FS));
            double pk = 0, ms = 0;
            for (float v : c) { pk = std::max(pk, (double)std::fabs(v)); ms += (double)v * v; }
            const double rm = std::sqrt(ms / c.size());
            std::printf("   Depth %3.0f (%.2f ms): peak %7.1f cents, rms %6.1f cents\n", d, depthMs(d), pk, rm);
            if (d == 0) CHECK(pk < 1.0, "depth 0 must not bend the pitch (%.2f)", pk);
            else { CHECK(pk > prevPeak && rm > prevRms, "pitch deviation must grow with Depth"); }
            prevPeak = pk; prevRms = rm;
        }
    }

    // ---- 2. the modulation is not periodic ------------------------------------------------------------------------
    {
        Settings s = base(); s.rate = 100; s.damp = 30; s.depth = 64; s.lpg = 127; s.lpgAdj = 127;
        Run r; r.feed((int)(62 * FS), sine(1000.0f, 0.3f), s);
        const std::vector<float> c = centsTrace(r.L, 1000.0f, (int)(2 * FS));
        std::vector<float> lfo(c.size());
        for (size_t i = 0; i < lfo.size(); ++i) lfo[i] = 40.0f * std::sin(6.2831853f * 3.3f * (float)i / 200.0f);
        const double pr = peakiness(c), pl = peakiness(lfo);
        std::printf("-- modulation spectrum: peak / neighbourhood %.1f (a 3.3 Hz LFO reads %.0f)\n", pr, pl);
        CHECK(pr < 10.0, "modulation should have no single spectral peak (%.1f)", pr);
        CHECK(pl > 50.0, "the metric must catch a periodic LFO (%.1f)", pl);
    }

    // ---- 3. low-pass gate: cutoff range and release ---------------------------------------------------------------
    {
        auto gainDb = [&](float hz, float amp, float adj, float lpg) {
            Settings s = base(); s.depth = 0; s.lpg = lpg; s.lpgAdj = adj;
            Run r; r.feed((int)(0.5 * FS), sine(hz, amp), s);
            double e = 0; const int a = (int)(0.3 * FS), b = (int)(0.5 * FS);
            for (int i = a; i < b; ++i) e += (double)r.L[i] * r.L[i];
            return 10.0 * std::log10(e / (b - a) / (0.5 * amp * amp) + 1e-20);
        };
        auto cutoff = [&](float amp, float adj, float lpg) {
            const double ref = gainDb(60.0f, amp, adj, lpg);
            double f0 = 60, g0 = 0;
            for (double f = 80; f < 12000; f *= 1.08)
            {
                const double g = gainDb((float)f, amp, adj, lpg) - ref;
                if (g < -3.0) return f0 + (f - f0) * (-3.0 - g0) / (g - g0);
                f0 = f; g0 = g;
            }
            return 12000.0;
        };
        const double r0 = cutoff(1e-4f, 0, 60), r1 = cutoff(1e-4f, 64, 60), r2 = cutoff(1e-4f, 127, 60);
        const double open = cutoff(0.5f, 64, 127);
        std::printf("-- LPG cutoff at rest (quiet input, LPG ADJ 0 / 64 / 127): %.0f / %.0f / %.0f Hz; open (loud input, LPG 100 %%): %.0f Hz\n",
                    r0, r1, r2, open);
        CHECK(r0 > 120 && r0 < 190 && r2 > 950 && r2 < 1450 && r0 < r1 && r1 < r2, "LPG ADJ range off");
        CHECK(open > 4000, "the open gate should pass the highs (%.0f)", open);
        // release and attack from the vactrol model
        Settings s = base(); s.depth = 0; s.lpg = 127; s.lpgAdj = 64;
        Engine e; e.prepare(FS); e.set(s);
        std::vector<float> in(16), oa(16), ob(16);
        double t = 0, tUp = -1, tDn5 = -1, tDn1 = -1, tDn01 = -1; float fRest = lpgRestHz(64);
        for (int blk = 0; blk < (int)(5.0 * FS / 16); ++blk)
        {
            const bool on = t < 0.3;
            for (int k = 0; k < 16; ++k) in[k] = on ? 0.5f * noiseAt(blk * 16 + k) : 0.0f;
            e.process(in.data(), in.data(), oa.data(), ob.data(), 16);
            t += 16.0 / FS;
            const float v = e.vactrol();
            if (tUp < 0 && v > 0.9f) tUp = t;
            if (!on)
            {
                if (tDn5 < 0 && v < 0.5f) tDn5 = t - 0.3;
                if (tDn1 < 0 && v < 0.1f) tDn1 = t - 0.3;
                if (tDn01 < 0 && v < 0.01f) tDn01 = t - 0.3;
            }
        }
        std::printf("-- vactrol: 0 -> 90 %% in %.0f ms; release to 50 %% / 10 %% / 1 %%: %.0f / %.0f / %.0f ms (cutoff then %.0f Hz -> rest %.0f Hz)\n",
                    tUp * 1000, tDn5 * 1000, tDn1 * 1000, tDn01 * 1000, (double)fRest * std::pow(std::min(9000.0f, 0.45f * FS) / fRest, 0.5), (double)fRest);
        CHECK(tUp > 0 && tUp < 0.04, "attack too slow");
        CHECK(tDn1 > 0.25, "release should be slow (%.3f)", tDn1);
        CHECK(tDn01 > 1.8 * tDn5, "release should be non-linear (a long tail)");
    }

    // ---- 3b. stock BBD noise appears only with LPG above noon (the maker's FAQ) --------------------------------------------
    {
        double rm[3];
        int k = 0;
        for (float lpg : { 60.0f, 100.0f, 127.0f })
        {
            Settings s = base(); s.lpg = lpg;
            Run r; r.feed((int)(2 * FS), [](int) { return 0.0f; }, s);
            rm[k++] = r.rms((int)FS, (int)(2 * FS));
        }
        std::printf("-- stock BBD noise, silent input, LPG 60 / 100 / 127: %.1f / %.1f / %.1f dBFS rms (none below noon)\n",
                    rm[0] > 0 ? 20 * std::log10(rm[0]) : -200.0, 20 * std::log10(rm[1] + 1e-12), 20 * std::log10(rm[2] + 1e-12));
        CHECK(rm[0] == 0.0 && rm[1] > 0.0 && rm[2] > rm[1] && rm[2] < 0.001, "stock noise should grow with LPG above noon and stay below -60 dBFS");
    }

    // ---- 4. generator timing: free and synced ---------------------------------------------------------------------
    {
        auto count = [&](float rate, bool sync, double bpm, double secs) {
            Settings s = base(); s.rate = rate; s.sync = sync; s.bpm = bpm;
            Run r; r.feed((int)(secs * FS), [](int) { return 0.0f; }, s);
            return (double)r.e.events() / secs;
        };
        const double slow = count(0, false, 0, 240), fast = count(127, false, 0, 20);
        std::printf("-- RATE free: %.3f events/s at 0 (mean %.1f s), %.1f events/s at 127 (mean %.0f ms)\n", slow, 1.0 / slow, fast, 1000.0 / fast);
        CHECK(std::fabs(1.0 / slow - 6.0) < 1.2, "slowest mean interval should be ~6 s");
        CHECK(std::fabs(1.0 / fast - 0.030) < 0.004, "fastest mean interval should be ~30 ms");
        for (int di = 0; di < kNumDiv; ++di)
        {
            const float rate = (float)(((double)di + 0.5) / kNumDiv * 127.0);
            const double want = 120.0 / (kDivBeats[di] * 60.0);   // events/s at 120 bpm
            const double got = count(rate, true, 120.0, std::max(60.0, 40.0 / want));
            std::printf("   synced %-6s at 120 bpm: %.3f events/s (mean interval %.3f s, expected %.3f s)\n", divName(di), got, 1.0 / got, 1.0 / want);
            CHECK(std::fabs(got / want - 1.0) < 0.15, "synced mean interval off for %s", divName(di));
        }
    }

    // ---- 5. bypass, Mix 0, mono compatibility, Bend Off -------------------------------------------------------------
    {
        Settings s = pdp::toSettings(kDef); s.mix = 0;
        Run a; a.feed((int)(2 * FS), pluck(), s);
        bool ok = true; for (int i = 0; i < (int)(2 * FS); ++i) { const float x = pluck()(i); if (a.L[i] != x || a.R[i] != x) ok = false; }
        CHECK(ok, "Mix 0 at unity Level must be bit-exact dry");
        s = pdp::toSettings(kDef); s.engage = false;
        Run b; b.feed((int)(2 * FS), pluck(), s);
        ok = true; for (int i = 0; i < (int)(2 * FS); ++i) { const float x = pluck()(i); if (b.L[i] != x || b.R[i] != x) ok = false; }
        CHECK(ok, "bypass must be bit-exact dry");
        s = pdp::toSettings(kDef); s.width = 0;
        Run m; m.feed((int)(6 * FS), pluck(), s);
        ok = true; for (size_t i = 0; i < m.L.size(); ++i) if (m.L[i] != m.R[i]) ok = false;
        CHECK(ok, "Width 0 with a mono input must give identical channels");
        s.width = 127;
        Run w; w.feed((int)(6 * FS), pluck(), s);
        CHECK(!same(w, m), "Width 127 must decorrelate the channels");
        std::printf("-- Mix 0 and bypass bit-exact, Width 0 mono-identical: %s\n", fails ? "see FAIL" : "ok");

        Settings st = pdp::toSettings(kDef); Settings off = st;
        off.bend = false; off.bFlood = 90; off.bWander = 90; off.bUndertow = 90; off.bSilt = 90; off.bSnap = 90; off.bSurge = 90; off.bGen = 2;
        Run r1, r2, r3;
        r1.feed((int)(8 * FS), pluck(), st);
        r2.feed((int)(8 * FS), pluck(), off);
        CHECK(same(r1, r2), "Bend Off must be bit-identical whatever the bend knobs say");
        Settings on0 = st; on0.bend = true;
        r3.feed((int)(8 * FS), pluck(), on0);
        CHECK(same(r1, r3), "Bend on with every bend at zero must equal the stock sound");
        std::printf("-- Bend Off bit-identical (all bends 70 %%, Gen Rails), Bend on at zero identical: %s\n", same(r1, r2) && same(r1, r3) ? "ok" : "FAIL");
    }

    // ---- 6. level match: Init against bypass on a plucked saw -------------------------------------------------------
    {
        Settings s = pdp::toSettings(kDef);
        const int n = (int)(16 * FS);
        Run r; r.feed(n, pluck(), s);
        double e = 0, d = 0;
        for (int i = (int)FS; i < n; ++i) { e += (double)r.L[i] * r.L[i]; d += (double)pluck()(i) * pluck()(i); }
        const double db = 10.0 * std::log10(e / d);
        std::printf("-- Init level vs bypass on a plucked saw: %+.2f dB (window +-1 dB)\n", db);
        CHECK(std::fabs(db) <= 1.0, "Init is not level-matched (%+.2f dB)", db);
        for (float mix : { 30.0f, 127.0f })
        {
            Settings t = s; t.mix = mix; Run q; q.feed(n, pluck(), t);
            double e2 = 0; for (int i = (int)FS; i < n; ++i) e2 += (double)q.L[i] * q.L[i];
            std::printf("   (Mix %3.0f: %+.2f dB)\n", mix, 10.0 * std::log10(e2 / d));
        }
    }

    // ---- 7. clicks: toggles and jumps on a sine -------------------------------------------------------------------------
    {
        const int n = (int)(8 * FS);
        Settings a = pdp::toSettings(kDef);
        Run r;
        r.feed(n, sine(220.0f, 0.5f), [&](int i) {
            Settings s = a; const int k = (int)(i / (0.5 * FS));
            s.engage = (k % 2) == 0;
            s.depth = (k % 3) * 60.0f; s.mix = (k % 4) * 40.0f; s.delay = (k % 5) * 30.0f; s.width = (k % 2) * 127.0f;
            return s;
        });
        double mx = 0;
        for (int i = 2; i < n; ++i) mx = std::max(mx, (double)std::fabs(r.L[i] - 2.0f * r.L[i - 1] + r.L[i - 2]));
        std::printf("-- toggles / jumps on a 220 Hz sine: largest 2nd difference %.4f (a clean sine: 0.0010)\n", mx);
        CHECK(mx < 0.05, "click on a parameter jump (%.4f)", mx);
    }

    // ---- 8. bends: bounded, and the undertow's tail dies ----------------------------------------------------------------
    {
        Settings s = pdp::toSettings(kDef); s.bend = true;
        s.bFlood = s.bWander = s.bUndertow = s.bSilt = s.bSnap = s.bSurge = 127;
        for (int g = 0; g < 3; ++g)
        {
            s.bGen = g;
            Run r; r.feed((int)(20 * FS), pluck(0.9f), s);
            std::printf("-- every bend at 100 %%, Gen %d: peak %.2f\n", g, r.peak());
            CHECK(r.finite(6.0f), "bends must stay finite and bounded (Gen %d)", g);
        }
        for (float delay : { 0.0f, 64.0f, 127.0f })
        {
            Settings t = pdp::toSettings(kDef); t.bend = true; t.bUndertow = 127; t.delay = delay; t.mix = 127; t.lpg = 127; t.lpgAdj = 127;
            Run r; r.feed((int)(6 * FS), [](int i) { return i < 200 ? 0.8f : 0.0f; }, t);
            const double tail = r.rms((int)(5 * FS), (int)(6 * FS));
            std::printf("   undertow 100 %%, Delay %3.0f: tail rms %.2e after 5 s\n", delay, tail);
            CHECK(tail < 1e-4, "feedback tail must die away (%.2e)", tail);
        }
        Settings t = pdp::toSettings(kDef); t.bend = true; t.bUndertow = 100; t.bSurge = 60;
        Run r; r.feed((int)(6 * FS), pluck(), [&](int i) { Settings q = t; q.bGen = (i / 4000) % 3; q.bUndertow = (float)((i / 3000) % 2) * 127; return q; });
        CHECK(r.finite(6.0f), "switching Gen / Undertow while running must stay finite");
    }

    // ---- 9. every program, and a stress with random parameters ------------------------------------------------------------
    {
        int idx = 0;
        for (const pdp::ProgDef& pd : pdp::programs())
        {
            float v[pdp::kNumParams];
            for (int i = 0; i < pdp::kNumParams; ++i) v[i] = kDef[i];
            for (const pdp::KV& x : pd.kv) v[x.p] = x.v;
            Settings s = pdp::toSettings(v);
            Run r; r.feed((int)(8 * FS), pluck(0.5f), s);
            const float rm = r.rms((int)FS, (int)(8 * FS));
            std::printf("   program %2d %-18s rms %.3f peak %.3f\n", idx, pd.name, rm, r.peak());
            CHECK(r.finite(1.0f), "program %s not finite / over full scale", pd.name);
            CHECK(rm > 0.01f, "program %s is silent", pd.name);
            ++idx;
        }
        uint32_t rs = 12345;
        auto rnd = [&]() { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return (float)(rs >> 8) / 16777216.0f; };
        int runs = 0;
        for (int bend = 0; bend < 2; ++bend)
            for (int gen = 0; gen < 3; ++gen)
                for (int inp = 0; inp < 3; ++inp)
                {
                    Settings s = pdp::toSettings(kDef);
                    Run r;
                    r.feed((int)(25 * FS), [&](int i) { return 0.6f * noiseAt(i) * (((i / 12000) % 3) ? 1.0f : 0.05f); }, [&](int i) {
                        if (i % (B * 5) == 0)
                        {
                            s.rate = rnd() * 127; s.damp = rnd() * 127; s.depth = rnd() * 127; s.lpg = rnd() * 127; s.mix = rnd() * 127;
                            s.delay = rnd() * 127; s.width = rnd() * 127; s.lpgAdj = rnd() * 127; s.level = rnd() * 127;
                            s.engage = rnd() > 0.15f; s.sync = rnd() > 0.5f; s.bpm = rnd() > 0.5f ? 60.0 + 180.0 * rnd() : 0.0;
                            s.bend = bend; s.bGen = gen; s.input = inp;
                            s.bFlood = rnd() * 127; s.bWander = rnd() * 127; s.bUndertow = rnd() * 127; s.bSilt = rnd() * 127;
                            s.bSnap = rnd() * 127; s.bSurge = rnd() * 127;
                        }
                        return s;
                    });
                    CHECK(r.finite(30.0f), "stress run bend %d gen %d input %d not finite", bend, gen, inp);
                    ++runs;
                }
        std::printf("-- %d random-parameter stress runs of 25 s (bend off/on x gen x input): done\n", runs);
    }

    // ---- 10. CPU --------------------------------------------------------------------------------------------------------
    {
        Settings s = pdp::toSettings(kDef); s.bend = true; s.bUndertow = 60; s.bSilt = 60; s.bSurge = 60; s.bWander = 60;
        Engine e; e.prepare(FS); e.set(s);
        std::vector<float> in(B), oa(B), ob(B);
        for (int k = 0; k < B; ++k) in[k] = 0.3f * noiseAt(k);
        const int blocks = (int)(60.0 * FS / B);
        const auto t0 = std::chrono::steady_clock::now();
        float sink = 0;
        for (int b = 0; b < blocks; ++b) { e.process(in.data(), in.data(), oa.data(), ob.data(), B); sink += oa[0]; }
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("-- CPU: 60 s of stereo audio (all bends on) in %.3f s = %.2f %% of one PC core (%.0fx real time) [%g]\n", sec, sec / 60.0 * 100.0, 60.0 / sec, (double)sink * 0.0);
        std::printf("-- memory: 2 x %d floats of delay line = %.0f KB per instance\n", kMaxDelay, 2.0 * kMaxDelay * 4 / 1024.0);
    }

    std::printf(fails ? "\n%d FAILURES\n" : "\nALL PASS\n", fails);
    return fails ? 1 : 0;
}
