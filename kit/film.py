"""From scene.py to pictures and film. Finished pictures are kept; only what really changed is computed again."""
import json, os, re, runpy, shutil, subprocess, sys, time, hashlib, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from . import VERSION
from .m import *
from .scene import Scene, Frame, LOOK
from .inbetween import fill, grain
QUALITY = dict(draft=(32, 16), normal=(96, 32), best=(256, 32))   # light paths per pixel, moments per picture (motion blur)
CALM = 50   # pixels (in a picture 1080 high) that a part may move from one rendered picture to the next
def ffmpeg():
    import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
def say(*a): print(*a, flush=True)

class Clip:
    def __init__(s, path):
        s.dir = Path(path).resolve(); f = s.dir if s.dir.suffix == '.py' else s.dir / 'scene.py'; s.dir = f.parent
        if not f.exists(): raise SystemExit(f'No scene found: {f}')
        g = s.g = runpy.run_path(str(f)); s.fps = g.get('FPS', 24); s.size = tuple(g.get('SIZE', (1920, 1080))); s.shutter = g.get('SHUTTER', .5); s.out = s.dir / 'out'; s.out.mkdir(exist_ok=True); s.shots = []; t = 0
        for n, d in g['SHOTS']:
            k = max(1, round(d * s.fps)); s.shots.append((n, t, k)); t += k
        s.total = t; s.dur = t / s.fps; s._scene = None; s._gpu = None; s._calm = {}; p = s.dir / 'changes.json'; s.change = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
        if len({n for n, _, _ in s.shots}) < len(s.shots): raise SystemExit('Two shots have the same name.')
    @property
    def scene(s):
        if s._scene is None: t = time.time(); s._scene = Scene(); s.g['build'](s._scene); s._scene.finish(); s.tb = time.time() - t
        return s._scene
    @property
    def gpu(s):
        if s._gpu is None:
            from .gpu import Gpu
            s._gpu = Gpu(); n, a, k = s.shots[0]; t = time.time(); s._gpu.load(s.scene, s.frame(n, 0)); say(f'{s._gpu.name} | {s._gpu.tris / 1e6:.2f} million triangles, {len(s._gpu.base)} pieces | built in {s.tb + time.time() - t:.1f} s')
        return s._gpu
    def frame(s, shot, i):
        """i: number of the picture inside the shot, may be a fraction."""
        n, a, k = next(q for q in s.shots if q[0] == shot); f = Frame(s.scene, n, int(i), i / s.fps, k / s.fps, (a + i) / s.fps); f.lk = dict(s.g.get('LOOK', {})); s.g['animate'](f)
        if f.cam is None: raise SystemExit(f'animate() sets no f.camera(...) in shot "{n}".')
        return f
    def look(s, f): return {**LOOK, **f.lk, **s.change.get('look', {}).get('all', {}), **s.change.get('look', {}).get(f.shot, {})}
    def calm(s, shot):
        """Pictures that --fast leaves out: every second one, but only where nothing moves far or spins. Moving the camera does no harm."""
        if shot not in s._calm: k = next(q[2] for q in s.shots if q[0] == shot); s._calm[shot] = {i for i in range(1, k - 1, 2) if travel(s.frame(shot, i - 1), s.frame(shot, i + 1), s.size[1], True) < CALM * s.size[1] / 1080}
        return s._calm[shot]
    def moments(s, shot, i, n, spp=0):
        """The picture at n moments while the shutter is open; more of them (at most one per light path) when something crosses the picture fast, otherwise its blur looks like a comb."""
        if spp > n: x = travel(s.frame(shot, i), s.frame(shot, i + s.shutter), s.size[1]); n = next((q for q in (spp // p for p in range(spp // n, 1, -1)) if q >= x / 2.5), min(spp, 128)) if x > 2.5 * n else n
        return [s.frame(shot, i + s.shutter * (k + .5) / n) for k in range(n)]
    def pick(s, names):
        """["a", "b"] or [] = all"""
        bad = [n for n in names if n not in [q[0] for q in s.shots]]
        if bad: raise SystemExit(f'No shot named {", ".join(bad)}. Shots: {", ".join(q[0] for q in s.shots)}')
        return [q for q in s.shots if not names or q[0] in names]
    # ---------------------------------------------------------------- preview
    def preview(s, names, height=540):
        w, h = s.size[0] * height // s.size[1] // 2 * 2, height // 2 * 2; g = s.gpu; t0 = time.time(); enc = Encoder(s.out / 'preview_silent.mp4', w, h, s.fps, 20, 'veryfast'); sheet = []; shots = s.pick(names); done = 0; N = sum(k for _, _, k in shots)
        for n, a, k in shots:
            for i in range(k):
                im = g.grade(g.picture([s.frame(n, i + .25)], w, h, 4, seed=a + i, clay=2, keep=0), LOOK, plain=True); enc.add(im); done += 1
                if i in marks(k): sheet.append((f'{n}  {i / s.fps:.1f}s', im))
            say(f'  preview {n}: {done}/{N} pictures, {time.time() - t0:.0f} s')
        enc.close(); save_sheet(sheet, s.out / 'preview.jpg'); s.join_sound(s.out / 'preview_silent.mp4', s.out / 'preview.mp4', shots if names else None); (s.out / 'preview_silent.mp4').unlink(); say(f'-> {s.out / "preview.mp4"}\n-> {s.out / "preview.jpg"} (3 pictures per shot)'); s.check()
    def check(s):
        """Mechanical faults a tired eye overlooks."""
        bad = []
        for n, a, k in s.shots:
            F = [s.frame(n, i) for i in range(k)]
            for p in s.scene.parts:
                x = np.array([f.where(p) for f in F if p not in f.hidden])
                if len(x) > 4: v = np.linalg.norm(np.diff(x, axis=0), axis=1); m = np.median(v) + 1e-9; j = int(v.argmax()); scale = np.linalg.norm(F[j].cam['m'][:3, 3] - x[j])
                if len(x) > 4 and v[j] > .12 * scale and v[j] > 6 * m: bad.append(f'{n} {j / s.fps:.2f}s: part "{p}" jumps {v[j]:.3f} m between two pictures (fine if it is meant to be that fast)')
            for f in (F[0], F[k // 2], F[-1]):
                c = f.cam['m'][:3, 3]
                for q in s.scene.items:
                    if q['part'] in f.hidden or q['mesh'] is None or len(q['at']) > 200: continue
                    for A in q['at']:
                        X = np.linalg.inv(f.m.get(q['part'], np.eye(4)) @ A); l = point(X, *c); m = q['mesh']; lo, hi = m.p.min(0), m.p.max(0)
                        if s.scene.mats[q['mat']]['type'] == 2 or not ((l > lo).all() and (l < hi).all()): continue
                        r = np.linalg.norm(m.p - l, axis=1); j = np.argpartition(r, min(8, len(r) - 1))[:8]
                        if r[j].min() < .1 * np.linalg.norm(hi - lo) and (((l - m.p[j]) * m.n[j]).sum(1) < 0).all(): bad.append(f'{n} {f.u:.1f}s: camera may be inside "{q["part"]}"'); break
        for q in s.scene.items:
            if q['glow'] and not all(q['part'] in s.frame(n, k / 2).hidden for n, _, k in s.shots) and not any(q['part'] in s.frame(n, k / 2).glows for n, _, k in s.shots): bad.append(f'glowing part "{q["part"]}" never gets f.glow(...), so it stays dark')
        say('Checks: ' + ('nothing suspicious' if not bad else '\n  ' + '\n  '.join(dict.fromkeys(bad)))); return bad
    # ---------------------------------------------------------------- single finished pictures
    def still(s, where, quality='normal', scale=1.):
        g = s.gpu; spp, ns = QUALITY[quality]; w, h = (int(x * scale) // 2 * 2 for x in s.size); sheet = []; d = s.out / 'stills'; d.mkdir(exist_ok=True)
        if not where: where = [f'{n}@{k * .5 / s.fps:.2f}' for n, _, k in s.shots]
        for q in where:
            n, _, u = q.partition('@'); _, a, k = s.pick([n])[0]; i = int(clamp(round(float(u or 0) * s.fps), 0, k - 1)); t = time.time(); f = s.moments(n, i, ns, spp); L = s.look(f[0]); c = s.change if any(x in s.change for x in ('materials', 'lights', 'sky')) else None
            im = g.picture(f, w, h, spp, seed=a + i, exposure=L['exposure'], change=mark(s, c)); im = im[1] if c else im; im = g.grade(im, L, a + i); p = d / f'{n}_{i / s.fps:05.2f}.png'; save(im, p); sheet.append((f'{n}  {i / s.fps:.2f}s', im)); say(f'-> {p}  ({time.time() - t:.1f} s){exposure_note(im)}')
        if len(sheet) > 1: save_sheet(sheet, s.out / 'stills.jpg', 2 if len(sheet) < 5 else 3); say(f'-> {s.out / "stills.jpg"} (all in one picture)')
    # ---------------------------------------------------------------- the real thing
    def key(s, shot, i, quality, extra=b''): return hashlib.sha1(b''.join(s.frame(shot, i + s.shutter * q).key() for q in (0., .5, 1.)) + repr((VERSION, QUALITY[quality], s.size, s.shutter)).encode() + s.scene.hash + extra).hexdigest()[:20]
    def file(s, shot, i, folder='frames'): return s.out / folder / shot / f'{i:04d}.npy'
    def todo(s, names, quality, folder='frames', extra=b'', fast=()):
        l = []; r = 0
        for n, a, k in s.pick(names):
            for i in range(k):
                if n in fast and i in s.calm(n): continue
                p = s.file(n, i, folder); q = p.with_suffix('.key'); key = s.key(n, i, quality, extra); r += 1
                if not (p.exists() and q.exists() and q.read_text() == key): l.append((n, i, a + i, key))
        return l, r
    @property
    def state(s):
        """How the film was rendered: quality, and the shots of which only every second picture exists"""
        p = s.out / 'render.json'; return json.loads(p.read_text()) if p.exists() else dict(quality='normal', fast=[])
    def render(s, names, quality='normal', fast=False):
        now = {q[0] for q in s.pick(names)}; f = sorted(set(s.state['fast']) - now | (now if fast else set())); (s.out / 'render.json').write_text(json.dumps(dict(quality=quality, fast=f)))
        l, n = s.todo(names, quality, fast=f); say(f'{n - len(l)} of {n} pictures are already finished, {len(l)} to do.' + (f' {sum(len(s.calm(q)) for q in now & set(f))} calm ones in between are drawn later by RIFE.' if fast else ''))
        if l: s._run(l, quality, 'frames', None)
        say('All pictures finished. Next: film')
    def _run(s, l, quality, folder, change):
        g = s.gpu; spp, ns = QUALITY[quality]; w, h = s.size; free = shutil.disk_usage(s.out).free
        if change: spp = max(24, spp // 4); ns = max(12, ns // 2)
        if free < len(l) * w * h * 6.2: raise SystemExit(f'Not enough disk space: {len(l) * w * h * 6.2 / 1e9:.0f} GB needed, {free / 1e9:.0f} GB free.')
        t0 = time.time(); hist = []; jobs = []; pool = ThreadPoolExecutor(1)
        for j, (n, i, a, key) in enumerate(l):
            t = time.time(); f = s.moments(n, i, ns, spp); ex = s.look(f[0])['exposure']; p = s.file(n, i, folder); p.parent.mkdir(parents=True, exist_ok=True)
            if change: o, m = g.picture(f, w, h, spp, seed=a, exposure=ex, change=change); e = max(1e-4, .002 / ex); im = np.load(s.file(n, i)).astype(np.float32); im = im * np.clip((m + e) / (o + e), 0, 6) + np.maximum(0, m - 6 * (o + e))
            else: im = g.picture(f, w, h, spp, seed=a, exposure=ex)
            jobs.append(pool.submit(store, p, im, key)); hist.append(time.time() - t)
            while len(jobs) > 3 or (jobs and (jobs[0].done() or j == len(l) - 1)): jobs.pop(0).result()   # writing runs beside the rendering, a slow disk holds up nothing
            if j in (0, 2) or j % 10 == 9 or j == len(l) - 1: m = float(np.mean(hist[-20:])); say(f'  {j + 1}/{len(l)}  {n} {i / s.fps:.2f}s  {m:.1f} s per picture, about {nice(m * (len(l) - j - 1))} left')
        say(f'  took {nice(time.time() - t0)}')
    def estimate(s, quality='normal'):
        """Measure one picture per shot -> seconds for the whole film."""
        g = s.gpu; spp, ns = QUALITY[quality]; T = H = 0; l = {(n, i) for n, i, _, _ in s.todo([], quality)[0]}
        for n, a, k in s.shots:
            m = sum((n, i) in l for i in range(k)); 
            if not m: continue
            r = [] 
            for z in range(2): t = time.time(); g.picture(s.moments(n, k // 2, ns), *s.size, spp, seed=a); r.append(time.time() - t)
            T += r[-1] * m; H += r[-1] * sum((n, i) in l and i not in s.calm(n) for i in range(k)); say(f'  {n}: {r[-1]:.1f} s per picture, {m} pictures left')
        say(f'Time left at quality {quality}: about {nice(T)}, with --fast about {nice(H)}'); return T
    # ---------------------------------------------------------------- cut, look, sound
    def film(s, name='film.mp4', crf=14):
        quality, fast = s.state['quality'], s.state['fast']; ch = s.change if any(x in s.change for x in ('materials', 'lights', 'sky')) else None; folder = 'frames'
        miss, n = s.todo([], quality, fast=fast)
        if miss: raise SystemExit(f'{len(miss)} of {n} pictures are missing or out of date (first: {miss[0][0]} {miss[0][1] / s.fps:.2f}s). Run render first.')
        if ch:
            x = json.dumps({k: ch.get(k) for k in ('materials', 'lights', 'sky')}, sort_keys=True).encode(); folder = 'changed'; l, _ = s.todo([], quality, folder, x, fast); ch = mark(s, ch)
            if l: say(f'Applying changes to {len(l)} finished pictures (no new render)'); s._run(l, quality, folder, ch)
        w, h = s.size; g = s.gpu; t = time.time(); e = Encoder(s.out / 'silent.mp4', w, h, s.fps, crf); sheet = []
        for n, a, k in s.shots:
            mid = s.between(n, k, folder) if n in fast else {}
            for i in range(k):
                L = s.look(s.frame(n, i)); im = grain(read(mid[i]), L, a + i) if i in mid else g.grade(np.load(s.file(n, i, folder)).astype(np.float32), L, a + i); e.add(im)
                if i in marks(k): sheet.append((f'{n}  {i / s.fps:.1f}s', im))
            say(f'  {n} done, {time.time() - t:.0f} s')
        shutil.rmtree(s.out / 'between', ignore_errors=True); e.close(); save_sheet(sheet, s.out / 'film.jpg'); s.join_sound(s.out / 'silent.mp4', s.out / name); (s.out / 'silent.mp4').unlink(); say(f'-> {s.out / name}\n-> {s.out / "film.jpg"} (3 pictures per shot)')
    def between(s, n, k, folder):
        """The pictures that were not rendered -> {number: file}. Made from the finished look, but before the grain."""
        d = s.out / 'between'; shutil.rmtree(d, ignore_errors=True); (d / 'in').mkdir(parents=True); q = range(0, k, 2)
        for i in q: save(s.gpu.grade(np.load(s.file(n, i, folder)).astype(np.float32), {**s.look(s.frame(n, i)), 'grain': 0.}, 0), d / 'in' / f'{i:06d}.png', compress_level=1)
        l = fill(d / 'in', d / 'out', len(q)); return {i: l[i] for i in s.calm(n)}
    def make_sound(s):
        from . import sound as S
        if not callable(s.g.get('sound')): return None   # a clip without sound(m) is silent
        m = S.Mix([(n, a / s.fps, k / s.fps) for n, a, k in s.shots], s.dur); s.g['sound'](m); x = m.finish(); r = s.out / 'raw.wav'
        with wave.open(str(r), 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(S.R); w.writeframes((x * 32000).astype('<i2').tobytes())
        p = s.out / 'sound.wav'; g = 0.
        for _ in range(4):   # bring to -14 LUFS, the level video platforms use
            subprocess.run([ffmpeg(), '-nostdin', '-y', '-loglevel', 'error', '-i', str(r), '-af', f'volume={g:.2f}dB,alimiter=limit=0.84:attack=3:release=80:level=false', '-ar', '48000', str(p)], check=True)
            t = subprocess.run([ffmpeg(), '-nostdin', '-hide_banner', '-i', str(p), '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True, errors='replace').stderr; l = float(re.findall(r'I:\s+(-?[\d.]+|-inf) LUFS', t)[-1].replace('-inf', '-70'))
            if abs(l + 14) < .3 or l < -60: break
            g += -14 - l
        r.unlink(); s.loudness(p); return p
    def loudness(s, p):
        """Claude cannot hear: loudness of every half second in dB, and the loudest moments"""
        with wave.open(str(p)) as w: R = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2).mean(1) / 32768
        db = lambda n: [20 * np.log10(np.sqrt((x[k:k + n] ** 2).mean()) + 1e-5) for k in range(0, max(1, len(x) - n // 2), n)]; a = db(R // 2); say('Loudness in dB, two values per second:')
        for n, i, k in s.shots: say(f'  {n}: ' + ' '.join(f'{v:.0f}' for v in a[round(2 * i / s.fps):round(2 * (i + k) / s.fps)]))
        b = np.array(db(R // 50)); c = np.array([v - np.median(b[max(0, j - 15):j + 15]) for j, v in enumerate(b)]); o = []
        for j in np.argsort(-c):
            if c[j] > 6 and all(abs(j - q) > 7 for q in o) and len(o) < 12: o.append(j)
        say('Clearly audible above the rest (s): ' + (', '.join(f'{j / 50:.2f}' for j in sorted(o)) or 'nothing, the background covers everything'))
    def join_sound(s, video, target, shots=None):
        w = s.make_sound(); c = [ffmpeg(), '-nostdin', '-y', '-loglevel', 'error', '-i', str(video)]
        if w and shots: a = shots[0][1] / s.fps; c += ['-ss', f'{a:.4f}', '-i', str(w)]
        elif w: c += ['-i', str(w)]
        if w: c += ['-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '256k', '-shortest']
        subprocess.run(c + ['-c:v', 'copy', '-movflags', '+faststart', str(target)], check=True)

def travel(f, g, height, still=False):
    """Longest way that a corner of a visible part covers between two moments, in pixels. still: without the movement of the camera"""
    far = 0.
    for q in f.scene.items:
        if q['part'] in f.hidden or q['part'] in g.hidden: continue
        a, b = f.m.get(q['part'], np.eye(4)), g.m.get(q['part'], np.eye(4)); at = q['at'][:: max(1, len(q['at']) // 60)]; P = []
        if q['dyn']: c, e = (np.c_[m.p, np.ones(len(m.p))][:: max(1, len(m.p) // 400)].T for m in (q['dyn'](f), q['dyn'](g)))
        else: lo, hi = q['mesh'].p.min(0), q['mesh'].p.max(0); c = e = np.array([[x, y, z, 1.] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]).T
        if c.shape != e.shape: return 1e9
        for m, k, c in ((a, f.cam, c), (b, f.cam if still else g.cam, e)):
            x = np.linalg.inv(k['m']) @ m @ (at @ c); z = np.maximum(-x[:, 2], 1e-3); u = x[:, :2] / z[:, None] / k['tan']; P.append((u, x[:, 2] < -.05))   # u: -1..1 from the lower to the upper edge
        ok = P[0][1] & P[1][1] & ((np.abs(P[0][0]).max(1) < 2) | (np.abs(P[1][0]).max(1) < 2))
        if ok.any(): far = max(far, float((np.linalg.norm(P[1][0] - P[0][0], axis=1) * ok).max()) * height / 2)
    return far

def store(p, im, key):
    """First the whole picture under another name, then its fingerprint: a power cut never leaves half a picture that counts as finished."""
    q = p.with_suffix('.tmp')
    with open(q, 'wb') as z: np.save(z, np.minimum(im, 6e4).astype(np.float16))
    os.replace(q, p); p.with_suffix('.key').write_text(key)
def mark(clip, ch):
    """changes.json -> what the renderer needs"""
    from .materials import color
    if not ch: return None
    for m in clip.scene.mats.values(): m.pop('changed', None)
    for n, v in ch.get('materials', {}).items():
        if n not in clip.scene.mats: raise SystemExit(f'changes.json: no material "{n}". Known: {", ".join(clip.scene.mats)}')
        clip.scene.mats[n]['changed'] = color(v['color'] if isinstance(v, dict) else v)
    g = clip.gpu; from .materials import pack; from .assets import texture_set; import numpy as np
    a = g.mats.to_numpy().view(np.float32).reshape(-1, 40).copy()
    for n, k in g.mat_id.items(): m = clip.scene.mats[n]; a[k, 28:31] = m.get('changed') or m['color']
    g.mats = g.buf(a, 160); return {**ch.get('lights', {}), **({'sky': ch['sky']} if 'sky' in ch else {}), '_': 1}
def read(p):
    from PIL import Image
    return np.asarray(Image.open(p).convert('RGB'), np.float32) / 255
def marks(k): return {min(k - 1, 2), k // 2, max(0, k - 3)}
def nice(t): t = int(t); return f'{t // 3600} h {t % 3600 // 60} min' if t >= 3600 else f'{t // 60} min {t % 60} s' if t >= 60 else f'{t} s'
def exposure_note(im):
    l = im @ np.array([.2126, .7152, .0722]); a, b, c = np.percentile(l, (5, 50, 99)); n = f'  dark {a:.2f} middle {b:.2f} bright {c:.2f}'
    if c < .35: n += '  !! nothing bright in the picture, probably too dark'
    if (l > .97).mean() > .06: n += '  !! large burnt-out area'
    if a > .25: n += '  !! no real black, looks foggy'
    return n
def u8(im): return (np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)
def save(im, p, **o):
    from PIL import Image
    Image.fromarray(u8(im)).save(p, **o)
def save_sheet(l, p, cols=3, width=1920):
    """Several pictures with their names in one file."""
    from PIL import Image, ImageDraw, ImageFont
    if not l: return
    w = width // cols; h = int(w * l[0][1].shape[0] / l[0][1].shape[1]); o = Image.new('RGB', (w * cols, h * -(-len(l) // cols))); d = ImageDraw.Draw(o); f = ImageFont.load_default(max(14, w // 32))
    for k, (n, im) in enumerate(l): x, y = k % cols * w, k // cols * h; o.paste(Image.fromarray(u8(im)).resize((w, h), Image.LANCZOS), (x, y)); d.text((x + 8, y + 6), n, font=f, fill='white', stroke_width=2, stroke_fill='black')
    o.save(p, quality=92)
class Encoder:
    def __init__(s, p, w, h, fps, crf=17, preset='slow'):
        s.p = subprocess.Popen([ffmpeg(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', f'{w}x{h}', '-r', str(fps), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', preset, '-crf', str(crf), '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', str(p)], stdin=subprocess.PIPE)
    def add(s, im): s.p.stdin.write((np.clip(im, 0, 1) * 65535 + .5).astype('<u2').tobytes())
    def close(s):
        s.p.stdin.close()
        if s.p.wait(): raise RuntimeError('ffmpeg could not write the video')
