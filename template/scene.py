"""TITLE: one sentence about what happens."""
from kit import *

SHOTS = [("first", 3.0), ("second", 3.0)]     # name, seconds. The film is these shots, one after the other.
LOOK = dict(exposure=1.0)                     # film look for all shots; f.look(...) changes it per shot

def build(s):
    """Called once. Sky, materials, shapes. Everything that moves on its own gets its own part name."""
    s.sky(sky_gradient("#22365c", "#8fa3bd", clouds=.4))
    s.material("ground", stone(size=2.)); s.material("body", paint("#8a2a18")); s.material("lamp", glow("#ffb060", core=True))
    s.add("world", ground(-6, 6, -8, 4, .04, lambda x, z: .10 * fbm(np.stack([x, 0 * x, z], -1) * .8, 5)), "ground")
    s.add("hero", box(.5, .5, .5, .03), "body")
    s.add("hero_lamp", sphere(.07), "lamp")

def animate(f):
    """Called for every moment. f.shot = name, f.u = seconds in this shot, f.k = 0..1 through this shot."""
    f.sky(.3); f.sun(2.5, (-1, .8, .5)); f.fog(.02)
    hero = f.move("hero", T(0, .27, 0) @ RY(30 * ease(0, 2, f.u))); f.move("hero_lamp", hero @ T(0, .1, .26)); f.glow("hero_lamp", 40)
    if f.shot == "first": f.camera(mix(V(1.6, .6, 2.2), V(1.3, .7, 1.8), f.k), (0, .35, 0), lens=40, shake=1)
    if f.shot == "second": f.camera((.5, .6, 1.1), (0, .4, 0), lens=70, focus=f.where("hero_lamp"), fstop=4, shake=1)

def sound(m):
    """snd holds the sound makers, see references/sound.md"""
    m.add(snd.wind(m.dur), 0, .2); m.add(snd.click(), m.at("second", .1), .3)
