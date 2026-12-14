"""Builds the continuous soundscape of the event reel into ../../audio/.

The sound never stops, like a story told in one breath:

  drone.mp3        a quiet, warm bed on G (root and fifth only) that plays without a break while sound is on;
  <event id>.mp3   one seamless loop per event with that event's character (rain and thunder, a crowd, a heartbeat,
                   hammer blows...), faded in over the drone when the story reaches the event and faded out when it
                   moves on;
  loops.json       for every file where the looping window starts and how long it is (in seconds).

Every loop is exactly periodic (see synth.py), so playing a window of one period in a loop has no join at all. A file
is: 0.5 s of lead-in (the end of the period, so that playback can start anywhere), the period itself, and 0.25 s of
spare. The soundtrack of the original "Stworzenie świata" film (source/creation.m4a) opens the Creation file as it
was, and the loop of that event grows under it.

The sounds are tuned to sit with that soundtrack: the same dark colour (the average spectrum of drone + layer is
matched to the original), a nearly mono image (the files are mono), the same loudness, a G-centred modal harmony.

    python3 make_loops.py                 # everything (four at a time)
    python3 make_loops.py the-flood       # just one (add --report to print the level of every layer)
    python3 make_loops.py drone

Needs numpy, scipy, soundfile and ffmpeg. The seeds are fixed, so a run always gives the same sounds.
"""
import json
import os
import subprocess
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth as S  # noqa: E402
from synth import *  # noqa: E402,F401,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'audio'))
SRC = os.path.join(HERE, 'source', 'creation.m4a')

PERIOD = 20.0          # seconds in the loop of an event
DRONE_PERIOD = 24.0    # the drone is a little longer, so that drone and layer do not line up
LEAD, TAIL = 0.5, 0.25
DRONE_DB = -36.5       # RMS of the drone alone; with a layer (-30.3) the two add up to the loudness of the original (-29.3)
LAYER_DB = -30.3
ORIGINAL_DB = -1.0     # the original soundtrack as heard in the Creation file (it has the drone beneath it)


# ── small helpers shared by the pieces ─────────────────────────────────────

def bed(d, rng, notes, gains=None, bright=1500.0, rolloff=0.6, detune=(-4, 0, 4), shimmer=0.2, **kw):
    """The harmonic bed: stacked partials, slightly detuned, drifting slowly."""
    return pad(notes, d, rng, detune=detune, gains=gains, bright=bright, rolloff=rolloff, shimmer=shimmer, vib_cents=2.0, **kw)


def glide(note, D, pts):
    """A note whose pitch moves: pts are (time, cents from the note), cyclic."""
    return hz(note) * 2 ** (curve(D, pts) / 1200)


# ── the drone ──────────────────────────────────────────────────────────────

def build_drone():
    S.set_period(DRONE_PERIOD)
    rng = np.random.default_rng(zlib.crc32(b'drone'))
    D = loop_len()
    m = Mix()
    # root and fifth only, so that every mode above it (minor, Lydian, Dorian...) sits well
    # (the original soundtrack has G2 and G3 as its strongest lines; D is only a faint fifth above them)
    for nt, g in [('G1', .6), ('G2', 1.0), ('D3', .3), ('G3', .85), ('D4', .3)]:
        m.add(pad([nt], D, rng, detune=(-4, 0, 4), bright=700, rolloff=1.1, shimmer=.3, vib_cents=2.0, gains=[g]), 0, wet=.5,
              env=curve(D, [(0, .9), (8, 1), (16, .92)]), name=nt)
    m.add(haze(D, rng, top=1500), -28, wet=.3, name='haze')
    x = m.render(rt60=3.5, damp=2000)
    y = loop_master(x, DRONE_DB, lp_hz=2000, ride=0)
    return y, periodicity(x)


# ── the pieces ─────────────────────────────────────────────────────────────
# Each builder returns (mix, render options). Levels are relative: the bed is 0 dB, the rest sit around it.
# Curves are cyclic: the points are times inside the 20 s period and the value comes back round to the first one.

def creation(rng):
    D = loop_len()
    m = Mix()
    m.add(bed(D, rng, ['G3', 'B3', 'D4', 'F#4', 'A4', 'C#5'], gains=[1, .9, .8, .65, .45, .3], bright=1500, shimmer=.3), 0, wet=.6,
          env=curve(D, [(0, .8), (7, 1), (14, .85)]), name='lydian bed')
    m.add(bed(D, rng, ['D3', 'G3'], gains=[1, .6], bright=900), -5, wet=.6, env=curve(D, [(0, 1), (9, .5), (16, .9)]), name='low voices')
    m.add(bed(D, rng, ['C4'], bright=1100), -9, wet=.6, env=curve(D, [(0, 0), (8, 0), (11, 1), (15, 0)]), name='C (sus)')
    m.add(haze(D, rng), -26, wet=.2, name='haze')
    return m, dict(rt60=4.0, damp=2600)


def the_flood(rng):
    D = loop_len()
    m = Mix()
    m.add(bed(D, rng, ['G2', 'D3', 'Bb3', 'G3', 'F4'], gains=[.9, .8, .55, .6, .25], bright=1100), -1, wet=.5, env=curve(D, [(0, .85), (7, 1), (14, .9)]), name='bed G minor')
    m.add(bed(D, rng, ['Ab2'], bright=700), -11, wet=.5, env=curve(D, [(0, 0), (4, 0), (7, 1), (13, 1), (16.5, 0)]), name='minor second')
    m.add(rain(D, rng), -15, wet=.25, env=curve(D, [(0, .85), (5, 1), (12, 1), (17, .85)]), name='rain')
    m.add(rumble(3.8, rng, lo=62, decay=2.0), -5, at=3.0, wet=.5, name='thunder 1')
    m.add(rumble(3.8, rng, lo=70, decay=2.4), -9, at=12.5, wet=.5, name='thunder 2')
    m.add(water(D, rng, 120, 700), -15, wet=.3, env=curve(D, [(0, .7), (6, 1), (14, .8), (18, .7)]), name='water')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2400)


def tower_of_babel(rng):
    D = loop_len()
    m = Mix()
    tower = [('D2', 0), ('A2', 60), ('E3', -90), ('B3', 140), ('F#4', -170), ('C#5', 110)]
    for i, (nt, drift) in enumerate(tower):      # a tower of fifths, one voice joining after another; then the voices drift apart and come back
        f = glide(nt, D, [(0, 0), (6, 0), (13, drift)])
        env = curve(D, [(0, .45), (1.2 + 2.0 * i, 1), (15, 1), (19, .45)])
        m.add(pad([f], D, rng, bright=1300, rolloff=.6, detune=(-5, 0, 5), shimmer=.2, vib_cents=2), -1, wet=.5, env=env, name=f'voice {nt}')
    m.add(murmur(D, rng, 12), -10, wet=.45, env=curve(D, [(0, .5), (5, 1), (13, .7), (18, .45)]), name='crowd')
    m.add(rumble(4.0, rng, lo=58, decay=1.6), -5, at=9.5, wet=.5, name='the stone gives way')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.8, damp=2400)


def call_of_abraham(rng):
    D = loop_len()
    m = Mix()
    m.add(wind(D, rng, 200, 600, rate=.18), -13, wet=.35, env=curve(D, [(0, .5), (6, 1), (14, .7)]), name='desert wind')
    m.add(bed(D, rng, ['G2', 'D3', 'G3', 'A3'], gains=[1, .8, .55, .3], bright=1200), -3, wet=.55, env=curve(D, [(0, .6), (7, 1), (14, .8)]), name='open fifths')
    motif = [(1.5, 'G3', 0, -.3), (3.3, 'D4', -2, .3), (5.0, 'A3', -3, -.2), (6.6, 'G3', -4, .2),
             (11.5, 'D4', 0, .25), (13.3, 'A3', -2, -.25), (15.0, 'G3', -3, .2), (16.6, 'D4', -4, -.2)]
    for at, nt, g, p in motif:
        m.add(pluck(hz(nt), 3.2, rng), -3 + g, at=at, wet=.6, pan_pos=p, name=f'pluck {nt}')
    call = voice(hz('D5'), 3.2, rng, bright=900, rolloff=1.6, vib_cents=7, vib_hz=5.2, shimmer=.1)
    m.add(call, -11, at=8.2, wet=.7, env=curve(3.2, [(0, 0), (1.2, 1), (2.2, .8), (3.2, 0)]), name='the call')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2500)


def binding_of_isaac(rng):
    D = loop_len()
    m = Mix()
    # twenty seconds of one drama: tension builds for fourteen (heartbeat, a cluster, a thin rising tone), then it lets go
    m.add(pad(['G2', 'Ab2', 'D3'], D, rng, gains=[.9, .7, .5], bright=900, rolloff=.8, vib_cents=2), -2, wet=.5,
          env=curve(D, [(0, .35), (1.5, 1), (13, 1), (14.4, 0), (18, 0)]), name='cluster')
    f1 = 880 + 160 * curve(S.PER, [(0, 0), (13.5, 1), (13.7, 0)])
    thin = tile3(np.sin(2 * np.pi * np.cumsum(f1) / SR) * curve(S.PER, [(0, 0), (1, 0), (13.0, 1), (13.7, 0)]))
    m.add(thin, -22, wet=.5, name='the knife (thin tone)')
    for k in range(14):
        m.add(thud(1.0, rng, f0=80, f1=40, decay=.15, click=.2), -2, at=.4 + k, wet=.35, name='heart' if k == 0 else f'heart {k}')
        m.add(thud(1.0, rng, f0=70, f1=38, decay=.12, click=.15), -7, at=.4 + k + .27, wet=.35, name='heart b' if k == 0 else f'heart {k}b')
    m.add(pad(['G2', 'D3', 'G3', 'B3', 'D4', 'F#4'], D, rng, gains=[1, .9, .8, .6, .45, .3], bright=1300, rolloff=.6, detune=(-4, 0, 4), shimmer=.2, vib_cents=2),
          -2, wet=.6, env=curve(D, [(0, .3), (6, 0), (13.6, 0), (15.2, 1), (18, .8), (19.6, .45)]), name='release chord')
    m.add(bell(hz('G4'), 4.5, rng, decay=3.5), -12, at=14.05, wet=.7, name='bell')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2400)


def the_exodus(rng):
    D = loop_len()
    m = Mix()
    m.add(water(D, rng, 150, 1200), -12, wet=.3, env=curve(D, [(0, .5), (4, 1), (10, .8), (16, .4)]), name='the sea')
    m.add(wind(D, rng, 220, 800, rate=.3), -15, wet=.35, env=curve(D, [(0, .4), (5, 1), (11, .5), (17, .3)]), name='wind')
    for k in range(14):                          # a march across the sea, a beat a second, fading as it goes
        m.add(drum(rng), -3 - .7 * k, at=.5 + k, wet=.45, pan_pos=(-.15 if k % 2 else .15), name=f'drum {k}')
    m.add(bed(D, rng, ['A2', 'D3', 'A3', 'C4'], gains=[1, .9, .6, .3], bright=1300), -2, wet=.5, env=curve(D, [(0, .6), (6, 1), (14, .8)]), name='D dorian')
    m.add(bed(D, rng, ['F3'], bright=1100), -4, wet=.5, env=curve(D, [(0, 1), (8, 1), (10, 0), (18.5, 0)]), name='F (minor third)')
    m.add(bed(D, rng, ['F#3'], bright=1100), -4, wet=.5, env=curve(D, [(0, 0), (8, 0), (10, 1), (18, 1), (19.5, 0)]), name='F# (it turns major)')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2500)


def solomons_temple(rng):
    D = loop_len()
    m = Mix()
    m.add(choir(['G2', 'D3', 'G3', 'B3', 'D4', 'F#4'], D, rng, vowel='a'), -3, wet=.7, env=curve(D, [(0, .6), (5, 1), (13, 1), (18, .6)]), name='choir')
    m.add(bed(D, rng, ['G2', 'D3'], gains=[.8, .5], bright=900), -3, wet=.55, env=curve(D, [(0, .8), (8, 1), (15, .9)]), name='low bed')
    m.add(bell(hz('G3'), 6.0, rng, decay=5.0), -6, at=.5, wet=.7, name='great bell')
    m.add(bell(hz('D4'), 5.0, rng, decay=4.0), -11, at=7.0, wet=.7, name='second bell')
    m.add(bell(hz('B3'), 5.0, rng, decay=4.0), -10, at=13.5, wet=.7, name='third bell')
    m.add(sparkle(D, rng, n=28), -15, wet=.6, name='gold')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=4.6, damp=2600)


def kingdom_divides(rng):
    D = loop_len()
    m = Mix()
    for nt in ('G2', 'G3'):                      # one voice splits into two that drift apart, and later come back together
        for i, cents in enumerate((300, -200)):
            f = glide(nt, D, [(0, 0), (1.5, 0), (8, cents), (11, cents), (18, 0)])
            m.add(pad([f], D, rng, bright=1100, rolloff=.7, detune=(-3, 3), shimmer=.2, vib_cents=2), -2, wet=.5, pan_pos=(-.2 if i == 0 else .2),
                  env=curve(D, [(0, 1), (9, .8), (15, 1)]), name=f'{nt} voice {i + 1}')
    m.add(bed(D, rng, ['G2', 'D3'], gains=[.8, .5], bright=800), -5, wet=.5, env=curve(D, [(0, .8), (10, 1), (16, .8)]), name='root')
    m.add(rumble(3.2, rng, lo=75, decay=1.2), -2, at=5.0, wet=.5, name='the crack')
    m.add(crackle(1.2, rng, rate=40), -17, at=5.05, wet=.4, name='splinters')
    m.add(wind(D, rng, 200, 520, rate=.2), -17, wet=.35, env=curve(D, [(0, .4), (8, 1), (16, .5)]), name='wind')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.4, damp=2400)


def fall_of_samaria(rng):
    D = loop_len()
    m = Mix()
    hits = [(.5, -5), (1.0, -8), (2.2, -6), (2.7, -9), (4.4, -8), (4.9, -11), (6.6, -12)]
    for rep in (0, 10):
        for k, (at, g) in enumerate(hits):
            m.add(drum(rng, f0=90, f1=48, decay=.28, muffled=320), g, at=at + rep, wet=.6, pan_pos=(-.4 if k % 2 else .35), name=f'far drum {k}' if rep == 0 else f'far drum {k}+')
    m.add(crackle(D, rng, rate=18), -18, wet=.3, env=curve(D, [(0, .5), (4, 1), (13, 1), (17, .4)]), name='embers')
    m.add(wind(D, rng, 250, 800, rate=.25), -14, wet=.35, env=curve(D, [(0, .4), (6, 1), (15, .6)]), name='ash wind')
    m.add(pad(['G2', 'D3'], D, rng, bright=700, rolloff=.9, vib_cents=3), -5, wet=.5, env=curve(D, [(0, .5), (6, 1), (14, .7)]), name='low horn')
    m.add(bed(D, rng, ['Bb2', 'D3', 'F3', 'G3'], gains=[.8, .7, .4, .5], bright=1000), -4, wet=.55, env=curve(D, [(0, .8), (8, 1), (15, .8)]), name='G minor')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2300)


def babylonian_captivity(rng):
    D = loop_len()
    m = Mix()
    m.add(water(D, rng, 140, 800), -14, wet=.35, env=curve(D, [(0, .6), (5, 1), (14, .9)]), name='the river')
    m.add(bed(D, rng, ['G2', 'D3', 'Bb3'], gains=[1, .7, .5], bright=900), -3, wet=.6, env=curve(D, [(0, .8), (8, 1), (15, .85)]), name='G minor')
    phrase = [(0, 'D4', 1.9, -8), (1.7, 'C4', 1.9, -13), (3.4, 'Bb3', 2.0, -15), (5.2, 'A3', 3.3, -16.5)]
    for base, extra in [(1.2, 0), (11.2, -2)]:   # the lament sung twice in a cycle, the second time a little more softly
        for dt, nt, dur, lg in phrase:
            m.add(choir([nt], dur, rng, vowel='o'), lg + extra, at=base + dt, wet=.75, env=curve(dur, [(0, 0), (.35, 1), (dur - .9, .85), (dur, 0)]), name=f'lament {nt}')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.8, damp=2300)


def return_from_exile(rng):
    D = loop_len()
    m = Mix()
    br = curve(D, [(0, 700), (12, 1900)])
    for nt, at, g in [('G2', .5, 1), ('D3', 1.5, .9), ('G3', 2.5, .8), ('B3', 3.5, .6), ('D4', 4.5, .5), ('F#4', 5.5, .4), ('A4', 6.3, .25)]:
        m.add(pad([nt], D, rng, bright=br, rolloff=.6, detune=(-4, 0, 4), shimmer=.2, vib_cents=2, gains=[g]), 0, wet=.55,
              env=curve(D, [(0, 0), (at + 1.4, 1), (16, 1), (19.5, 0)]), name=f'rising {nt}')
    for base in (0, 10):
        for at, nt in [(2.6, 'D4'), (4.0, 'G4'), (5.4, 'B4')]:
            m.add(bell(hz(nt), 3.5, rng, decay=3.0, bright=.4), -5, at=at + base, wet=.7, name=f'bell {nt}' if base == 0 else f'bell {nt}+')
    m.add(wind(D, rng, 200, 500, rate=.2), -10, wet=.35, env=curve(D, [(0, 1), (3, 0), (16, 0), (19, .6)]), name='the last of the wind')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2600)


def birth_of_christ(rng):
    D = loop_len()
    m = Mix()
    m.add(bed(D, rng, ['G2', 'D3', 'F#3', 'B3'], gains=[1, .8, .6, .4], bright=800), -3, wet=.6, env=curve(D, [(0, .8), (7, 1), (14, .85)]), name='soft pad')
    m.add(lp(pink(int(D * SR), rng), 300) * .8, -24, wet=.3, env=curve(D, [(0, .6), (6, 1), (14, .7)]), name='night air')
    lullaby = [(1.4, 'B4'), (2.7, 'D5'), (4.0, 'G4'), (5.0, 'A4'), (6.3, 'B4'), (11.4, 'D5'), (12.7, 'B4'), (14.0, 'A4'), (15.0, 'G4'), (16.3, 'A4')]
    for at, nt in lullaby:
        m.add(bell(hz(nt), 3.6, rng, decay=2.6, bright=.3), -13, at=at, wet=.8, pan_pos=rng.uniform(-.2, .2), name=f'lullaby {nt}')
    for at in (2.8, 12.8):
        star = voice(hz('G6'), 5.2, rng, bright=2000, rolloff=2, vib_cents=4, vib_hz=4.2, shimmer=.1)
        m.add(star, -25, at=at, wet=.8, env=curve(5.2, [(0, 0), (1.5, 1), (3.5, 1), (5.2, 0)]), name='the star' if at < 10 else 'the star+')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=4.0, damp=2600)


def crucifixion_and_pentecost(rng):
    D = loop_len()
    m = Mix()
    # darkness, then the rush of the wind, then the light: one turn of the story in twenty seconds
    m.add(pad(['G2', 'Bb2', 'D3', 'F3'], D, rng, gains=[1, .7, .6, .4], bright=900, rolloff=.8, vib_cents=2), -2, wet=.5,
          env=curve(D, [(0, 1), (4, 1), (7, .1), (16.5, .1)]), name='darkness')
    m.add(rumble(3.8, rng, lo=60, decay=2.2), -3, at=.6, wet=.5, name='thunder 1')
    m.add(rumble(3.0, rng, lo=66, decay=1.8), -8, at=2.0, wet=.5, name='thunder 2')
    centre = np.exp(curve(D, [(0, np.log(180)), (4, np.log(180)), (9, np.log(1100)), (14, np.log(700))]))
    gust = morph_bp(pink(int(D * SR), rng), centre, bw_oct=1.6)
    gust = gust / np.std(gust) * (0.7 + 0.3 * np.tanh(wander(D, .5, rng)))
    m.add(gust, -3, wet=.4, env=curve(D, [(0, 0), (5, 0), (8, 1), (11, .9), (14, .1)]), name='the mighty wind')
    light = ['G2', 'D3', 'G3', 'B3', 'D4', 'F#4', 'A4']
    m.add(pad(light, D, rng, gains=[1, .9, .8, .7, .5, .4, .25], bright=curve(D, [(0, 900), (11, 900), (15, 2600)]), rolloff=.6, detune=(-4, 0, 4), shimmer=.25, vib_cents=2), -1, wet=.6,
          env=curve(D, [(0, 0), (9, 0), (13, 1), (17, 1), (19, .4)]), name='the light (G lydian)')
    m.add(choir(['D3', 'G3', 'B3', 'D4'], D, rng, vowel='a'), -9, wet=.75, env=curve(D, [(0, 0), (10, 0), (13.5, 1), (17.5, .8), (19.3, 0)]), name='choir')
    m.add(sparkle(D, rng, n=20), -19, wet=.6, env=curve(D, [(0, 0), (10, 0), (13.5, 1), (18, .6), (19.5, 0)]), name='fire on the heads')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.6, damp=2500)


def fall_of_rome(rng):
    D = loop_len()
    m = Mix()
    br = curve(D, [(0, 450), (3.2, 1500), (5, 1300), (11, 500)])
    sag = curve(D, [(0, 0), (4, 0), (13, -400), (17, -400)])     # the horns sag and slowly recover
    for nt, g in [('G2', 1), ('D3', .8)]:
        f = hz(nt) * 2 ** (sag / 1200)
        v = voice(f, D, rng, bright=br, rolloff=.7, vib_cents=4, vib_hz=.5, shimmer=.2)
        v2 = voice(f * 2 ** (6 / 1200), D, rng, bright=br, rolloff=.7, vib_cents=4, vib_hz=.4, shimmer=.2)
        m.add((v + v2) * g / 2, -3, wet=.55, env=curve(D, [(0, .5), (3.2, 1), (4.6, .9), (8, .5), (14, .45)]), name=f'horn {nt}')
    cut = np.exp(curve(D, [(0, np.log(400)), (3.4, np.log(400)), (11, np.log(50)), (16, np.log(200))]))
    col = morph_lp(brown(int(D * SR), rng), cut)
    m.add(col / np.std(col), -11, wet=.4, env=curve(D, [(0, 0), (3, 0), (4, 1), (9, .6), (14, .1)]), name='collapse')
    for at, g in [(3.6, -3), (5.1, -5), (6.2, -7), (7.7, -9), (13.6, -9), (15.1, -11)]:
        m.add(rumble(2.4, rng, lo=60, decay=1.1), g, at=at, wet=.5, name='crumbling')
    m.add(crackle(D, rng, rate=16), -20, wet=.3, env=curve(D, [(0, 0), (3.2, 0), (4, 1), (8, .8), (10, 0)]), name='debris')
    m.add(wind(D, rng, 250, 550, rate=.2), -9, wet=.35, env=curve(D, [(0, .5), (6.5, 0), (8.5, 1), (14, .8)]), name='wind in the ruins')
    m.add(bell(hz('D3'), 5.0, rng, decay=5.0), -12, at=8.2, wet=.7, name='a lone bell')
    m.add(bell(hz('D3'), 5.0, rng, decay=5.0), -15, at=18.2, wet=.7, name='a lone bell+')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=4.0, damp=2400)


def reformation(rng):
    D = loop_len()
    m = Mix()
    m.add(organ(['G2', 'D3', 'G3', 'B3', 'D4', 'A4'], D, rng), -4, wet=.6, env=curve(D, [(0, .8), (6, 1), (14, .85)]), name='organ chord')
    for k, (at, g) in enumerate([(1.5, -6), (2.4, -5), (3.3, -4)]):          # three hammer blows
        m.add(tap(rng, f=620 + 40 * k), g, at=at, wet=.6, name=f'hammer {k + 1}')
    m.add(bell(hz('G3'), 6.0, rng, decay=5.2), -11, at=4.2, wet=.7, name='church bell')
    m.add(bell(hz('D3'), 4.5, rng, decay=4.5), -15, at=12.0, wet=.7, name='second bell')
    m.add(murmur(D, rng, 8), -15, wet=.5, env=curve(D, [(0, .3), (5, 1), (12, 1), (17, .3)]), name='the people')
    m.add(haze(D, rng), -28, wet=.2, name='haze')
    return m, dict(rt60=3.8, damp=2500)


PIECES = {
    'creation': creation, 'the-flood': the_flood, 'tower-of-babel': tower_of_babel, 'call-of-abraham': call_of_abraham,
    'binding-of-isaac': binding_of_isaac, 'the-exodus': the_exodus, 'solomon-s-temple': solomons_temple, 'kingdom-divides': kingdom_divides,
    'fall-of-samaria': fall_of_samaria, 'babylonian-captivity': babylonian_captivity, 'return-from-exile': return_from_exile,
    'birth-of-christ': birth_of_christ, 'crucifixion-and-pentecost': crucifixion_and_pentecost, 'fall-of-rome': fall_of_rome, 'reformation': reformation,
}


# ── from a period to a file ────────────────────────────────────────────────

def residual_target(drone):
    """The colour a layer should have so that drone + layer together have the colour of the original soundtrack:
    the original's spectrum with the drone's part taken away (never lower than 10 dB under the original)."""
    c, ref_db = third_octave(load_audio(SRC))
    _, dr_db = third_octave(drone)
    res = 10 ** (ref_db / 10) - 10 ** (dr_db / 10)
    return c, 10 * np.log10(np.maximum(res, 10 ** ((ref_db - 10) / 10)))


def to_file(p, intro=None, ramp_from=None, start=LEAD):
    """The samples of a file: the period p, with LEAD seconds before it (the end of the period) and TAIL seconds after
    it (the start of the period). With an intro (the original soundtrack, 'start' seconds of it) the loop grows under
    the intro from ramp_from seconds on and is at full level when the loop window begins."""
    n_start, n_tail = int(round(start * SR)), int(round(TAIL * SR))
    idx = (np.arange(n_start) - n_start) % S.N1        # where in the period each lead-in sample falls
    pre = p[idx]
    if intro is not None:
        t = np.arange(n_start) / SR
        u = np.clip((t - ramp_from) / (start - ramp_from), 0, 1)
        pre = pre * (u * u * (3 - 2 * u))
        pre[:len(intro)] += intro[:n_start]
    return np.concatenate([pre, p, p[:n_tail]])


def decode(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def build_layer(name, drone, report=False):
    S.set_period(PERIOD)
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    m, opts = PIECES[name](rng)
    if report:
        print(m.report())
    x = m.render(**opts)
    per = periodicity(x)
    p = loop_master(x, LAYER_DB, eq_target=residual_target(drone))
    start, intro, ramp_from = LEAD, None, None
    if name == 'creation':                         # the original soundtrack opens this file, exactly as it was
        orig = load_audio(SRC).mean(axis=1) * db(ORIGINAL_DB)
        k = int(0.15 * SR)                         # the film's audio is cut where the film ends: let its last 0.15 s fade, so that it ends without a tick
        orig[-k:] *= 0.5 * (1 + np.cos(np.pi * np.arange(k) / k))
        start, intro, ramp_from = 10.5, orig, 3.5
    f = to_file(p, intro, ramp_from, start)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + '.mp3')
    write_mp3(f, path, '96k')
    return name, p, per, start


def fmt(r, per):
    return (f"RMS {r['rms']:.1f} | peak {r['peak']:.1f} | centroid {r['centroid']:.0f} Hz | 95% rolloff {r['roll95']:.0f} Hz | "
            f"bands " + ' '.join(f'{b:.0f}' for b in r['bands'][:6]) + f" | repeats to {20 * np.log10(per + 1e-12):.0f} dB")


def work(args):
    name, drone, report = args
    return build_layer(name, drone, report)


def write_loops_json(extra=None):
    path = os.path.join(OUT, 'loops.json')
    data = json.load(open(path)) if os.path.exists(path) else {}
    data.update(extra or {})
    json.dump(dict(sorted(data.items())), open(path, 'w'), indent=1)
    open(path, 'a').write('\n')


if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    report = '--report' in sys.argv
    todo = names or ['drone'] + list(PIECES)
    os.makedirs(OUT, exist_ok=True)
    drone, per_d = build_drone()                    # every layer is matched against "the original minus the drone"
    info = {}
    if 'drone' in todo:
        S.set_period(DRONE_PERIOD)
        write_mp3(to_file(drone), os.path.join(OUT, 'drone.mp3'), '96k')
        print(f"{'drone':26s}", fmt(measure(drone), per_d), flush=True)
        info['drone'] = [LEAD, DRONE_PERIOD]
    layers = [n for n in todo if n != 'drone']
    with ProcessPoolExecutor(max_workers=min(4, max(1, len(layers)))) as ex:
        for name, p, per, start in ex.map(work, [(n, drone, report) for n in layers]):
            print(f'{name:26s}', fmt(measure(p), per), flush=True)
            info[name] = [start, PERIOD]
    write_loops_json(info)
