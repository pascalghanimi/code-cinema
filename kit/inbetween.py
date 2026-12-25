"""In-between pictures: render every second one, let RIFE (a small neural network, MIT licence) draw the ones in between.
It is fetched once from the official release. The archive has 431 MB, so only the few files that are needed are read out of it (about 15 MB)."""
import hashlib, io, os, platform, subprocess, urllib.request, zipfile
import numpy as np
from .gpu import TOOLS
BASE = 'https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-'
NET = {'rife-v4.6/flownet.bin': 'f334ed2260149ce0188a6dcf049844e8b0cdd912e01cbcfb63553157d2508958'}
UNIX = {'rife-v4.6/flownet.param': '724569596bcd1e7b9fa50455c604777ebed99746d2ef40aa86e31b5725f1053c', 'LICENSE': 'a73beab18143600af0b10c6050a953ec233775ce31c2bf3373a794db535329fd'}
FILES = {'Windows': ('windows', 'rife-ncnn-vulkan.exe', {**NET, 'rife-ncnn-vulkan.exe': '4b970319db2814c82b15fceed8193151560a676a9eb63f20d4877be77b98f44f', 'vcomp140.dll': '54fe6b087528b33c2969143d811eb62f1bd49071d37de9db0745fc079764d698', 'rife-v4.6/flownet.param': '28df14d57a225725ee5386f52eba422488450d37c9f40800ed4f62e8ba846692', 'LICENSE': 'de18cbedb0c3b0d1eeb9ccac3988cdf69c21fa89039cd97dd8846cb68f661f81'}),
         'Linux': ('ubuntu', 'rife-ncnn-vulkan', {**NET, **UNIX, 'rife-ncnn-vulkan': '5c256556195216ddfca103073b0fd37e33e154c8aa40666775fcae8d6a6580b4'}),
         'Darwin': ('macos', 'rife-ncnn-vulkan', {**NET, **UNIX, 'rife-ncnn-vulkan': 'd11429c72f0cddfb170fd131ee9373dc5329a5729c4382c0acfd40092e5ed19a'})}

class Remote(io.RawIOBase):
    """A file on a server that is read piece by piece."""
    def __init__(s, url): r = s.ask(url, method='HEAD'); s.url, s.n, s.p = r.url, int(r.headers['Content-Length']), 0
    def ask(s, url, method='GET', **h): return urllib.request.urlopen(urllib.request.Request(url, method=method, headers={'User-Agent': 'code-cinema/1.0', **h}), timeout=120)
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.p
    def seek(s, o, w=0): s.p = (0, s.p, s.n)[w] + o; return s.p
    def readinto(s, b):
        k = min(len(b), s.n - s.p)
        if k <= 0: return 0
        r = s.ask(s.url, Range=f'bytes={s.p}-{s.p + k - 1}')
        if r.status != 206: raise OSError('the server does not send parts of the file')
        d = r.read(); b[:len(d)] = d; s.p += len(d); return len(d)

def program():
    """-> path of the program, fetched and checked when it is missing"""
    if platform.system() not in FILES: raise SystemExit('No in-between program for this system. Render without --fast.')
    o, exe, want = FILES[platform.system()]; d = TOOLS / 'rife'
    if all((d / n).exists() for n in want): return d / exe
    print(f'  download RIFE (MIT, about 15 MB): {BASE}{o}.zip', flush=True)
    try:
        z = zipfile.ZipFile(io.BufferedReader(Remote(BASE + o + '.zip'), 1 << 20)); got = {n: z.read(f'rife-ncnn-vulkan-20221029-{o}/{n}') for n in want}
    except Exception as e: raise SystemExit(f'RIFE could not be downloaded ({e}). Check the internet connection, or render without --fast.')
    for n, sha in want.items():
        if hashlib.sha256(got[n]).hexdigest() != sha: raise SystemExit(f'The downloaded file {n} is not the expected one (checksum differs). Nothing was installed. Render without --fast.')
    for n, b in got.items(): p = d / n; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
    os.chmod(d / exe, 0o755); return d / exe
def fill(src, dst, n):
    """n pictures in the folder src -> 2n pictures in dst: 1st, between 1st and 2nd, 2nd, ... (sorted by name)"""
    exe = program(); dst.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(exe), '-i', str(src), '-o', str(dst), '-m', str(exe.parent / 'rife-v4.6'), '-n', str(2 * n), '-f', '%06d.png'] + (['-g', '-1'] if 'llvmpipe' in os.environ.get('CINEMA_GPU', '') else []), capture_output=True, text=True, errors='replace'); l = sorted(dst.glob('*.png'))
    if len(l) != 2 * n: raise SystemExit(f'RIFE stopped ({r.returncode}): {(r.stderr or "")[-400:]}\nRender this film without --fast; the finished pictures are kept.')
    return l
def grain(im, L, seed):
    """The same grain as grade.slang puts on the other pictures"""
    r = np.random.default_rng(seed); h, w = im.shape[:2]; q = r.random((h + 2, w + 2), np.float32) - .5; l = np.clip(im @ np.float32([.2126, .7152, .0722]), 0, 1) / max(L['fade'], 1e-3); l = np.minimum(l, 1)
    g = q[1:-1, 1:-1] * .55 + (q[1:-1, :-2] + q[1:-1, 2:] + q[:-2, 1:-1] + q[2:, 1:-1]) * .22; a = L['grain'] * (.05 * np.sqrt(l) * (1.15 - l) + .006) * L['fade']
    o = im + (g * a)[..., None] + (r.random((h, w, 3), np.float32) - .5) * (a * .25)[..., None]
    if L['bars'] > 0: y = np.abs((np.arange(h) + .5) / h - .5) > .5 * (w / h) / L['bars']; o[y] = 0
    return np.clip(o, 0, 1)
