"""Math for scenes. Metres, seconds, DEGREES. Y is up, a camera at +Z looks towards -Z.
Matrices are 4x4 numpy arrays; combine them with @, the right-most one acts first:
    T(0, 1, 0) @ RY(30) @ S(2)   ->  scale, then turn, then move up."""
import zlib
import numpy as np
from math import pi, sin, cos, tan, asin, acos, atan, sqrt, atan2, exp, floor, radians, degrees, hypot

def V(*a):
    """Vector: V(1, 2, 3) or V([1, 2, 3])."""
    return np.array(a[0] if len(a) == 1 else a, dtype=np.float64)

# ---------------------------------------------------------------- matrices
def T(x, y=None, z=None):
    """Move."""
    m = np.eye(4); m[:3, 3] = V(x) if y is None else (x, y, z); return m
def S(x, y=None, z=None):
    """Scale: S(2) or S(1, 2, 1)."""
    return np.diag([x, x if y is None else y, x if z is None else z, 1.0]).astype(np.float64)
def _rot(i, j, deg):
    a = radians(deg); m = np.eye(4); m[i, i] = m[j, j] = cos(a); m[i, j] = -sin(a); m[j, i] = sin(a); return m
def RX(deg):
    """Turn around X (nod): +Y goes towards +Z."""
    return _rot(1, 2, deg)
def RY(deg):
    """Turn around Y (shake the head): +Z goes towards +X."""
    return _rot(2, 0, deg)
def RZ(deg):
    """Turn around Z (tilt sideways): +X goes towards +Y."""
    return _rot(0, 1, deg)
def aim(pos, target, up=(0, 1, 0)):
    """Place something at pos so that its own +Z points at target."""
    return frame(pos, V(target) - V(pos), up)
def frame(pos, z, up=(0, 1, 0)):
    """Place something at pos with its own +Z along z and its +Y as close to up as possible."""
    z = unit(z); x = np.cross(V(up), z)
    if np.linalg.norm(x) < 1e-6: x = np.cross(V(1, 0, 0) if abs(z[0]) < .9 else V(0, 0, 1), z)
    x = unit(x); m = np.eye(4); m[:3, 0] = x; m[:3, 1] = np.cross(z, x); m[:3, 2] = z; m[:3, 3] = V(pos); return m
def between(a, b, up=(0, 0, 1)):
    """Limb: origin at a, own -Y pointing at b. Model limbs hanging down from the origin."""
    y = unit(V(a) - V(b)); z = V(up) - y * np.dot(V(up), y)
    if np.linalg.norm(z) < 1e-6: z = np.cross(V(1, 0, 0), y)
    z = unit(z); m = np.eye(4); m[:3, 0] = np.cross(y, z); m[:3, 1] = y; m[:3, 2] = z; m[:3, 3] = V(a); return m
def point(m, x=0, y=0, z=0):
    """Where a point of a part ends up in the world."""
    return (m @ np.array([x, y, z, 1.0]))[:3]
def direction(m, x=0, y=0, z=1):
    return m[:3, :3] @ np.array([x, y, z], float)
def blend(a, b, w):
    """Go from pose a (w=0) to pose b (w=1). Works for poses made of move, turn and scale."""
    if w <= 0: return a
    if w >= 1: return b
    sa = np.linalg.norm(a[:3, :3], axis=0); sb = np.linalg.norm(b[:3, :3], axis=0)
    ra, rb = a[:3, :3] / sa, b[:3, :3] / sb; d = ra.T @ rb
    ang = np.arccos(np.clip((np.trace(d) - 1) / 2, -1, 1)); m = np.eye(4)
    if ang < 1e-5: r = ra
    elif ang > pi - 1e-3:
        r = ra * (1 - w) + rb * w + 1e-6; q, u = np.linalg.qr(r); r = q * np.sign(np.diag(u))
    else:
        k = (d - d.T) / (2 * sin(ang)); r = ra @ (np.eye(3) + sin(w * ang) * k + (1 - cos(w * ang)) * k @ k)
    m[:3, :3] = r * (sa * (1 - w) + sb * w); m[:3, 3] = a[:3, 3] * (1 - w) + b[:3, 3] * w; return m
def ik(a, c, l1, l2, pole):
    """Two-bone limb from a to c with lengths l1, l2. Returns the joint (elbow, knee), bent towards the direction pole."""
    a, c = V(a), V(c); d = c - a; L = min(np.linalg.norm(d), (l1 + l2) * .999); d = unit(d)
    x = (L * L + l1 * l1 - l2 * l2) / (2 * L); h = sqrt(max(0., l1 * l1 - x * x)); p = V(pole); p = p - d * np.dot(p, d)
    return a + d * x + unit(p) * h

# ---------------------------------------------------------------- timing
def clamp(x, a=0., b=1.): return a if x < a else b if x > b else x
def mix(a, b, w): return a * (1 - w) + b * w
def ramp(a, b, x):
    """0 before a, 1 after b, straight in between."""
    return clamp((x - a) / (b - a))
def ease(a, b, x):
    """0 before a, 1 after b, soft start and soft stop. The normal way to move things."""
    u = clamp((x - a) / (b - a)); return u * u * u * (u * (u * 6 - 15) + 10)
def ease_out(a, b, x):
    """Fast start, soft stop: something thrown, a door pushed."""
    u = clamp((x - a) / (b - a)); return 1 - (1 - u) ** 3
def ease_in(a, b, x):
    """Slow start, hard stop: falling, something heavy that hits."""
    u = clamp((x - a) / (b - a)); return u * u * u
def snap(a, b, x, bounce=1.):
    """Mechanical: shoots over the goal and settles, like a latch or a spring."""
    u = clamp((x - a) / (b - a)); return 1 if u >= 1 else 1 - exp(-5 * u) * cos(u * 11 * bounce)
def pulse(a, b, c, d, x):
    """Rises from a to b, stays, falls from c to d."""
    return ease(a, b, x) * (1 - ease(c, d, x))
def wobble(t, seed=0, speed=1.):
    """Smooth random value between -1 and 1. For camera shake, idle motion, flicker."""
    x = t * speed + seed * 37.17; i = floor(x); u = x - i; u = u * u * (3 - 2 * u)
    return (_h(i, seed) * (1 - u) + _h(i + 1, seed) * u) * 2 - 1
def flicker(t, seed=0):
    """Lamp that is about to fail: 0..1 with short drop-outs."""
    a = .5 + .5 * wobble(t, seed, 13); b = .5 + .5 * wobble(t, seed + 9, 5); return clamp(1.25 * a * (.4 + .9 * b))
def _h(i, seed):
    x = (int(i) * 374761393 + int(seed * 1013) * 668265263) & 0xffffffff
    x = ((x ^ (x >> 13)) * 1274126177) & 0xffffffff; return ((x ^ (x >> 16)) & 0xffffff) / 16777216.
def rnd(*key):
    """Repeatable random number 0..1 for a key of numbers or words: rnd(i), rnd(i, 3), rnd("lamp", i)."""
    s = 0
    for k in key:
        if isinstance(k, str): k = zlib.crc32(k.encode()) % 100003
        s = (s * 1000003 + int(k * 7919) + 12345) & 0x7fffffff
    return _h(s, 1)

# ---------------------------------------------------------------- arrays
def unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v, axis=-1, keepdims=True); return v / np.maximum(n, 1e-12)
def _hash3(ix, iy, iz):
    h = (ix.astype(np.int64) * 73856093) ^ (iy.astype(np.int64) * 19349663) ^ (iz.astype(np.int64) * 83492791)
    h = (h & 0xffffffff).astype(np.uint64)
    for s, k in ((16, 0x7feb352d), (15, 0x846ca68b)): h = ((h ^ (h >> np.uint64(s))) * np.uint64(k)) & np.uint64(0xffffffff)
    return ((h ^ (h >> np.uint64(16))) >> np.uint64(8)).astype(np.float64) / 16777216.
def noise(p):
    """Smooth noise 0..1 for an array of points (..., 3)."""
    p = np.asarray(p, float); i = np.floor(p); f = p - i; f = f * f * (3 - 2 * f); r = 0
    for c in range(2):
        for b in range(2):
            for a in range(2):
                w = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                r = r + w * _hash3(i[..., 0] + a, i[..., 1] + b, i[..., 2] + c)
    return r
def fbm(p, octaves=5):
    """Layered noise 0..1: terrain, rock, dents."""
    p = np.asarray(p, float); s = 0; a = .5; n = 0
    for _ in range(octaves): s = s + a * noise(p); n += a; p = p * 2.03 + V(17.1, 3.7, 9.2); a *= .5
    return s / n
def ridged(p, octaves=5):
    """Sharp ridges 0..1: mountains, cracks."""
    p = np.asarray(p, float); s = 0; a = .5; n = 0
    for _ in range(octaves): s = s + a * (1 - np.abs(2 * noise(p) - 1)); n += a; p = p * 2.03 + V(17.1, 3.7, 9.2); a *= .5
    return s / n
def smoothstep(a, b, x):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)
