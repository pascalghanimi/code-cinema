"""Shapes. Every function returns a Mesh. Round parts (lathe, cyl, tube, dome ...) stand along their own Z axis.
Give edges a bevel: real edges are never sharp, and the material system rubs paint off exactly there."""
import numpy as np
from .m import *

class Mesh:
    """p points, n normals, uv, e convex edge 0..1 (wears first), c crevice 0..1 (collects dirt), i triangles."""
    def __init__(s, p=None, n=None, uv=None, e=None, c=None, i=None):
        s.p = np.zeros((0, 3)) if p is None else np.asarray(p, float); k = len(s.p)
        s.i = np.zeros((0, 3), np.int64) if i is None else np.asarray(i, np.int64).reshape(-1, 3)
        s.n = smooth_normals(s.p, s.i) if n is None else np.asarray(n, float)
        s.uv = np.zeros((k, 2)) if uv is None else np.asarray(uv, float)
        s.e = np.zeros(k) if e is None else np.asarray(e, float); s.c = np.zeros(k) if c is None else np.asarray(c, float)
    def at(s, m):
        """Copy, placed by a matrix: cyl(.1, 0, 1).at(T(0, 1, 0) @ RX(90))"""
        m = np.asarray(m, float); a = m[:3, :3]; q = np.linalg.inv(a).T; i = s.i if np.linalg.det(a) > 0 else s.i[:, ::-1]
        return Mesh(s.p @ a.T + m[:3, 3], unit(s.n @ q.T), s.uv, s.e, s.c, i)
    def __add__(s, o):
        if o == 0: return s
        return join([s, o])
    __radd__ = __add__
    def deform(s, f, eps=1e-4):
        """Bend: f takes points (N,3) and returns points (N,3). Normals follow."""
        t = unit(np.cross(s.n, np.where(np.abs(s.n[:, 1:2]) < .9, V(0, 1, 0), V(1, 0, 0)))); b = np.cross(s.n, t)
        n = unit(np.cross(f(s.p + t * eps) - f(s.p - t * eps), f(s.p + b * eps) - f(s.p - b * eps)))
        return Mesh(f(s.p), n, s.uv, s.e, s.c, s.i)
    def push(s, f):
        """Move the surface along its normals: f(points) -> metres. Dents, rock, melted metal. Needs enough triangles."""
        d = np.asarray(f(s.p), float).reshape(-1, 1); q, inv = weld(s.p); nn = np.zeros_like(q); np.add.at(nn, inv, s.n); nn = unit(nn)[inv]
        p = s.p + nn * d; n = welded_normals(p, s.i, inv, len(q)); keep = np.einsum('ij,ij->i', n, s.n) < .2
        n[keep] = s.n[keep]; return Mesh(p, n, s.uv, s.e, s.c, s.i)
    def edges(s, e=None, c=None):
        """Overwrite the wear (e) or dirt (c) value everywhere."""
        return Mesh(s.p, s.n, s.uv, s.e if e is None else np.full(len(s.p), float(e)), s.c if c is None else np.full(len(s.p), float(c)), s.i)
    @property
    def size(s): return s.p.max(0) - s.p.min(0)
    @property
    def center(s): return (s.p.max(0) + s.p.min(0)) / 2

def join(ms):
    ms = [m for m in ms if len(m.p)]
    if not ms: return Mesh()
    o = np.cumsum([0] + [len(m.p) for m in ms[:-1]])
    return Mesh(*(np.concatenate([getattr(m, k) for m in ms]) for k in ('p', 'n', 'uv', 'e', 'c')), np.concatenate([m.i + k for m, k in zip(ms, o)]))
def weld(p, tol=1e-6):
    q, inv = np.unique(np.round(p / tol).astype(np.int64), axis=0, return_inverse=True); return q * tol, inv.reshape(-1)
def welded_normals(p, i, inv, k):
    f = np.cross(p[i[:, 1]] - p[i[:, 0]], p[i[:, 2]] - p[i[:, 0]]); n = np.zeros((k, 3))
    for a in range(3): np.add.at(n, inv[i[:, a]], f)
    return unit(n)[inv]
def smooth_normals(p, i):
    if not len(p): return np.zeros((0, 3))
    n = np.zeros_like(p); f = np.cross(p[i[:, 1]] - p[i[:, 0]], p[i[:, 2]] - p[i[:, 0]])
    for a in range(3): np.add.at(n, i[:, a], f)
    return unit(n)
def _grid(p, n, uv, e, c, flip=False):
    """rows x cols arrays -> mesh"""
    r, k = p.shape[:2]; a = (np.arange(r - 1)[:, None] * k + np.arange(k - 1)).ravel(); b = a + k
    i = np.concatenate([np.stack([a, b, b + 1], 1), np.stack([a, b + 1, a + 1], 1)])
    if flip: i = i[:, ::-1]
    return Mesh(p.reshape(-1, 3), None if n is None else n.reshape(-1, 3), uv.reshape(-1, 2), np.broadcast_to(e, (r, k)).ravel(), np.broadcast_to(c, (r, k)).ravel(), i)

# ---------------------------------------------------------------- turned parts
def _bevel(P, b):
    """Outline (r, z) with rounded corners -> rows r, z, nr, nz, e, c. The outside is to the right of the direction of travel."""
    P = np.asarray(P, float); w = b * 2.2; o = []
    def d(i): v = P[i + 1] - P[i]; l = max(hypot(*v), 1e-9); return v[0] / l, v[1] / l, l
    a = d(0); o.append((P[0][0], P[0][1], a[1], -a[0], 0, 0))
    for i in range(1, len(P) - 1):
        a, c = d(i - 1), d(i); cr = a[0] * c[1] - a[1] * c[0]; ang = atan2(abs(cr), a[0] * c[0] + a[1] * c[1]); x, y = P[i]
        if ang < radians(24) or b <= 0:
            if b <= 0 and ang >= radians(24): o += [(x, y, a[1], -a[0], 0, 0), (x, y, c[1], -c[0], 0, 0)]
            else: nx, ny = a[1] + c[1], -(a[0] + c[0]); l = hypot(nx, ny) or 1; o.append((x, y, nx / l, ny / l, 0, 0))
            continue
        bb = min(b, min(a[2], c[2]) * .42); w1, w2 = min(bb + w, a[2] * .49), min(bb + w, c[2] * .49); cv = 1 if cr > 0 else 0
        if w1 > bb * 1.05: o.append((x - a[0] * w1, y - a[1] * w1, a[1], -a[0], 0, 0))
        for k in range(4):
            t = k / 3; q = [(1 - t) ** 2 * (P[i][j] - a[j] * bb) + 2 * t * (1 - t) * P[i][j] + t * t * (P[i][j] + c[j] * bb) for j in (0, 1)]
            nx, ny = mix(a[1], c[1], t), -mix(a[0], c[0], t); l = hypot(nx, ny) or 1; m = .65 if k in (0, 3) else 1; o.append((q[0], q[1], nx / l, ny / l, cv * m, (1 - cv) * m))
        if w2 > bb * 1.05: o.append((x + c[0] * w2, y + c[1] * w2, c[1], -c[0], 0, 0))
    a = d(len(P) - 2); o.append((P[-1][0], P[-1][1], a[1], -a[0], 0, 0)); return np.array(o)
def lathe(outline, seg=48, bevel=0., a0=0., a1=360.):
    """Turn an outline [(radius, z), ...] around Z. Go from the bottom centre outwards and up: [(0,0),(r,0),(r,h),(0,h)].
    The most useful shape there is: bottles, lamps, wheels, domes, screws."""
    q = _bevel(outline, bevel); a = np.radians(np.linspace(a0, a1, seg + 1)); c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    r, z, nr, nz = q[:, 0], q[:, 1], q[:, 2], q[:, 3]; L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(r), np.diff(z)))]); one = np.ones_like(c)
    p = np.stack([r * c, r * s, z * one], -1); n = unit(np.stack([nr * c, nr * s, nz * one], -1))
    return _grid(p, n, np.stack([(a / (2 * pi))[:, None] * np.ones_like(r), L * one], -1), q[:, 4], q[:, 5])
def cyl(r, z0, z1, seg=48, bevel=0.): return lathe([(0, z0), (r, z0), (r, z1), (0, z1)], seg, bevel)
def cone(r0, r1, z0, z1, seg=48, bevel=0.): return lathe([(0, z0), (r0, z0), (r1, z1), (0, z1)], seg, bevel)
def tube(ro, ri, z0, z1, seg=48, bevel=0.):
    """Ring or pipe with a wall."""
    m = (ro + ri) / 2; return lathe([(m, z0), (ro, z0), (ro, z1), (ri, z1), (ri, z0), (m, z0)], seg, bevel)
def sphere(r, seg=48, a0=-90, a1=90):
    """Ball, or a slice of it between two latitudes: sphere(1, 48, 0, 90) is a dome."""
    a = np.radians(np.linspace(a0, a1, max(6, seg // 2) + 1)); b = np.linspace(0, 2 * pi, seg + 1)[:, None]; one = np.ones_like(b)
    n = np.stack([np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a) * one], -1)
    return _grid(n * r, n, np.stack([b / (2 * pi) * np.ones_like(a), a * r * one], -1), 0., 0.)
def capsule(r, z0, z1, seg=32):
    a = np.radians(np.linspace(-90, 90, 17)); return lathe([(max(0., r * cos(x)), (z0 if x <= 0 else z1) + r * sin(x)) for x in np.concatenate([a[:9], a[8:]])], seg)
def torus(R, r, seg=64, sides=20, a0=0, a1=360):
    A = np.radians(np.linspace(a0, a1, seg + 1))[:, None]; B = np.linspace(0, 2 * pi, sides + 1)[None]
    n = np.stack([np.cos(B) * np.cos(A), np.cos(B) * np.sin(A), np.sin(B) * np.ones_like(A)], -1); c = np.stack([np.cos(A), np.sin(A), 0 * A], -1) * R
    return _grid(c + n * r, n, np.stack([A * R * np.ones_like(B), B * r * np.ones_like(A)], -1), 0., 0.)

# ---------------------------------------------------------------- boxes and plates
def box(x, y, z, bevel=0., sub=1):
    """Box with full side lengths, centred. sub > 1 adds triangles for deform/push."""
    h = V(x, y, z) / 2; b = min(bevel, h.min() * .9); w = b * 2.2; L = []; out = []
    for H in h:
        if b <= 0: L.append(np.linspace(-H, H, sub + 1)); continue
        i = H - b; ws = min(w, i * .5); L.append(np.concatenate([[-H, -H + b * .4, -i], np.linspace(-i + ws, i - ws, sub + 1), [i, H - b * .4, H]]))
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3; A, B = np.meshgrid(L[u], L[v])
        for sg in (-1, 1):
            q = np.zeros(A.shape + (3,)); q[..., ax] = sg * h[ax]; q[..., u] = A; q[..., v] = B; e = np.zeros(A.shape)
            if b > 0:
                k = np.clip(q, -(h - b), h - b); n = unit(q - k); p = k + n * b; d = np.minimum(h[u] - np.abs(A), h[v] - np.abs(B))
                e = np.clip(1 - d / (b + w), 0, 1); e = np.where((e > 0) & (d < b + w * .98), .25 + .75 * e, 0)
            else: p = q; n = np.zeros_like(q); n[..., ax] = sg
            out.append(_grid(p, n, np.stack([A, B], -1), e, 0., flip=sg > 0))
    return join(out)
def _earclip(P):
    q = list(range(len(P))); t = []; g = 0; cr = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    while len(q) > 2 and g < 20000:
        g += 1; m = len(q); ok = False
        for i in range(m):
            a, b, c = q[i - 1], q[i], q[(i + 1) % m]
            if cr(P[a], P[b], P[c]) <= 1e-14: continue
            r = P[[k for k in q if k not in (a, b, c)]]
            if len(r):
                f = lambda s, e: (P[e][0] - P[s][0]) * (r[:, 1] - P[s][1]) - (P[e][1] - P[s][1]) * (r[:, 0] - P[s][0])
                if ((f(a, b) >= 0) & (f(b, c) >= 0) & (f(c, a) >= 0)).any(): continue
            t.append((a, b, c)); q.pop(i); ok = True; break
        if not ok: q.pop(0)
    return t
def round_corners(P, r, steps=5):
    """Round the corners of a 2D outline."""
    o = []; n = len(P)
    for i in range(n):
        a, b, c = V(P[i - 1]), V(P[i]), V(P[(i + 1) % n]); la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b); k = min(r, min(la, lc) * .45)
        p0, p2 = b + (a - b) / la * k, b + (c - b) / lc * k
        o += [tuple((1 - t) ** 2 * p0 + 2 * t * (1 - t) * b + t * t * p2) for t in np.linspace(0, 1, steps)]
    return o
def extrude(outline, depth, bevel=0.):
    """Plate from a 2D outline [(x, y), ...] (either direction), thickness along Z, centred."""
    P = np.asarray(outline, float)
    if (P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum() < 0: P = P[::-1]
    n = len(P); e1 = P - np.roll(P, 1, 0); e2 = np.roll(P, -1, 0) - P; e1 = e1 / (np.hypot(*e1.T)[:, None] + 1e-9); e2 = e2 / (np.hypot(*e2.T)[:, None] + 1e-9)
    N = np.stack([e1[:, 1] + e2[:, 1], -(e1[:, 0] + e2[:, 0])], 1); N /= np.hypot(*N.T)[:, None] + 1e-9
    L = np.minimum(2., 1 / np.maximum(.3, N[:, 0] * e1[:, 1] - N[:, 1] * e1[:, 0])); h = depth / 2; b = bevel; w = b * 2.5
    if b <= 0: R = [(0, -h, 0, -1, 0), (0, -h, 1, 0, 0), (0, h, 1, 0, 0), (0, h, 0, 1, 0)]
    else:
        f = lambda s: [(b + w, s * h, 0, s, 0), (b, s * h, 0, s, .65), (b * .3, s * (h - b * .3), .707, s * .707, 1), (0, s * (h - b), 1, 0, .65)] + ([(0, s * (h - b - w), 1, 0, 0)] if depth > 2 * (b + w) * 1.1 else [])
        R = f(-1) + f(1)[::-1]
    p = np.concatenate([np.c_[P - N * (q[0] * L)[:, None], np.full(n, q[1])] for q in R]); nn = unit(np.concatenate([np.c_[N * q[2], np.full(n, q[3])] for q in R]))
    e = np.repeat([q[4] for q in R], n); a = np.arange(n); j = (a + 1) % n; I = []
    for k in range(len(R) - 1): I += [np.stack([k * n + a, k * n + j, (k + 1) * n + j], 1), np.stack([k * n + a, (k + 1) * n + j, (k + 1) * n + a], 1)]
    t = np.array(_earclip(p[:n, :2])).reshape(-1, 3); I += [t[:, ::-1], t + (len(R) - 1) * n]
    return Mesh(p, nn, p[:, :2], e, None, np.concatenate(I))
def ngon(n, r, depth, bevel=0.): return extrude([(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n)) for i in range(n)], depth, bevel)
def gear(teeth, r, depth, tooth=None, hole=0., bevel=.0):
    """Cog wheel around Z. tooth = tooth height, hole = radius of the axle hole."""
    h = tooth or r * 2.2 / teeth; P = []
    for i in range(teeth):
        for f, q in ((-.27, r - h), (-.14, r), (.14, r), (.27, r - h)): a = 2 * pi * (i + f) / teeth; P.append((q * cos(a), q * sin(a)))
    if not hole: return extrude(P, depth, bevel or depth * .08)
    o = []; k = 3
    for part in range(k):   # three sectors, so that the hole stays open
        a0, a1 = 2 * pi * part / k, 2 * pi * (part + 1) / k; n = len(P) // k
        s = [P[(part * n + j) % len(P)] for j in range(n + 1)]; b0, b1 = atan2(s[0][1], s[0][0]), atan2(s[-1][1], s[-1][0]); b1 += 2 * pi * (b1 < b0)
        o.append(extrude(s + [(hole * cos(b), hole * sin(b)) for b in np.linspace(b1, b0, 14)], depth, 0))
    return join(o)

# ---------------------------------------------------------------- pipes, cables, screws
def spline(points, per=12):
    """Smooth curve through the points."""
    C = np.asarray(points, float); n = len(C); t = np.linspace(0, 1, per, endpoint=False)[:, None]; o = []
    for i in range(n - 1):
        a, b, c, d = C[max(0, i - 1)], C[i], C[i + 1], C[min(n - 1, i + 2)]
        o.append((b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t ** 2 + (b * 3 - a - c * 3 + d) * t ** 3) * .5)
    return np.concatenate(o + [C[-1:]])
def sweep(path, r, seg=16, rib=0., rib_len=.01, caps=True):
    """Cable, hose, wire, branch along a path. r may be one number or one per point. rib > 0 makes a corrugated hose."""
    C = np.asarray(path, float); n = len(C); r = np.broadcast_to(np.asarray(r, float), (n,)); d = unit(np.gradient(C, axis=0))
    u = np.zeros((n, 3)); u[0] = unit(np.cross(d[0], V(0, 1, 0) if abs(d[0][1]) < .9 else V(1, 0, 0)))
    for k in range(1, n): u[k] = unit(u[k - 1] - d[k] * np.dot(u[k - 1], d[k]))
    w = np.cross(d, u); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); a = np.linspace(0, 2 * pi, seg + 1)
    N = u[:, None] * np.cos(a)[None, :, None] + w[:, None] * np.sin(a)[None, :, None]; ph = L / rib_len * 2 * pi; R = r + rib * np.cos(ph) * (rib > 0)
    slope = np.gradient(R, L + np.arange(n) * 1e-9); nn = unit(N - d[:, None] * slope[:, None, None]); one = np.ones(seg + 1)
    m = _grid(C[:, None] + N * R[:, None, None], nn, np.stack([np.outer(np.ones(n), a / (2 * pi)), np.outer(L, one)], -1), np.outer(np.maximum(0, np.cos(ph)) * .5 * (rib > 0), one), np.outer(np.maximum(0, -np.cos(ph)) * (rib > 0), one), flip=True)
    if caps:
        for k, s in ((0, -1), (n - 1, 1)):
            if R[k] > 1e-5: m = m + sphere(R[k], seg, 0, 90).at(frame(C[k], d[k] * s, (0, 1, 0) if abs(d[k][1]) < .9 else (1, 0, 0)))
    return m
def coil(r, wire, z0, z1, turns, seg=10):
    """Spring or lamp filament along Z."""
    a = np.linspace(0, 2 * pi * turns, int(turns * 28) + 1); return sweep(np.stack([r * np.cos(a), r * np.sin(a), np.linspace(z0, z1, len(a))], 1), wire, seg)
def rivet(r):
    """Domed rivet on the plane z=0."""
    m = lathe([(r * cos(a), r * .6 * sin(a)) for a in np.radians(np.linspace(0, 90, 7))], 16); m.e = .55 * m.n[:, 2]; m.c = (m.p[:, 2] < r * .12) * 1.; return m
def screw(r):
    """Slotted screw head on the plane z=0."""
    s = lathe([(0, 0), (r, 0), (r, r * .5), (0, r * .62)], 24, r * .12); return s + box(r * 1.5, r * .22, r * .1).edges(c=1).at(T(0, 0, r * .57))
def bolt(r):
    """Hexagon bolt with washer on the plane z=0."""
    return lathe([(0, 0), (r * 1.45, 0), (r * 1.45, r * .22), (0, r * .22)], 24, r * .06) + ngon(6, r * 1.02, r * .7, r * .1).at(T(0, 0, r * .55)) + lathe([(0, r * .8), (r * .6, r * .8), (r * .55, r * 1.05), (0, r * 1.1)], 16, r * .08)

# ---------------------------------------------------------------- repeat
def ring(mesh, n, r, a0=0., a1=360.):
    """n copies in a circle around Z, own +X pointing outwards. Rivets on a rim: ring(rivet(.004), 24, .1)"""
    full = abs(a1 - a0 - 360) < 1e-6; return join([mesh.at(RZ(a0 + (a1 - a0) * k / (n if full else max(1, n - 1))) @ T(r, 0, 0)) for k in range(n)])
def row(mesh, n, a, b):
    """n copies from point a to point b."""
    return join([mesh.at(T(mix(V(a), V(b), k / max(1, n - 1)))) for k in range(n)])
def mirror(mesh):
    """Mesh plus its mirror image in X."""
    return mesh + mesh.at(S(-1, 1, 1))

# ---------------------------------------------------------------- nature
def ground(x0, x1, z0, z1, step, height=lambda x, z: 0 * x):
    """Terrain: height(x, z) gets arrays and returns metres. Keep step near the camera small (1-2 cm), far away large."""
    X, Z = np.meshgrid(np.arange(x0, x1 + step / 2, step), np.arange(z0, z1 + step / 2, step)); Y = height(X, Z) + 0. * X; e = step * .5
    n = unit(np.stack([height(X - e, Z) - height(X + e, Z) + 0. * X, 0 * X + 2 * e, height(X, Z - e) - height(X, Z + e) + 0. * X], -1))
    lap = (height(X - 2 * e, Z) + height(X + 2 * e, Z) + height(X, Z - 2 * e) + height(X, Z + 2 * e) - 4 * Y) / (4 * e * e) * step
    return _grid(np.stack([X, Y, Z], -1), n, np.stack([X, Z], -1), np.clip(-lap * .5, 0, .5), np.clip(lap * .5, 0, 1))
def icosphere(level=5):
    f = (1 + sqrt(5)) / 2; p = [(-1, f, 0), (1, f, 0), (-1, -f, 0), (1, -f, 0), (0, -1, f), (0, 1, f), (0, -1, -f), (0, 1, -f), (f, 0, -1), (f, 0, 1), (-f, 0, -1), (-f, 0, 1)]
    i = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    p, i = unit(np.array(p, float)), np.array(i)
    for _ in range(level):
        e = np.sort(np.concatenate([i[:, [0, 1]], i[:, [1, 2]], i[:, [2, 0]]]), 1); u, inv = np.unique(e, axis=0, return_inverse=True); inv = inv.reshape(-1)
        a, b, c = (inv[k * len(i):(k + 1) * len(i)] + len(p) for k in range(3)); p = np.concatenate([p, unit(p[u[:, 0]] + p[u[:, 1]])])
        i = np.concatenate([np.stack([i[:, 0], a, c], 1), np.stack([i[:, 1], b, a], 1), np.stack([i[:, 2], c, b], 1), np.stack([a, b, c], 1)])
    return Mesh(p, p, p[:, :2], None, None, i)
def rock(size=1., seed=0, level=5, rough=.5, flat=.7):
    """Boulder, size = width in metres. level 6 for rocks close to the camera (80k triangles)."""
    m = icosphere(level); p = m.p; o = V(rnd(seed, 1), rnd(seed, 2), rnd(seed, 3)) * 90; r = np.ones(len(p))
    for k in range(14):   # flat broken faces
        d = unit(V(rnd(seed, k, 4) - .5, rnd(seed, k, 5) - .5, rnd(seed, k, 6) - .5)); h = .62 + .3 * rnd(seed, k, 7); q = p @ d; r = np.minimum(r, np.where(q > .05, h / np.maximum(q, .05), 9))
    r = r * (1 + rough * (.45 * (fbm(p * 1.3 + o, 4) - .5) + .22 * (ridged(p * 3.1 + o, 5) - .5) + .05 * (fbm(p * 14 + o, 4) - .5)))
    q = p * r[:, None] * V(1, flat, .8 + .3 * rnd(seed, 9)) * size / 2; n = smooth_normals(q, m.i); s = fbm(p * 5 + o, 4)
    return Mesh(q, n, q[:, [0, 2]], np.clip((s - .55) * 3, 0, 1) * .6, np.clip((.45 - s) * 4, 0, 1), m.i)

# ---------------------------------------------------------------- soft, organic shapes from formulas
def blob(f, lo, hi, res=80):
    """Organic shape from a distance formula: f(points (N,3)) -> negative inside. res = cells along the longest side (max ~200).
    Combine balls and limbs with smin() so that they melt together. For creatures, wax, clay, clouds."""
    lo, hi = V(lo), V(hi); h = (hi - lo).max() / res; n = np.ceil((hi - lo) / h).astype(int) + 2; g = [lo[k] - h / 2 + h * np.arange(n[k]) for k in range(3)]
    P = np.stack(np.meshgrid(*g, indexing='ij'), -1); F = np.concatenate([f(s.reshape(-1, 3)).reshape(s.shape[:3]) for s in np.array_split(P, max(1, n[0] // 16))]); I = F < 0
    c = np.zeros(tuple(n - 1), int); acc = np.zeros(tuple(n - 1) + (3,)); cnt = np.zeros(tuple(n - 1))
    for ax in range(3):
        a = [slice(None)] * 3; b = [slice(None)] * 3; a[ax] = slice(0, -1); b[ax] = slice(1, None); a, b = tuple(a), tuple(b); x = I[a] != I[b]; t = F[a] / np.where(x, F[a] - F[b], 1); q = P[a].copy(); q[..., ax] += t * h; o = [k for k in range(3) if k != ax]
        for u in (0, 1):
            for v in (0, 1):
                s = [slice(None)] * 3; s[o[0]] = slice(u, n[o[0]] - 1 + u); s[o[1]] = slice(v, n[o[1]] - 1 + v); s = tuple(s); acc += np.where(x[s][..., None], q[s], 0); cnt += x[s]
    m = cnt > 0; idx = -np.ones(tuple(n - 1), int); idx[m] = np.arange(m.sum()); p = acc[m] / cnt[m][:, None]; tri = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3; a = [slice(1, -1)] * 3; b = [slice(1, -1)] * 3; a[ax] = slice(0, -1); b[ax] = slice(1, None); x = np.argwhere(I[tuple(a)] != I[tuple(b)])
        if not len(x): continue
        x = x + 1; x[:, ax] -= 1; e = lambda du, dv: idx[tuple((x - np.eye(3, dtype=int)[u] * du - np.eye(3, dtype=int)[v] * dv).T)]
        q = np.stack([e(1, 1), e(0, 1), e(0, 0), e(1, 0)], 1); w = I[tuple(x.T)]; q[~w] = q[~w][:, ::-1]; tri += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    i = np.concatenate(tri); i = i[(i >= 0).all(1)]; e = h * .3
    n = unit(np.stack([f(p + V(e, 0, 0)) - f(p - V(e, 0, 0)), f(p + V(0, e, 0)) - f(p - V(0, e, 0)), f(p + V(0, 0, e)) - f(p - V(0, 0, e))], -1))
    for _ in range(2): p = p - n * f(p)[:, None] * .8
    k = h * 2; return Mesh(p, n, p[:, :2], np.clip((-f(p - n * k) / k - 1) * -3, 0, 1) * .5, np.clip((1 - f(p + n * k) / k) * 2.5, 0, 1), i)
def smin(a, b, k):
    """Melt two distance formulas together over the width k (metres)."""
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def d_ball(p, c, r):
    """Distance to a ball; r may be a vector (x, y, z) for an egg."""
    r = np.broadcast_to(V(r) if np.ndim(r) else np.full(3, r), 3); q = (p - V(c)) / r; k = np.linalg.norm(q, axis=-1); return (k - 1) * r.min()
def d_limb(p, a, b, ra, rb=None):
    """Distance to a limb from a to b with radius ra at a and rb at b."""
    a, b = V(a), V(b); d = b - a; h = np.clip((p - a) @ d / (d @ d), 0, 1); return np.linalg.norm(p - a - h[..., None] * d, axis=-1) - (ra + ((ra if rb is None else rb) - ra) * h)

def load_model(path, height=None):
    """glTF/OBJ file as one Mesh (no colours). Use only models whose licence you know. height = scale to metres."""
    from .assets import read_model
    m = read_model(path)
    return m.at(S(height / m.size[1])) if height else m
def sign(text, height, font=None):
    """Printed text, flat in the XY plane, height = height of the plate (the letters fill about two thirds). As wide as the text needs: .size tells.
    Needs its own material decal(text) with the same text; font = path of a .ttf file, then the same one in both."""
    from .assets import text_width
    return Mesh([(-1, -.5, 0), (1, -.5, 0), (1, .5, 0), (-1, .5, 0)], [(0, 0, 1)] * 4, [(0, 1), (1, 1), (1, 0), (0, 0)], None, None, [(0, 1, 2), (0, 2, 3)]).at(S(height * text_width(text, font) / 2, height, 1))
