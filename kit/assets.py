"""Skies, scanned textures and models. Downloads come from ambientcg.com (every file there is CC0) and are kept in the folder assets/."""
import os, io, json, zipfile, urllib.request, struct
from pathlib import Path
import numpy as np
from .m import *
HOME = Path(os.environ.get('CINEMA_HOME') or Path(__file__).resolve().parent.parent); ASSETS = HOME / 'assets'

def fetch(url, what):
    print(f'  download {what}: {url}', flush=True); r = urllib.request.Request(url, headers={'User-Agent': 'code-cinema/1.0'}); d = b''
    with urllib.request.urlopen(r, timeout=60) as f:
        while (b := f.read(1 << 20)): d += b
    return d
def ambientcg(name, kind='2K-JPG'):
    """Folder with the unpacked asset."""
    d = ASSETS / f'{name}_{kind}'
    if not any(d.glob('*.*')):
        z = zipfile.ZipFile(io.BytesIO(fetch(f'https://ambientcg.com/get?file={name}_{kind}.zip', name))); d.mkdir(parents=True, exist_ok=True)
        for n in z.namelist():
            if n.lower().endswith(('.jpg', '.png', '.exr', '.hdr')) and 'NormalDX' not in n and 'Displacement' not in n: (d / os.path.basename(n)).write_bytes(z.read(n))
    return d
def texture_set(name):
    """(colour, normal, roughness, metalness) for a texture name on ambientcg.com, or a folder of your own files named *Color*, *Normal*, *Rough*, *Metal*."""
    try: d = Path(name) if os.path.isdir(name) else ambientcg(name)
    except Exception as e: print(f'  !! texture {name} not available ({e}); using the plain material instead', flush=True); return (None,) * 4
    f = [str(x) for x in sorted(d.iterdir())]; g = lambda *k: next((x for x in f if any(q in os.path.basename(x).lower() for q in k)), None)
    return g('color', 'diff', 'albedo'), g('normalgl', 'nor_gl', 'normal'), g('rough'), g('metalness', 'metallic')
def _font(font, size):
    from PIL import ImageFont
    try: return ImageFont.truetype(font, size) if font else ImageFont.load_default(size)
    except Exception:
        if font: print(f'  !! font {font} not found; using the built-in one', flush=True)
        return ImageFont.load_default(size)
def text_width(text, font=None):
    """Width of a printed text for height 1. sign() and decal() both use it, so letters are never stretched."""
    b = _font(font, 400).getbbox(text); return max(.4, (b[2] - b[0] + 50) / 512)
def load_image(key):
    """-> (H, W, 4) uint8, is colour"""
    from PIL import Image, ImageDraw
    Image.MAX_IMAGE_PIXELS = None
    if isinstance(key, tuple):
        _, text, font = key; w = text_width(text, font); k = min(512, int(8192 / w)); im = Image.new('L', (max(8, int(k * w)), k), 0); ft = _font(font, max(8, int(400 * k / 512))); b = ImageDraw.Draw(im).textbbox((0, 0), text, font=ft)
        ImageDraw.Draw(im).text(((im.width - b[2] + b[0]) / 2 - b[0], (k - b[3] + b[1]) / 2 - b[1]), text, fill=255, font=ft); return np.repeat(np.array(im)[..., None], 4, 2), False
    im = Image.open(key); n = os.path.basename(key).lower()
    if im.mode.startswith('I'): im = Image.fromarray((np.array(im) / 257).astype(np.uint8))
    return np.array(im.convert('RGBA')), any(q in n for q in ('color', 'diff', 'albedo'))

# ---------------------------------------------------------------- skies: (H, W, 3) arrays of light, any brightness; the kit evens them out
def _dirs(h=512):
    v = (np.arange(h) + .5) / h * pi; u = ((np.arange(2 * h) + .5) / (2 * h) - .5) * 2 * pi; u, v = np.meshgrid(u, v); return np.stack([np.sin(u) * np.sin(v), np.cos(v), -np.cos(u) * np.sin(v)], -1)
def sky_gradient(top="#1b2c4d", horizon="#6f86a8", ground="#23262b", clouds=.0, seed=0):
    """Plain sky, optional clouds 0..1. Works for day, dusk and night; brightness is set by f.sky(power)."""
    from .materials import color
    d = _dirs(); y = d[..., 1:2]; a = np.array(color(horizon)) + (np.array(color(top)) - np.array(color(horizon))) * np.clip(y, 0, 1) ** .55
    if clouds:
        q = d / np.maximum(y, .06) * V(1, 0, 1) * 1.1 + seed * 7.3; c = smoothstep(.62 - .3 * clouds, .85 - .2 * clouds, fbm(q * V(1, 1, 1.6), 6))[..., None]; c = c * smoothstep(.0, .22, y); a = a * (1 - c) + c * (np.array(color(horizon)) * 1.5 * (.55 + .7 * fbm(q * 2.1 + 5, 5)[..., None]))
    return np.where(y > 0, a, np.array(color(ground)) * 1.)
def sky_stars(top="#050912", horizon="#16233d", ground="#0a0c10", stars=1., seed=1, milky=.5):
    a = sky_gradient(top, horizon, ground); d = _dirs(); r = np.random.default_rng(seed); h, w = a.shape[:2]
    band = np.exp(-(np.abs(d @ unit(V(.5, .45, -.75))) / .22) ** 2) * fbm(d * 5 + 3, 6) ** 2; a = a + (band * milky * .09)[..., None] * V(.8, .85, 1.) * (d[..., 1:2] > 0)
    from PIL import Image
    h, w = 4 * h, 4 * w; a = np.stack([np.asarray(Image.fromarray(np.float32(a[..., k])).resize((w, h), Image.BILINEAR)) for k in range(3)], -1).astype(np.float64)   # fine enough for a 50 mm lens
    n = int(2600 * stars); y = 2 + r.random(n) * (.5 * h - 6); x = 2 + r.random(n) * (w - 6); c = (r.random(n) ** 9 * 24 + .3)[:, None] * (V(.8, .9, 1.1) + r.random((n, 1)) * V(.4, .1, -.3)); iy, ix = y.astype(int), x.astype(int)
    for q in range(-1, 3):
        for p in range(-1, 3): np.add.at(a, (iy + q, ix + p), c * np.exp(-((iy + q - y) ** 2 + (ix + p - x) ** 2) / .3)[:, None])   # small round points
    return a
def sky_studio(panels=((-60, 45, 40, 6.), (70, 30, 30, 2.5), (180, 60, 50, 3.)), base=.02):
    """Dark photo studio. panels: (direction in degrees, height in degrees, width in degrees, brightness). Good for objects in close-up."""
    d = _dirs(); a = np.full(d.shape, base) * V(.9, .95, 1.1)
    for az, el, wd, p in panels:
        n = V(sin(radians(az)) * cos(radians(el)), sin(radians(el)), cos(radians(az)) * cos(radians(el))); x = unit(np.cross(V(0, 1, 0), n)); y = np.cross(n, x); q = np.maximum(d @ n, 1e-4); k = tan(radians(wd / 2)); e = np.maximum(np.abs(d @ x) / q / k, np.abs(d @ y) / q / (k * .6)); a = a + (p * (1 - smoothstep(.8, 1.05, e)) * (d @ n > 0))[..., None]
    return a
def sky_photo(name="DaySkyHDRI069A", kind='2K'):
    """Real sky from ambientcg.com (search there for HDRI), or the path of your own .hdr/.exr file."""
    from slangpy import Bitmap
    p = name if os.path.isfile(name) else str(next(x for x in sorted(ambientcg(name, kind).iterdir()) if x.suffix.lower() in ('.exr', '.hdr'))); a = np.array(Bitmap(p), dtype=np.float32)[..., :3]; a = np.minimum(a, np.percentile(a, 50) * 400)
    lo = a[len(a) // 2:].mean((0, 1)); 
    if lo.max() < a[:len(a) // 2].mean() * .02: a[len(a) // 2:] = a[len(a) // 2 - 4:len(a) // 2].mean((0, 1)) * .5
    return a

# ---------------------------------------------------------------- models
def read_model(path):
    from .geo import Mesh, join
    path = Path(path)
    if path.suffix.lower() == '.obj':
        P, U, N, k, i = [], [], [], {}, []
        for l in path.read_text(errors='ignore').splitlines():
            q = l.split()
            if not q: continue
            if q[0] == 'v': P.append([float(x) for x in q[1:4]])
            elif q[0] == 'vt': U.append([float(x) for x in q[1:3]])
            elif q[0] == 'vn': N.append([float(x) for x in q[1:4]])
            elif q[0] == 'f': f = [k.setdefault(x, len(k)) for x in q[1:]]; i += [(f[0], f[j], f[j + 1]) for j in range(1, len(f) - 1)]
        x = [[int(y) if y else 0 for y in (s + '//').split('/')[:3]] for s in k]; g = lambda A, j: A[j - 1 if j > 0 else j]
        return Mesh([g(P, a[0]) for a in x], [g(N, a[2]) for a in x] if N else None, [g(U, a[1]) for a in x] if U else None, None, None, i)
    raw = path.read_bytes(); glb = None
    if raw[:4] == b'glTF':
        n = struct.unpack('<I', raw[12:16])[0]; g = json.loads(raw[20:20 + n]); glb = raw[28 + n:]
    else: g = json.loads(raw)
    buf = [glb if 'uri' not in b else (path.parent / b['uri']).read_bytes() for b in g['buffers']]
    def acc(k):
        a = g['accessors'][k]; b = g['bufferViews'][a['bufferView']]; t = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}[a['componentType']]; n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]; o = b.get('byteOffset', 0) + a.get('byteOffset', 0); st = b.get('byteStride') or n * np.dtype(t).itemsize
        return np.ndarray((a['count'], n), '<' + t, buf[b['buffer']], o, (st, np.dtype(t).itemsize)).astype(np.int64 if t[0] != 'f' else float)
    out = []
    def walk(k, m):
        n = g['nodes'][k]
        if 'matrix' in n: m = m @ np.array(n['matrix']).reshape(4, 4).T
        else:
            x, y, z, w = n.get('rotation', (0, 0, 0, 1)); r = np.eye(4); r[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
            m = m @ T(*n.get('translation', (0, 0, 0))) @ r @ S(*n.get('scale', (1, 1, 1)))
        if 'mesh' in n:
            for p in g['meshes'][n['mesh']]['primitives']:
                a = p['attributes']; v = acc(a['POSITION']); i = acc(p['indices']).reshape(-1, 3) if 'indices' in p else np.arange(len(v)).reshape(-1, 3); out.append(Mesh(v, acc(a['NORMAL']) if 'NORMAL' in a else None, acc(a['TEXCOORD_0']) if 'TEXCOORD_0' in a else None, None, None, i).at(m))
        for c in n.get('children', ()): walk(c, m)
    for k in g['scenes'][g.get('scene', 0)]['nodes']: walk(k, np.eye(4))
    return join(out)
