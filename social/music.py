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


def tone(freq, n, kind="saw"):
    t = np.arange(n) / SR
    if kind == "square":
        return np.sign(np.sin(2 * np.pi * freq * t)) * 0.6
    if kind == "bell":
        return (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t * 6)) * 0.7
    return saw(freq, n)


def melody_line(mix, notes, start, step, kind="saw", vol=0.3, decay=0.25, filt=0.15):
    """notes: lijst (midi of None, lengte in stappen)."""
    p = start
    for m, l in notes:
        n = int(step * l)
        if m is not None and p + n <= len(mix):
            mix[p:p + n] += lowpass(tone(NOTE(m), n, kind), filt) * _env(n, 0.004, decay) * vol
        p += n
    return p


# Jingle Bells (James Lord Pierpont, 1857): publiek domein. Eigen arrangement.
JINGLE = [(64, 1), (64, 1), (64, 2), (64, 1), (64, 1), (64, 2), (64, 1), (67, 1), (60, 1.5), (62, 0.5), (64, 4),
          (65, 1), (65, 1), (65, 1.5), (65, 0.5), (65, 1), (64, 1), (64, 1), (64, 0.5), (64, 0.5), (64, 1), (62, 1), (62, 1), (64, 1), (62, 2), (67, 2)]


def kerst(seconds, seed):
    """Kerst-darts: Jingle Bells-melodie op klokjes, sleebellen en een vrolijke beat (160 bpm)."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 160 * SR)
    mix = np.zeros(n + 8 * beat)
    for b in range(int(n / beat) + 1):
        s = b * beat
        if b % 2 == 0:
            mix[s:s + 9000] += kick(9000) * 0.7
        else:
            mix[s:s + 6000] += clap(6000, rng) * 0.8
        for h in (0, beat // 2):  # sleebellen
            x = rng.standard_normal(4000) * _env(4000, 0.001, 0.04)
            x = np.diff(np.concatenate([[0], np.diff(np.concatenate([[0], x]))]))
            mix[s + h:s + h + 4000] += x * 0.35
    chords = [48, 48, 53, 55]  # C C F G
    bar = beat * 4
    for k in range(int(n / bar) + 1):
        r = chords[k % 4]
        for i in range(4):
            q = k * bar + i * beat
            mix[q:q + beat] += lowpass(saw(NOTE(r - 12 + (7 if i % 2 else 0)), beat), 0.05) * _env(beat, 0.003, 0.15) * 0.5
    p = 0
    while p < n:
        p = melody_line(mix, [(m + 12, l) for m, l in JINGLE], p, beat, "bell", 0.42, 0.5, 0.4)
    return mix[:n]


def feest(seconds, seed):
    """Oranje-feest: hoempa/carnaval-beat (zoals bij Oranjefeesten), eigen melodie, 132 bpm."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 132 * SR)
    mix = np.zeros(n + 8 * beat)
    chords = [(50, "M"), (57, "M"), (50, "M"), (57, "M"), (55, "M"), (50, "M"), (57, "M"), (50, "M")]  # D A D A G D A D
    for b in range(int(n / beat) + 1):
        s = b * beat
        root, _ = chords[(b // 4) % len(chords)]
        mix[s:s + 9000] += kick(9000) * 0.8
        mix[s:s + beat // 2] += lowpass(saw(NOTE(root - 12 + (0 if b % 2 == 0 else 7)), beat // 2), 0.06) * _env(beat // 2, 0.003, 0.12) * 0.6  # hoem
        o = s + beat // 2
        ch = sum(saw(NOTE(root + 12 + iv), beat // 2) for iv in (0, 4, 7)) / 3
        mix[o:o + beat // 2] += lowpass(ch, 0.2) * _env(beat // 2, 0.003, 0.08) * 0.4  # pa
        mix[o:o + 3000] += hat(3000, rng) * 1.2
        if b % 2:
            mix[s:s + 6000] += clap(6000, rng) * 0.9
    tune = [(74, 1), (74, 1), (78, 1), (81, 1), (81, 2), (78, 2), (76, 1), (76, 1), (79, 1), (83, 1), (81, 4),
            (79, 1), (79, 1), (76, 1), (79, 1), (78, 2), (74, 2), (76, 1), (78, 1), (76, 1), (73, 1), (74, 4)]
    p = beat * 4
    while p < n:
        p = melody_line(mix, tune, p, beat, "square", 0.22, 0.3, 0.25)
    return mix[:n]


def vice(seconds, seed):
    """Retro synthwave à la open-wereld-games uit de jaren 80 (sfeer, eigen muziek), 100 bpm."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 100 * SR)
    six = beat // 4
    mix = np.zeros(n + 8 * beat)
    chords = [(57, "m"), (53, "M"), (48, "M"), (55, "M")]
    for b in range(int(n / beat) + 1):
        s = b * beat
        mix[s:s + 9000] += kick(9000) * 0.8
        if b % 2:
            sn = rng.standard_normal(14000) * _env(14000, 0.001, 0.18) * 0.6  # grote 80s-snare
            mix[s:s + 14000] += sn
        for h in range(4):
            mix[s + h * six:s + h * six + 2000] += hat(2000, rng) * 0.5
    bar = beat * 4
    for k in range(int(n / bar) + 1):
        root, q = chords[k % 4]
        third = 3 if q == "m" else 4
        pad = sum(saw(NOTE(root + iv), bar, 0.008) for iv in (0, third, 7, 12)) / 4
        mix[k * bar:k * bar + bar] += lowpass(pad, 0.04) * 0.25
        arp = [root + 12, root + 12 + third, root + 19, root + 24]
        for i in range(16):  # arpeggio in zestienden
            q2 = k * bar + i * six
            mix[q2:q2 + six] += lowpass(saw(NOTE(arp[i % 4]), six), 0.2) * _env(six, 0.002, 0.08) * 0.22
            if i % 2 == 0:
                mix[q2:q2 + six] += lowpass(saw(NOTE(root - 12), six), 0.04) * _env(six, 0.002, 0.1) * 0.45
    return mix[:n]


def crowd(mix, notes, start, step, vol=0.35, seed=3):
    """Zingend stadionpubliek: veel licht ontstemde stemmen met wisselende inzet + ruis (adem/gejoel)."""
    rng = np.random.default_rng(seed)
    for v in range(10):
        det = rng.uniform(-0.012, 0.012)
        lag = int(rng.uniform(0, 0.03) * SR)
        oct_ = -12 if v % 3 == 0 else 0
        p = start + lag
        for m, l in notes:
            n = int(step * l)
            if m is not None and p + n <= len(mix):
                t = np.arange(n) / SR
                vib = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * t + v)
                f = NOTE(m + oct_) * (1 + det) * vib
                ph = 2 * np.pi * np.cumsum(f) / SR
                x = np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)  # klinkerachtig 'ooh'
                mix[p:p + n] += lowpass(x, 0.12) * _env(n, 0.05, 0.9 * l * step / SR + 0.2) * vol / 10
            p += n
    noise = rng.standard_normal(len(mix))
    mix += lowpass(noise, 0.03) * 0.05  # zaalgeruis


def shout(mix, pos, rng, vol=0.6):
    """'HEY!' van het publiek."""
    n = int(0.18 * SR)
    if pos + n > len(mix):
        return
    t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * t) for f in (700, 1150, 2400)) * rng.standard_normal(n) * 0.5
    mix[pos:pos + n] += x * _env(n, 0.005, 0.07) * vol


def stadium_beat(mix, n, beat, rng, claps=True):
    for b in range(int(n / beat) + 1):
        s = b * beat
        mix[s:s + 9000] += kick(9000) * 0.9
        if claps and b % 2:
            mix[s:s + 6000] += clap(6000, rng) * 1.1
        o = s + beat // 2
        mix[o:o + 3000] += hat(3000, rng) * 0.9


# When the Saints Go Marching In: traditional (VS, 19e eeuw), publiek domein. Hét stadionlied.
SAINTS = [(60, 1), (64, 1), (65, 1), (67, 5), (60, 1), (64, 1), (65, 1), (67, 5),
          (60, 1), (64, 1), (65, 1), (67, 2), (64, 2), (60, 2), (64, 2), (62, 6),
          (64, 1), (64, 1), (62, 1), (60, 3), (60, 1), (64, 2), (67, 2), (67, 1), (65, 5),
          (64, 1), (65, 1), (67, 2), (64, 2), (60, 2), (62, 2), (60, 6)]


def oranje(seconds, seed):
    """Oranje: stadion-/après-ski-feest (vierkwartskick, offbeat-bas, koperstoten) met zingend publiek
    op When the Saints (publiek domein). 128 bpm, F-majeur."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 128 * SR)
    mix = np.zeros(n + 16 * beat)
    stadium_beat(mix, n, beat, rng)
    chords = [(53, 0), (53, 0), (60, 0), (53, 0)]  # F F C F (per 2 maten)
    bar = beat * 4
    for k in range(int(n / bar) + 1):
        root = chords[(k // 2) % 4][0]
        for i in range(4):  # offbeat-bas (après-ski)
            q = k * bar + i * beat + beat // 2
            mix[q:q + beat // 2] += lowpass(saw(NOTE(root - 12), beat // 2), 0.07) * _env(beat // 2, 0.003, 0.1) * 0.6
        for i in (0, 3, 6):  # koperstoten
            q = k * bar + i * beat // 2
            ch = sum(saw(NOTE(root + 12 + iv), beat // 2, 0.006) for iv in (0, 4, 7)) / 3
            mix[q:q + beat // 2] += lowpass(ch, 0.25) * _env(beat // 2, 0.01, 0.12) * 0.32
    tune = [(m + 5, l) for m, l in SAINTS]  # naar F
    melody_line(mix, tune, beat * 2, beat, "square", 0.16, 0.35, 0.3)
    crowd(mix, tune, beat * 2, beat, 0.55, seed)
    for b in range(0, int(n / beat), 8):
        shout(mix, b * beat + beat * 7, rng)
    return mix[:n]


# Deck the Halls: traditioneel Welsh (18e eeuw), publiek domein. Ally Pally-kerstfeest.
DECK = [(67, 1.5), (65, 0.5), (64, 1), (62, 1), (60, 1), (62, 1), (64, 1), (60, 1),
        (62, 0.5), (64, 0.5), (65, 0.5), (62, 0.5), (64, 1.5), (62, 0.5), (60, 1), (59, 1), (60, 2), (None, 2),
        (67, 1.5), (65, 0.5), (64, 1), (62, 1), (60, 1), (62, 1), (64, 1), (60, 1),
        (62, 0.5), (64, 0.5), (65, 0.5), (62, 0.5), (64, 1.5), (62, 0.5), (60, 1), (59, 1), (60, 2), (None, 2)]


def darts(seconds, seed):
    """WK darts: Ally Pally-feest. Zingende zaal op Deck the Halls (publiek domein), stampende beat,
    sleebellen en 'HEY!'. 140 bpm."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 140 * SR)
    mix = np.zeros(n + 16 * beat)
    stadium_beat(mix, n, beat, rng)
    for b in range(int(n / beat) + 1):  # sleebellen
        for h in (0, beat // 2):
            x = rng.standard_normal(4000) * _env(4000, 0.001, 0.04)
            x = np.diff(np.concatenate([[0], np.diff(np.concatenate([[0], x]))]))
            mix[b * beat + h:b * beat + h + 4000] += x * 0.3
    chords = [48, 55, 48, 55, 53, 48, 55, 48]  # C G C G F C G C
    bar = beat * 4
    for k in range(int(n / bar) + 1):
        r = chords[k % 8]
        for i in range(8):  # pompende bas in achtsten
            q = k * bar + i * beat // 2
            mix[q:q + beat // 2] += lowpass(saw(NOTE(r - 12), beat // 2), 0.06) * _env(beat // 2, 0.003, 0.12) * 0.5
    melody_line(mix, [(m + 12 if m else None, l) for m, l in DECK], beat * 2, beat, "bell", 0.3, 0.5, 0.4)
    crowd(mix, DECK, beat * 2, beat, 0.6, seed)
    for b in range(0, int(n / beat), 8):
        shout(mix, b * beat + beat * 6, rng, 0.7)
    return mix[:n]


def piano_tone(freq, n):
    """Piano-achtig: grondtoon + boventonen die sneller uitsterven, zachte aanslag."""
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * freq * t) + 0.45 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 3)
         + 0.2 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t * 6))
    return x * _env(n, 0.003, 1.1)


def epiano(freq, n):
    """Elektrische piano (FM): warm met een klein belletje in de aanslag."""
    t = np.arange(n) / SR
    mod = np.sin(2 * np.pi * freq * t) * 1.6 * np.exp(-t * 4)
    return np.sin(2 * np.pi * freq * t + mod) * _env(n, 0.004, 1.4)


def pluck(freq, n):
    t = np.arange(n) / SR
    return lowpass(saw(freq, n, 0.006), 0.35) * np.exp(-t * 9)


def nacht(seconds, seed):
    """Donker en groots: langzame pianoakkoorden, zware 808 en spaarzame claps, 86 bpm. Eigen compositie."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 86 * SR)
    six = beat // 4
    bar = beat * 4
    mix = np.zeros(n + 2 * bar)
    chords = [(56, "M"), (51, "M"), (53, "m"), (48, "m")]  # Ab Eb Fm Cm
    motif = [(0, 12), (6, 7), (8, 10), (12, 15)]  # eigen motiefje (stap, interval boven grondtoon)
    for k in range(int(n / bar) + 1):
        s = k * bar
        root, q = chords[k % 4]
        third = 3 if q == "m" else 4
        m = bar
        ch = sum(piano_tone(NOTE(root + iv), m) for iv in (0, third, 7)) / 3
        mix[s:s + m] += ch * 0.45
        for st, iv in motif:
            p = s + st * six
            mix[p:p + bar // 2] += piano_tone(NOTE(root + iv + 12), bar // 2) * 0.2
        if k >= 1:  # beat valt in na de eerste maat: spanning
            for st in (0, 3, 10):
                p = s + st * six
                mix[p:p + 9000] += kick(9000)
                mix[p:p + beat * 2] += sub808(NOTE(root - 24), beat * 2) * 0.45
            for st in (4, 12):
                p = s + st * six
                mix[p:p + 9000] += clap(9000, rng) * 1.4
            for st in range(0, 16, 2):
                p = s + st * six
                mix[p:p + 2500] += hat(2500, rng) * 0.5
    return mix[:n]


def chill(seconds, seed):
    """Chillout/lounge: zachte elektrische piano in maj7-akkoorden, rimshot en ronde bas, 98 bpm. Eigen compositie."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 98 * SR)
    six = beat // 4
    bar = beat * 4
    mix = np.zeros(n + 2 * bar)
    chords = [(53, [0, 4, 7, 11]), (57, [0, 3, 7, 10]), (50, [0, 3, 7, 10]), (55, [0, 4, 7, 10])]  # Fmaj7 Am7 Dm7 G7
    for k in range(int(n / bar) + 1):
        s = k * bar
        root, ivs = chords[k % 4]
        for st in (0, 6, 10):  # gesyncopeerde akkoorden
            p = s + st * six
            m = beat * 2
            mix[p:p + m] += sum(epiano(NOTE(root + iv), m) for iv in ivs) / 4 * 0.38
        for st, l in ((0, 6), (6, 4), (10, 6)):
            p = s + st * six
            m = six * l
            t = np.arange(m) / SR
            mix[p:p + m] += np.sin(2 * np.pi * NOTE(root - 24) * t) * _env(m, 0.01, 0.5) * 0.5
        for st in (0, 10):
            p = s + st * six
            mix[p:p + 9000] += kick(9000) * 0.6
        for st in (4, 12):
            p = s + st * six
            rim = rng.standard_normal(3000) * _env(3000, 0.0005, 0.012)
            mix[p:p + 3000] += lowpass(rim, 0.5) * 0.9
        for st in range(16):
            p = s + st * six + (six // 3 if st % 2 else 0)
            mix[p:p + 2000] += hat(2000, rng) * (0.45 if st % 2 else 0.25)
    return mix[:n]


def dancepop(seconds, seed):
    """Vrolijke dance-pop: four-on-the-floor, off-beat bas, plucks en een eigen hook, 126 bpm."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 126 * SR)
    six = beat // 4
    bar = beat * 4
    mix = np.zeros(n + 2 * bar)
    chords = [(57, "m"), (53, "M"), (48, "M"), (55, "M")]  # Am F C G
    hook = [(76, 2), (79, 1), (76, 1), (74, 2), (72, 2), (74, 2), (76, 4), (None, 2),
            (72, 2), (74, 1), (72, 1), (71, 2), (69, 2), (71, 2), (72, 4), (None, 2)]
    for b in range(int(n / beat) + 1):
        s = b * beat
        mix[s:s + 9000] += kick(9000) * 0.95
        if b % 2:
            mix[s:s + 7000] += clap(7000, rng) * 1.1
        o = s + beat // 2
        mix[o:o + 3500] += hat(3500, rng) * 1.1
    for k in range(int(n / bar) + 1):
        s = k * bar
        root, q = chords[k % 4]
        third = 3 if q == "m" else 4
        for st in range(4):  # off-beat bas
            p = s + st * beat + beat // 2
            m = beat // 2
            mix[p:p + m] += lowpass(saw(NOTE(root - 12), m), 0.06) * _env(m, 0.003, 0.15) * 0.6
        for st in (0, 3, 6, 8, 11, 14):  # pluck-akkoorden
            p = s + st * six
            m = six * 2
            mix[p:p + m] += sum(pluck(NOTE(root + 12 + iv), m) for iv in (0, third, 7)) / 3 * 0.4
    p = bar * 2  # hook na twee maten
    while p < n:
        p = melody_line(mix, hook, p, six * 2, "square", 0.17, 0.2, 0.3)
    return mix[:n]


def house(seconds, seed):
    """Stevige house: four-on-the-floor, open hats op de off-beat, pianostabs (M7/m7) en een rollende bas, 124 bpm. Eigen compositie."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    beat = int(60 / 124 * SR)
    six = beat // 4
    bar = beat * 4
    mix = np.zeros(n + 2 * bar)
    chords = [(57, [0, 3, 7, 10]), (53, [0, 4, 7, 11]), (55, [0, 4, 7, 10]), (52, [0, 3, 7, 10])]  # Am7 Fmaj7 G7 Em7
    for b in range(int(n / beat) + 1):
        s = b * beat
        mix[s:s + 9000] += kick(9000) * 1.05
        if b % 2:
            mix[s:s + 7000] += clap(7000, rng) * 1.0
        o = s + beat // 2
        h = rng.standard_normal(6000) * _env(6000, 0.001, 0.09)
        mix[o:o + 6000] += np.diff(np.concatenate([[0], h])) * 0.45  # open hat
        for q in (1, 3):
            p = s + q * six
            mix[p:p + 1500] += hat(1500, rng) * 0.35
    for k in range(int(n / bar) + 1):
        s = k * bar
        root, ivs = chords[k % 4]
        for st in (0, 3, 6, 10, 12):  # gesyncopeerde pianostabs
            p = s + st * six
            m = six * 2
            mix[p:p + m] += sum(piano_tone(NOTE(root + 12 + iv), m) for iv in ivs) / 4 * 0.55
        for st in (2, 6, 10, 14):  # rollende bas tussen de kicks
            p = s + st * six
            m = six * 2
            mix[p:p + m] += lowpass(saw(NOTE(root - 12), m), 0.05) * _env(m, 0.003, 0.12) * 0.7
    return mix[:n]


SPECIAL = {"kerst": kerst, "feest": feest, "vice": vice, "oranje": oranje, "darts": darts,
           "nacht": nacht, "chill": chill, "dancepop": dancepop, "house": house}


def track(style="stadion", seconds=12.0, seed=7):
    if style in SPECIAL:
        mix = SPECIAL[style](seconds, seed)
        fade = int(0.25 * SR)
        mix[:fade] *= np.linspace(0, 1, fade)
        mix[-fade * 2:] *= np.linspace(1, 0, fade * 2)
        return np.tanh(mix * 1.3) * 0.8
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
