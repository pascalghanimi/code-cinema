"""Graphics card: builds the scene for the ray tracing cores, traces light, removes noise, applies the film look."""
import ctypes, os, sys, platform
from pathlib import Path
import numpy as np
import slangpy as spy
from .m import *
from . import materials as M
from .geo import sphere
KIT = Path(__file__).resolve().parent; HOME = Path(os.environ.get('CINEMA_HOME') or KIT.parent); TOOLS = HOME / 'tools'
BU, TU = spy.BufferUsage, spy.TextureUsage
RO = BU.shader_resource | BU.copy_destination | BU.copy_source

class NoCard(Exception): pass
def pick_card():
    want = (os.environ.get('CINEMA_GPU') or '').lower(); a = spy.Device.enumerate_adapters(spy.DeviceType.vulkan)
    if want: a = [x for x in a if want in x.name.lower()]
    else: a = sorted((x for x in a if 'llvmpipe' not in x.name.lower() and 'basic render' not in x.name.lower()), key=lambda x: {0x10de: 0, 0x1002: 1, 0x8086: 2}.get(x.vendor_id, 3))
    if not a: raise NoCard('No graphics card with Vulkan found. Update the graphics driver from the website of the maker (NVIDIA, AMD, Intel) and try again.')
    return a

class Gpu:
    def __init__(s):
        err = []
        for a in pick_card():
            try: d = spy.Device(type=spy.DeviceType.vulkan, adapter_luid=a.luid, enable_hot_reload=False, enable_rhi_validation=False, module_cache_path=HOME / 'tools' / 'shader-cache', shader_cache_path=HOME / 'tools' / 'shader-cache')
            except Exception as e: err.append(f'{a.name}: {e}'); continue
            if d.has_feature(spy.Feature.ray_query) and d.has_feature(spy.Feature.acceleration_structure): s.d = d; s.name = a.name; break
            err.append(f'{a.name}: no ray tracing'); d.close()
        else: raise NoCard('This graphics card cannot do hardware ray tracing (' + '; '.join(err) + '). Needed: NVIDIA RTX, AMD RX 6000 or newer, or Intel Arc.')
        s.cpu = 'llvmpipe' in s.name.lower(); s.kern = {}; s.rows = 0; s.smp = s.d.create_sampler(address_u=spy.TextureAddressingMode.wrap, address_v=spy.TextureAddressingMode.wrap); s.smpE = s.d.create_sampler(address_u=spy.TextureAddressingMode.wrap, address_v=spy.TextureAddressingMode.clamp_to_edge); s.smpC = s.d.create_sampler(address_u=spy.TextureAddressingMode.clamp_to_edge, address_v=spy.TextureAddressingMode.clamp_to_edge)
        s.scene = None; s.size = None; s.den = None; s.gsize = None
    def buf(s, data, stride, usage=RO):
        data = np.ascontiguousarray(data); return s.d.create_buffer(size=max(data.nbytes, stride), struct_size=stride, usage=usage, data=data if data.nbytes else None)
    def kernel(s, file, entry, **defs):
        k = (file, entry, tuple(defs.items()))
        if k not in s.kern: q = s.d.create_slang_session(compiler_options={'include_paths': [KIT], 'defines': {a: str(b) for a, b in defs.items()}}); s.kern[k] = s.d.create_compute_kernel(q.load_program(file, [entry]))
        return s.kern[k]
    def texture(s, img, srgb):
        h, w = img.shape[:2]; f = spy.Format.rgba32_float if img.dtype != np.uint8 else spy.Format.rgba8_unorm_srgb if srgb else spy.Format.rgba8_unorm; n = int(np.log2(max(w, h))) + 1; t = s.d.create_texture(format=f, width=w, height=h, mip_count=n, usage=TU.shader_resource | TU.copy_destination)
        for l in range(n):
            t.copy_from_numpy(np.ascontiguousarray(img), mip=l); a = img.astype(np.float32); h, w = a.shape[:2]
            if h > 1: a = (a[0:h // 2 * 2:2] + a[1:h // 2 * 2:2]) / 2
            if w > 1: a = (a[:, 0:w // 2 * 2:2] + a[:, 1:w // 2 * 2:2]) / 2
            img = (a + .5).astype(np.uint8) if img.dtype == np.uint8 else a
        return t
    # ---------------------------------------------------------------- scene
    def blas(s, vo, nv, io, ni, reuse=None):
        t = spy.AccelerationStructureBuildInputTriangles({'vertex_buffers': [spy.BufferOffsetPair(s.vb, vo * 4)], 'vertex_format': spy.Format.rgb32_float, 'vertex_count': nv, 'vertex_stride': 40, 'index_buffer': spy.BufferOffsetPair(s.ib, io * 4), 'index_format': spy.IndexFormat.uint32, 'index_count': ni, 'flags': spy.AccelerationStructureGeometryFlags.opaque})
        return s.accel(t, spy.AccelerationStructureKind.bottom_level, reuse)
    def accel(s, inp, kind, reuse=None, enc=None):
        d = spy.AccelerationStructureBuildDesc({'inputs': [inp], 'flags': spy.AccelerationStructureBuildFlags.prefer_fast_trace}); z = s.d.get_acceleration_structure_sizes(d)
        if reuse and reuse[1] >= z.acceleration_structure_size: a, n = reuse
        else: n = z.acceleration_structure_size * (5 if reuse is not None or enc else 4) // 4; a = s.d.create_acceleration_structure(kind=kind, size=n)
        if not getattr(s, 'scr', None) or s.scr.size < z.scratch_size: s.scr = s.d.create_buffer(size=z.scratch_size * 5 // 4 + 1024, usage=BU.unordered_access)
        e = enc or s.d.create_command_encoder(); e.build_acceleration_structure(d, a, None, spy.BufferOffsetPair(s.scr)); 
        if not enc: s.d.submit_command_buffer(e.finish())
        return a, n
    def load(s, sc, f0):
        """Scene -> card. f0: any Frame, to get a first version of shapes that change."""
        s.scene = sc; V_, I_, s.geo = [], [], []; vo = io = 0; seen = {}; s.mat_id = {n: k for k, n in enumerate(sc.mats)}; tex = []
        ball = dict(mesh=sphere(1, 7), dyn=None); s.balls = []
        for q in sc.items + [ball]:
            m = q['mesh'] if not q['dyn'] else q['dyn'](f0); k = id(m)
            if k in seen: s.geo.append(seen[k]); continue
            nv, ni = len(m.p), m.i.size; cv, ci = (nv * 3 // 2, ni * 3 // 2) if q['dyn'] else (nv, ni); a = np.zeros((cv, 10), np.float32); a[:nv] = verts(m); b = np.zeros(ci, np.uint32); b[:ni] = m.i.ravel(); V_.append(a.ravel()); I_.append(b); g = dict(vo=vo, nv=nv, io=io, ni=ni, cv=cv, ci=ci, dyn=q['dyn']); vo += cv * 10; io += ci; s.geo.append(g)
            if not q['dyn']: seen[k] = g
        s.tris = sum(g['ni'] for g in {id(g): g for g in s.geo}.values()) // 3; U = RO | BU.acceleration_structure_build_input; s.vb = s.buf(np.concatenate(V_), 4, U); s.ib = s.buf(np.concatenate(I_), 4, U)
        for g in s.geo:
            if 'as' not in g: g['as'] = s.blas(g['vo'], g['nv'], g['io'], g['ni']); g['h'] = handle(g['as'][0])
        s.d.wait(); s.mats = s.buf(np.concatenate([M.pack(m, tex) for m in sc.mats.values()]), 160)
        from .assets import load_image
        s.tx = [s.texture(*load_image(t)) for t in tex]; s.tx += [s.texture(np.full((1, 1, 4), 255, np.uint8), False)] * (max(8, -(-len(s.tx) // 8) * 8) - len(s.tx))
        s.env = s.texture(np.concatenate([sc.env, np.ones(sc.env.shape[:2] + (1,), np.float32)], 2).astype(np.float32), False)
        P = list(sc.parts); s.glow_id = {q['part']: 0 for q in sc.items if q['glow']}; s.glow_id = {p: k for k, p in enumerate(s.glow_id)}
        if len(s.glow_id) > 64: raise ValueError('more than 64 glowing parts')
        rows, loc, part, ids, msk, hnd = [], [], [], [], [], []
        for k, q in enumerate(sc.items):
            g = s.geo[k]; t = sc.mats[q['mat']]['type']; mask = 4 if not q['camera'] else 2 if (t in (M.GLASS, M.CLEAR, M.GLOW, M.DUST, M.DECAL) or not q['shadow']) else 1
            for j, a in enumerate(q['at']): loc.append(a); part.append(P.index(q['part'])); ids.append(len(rows)); msk.append(mask); hnd.append(g['h']); rows.append((g['vo'], g['io'], s.mat_id[q['mat']], _h(k * 131 + j, 5), float(np.abs(np.linalg.det(a[:3, :3])) ** (1 / 3)), s.glow_id.get(q['part'], 0)))
        s.loc, s.part, s.P = np.array(loc), np.array(part), P; g = s.geo[-1]; s.first_ball = len(rows); s.pm = list(sc.mats)
        for m in s.pm: rows.append((g['vo'], g['io'], s.mat_id[m], 0., 1., 0))   # one entry per material for particles
        a = np.zeros(len(rows), np.dtype([('vo', 'u4'), ('io', 'u4'), ('mat', 'u4'), ('seed', 'f4'), ('scale', 'f4'), ('glow', 'i4'), ('p', 'u4', 2)])); 
        for k, r in enumerate(rows):
            for n, v in zip(('vo', 'io', 'mat', 'seed', 'scale', 'glow'), r): a[n][k] = v
        s.rows_np = a; s.inst = s.buf(a.view(np.uint8), 32); s.tl = None; s.ibuf = None
        base = np.zeros(len(ids), INST); base['id'] = np.array(ids, np.uint32); base['flags'] = 1 << 24; base['h'] = hnd; s.base = base; s.msk = np.array(msk, np.uint32)
    def instances(s, f):
        M_ = np.array([f.m.get(p, np.eye(4)) for p in s.P]); x = M_[s.part] @ s.loc; a = s.base.copy(); a['m'] = x[:, :3, :]; hid = np.array([p in f.hidden for p in s.P])[s.part]; a['id'] |= np.where(hid, 0, s.msk).astype(np.uint32) << np.uint32(24); a = a[~hid]
        for n, p, r, mat in f.parts:
            ok = r > 0; p, r = p[ok], r[ok]; b = np.zeros(len(p), INST); c = cos(1.); q = np.float32([[c, 0, sin(1.)], [0, 1, 0], [-sin(1.), 0, c]]) * np.float32([1, 1, .6]); b['m'][:, :, :3] = q[None] * r[:, None, None]; b['m'][:, :, 3] = p; b['id'] = (s.first_ball + s.pm.index(mat)) | (2 << 24); b['flags'] = 1 << 24; b['h'] = s.geo[-1]['h']; a = np.concatenate([a, b])
        return a
    # ---------------------------------------------------------------- one picture
    def params(s, f, w, h, spp, first, seed, clay, ex, chg):
        a = np.zeros((152, 4), np.float32); c = f.cam; m = c['m']; a[0] = *m[:3, 3], 0. if clay == 2 else c['ap']; a[1] = *m[:3, 0], c['tan']; a[2] = *m[:3, 1], c['focus']; a[3] = *m[:3, 2], f.t; fog = f._fog or (0., 3., 0., .15, .8, 1.1, 45.)
        sk = np.array(f._sky[2]) * f._sky[0]; a[4] = spp, first, 0, 0 if clay else fog[0]; a[5] = *(sk if not clay else (.55,) * 3), f._sky[1]; a[6] = w, h, fog[1], fog[2]; a[7] = fog[5], fog[4], fog[6], fog[3]; a[8] = 1. if clay else 0., 0, seed, 1. / max(.05, ex)
        c2 = chg or {}; a[9, :3] = a[5, :3] * np.array(M.color(c2.get('sky', {}).get('color', (1, 1, 1)))) * c2.get('sky', {}).get('power', 1.)
        for k, p in enumerate(f._puffs[:4]):
            if not clay: a[12 + 2 * k] = *p[0], p[2]; a[13 + 2 * k] = *p[1], p[3]
        L = []; swap = lambda n, col, base: (np.array(M.color(c2[n]['color'])) * lum(col * base) / max(1e-6, lum(M.color(c2[n]['color']))) if 'color' in c2.get(n, {}) else col * base) * c2.get(n, {}).get('power', 1.)
        for q in s.scene.items:
            if not q['glow'] or q['part'] in f.hidden or q['part'] not in f.glows: continue
            g = f.glows[q['part']]; k = s.glow_id[q['part']]; g = np.minimum(g, 25.) if clay else g; col = np.array(s.scene.mats[q['mat']]['color']); n = swap(q['part'], g, col); a[24 + k, :3] = g; a[88 + k, :3] = n / np.maximum(col, 1e-4); s.new_glow = True
            for A in q['at']:
                X = f.m.get(q['part'], np.eye(4)) @ A; z = np.abs(np.linalg.det(X[:3, :3])) ** (1 / 3)
                for p, r, ar, d in q['bulbs']:
                    if len(L) < 250 and g.max() > 0: L.append((*point(X, *p), r * z, *(unit(X[:3, :3] @ d) if d is not None else (0, 0, 1)), 1., *(g * col * ar * z * z), 4. if d is None else 5., *(n * ar * z * z), 0.))
        for n, p, r, d, fo, I, k in f.lamps:
            if clay: I = I * .35
            L.append((*p, r, *(d if d is not None else (0, 0, 1)), fo, *I, k, *swap(n, I, np.ones(3)), 0.))
        if clay: L.append((0, 0, 0, .06, *unit(m[:3, 0] * -.6 + V(0, 1.1, 0) + m[:3, 2] * .7), 0, 1.5, 1.45, 1.35, 2., 0, 0, 0, 0))
        a[4, 2] = len(L); return a, np.array(L or [(0,) * 16], np.float32)
    def trace(s, frames, w, h, spp, seed=0, clay=0, exposure=1., change=None, tell=None):
        """frames: the same picture at several moments while the shutter is open -> colour, surface colour, normal as (h, w, 3)."""
        d = s.d; n = w * h
        if s.size != (w, h): s.size = (w, h); U = BU.unordered_access | RO; s.out = [d.create_buffer(size=n * 16, struct_size=16, usage=U) for _ in range(3)]
        e = d.create_command_encoder(); [e.clear_buffer(b) for b in s.out]; d.submit_command_buffer(e.finish())
        k = s.kernel('pt.slang', 'render', NTEX=len(s.tx), VAR=1 if change else 0); per = max(1, round(spp / len(frames))); q = max(1, min(per, 2 if s.cpu else 8)); rows = h; timer = 0
        for j, f in enumerate(frames):
            for g in s.geo:
                if g['dyn'] and (len(frames) <= 8 or j % (len(frames) // 8) == 0):
                    m = g['dyn'](f)
                    if len(m.p) > g['cv'] or m.i.size > g['ci']: raise ValueError('a deforming shape grew by more than half since its first moment; keep the number of triangles steady')
                    e = d.create_command_encoder(); e.upload_buffer_data(s.vb, g['vo'] * 4, verts(m).ravel()); e.upload_buffer_data(s.ib, g['io'] * 4, m.i.astype(np.uint32).ravel()); d.submit_command_buffer(e.finish()); d.wait(); g['as'] = s.blas(g['vo'], len(m.p), g['io'], m.i.size, g['as']); g['h'] = handle(g['as'][0]); s.redo_handles()
            I = s.instances(f)
            if s.ibuf is None or s.ibuf.size < I.nbytes: s.ibuf = d.create_buffer(size=I.nbytes * 5 // 4 + 6400, usage=BU.acceleration_structure_build_input | BU.copy_destination)
            e = d.create_command_encoder(); e.upload_buffer_data(s.ibuf, 0, I.view(np.uint8)); s.tl = s.accel(spy.AccelerationStructureBuildInputInstances({'instance_buffer': spy.BufferOffsetPair(s.ibuf), 'instance_stride': 64, 'instance_count': len(I)}), spy.AccelerationStructureKind.top_level, s.tl or None, e); d.submit_command_buffer(e.finish())
            done = 0
            while done < per:
                c = min(q, per - done); a, L = s.params(f, w, h, c, j * per + done, seed, clay, exposure, change); lb = s.buf(L, 64); y = 0
                while y < h:   # short portions keep Windows responsive (it kills programs that block the card for 2 s)
                    r = min(s.rows or 64, h - y); a[8, 1] = y; t = spy.Timer(); fb = s.buf(a, 16)
                    k.dispatch(spy.uint3(w, r, 1), vars={'tlas': s.tl[0], 'V': s.vb, 'Ix': s.ib, 'insts': s.inst, 'mats': s.mats, 'fd': fb, 'lights': lb, 'acc': s.out[0], 'aAlb': s.out[1], 'aNrm': s.out[2], 'env': s.env, 'smp': s.smp, 'smpE': s.smpE, 'tx': s.tx}); d.wait(); t = t.elapsed_s(); y += r
                    if y > 0 or not s.rows: s.rows = int(clamp((r * clamp(.3 / max(t, 1e-3), .3, 4)) // 8 * 8, 8, 4320))
                done += c
            if tell: tell((j + 1) / len(frames))
        o = [b.to_numpy().view(np.float32).reshape(h, w, 4) for b in s.out]; return [a[..., :3] / np.maximum(a[..., 3:], 1) for a in o]
    def redo_handles(s):
        k = 0
        for j, q in enumerate(s.scene.items): n = len(q['at']); s.base['h'][k:k + n] = s.geo[j]['h']; k += n
    def picture(s, frames, w, h, spp, keep=.04, **k):
        """Finished picture in linear light (h, w, 3)."""
        c, a, n = s.trace(frames, w, h, spp, **k)
        if k.get('change'):
            f = lambda x: s.denoise(x, np.minimum(a, 1), None); return f(c), f(n)
        o = s.denoise(c, np.minimum(a, 1), n); return np.maximum(0, o * (1 - keep) + np.minimum(c, o * 3 + .05) * keep)
    def denoise(s, c, a, n):
        if s.den is None: s.den = Denoiser(cpu=s.cpu)
        return s.den(c, a, n)
    # ---------------------------------------------------------------- film look
    def grade(s, img, look, frame=0, plain=False):
        """linear light -> picture (h, w, 3) float 0..1"""
        h, w = img.shape[:2]; d = s.d; g = (w, h)
        if s.gsize != g:
            s.gsize = g; s.lv = []; a, b = w, h
            for _ in range(7): s.lv.append(d.create_texture(format=spy.Format.rgba16_float, width=a, height=b, usage=TU.shader_resource | TU.unordered_access)); a, b = max(1, a // 2), max(1, b // 2)
            s.gi = d.create_buffer(size=w * h * 16, struct_size=16, usage=RO); s.go = d.create_buffer(size=w * h * 16, struct_size=16, usage=RO | BU.unordered_access)
        L = look; p = np.zeros((8, 4), np.float32); p[0] = w, h, frame % 997, 7; p[1] = L['exposure'], L['contrast'], L['saturation'], L['warmth']; p[2] = L['bloom'], L['halation'], L['vignette'], L['grain']; p[3] = L['black'], L['bars'], L['fade'], L['sharpen']; p[4, :3] = L['shadows']; p[5, :3] = L['highlights']; p[6, 0] = plain; gp = s.buf(p, 16)
        x = np.zeros((h, w, 4), np.float32); x[..., :3] = img; s.gi.copy_from_numpy(x); base = {'gp': gp, 'smpE': s.smpC}
        s.kernel('grade.slang', 'load').dispatch(spy.uint3(w, h, 1), vars={'gp': gp, 'gIn': s.gi, 'dst': s.lv[0]}); k = s.kernel('grade.slang', 'down')
        for a, b in zip(s.lv, s.lv[1:]): k.dispatch(spy.uint3(b.width, b.height, 1), vars={'src': a, 'dst': b, 'smpE': s.smpC})
        s.kernel('grade.slang', 'grade').dispatch(spy.uint3(w, h, 1), vars={**base, 'gIn': s.gi, 'gOut': s.go, 'lv': s.lv}); return s.go.to_numpy().view(np.float32).reshape(h, w, 4)[..., :3]

INST = np.dtype([('m', 'f4', (3, 4)), ('id', 'u4'), ('flags', 'u4'), ('h', 'u8')])
def lum(c): return float(c[0] * .2126 + c[1] * .7152 + c[2] * .0722)
def _h(i, s): return rnd(i, s)
def verts(m): return np.concatenate([m.p, m.n, m.uv, m.e[:, None], m.c[:, None]], 1).astype(np.float32)
def handle(a): return int(np.frombuffer(spy.AccelerationStructureInstanceDesc({'acceleration_structure': a.handle}).to_numpy().tobytes()[56:], np.uint64)[0])

# ---------------------------------------------------------------- Intel Open Image Denoise
OIDN = '2.5.1'
def oidn_lib():
    n = {'Windows': 'bin/OpenImageDenoise.dll', 'Linux': 'lib/libOpenImageDenoise.so', 'Darwin': 'lib/libOpenImageDenoise.dylib'}[platform.system()]
    return next(iter(sorted((TOOLS / 'oidn').glob('*/' + n))), None)
class Denoiser:
    def __init__(s, cpu=False):
        p = oidn_lib()
        if not p: raise RuntimeError('The denoiser is missing. Run: uv run cinema.py setup')
        if os.name == 'nt': os.add_dll_directory(str(p.parent))
        s.l = l = ctypes.CDLL(str(p)); vp, st = ctypes.c_void_p, ctypes.c_size_t
        for n, r, a in (('NewDevice', vp, [ctypes.c_int]), ('CommitDevice', None, [vp]), ('GetDeviceError', ctypes.c_int, [vp, ctypes.POINTER(ctypes.c_char_p)]), ('GetDeviceInt', ctypes.c_int, [vp, ctypes.c_char_p]), ('NewBuffer', vp, [vp, st]), ('WriteBuffer', None, [vp, st, st, vp]), ('ReadBuffer', None, [vp, st, st, vp]), ('NewFilter', vp, [vp, ctypes.c_char_p]), ('SetFilterImage', None, [vp, ctypes.c_char_p, vp, ctypes.c_int, st, st, st, st, st]), ('SetFilterBool', None, [vp, ctypes.c_char_p, ctypes.c_bool]), ('SetFilterInt', None, [vp, ctypes.c_char_p, ctypes.c_int]), ('UnsetFilterImage', None, [vp, ctypes.c_char_p]), ('CommitFilter', None, [vp]), ('ExecuteFilter', None, [vp]), ('ReleaseBuffer', None, [vp]), ('ReleaseFilter', None, [vp])):
            f = getattr(l, 'oidn' + n); f.restype = r; f.argtypes = a
        for kind in ((1,) if cpu else (0, 1)):   # 0 = fastest available, 1 = processor
            s.dev = l.oidnNewDevice(kind); l.oidnCommitDevice(s.dev)
            if not s.error(): break
        s.kind = {1: 'processor', 2: 'SYCL', 3: 'CUDA', 4: 'HIP', 5: 'Metal'}.get(l.oidnGetDeviceInt(s.dev, b'type'), '?'); s.size = None
    def error(s): m = ctypes.c_char_p(); return m.value.decode() if s.l.oidnGetDeviceError(s.dev, ctypes.byref(m)) and m.value else ''
    def __call__(s, c, a, n):
        h, w = c.shape[:2]; l = s.l; z = w * h * 12
        if s.size != (w, h):
            if s.size: [l.oidnReleaseBuffer(b) for b in s.b]; [l.oidnReleaseFilter(f) for f in s.f]
            s.size = (w, h); s.b = [l.oidnNewBuffer(s.dev, z) for _ in range(4)]; s.f = []; im = lambda f, name, b: l.oidnSetFilterImage(f, name, s.b[b], 3, w, h, 0, 0, 0)
            for name, b in ((b'albedo', 1), (b'normal', 2)): f = l.oidnNewFilter(s.dev, b'RT'); im(f, name, b); im(f, b'output', b); l.oidnCommitFilter(f); s.f.append(f)
            for k in (1, 0):
                f = l.oidnNewFilter(s.dev, b'RT'); im(f, b'color', 0); im(f, b'albedo', 1)
                if k: im(f, b'normal', 2)
                im(f, b'output', 3); l.oidnSetFilterBool(f, b'hdr', True); l.oidnSetFilterBool(f, b'cleanAux', bool(k)); l.oidnCommitFilter(f); s.f.append(f)
        for b, x in zip(s.b, (c, a, n)):
            if x is not None: x = np.ascontiguousarray(x, np.float32); l.oidnWriteBuffer(b, 0, z, x.ctypes.data)
        for f in (s.f[:3] if n is not None else s.f[3:]): l.oidnExecuteFilter(f)
        o = np.empty((h, w, 3), np.float32); l.oidnReadBuffer(s.b[3], 0, z, o.ctypes.data); e = s.error()
        if e: raise RuntimeError('Denoiser: ' + e)
        return o
