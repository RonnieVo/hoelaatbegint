"""Eigen, rechtenvrije muziek voor reels: met code gesynthetiseerd (geen samples, geen bestaande nummers).

Elke stijl is een korte loop in de geest van sport-/stadionmuziek. Omdat we alles zelf maken, is er
geen auteursrecht van anderen en blokkeert Instagram de reel niet.
"""
import wave
from pathlib import Path

import numpy as np

SR = 44100


def _env(n, a=0.002, d=0.15):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1) * np.exp(-t / d)


def kick(n):
    t = np.arange(n) / SR
    f = 50 + 110 * np.exp(-t * 35)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.001, 0.22)


def clap(n, rng):
    return rng.standard_normal(n) * _env(n, 0.001, 0.07) * 0.5


def hat(n, rng):
    x = rng.standard_normal(n)
    x = np.diff(np.concatenate([[0], x]))  # hoog doorlaten
    return x * _env(n, 0.0005, 0.025) * 0.25


def saw(freq, n, detune=0.004):
    t = np.arange(n) / SR
    out = 0
    for d in (-detune, 0, detune):
        out = out + 2 * ((t * freq * (1 + d)) % 1) - 1
    return out / 3


def lowpass(x, k=0.08):
    y = np.zeros_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += k * (v - acc)
        y[i] = acc
    return y


NOTE = lambda m: 440 * 2 ** ((m - 69) / 12)

STYLES = {
    # bpm, akkoorden (midi-grondtoon + mineur/majeur), sfeer
    "stadion": (128, [(57, "m"), (53, "M"), (48, "M"), (55, "M")]),   # Am F C G, opzwepend
    "spanning": (122, [(52, "m"), (52, "m"), (48, "M"), (50, "M")]),  # Em Em C D, gespannen (darts/F1)
    "zomer": (118, [(48, "M"), (55, "M"), (57, "m"), (53, "M")]),     # C G Am F, vrolijk
    "hiphop": (81, [(57, "m"), (53, "M"), (52, "m"), (55, "M")]),     # Am F Em G, relaxte hiphop (sfeer van trending rap-reels)
}


def sub808(freq, n):
    t = np.arange(n) / SR
    f = freq * (1 + 0.6 * np.exp(-t * 30))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return np.tanh(x * 2.2) * _env(n, 0.002, 0.9)


def hiphop(seconds, seed):
    bpm, chords = STYLES["hiphop"]
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / bpm * SR)
    bar = beat * 4
    six = beat // 4
    mix = np.zeros(n + 2 * bar)
    for k in range(int(n / bar) + 1):
        s = k * bar
        root, q = chords[k % len(chords)]
        third = 3 if q == "m" else 4
        for step in (0, 7, 10):  # kick (boom-bap)
            p = s + step * six
            mix[p:p + 9000] += kick(9000) * 0.85
        for step in (4, 12):  # snare/clap
            p = s + step * six
            mix[p:p + 9000] += clap(9000, rng) * 1.3
        for step in range(16):  # hats in zestienden met swing en accenten
            p = s + step * six + (six // 3 if step % 2 else 0)
            mix[p:p + 2500] += hat(2500, rng) * (1.0 if step % 4 == 2 else 0.55)
        for step, length in ((0, 6), (7, 3), (10, 6)):  # 808-bas op de kick
            p = s + step * six
            m = six * length
            mix[p:p + m] += sub808(NOTE(root - 24), m) * 0.5
        m = bar  # warm keys-akkoord (gefilterd), hele maat
        ch = sum(np.sin(2 * np.pi * NOTE(root + iv) * np.arange(m) / SR) for iv in (0, third, 7, 12)) / 4
        mix[s:s + m] += lowpass(ch, 0.2) * _env(m, 0.03, 1.6) * 0.28
    return mix[:n]


def track(style="stadion", seconds=12.0, seed=7):
    if style == "hiphop":
        mix = hiphop(seconds, seed)
        fade = int(0.25 * SR)
        mix[:fade] *= np.linspace(0, 1, fade)
        mix[-fade * 2:] *= np.linspace(1, 0, fade * 2)
        return np.tanh(mix * 1.3) * 0.8
    bpm, chords = STYLES[style]
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / bpm * SR)
    bar = beat * 4
    mix = np.zeros(n + 2 * bar)
    for b in range(int(n / beat) + 1):
        s = b * beat
        mix[s:s + 9000] += kick(9000) * 0.9
        if b % 2 == 1:
            mix[s:s + 6000] += clap(6000, rng)
        o = s + beat // 2
        mix[o:o + 3000] += hat(3000, rng)
    for k in range(int(n / bar) + 1):
        root, q = chords[k % len(chords)]
        third = 3 if q == "m" else 4
        s = k * bar
        for step in range(8):  # baslijn in achtsten
            p = s + step * beat // 2
            f = NOTE(root - 12 + (12 if step % 4 == 3 else 0))
            m = beat // 2
            mix[p:p + m] += lowpass(saw(f, m), 0.05) * _env(m, 0.003, 0.18) * 0.55
        for step in (0, 3, 6):  # akkoordstoten (syncopisch)
            p = s + step * beat // 2
            m = beat
            ch = sum(saw(NOTE(root + 12 + iv), m) for iv in (0, third, 7)) / 3
            mix[p:p + m] += lowpass(ch, 0.12) * _env(m, 0.005, 0.12) * 0.35
    mix = mix[:n]
    # zachte in- en uitfade
    fade = int(0.25 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)
    mix[-fade * 2:] *= np.linspace(1, 0, fade * 2)
    mix = np.tanh(mix * 1.4) * 0.8
    return mix


def write_wav(x, path):
    path = Path(path)
    st = np.stack([x, x], axis=1)
    data = (np.clip(st, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    return path


if __name__ == "__main__":
    import sys
    s = sys.argv[1] if len(sys.argv) > 1 else "stadion"
    print(write_wav(track(s), f"/tmp/{s}.wav"))
