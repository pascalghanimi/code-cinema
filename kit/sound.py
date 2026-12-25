"""Sound from formulas. In scene.py:  def sound(m): m.add(wind(m.dur), 0, .3)
Every maker returns a mono array; m.add(sound, time, loudness, pan -1..1, room 0..1). m.at("shot name", 1.2) = 1.2 s after that shot starts."""
import numpy as np
from math import pi
R = 48000; _g = np.random.default_rng(7)
def ts(d): return np.arange(int(R * d)) / R
def env(d, a, r):
    """Fade in over a seconds, fade out over r."""
    t = ts(d); return np.clip(t / max(a, 1e-4), 0, 1) * np.clip((d - t) / max(r, 1e-4), 0, 1)
def norm(x): return x / (np.abs(x).max() + 1e-9)
def noise(d): return _g.standard_normal(int(R * d))
def band(x, lo, hi, s=.35):
    """Only the part between lo and hi hertz."""
    F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / R) + 1e-9; return np.fft.irfft(F / (1 + (lo / f) ** (2 / s)) / (1 + (f / hi) ** (2 / s)), len(x))
def slow(d, f, seed=0):
    """Slow random curve 0..1, f changes per second."""
    t = ts(d); p = np.random.default_rng(seed).random(int(d * f) + 4); x = t * f; i = x.astype(int); u = x - i; u = u * u * (3 - 2 * u); return p[i] * (1 - u) + p[i + 1] * u
def swept(f):
    """Phase of a tone whose pitch f (array in hertz) changes."""
    return 2 * pi * np.cumsum(f) / R
def note(m): return 440 * 2 ** ((m - 69) / 12)   # 60 = middle C
# ---- places
def wind(d, howl=.5, seed=3): n = noise(d); a = .35 + .65 * slow(d, .45, seed); b = slow(d, .7, seed + 1) ** 2; return norm(norm(band(n, 105, 420)) * a + norm(band(np.roll(n, 9999), 350, 1100)) * b * (.4 + howl) + norm(band(np.roll(n, 33333), 1400, 4200)) * a * b * .3)
def room(d, seed=1): return norm(band(noise(d), 40, 260) * (.7 + .3 * slow(d, .3, seed)) + .12 * band(noise(d), 1500, 6000))
def hum(d, f=50, seed=2): t = ts(d); return sum(np.sin(2 * pi * f * k * t + k) / k for k in (1, 2, 3, 5)) * (.8 + .2 * slow(d, 8, seed)) * .4
def rain(d, seed=5): return norm(band(noise(d), 900, 9000) * (.7 + .3 * slow(d, .6, seed)) + .5 * band(noise(d) * (_g.random(int(R * d)) > .9993) * 40, 1200, 7000))
def underwater(d, seed=6): return norm(band(noise(d), 30, 240) * (.4 + .6 * slow(d, .5, seed)))
def fire(d, seed=8): x = band(noise(d), 80, 500) * (.5 + .5 * slow(d, 5, seed)); c = np.zeros(int(R * d)); [put(c, click(1500 + 2500 * _g.random(), .02), _g.random() * d, _g.random() ** 3) for _ in range(int(d * 14))]; return norm(x) * .5 + c * .5
def clock(d, bpm=120): x = np.zeros(int(R * d)); [put(x, click(2600 if k % 2 else 2100, .05), k * 60 / bpm, 1.) for k in range(int(d * bpm / 60) + 1)]; return x
# ---- hits
def ring_out(parts, d, dirt=.4, dirt_decay=60, lo=200):
    """Struck metal: parts = [(hertz, loudness, how fast it fades), ...]"""
    t = ts(d); return sum(a * np.sin(2 * pi * f * t + _g.random() * 6) * np.exp(-t * q) for f, a, q in parts) + band(noise(d), lo, 8000) * np.exp(-t * dirt_decay) * dirt
def click(f=2600, d=.09): return ring_out([(f, 1, 70), (f * 1.71, .6, 90), (f * 2.63, .4, 130)], d, .7, 180, 900)
def clank(f=340, d=.9): return norm(ring_out([(f, 1, 10), (f * 2.66, .7, 15), (f * 4.88, .45, 22), (f * 9.1, .2, 40)], d, .7, 105))
def thunk(f=80, d=.5): t = ts(d); return np.sin(swept(f * (1 + 1.2 * np.exp(-t * 45)))) * np.exp(-t * 11)
def huge(d=2.6, f=31): return norm(ring_out([(f * k, a, q) for k, a, q in ((1, 1, 1.3), (1.52, .8, 1.6), (2.37, .6, 2.2), (3.8, .42, 3.2), (6.03, .3, 4.5), (8.5, .22, 6), (13.3, .12, 9), (21.1, .07, 14))], d, .35, 42, 60))
def glass_tap(f=2400, d=.8): return norm(ring_out([(f, 1, 9), (f * 2.3, .5, 14), (f * 4.1, .3, 22)], d, .15, 300, 3000))
def crunch(d=.3, big=1.):
    """One step in snow or gravel."""
    x = np.zeros(int(R * d))
    for _ in range(int(70 * big)): i = int(_g.beta(1.5, 3) * R * d * .7); m = int(R * _g.uniform(.002, .009)); b = noise(m / R + 1e-4)[:m] * np.exp(-np.linspace(0, 6, m)); x[i:i + m] += b[:max(0, len(x) - i)] * _g.uniform(.2, 1)
    return norm(band(x, 500, 5200)) * .6 + thunk(50, d) * .5
def splash(d=1.2): t = ts(d); return norm(band(noise(d), 500, 6000) * np.exp(-t * 5) + .7 * bubbles(d))
def boom(d=3.): t = ts(d); return norm(np.sin(swept(30 + 60 * np.exp(-t * 7))) * np.exp(-t * 1.6) + .5 * band(noise(d), 40, 900) * np.exp(-t * 3.5))
# ---- movement
def servo(d, f0=180, f1=260): t = ts(d); s = np.sin(pi * np.clip(t / d, 0, 1)) ** .6; f = (f0 + (f1 - f0) * t / d) * (1 + .02 * slow(d, 9, int(f0))); p = swept(f * (.35 + .65 * s)); return norm((.5 * np.sin(p) + .28 * np.sin(2.01 * p) + .16 * np.sin(5.03 * p) + .1 * np.sin(9.1 * p)) * .55 + norm(band(noise(d), 1800, 6500)) * .3 * (.6 + .4 * np.sin(p * .25))) * s
def scrape(d, lo=300, hi=3000, rate=18, seed=1): return norm(band(noise(d), lo, hi)) * (.35 + .65 * np.abs(np.sin(pi * np.cumsum(rate * (.7 + .6 * slow(d, 5, seed))) / R)) ** 3) * env(d, .05, .1)
def ratchet(d, rate=12, f=1900): x = np.zeros(int(R * d)); [put(x, click(f * (1 + .1 * _g.random()), .05), k / rate, .7 + .3 * _g.random()) for k in range(int(d * rate))]; return x
def whoosh(d=.8, lo=200, hi=2500): t = ts(d) / d; return norm(band(noise(d), lo, hi)) * np.sin(pi * t) ** 2
def bubbles(d, rate=14):
    x = np.zeros(int(R * d))
    for _ in range(int(d * rate)): l = _g.uniform(.03, .12); t = ts(l); f = _g.uniform(300, 1300); put(x, np.sin(swept(f * (1 + 1.5 * t / l))) * np.sin(pi * t / l) ** 2, _g.random() * d, _g.random())
    return x
def flutter(d, rate=28): t = ts(d); return norm(band(noise(d), 200, 2600)) * np.maximum(0, np.sin(2 * pi * rate * t)) ** 2 * env(d, .03, .08)
def power_up(d=1., f0=90, f1=510): t = ts(d) / d; p = swept(f0 + (f1 - f0) * t ** 1.6); return (np.sin(p) + .4 * np.sin(2 * p)) * env(d, .25 * d, .25 * d) * .7
def power_down(d=1.25, f0=520, f1=45): t = ts(d); p = swept(f1 + (f0 - f1) * np.exp(-t * 1.9)); return (np.sin(p) + .5 * np.sin(2 * p)) * np.clip((d - t) / d * 1.1, 0, 1) * (.55 + .45 * slow(d, 11, 5)) * .6
# ---- music
def bell(m, d=2.6): t = ts(d); f = note(m); return (np.sin(2 * pi * f * t + np.sin(2 * pi * f * 3.5 * t) * np.exp(-t * 7) * 1.1) * np.exp(-t * 1.9) + .35 * np.sin(2 * pi * f * 2.005 * t) * np.exp(-t * 3.2)) * np.clip(t / .004, 0, 1)
def pad(ms, d, a=1., r=1.2, bright=6): t = ts(d); return sum(np.sin(h * 2 * pi * note(m) * (1 + q) * t + _g.random() * 6) / h ** 1.45 for m in np.atleast_1d(ms) for q in (-.0035, -.0012, .0015, .0038) for h in range(1, bright + 1)) * env(d, a, r) * .08
def horn(m, d, a=.18, r=.6): t = ts(d); e = env(d, a, r); p = swept(note(m) * (1 + .0025 * np.sin(2 * pi * 4.6 * t) * np.clip(t - .4, 0, 1))); return sum(np.sin(h * p) * np.exp(-h * .42 / (.35 + .65 * e)) * 1.3 for h in range(1, 11)) * e * .25
def strings(ms, d, a=.6, r=.9): t = ts(d); return sum(((note(m) * (1 + q) * t + _g.random()) % 1 - .5) for m in np.atleast_1d(ms) for q in (-.004, 0, .0043)) * env(d, a, r) * .12
def music_box(m, d=1.6): t = ts(d); f = note(m); return (np.sin(2 * pi * f * t) * np.exp(-t * 3.5) + .4 * np.sin(2 * pi * f * 3.01 * t) * np.exp(-t * 7) + .2 * np.sin(2 * pi * f * 6.2 * t) * np.exp(-t * 14)) * np.clip(t / .002, 0, 1)
def put(x, y, t, g=1.):
    i = max(0, int(t * R)); y = y[:max(0, len(x) - i)]; x[i:i + len(y)] += y * g

class Mix:
    def __init__(s, shots, dur): s.dur = dur; s.shots = shots; n = int(R * dur); s.dry = np.zeros((n + R * 5, 2)); s.wet = np.zeros_like(s.dry); s.hall = 3.
    def at(s, shot, u=0.):
        """Time of a moment in a shot."""
        return next(a for n, a, b in s.shots if n == shot) + u
    def add(s, x, t, gain=.5, pan=0., room=.25):
        i = int(t * R)
        if i < 0: x = x[-i:]; i = 0
        x = np.asarray(x)[:max(0, len(s.dry) - i)]; a = (pan + 1) * pi / 4
        for c, g in enumerate((np.cos(a), np.sin(a))): s.dry[i:i + len(x), c] += x * gain * g * 1.414
        s.wet[i:i + len(x)] += (x * gain * room)[:, None]
    def finish(s):
        n = int(R * s.dur); I = int(R * s.hall); u = np.arange(I) / R; ir = _g.standard_normal((I, 2)) * np.exp(-u * 6.9 / s.hall)[:, None] * np.clip(u / .012, 0, 1)[:, None]; o = s.dry[:n].copy(); M = n + I
        for c in (0, 1): o[:, c] += np.fft.irfft(np.fft.rfft(band(s.wet[:n, c], 120, 5200), M) * np.fft.rfft(ir[:, c], M), M)[:n] * .018
        f = np.interp(np.arange(n) / R, [0, .08, s.dur - .4, s.dur], [0, 1, 1, 0]); o *= f[:, None]; F = np.fft.rfft(o, axis=0); q = np.fft.rfftfreq(n, 1 / R); o = np.fft.irfft(F / (1 + (28 / (q + 1e-9)) ** 4)[:, None], n, axis=0); return np.tanh(o / (np.abs(o).max() + 1e-9) * 1.25) / np.tanh(1.25) * .9
