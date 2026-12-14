"""Builds the sounds for the event reel into ../../audio/<event id>.mp3.

"creation" is the soundtrack of the original film (source/creation.m4a, copied as it was). The other fourteen are
synthesised here so that they sit with it: the same dark colour (the average spectrum is matched to the original), the
same nearly mono image, the same loudness and the same shape (a quick fade-in, a plateau, a long fade-out), a G-centred
modal harmony, and for each event a character of its own (rain and thunder, a crowd, a heartbeat, hammer blows...).

    python3 make_sounds.py            # every sound
    python3 make_sounds.py the-flood  # just one (add --report to print the level of every layer)

Needs numpy, scipy, soundfile and ffmpeg. The seeds are fixed, so a run always gives the same sounds.
"""
import os
import subprocess
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synth import *  # noqa: E402,F401,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'audio'))
SRC = os.path.join(HERE, 'source', 'creation.m4a')
_REF = []


def ref():
    if not _REF:
        _REF.append(load_audio(SRC))
    return _REF[0]


# ── small helpers shared by the pieces ─────────────────────────────────────

def bed(d, rng, notes, gains=None, bright=1500.0, rolloff=0.6, detune=(-4, 0, 4), shimmer=0.2, **kw):
    """The harmonic bed: stacked partials, slightly detuned, drifting slowly."""
    return pad(notes, d, rng, detune=detune, gains=gains, bright=bright, rolloff=rolloff, shimmer=shimmer, vib_cents=2.0, **kw)


def lenv(D, at, pts):
    """A level curve over the whole piece, cut to start where a layer is placed."""
    return curve(D, pts)[int(round(at * SR)):]


def glide(note, D, pts):
    """A note whose pitch moves: pts are (time, cents from the note)."""
    return hz(note) * 2 ** (curve(D, pts) / 1200)


def tap(rng, f=620):
    """A hammer blow on wood and iron."""
    n = int(0.4 * SR)
    t = np.arange(n) / SR
    x = 0.8 * bp(rng.standard_normal(n), 500, 2600) * np.exp(-t / 0.012) + (0.8 * np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 1.9 * t)) * np.exp(-t / 0.045)
    return x / np.abs(x).max() * np.minimum(1, t / 0.0015)


def sparkle(d, rng, n=14, lo=900, hi=2200):
    """A few faint high pings, like light on gold."""
    out = np.zeros(int(round(d * SR)))
    for _ in range(n):
        i = int(rng.uniform(0.05, d - 0.8) * SR)
        L = int(0.7 * SR)
        t = np.arange(L) / SR
        out[i:i + L] += rng.uniform(0.3, 1.0) * np.sin(2 * np.pi * rng.uniform(lo, hi) * t) * np.exp(-t / 0.22) * np.minimum(1, t / 0.01)
    return out


def drum(rng, f0=95, f1=52, decay=0.3, click=0.35, muffled=None):
    x = thud(1.6, rng, f0=f0, f1=f1, decay=decay, click=click)
    return lp(x, muffled) if muffled else x


# ── the pieces (id, length in seconds, builder) ────────────────────────────
# Each builder returns (mix, render options). Levels are relative: the bed is 0 dB, the rest sit around it.

def the_flood(rng, D=10.0):
    m = Mix(D)
    m.add(bed(D, rng, ['G1', 'G2', 'D3', 'Bb3', 'G3', 'F4'], gains=[1, 1, .8, .55, .6, .25], bright=1100), -1, wet=.5, name='bed G minor')
    m.add(bed(D, rng, ['Ab2'], bright=700), -11, wet=.5, env=curve(D, [(0, 0), (2, 0), (3.6, 1), (7, 1), (10, 0)]), name='minor second')
    m.add(rain(D, rng), -15, wet=.25, env=curve(D, [(0, 0), (.4, 0), (2.5, 1), (6.5, 1), (9.5, .3)]), name='rain')
    m.add(rumble(3.8, rng, lo=62, decay=2.0), -3, at=.5, wet=.5, name='thunder 1')
    m.add(rumble(3.8, rng, lo=70, decay=2.4), -7, at=3.9, wet=.5, name='thunder 2')
    m.add(water(D, rng, 120, 700), -15, wet=.3, env=curve(D, [(0, 0), (1.5, .5), (4, 1), (8, .8), (10, .3)]), name='water')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2400)


def tower_of_babel(rng, D=10.0):
    m = Mix(D)
    tower = [('D2', .2, 0), ('A2', .9, 60), ('E3', 1.6, -90), ('B3', 2.3, 140), ('F#4', 3.0, -170), ('C#5', 3.7, 110)]
    for nt, at, drift in tower:      # a tower of fifths, one voice at a time; later the voices drift apart
        f = glide(nt, D - at, [(0, 0), (5.0 - at, 0), (9.5 - at, drift)])
        m.add(pad([f], D - at, rng, bright=1300, rolloff=.6, detune=(-5, 0, 5), shimmer=.2, vib_cents=2), -1, at=at, wet=.5,
              env=lenv(D, at, [(0, 0), (at + 1.0, 1), (7.5, 1), (10, .4)]), name=f'voice {nt}')
    m.add(murmur(D, rng, 12), -10, wet=.45, env=curve(D, [(0, 0), (1.2, 0), (5.5, 1), (8, .6), (10, .2)]), name='crowd')
    m.add(rumble(4.0, rng, lo=58, decay=1.6), -5, at=5.1, wet=.5, name='the stone gives way')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.8, damp=2400)


def call_of_abraham(rng, D=10.0):
    m = Mix(D)
    m.add(wind(D, rng, 200, 600, rate=.18), -13, wet=.35, env=curve(D, [(0, 0), (1.6, 1), (7.5, 1), (10, .3)]), name='desert wind')
    m.add(bed(D, rng, ['G1', 'G2', 'D3', 'G3', 'A3'], gains=[.8, 1, .8, .55, .3], bright=1200), -3, wet=.55, env=curve(D, [(0, 0), (1.8, 1), (7, 1), (10, .6)]), name='open fifths')
    for at, nt, g, p in [(1.5, 'G3', 0, -.3), (3.3, 'D4', -2, .3), (5.0, 'A3', -3, -.2), (6.6, 'G3', -4, .2)]:
        m.add(pluck(hz(nt), 3.2, rng), -3 + g, at=at, wet=.6, pan_pos=p, name=f'pluck {nt}')
    call = voice(hz('D5'), 3.2, rng, bright=900, rolloff=1.6, vib_cents=7, vib_hz=5.2, shimmer=.1)
    m.add(call, -11, at=4.0, wet=.7, env=curve(3.2, [(0, 0), (1.2, 1), (2.2, .8), (3.2, 0)]), name='the call')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2500)


def binding_of_isaac(rng, D=10.0):
    m = Mix(D)
    m.add(pad(['G1', 'G2', 'Ab2', 'D3'], D, rng, gains=[1, .9, .7, .5], bright=900, rolloff=.8, vib_cents=2), -2, wet=.5,
          env=curve(D, [(0, 0), (.9, 1), (4.5, 1), (5.2, 0)]), name='cluster')
    f = 880 + 160 * curve(D, [(0, 0), (4.8, 1)])
    thin = np.sin(2 * np.pi * np.cumsum(f) / SR)
    m.add(thin, -22, wet=.5, env=curve(D, [(0, 0), (1, 0), (4.6, 1), (5.0, 0)]), name='the knife (thin tone)')
    for k in range(5):
        m.add(thud(1.0, rng, f0=80, f1=40, decay=.15, click=.2), -2, at=.4 + k * .96, wet=.35, name=f'heart {k}')
        m.add(thud(1.0, rng, f0=70, f1=38, decay=.12, click=.15), -7, at=.4 + k * .96 + .27, wet=.35, name=f'heart {k}b')
    m.add(pad(['G2', 'D3', 'G3', 'B3', 'D4', 'F#4'], D - 5.0, rng, gains=[1, .9, .8, .6, .45, .3], bright=1300, rolloff=.6, detune=(-4, 0, 4), shimmer=.2, vib_cents=2),
          -2, at=5.0, wet=.6, env=curve(D - 5.0, [(0, 0), (1.3, 1), (5, .8)]), name='release chord')
    m.add(bell(hz('G4'), 4.5, rng, decay=3.5), -12, at=5.05, wet=.7, name='bell')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2400)


def the_exodus(rng, D=10.0):
    m = Mix(D)
    m.add(water(D, rng, 150, 1200), -12, wet=.3, env=curve(D, [(0, 0), (1, .4), (3, 1), (5.5, .8), (9, .3)]), name='the sea')
    m.add(wind(D, rng, 220, 800, rate=.3), -15, wet=.35, env=curve(D, [(0, .5), (3, 1), (8, .4), (10, .2)]), name='wind')
    for k, (at, g) in enumerate([(.5, -3), (1.5, -4), (2.5, -4), (3.5, -5), (4.5, -6), (5.5, -8), (6.5, -11)]):
        m.add(drum(rng), g, at=at, wet=.45, pan_pos=(-.15 if k % 2 else .15), name=f'drum {k}')
    d1 = ['D2', 'A2', 'D3', 'A3', 'C4']
    m.add(bed(D, rng, d1, gains=[1, 1, .9, .6, .3], bright=1300), -2, wet=.5, env=curve(D, [(0, 0), (1.0, 1), (8, 1), (10, .5)]), name='D dorian')
    m.add(bed(D, rng, ['F3'], bright=1100), -4, wet=.5, env=curve(D, [(0, 0), (1.0, 1), (4.5, 1), (6.0, 0)]), name='F (minor third)')
    m.add(bed(D, rng, ['F#3'], bright=1100), -4, wet=.5, env=curve(D, [(0, 0), (4.5, 0), (6.0, 1), (8, 1), (10, .5)]), name='F# (it turns major)')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2500)


def solomons_temple(rng, D=10.0):
    m = Mix(D)
    m.add(choir(['G2', 'D3', 'G3', 'B3', 'D4', 'F#4'], D, rng, vowel='a'), -3, wet=.7, env=curve(D, [(0, 0), (1.4, 1), (7, 1), (10, .5)]), name='choir')
    m.add(bed(D, rng, ['G1', 'G2', 'D3'], gains=[1, .8, .5], bright=900), -3, wet=.55, env=curve(D, [(0, 0), (1.0, 1), (8, 1), (10, .5)]), name='low bed')
    m.add(bell(hz('G3'), 6.0, rng, decay=5.0), -6, at=.35, wet=.7, name='great bell')
    m.add(bell(hz('D4'), 5.0, rng, decay=4.0), -11, at=4.8, wet=.7, name='second bell')
    m.add(sparkle(D, rng), -15, wet=.6, name='gold')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=4.6, damp=2600)


def kingdom_divides(rng, D=10.0):
    m = Mix(D)
    split = [(0, 0), (1.7, 0), (6.5, 1)]
    for nt, up, down in [('G2', 300, -200), ('G3', 300, -200)]:
        for i, (cents, g) in enumerate([(up, 1), (down, 1)]):
            f = glide(nt, D, [(0, 0), (1.7, 0), (6.5, cents)])
            m.add(pad([f], D, rng, bright=1100, rolloff=.7, detune=(-3, 3), shimmer=.2, vib_cents=2), -2, wet=.5, pan_pos=(-.2 if i == 0 else .2), env=curve(D, [(0, 0), (.9, 1), (9, 1), (10, .6)]), name=f'{nt} voice {i + 1}')
    m.add(bed(D, rng, ['G1', 'D2'], gains=[1, .6], bright=800), -3, wet=.5, env=curve(D, [(0, 0), (.9, 1), (10, .8)]), name='root')
    m.add(rumble(3.2, rng, lo=75, decay=1.2), -2, at=1.65, wet=.5, name='the crack')
    m.add(crackle(1.2, rng, rate=40), -17, at=1.7, wet=.4, name='splinters')
    m.add(wind(D, rng, 200, 520, rate=.2), -17, wet=.35, env=curve(D, [(0, .4), (4, 1), (10, .5)]), name='wind')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2400)


def fall_of_samaria(rng, D=10.0):
    m = Mix(D)
    for k, (at, g) in enumerate([(.5, -5), (1.0, -8), (2.2, -6), (2.7, -9), (4.4, -8), (4.9, -11), (6.6, -12)]):
        m.add(drum(rng, f0=90, f1=48, decay=.28, muffled=320), g, at=at, wet=.6, pan_pos=(-.4 if k % 2 else .35), name=f'far drum {k}')
    m.add(crackle(D, rng, rate=18), -18, wet=.3, env=curve(D, [(0, 0), (1, 1), (7, 1), (9, .2)]), name='embers')
    m.add(wind(D, rng, 250, 800, rate=.25), -14, wet=.35, env=curve(D, [(0, .3), (3, 1), (10, .4)]), name='ash wind')
    m.add(pad(['G1', 'D2'], D, rng, bright=700, rolloff=.9, vib_cents=3), -3, wet=.5, env=curve(D, [(0, 0), (.8, .6), (4, 1), (9, .3)]), name='low horn drone')
    m.add(bed(D, rng, ['G2', 'Bb2', 'D3', 'F3'], gains=[1, .8, .7, .4], bright=1000), -4, wet=.55, env=curve(D, [(0, 0), (1.6, 1), (7, 1), (10, .5)]), name='G minor')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2300)


def babylonian_captivity(rng, D=10.0):
    m = Mix(D)
    m.add(water(D, rng, 140, 800), -14, wet=.35, env=curve(D, [(0, 0), (1.2, 1), (8, 1), (10, .4)]), name='the river')
    m.add(bed(D, rng, ['G1', 'G2', 'D3', 'Bb3'], gains=[1, 1, .7, .5], bright=900), -3, wet=.6, env=curve(D, [(0, 0), (1.2, 1), (8, 1), (10, .5)]), name='G minor')
    for at, nt, dur, lg in [(1.2, 'D4', 1.9, -8), (2.9, 'C4', 1.9, -13), (4.6, 'Bb3', 2.0, -15), (6.4, 'A3', 3.3, -16.5)]:
        env = curve(dur, [(0, 0), (.35, 1), (dur - .9, .85), (dur, 0)])
        m.add(choir([nt], dur, rng, vowel='o'), lg, at=at, wet=.75, env=env, name=f'lament {nt}')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.8, damp=2300)


def return_from_exile(rng, D=10.0):
    m = Mix(D)
    for nt, at, g in [('G2', 0, 1), ('D3', 1.0, .9), ('G3', 2.0, .8), ('B3', 3.0, .6), ('D4', 4.0, .5), ('F#4', 5.0, .4), ('A4', 5.8, .25)]:
        d = D - at
        br = curve(d, [(0, 700), (6, 1900)])
        m.add(pad([nt], d, rng, bright=br, rolloff=.6, detune=(-4, 0, 4), shimmer=.2, vib_cents=2, gains=[g]), 0, at=at, wet=.55, env=lenv(D, at, [(0, 0), (at + 1.4, 1), (7.5, 1), (10, .5)]), name=f'rising {nt}')
    for at, nt, g in [(2.6, 'D4', -13), (4.0, 'G4', -13), (5.4, 'B4', -13)]:
        m.add(bell(hz(nt), 3.5, rng, decay=3.0, bright=.4), -5, at=at, wet=.7, name=f'bell {nt}')
    m.add(wind(D, rng, 200, 500, rate=.2), -10, wet=.35, env=curve(D, [(0, 1), (3, 0), (10, 0)]), name='the last of the wind')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2600)


def birth_of_christ(rng, D=10.0):
    m = Mix(D)
    m.add(bed(D, rng, ['G2', 'D3', 'F#3', 'B3'], gains=[1, .8, .6, .4], bright=800), -3, wet=.6, env=curve(D, [(0, 0), (1.4, 1), (7.5, 1), (10, .6)]), name='soft pad')
    m.add(lp(pink(int(D * SR), rng), 300) * .8, -24, wet=.3, env=curve(D, [(0, 0), (1.5, 1), (10, .6)]), name='night air')
    for at, nt in [(1.4, 'B4'), (2.7, 'D5'), (4.0, 'G4'), (5.0, 'A4'), (6.3, 'B4')]:
        m.add(bell(hz(nt), 3.6, rng, decay=2.6, bright=.3), -13, at=at, wet=.8, pan_pos=rng.uniform(-.2, .2), name=f'lullaby {nt}')
    star = voice(hz('G6'), 5.2, rng, bright=2000, rolloff=2, vib_cents=4, vib_hz=4.2, shimmer=.1)
    m.add(star, -25, at=2.8, wet=.8, env=curve(5.2, [(0, 0), (1.5, 1), (3.5, 1), (5.2, 0)]), name='the star')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=4.0, damp=2600)


def crucifixion_and_pentecost(rng, D=10.0):
    m = Mix(D)
    m.add(pad(['G1', 'G2', 'Bb2', 'D3', 'F3'], D, rng, gains=[1, 1, .7, .6, .4], bright=900, rolloff=.8, vib_cents=2), -2, wet=.5,
          env=curve(D, [(0, 0), (.7, 1), (3.0, 1), (4.8, 0)]), name='darkness')
    m.add(rumble(3.8, rng, lo=60, decay=2.2), -3, at=.6, wet=.5, name='thunder 1')
    m.add(rumble(3.0, rng, lo=66, decay=1.8), -8, at=2.0, wet=.5, name='thunder 2')
    centre = np.exp(curve(D, [(0, np.log(180)), (2.4, np.log(180)), (6.5, np.log(1100)), (10, np.log(700))]))
    gust = morph_bp(pink(int(D * SR), rng), centre, bw_oct=1.6)
    gust = gust / np.std(gust) * (0.7 + 0.3 * np.tanh(wander(D, .5, rng)))
    m.add(gust, -9, wet=.4, env=curve(D, [(0, 0), (2.6, 0), (4.8, 1), (7, .8), (10, .3)]), name='the mighty wind')
    light = ['G2', 'D3', 'G3', 'B3', 'D4', 'F#4', 'A4']
    m.add(pad(light, D, rng, gains=[1, .9, .8, .7, .5, .4, .25], bright=curve(D, [(0, 900), (5, 900), (8, 2600)]), rolloff=.6, detune=(-4, 0, 4), shimmer=.25, vib_cents=2), -1, wet=.6,
          env=curve(D, [(0, 0), (4.0, 0), (6.0, 1), (8, 1), (10, .6)]), name='the light (G lydian)')
    m.add(choir(['D3', 'G3', 'B3', 'D4'], D, rng, vowel='a'), -9, wet=.75, env=curve(D, [(0, 0), (5.2, 0), (6.8, 1), (9, .8), (10, .4)]), name='choir')
    m.add(sparkle(D, rng, n=10), -19, wet=.6, env=curve(D, [(0, 0), (5.5, 0), (7, 1), (10, .5)]), name='fire on the heads')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2500)


def fall_of_rome(rng, D=12.0):
    m = Mix(D)
    br = curve(D, [(0, 450), (3.2, 1500), (5, 1300), (11, 500)])
    for i, (nt, g) in enumerate([('G2', 1), ('D3', .8)]):
        f = hz(nt) * 2 ** (curve(D, [(0, 0), (4.0, 0), (11, -1200)]) / 1200)
        v = voice(f, D, rng, bright=br, rolloff=.7, vib_cents=4, vib_hz=.5, shimmer=.2)
        v2 = voice(f * 2 ** (6 / 1200), D, rng, bright=br, rolloff=.7, vib_cents=4, vib_hz=.4, shimmer=.2)
        m.add((v + v2) * g / 2, -3, wet=.55, env=curve(D, [(0, 0), (.8, 0), (3.2, 1), (4.6, .9), (8, .3), (12, 0)]), name=f'horn {nt}')
    n = int(D * SR)
    cut = np.exp(curve(D, [(0, np.log(400)), (3.4, np.log(400)), (11, np.log(50))]))
    col = morph_lp(brown(n, rng), cut)
    m.add(col / np.std(col), -9, wet=.4, env=curve(D, [(0, 0), (3, 0), (4, 1), (9, .6), (12, .1)]), name='collapse')
    for at, g in [(3.6, -3), (5.1, -5), (6.2, -7), (7.7, -9)]:
        m.add(rumble(2.4, rng, lo=60, decay=1.1), g, at=at, wet=.5, name='crumbling')
    m.add(crackle(D, rng, rate=16), -20, wet=.3, env=curve(D, [(0, 0), (3.2, 0), (4, 1), (8, .8), (10, 0)]), name='debris')
    m.add(wind(D, rng, 250, 550, rate=.2), -14, wet=.35, env=curve(D, [(0, 0), (6.5, 0), (8.5, 1), (12, .5)]), name='wind in the ruins')
    m.add(bell(hz('D3'), 5.0, rng, decay=5.0), -12, at=8.2, wet=.7, name='a lone bell')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=4.0, damp=2400, trim=-1.0)      # its big collapse reads louder than the rest, so a little less


def reformation(rng, D=10.0):
    m = Mix(D)
    m.add(bed(D, rng, ['G1', 'G2'], gains=[1, .8], bright=800), -8, wet=.5, env=curve(D, [(0, 0), (.5, .6), (10, .8)]), name='low drone')
    for k, (at, g) in enumerate([(.45, -6), (1.35, -5), (2.25, -4)]):
        m.add(tap(rng, f=620 + 40 * k), g, at=at, wet=.6, name=f'hammer {k + 1}')
    m.add(bell(hz('G3'), 6.0, rng, decay=5.2), -11, at=3.1, wet=.7, name='church bell')
    m.add(bell(hz('D3'), 4.5, rng, decay=4.5), -15, at=6.0, wet=.7, name='second bell')
    org = organ(['G2', 'D3', 'G3', 'B3', 'D4', 'A4'], 7.2, rng)
    m.add(org, -4, at=3.0, wet=.6, env=curve(7.2, [(0, 0), (.9, 1), (4.6, 1), (7.2, .2)]), name='organ chord')
    m.add(murmur(D, rng, 8), -15, wet=.5, env=curve(D, [(0, 0), (2.9, 0), (4, 1), (8, 1), (10, .3)]), name='the people')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.8, damp=2500)


PIECES = {
    'the-flood': the_flood, 'tower-of-babel': tower_of_babel, 'call-of-abraham': call_of_abraham, 'binding-of-isaac': binding_of_isaac,
    'the-exodus': the_exodus, 'solomon-s-temple': solomons_temple, 'kingdom-divides': kingdom_divides, 'fall-of-samaria': fall_of_samaria,
    'babylonian-captivity': babylonian_captivity, 'return-from-exile': return_from_exile, 'birth-of-christ': birth_of_christ,
    'crucifixion-and-pentecost': crucifixion_and_pentecost, 'fall-of-rome': fall_of_rome, 'reformation': reformation,
}


def build(name, report=False):
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    m, opts = PIECES[name](rng)
    if report:
        print(m.report())
    trim = opts.pop('trim', 0.0)
    x = m.render(**opts)
    x = match_eq(x, ref(), strength=0.85, limit=30)
    x = match_eq(x, ref(), strength=0.85, limit=12)
    y = master(x, m.d, target_rms_db=-29.3 + trim)
    os.makedirs(OUT, exist_ok=True)
    write_mp3(y, os.path.join(OUT, name + '.mp3'))
    return y


def fmt(r):
    return (f"RMS {r['rms']:.1f} | peak {r['peak']:.1f} | centroid {r['centroid']:.0f} Hz | 95% rolloff {r['roll95']:.0f} Hz | "
            f"stereo {r['side_mid']:.1f} dB | bands " + ' '.join(f'{b:.0f}' for b in r['bands'][:6]))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    report = '--report' in sys.argv
    # the original film's soundtrack, as it was (only converted for the web)
    if not args or 'creation' in args:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-c:a', 'libmp3lame', '-b:a', '192k', '-ar', str(SR), os.path.join(OUT, 'creation.mp3')], check=True)
        print('creation      (original soundtrack)')
    for name in (args or PIECES):
        if name == 'creation':
            continue
        print(f'{name:26s}', end=' ', flush=True)
        y = build(name, report)
        print(fmt(measure(y)))
