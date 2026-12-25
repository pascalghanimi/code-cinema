"""Materials. Colours: "#8a1a10" as in any colour picker, or (r, g, b) as linear light 0..1.

Shared options of all solid materials
  size      typical size of the object in metres; sets how fine rust, chips and stains are (a robot .3, a watch .03, a ship 30)
  wear      0..2  paint gone at the edges       dirt   0..1.5  grime in corners and patches
  scratches 0..1  fine scratches                 spots  0..1    uneven colour and shine (0 = factory new, looks like plastic)
  stain     0..1  rust, verdigris, water marks   bump   0..2    rough surface
  layer     snow(.6) / dust(.4) / moss(.5) / sand(.5): lies on everything that faces up
  tex       "Metal049A" = a scanned CC0 texture from ambientcg.com, downloaded once; repeat = tiles per metre"""
import numpy as np

def color(c):
    if isinstance(c, str):
        c = c.lstrip('#'); v = np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)]) / 255.; return tuple(np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4))
    return tuple(float(x) for x in c)

SOLID, GLASS, CLEAR, GLOW, DECAL, DUST, THIN = range(7)
def make(type=SOLID, color_=(.5, .5, .5), rough=.5, metal=0., f0=.04, repeat=1., wear=0., dirt=0., scratches=0., spots=.6, bump=.2, size=.3, layer=None, under=(.36, .35, .34), under_metal=.9,
         stain_color=(.16, .065, .028), stain=0., ior=1.5, frost=0., freq=1., pattern=0., tex=None, text=None):
    return dict(type=type, color=color(color_), rough=rough, metal=metal, f0=f0, repeat=repeat, wear=wear, dirt=dirt, scratches=scratches, spots=spots, bump=bump, size=size, layer=layer or (0., (1, 1, 1), .8, .5),
                under=color(under), under_metal=under_metal, stain_color=color(stain_color), stain=stain, ior=ior, frost=frost, freq=freq, pattern=pattern, tex=tex, text=text)

# ---- what can lie on top: (amount 0..1, colour, roughness, how sharp the border is 0..1)
def snow(amount=.6): return (amount, (.86, .90, .95), .7, .7)
def dust(amount=.4, c="#8d8375"): return (amount, color(c), .95, .0)
def moss(amount=.5, c="#3f5a1e"): return (amount, color(c), .95, .6)
def sand(amount=.5, c="#b89a6a"): return (amount, color(c), .9, .5)
def ash(amount=.5): return (amount, (.12, .118, .115), .95, .2)

# ---- solid
def paint(c, rough=.36, wear=.9, dirt=.7, stain=.25, **k):
    """Painted metal: chips at the edges, bare metal and rust below."""
    return make(SOLID, c, rough, 0., wear=wear, dirt=dirt, stain=stain, scratches=k.pop('scratches', .4), **k)
def enamel(c, **k): return paint(c, **{**dict(rough=.12, wear=.35, dirt=.25, stain=.05, scratches=.2, spots=.25, bump=.02), **k})
METALS = dict(steel=((.50, .49, .47), .32, (.16, .075, .035)), iron=((.20, .195, .19), .52, (.15, .065, .03)), brass=((.78, .52, .22), .27, (.07, .085, .05)), copper=((.80, .40, .25), .28, (.08, .20, .16)),
              gold=((.92, .62, .24), .20, (.30, .16, .05)), silver=((.80, .79, .76), .20, (.05, .045, .04)), aluminium=((.72, .73, .74), .36, (.35, .35, .35)), chrome=((.62, .63, .64), .07, (.16, .075, .035)), bronze=((.44, .27, .14), .38, (.07, .13, .10)), gunmetal=((.13, .135, .15), .36, (.10, .05, .028)))
def metal(kind="steel", rough=None, wear=.8, dirt=.7, stain=.3, scratches=.5, **k):
    """steel iron brass copper gold silver aluminium chrome bronze gunmetal"""
    c, r, s = METALS[kind]; return make(SOLID, k.pop('c', c), r if rough is None else rough, 1., wear=wear, dirt=dirt, stain=stain, scratches=scratches, under=tuple(min(1, x * 1.25 + .04) for x in c), stain_color=k.pop('stain_color', s), **k)
def rubber(c="#1b1c1f", **k): return make(SOLID, c, **{**dict(rough=.6, dirt=.5, spots=.5, bump=.4), **k})
def plastic(c, **k): return make(SOLID, c, **{**dict(rough=.32, dirt=.2, spots=.25, bump=.05, scratches=.3), **k})
def wood(c="#7a5233", **k): return make(SOLID, c, **{**dict(rough=.5, dirt=.5, spots=.7, bump=.3, tex=k.pop('tex', 'Wood066'), repeat=1.5), **k})
def stone(c="#77736c", **k): return make(SOLID, c, **{**dict(rough=.85, dirt=.8, spots=1., bump=1., stain=.2, stain_color=(.09, .08, .06), size=1.), **k})
def concrete(c="#8b8984", **k): return stone(c, **{**dict(bump=.5, spots=.8), **k})
def ceramic(c="#e8e2d6", **k): return make(SOLID, c, **{**dict(rough=.1, dirt=.3, spots=.2, bump=.0, f0=.05), **k})
def snow_ground(**k): return make(SOLID, (.86, .90, .95), **{**dict(rough=.7, spots=.15, bump=.8, size=.4, f0=.03), **k})
def earth(c="#4a3a2a", **k): return make(SOLID, c, **{**dict(rough=.95, spots=1., bump=1.4, dirt=.4, size=.5), **k})
def matte(c, rough=.8, **k): return make(SOLID, c, rough, **{**dict(spots=.4, bump=.2), **k})
def scan(tex, tint=(1, 1, 1), repeat=1., **k):
    """Surface straight from a scanned texture: scan("Rock035", repeat=.7)"""
    return make(SOLID, tint, **{**dict(rough=.9, spots=.3, bump=.1, tex=tex, repeat=repeat, size=1.), **k})

# ---- light passes through
def glass(tint=(.97, .98, .98), frost=.0, scratches=.15, **k):
    """Thin pane or lamp glass. Give the mesh a single wall; for solid glass use clear()."""
    return make(GLASS, tint, .02, frost=frost, scratches=scratches, **k)
def clear(ior=1.5, absorb=(.6, .25, .3), frost=0., bump=0., **k):
    """Solid transparent body: lens, bottle, ice, gem. absorb = colour lost per metre (small objects need large numbers, 10-200). The mesh must be closed."""
    return make(CLEAR, (1, 1, 1), .02, ior=ior, stain_color=absorb, frost=frost, bump=bump, **k)
def ice(**k): return clear(1.31, (5.5, 2., .9), **{**dict(frost=.55, bump=.8), **k})
def water(absorb=(1.2, .35, .22), waves=.25, freq=2.5, **k):
    """Water surface as a closed box with its top at the water line. Moves by itself. Ripples only, no splashes."""
    return clear(1.33, absorb, bump=waves, freq=freq, pattern=1., **k)
def thin(c, through=.45, rough=.7, **k):
    """Leaf, paper, lamp shade, sail, wing: part of the light shines through."""
    return make(THIN, c, rough, ior=through, **k)

# ---- light and signs
def glow(c="#ffb060", core=False):
    """Glowing part. Brightness comes from f.glow(part, power) in animate(). core=True: bright centre, soft rim."""
    return make(GLOW, c, .25, pattern=1. if core else 0.)
def decal(text, c="#d8d0bc", wear=.6, font=None, **k):
    """Printed or stencilled text for geo.sign(text, height). wear rubs it off."""
    return make(DECAL, c, .55, wear=wear, text=(text, font), **k)
def flake(c=(.92, .94, .97)):
    """For particles: snow, ash, dust, sparks that catch the light."""
    return make(DUST, c, 1.)

def pack(m, textures):
    """-> 40 floats for the shader. textures: list of files, filled on the way."""
    def tid(v): 
        if v is None: return -1
        if v not in textures: textures.append(v)
        return textures.index(v)
    t = [-1] * 4
    if m['tex']:
        from .assets import texture_set
        t = [tid(x) for x in texture_set(m['tex'])]
    if m['text']: t[0] = tid(('text',) + tuple(m['text']))
    la = m['layer']; a = np.zeros(40, np.float32); c2 = m.get('changed') or m['color']
    a[0:4] = *m['color'], m['type']; a[4:8] = m['rough'], m['metal'], m['f0'], m['repeat']; a[8:12] = m['wear'], m['dirt'], m['scratches'], m['spots']; a[12:16] = m['bump'], .3 / m['size'], la[0], la[2]
    a[16:20] = *la[1], la[3]; a[20:24] = *m['under'], m['under_metal']; a[24:28] = *m['stain_color'], m['stain']; a[28:32] = *c2, 0; a[32:36] = np.array(t, np.int32).view(np.float32); a[36:40] = m['ior'], m['frost'], m['freq'], m['pattern']; return a
