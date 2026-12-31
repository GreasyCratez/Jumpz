// The Volume (parameter 0) of every program, measured on the finished plugin so that this plugin matches the other
// GreasyCratez instruments. Applied last: it replaces the Volume the bank gives, so after a sound change measure again and
// write this file again. Saved projects keep their own Volume. MIT, (c) 2026 GreasyCratez.
#pragma once
#include <cstring>
#include <vector>

namespace gclev
{
struct Level { const char* name; float volume; };
static const Level kLevels[] = {
    { "Kick Door Brass", 53.9f },
    { "Stadium Stab", 66.0f },
    { "Unison Fanfare", 59.7f },
    { "Soft Horns", 52.0f },
    { "Octave Brass", 58.5f },
    { "Fat Fifth Stab", 57.2f },
    { "Synth Horn 4P", 59.7f },
    { "Pulse Brass", 46.0f },
    { "Swell Brass", 50.1f },
    { "Arena Opener", 56.0f },
    { "Silk Ensemble", 54.8f },
    { "Wide Octave Strings", 51.4f },
    { "Cold Cathedral", 52.3f },
    { "PWM Strings", 44.8f },
    { "Slow Horizon", 56.0f },
    { "Glass Ceiling", 56.0f },
    { "Amber Pad", 56.0f },
    { "Sweeping Tide", 54.8f },
    { "Hollow Choir Pad", 46.0f },
    { "Triangle Mist", 51.0f },
    { "Night Drive Pad", 47.6f },
    { "Thunder Bass", 96.0f },
    { "Rubber Pluck Bass", 89.5f },
    { "Sub Floor", 79.6f },
    { "Square Low", 67.2f },
    { "Growl Bass", 89.3f },
    { "Slide Bass", 100.0f },
    { "Two Pole Punch", 83.9f },
    { "Octave Bass", 79.3f },
    { "Sync Bass", 100.0f },
    { "Fat Unison Lead", 51.0f },
    { "Sync Sweep Lead", 66.3f },
    { "Sync Scream", 65.0f },
    { "Soft Flute Lead", 52.3f },
    { "Portamento Siren", 51.0f },
    { "Pulse Lead", 43.6f },
    { "Heavy Octaves", 57.2f },
    { "Whistle Lead", 100.0f },
    { "Ring Road Lead", 54.8f },
    { "Electric Keys", 68.3f },
    { "Clav Snap", 78.0f },
    { "Poly Pluck", 86.8f },
    { "Toy Organ", 49.8f },
    { "Full Organ", 41.1f },
    { "Bell Tower", 63.5f },
    { "Music Box", 68.0f },
    { "Harpsi Saw", 69.0f },
    { "Double Brass Strings", 43.6f },
    { "Double Octave Stack", 46.6f },
    { "Split Bass Brass", 62.2f },
    { "Split Bass Lead", 58.5f },
    { "Split Pluck Pad", 49.8f },
    { "Double Pad Glass", 44.8f },
    { "One Finger Minor", 46.9f },
    { "Ninth Chord Hit", 69.0f },
    { "Stacked Fifths", 44.6f },
    { "Sample Hold Robot", 59.7f },
    { "Random Arcade", 47.8f },
    { "Ocean Wind", 95.8f },
    { "Helicopter", 100.0f },
    { "Rising Alarm", 63.5f },
    { "Deep Space Drone", 52.3f },
    { "Low Riser", 61.0f },
    { "Plain Start", 50.9f },
};

inline float volume(const char* name, float otherwise)
{
    for (const Level& l : kLevels) if (std::strcmp(l.name, name) == 0) return l.volume;
    return otherwise;
}
inline std::vector<float> level(const char* name, std::vector<float> v)
{
    if (!v.empty()) v[0] = volume(name, v[0]);
    return v;
}
}
