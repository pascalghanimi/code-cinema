"""Ready particle swarms. Each returns (positions, radii) for f.particles(name, *snowfall(f.t), "flake")."""
import numpy as np
from .m import *
_R = {}
def _r(n, k, seed=0):
    if (n, k, seed) not in _R: _R[n, k, seed] = np.random.default_rng(seed * 100 + k).random(n)
    return _R[n, k, seed]
def drift(t, n=3000, lo=(-3, 0, -3), hi=(3, 3, 3), speed=(.2, -.5, 0), swirl=.08, size=.0015, seed=0):
    """Endless swarm in a box: snow (speed down), dust in light (speed ~0, size .0003), ash, bubbles (speed up)."""
    lo, hi = V(lo), V(hi); d = hi - lo; k = np.stack([_r(n, i, seed) for i in range(3)], 1); v = V(speed) * (.6 + .8 * _r(n, 3, seed))[:, None]; p = k * d + v * (t + 50); a = _r(n, 4, seed) * 6.3
    p = p + swirl * np.stack([np.sin(t * (.7 + a * .15) + a * 3), .5 * np.sin(t * (.5 + a * .1) + a * 5), np.cos(t * (.6 + a * .12) + a * 2)], 1); return lo + np.mod(p, d), size * (.5 + 1.3 * _r(n, 5, seed) ** 3)
def snowfall(t, n=6000, lo=(-6, -.2, -6), hi=(6, 6, 6), wind=.25, size=.002, seed=0): return drift(t, n, lo, hi, (wind, -.75, .1), .07, size, seed)
def burst(t, start, pos, n=60, speed=1.5, aim=(0, 1, 0), spread=.6, size=.002, gravity=9.8, floor=None, life=9., seed=0):
    """Things thrown out at the moment start: sparks, splinters, clumps of snow. aim: main direction, spread 0..2."""
    u = t - start - .06 * _r(n, 6, seed)
    if t < start or t > start + life: return np.zeros((0, 3)), np.zeros(0)
    d = unit(unit(V(aim)) + spread * (np.stack([_r(n, i, seed) for i in range(3)], 1) * 2 - 1)); v = d * (speed * (.3 + .9 * _r(n, 3, seed)))[:, None]; u = np.maximum(u, 0)[:, None]; p = V(pos) + v * u - V(0, gravity / 2, 0) * u * u
    r = size * (.4 + 1.2 * _r(n, 5, seed) ** 3) * (u[:, 0] > 0) * np.clip((life - u[:, 0]) * 4, 0, 1)
    if floor is not None: r = np.where(p[:, 1] < floor, 0, r)
    return p, r
