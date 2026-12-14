"""A small synthesis toolkit for the event soundscapes (numpy + scipy only).

Everything renders float arrays at SR; a stereo signal has shape (n, 2). The sounds are tuned to sit with the
soundtrack of the "Stworzenie świata" film: dark (almost all energy below 1 kHz), tonal, built from stacked
partials, a G (Lydian / modal) centre, a nearly mono image, a quick fade-in, a plateau and a long fade-out.
"""
import subprocess

import numpy as np
from scipy import signal

SR = 44100
_NAMES = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8,
          'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}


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
    """A value that moves through (time, value) points; smoothstep between them, clamped outside."""
    t = T(d)
    xs = np.array([p[0] for p in pts], float)
    ys = np.array([p[1] for p in pts], float)
    idx = np.clip(np.searchsorted(xs, t, side='right') - 1, 0, len(xs) - 2)
    u = np.clip((t - xs[idx]) / np.maximum(xs[idx + 1] - xs[idx], 1e-9), 0, 1)
    if ease:
        u = u * u * (3 - 2 * u)
    return ys[idx] + (ys[idx + 1] - ys[idx]) * u


def wander(d, rate, rng):
    """Slow random movement, zero mean and unit spread; 'rate' is roughly how many wiggles per second."""
    n = int(round(d * SR))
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
    return rng.standard_normal(n)


def pink(n, rng):
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n)
    f[0] = f[1]
    y = np.fft.irfft(spec / np.sqrt(f), n)
    return y / np.std(y)


def brown(n, rng):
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
    f0 is a frequency in Hz or an array of them (a glide); 'bright' is where the spectrum rolls off."""
    n = int(round(d * SR))
    t = np.arange(n) / SR
    f0a = np.full(n, float(f0)) if np.isscalar(f0) else np.asarray(f0, float)
    vib = 2 ** ((vib_cents / 1200) * np.sin(2 * np.pi * vib_hz * t + rng.uniform(0, 2 * np.pi)))
    ph = 2 * np.pi * np.cumsum(f0a * vib) / SR
    br = np.full(n, float(bright)) if np.isscalar(bright) else np.asarray(bright, float)
    out = np.zeros(n)
    h = 1
    while h * f0a.min() < max_hz:
        fh = h * f0a * vib
        a = h ** (-rolloff) / (1 + (fh / br) ** 4) * (fh < max_hz)
        if a.max() > 2e-3:
            lfo = 1 + shimmer * np.sin(2 * np.pi * rng.uniform(0.04, 0.4) * t + rng.uniform(0, 2 * np.pi))
            out += a * lfo * np.sin(h * ph + rng.uniform(0, 2 * np.pi))
        h += 1
    return out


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
    t = np.arange(n) / SR
    out = np.zeros(n)
    for nt in notes:
        f = hz(nt) if isinstance(nt, str) else nt
        for h, a in zip([1, 2, 3, 4, 6, 8], [1.0, 0.8, 0.45, 0.35, 0.18, 0.1]):
            if f * h < 3500:
                out += a * np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28))
    out *= 1 + trem_depth * np.sin(2 * np.pi * trem * t)
    return out / np.sqrt(len(notes) * 3)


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


# ── percussion and noises ──────────────────────────────────────────────────

def thud(d, rng, f0=110, f1=42, decay=0.22, click=0.25):
    """A soft low drum / heartbeat hit: a falling sine and a dull noise click."""
    n = int(round(d * SR))
    t = np.arange(n) / SR
    fr = f1 + (f0 - f1) * np.exp(-t / 0.045)
    body = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t / decay)
    knock = lp(rng.standard_normal(n), 400) * np.exp(-t / 0.02) * click
    return (body + knock) * np.minimum(1, t / 0.003)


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


def rain(d, rng, top=3200):
    """Dark rain on water: noise with a restless density, plus soft drops."""
    n = int(round(d * SR))
    x = bp(pink(n, rng), 350, top)
    x *= 0.75 + 0.25 * np.tanh(wander(d, 6.0, rng))
    drops = np.zeros(n)
    idx = rng.integers(0, n - 2000, int(d * 55))
    for i in idx:
        L = 700
        tt = np.arange(L) / SR
        drops[i:i + L] += rng.uniform(0.2, 1.0) * np.sin(2 * np.pi * rng.uniform(500, 1500) * tt) * np.exp(-tt / 0.012)
    return x / (np.std(x) + 1e-9) + 0.5 * lp(drops, top)


def water(d, rng, lo=160, hi=1100):
    """A river / surging sea: dark noise that swells and ebbs."""
    n = int(round(d * SR))
    x = bp(pink(n, rng), lo, hi)
    return x / (np.std(x) + 1e-9) * (0.7 + 0.3 * np.tanh(wander(d, 0.5, rng)))


def crackle(d, rng, rate=22, hi=3500):
    """Fire and embers: sparse short clicks of uneven size."""
    n = int(round(d * SR))
    x = np.zeros(n)
    for i in rng.integers(0, n - 800, int(d * rate)):
        L = 700
        tt = np.arange(L) / SR
        x[i:i + L] += rng.pareto(3.0) * 0.4 * rng.standard_normal(L) * np.exp(-tt / rng.uniform(0.003, 0.02))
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
    """Layers placed in time, each with its own level, pan and reverb send."""

    def __init__(self, d):
        self.d = d
        self.n = int(round(d * SR))
        self.dry = np.zeros((self.n, 2))
        self.wet = np.zeros((self.n, 2))
        self.layers = []

    def add(self, x, gain_db=0.0, pan_pos=0.0, wet=0.4, at=0.0, env=None, name=''):
        x = np.asarray(x, float)
        if x.ndim == 1:
            x = pan(x, pan_pos)
        if env is not None:
            x = x * env[:len(x), None]
        i = int(round(at * SR))
        m = min(len(x), self.n - i)
        if m <= 0:
            return
        g = db(gain_db)
        self.dry[i:i + m] += g * x[:m]
        self.wet[i:i + m] += g * wet * x[:m]
        self.layers.append((name or f'layer{len(self.layers)}', at, g * x[:m]))

    def report(self):
        """Each layer's level (RMS while it sounds) and its loudest moment, relative to the whole mix, in dB."""
        tot = np.sqrt(np.mean(self.dry ** 2))
        w = int(0.25 * SR)
        rows = []
        for name, at, y in self.layers:
            peak = max(np.sqrt(np.mean(y[i:i + w] ** 2)) for i in range(0, max(1, len(y) - w), w // 2))
            rows.append(f'{name:>14s} @{at:4.1f}s  loudest {20 * np.log10(peak / tot + 1e-9):+5.1f} dB')
        return '\n'.join(rows)

    def render(self, rt60=3.2, damp=2200):
        return self.dry + reverb(self.wet, rt60, damp)


def master(x, d, narrow=0.11, lp_hz=4200, fade_in=0.45, fade_out=4.0, end_db=-14, target_rms_db=-29.3, ceiling_db=-11):
    """The same finish for every piece: dark top, narrow stereo, a quick fade-in, a long fade-out and one loudness."""
    x = hp(x, 28)
    x = lp(x, lp_hz, 2)
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2 * narrow
    x = np.stack([mid + side, mid - side], -1)
    g = curve(d, [(0, 0), (fade_in, 1), (d - fade_out, 1), (d - 0.06, db(end_db)), (d, 0)], ease=True)
    x = x * g[:, None]
    rms = np.sqrt(np.mean(x ** 2))
    x = x / rms * db(target_rms_db)
    ceil = db(ceiling_db)
    peak = np.abs(x).max()
    if peak > ceil:                      # a gentle soft clip only on the few loudest peaks
        x = np.where(np.abs(x) > ceil * 0.7, np.sign(x) * (ceil * 0.7 + (ceil * 0.3) * np.tanh((np.abs(x) - ceil * 0.7) / (ceil * 0.3))), x)
        x = x / np.sqrt(np.mean(x ** 2)) * db(target_rms_db)
    return x



# ── matching the colour of the reference soundtrack ────────────────────────

def load_audio(path, sr=SR):
    """Decode any audio file to a float stereo array at SR (through ffmpeg)."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(sr), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(float)


def _third_octave(x, sr=SR):
    """Average spectrum in 1/3-octave bands (dB), from 30 Hz to 8 kHz."""
    m = (x[:, 0] + x[:, 1]) / 2
    f, P = signal.welch(m, sr, nperseg=16384)
    centres = 30 * 2 ** (np.arange(0, 25) / 3)
    centres = centres[centres < 8000]
    out = []
    for c in centres:
        sel = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        out.append(10 * np.log10(P[sel].mean() + 1e-20))
    return centres, np.array(out)


def match_eq(x, ref, strength=0.7, limit=12.0, sr=SR):
    """Move the average colour of x towards the reference (strength 0..1, at most +-limit dB per band)."""
    c, a = _third_octave(x, sr)
    _, b = _third_octave(ref, sr)
    corr = np.clip(strength * (b - a), -limit, limit)
    n = 16384
    fr = np.fft.rfftfreq(n, 1 / sr)
    gain = 10 ** (np.interp(np.log(np.maximum(fr, 1)), np.log(c), corr) / 20)
    gain[fr < 25] = 0.0
    ir = np.fft.fftshift(np.fft.irfft(gain, n)) * np.hanning(n)
    return np.stack([signal.fftconvolve(x[:, k], ir, mode='same') for k in (0, 1)], -1)


def haze(d, rng, top=4500):
    """A faint grain of dark noise around the tones (the reference has it; pure synthesis does not)."""
    n = int(round(d * SR))
    return lp(pink(n, rng), top) * 0.5


# ── measuring and writing ──────────────────────────────────────────────────

def measure(x, sr=SR):
    """Numbers to compare a piece with the reference soundtrack."""
    m, s = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    f, P = signal.welch(m, sr, nperseg=8192)
    tot = P.sum()
    cum = np.cumsum(P) / tot
    edges = [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 16000)]
    d = lambda v: 20 * np.log10(max(v, 1e-9))
    sel = (f > 100) & (f < 8000)
    return {
        'rms': d(np.sqrt(np.mean(x ** 2))), 'peak': d(np.abs(x).max()),
        'centroid': float((f * P).sum() / tot), 'roll85': float(f[np.searchsorted(cum, 0.85)]), 'roll95': float(f[np.searchsorted(cum, 0.95)]),
        'bands': [round(100 * P[(f >= a) & (f < b)].sum() / tot, 1) for a, b in edges],
        'flat': float(np.exp(np.mean(np.log(P[sel] + 1e-20))) / np.mean(P[sel])),
        'side_mid': d(np.sqrt(np.mean(s ** 2))) - d(np.sqrt(np.mean(m ** 2))),
    }


def write_mp3(x, path, bitrate='160k'):
    import soundfile as sf
    wav = path + '.wav'
    sf.write(wav, x.astype(np.float32), SR, subtype='FLOAT')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-c:a', 'libmp3lame', '-b:a', bitrate, '-ar', str(SR), path], check=True)
    import os
    os.remove(wav)
