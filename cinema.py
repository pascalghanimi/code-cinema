"""code-cinema: short cinema clips from code, on your own graphics card.
  uv run cinema.py setup                      install what is missing, test the card, render the test picture
  uv run cinema.py new NAME                   start a clip in clips/NAME
  uv run cinema.py preview NAME [SHOT ...]    fast moving preview in grey  -> out/preview.mp4, preview.jpg
  uv run cinema.py still NAME [SHOT@SEC ...]  finished single pictures     -> out/stills/   (--quality draft|normal|best, --scale 0.5)
  uv run cinema.py time NAME                  how long will the whole film take on this card
  uv run cinema.py render NAME [SHOT ...]     all pictures; can be stopped and continued (--quality, --fast: saves about a third)
  uv run cinema.py film NAME                  changes + film look + cut + sound -> out/film.mp4
  uv run cinema.py sound NAME                 only the sound -> out/sound.wav
  uv run cinema.py check NAME                 look for mechanical faults"""
import argparse, json, os, sys, time, platform, shutil, hashlib, zipfile, tarfile, io
from pathlib import Path
HOME = Path(__file__).resolve().parent; os.environ.setdefault('CINEMA_HOME', str(HOME)); sys.path.insert(0, str(HOME))
if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace'); sys.stderr.reconfigure(encoding='utf-8', errors='replace')

OIDN_FILES = {('Windows', 'AMD64'): ('x64.windows.zip', 'f11f91bc072a5e3a564515724cb72ab8fcfbc445c84a84c197ff9b16cc01396f'), ('Linux', 'x86_64'): ('x86_64.linux.tar.gz', '743c3e2aff8c220d5d70fe6cb970fb3d36f2702d2693c61d1d148e404cf37cd6'), ('Darwin', 'arm64'): ('arm64.macos.tar.gz', '98e0aca8e7ab69e9f4f0191582a500fd8b0d9085d68662f18ab6469e934a6efd')}
def clip_path(n):
    for p in (Path(n), HOME / 'clips' / n, HOME / 'examples' / n):
        if (p / 'scene.py').exists() or (p.suffix == '.py' and p.exists()): return p
    sys.exit(f'No clip "{n}". Existing: ' + ', '.join(sorted(x.parent.name for x in HOME.glob('clips/*/scene.py'))) + ' | examples: ' + ', '.join(sorted(x.parent.name for x in HOME.glob('examples/*/scene.py'))))
def setup(a):
    from kit.gpu import oidn_lib, TOOLS, OIDN, Gpu, NoCard
    from kit.assets import fetch
    if not oidn_lib():
        k = (platform.system(), platform.machine())
        if k not in OIDN_FILES: sys.exit(f'No ready-made denoiser for {k}. Get one from https://github.com/RenderKit/oidn/releases and unpack it into {TOOLS / "oidn"}')
        n, sha = OIDN_FILES[k]; d = fetch(f'https://github.com/RenderKit/oidn/releases/download/v{OIDN}/oidn-{OIDN}.{n}', 'Intel Open Image Denoise (Apache 2.0)')
        if sha and hashlib.sha256(d).hexdigest() != sha: sys.exit('The downloaded denoiser is not the expected file (checksum differs). Nothing was installed.')
        t = TOOLS / 'oidn'; t.mkdir(parents=True, exist_ok=True)
        if n.endswith('.zip'): zipfile.ZipFile(io.BytesIO(d)).extractall(t)
        else: tarfile.open(fileobj=io.BytesIO(d)).extractall(t, filter='tar')
    print('Denoiser: ok', flush=True)
    try: g = Gpu()
    except NoCard as e: sys.exit(f'STOP: {e}')
    print(f'Graphics card: {g.name}, ray tracing ok', flush=True); g.d.close()
    from kit.film import Clip
    t = time.time(); c = Clip(HOME / 'examples' / 'firefly'); c.still(['light@2.2'], 'normal'); t1 = time.time() - t; T = c.estimate('normal'); f = shutil.disk_usage(HOME).free / 1e9
    print(f'First test picture after {t1:.0f} s. The example film ({c.dur:.0f} s long) would take about {T / 60:.0f} min on this card. Free disk space: {f:.0f} GB (a 15 s film needs about 5 GB while you work on it).\nREADY'); (TOOLS / 'ready.json').write_text(json.dumps(dict(card=c.gpu.name, example_minutes=round(T / 60, 1))))
def main():
    p = argparse.ArgumentParser(prog='cinema.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('command', choices='setup new preview still time render film sound check'.split()); p.add_argument('name', nargs='?'); p.add_argument('shots', nargs='*'); p.add_argument('--quality', default='normal', choices=('draft', 'normal', 'best')); p.add_argument('--scale', type=float, default=1.); p.add_argument('--height', type=int, default=540); p.add_argument('--fast', action='store_true', help='let RIFE draw every second picture where the movement is calm: saves about a third of the time'); a = p.parse_args()
    if a.command == 'setup': return setup(a)
    if not a.name: sys.exit('Which clip? For example: uv run cinema.py preview firefly')
    if a.command == 'new':
        d = HOME / 'clips' / a.name
        if d.exists(): sys.exit(f'{d} exists already.')
        shutil.copytree(HOME / 'template', d); print(f'-> {d / "scene.py"}'); return
    from kit.film import Clip
    from kit.gpu import NoCard
    c = Clip(clip_path(a.name))
    try:
        if a.command == 'preview': c.preview(a.shots, a.height)
        elif a.command == 'still': c.still(a.shots, a.quality, a.scale)
        elif a.command == 'time': c.estimate(a.quality)
        elif a.command == 'render': c.render(a.shots, a.quality, a.fast)
        elif a.command == 'film': c.film()
        elif a.command == 'sound': print('->', c.make_sound())
        elif a.command == 'check': c.check()
    except NoCard as e: sys.exit(f'STOP: {e}')
if __name__ == '__main__': main()
