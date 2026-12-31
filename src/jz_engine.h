// jz_engine.h - voices and keys. Oscillator edges are smoothed over four samples against aliasing. Header only, no allocation anywhere. SPDX-License-Identifier: MIT. All code written for this project.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

#include "jz_params.h"

namespace jz {

inline float clampf(float x, float lo, float hi) { return x < lo ? lo : x > hi ? hi : x; }
inline float pow2f(float x)                                   // 2^x, error below 0.01 %
{
    x = clampf(x, -60.0f, 60.0f);
    const float fl = std::floor(x), f = x - fl;
    union { uint32_t u; float f; } s; s.u = (uint32_t)((int)fl + 127) << 23;
    return s.f * (1.0f + f * (0.69315308f + f * (0.24015361f + f * (0.055826318f + f * (0.0089893397f + f * 0.0018775767f)))));
}
inline float softclip(float x) { x = clampf(x, -3.0f, 3.0f); return x * (27.0f + x * x) / (27.0f + 9.0f * x * x); }

inline float lfoHz(float v) { return 0.1f * pow2f(v * 0.83f); }                   // 0.1 .. 31 Hz
inline float attackSec(float v) { return 0.0012f * pow2f(v * 1.30f); }            // 1.2 ms .. 9.8 s
inline float decaySec(float v) { return 0.004f * pow2f(v * 1.20f); }              // 4 ms .. 16 s (to about -40 dB)
inline float cutoffHz(float v) { return 16.0f * pow2f(v * 1.05f); }               // 16 Hz .. 23 kHz before the ceiling
inline float glideSec(float v) { return v <= 0.0f ? 0.0f : 0.004f * pow2f(v * 0.95f); }   // time constant, up to 2.9 s

// Everything one layer of voices needs, taken from a full set of parameter values (the panel, or a stored program).
struct Patch
{
    float v[kNumSound] = {};
    float g(int id) const { return v[id]; }
    int i(int id) const { return (int)std::lround(v[id]); }
    bool b(int id) const { return v[id] > 0.5f; }
    int voices() const { return 4 + 2 * i(kVoices); }
};

struct Env
{
    float y = 0.0f;
    int stage = 0;             // 0 off, 1 attack, 2 decay / sustain, 3 release
    void on() { stage = 1; }
    void off() { if (stage) stage = 3; }
    float tick(float a, float d, float s, float r)
    {
        if (stage == 1) { y += a * (1.3f - y); if (y >= 1.0f) { y = 1.0f; stage = 2; } }
        else if (stage == 2) y += d * (s - y);
        else if (stage == 3) { y -= r * y; if (y < 1e-4f) { y = 0.0f; stage = 0; } }
        return y;
    }
};

// One oscillator with four-point polyBLEP edges (cubic B-spline). What it returns is two samples late, so an edge found
// now can still correct the two samples before it.
struct Osc
{
    float ph = 0.0f, b0 = 0.0f, b1 = 0.0f, b2 = 0.0f, b3 = 0.0f;
    bool high = true;
    void step(float h, float d)                // a step of height h, d samples before the current one
    {
        const float e = 1.0f - d, d2 = d * d, e2 = e * e, k = h * (1.0f / 24.0f);
        b0 += k * d2 * d2;
        b1 += k * (1.0f + d * (4.0f + d * (6.0f + d * (4.0f - 3.0f * d))));
        b2 -= k * (1.0f + e * (4.0f + e * (6.0f + e * (4.0f - 3.0f * e))));
        b3 -= k * e2 * e2;
    }
    void corner(float s, float d)              // a change of slope of s per sample (triangle)
    {
        const float e = 1.0f - d, d2 = d * d, e2 = e * e, k = s * (1.0f / 120.0f);
        b0 += k * d2 * d2 * d;
        b1 += k * (1.0f + d * (5.0f + d * (10.0f + d * (10.0f + d * (5.0f - 3.0f * d)))));
        b2 += k * (1.0f + e * (5.0f + e * (10.0f + e * (10.0f + e * (5.0f - 3.0f * e)))));
        b3 += k * e2 * e2 * e;
    }
    static float naive(float p, bool hi, bool saw, bool pulse, float pw)
    {
        if (!saw && !pulse) return 4.0f * std::fabs(p - 0.5f) - 1.0f;
        float x = 0.0f;
        if (saw) x += 2.0f * p - 1.0f;
        if (pulse) x += (hi ? 1.0f : -1.0f) - (2.0f * pw - 1.0f);
        return saw && pulse ? 0.7f * x : x;
    }
    // inc < 0.45. syncAt >= 0: the master wrapped that many samples ago. Returns a finished sample.
    float tick(float inc, float pw, bool saw, bool pulse, float syncAt)
    {
        const float out = b0;
        b0 = b1; b1 = b2; b2 = b3; b3 = 0.0f;
        const float k = saw && pulse ? 0.7f : 1.0f;
        float p = ph + inc * (syncAt >= 0.0f ? 1.0f - syncAt : 1.0f);      // up to the reset, or the whole sample
        const float late = syncAt >= 0.0f ? syncAt : 0.0f;                  // time still to come after that point
        if (pulse && high && p >= pw) { step(-2.0f * k, clampf((p - pw) / inc + late, 0.0f, 1.0f)); high = false; }
        if (!saw && !pulse && ph < 0.5f && p >= 0.5f) corner(8.0f * inc, clampf((p - 0.5f) / inc + late, 0.0f, 1.0f));
        if (p >= 1.0f)
        {
            p -= 1.0f;
            const float d = clampf(p / inc + late, 0.0f, 1.0f);
            if (saw) step(-2.0f * k, d);
            if (pulse) { if (!high) step(2.0f * k, d); high = true; if (p >= pw) { step(-2.0f * k, clampf((p - pw) / inc + late, 0.0f, 1.0f)); high = false; } }
            if (!saw && !pulse) corner(-8.0f * inc, d);
        }
        if (syncAt >= 0.0f)
        {
            const float before = naive(p, high, saw, pulse, pw);
            p = inc * syncAt; high = p < pw;
            step(naive(p, high, saw, pulse, pw) - before, clampf(syncAt, 0.0f, 1.0f));
        }
        ph = p;
        b2 += naive(p, high, saw, pulse, pw);
        return out;
    }
};

struct Voice
{
    Env fe, ae;
    Osc o1, o2;
    float s[4] = {}, ic1 = 0, ic2 = 0;                         // 4 pole stages, 2 pole states
    float pitch = 60, target = 60, vel = 1;
    int note = -1, key = -1, layer = 0;
    bool gate = false, fresh = true;
    uint32_t age = 0;
    // per block of 16 samples
    float gl = -1, gr = 0, glStep = 0, grStep = 0;
    float inc1 = 0.01f, inc2 = 0.01f, pw1 = 0.5f, pw2 = 0.5f, g = 0.1f, gStep = 0, xm = 0, amp = 0, ampStep = 0;
    // the voice's own small differences, -1 .. 1, and its slow wander
    float dTune = 0, dCut = 0, dTime = 0, dPw = 0, wander = 0, wanderAt = 0;
    float aA = 0, aD = 0, aR = 0, fA = 0, fD = 0, fR = 0, sync = -1.0f;
};

struct Lfo
{
    float ph = 0, sh = 0;
    uint32_t rnd = 0x2463534u;
    float run(int wave, float hz, float dt)
    {
        ph += hz * dt;
        if (ph >= 1.0f) { ph -= std::floor(ph); rnd ^= rnd << 13; rnd ^= rnd >> 17; rnd ^= rnd << 5; sh = (float)(int32_t)rnd * (1.0f / 2147483648.0f); }
        if (wave == 0) return 4.0f * std::fabs(ph - 0.5f) - 1.0f;
        if (wave == 1) return std::sin(6.2831853f * ph);
        if (wave == 2) return ph < 0.5f ? 1.0f : -1.0f;
        return sh;
    }
};

class Engine
{
public:
    static constexpr int kVoiceMax = 8, kCtl = 16;
    Patch patch[2];                      // 0 = the panel (upper), 1 = the lower sound

    void prepare(float sampleRate)
    {
        fs_ = sampleRate;
        reset();
    }
    void reset()
    {
        for (int i = 0; i < kVoiceMax; ++i) seed(voices_[i] = Voice(), i);
        lfo_[0] = Lfo(); lfo_[1] = Lfo(); lfo_[1].rnd = 0x9127451u; lever_ = Lfo();
        rnd_ = 0x51f7a3u; next_ = 0; clock_ = 0; ctl_ = 0;
        nStack_[0] = nStack_[1] = 0; nHeld_ = 0; pedal_ = false; bend_ = wheel_ = press_ = 0;
        std::memset(down_, 0, sizeof down_); std::memset(sus_, 0, sizeof sus_);
    }
    // ---- keys ---------------------------------------------------------------------------------------------------
    void noteOn(int key, int velocity)
    {
        if (key < 0 || key > 127) return;
        if (!down_[key]) { down_[key] = true; if (nHeld_ < 128) held_[nHeld_++] = key; }
        sus_[key] = false;
        const float vel = (float)velocity / 127.0f;
        const int mode = patch[0].i(kKeyMode);
        for (int l = 0; l < 2; ++l) if (plays(l, key, mode)) layerOn(l, key, vel);
    }
    void noteOff(int key)
    {
        if (key < 0 || key > 127 || !down_[key]) return;
        down_[key] = false;
        for (int i = 0; i < nHeld_; ++i) if (held_[i] == key) { std::memmove(held_ + i, held_ + i + 1, (size_t)(nHeld_ - i - 1) * sizeof held_[0]); --nHeld_; break; }
        if (holding()) { sus_[key] = true; return; }
        release(key);
    }
    void holdPedal(bool on) { pedal_ = on; if (!holding()) releaseSustained(); }
    void holdChanged() { if (!holding()) releaseSustained(); }
    void pitchBend(int v) { bend_ = clampf((float)v / 8192.0f, -1.0f, 1.0f); }
    void modWheel(int v) { wheel_ = (float)v / 127.0f; }
    void pressure(int v) { press_ = (float)v / 127.0f; }
    void allNotesOff()
    {
        for (auto& v : voices_) off(v);
        nStack_[0] = nStack_[1] = 0; nHeld_ = 0; pedal_ = false;
        std::memset(down_, 0, sizeof down_); std::memset(sus_, 0, sizeof sus_);
    }
    // Unison, chord, keyboard mode or the voice count changed under held keys: let go, then play them the new way.
    void modeChanged()
    {
        for (auto& v : voices_) off(v);
        nStack_[0] = nStack_[1] = 0;
        std::memset(sus_, 0, sizeof sus_);
        int keys[128]; const int n = nHeld_;
        std::memcpy(keys, held_, (size_t)n * sizeof keys[0]);
        const int mode = patch[0].i(kKeyMode);
        for (int k = 0; k < n; ++k) for (int l = 0; l < 2; ++l) if (plays(l, keys[k], mode)) layerOn(l, keys[k], 0.8f);
    }
    // Chord: the keys held now, as semitones from the lowest (up to eight notes). False: fewer than two.
    bool learnChord(int out[7]) const
    {
        if (nHeld_ < 2) return false;
        int low = 127;
        for (int i = 0; i < nHeld_; ++i) low = std::min(low, held_[i]);
        for (int i = 0; i < 7; ++i) out[i] = 0;
        int n = 0;
        for (int i = 0; i < nHeld_ && n < 7; ++i) if (held_[i] != low) out[n++] = std::min(48, held_[i] - low);
        return true;
    }
    bool sounding() const { for (const auto& v : voices_) if (v.ae.stage) return true; return false; }
    unsigned lamps() const { unsigned m = 0; for (int i = 0; i < kVoiceMax; ++i) if (voices_[i].ae.stage && voices_[i].gate) m |= 1u << i; return m; }
    const Voice& voice(int i) const { return voices_[i]; }

    // Adds nothing: writes n samples.
    void render(float* l, float* r, int n)
    {
        std::memset(l, 0, sizeof(float) * (size_t)n); std::memset(r, 0, sizeof(float) * (size_t)n);
        int done = 0;
        while (done < n)
        {
            if (ctl_ == 0) { control(); ctl_ = kCtl; }
            const int m = std::min(n - done, ctl_);
            for (int i = 0; i < kVoiceMax; ++i) if (voices_[i].ae.stage) run(voices_[i], l + done, r + done, m);
            done += m; ctl_ -= m;
        }
    }

private:
    void seed(Voice& v, int i)
    {
        static const float t[8] = { 0.1f, -0.7f, 0.55f, -0.25f, 0.9f, -0.95f, 0.35f, -0.45f };
        static const float c[8] = { -0.4f, 0.6f, -0.85f, 0.3f, 0.75f, -0.15f, -0.65f, 0.95f };
        v.dTune = t[i]; v.dCut = c[i]; v.dTime = t[(i + 3) & 7]; v.dPw = c[(i + 5) & 7];
        v.o1.ph = (float)i * 0.137f; v.o2.ph = (float)i * 0.291f - std::floor((float)i * 0.291f);
    }
    bool holding() const { return pedal_ || patch[0].b(kHold); }
    bool plays(int layer, int key, int mode) const
    {
        if (mode == 0) return layer == 0;
        if (mode == 1) return true;
        return (key >= patch[0].i(kSplit)) == (layer == 0);
    }
    void range(int layer, int& from, int& to) const
    {
        const int n = patch[0].voices();
        if (patch[0].i(kKeyMode) == 0) { from = 0; to = n; }
        else { from = layer ? n / 2 : 0; to = layer ? n : n / 2; }
    }
    bool mono(int layer) const { return patch[layer].b(kUnison) || patch[layer].b(kChord); }
    void layerOn(int layer, int key, float vel)
    {
        int from, to; range(layer, from, to);
        if (mono(layer))
        {
            int* st = stack_[layer]; int& n = nStack_[layer];
            drop(layer, key);
            if (n < 32) st[n++] = key;
            monoPlay(layer, key, vel, true);
            return;
        }
        int pick = -1;
        for (int i = from; i < to; ++i) if (voices_[i].key == key && voices_[i].layer == layer && voices_[i].ae.stage) { pick = i; break; }
        if (pick < 0)       // round robin: the next silent voice, else the oldest released, else the oldest
        {
            const int span = to - from;
            for (int k = 0; k < span && pick < 0; ++k) { const int i = from + (next_ + k) % span; if (!voices_[i].ae.stage) pick = i; }
            for (int pass = 0; pass < 2 && pick < 0; ++pass)
            {
                uint32_t best = 0xffffffffu;
                for (int i = from; i < to; ++i) if ((pass || !voices_[i].gate) && voices_[i].age < best) { best = voices_[i].age; pick = i; }
            }
            next_ = (pick - from + 1) % span;
        }
        start(voices_[pick], layer, key, key, vel);
    }
    void monoPlay(int layer, int key, float vel, bool retrigger)
    {
        int from, to; range(layer, from, to);
        const Patch& p = patch[layer];
        int iv[8] = { 0 }, count = 1;
        if (p.b(kChord)) for (int i = 0; i < 7; ++i) if (p.i(kChord2 + i) != 0) iv[count++] = p.i(kChord2 + i);
        for (int i = from; i < to; ++i)
        {
            const int note = key + iv[(i - from) % count];
            Voice& v = voices_[i];
            if (retrigger) start(v, layer, key, note, vel);
            else { v.key = key; v.note = note; v.target = (float)note; }
        }
    }
    void start(Voice& v, int layer, int key, int note, float vel)
    {
        const bool silent = !v.ae.stage;
        v.key = key; v.note = note; v.layer = layer; v.vel = vel; v.gate = true; v.age = ++clock_;
        v.target = (float)note;
        if (v.fresh || glideSec(patch[layer].g(kPorta)) <= 0.0f) v.pitch = (float)note;
        v.fresh = false;
        if (silent) { v.s[0] = v.s[1] = v.s[2] = v.s[3] = v.ic1 = v.ic2 = 0; v.amp = 0; v.ampStep = 0; v.g = -1.0f; v.gl = -1.0f; v.sync = -1.0f; v.o1.b0 = v.o1.b1 = v.o1.b2 = v.o1.b3 = 0; v.o2.b0 = v.o2.b1 = v.o2.b2 = v.o2.b3 = 0; }
        v.ae.on(); v.fe.on();
        setVoice(v, (int)(&v - voices_), lastLfo_[layer], lastLever_);
    }
    void off(Voice& v) { v.gate = false; v.ae.off(); v.fe.off(); v.key = -1; }
    void drop(int layer, int key)
    {
        int* st = stack_[layer]; int& n = nStack_[layer];
        for (int i = 0; i < n; ++i) if (st[i] == key) { std::memmove(st + i, st + i + 1, (size_t)(n - i - 1) * sizeof st[0]); --n; break; }
    }
    void release(int key)
    {
        for (int l = 0; l < 2; ++l)
        {
            if (mono(l))
            {
                const int n0 = nStack_[l];
                const bool top = n0 && stack_[l][n0 - 1] == key;
                drop(l, key);
                if (!top) continue;
                if (nStack_[l]) monoPlay(l, stack_[l][nStack_[l] - 1], 0.8f, false);
                else for (auto& v : voices_) if (v.layer == l && v.gate) off(v);
            }
            else for (auto& v : voices_) if (v.layer == l && v.gate && v.key == key) off(v);
        }
    }
    void releaseSustained() { for (int k = 0; k < 128; ++k) if (sus_[k]) { sus_[k] = false; if (!down_[k]) release(k); } }

    float coef(float seconds, float speed) const { return 1.0f - std::exp(-speed / (std::max(seconds, 0.001f) * fs_)); }
    void control()
    {
        const float dt = (float)kCtl / fs_;
        for (int l = 0; l < 2; ++l) lastLfo_[l] = lfo_[l].run(patch[l].i(kLfoWave), lfoHz(patch[l].g(kLfoRate)), dt);
        lastLever_ = lever_.run(1, lfoHz(patch[0].g(kLevRate)), dt);
        for (int i = 0; i < kVoiceMax; ++i)
        {
            Voice& v = voices_[i];
            rnd_ ^= rnd_ << 13; rnd_ ^= rnd_ >> 17; rnd_ ^= rnd_ << 5;
            v.wanderAt = clampf(v.wanderAt + (float)(int32_t)rnd_ * (1.0f / 2147483648.0f) * 0.06f, -1.0f, 1.0f);
            v.wander += 0.004f * (v.wanderAt - v.wander);
            if (v.ae.stage) setVoice(v, i, lastLfo_[v.layer], lastLever_);
        }
    }
    void setVoice(Voice& v, int i, float lfo, float lev)
    {
        const Patch& p = patch[v.layer];
        const float dt = (float)kCtl / fs_;
        const float drift = p.g(kDrift) * 0.01f;
        const float gl = glideSec(p.g(kPorta));
        v.pitch = gl <= 0.0f ? v.target : v.pitch + (v.target - v.pitch) * (1.0f - std::exp(-dt / gl));
        const float times = 1.0f + v.dTime * drift * 0.18f;
        v.aA = coef(attackSec(p.g(kAA)) * times, 1.47f); v.aD = coef(decaySec(p.g(kAD)) * times, 4.6f); v.aR = coef(decaySec(p.g(kAR)) * times, 4.6f);
        v.fA = coef(attackSec(p.g(kFA)) * times, 1.47f); v.fD = coef(decaySec(p.g(kFD)) * times, 4.6f); v.fR = coef(decaySec(p.g(kFR)) * times, 4.6f);
        // unison: the voices of the layer stand in a row around the note
        float uni = 0;
        if (p.b(kUnison))
        {
            int from, to; range(v.layer, from, to);
            static const float row[8] = { -1.0f, 1.0f, -0.45f, 0.6f, -0.75f, 0.3f, -0.15f, 0.85f };
            uni = row[(i - from) & 7] * p.g(kUniSpread) * 0.01f * 0.22f;
        }
        const float lv = clampf(patch[0].g(kLevDepth) * 0.1f + wheel_, 0.0f, 1.0f) * lev;
        const int dest = patch[0].i(kLevDest);
        const float fm = p.g(kFreqDepth) * 0.1f, fmSemis = fm * fm * fm * 12.0f * lfo;
        const float bend = bend_ * (float)patch[0].i(kBend);
        const float common = v.pitch + uni + (patch[0].g(kTune)) * 0.01f + (v.dTune * 7.0f + v.wander * 5.0f) * drift * 0.01f
                           + (float)(patch[0].i(kTranspose) - 1) * 12.0f + (dest == 0 ? lv * 1.0f : 0.0f);
        const float n1 = common + (float)(p.i(kFreq1) - 2) * 12.0f + (p.b(kFmOsc1) ? fmSemis : 0.0f) + (patch[0].b(kBendOsc2) ? 0.0f : bend);
        float n2 = common + (float)(p.i(kFreq2) - 12) + p.g(kDetune) * 0.01f + (p.b(kFmOsc2) ? fmSemis : 0.0f) + bend
                 + (dest == 1 ? lv * 2.0f : 0.0f) + (v.dCut * 2.5f * drift) * 0.01f;
        const float fe = v.fe.y;
        if (p.b(kFEnv)) n2 += fe * p.g(kFEnvAmt) * 3.6f;                     // up to three octaves
        const float hz1 = 440.0f * pow2f((n1 - 69.0f) / 12.0f), hz2 = 440.0f * pow2f((n2 - 69.0f) / 12.0f);
        v.inc1 = clampf(hz1 / fs_, 1e-6f, 0.45f);
        v.inc2 = clampf(hz2 / fs_, 1e-6f, 0.45f);
        const float pwm = p.g(kPwDepth) * 0.045f * lfo + (dest == 2 ? lv * 0.4f : 0.0f);
        const float pw = p.g(kPw) * 0.01f + v.dPw * drift * 0.015f;
        v.pw1 = clampf(pw + (p.b(kPwOsc1) ? pwm : 0.0f), 0.04f, 0.96f);
        v.pw2 = clampf(pw + (p.b(kPwOsc2) ? pwm : 0.0f), 0.04f, 0.96f);
        v.xm = p.g(kXmod) * p.g(kXmod) * 0.008f;
        const float ff = fm * fm * 4.0f * lfo;
        float oct = p.g(kCutoff) * 1.05f + p.g(kEnvMod) * 0.95f * fe + (p.b(kTrack) ? (v.pitch - 60.0f) / 12.0f : 0.0f)
                  + (p.b(kFmFilter) ? ff : 0.0f) + (dest == 3 ? lv * 2.0f : 0.0f) + v.dCut * drift * 0.3f
                  + press_ * patch[0].g(kPressure) * 0.01f * 3.0f + (v.vel - 0.8f) * patch[0].g(kVelocity) * 0.01f * 2.5f;
        const float hz = clampf(16.0f * pow2f(oct), 12.0f, std::min(20000.0f, fs_ * 0.45f));
        const float g = std::tan(3.14159265f * hz / fs_);
        if (v.g < 0.0f) v.g = g;
        v.gStep = (g - v.g) / (float)kCtl;
        static const float pos[8] = { -1.0f, 1.0f, -0.55f, 0.55f, -0.8f, 0.8f, -0.3f, 0.3f };
        const float pan = pos[i] * p.g(kSpread) * 0.01f * 0.8f;
        const float toL = 0.32f * std::sqrt(1.0f - pan), toR = 0.32f * std::sqrt(1.0f + pan);
        if (v.gl < 0.0f) { v.gl = toL; v.gr = toR; }
        v.glStep = (toL - v.gl) / (float)kCtl; v.grStep = (toR - v.gr) / (float)kCtl;
        const float vel = 1.0f + patch[0].g(kVelocity) * 0.01f * (v.vel - 1.0f);
        // the lower layer and the balance
        const float bal = patch[0].i(kKeyMode) == 0 ? 0.0f : patch[0].g(kBalance) * 0.02f;
        const float layerGain = v.layer == 0 ? std::min(1.0f, 1.0f + bal) : std::min(1.0f, 1.0f - bal);
        const float amp = vel * layerGain * (p.b(kUnison) ? 0.55f : 1.0f);
        v.ampStep = (amp - v.amp) / (float)kCtl;
    }
    void run(Voice& v, float* outL, float* outR, int m)
    {
        const Patch& p = patch[v.layer];
        const bool saw1 = p.b(kSaw1), pul1 = p.b(kPulse1), saw2 = p.b(kSaw2), pul2 = p.b(kPulse2), sync = p.b(kSync);
        const float m1 = p.b(kMix1) ? 0.5f : 0.0f;
        const bool half = p.b(kMixHalf), full = p.b(kMixFull);
        const float m2 = half && full ? 0.25f : full ? 0.5f : half ? 0.125f : 0.0f;
        const float noise = p.b(kNoise) ? 1.0f : 0.0f;
        const float res = p.g(kReso) * 0.1f;
        const float k4 = res * 4.35f, comp = 1.0f + k4 * 0.7f;
        const float damp = 2.0f - 1.86f * res;                       // the 2 pole never rings on by itself
        const bool four = p.b(kPole4);
        const float aS = p.g(kAS) * 0.1f, fS = p.g(kFS) * 0.1f;
        for (int i = 0; i < m; ++i)
        {
            const float env = v.ae.tick(v.aA, v.aD, aS * aS, v.aR);
            v.fe.tick(v.fA, v.fD, fS, v.fR);
            v.amp += v.ampStep;
            const float a = env * v.amp;
            {
                const float y2 = v.o2.tick(v.inc2, v.pw2, saw2, pul2, v.sync);
                float inc1 = v.inc1;
                if (v.xm > 0.0f) inc1 = clampf(inc1 * (1.0f + v.xm * y2 * 2.0f), 1e-6f, 0.45f);
                const float before = v.o1.ph;
                const float y1 = v.o1.tick(inc1, v.pw1, saw1, pul1, -1.0f);
                v.sync = sync && v.o1.ph < before ? clampf(v.o1.ph / inc1, 0.0f, 0.999f) : -1.0f;
                rnd_ ^= rnd_ << 13; rnd_ ^= rnd_ >> 17; rnd_ ^= rnd_ << 5;
                const float x = y1 * m1 + y2 * m2 + (float)(int32_t)rnd_ * (1.0f / 2147483648.0f) * noise + 1e-9f;
                v.g += v.gStep;
                const float g = v.g;
                float y;
                if (four)
                {
                    const float G = g / (1.0f + g), G2 = G * G, b = 1.0f - G;
                    const float S = b * (G2 * G * v.s[0] + G2 * v.s[1] + G * v.s[2] + v.s[3]);
                    float u = softclip((x * comp - k4 * S) / (1.0f + k4 * G2 * G2));
                    for (int s = 0; s < 4; ++s) { const float d = (u - v.s[s]) * G; const float o = d + v.s[s]; v.s[s] = o + d; u = o; }
                    y = u;
                    v.ic1 = 0.0f; v.ic2 = y;                         // so a switch of slope starts close
                }
                else
                {
                    const float a1 = 1.0f / (1.0f + g * (g + damp)), a2 = g * a1;
                    const float in = softclip(x * (1.0f + res * 0.3f));
                    const float v3 = in - v.ic2;
                    const float v1 = a1 * v.ic1 + a2 * v3;
                    const float v2 = v.ic2 + g * v1;
                    v.ic1 = 2.0f * v1 - v.ic1; v.ic2 = 2.0f * v2 - v.ic2;
                    y = v2;
                    v.s[0] = v.s[1] = v.s[2] = v.s[3] = y;
                }
                v.gl += v.glStep; v.gr += v.grStep;
                outL[i] += y * a * v.gl;
                outR[i] += y * a * v.gr;
            }
        }
        if (!v.ae.stage) { v.gate = false; v.key = -1; }
    }
    float fs_ = 44100.0f;
    Voice voices_[kVoiceMax];
    Lfo lfo_[2], lever_;
    float lastLfo_[2] = {}, lastLever_ = 0;
    uint32_t rnd_ = 0x51f7a3u, clock_ = 0;
    int next_ = 0, ctl_ = 0;
    int held_[128] = {}, nHeld_ = 0, stack_[2][32] = {}, nStack_[2] = {};
    bool down_[128] = {}, sus_[128] = {}, pedal_ = false;
    float bend_ = 0, wheel_ = 0, press_ = 0;
};

}  // namespace jz
