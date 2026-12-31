// probe.cpp - drives the real plugin class and measures it.  probe core | programs [wav] | speed
// Every check prints its number; a failed check is counted and makes the exit code 1.
// SPDX-License-Identifier: MIT
#define GC_PLUGIN_ENTRY(PluginClass)
#include "../src/Jumpz.cpp"

#include <algorithm>
#include <chrono>
#include <complex>
#include <cstdlib>
#include <functional>
#include <string>

namespace {
int fails = 0, checks = 0;
void check(const char* what, bool ok, const std::string& detail)
{
    ++checks; if (!ok) ++fails;
    std::printf("%s %-58s %s\n", ok ? "ok  " : "FAIL", what, detail.c_str());
}
std::string F(const char* fmt, double a, double b = 0, double c = 0, double d = 0)
{
    char s[200]; std::snprintf(s, sizeof s, fmt, a, b, c, d); return s;
}



struct Rig
{
    Jumpz s;
    double fs;
    int block;
    std::vector<mpc::MidiEvent> queue;
    std::vector<float> L, R;
    explicit Rig(double rate = 44100.0, int blk = 128) : fs(rate), block(blk) { s.prepare(rate, 512); run(0.01); clear(); }
    void set(int i, float v) { s.set(i, v); }
    void init()     // one plain saw, filter open, no drift, no pan
    {
        for (int i = 0; i < kNumSound; ++i) set(i, kDefs[i].def);
        set(kDrift, 0); set(kSpread, 0); set(kDetune, 0); set(kSaw2, 0); set(kMixFull, 0); set(kCutoff, 10); set(kReso, 0); set(kEnvMod, 0);
        set(kTrack, 0); set(kAA, 0); set(kAS, 10); set(kAR, 1);
        run(0.05); clear();
    }
    void on(int n, int v = 100) { queue.push_back(mpc::MidiEvent::noteOn(0, n, v)); }
    void off(int n) { queue.push_back(mpc::MidiEvent::noteOff(0, n)); }
    void cc(int c, int v) { queue.push_back(mpc::MidiEvent::cc(0, c, v)); }
    void bend() { mpc::MidiEvent e; e.data[0] = 0xE0; e.data[1] = 127; e.data[2] = 127; e.size = 3; queue.push_back(e); }
    void clear() { L.clear(); R.clear(); }
    void step(int n)
    {
        std::vector<float> l((size_t)n), r((size_t)n);
        float* out[2] = { l.data(), r.data() };
        mpc::ProcessContext c;
        c.outputs = out; c.numOutputs = 2; c.numFrames = n; c.sampleRate = fs;
        c.midi = queue.data(); c.numMidiEvents = (int)queue.size();
        s.process(c);
        queue.clear();
        L.insert(L.end(), l.begin(), l.end()); R.insert(R.end(), r.begin(), r.end());
    }
    void run(double seconds) { long n = (long)(seconds * fs); while (n > 0) { const int k = (int)std::min<long>(n, block); step(k); n -= k; } }
    std::vector<float> take(double seconds) { clear(); run(seconds); return L; }
};

double rms(const std::vector<float>& x, size_t a = 0, size_t b = (size_t)-1)
{
    b = std::min(b, x.size()); double s = 0; for (size_t i = a; i < b; ++i) s += (double)x[i] * x[i];
    return std::sqrt(s / std::max<size_t>(1, b - a));
}
double peak(const std::vector<float>& x) { double p = 0; for (float v : x) p = std::max(p, (double)std::fabs(v)); return p; }
double dB(double v) { return 20.0 * std::log10(std::max(v, 1e-12)); }
// amplitude of the component at f (Hann window)
double tone(const std::vector<float>& x, double fs, double f)
{
    const size_t n = x.size(); double re = 0, im = 0, w = 0;
    for (size_t i = 0; i < n; ++i)
    {
        const double h = 0.5 - 0.5 * std::cos(6.283185307 * i / (n - 1));
        re += h * x[i] * std::cos(6.283185307 * f * i / fs); im += h * x[i] * std::sin(6.283185307 * f * i / fs); w += h;
    }
    return 2.0 * std::sqrt(re * re + im * im) / w;
}
// the frequency near f0 (within +-span cents) with the most energy
double findHz(const std::vector<float>& x, double fs, double f0, double span = 80)
{
    double best = 0, at = 0;
    for (double c = -span; c <= span; c += 4) { const double a = tone(x, fs, f0 * std::pow(2.0, c / 1200)); if (a > best) best = a, at = c; }
    double lo = at - 4, hi = at + 4;
    for (int i = 0; i < 30; ++i)
    {
        const double m1 = lo + (hi - lo) / 3, m2 = hi - (hi - lo) / 3;
        if (tone(x, fs, f0 * std::pow(2.0, m1 / 1200)) < tone(x, fs, f0 * std::pow(2.0, m2 / 1200))) lo = m1; else hi = m2;
    }
    return f0 * std::pow(2.0, 0.5 * (lo + hi) / 1200);
}
double cents(double f, double ref) { return 1200.0 * std::log2(f / ref); }
double noteHz(int n) { return 440.0 * std::pow(2.0, (n - 69) / 12.0); }

void fft(std::vector<std::complex<double>>& a)
{
    const size_t n = a.size();
    for (size_t i = 1, j = 0; i < n; ++i) { size_t bit = n >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit; if (i < j) std::swap(a[i], a[j]); }
    for (size_t len = 2; len <= n; len <<= 1)
    {
        const std::complex<double> wl = std::polar(1.0, -6.283185307179586 / len);
        for (size_t i = 0; i < n; i += len)
        {
            std::complex<double> w(1);
            for (size_t k = 0; k < len / 2; ++k) { auto u = a[i + k], v = a[i + k + len / 2] * w; a[i + k] = u + v; a[i + k + len / 2] = u - v; w *= wl; }
        }
    }
}
std::vector<double> spectrum(const std::vector<float>& x, size_t from, size_t n)
{
    std::vector<std::complex<double>> a(n);
    for (size_t i = 0; i < n; ++i)
    {
        const double p = 6.283185307179586 * i / n;      // Blackman-Harris
        const double w = 0.35875 - 0.48829 * std::cos(p) + 0.14128 * std::cos(2 * p) - 0.01168 * std::cos(3 * p);
        a[i] = x[from + i] * w;
    }
    fft(a);
    std::vector<double> m(n / 2);
    for (size_t i = 0; i < n / 2; ++i) m[i] = std::abs(a[i]) / (n * 0.35875 / 2);
    return m;
}
// the biggest jump of the second difference: a step or a cut shows as a spike far above the signal's own
double jolt(const std::vector<float>& x, size_t a, size_t b)
{
    double m = 0; b = std::min(b, x.size());
    for (size_t i = std::max<size_t>(a, 2); i < b; ++i) m = std::max(m, std::fabs((double)x[i] - 2.0 * x[i - 1] + x[i - 2]));
    return m;
}
void writeWav(const std::string& path, const std::vector<float>& l, const std::vector<float>& r, int fs)
{
    FILE* f = std::fopen(path.c_str(), "wb"); if (!f) return;
    const uint32_t n = (uint32_t)l.size(), bytes = n * 4;
    auto u32 = [f](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [f](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 1, 4, f); u32(36 + bytes); std::fwrite("WAVEfmt ", 1, 8, f); u32(16); u16(1); u16(2); u32((uint32_t)fs); u32((uint32_t)fs * 4); u16(4); u16(16);
    std::fwrite("data", 1, 4, f); u32(bytes);
    for (uint32_t i = 0; i < n; ++i) for (float v : { l[i], r[i] }) u16((uint16_t)(int16_t)std::lround(std::max(-1.0f, std::min(1.0f, v)) * 32767.0f));
    std::fclose(f);
}


float incHz(Rig& g, int voice, int osc) { const Voice& v = g.s.engine().voice(voice); return (float)((osc ? v.inc2 : v.inc1) * g.fs); }
int newest(Rig& g) { int b = 0; for (int i = 1; i < 8; ++i) if (g.s.engine().voice(i).age > g.s.engine().voice(b).age) b = i; return b; }
int gated(Rig& g) { int n = 0; for (int i = 0; i < 8; ++i) n += g.s.engine().voice(i).gate; return n; }

void oscTests()
{
    for (double rate : { 44100.0, 48000.0, 96000.0 })
    {
        double worst = 0;
        for (int note : { 36, 69, 93 }) { Rig g(rate); g.init(); g.on(note); g.run(0.3); auto x = g.take(1.0); worst = std::max(worst, std::fabs(cents(findHz(x, rate, noteHz(note), 30), noteHz(note)))); }
        check("pitch in tune (no drift)", worst < 1.5, F("%.0f Hz: worst %.2f cents", rate, worst));
    }
    for (int oct : { 0, 1, 3, 4 })
    {
        Rig g; g.init(); g.set(kFreq1, (float)oct); g.on(57); g.run(0.3); auto x = g.take(1.0); const double want = 220.0 * std::pow(2.0, oct - 2);
        check("osc 1 range 32' to 2'", std::fabs(cents(findHz(x, g.fs, want, 30), want)) < 2, F("%.2f Hz", findHz(x, g.fs, want, 30)));
    }
    {   Rig g; g.init(); g.set(kSaw1, 0); g.on(57); g.run(0.3); auto x = g.take(1.0);
        const double h1 = tone(x, g.fs, 220), h2 = tone(x, g.fs, 440), h3 = tone(x, g.fs, 660);
        check("saw and pulse off = triangle", h2 < 0.02 * h1 && std::fabs(h3 / h1 - 1.0 / 9.0) < 0.03, F("H2/H1 %.4f, H3/H1 %.3f", h2 / h1, h3 / h1)); }
    for (double w : { 50.0, 25.0, 10.0 })
    {
        Rig g; g.init(); g.set(kSaw1, 0); g.set(kPulse1, 1); g.set(kPw, (float)w); g.on(45); g.run(0.3); auto x = g.take(1.0);
        const double want = std::fabs(std::cos(3.14159265 * w / 100)), got = tone(x, g.fs, 220) / tone(x, g.fs, 110);
        check("pulse width", std::fabs(got - want) < 0.05, F("%.0f %%: H2/H1 %.3f (theory %.3f)", w, got, want));
    }
    {   // detune in cents
        Rig g; g.init(); g.set(kDetune, 25); g.set(kSaw2, 1); g.set(kMixFull, 1); g.set(kMix1, 0); g.on(69); g.run(0.3); auto x = g.take(1.0);
        check("osc 2 detune", std::fabs(cents(findHz(x, g.fs, 440, 60), 440) - 25) < 1.5, F("%.2f cents", cents(findHz(x, g.fs, 440, 60), 440))); }
    {   // hard sync: oscillator 2 takes oscillator 1's pitch; the envelope sweeps its spectrum
        Rig g; g.init(); g.set(kSync, 1); g.set(kSaw2, 1); g.set(kMixFull, 1); g.set(kMix1, 0); g.set(kFreq2, 19); g.on(45); g.run(0.3); auto x = g.take(1.0);
        const double f = findHz(x, g.fs, 110, 30);
        check("sync: period is oscillator 1's", std::fabs(cents(f, 110)) < 2 && tone(x, g.fs, 110) > 0.01, F("%.2f Hz", f));
        Rig h; h.init(); h.set(kSync, 1); h.set(kFEnv, 1); h.set(kFEnvAmt, 8); h.set(kFA, 0); h.set(kFD, 8); h.set(kFS, 0); h.set(kSaw2, 1); h.set(kMixFull, 1); h.set(kMix1, 0); h.on(45);
        double top0 = 0, top1 = 0; auto bright = [&](std::vector<float>& y) { auto s = spectrum(y, 0, 4096); double a = 0, b = 0; for (size_t i = 1; i < s.size(); ++i) { a += s[i] * s[i] * i; b += s[i] * s[i]; } return a / b * h.fs / 4096; };
        h.run(0.02); auto a = h.take(0.1); top0 = bright(a); h.run(3.0); auto b = h.take(0.1); top1 = bright(b);
        check("sync sweep by the filter envelope", top0 > 1.5 * top1, F("centroid %.0f Hz -> %.0f Hz", top0, top1)); }
    for (int mode = 0; mode < 4; ++mode)
    {
        Rig g; g.init(); g.set(kSaw1, mode == 1 ? 0 : 1); if (mode >= 1) g.set(kPulse1, 1); if (mode == 1) g.set(kPw, 20);
        if (mode == 3) { g.set(kSync, 1); g.set(kSaw2, 1); g.set(kMixFull, 1); g.set(kMix1, 0); g.set(kFreq2, 19); g.set(kPulse1, 0); }
        g.on(96); g.run(0.1); auto x = g.take(0.8); const size_t n = 32768; auto s = spectrum(x, 0, n);
        const double f0 = noteHz(96), bin = g.fs / n; double top = 0, junk = 0, at = 0;
        for (size_t i = 8; i < n / 2; ++i) { const double f = i * bin, d = std::fabs(f - std::floor(f / f0 + 0.5) * f0); if (d < 8) top = std::max(top, s[i]); else if (f < 16000 && s[i] > junk) junk = s[i], at = f; }
        const char* nm[4] = { "saw", "pulse 20 %", "saw + pulse", "sync" };
        check((std::string("aliasing at C7: ") + nm[mode]).c_str(), dB(junk / top) < (mode == 3 ? -40 : -45), F("%.1f dB (at %.0f Hz)", dB(junk / top), at));
    }
}

// level of one harmonic through the filter against the open filter
double filterGain(bool four, float cut, float res, int note, int harm)
{
    Rig a; a.init(); a.on(note); a.run(0.3); auto x = a.take(0.5);
    Rig b; b.init(); b.set(kPole4, four); b.set(kCutoff, cut); b.set(kReso, res); b.on(note); b.run(0.3); auto y = b.take(0.5);
    const double f = noteHz(note) * harm;
    return dB(tone(y, 44100, f) / tone(x, 44100, f));
}
void filterTests()
{
    const float cut = 5.0f;   // 16 * 2^5.25 = 609 Hz
    for (int four = 0; four < 2; ++four)
    {
        const double a = filterGain(four, cut, 0, 33, 44), b = filterGain(four, cut, 0, 33, 88);   // 2.4 and 4.8 kHz
        const double slope = a - b;
        check(four ? "4 pole slope" : "2 pole slope", four ? slope > 20 && slope < 27 : slope > 10 && slope < 15, F("%.1f dB per octave (2.4 to 4.8 kHz, cutoff 609 Hz)", slope));
    }
    for (int four = 0; four < 2; ++four)
    {   // no input: does it ring on its own?
        Rig g; g.init(); g.set(kMix1, 0); g.set(kPole4, (float)four); g.set(kCutoff, 6); g.set(kReso, 10); g.on(60); g.run(1.0); auto x = g.take(0.5);
        const double r = rms(x);
        check(four ? "4 pole self-oscillates at full resonance" : "2 pole does not self-oscillate", four ? r > 0.005 && peak(x) < 1.0 : r < 0.002, F("rms %.5f, peak %.3f", r, peak(x)));
    }
    {   const double peak2 = filterGain(false, cut, 8, 33, 11);     // 605 Hz
        check("resonance lifts the corner", peak2 > 6, F("%.1f dB at the corner, resonance 8", peak2)); }
    {   const double t = filterGain(false, 3, 0, 69, 4);
        Rig a; a.init(); a.set(kTrack, 1); a.set(kCutoff, 5); a.on(72); a.run(0.3); auto x = a.take(0.5);
        Rig b; b.init(); b.set(kTrack, 0); b.set(kCutoff, 5); b.on(72); b.run(0.3); auto y = b.take(0.5);
        check("track opens the filter with the keys", rms(x) > rms(y) * 1.1, F("tracked %.1f dB, fixed %.1f dB", dB(rms(x)), dB(rms(y)))); (void)t; }
}

void envTests()
{
    auto timeTo = [](std::vector<float>& x, double level, bool rising) { for (size_t i = 0; i + 64 < x.size(); i += 16) { double p = 0; for (size_t j = i; j < i + 441 && j < x.size(); ++j) p = std::max(p, (double)std::fabs(x[j])); if (rising ? p >= level : p <= level) return i / 44100.0; } return 99.0; };
    for (float v : { 4.5f, 6.5f })
    {
        Rig g; g.init(); g.set(kAA, v); g.on(69); g.run(6.0); auto x = g.L; const double full = peak(x), t = timeTo(x, 0.9 * full, true);
        const double want = attackSec(v);
        check("attack time", t > 0.5 * want && t < 1.5 * want, F("setting %.0f: %.3f s (nominal %.3f)", v, t, want));
    }
    {   Rig g; g.init(); g.set(kAR, 5); g.on(69); g.run(0.3); auto s = g.take(0.2); g.off(69); auto x = g.take(2.0); const double t = timeTo(x, peak(s) * 0.01, false), want = decaySec(5);
        check("release to -40 dB", t > 0.6 * want && t < 1.4 * want, F("%.3f s (nominal %.3f)", t, want)); }
    {   Rig g; g.init(); g.set(kAD, 4); g.set(kAS, 5); g.on(69); g.run(1.5); auto x = g.take(0.3); Rig h; h.init(); h.on(69); h.run(1.5); auto y = h.take(0.3);
        check("sustain level (squared law)", std::fabs(rms(x) / rms(y) - 0.25) < 0.04, F("%.3f of full", rms(x) / rms(y))); }
}

void keyTests()
{
    for (int choice = 0; choice < 3; ++choice)
    {
        Rig g; g.init(); g.set(kVoices, (float)choice); g.run(0.05); for (int i = 0; i < 12; ++i) g.on(40 + i); g.run(0.2);
        check("voice count", gated(g) == 4 + 2 * choice, F("%.0f of 12 keys held: %.0f voices", 4 + 2 * choice, gated(g)));
    }
    {   Rig g; g.init(); g.set(kUnison, 1); g.set(kUniSpread, 50); g.run(0.05); g.on(60); g.run(0.3);
        double lo = 1e9, hi = -1e9; for (int i = 0; i < 8; ++i) { const double c = cents(incHz(g, i, 0), noteHz(60)); lo = std::min(lo, c); hi = std::max(hi, c); }
        check("unison: eight voices, spread", gated(g) == 8 && hi - lo > 15 && hi - lo < 30, F("%.0f voices, %.1f cents wide", gated(g), hi - lo));
        g.on(67); g.run(0.1); const double a = incHz(g, 0, 0); g.off(67); g.run(0.1); const double b = incHz(g, 0, 0);
        check("unison: last note priority and fall back", std::fabs(cents(a, noteHz(67))) < 20 && std::fabs(cents(b, noteHz(60))) < 20, F("%.1f then %.1f Hz", a, b));
        g.off(60); g.run(0.5); check("unison: all off", gated(g) == 0, F("%.0f gated", gated(g))); }
    {   // polyphonic portamento: two voices glide apart, each from its own last note
        Rig g; g.init(); g.set(kVoices, 0); g.set(kPorta, 6); g.run(0.05); for (int n : { 48, 52, 55, 59 }) g.on(n); g.run(3.0); for (int n : { 48, 52, 55, 59 }) g.off(n); g.run(0.1);
        for (int n : { 72, 76, 79, 83 }) g.on(n); g.run(0.05); int moving = 0; std::string d;
        for (int i = 0; i < 4; ++i) { const float p = g.s.engine().voice(i).pitch, t = g.s.engine().voice(i).target; moving += t - p > 3; d += F(" %.1f/%.0f", p, t); }
        check("polyphonic portamento", moving == 4, "pitch/target" + d); g.run(8.0);
        check("portamento arrives", std::fabs(g.s.engine().voice(0).pitch - g.s.engine().voice(0).target) < 0.1, F("off by %.3f semitones", g.s.engine().voice(0).target - g.s.engine().voice(0).pitch)); }
    {   Rig g; g.init(); g.on(48); g.on(52); g.on(55); g.run(0.1); g.set(kChord, 1); g.run(0.1); g.off(48); g.off(52); g.off(55); g.run(0.3);
        g.on(60); g.run(0.2);
        int c = 0, e = 0, gg = 0; for (int i = 0; i < 8; ++i) { const int n = g.s.engine().voice(i).gate ? g.s.engine().voice(i).note : -1; c += n == 60; e += n == 64; gg += n == 67; }
        check("chord: learns held keys, one key plays them", c && e && gg && c + e + gg == 8, F("C %.0f, E %.0f, G %.0f voices; chord2 %.0f", c, e, gg, g.s.getInt(kChord2))); }
    {   Rig g; g.init(); g.set(kHold, 1); g.run(0.05); g.on(60); g.run(0.1); g.off(60); g.run(0.5); const int a = gated(g); g.set(kHold, 0); g.run(0.2);
        check("hold keeps and then releases", a == 1 && gated(g) == 0, F("%.0f held, %.0f after", a, gated(g))); }
    {   Rig g; g.init(); g.set(kKeyMode, 1); g.set(kSecond, 11); g.run(0.05); g.on(60); g.run(0.2);
        int a = 0, b = 0; for (int i = 0; i < 8; ++i) if (g.s.engine().voice(i).gate) (g.s.engine().voice(i).layer ? b : a)++;
        check("double: one key, both parts", a == 1 && b == 1, F("upper %.0f, lower %.0f", a, b));
        g.off(60); g.set(kKeyMode, 2); g.set(kSplit, 60); g.run(0.2); g.on(48); g.run(0.1); const int low = g.s.engine().voice(newest(g)).layer; g.on(72); g.run(0.1);
        check("split: below = lower, above = upper", low == 1 && g.s.engine().voice(newest(g)).layer == 0, F("layer of 48: %.0f, of 72: %.0f", low, g.s.engine().voice(newest(g)).layer));
        g.off(48); g.off(72); g.run(1.0); check("no hanging voice after split", gated(g) == 0, F("%.0f", gated(g))); }
    {   Rig g; g.init(); g.on(60); g.run(0.1); g.set(kUnison, 1); g.run(0.1); g.set(kKeyMode, 1); g.run(0.1); g.set(kVoices, 0); g.run(0.1); g.off(60); g.run(1.0);
        check("mode changes under a held key leave nothing hanging", gated(g) == 0 && rms(g.take(0.2)) < 1e-4, F("%.0f gated", gated(g))); }
    {   Rig g; g.init(); g.on(69); g.run(0.3); g.bend(); g.run(0.3); auto x = g.take(0.5);
        check("pitch bend 2 semitones", std::fabs(cents(findHz(x, g.fs, 493.88, 60), 493.88)) < 4, F("%.1f Hz", findHz(x, g.fs, 493.88, 60))); }
    {   Rig g; g.init(); g.set(kDrift, 100); g.run(0.05); for (int i = 0; i < 8; ++i) g.on(60 + 0 * i), g.on(61 + i); g.run(0.5);
        double lo = 1e9, hi = -1e9; for (int i = 0; i < 8; ++i) if (g.s.engine().voice(i).gate) { const double c = cents(incHz(g, i, 0), noteHz(g.s.engine().voice(i).note)); lo = std::min(lo, c); hi = std::max(hi, c); }
        check("drift: voices differ, but stay close", hi - lo > 4 && hi - lo < 30, F("%.1f cents between voices", hi - lo)); }
}

void safetyTests()
{
    {   // the same audio for any block size
        std::vector<float> ref; double worst = 0;
        for (int blk : { 512, 1, 37 })
        {
            Rig g(44100, blk); g.init(); g.set(kChorus, 1); g.set(kPulse1, 1); g.set(kPwDepth, 5); g.set(kCutoff, 6); g.set(kEnvMod, 3); g.set(kDrift, 30);
            g.s.reset(); g.run(0.0); g.queue.clear(); g.on(48); g.on(60); g.clear();
            for (int n = 0; n < 44100;) { const int k = std::min(blk, 44100 - n); g.step(k); n += k; }
            if (ref.empty()) ref = g.L; else for (size_t i = 0; i < ref.size(); ++i) worst = std::max(worst, (double)std::fabs(ref[i] - g.L[i]));
        }
        check("block sizes 1, 37 and 512 agree", worst < 0.01, F("largest difference %.5f", worst));
    }
    struct M { int id; float a, b; };
    for (M m : { M{ kVolume, 40, 90 }, M{ kCutoff, 4, 8 }, M{ kReso, 0, 7 }, M{ kPole4, 0, 1 }, M{ kEnvMod, 0, 5 }, M{ kPw, 20, 80 }, M{ kDetune, -20, 20 }, M{ kMixHalf, 0, 1 },
                 M{ kSpread, 0, 100 }, M{ kBalance, -30, 30 }, M{ kChorus, 0, 1 }, M{ kChorus, 1, 2 }, M{ kEchoMix, 0, 50 }, M{ kRevMix, 0, 50 }, M{ kTune, -50, 50 }, M{ kTrack, 0, 1 } })
    {
        // a triangle-only voice through a half open filter is smooth, so a step stands out
        Rig g; g.init(); g.set(kSaw1, 0); g.set(kCutoff, 6); g.on(45); g.run(0.5); g.clear();
        g.set(m.id, m.a); g.run(0.5); const double base = jolt(g.L, 4410, g.L.size());
        g.clear(); for (int i = 0; i < 8; ++i) { g.set(m.id, i & 1 ? m.a : m.b); g.run(0.0613); }
        const double got = jolt(g.L, 2, g.L.size());
        check((std::string("no click moving ") + kDefs[m.id].name).c_str(), got < std::max(0.02, base * 4), F("jolt %.4f (still %.4f)", got, base));
    }
    {   // stealing
        Rig g; g.init(); g.set(kSaw1, 0); g.set(kVoices, 0); g.run(0.05); for (int i = 0; i < 4; ++i) g.on(48 + i * 3); g.run(0.5); auto s = g.take(0.3); const double base = jolt(s, 2, s.size());
        g.clear(); g.on(70); g.run(0.3); const double got = jolt(g.L, 2, g.L.size());
        check("voice stealing does not click", got < std::max(0.03, base * 4), F("jolt %.4f (before %.4f)", got, base));
    }
    {   Rig g; g.init(); g.set(kRevMix, 40); g.on(48); g.run(0.5); g.off(48); g.run(12.0); auto x = g.take(1.0);
        check("silence after the notes end", peak(x) < 1e-5, F("peak %.2e", peak(x))); }
    {   // everything at its worst stays bounded
        Rig g; g.init(); g.set(kUnison, 1); g.set(kReso, 10); g.set(kPole4, 1); g.set(kNoise, 1); g.set(kMixFull, 1); g.set(kSaw2, 1); g.set(kXmod, 10); g.set(kSync, 1); g.set(kFEnv, 1); g.set(kFEnvAmt, 10); g.set(kEnvMod, 10); g.set(kFreqDepth, 10); g.set(kFmFilter, 1); g.set(kPulse1, 1); g.set(kPwDepth, 10); g.set(kFreq1, 5); g.set(kFreq2, 48); g.set(kVolume, 100);
        g.on(108, 127); g.run(2.0); bool fin = true; for (float v : g.L) fin = fin && std::isfinite(v);
        check("extreme settings stay finite and bounded", fin && peak(g.L) <= 1.0, F("peak %.3f", peak(g.L))); }
    {   Jumpz a, b; uint32_t seed = 77; for (int i = 0; i < kNumParams; ++i) { seed = seed * 1664525u + 1013904223u; a.setNormalised(i, (float)(seed >> 8) / 16777216.0f); }
        const auto st = a.internalSaveState(); std::string bad; if (!b.internalLoadState(st.data(), st.size())) bad = " load";
        for (int i = 0; i < kNumSound; ++i) if (std::fabs(a.get(i) - b.get(i)) > 1e-4f) bad += std::string(" ") + kDefs[i].id;
        check("state round trip", bad.empty(), bad.empty() ? "every parameter back" : bad); }
}

void programTests(bool wavs)
{
    std::FILE* f = std::fopen("build/levels.txt", "w");
    double lo = 1e9, hi = -1e9, worstPeak = 0; std::string bad, loName, hiName;
    for (int k = 0; k < kNumPrograms; ++k)
    {
        Rig g; g.s.setProgram(k); g.run(0.05); g.clear();
        const bool chord = g.s.getBool(kChord), split = g.s.getInt(kKeyMode) == 2;
        const int base = g.s.getInt(kFreq1) < 2 ? 40 : 52;
        g.on(base, 100); if (!chord) { g.on(base + 7, 100); g.on(split ? 67 : base + 12, 100); g.on(split ? 71 : base + 16, 100); }
        g.run(split || g.s.get(kAA) < 5 ? 2.0 : 5.0);
        g.off(base); g.off(base + 7); g.off(base + 12); g.off(base + 16); g.off(67); g.off(71); g.run(0.5);
        double best = 0; for (size_t at = 0; at + 17640 < g.L.size(); at += 4410) { double s = 0; for (size_t i = at; i < at + 17640; ++i) s += 0.5 * ((double)g.L[i] * g.L[i] + (double)g.R[i] * g.R[i]); best = std::max(best, s / 17640); }
        const double l = 10 * std::log10(best + 1e-20), pk = std::max(peak(g.L), peak(g.R));
        bool finite = true; for (float v : g.L) if (!std::isfinite(v)) finite = false;
        if (!finite || l < -45) bad += std::string(" ") + kPrograms[k].name;
        if (f) std::fprintf(f, "%s %.2f %.4f\n", kPrograms[k].name, l, pk);
        if (l < lo) lo = l, loName = kPrograms[k].name;
        if (l > hi) hi = l, hiName = kPrograms[k].name;
        worstPeak = std::max(worstPeak, pk);
    }
    if (f) std::fclose(f);
    check("64 programs sound and stay finite", bad.empty(), bad);
    check("program levels within 15 dB (gc_levels.h sets them by loudness)", hi - lo <= 15.0, F("%.1f .. %.1f dB ", lo, hi) + loName + " / " + hiName);
    check("program peaks under 0.9 with four notes", worstPeak < 0.9, F("%.3f", worstPeak));
    if (wavs)
    {
        const struct { const char* file; const char* prog; int notes[4]; } demo[] = {
            { "brass", "Kick Door Brass", { 48, 55, 60, 64 } }, { "bass", "Thunder Bass", { 36, 0, 0, 0 } }, { "lead", "Fat Unison Lead", { 72, 0, 0, 0 } },
            { "sync", "Sync Sweep Lead", { 48, 0, 0, 0 } }, { "pad", "Slow Horizon", { 48, 55, 63, 70 } }, { "chord", "Silk Ensemble", { 52, 59, 64, 68 } } };
        for (auto& d : demo)
        {
            Rig g; int n0 = 0; for (int k = 0; k < kNumPrograms; ++k) if (std::string(kPrograms[k].name) == d.prog) n0 = k;
            g.s.setProgram(n0); g.run(0.05); g.clear();
            for (int r = 0; r < 4; ++r) { const int up = r == 2 ? 5 : r == 1 ? 3 : 0; for (int n : d.notes) if (n) g.on(n + up); g.run(1.4); for (int n : d.notes) if (n) g.off(n + up); g.run(0.3); }
            g.run(1.0);
            writeWav(std::string("build/demos/") + d.file + ".wav", g.L, g.R, 44100);
            auto s = spectrum(g.L, 22050, 32768); double a = 0, b = 0; for (size_t i = 1; i < s.size(); ++i) { a += s[i] * s[i] * i; b += s[i] * s[i]; }
            std::printf("demo %-6s %-18s peak %.3f rms %.1f dB, centroid %.0f Hz\n", d.file, d.prog, peak(g.L), dB(rms(g.L)), a / b * 44100.0 / 32768);
        }
    }
}

void speedTest()
{
    double worst = 0;
    for (int mode = 0; mode < 2; ++mode)
    {
        double best = 1e9;
        for (int rep = 0; rep < 4; ++rep)
        {
            Rig g(44100, 128); g.init(); g.set(kPole4, 1); g.set(kSaw2, 1); g.set(kMixFull, 1); g.set(kPulse1, 1); g.set(kNoise, 1); g.set(kSync, 1); g.set(kReso, 6); g.set(kCutoff, 7); g.set(kSpread, 60); g.set(kDrift, 40);
            if (mode) { g.set(kKeyMode, 1); g.set(kChorus, 1); g.set(kEchoMix, 30); g.set(kRevMix, 30); }
            g.run(0.05); for (int i = 0; i < 8; ++i) g.on(40 + i * 5); g.run(0.5);
            const auto t0 = std::chrono::steady_clock::now();
            for (int i = 0; i < 3445; ++i) { g.step(128); if ((i & 63) == 0) g.clear(); }
            best = std::min(best, std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
        }
        check(mode ? "CPU, eight voices, double and effects" : "CPU, eight voices, 4 pole and sync", best / 10.0 < 0.03, F("%.2f %% of one core", best * 10.0));
    }
    (void)worst;
}
}  // namespace

int main(int argc, char** argv)
{
    const std::string what = argc > 1 ? argv[1] : "core";
    if (what == "core") { oscTests(); filterTests(); envTests(); }
    else if (what == "more") { keyTests(); safetyTests(); }
    else if (what == "programs") programTests(argc > 2);
    else if (what == "speed") speedTest();
    std::printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
