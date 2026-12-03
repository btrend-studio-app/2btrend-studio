"""Music bed.

get_music_bed() is the single swappable entry point for music.
v1 generates a royalty-free ambient bed LOCALLY with numpy
(no download, no API, no licensing problem). The result is cached
to disk and reused.

To switch to a paid music model later:
  1. Fill engines.music.music_model in config.yaml
  2. Set engines.music.active to "music-model"
  3. Implement _generate_with_model() below.
The contract: return a path to a WAV file of any length; the mixer
loops it under the voiceover.
"""

import os

import numpy as np

SAMPLE_RATE = 44100
BAR_SECONDS = 4.0

# Am - F - G - Em, warm and neutral for ads.
CHORDS = [
    [220.00, 261.63, 329.63],   # Am
    [174.61, 220.00, 261.63],   # F
    [196.00, 246.94, 293.66],   # G
    [164.81, 196.00, 246.94],   # Em
]

# Mood presets for the local library. Everything is synthesized
# locally - no downloads, no licensing problems.
MOODS = {
    "calm": {"bar": 4.0, "chords": CHORDS, "pluck_prob": 0.45,
             "shaker": 0.03, "pluck_octave": 2.0, "desc": "هادي"},
    "energetic": {
        "bar": 2.0,
        "chords": [[261.63, 329.63, 392.00], [196.00, 246.94, 293.66],
                   [220.00, 261.63, 329.63], [174.61, 220.00, 261.63]],
        "pluck_prob": 0.75, "shaker": 0.06, "pluck_octave": 2.0,
        "desc": "حماسي"},
    "religious": {
        # Hijaz-flavoured drone, slow and sparse, no percussion.
        "bar": 6.0,
        "chords": [[146.83, 220.00, 293.66], [155.56, 233.08, 311.13]],
        "pluck_prob": 0.22, "shaker": 0.0, "pluck_octave": 2.0,
        "desc": "ديني"},
}


def _pad_chord(freqs, seconds, sr):
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    out = np.zeros_like(t)
    for f in freqs:
        # soft stack: fundamental + a quiet detuned octave
        out += 0.5 * np.sin(2 * np.pi * f * t)
        out += 0.15 * np.sin(2 * np.pi * f * 2.003 * t)
    # gentle swell envelope
    env = np.sin(np.pi * t / seconds) ** 0.7
    return out * env


def _bass(root, seconds, sr):
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    sig = np.sin(2 * np.pi * (root / 2.0) * t)
    env = np.sin(np.pi * t / seconds) ** 0.5
    return 0.6 * sig * env


def _pluck(freq, start, length, total, sr):
    n = int(sr * total)
    out = np.zeros(n)
    i0 = int(sr * start)
    i1 = min(n, i0 + int(sr * length))
    tt = np.linspace(0, (i1 - i0) / sr, i1 - i0, endpoint=False)
    out[i0:i1] = np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 6.0)
    return 0.25 * out


def _generate_local(path, mood="calm", seconds=48.0, sr=SAMPLE_RATE):
    p = MOODS.get(mood, MOODS["calm"])
    bar_seconds = p["bar"]
    chords = p["chords"]
    rng = np.random.default_rng(7)  # deterministic
    n_bars = int(round(seconds / bar_seconds))
    mix = np.zeros(int(sr * n_bars * bar_seconds))
    for bar in range(n_bars):
        chord = chords[bar % len(chords)]
        s = bar * bar_seconds
        seg = slice(int(sr * s), int(sr * (s + bar_seconds)))
        mix[seg] += _pad_chord(chord, bar_seconds, sr)
        mix[seg] += _bass(chord[0], bar_seconds, sr)
        # sparse arpeggio plucks on eighth notes
        for step in range(8):
            if rng.random() < p["pluck_prob"]:
                f = chord[int(rng.integers(0, len(chord)))] * p["pluck_octave"]
                mix += _pluck(f, s + step * bar_seconds / 8.0, 0.5,
                              n_bars * bar_seconds, sr)
    if p["shaker"] > 0:
        t_all = np.linspace(0, n_bars * bar_seconds, len(mix),
                            endpoint=False)
        noise = rng.standard_normal(len(mix))
        beat_phase = (t_all % 0.5) / 0.5
        shaker_env = np.exp(-beat_phase * 12.0)
        mix += p["shaker"] * noise * shaker_env
    # stereo: tiny haas delay on right channel
    delay = int(0.008 * sr)
    right = np.concatenate([np.zeros(delay), mix[:-delay]])
    stereo = np.stack([mix, right], axis=1)
    stereo /= max(1e-9, np.abs(stereo).max())
    stereo *= 0.7
    _write_wav(path, stereo, sr)
    return path


def _write_wav(path, stereo, sr):
    import wave
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _generate_with_model(config):
    """FUTURE paid engine. Intentionally not implemented in v1."""
    raise NotImplementedError(
        "Music model is an empty slot in v1. Fill engines.music.music_model "
        "in config.yaml and implement adgen.music._generate_with_model()."
    )


def get_music_bed(config, mood="calm"):
    """Returns a path to a WAV music bed for the mood, generating it
    on first use. Unknown moods fall back to calm."""
    engine = config.get("engines", {}).get("music", {})
    if engine.get("active") == "music-model":
        return _generate_with_model(config)
    from .config import resolve
    if mood not in MOODS:
        mood = "calm"
    base = engine.get("bed_path", "assets/music/bed.wav")
    stem, ext = os.path.splitext(base)
    bed = resolve(config, f"{stem}-{mood}{ext}")
    if not os.path.exists(bed):
        os.makedirs(os.path.dirname(bed), exist_ok=True)
        _generate_local(bed, mood=mood)
    return bed
