"""What a scene.py works with: Scene (build once) and Frame (called for every moment in time)."""
import hashlib, zlib
import numpy as np
from .m import *
from . import materials as M
from .geo import Mesh, sphere

class Scene:
    def __init__(s): s.mats = {}; s.items = []; s.parts = {}; s.dyn = []; s.env = None; s.sky_name = None
    def material(s, name, mat): s.mats[name] = mat; return name
    def add(s, part, mesh, material, at=None, shadow=True, camera=True, panel=None, lights=None):
        """Put a mesh into a part. Everything added to the same part moves together (f.move(part, matrix)).
        at: matrix, or a list of matrices for many copies (a thousand copies cost no more memory than one).
        shadow=False: throws no shadow. camera=False: only seen in reflections (soft boxes).
        panel=(0,0,1): a glowing part that shines in one direction (its own), like a screen or a soft box."""
        if material not in s.mats: raise KeyError(f'material "{material}" is not defined. Known: {", ".join(s.mats)}')
        s.parts.setdefault(part, len(s.parts)); at = [np.eye(4)] if at is None else [np.asarray(at, float)] if np.ndim(at) == 2 else [np.asarray(a, float) for a in at]
        if len(mesh.i): s.items.append(dict(part=part, mesh=mesh, mat=material, at=np.array(at), shadow=shadow, camera=camera, panel=panel, lights=lights, dyn=None))
    def deform(s, part, fn, material, shadow=True):
        """A part whose shape changes: fn(f) returns a Mesh for the moment f. Slower than moving parts; use it for a few small shapes only."""
        s.parts.setdefault(part, len(s.parts)); s.items.append(dict(part=part, mesh=None, mat=material, at=np.eye(4)[None], shadow=shadow, camera=True, panel=None, lights=None, dyn=fn))
    def sky(s, image): s.env = np.asarray(image, np.float32)
    def finish(s):
        if s.env is None: s.env = np.full((8, 16, 3), .5, np.float32)
        h = len(s.env); w = np.sin((np.arange(h // 2) + .5) / h * pi)[:, None]; l = s.env[:h // 2] @ np.array([.2126, .7152, .0722]); s.env = s.env / max(1e-9, float((l * w).sum() / (w.sum() * l.shape[1])))
        for q in s.items:
            m = q['mesh']; k = hashlib.sha1(repr((q['part'], sorted((a, str(b)) for a, b in s.mats[q['mat']].items() if a != 'changed'), q['shadow'], q['camera'], q['panel'])).encode())
            if m is not None:
                for a in (m.p, m.n, m.uv, m.e, m.c): k.update(np.float32(np.round(a, 6)).tobytes())
                k.update(np.int32(m.i).tobytes())
            k.update(np.float32(q['at']).tobytes()); q['hash'] = k.digest(); q['glow'] = s.mats[q['mat']]['type'] == M.GLOW; q['bulbs'] = _bulbs(q) if q['glow'] and m is not None else []
        s.hash = hashlib.sha1(np.float16(s.env).tobytes()).digest(); return s
def _bulbs(q):
    """Lamps that stand for a glowing mesh: [(place, radius, area seen on average, direction or None)]"""
    m = q['mesh']; t = m.p[m.i]; ar = float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2); lo, sz = m.p.min(0), m.size; o = np.argsort(sz); c = m.center
    if q['panel'] is not None: return [(c, float(np.sqrt(ar / 2 / pi)), ar / 2, unit(V(q['panel'])))]
    n = q['lights'] or int(clamp(round(sz[o[2]] / max(sz[o[1]], 1e-6)), 1, 6)); r = float(max(sz[o[1]], 1e-5) / 2); out = []
    for k in range(n): p = c.copy(); p[o[2]] = lo[o[2]] + sz[o[2]] * (k + .5) / n; out.append((p, r, ar / 4 / n, None))
    return out

LOOK = dict(exposure=1., contrast=1., saturation=1., warmth=0., bloom=1., halation=1., vignette=1., grain=1., black=0., bars=0., fade=1., sharpen=0., shadows=(.965, .995, 1.045), highlights=(1.03, 1., .955))
class Frame:
    """One moment. f.shot name of the shot, f.u seconds since its start, f.dur its length, f.k = f.u / f.dur (0..1), f.t seconds since the start of the film."""
    def __init__(f, scene, shot, i, u, dur, t):
        f.scene, f.shot, f.i, f.u, f.dur, f.k, f.t = scene, shot, i, u, dur, u / dur, t; f.m = {}; f.hidden = set(); f.glows = {}; f.lamps = []; f.parts = []; f.cam = None
        f._sky = (.3, 0., (1, 1, 1)); f._fog = None; f._puffs = []; f.lk = {}
    # ---- things
    def move(f, part, matrix):
        """Where the part is now. Parts that are never moved stay where build() put them."""
        if part not in f.scene.parts: raise KeyError(f'part "{part}" does not exist. Known: {", ".join(f.scene.parts)}')
        f.m[part] = np.asarray(matrix, float); return f.m[part]
    def where(f, part, x=0, y=0, z=0): return point(f.m.get(part, np.eye(4)), x, y, z)
    def hide(f, *parts): f.hidden.update(parts)
    def particles(f, name, pos, radius, material):
        """Snow, dust, sparks: pos (N,3), radius one number or (N,)."""
        p = np.asarray(pos, np.float32).reshape(-1, 3); f.parts.append((name, p, np.broadcast_to(np.asarray(radius, np.float32), (len(p),)), material))
    # ---- light
    def glow(f, part, power, color=None):
        """Brightness of a glowing part; it lights its surroundings by itself. 20-60 = lamp seen from close, 300 = blinding."""
        f.glows[part] = np.array(M.color(color) if color else (1, 1, 1)) * max(0., power)
    def light(f, name, pos, power, color="#ffffff", radius=.05, aim=None, focus=1.):
        """Lamp that is not seen itself. power 1 = lights things one metre away to a normal brightness (four times as much at half the distance).
        radius: large = soft shadows. aim: point it looks at; focus 1 = wide, 30 = spotlight."""
        if power > 0: f.lamps.append((name, V(pos), radius, None if aim is None else unit(V(aim) - V(pos)), focus, np.array(M.color(color)) * power, 0 if aim is None else 1))
    def sun(f, power, direction, color="#fff1dc", soft=.5, name='sun'):
        """direction: from the scene to the sun, e.g. (1, .4, .3) = low from the right. soft in degrees: .5 clear sky, 5 hazy. Also use it as the moon."""
        if power > 0: f.lamps.append((name, V(0, 0, 0), radians(max(.25, soft)), unit(V(direction)), 0., np.array(M.color(color)) * power, 2))
    def sky(f, power, turn=0., tint=(1, 1, 1)):
        """Brightness of the sky all around: .02 night, .1 dusk, .4 overcast day. turn in degrees."""
        f._sky = (power, radians(turn), M.color(tint))
    def fog(f, density, height=3., base=0., even=.15, noise=.8, scale=1.1, reach=45.):
        """Haze in which light becomes visible. density .01 clear, .03 misty, .15 thick (per metre; small scenes need more: a table top 1-3).
        height: how high it reaches, even: share that is the same everywhere, noise: how uneven, scale: patches per metre."""
        f._fog = (density, height, base, even, noise, scale, reach)
    def puff(f, pos, size, density, scale=2.6):
        """Cloud of steam, smoke or dust (up to 4). size one number or (x, y, z)."""
        if density > 0: f._puffs.append((V(pos), np.broadcast_to(np.asarray(size, float), 3), density, scale))
    # ---- camera
    def camera(f, pos, look, lens=50., focus=None, fstop=2.8, roll=0., shake=0.):
        """lens in millimetres: 24 wide, 35-50 natural, 85-135 close-up. focus: a point (or distance) that is sharp, otherwise look.
        fstop: 1.4 very blurry background, 2.8 cinema, 11 all sharp; small things need larger numbers (a watch 16-30). shake 1 = calm hand-held camera."""
        pos, look = V(pos), V(look); d = float(np.linalg.norm(look - pos))
        if shake: t = f.u + zlib.crc32(f.shot.encode()) % 997; a = shake * .004 * min(d, 4.); pos = pos + V(wobble(t, 21, .7), wobble(t, 22, .8), wobble(t, 23, .6)) * a; look = look + V(wobble(t, 24, .9), wobble(t, 25, 1.), 0) * a; roll += .25 * shake * wobble(t, 26, .6)   # own time per shot: a shorter first shot leaves the others untouched
        m = frame(pos, pos - look, V(sin(radians(roll)), cos(radians(roll)), 0)); fd = d if focus is None else float(focus) if np.ndim(focus) == 0 else float(np.dot(V(focus) - pos, -m[:3, 2]))
        f.cam = dict(m=m, tan=12. / lens, focus=max(.001, fd), ap=lens / 1000. / fstop / 2)
    def look(f, **k):
        """Film look for this shot, may change over time: exposure, contrast, saturation, warmth, bloom, halation, vignette, grain, fade ..."""
        for a in k:
            if a not in LOOK: raise KeyError(f'look has no "{a}". Known: {", ".join(LOOK)}')
        f.lk.update(k)
    # ---- for the renderer
    def key(f):
        k = hashlib.sha1(); w = lambda *a: [k.update(np.float32(np.round(np.asarray(x, float), 5)).tobytes()) for x in a]
        for q in f.scene.items:
            if q['part'] in f.hidden: continue
            k.update(q['hash']); w(f.m.get(q['part'], np.eye(4))); w(f.glows.get(q['part'], np.zeros(3)))
            if q['dyn']: w(q['dyn'](f).p)
        for n, p, r, mat in f.parts: k.update(repr(sorted((a, str(b)) for a, b in f.scene.mats[mat].items())).encode()); w(p, r)
        for l in f.lamps: w(l[1], l[2], l[3] if l[3] is not None else 0, l[4], l[5], l[6])
        w(f.cam['m'], f.cam['tan'], f.cam['focus'], f.cam['ap'], f._sky[0], f._sky[1], f._sky[2], f._fog or 0); [w(*p) for p in f._puffs]; return k.digest()
