"""A small synthesis toolkit for the event soundscapes (numpy + scipy only).

Everything renders float arrays at SR; a stereo signal has shape (n, 2). The sounds are tuned to sit with the
soundtrack of the "Stworzenie świata" film: dark (almost all energy below 1 kHz), tonal, built from stacked
partials, a G (Lydian / modal) centre and a nearly mono image.

Loops. The soundscape never stops, so every layer is a seamless loop of one period (PER seconds, set_period()).
While a period is set, a "full length" signal has three periods (NFULL samples) and every source that is asked for
that length repeats exactly: the frequencies of partials, vibratos and amplitude drifts are snapped to whole
numbers of cycles per period, noise is made once for one period and tiled, control curves are cyclic, and short
events (bells, drums...) placed with Mix.add come round in every period. Filters and the reverb then see an endless
periodic signal, so the middle period is the steady state; loop_master() keeps that one. A window of exactly one
period of such a signal can be played in a loop with no join at all, whatever padding the MP3 encoder adds.
"""
import os
import subprocess

import numpy as np
from scipy import signal

SR = 44100
PER = None        # period of the loop being built, in seconds (None: ordinary one-shot synthesis)
N1 = 0            # samples in one period
NFULL = 0         # samples in a full-length signal: three periods, the middle one is kept
_NAMES = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8,
          'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}


def set_period(seconds):
    """Start building loops of this length (a whole number of seconds); None goes back to one-shot synthesis."""
    global PER, N1, NFULL
    if seconds:
        N1 = int(round(seconds * SR))
        PER = N1 / SR
        NFULL = 3 * N1
    else:
        PER, N1, NFULL = None, 0, 0


def loop_len():
    """The length to ask for when a source should run for the whole loop (three periods)."""
    return 3 * PER


def full(n):
    return PER is not None and n == NFULL


def snap(f):
    """A frequency or LFO rate moved to the nearest whole number of cycles per period, so that it repeats exactly."""
    if PER is None:
        return f
    return np.maximum(np.round(np.asarray(f, float) * PER), 1) / PER


def tile3(y):
    return np.tile(y, (3,) + (1,) * (np.ndim(y) - 1))


def middle(x):
    return x[N1:2 * N1]


def hz(name):
    """'G2' -> 98.0, 'F#3' -> 185.0, 'Bb3' -> 233.1 (A4 = 440 Hz)."""
    pitch, octave = name[:-1], int(name[-1])
    return 440.0 * 2 ** ((12 * (octave + 1) + _NAMES[pitch] - 69) / 12)


def db(x):
    return 10 ** (x / 20)


def T(d):
    return np.arange(int(round(d * SR))) / SR


# ── control curves ─────────────────────────────────────────────────────────

def curve(d, pts, ease=True):
    """A value that moves through (time, value) points; smoothstep between them, clamped outside.
    For a loop (d is the full length, or exactly one period) the curve is cyclic: the points are times inside one
    period, and after the last one the value comes round to the first (times before the first come from the last)."""
    n = int(round(d * SR))
    xs = np.array([p[0] for p in pts], float)
    ys = np.array([p[1] for p in pts], float)
    if full(n) or (PER is not None and n == N1):
        t = (np.arange(n) % N1) / SR
        xs = np.concatenate([[xs[-1] - PER], xs, [xs[0] + PER]])
        ys = np.concatenate([[ys[-1]], ys, [ys[0]]])
    else:
        t = np.arange(n) / SR
    idx = np.clip(np.searchsorted(xs, t, side='right') - 1, 0, len(xs) - 2)
    u = np.clip((t - xs[idx]) / np.maximum(xs[idx + 1] - xs[idx], 1e-9), 0, 1)
    if ease:
        u = u * u * (3 - 2 * u)
    return ys[idx] + (ys[idx + 1] - ys[idx]) * u


def wander(d, rate, rng):
    """Slow random movement, zero mean and unit spread; 'rate' is roughly how many wiggles per second."""
    n = int(round(d * SR))
    if full(n):
        k = max(4, int(round(PER * rate * 4)))
        ctrl = rng.standard_normal(k)
        pos = np.arange(N1) / N1 * k
        i0 = np.floor(pos).astype(int)
        fr = pos - i0
        y = lp(tile3(ctrl[i0 % k] * (1 - fr) + ctrl[(i0 + 1) % k] * fr), max(rate, 0.05))
        return y / (np.std(middle(y)) + 1e-9)
    k = max(4, int(d * rate * 4))
    y = np.interp(np.linspace(0, k - 1, n), np.arange(k), rng.standard_normal(k))
    y = lp(y, max(rate, 0.05))
    return y / (np.std(y) + 1e-9)


# ── noise and filters ──────────────────────────────────────────────────────

def lp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, min(fc, SR * 0.45), 'low', fs=SR, output='sos'), x, axis=0)


def hp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, 'high', fs=SR, output='sos'), x, axis=0)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, min(hi, SR * 0.45)], 'band', fs=SR, output='sos'), x, axis=0)


def white(n, rng):
    if full(n):
        return tile3(rng.standard_normal(N1))
    return rng.standard_normal(n)


def pink(n, rng):
    if full(n):
        spec = np.fft.rfft(rng.standard_normal(N1))
        f = np.fft.rfftfreq(N1)
        f[0] = f[1]
        y = np.fft.irfft(spec / np.sqrt(f), N1)
        return tile3(y / np.std(y))
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n)
    f[0] = f[1]
    y = np.fft.irfft(spec / np.sqrt(f), n)
    return y / np.std(y)


def brown(n, rng):
    if full(n):
        w = rng.standard_normal(N1)
        w -= w.mean()                      # a walk that ends where it began, so that it repeats
        y = hp(tile3(np.cumsum(w)), 25)
        return y / np.std(middle(y))
    y = hp(np.cumsum(rng.standard_normal(n)), 25)
    return y / np.std(y)


def morph_lp(x, fc_curve, steps=9):
    """A low-pass filter whose cut-off follows a curve (a bank of filters, cross-faded)."""
    lo, hi = float(fc_curve.min()), float(fc_curve.max())
    if hi / lo < 1.06:
        return lp(x, (lo * hi) ** 0.5)
    cs = np.geomspace(lo, hi, steps)
    bank = np.stack([lp(x, c) for c in cs])
    pos = np.interp(np.log(fc_curve), np.log(cs), np.arange(steps))
    i0 = np.clip(np.floor(pos).astype(int), 0, steps - 2)
    w = pos - i0
    cols = np.arange(len(x))
    return bank[i0, cols] * (1 - w) + bank[i0 + 1, cols] * w


def morph_bp(x, center_curve, bw_oct=1.5, steps=9):
    """A band-pass filter whose centre follows a curve; bw_oct is the width in octaves."""
    lo, hi = float(center_curve.min()), float(center_curve.max())
    if hi / lo < 1.06:
        c = (lo * hi) ** 0.5
        return bp(x, c * 2 ** (-bw_oct / 2), c * 2 ** (bw_oct / 2))
    cs = np.geomspace(lo, hi, steps)
    bank = np.stack([bp(x, c * 2 ** (-bw_oct / 2), c * 2 ** (bw_oct / 2)) for c in cs])
    pos = np.interp(np.log(center_curve), np.log(cs), np.arange(steps))
    i0 = np.clip(np.floor(pos).astype(int), 0, steps - 2)
    w = pos - i0
    cols = np.arange(len(x))
    return bank[i0, cols] * (1 - w) + bank[i0 + 1, cols] * w


# ── tonal sources ──────────────────────────────────────────────────────────

def voice(f0, d, rng, bright=1100.0, rolloff=1.0, vib_cents=3.0, vib_hz=0.33, shimmer=0.35, max_hz=5000.0):
    """One pad voice: harmonic partials with slow amplitude drift (the moving lines seen in a spectrogram).
    f0 is a frequency in Hz or an array of them (a glide); 'bright' is where the spectrum rolls off.
    In a loop the fundamental makes a whole number of cycles per period, so every partial repeats exactly."""
    n = int(round(d * SR))
    per = full(n)
    m = N1 if per else n
    t = np.arange(m) / SR
    f0a = np.full(m, float(f0)) if np.isscalar(f0) else np.asarray(f0, float)[:m]
    if per:
        vib_hz = float(snap(vib_hz))
    vib = 2 ** ((vib_cents / 1200) * np.sin(2 * np.pi * vib_hz * t + rng.uniform(0, 2 * np.pi)))
    f = f0a * vib
    if per:
        cyc = f.sum() / SR
        f = f * (round(cyc) / cyc)
    ph = 2 * np.pi * np.cumsum(f) / SR
    br = np.full(m, float(bright)) if np.isscalar(bright) else np.asarray(bright, float)[:m]
    out = np.zeros(m)
    h = 1
    while h * f0a.min() < max_hz:
        fh = h * f
        a = h ** (-rolloff) / (1 + (fh / br) ** 4) * (fh < max_hz)
        if a.max() > 2e-3:
            r = rng.uniform(0.04, 0.4)
            if per:
                r = float(snap(r))
            lfo = 1 + shimmer * np.sin(2 * np.pi * r * t + rng.uniform(0, 2 * np.pi))
            out += a * lfo * np.sin(h * ph + rng.uniform(0, 2 * np.pi))
        h += 1
    return tile3(out) if per else out


def pad(notes, d, rng, detune=(-7, 0, 7), gains=None, **kw):
    """Several notes (names or Hz, or glide arrays), each as a few slightly detuned voices."""
    out = np.zeros(int(round(d * SR)))
    for i, nt in enumerate(notes):
        f = hz(nt) if isinstance(nt, str) else nt
        g = 1.0 if gains is None else gains[i]
        for c in detune:
            out += g * voice(f * 2 ** (c / 1200) if np.isscalar(f) else f * 2 ** (c / 1200), d, rng, **kw)
    return out / np.sqrt(len(notes) * len(detune))


def choir(notes, d, rng, vowel='a', breath=0.04, **kw):
    """A choir-like pad: harmonic voices through vowel formants, with a late-onset vibrato."""
    forms = {'a': [(650, 1.0, 90), (1080, 0.55, 110), (2650, 0.15, 160)],
             'o': [(450, 1.0, 80), (800, 0.45, 100), (2830, 0.1, 160)],
             'u': [(325, 1.0, 70), (700, 0.35, 90), (2700, 0.06, 140)]}[vowel]
    raw = pad(notes, d, rng, bright=2200, rolloff=0.8, vib_cents=9, vib_hz=5.0, shimmer=0.2, **kw)
    out = 0.35 * raw
    for f, g, bwid in forms:
        out += g * bp(raw, max(f - bwid, 60), f + bwid, order=2) * 2.5
    return out + breath * bp(pink(len(raw), rng), 500, 2500) * 0.4


def organ(notes, d, rng, trem=5.4, trem_depth=0.07):
    """A church-organ chord: drawbar harmonics with a slow tremulant."""
    n = int(round(d * SR))
    per = full(n)
    m = N1 if per else n
    t = np.arange(m) / SR
    if per:
        trem = float(snap(trem))
    out = np.zeros(m)
    for nt in notes:
        f = hz(nt) if isinstance(nt, str) else nt
        for h, a in zip([1, 2, 3, 4, 6, 8], [1.0, 0.8, 0.45, 0.35, 0.18, 0.1]):
            fh = float(snap(f * h)) if per else f * h
            if fh < 3500:
                out += a * np.sin(2 * np.pi * fh * t + rng.uniform(0, 6.28))
    out *= 1 + trem_depth * np.sin(2 * np.pi * trem * t)
    out = out / np.sqrt(len(notes) * 3)
    return tile3(out) if per else out


def pluck(f, d, rng, decay=0.9965, damp=0.45):
    """A Karplus-Strong plucked string (oud / lute character), as one comb filter."""
    n = int(round(d * SR))
    N = int(round(SR / f))
    exc = np.zeros(n)
    burst = lp(rng.standard_normal(N), 2500 * damp + 900)
    exc[:N] = burst / (np.std(burst) + 1e-9)
    a = np.zeros(N + 2)
    a[0] = 1
    a[N] = -decay * (1 - damp / 2)
    a[N + 1] = -decay * (damp / 2)
    y = signal.lfilter([1.0], a, exc)
    return lp(y, 1800) * np.minimum(1, np.arange(n) / (0.004 * SR))


def bell(f, d, rng, decay=4.0, bright=0.5):
    """A bell: inharmonic partials with their own decays; a lower 'hum' tone gives it weight."""
    n = int(round(d * SR))
    t = np.arange(n) / SR
    ratios = [0.5, 1.0, 1.183, 1.506, 2.0, 2.514, 2.662, 3.011, 4.166, 5.433]
    amps = [0.55, 1.0, 0.7, 0.45, 0.55, 0.3, 0.25, 0.2 * bright, 0.12 * bright, 0.08 * bright]
    out = np.zeros(n)
    for r, a in zip(ratios, amps):
        if f * r > 4500:
            continue
        tau = decay / (1 + 0.55 * (r - 0.5))
        for beat in (0.0, 0.6 * r):               # a slightly mistuned twin makes it shimmer
            out += a * np.exp(-t / tau) * np.sin(2 * np.pi * (f * r + beat) * t + rng.uniform(0, 6.28)) * (0.5 if beat else 1)
    return out * np.minimum(1, t / 0.005) / 2


def tap(rng, f=620):
    """A hammer blow on wood and iron."""
    n = int(0.4 * SR)
    t = np.arange(n) / SR
    x = 0.8 * bp(rng.standard_normal(n), 500, 2600) * np.exp(-t / 0.012) + (0.8 * np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 1.9 * t)) * np.exp(-t / 0.045)
    return x / np.abs(x).max() * np.minimum(1, t / 0.0015)


# ── percussion and noises ──────────────────────────────────────────────────

def thud(d, rng, f0=110, f1=42, decay=0.22, click=0.25):
    """A soft low drum / heartbeat hit: a falling sine and a dull noise click."""
    n = int(round(d * SR))
    t = np.arange(n) / SR
    fr = f1 + (f0 - f1) * np.exp(-t / 0.045)
    body = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t / decay)
    knock = lp(rng.standard_normal(n), 400) * np.exp(-t / 0.02) * click
    return (body + knock) * np.minimum(1, t / 0.003)


def drum(rng, f0=95, f1=52, decay=0.3, click=0.35, muffled=None):
    x = thud(1.6, rng, f0=f0, f1=f1, decay=decay, click=click)
    return lp(x, muffled) if muffled else x


def rumble(d, rng, lo=70, decay=2.4, attack=0.12):
    """Thunder / collapse: dark brown noise with a slow swell and decay."""
    n = int(round(d * SR))
    t = np.arange(n) / SR
    x = lp(brown(n, rng), lo * 2.2) * np.exp(-t / decay) * np.minimum(1, t / attack)
    sub = np.sin(2 * np.pi * np.cumsum(lo * 0.55 + 18 * np.exp(-t / 0.8)) / SR) * np.exp(-t / (decay * 0.8)) * 0.5
    return x / (np.std(x) + 1e-9) * 0.5 + sub * 0.5


def wind(d, rng, lo=220, hi=700, rate=0.25, bw=1.6):
    """Wind: pink noise through a band whose centre drifts, with slow gusts."""
    n = int(round(d * SR))
    centre = np.exp(np.log(lo) + (np.log(hi) - np.log(lo)) * (0.5 + 0.35 * np.clip(wander(d, rate, rng), -2, 2) / 2))
    x = morph_bp(pink(n, rng), centre, bw_oct=bw)
    gust = 0.65 + 0.35 * np.tanh(wander(d, rate * 0.8, rng))
    return x / (np.std(x) + 1e-9) * gust


def _scatter(out, i, seg):
    """Add a short sound at sample i (its last 3 ms fade out, so that no tail ends in a tick); in a loop it wraps round
    the end of the period."""
    seg = np.array(seg, float)
    k = int(0.003 * SR)
    seg[-k:] *= np.linspace(1, 0, k)
    if PER is not None and len(out) == N1:
        out[(i + np.arange(len(seg))) % N1] += seg
    else:
        out[i:i + len(seg)] += seg


def rain(d, rng, top=3200):
    """Dark rain on water: noise with a restless density, plus soft drops."""
    n = int(round(d * SR))
    per = full(n)
    m = N1 if per else n
    x = bp(pink(n, rng), 350, top)
    x *= 0.75 + 0.25 * np.tanh(wander(d, 6.0, rng))
    drops = np.zeros(m)
    for i in rng.integers(0, m if per else n - 2000, int((PER if per else d) * 55)):
        tt = np.arange(700) / SR
        _scatter(drops, i, rng.uniform(0.2, 1.0) * np.sin(2 * np.pi * rng.uniform(500, 1500) * tt) * np.exp(-tt / 0.012))
    if per:
        drops = tile3(drops)
    return x / (np.std(x) + 1e-9) + 0.5 * lp(drops, top)


def water(d, rng, lo=160, hi=1100):
    """A river / surging sea: dark noise that swells and ebbs."""
    n = int(round(d * SR))
    x = bp(pink(n, rng), lo, hi)
    return x / (np.std(x) + 1e-9) * (0.7 + 0.3 * np.tanh(wander(d, 0.5, rng)))


def crackle(d, rng, rate=22, hi=3500):
    """Fire and embers: sparse short clicks of uneven size."""
    n = int(round(d * SR))
    per = full(n)
    m = N1 if per else n
    x = np.zeros(m)
    for i in rng.integers(0, m if per else n - 800, int((PER if per else d) * rate)):
        tt = np.arange(700) / SR
        _scatter(x, i, rng.pareto(3.0) * 0.4 * rng.standard_normal(700) * np.exp(-tt / rng.uniform(0.003, 0.02)))
    if per:
        x = tile3(x)
    y = lp(hp(x, 600), hi)
    return y / (np.std(y) + 1e-9)


def murmur(d, rng, voices=10):
    """A crowd of people speaking: noise through moving vowel bands, switched on and off like syllables."""
    n = int(round(d * SR))
    out = np.zeros((n, 2))
    for _ in range(voices):
        f1, f2 = rng.uniform(300, 800), rng.uniform(900, 2200)
        src = pink(n, rng)
        v = bp(src, f1 * 0.8, f1 * 1.25) + 0.6 * bp(src, f2 * 0.85, f2 * 1.2)
        syl = np.clip(0.5 + 0.9 * wander(d, rng.uniform(3, 6), rng), 0, 1) ** 1.5
        syl *= 0.5 + 0.5 * np.tanh(wander(d, 0.35, rng))
        out += pan(v * syl, rng.uniform(-0.8, 0.8))
    return out / (np.sqrt(np.mean(out ** 2)) + 1e-9)


def sparkle(d, rng, n=14, lo=900, hi=2200):
    """A few faint high pings, like light on gold (n of them in the clip, or in every period of a loop)."""
    N = int(round(d * SR))
    per = full(N)
    out = np.zeros(N1 if per else N)
    for _ in range(n):
        i = int(rng.uniform(0, PER) * SR) if per else int(rng.uniform(0.05, d - 0.8) * SR)
        t = np.arange(int(0.7 * SR)) / SR
        _scatter(out, i, rng.uniform(0.3, 1.0) * np.sin(2 * np.pi * rng.uniform(lo, hi) * t) * np.exp(-t / 0.22) * np.minimum(1, t / 0.01))
    return tile3(out) if per else out


def haze(d, rng, top=4500):
    """A faint grain of dark noise around the tones (the reference has it; pure synthesis does not)."""
    n = int(round(d * SR))
    return lp(pink(n, rng), top) * 0.5


# ── mixing ─────────────────────────────────────────────────────────────────

def pan(x, p):
    """Constant-power pan, p in [-1, 1]."""
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], -1)


def reverb(x, rt60=3.2, damp=2200, pre=0.015, seed=7):
    """A dark synthetic hall: decaying noise impulse responses, a different one for each ear."""
    n = int(rt60 * SR * 1.25)
    t = np.arange(n) / SR
    out = np.zeros_like(x)
    for ch in range(2):
        r = np.random.default_rng(seed + ch)
        ir = r.standard_normal(n) * np.exp(-6.91 * t / rt60)
        ir = lp(ir, damp)
        ir[:int(pre * SR)] = 0
        ir /= np.sqrt(np.sum(ir ** 2))
        out[:, ch] = signal.fftconvolve(x[:, ch], ir)[:len(x)]
    return out


class Mix:
    """Layers placed in time, each with its own level, pan and reverb send.
    Building a loop: a layer of full length runs through all of it; anything shorter is an event that is placed at
    time 'at' (inside the period) and comes round again in every period."""

    def __init__(self, d=None):
        self.n = NFULL if PER is not None else int(round(d * SR))
        self.d = self.n / SR
        self.dry = np.zeros((self.n, 2))
        self.wet = np.zeros((self.n, 2))
        self.layers = []

    def add(self, x, gain_db=0.0, pan_pos=0.0, wet=0.4, at=0.0, env=None, name=''):
        x = np.asarray(x, float)
        if x.ndim == 1:
            x = pan(x, pan_pos)
        if env is not None:
            x = x * env[:len(x), None]
        g = db(gain_db)
        starts = [at]
        if PER is not None and len(x) < self.n:
            assert 0 <= at < PER, 'an event in a loop is placed inside the first period'
            starts = [at + k * PER for k in range(3)]
            k = min(int(0.25 * SR), len(x) // 4)       # an event never ends abruptly: its last quarter second fades out
            x = x.copy()
            x[-k:] *= (0.5 * (1 + np.cos(np.pi * np.arange(k) / k)))[:, None]
        for s in starts:
            i = int(round(s * SR))
            m = min(len(x), self.n - i)
            if m <= 0:
                continue
            self.dry[i:i + m] += g * x[:m]
            self.wet[i:i + m] += g * wet * x[:m]
        self.layers.append((name or f'layer{len(self.layers)}', at, g * x[:min(len(x), self.n - int(round(at * SR)))]))

    def report(self):
        """Each layer's level (RMS while it sounds) and its loudest moment, relative to the whole mix, in dB."""
        tot = np.sqrt(np.mean(self.dry ** 2))
        w = int(0.25 * SR)
        rows = []
        for name, at, y in self.layers:
            peak = max(np.sqrt(np.mean(y[i:i + w] ** 2)) for i in range(0, max(1, len(y) - w), w // 2))
            rows.append(f'{name:>16s} @{at:4.1f}s  loudest {20 * np.log10(peak / tot + 1e-9):+5.1f} dB')
        return '\n'.join(rows)

    def render(self, rt60=3.2, damp=2200):
        return self.dry + reverb(self.wet, rt60, damp)


# ── matching the colour of the reference soundtrack ────────────────────────

def load_audio(path, sr=SR):
    """Decode any audio file to a float stereo array at SR (through ffmpeg)."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(sr), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(float)


def _mono(x):
    return x if x.ndim == 1 else x.mean(axis=1)


def third_octave(x, sr=SR):
    """Average power spectrum in 1/3-octave bands (dB), from 30 Hz to 8 kHz."""
    f, P = signal.welch(_mono(x), sr, nperseg=16384)
    centres = 30 * 2 ** (np.arange(0, 25) / 3)
    centres = centres[centres < 8000]
    out = []
    for c in centres:
        sel = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        out.append(10 * np.log10(P[sel].mean() + 1e-20))
    return centres, np.array(out)


def match_eq(x, target, strength=0.85, limit=12.0, sr=SR, window=None):
    """Move the average colour of x towards a target (strength 0..1, at most +-limit dB per band).
    target is an audio array or a (centres, dB) pair; the overall level difference is left alone (that is not colour).
    'window' picks the part of x to measure (e.g. the middle period of a loop)."""
    c, a = third_octave(x if window is None else x[window], sr)
    b = target[1] if isinstance(target, tuple) else third_octave(target, sr)[1]
    d = b - a
    off = np.average(d, weights=10 ** (b / 10))
    corr = np.clip(strength * (d - off), -limit, limit)
    n = 16384
    fr = np.fft.rfftfreq(n, 1 / sr)
    gain = 10 ** (np.interp(np.log(np.maximum(fr, 1)), np.log(c), corr) / 20)
    gain[fr < 25] = 0.0
    ir = np.fft.fftshift(np.fft.irfft(gain, n)) * np.hanning(n)
    if x.ndim == 1:
        return signal.fftconvolve(x, ir, mode='same')
    return np.stack([signal.fftconvolve(x[:, k], ir, mode='same') for k in range(x.shape[1])], -1)


def level(y, win_s=2.0, strength=0.5, limit_db=6.0):
    """Gentle gain riding that wraps round the loop: it pulls the loudest and the quietest stretches (judged over
    win_s seconds) towards the average, by 'strength' of their distance, so that the loop never swells or sinks much."""
    n = len(y)
    w = int(win_s * SR) | 1
    ker = np.zeros(n)
    ker[:w] = np.hanning(w) / np.hanning(w).sum()
    F = np.fft.rfft(np.roll(ker, -(w // 2)))
    loc = np.sqrt(np.maximum(np.fft.irfft(np.fft.rfft(y ** 2) * F, n), 1e-14))
    g = np.clip((np.sqrt(np.mean(y ** 2)) / loc) ** strength, db(-limit_db), db(limit_db))
    return y * np.fft.irfft(np.fft.rfft(g) * F, n)       # the gain is smoothed as well, so it never flutters


def loop_master(x, target_rms_db, eq_target=None, strength=0.85, lp_hz=4200, ceiling_db=-11, passes=2, ride=0.5):
    """The same finish for every layer: a dark top, the colour of the reference, one loudness; returns the middle
    period (mono) of a three-period render."""
    x = hp(x, 28)
    x = lp(x, lp_hz, 2)
    if eq_target is not None:
        for _ in range(passes):
            x = match_eq(x, eq_target, strength, 12.0, window=slice(N1, 2 * N1))
    y = middle(x).mean(axis=1) if x.ndim == 2 else middle(x)
    if ride:
        y = level(y, strength=ride)
    y = y / np.sqrt(np.mean(y ** 2)) * db(target_rms_db)
    ceil = db(ceiling_db)
    if np.abs(y).max() > ceil:                      # a gentle soft clip only on the few loudest peaks
        y = np.where(np.abs(y) > ceil * 0.7, np.sign(y) * (ceil * 0.7 + (ceil * 0.3) * np.tanh((np.abs(y) - ceil * 0.7) / (ceil * 0.3))), y)
        y = y / np.sqrt(np.mean(y ** 2)) * db(target_rms_db)
    return y


def periodicity(x):
    """How far a three-period array is from repeating: the largest difference between its 2nd and 3rd period
    (leaving out the ends, where long filters see the edge), relative to its RMS."""
    a, b = x[N1:2 * N1 - 20000], x[2 * N1:3 * N1 - 20000]
    return float(np.abs(a - b).max() / (np.sqrt(np.mean(a ** 2)) + 1e-12))


# ── measuring and writing ──────────────────────────────────────────────────

def measure(x, sr=SR):
    """Numbers to compare a piece with the reference soundtrack."""
    m = _mono(x)
    f, P = signal.welch(m, sr, nperseg=8192)
    tot = P.sum()
    cum = np.cumsum(P) / tot
    edges = [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 16000)]
    d = lambda v: 20 * np.log10(max(v, 1e-9))
    sel = (f > 100) & (f < 8000)
    out = {
        'rms': d(np.sqrt(np.mean(x ** 2))), 'peak': d(np.abs(x).max()),
        'centroid': float((f * P).sum() / tot), 'roll85': float(f[np.searchsorted(cum, 0.85)]), 'roll95': float(f[np.searchsorted(cum, 0.95)]),
        'bands': [round(100 * P[(f >= a) & (f < b)].sum() / tot, 1) for a, b in edges],
        'flat': float(np.exp(np.mean(np.log(P[sel] + 1e-20))) / np.mean(P[sel])),
    }
    if x.ndim == 2:
        out['side_mid'] = d(np.sqrt(np.mean(((x[:, 0] - x[:, 1]) / 2) ** 2))) - d(np.sqrt(np.mean(m ** 2)))
    return out


def write_mp3(x, path, bitrate='96k', sr=SR):
    """Mono (or stereo) float array to an MP3 file."""
    import soundfile as sf
    wav = path + '.wav'
    sf.write(wav, x.astype(np.float32), sr, subtype='FLOAT')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-c:a', 'libmp3lame', '-b:a', bitrate, '-ar', str(sr), path], check=True)
    os.remove(wav)
