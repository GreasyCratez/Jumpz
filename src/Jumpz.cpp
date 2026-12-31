// Jumpz - an eight voice polysynth of the 1980 school for the MPC (our own code and panel).
//
// Signal flow:  keys -> keyboard mode (whole, double, split) and unison / chord -> 4, 6 or 8 voices, each: two oscillators
//               (saw, pulse, neither = triangle; sync; filter envelope to oscillator 2) -> switch mixer and noise ->
//               2 or 4 pole low-pass -> amplifier and pan -> (ours, off by default) chorus, echo, room -> volume.
// The lower part of DOUBLE and SPLIT takes its voice settings from one of the 64 stored programs ("Lower Sound").
// Files: jz_params.h (parameters), jz_engine.h (voices and keys), jz_fx.h (effects), jz_programs.h (64 programs, written
//        by tools/bank.py). SPDX-License-Identifier: MIT. All code written for this project.
#include "mpc_plugin.h"
#include "gc_preset_report.h"
#include "gc_levels.h"

#include <atomic>
#include <cstdio>

#include "jz_params.h"
#include "jz_engine.h"
#include "jz_fx.h"
#include "jz_programs.h"

using namespace jz;

class Jumpz : public mpc::Plugin
{
public:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Jumpz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('J', 'm', 'p', 'z');   // == "uid" in plugin.json; never changes
        i.version = 1010;
        i.isInstrument = true;
        i.numInputs = 0;
        i.numOutputs = 2;
        return i;
    }

    Jumpz() : mpc::Plugin(makeInfo())
    {
        for (int i = 0; i < kNumParams; ++i)
        {
            const Def& d = kDefs[i];
            mpc::Param p;
            if (d.kind == K::Float) p = mpc::floatParam(d.id, d.name, d.lo, d.hi, d.def, d.unit, d.dec);
            else if (d.kind == K::Int) p = mpc::intParam(d.id, d.name, (int)d.lo, (int)d.hi, (int)d.def, d.unit);
            else if (d.kind == K::Bool) p = mpc::boolParam(d.id, d.name, d.def > 0.5f);
            else
            {
                std::vector<std::string> c(1);
                for (const char* s = d.choices; *s; ++s) if (*s == '|') c.emplace_back(); else c.back() += *s;
                p = mpc::choiceParam(d.id, d.name, c, (int)d.def);
            }
            p.automatable = d.automatable;
            addParam(p);
        }
        for (int k = 0; k < kNumPrograms; ++k) addProgram(kPrograms[k].name, gclev::level(kPrograms[k].name, programValues(k)));
    }

    static std::vector<float> programValues(int k)
    {
        std::vector<float> v(kNumParams);
        for (int i = 0; i < kNumParams; ++i) v[(size_t)i] = kDefs[i].def;
        for (int i = 0; i < kNumSound; ++i) v[(size_t)i] = kPrograms[k].v[i];
        return v;
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        const double fs = sampleRate > 1000.0 ? sampleRate : 44100.0;
        fs_ = (float)fs;
        engine_.prepare(fs_);
        fx_.prepare(fs_);
        resetPending_.store(true, std::memory_order_release);
    }
    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        if (resetPending_.exchange(false, std::memory_order_acq_rel))
        {
            engine_.reset(); fx_.reset();
            quietUntil_ = clock_ + (uint64_t)(2.0f * fs_);        // no host reports while a project or program loads
            for (bool& r : report_) r = false;
            second_ = -1;
            readParams();
            last_ = modeKey(); lastChord_ = getInt(kChord) != 0; lastHold_ = getInt(kHold) != 0;
            gain_ = -1.0f;
        }
        readParams();
        keyChanges();

        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : nullptr;
        const auto& t = ctx.transport;
        const double bpm = t.tempoValid && t.bpm > 1.0 ? t.bpm : 120.0;
        static const float beats[7] = { 0.25f, 1.0f / 3.0f, 0.5f, 0.75f, 1.0f, 1.5f, 2.0f };
        fx_.p.dlySeconds = std::min(2.0f, beats[getInt(kEchoTime)] * 60.0f / (float)bpm);
        const float vol = get(kVolume) * 0.01f;
        const float target = vol * vol * 2.6f;
        if (gain_ < 0.0f) gain_ = target;

        int pos = 0, e = 0;
        while (pos < ctx.numFrames)
        {
            while (e < ctx.numMidiEvents && ctx.midi[e].sampleOffset <= pos) midi(ctx.midi[e++]);
            const int end = e < ctx.numMidiEvents ? std::min(ctx.midi[e].sampleOffset, ctx.numFrames) : ctx.numFrames;
            const int n = std::min(end - pos, (int)kChunk);
            engine_.render(bufL_, bufR_, n);
            fx_.process(bufL_, bufR_, n);
            for (int i = 0; i < n; ++i)
            {
                gain_ += 0.004f * (target - gain_);
                outL[pos + i] = limit(bufL_[i] * gain_);
                const float r = limit(bufR_[i] * gain_);
                if (outR) outR[pos + i] = r; else outL[pos + i] = 0.5f * (outL[pos + i] + r);
            }
            pos += n;
        }
        while (e < ctx.numMidiEvents) midi(ctx.midi[e++]);
        clock_ += (uint64_t)ctx.numFrames;
        picture(ctx.numFrames);
        sendReports();
    }

    bool formatValue(int index, float plain, std::string& out) override
    {
        const int iv = (int)std::lround(plain);
        char buf[32];
        static const char* names[12] = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" };
        if (index == kSecond) out = kPrograms[std::max(1, std::min(kNumPrograms, iv)) - 1].name;
        else if (index == kSplit) { std::snprintf(buf, sizeof buf, "%s%d", names[((iv % 12) + 12) % 12], iv / 12 - 2); out = buf; }
        else if (index >= kChord2 && index <= kChord8) { if (iv == 0) out = "--"; else { std::snprintf(buf, sizeof buf, "%+d", iv); out = buf; } }
        else return false;
        return true;
    }

    bool presetReportSkips(int i) const { return i >= kNumSound; }     // the lamps report themselves
    Engine& engine() { return engine_; }        // for tests/probe.cpp
    Fx& fx() { return fx_; }

private:
    static constexpr int kChunk = 256;

    static float limit(float x)
    {
        const float a = std::fabs(x);
        if (a <= 0.8f) return x;
        const float o = (a - 0.8f) / 0.19f;
        const float y = 0.8f + 0.19f * o / std::sqrt(1.0f + o * o);
        return x < 0 ? -y : y;
    }
    void midi(const mpc::MidiEvent& m)
    {
        if (m.isNoteOn()) engine_.noteOn(m.note(), m.velocity());
        else if (m.isNoteOff()) engine_.noteOff(m.note());
        else if (m.isPitchBend()) engine_.pitchBend(m.pitchBend());
        else if (m.isAllNotesOff()) engine_.allNotesOff();
        else if (m.isAftertouch()) engine_.pressure(m.note());
        else if (m.isController() && m.controller() == 1) engine_.modWheel(m.controllerValue());
        else if (m.isController() && m.controller() == 64) engine_.holdPedal(m.controllerValue() >= 64);
    }
    void readParams()
    {
        for (int i = 0; i < kNumSound; ++i) engine_.patch[0].v[i] = get(i);
        const int s = std::max(1, std::min(kNumPrograms, getInt(kSecond))) - 1;
        if (s != second_)
        {
            second_ = s;
            for (int i = 0; i < kNumSound; ++i) engine_.patch[1].v[i] = kPrograms[s].v[i];
        }
        FxParams& f = fx_.p;
        f.chorus = getInt(kChorus);
        f.dlyMix = get(kEchoMix); f.dlyFbk = get(kEchoFbk); f.revMix = get(kRevMix); f.revSize = get(kRevSize);
    }
    // Everything that changes which voices a held key owns, packed into one number.
    int modeKey() const
    {
        int k = getInt(kKeyMode) + 3 * getInt(kVoices) + 9 * (getInt(kUnison) != 0) + 18 * (getInt(kChord) != 0);
        return k + 36 * getInt(kSplit) + 36 * 128 * (getInt(kKeyMode) ? getInt(kSecond) : 0);
    }
    void keyChanges()
    {
        const bool chord = getInt(kChord) != 0;
        if (chord && !lastChord_)
        {
            int learned[7];                     // chord hold: switched on with keys down it learns them, else it recalls
            if (engine_.learnChord(learned))
                for (int i = 0; i < 7; ++i) { write(kChord2 + i, (float)learned[i]); engine_.patch[0].v[kChord2 + i] = (float)learned[i]; }
        }
        lastChord_ = chord;
        const int now = modeKey();
        if (now != last_) { last_ = now; engine_.modeChanged(); }
        const bool hold = getInt(kHold) != 0;
        if (hold != lastHold_) { lastHold_ = hold; engine_.holdChanged(); }
    }
    void write(int i, float plain)
    {
        const float before = getNormalised(i);
        set(i, plain);
        if (std::fabs(getNormalised(i) - before) > 1e-6f) report_[i] = true;
    }
    // The picture: the eight voice lamps at the left end of the panel.
    void picture(int frames)
    {
        sinceLamp_ += frames;
        if (sinceLamp_ < (int)(fs_ * 0.05f) || clock_ < quietUntil_) return;
        sinceLamp_ = 0;
        const unsigned m = engine_.lamps();
        write(kPicLampA, (float)(m & 15u));
        write(kPicLampB, (float)(m >> 4));
    }
    void sendReports()      // at most eight a block
    {
        if (clock_ < quietUntil_) return;
        int sent = 0;
        for (int i = 0; i < kNumParams && sent < 8; ++i)
        {
            if (!report_[i]) continue;
            report_[i] = false; ++sent;
            notifyHostParameterChanged(i);
        }
    }

    Engine engine_;
    Fx fx_;
    float fs_ = 44100.0f, gain_ = -1.0f;
    float bufL_[kChunk] = {}, bufR_[kChunk] = {};
    std::atomic<bool> resetPending_{ true };
    uint64_t clock_ = 0, quietUntil_ = 0;
    bool report_[kNumParams] = {}, lastChord_ = false, lastHold_ = false;
    int second_ = -1, last_ = 0, sinceLamp_ = 0;
};

GC_PLUGIN_ENTRY(Jumpz)
