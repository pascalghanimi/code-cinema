"""Firefly: a wind-up brass beetle finds its light again and wakes the others on the shelf.
One unit = 10 cm. Small heroes are easier to light and focus when they are modelled about half a unit to one unit big."""
from kit import *

SHOTS = [("key", 2.6), ("light", 3.4), ("shelf", 4.6)]          # name, seconds
LOOK = dict(exposure=1.25, contrast=1.05)
OTHERS = [(-1.05, -.62, 40), (-.62, 1.25, 128), (.62, 1.62, -122), (-1.35, 2.15, 112), (.02, 2.65, 150), (1.65, 2.75, -128)]   # x, z, turned by
WARM, MOON = "#ffa850", "#9fc0ff"
H = .30                                                          # height of the body above the table

# ---------------------------------------------------------------- shapes
def belly(z, r=.17): return r * sqrt(max(0., 1 - ((z + .30) / .30) ** 2)) ** .8
def shell(side):
    """Half a wing cover: a thin wall turned around the body, with a wire along the cut."""
    z = np.linspace(-.585, -.02, 22); outer = [(belly(q, .195) + .012, q) for q in z]; inner = [(max(.002, belly(q, .195) + .002), q) for q in z[::-1]]
    a0, a1 = (-12, 88) if side > 0 else (92, 192); m = lathe(outer + inner + outer[:1], 40, .002, a0, a1); rim = []
    for a in (a0, a1): c, s = cos(radians(a)), sin(radians(a)); rim.append(sweep([(c * (belly(q, .195) + .007), s * (belly(q, .195) + .007), q) for q in z], .0075, 8))
    return m, join(rim)
def beetle_parts(s, b):
    """All parts of one beetle; b is the beginning of the part names."""
    p = lambda n: f'{b}{n}'
    # chest and lamp house
    s.add(p('body'), lathe([(0, -.05), (.125, -.05), (.165, -.01), (.172, .06), (.15, .15), (.09, .20), (0, .205)], 56, .008), 'brass')
    s.add(p('body'), ring(rivet(.009), 18, .1735).at(T(0, 0, .03)) + ring(rivet(.007), 12, .135).at(T(0, 0, .175)), 'steel')
    s.add(p('body'), tube(.182, .150, -.075, -.045, 56, .005), 'steel')
    s.add(p('body'), lathe([(.150, -.06), (.164, -.16), (.158, -.34), (.12, -.48), (.05, -.565), (0, -.575)][::-1], 48), 'glass')
    s.add(p('body'), join([sweep([(cos(radians(a)) * (belly(q) + .004), sin(radians(a)) * (belly(q) + .004), q) for q in np.linspace(-.585, -.07, 18)], .0055, 8) for a in (200, 235, 270, 305, 340)]), 'brass')
    s.add(p('body'), cyl(.045, -.12, -.05, 24, .004) + cyl(.02, -.20, -.12, 16, .003), 'gun')
    s.add(p('lamp'), coil(.036, .0065, -.40, -.20, 7), 'filament')
    s.add(p('body'), sweep([(0, 0, -.16), (.0, -.05, -.22), (0, -.055, -.36), (0, 0, -.42), (0, .036, -.40)], .004, 8), 'steel')
    # winding key on the back
    s.add(p('key'), cyl(.030, -.02, .035, 24, .004) + cyl(.011, 0, .13, 16, .002) + join([torus(.036, .0095, 32, 12).at(T(x, 0, .165) @ RX(90)) for x in (-.040, .040)]) + box(.05, .017, .03, .004).at(T(0, 0, .135)), 'brass')
    # head with two lens eyes
    s.add(p('head'), sphere(.105, 48).at(S(1.1, .92, 1)), 'enamel'); s.add(p('head'), tube(.075, .05, -.115, -.085, 32, .004), 'gun')
    for x in (-1, 1):
        e = T(.052 * x, .022, .070) @ RY(24 * x) @ RX(-8)
        s.add(p('head'), tube(.046, .034, 0, .045, 36, .004), 'brass', e); s.add(p('head'), cyl(.035, 0, .012, 24), 'gun', e); s.add(p('head'), sphere(.036, 32, 25, 90).at(S(1, 1, .6)), 'glass', e @ T(0, 0, .024)); s.add(p('eyes'), sphere(.017, 20), 'eye', e @ T(0, 0, .022))
    for x in (-1, 1):
        s.add(p('feeler%+d' % x), coil(.008, .0028, 0, .09, 9, 8) + sweep([(0, 0, .08), (0, .004, .14), (0, .02, .21), (0, .05, .27)], .0035, 8), 'brass'); s.add(p('feeler%+d' % x), sphere(.013, 20).at(T(0, .05, .272)), 'copper')
        m, r = shell(x); s.add(p('wing%+d' % x), m, 'enamel'); s.add(p('wing%+d' % x), r, 'brass'); s.add(p('wing%+d' % x), cyl(.018, -.02, .02, 20, .003).at(T(x * .075, .185, -.035) @ RY(90)), 'steel')
        for k in range(3):
            q = p(f'leg{x:+d}{k}'); s.add(q + 'a', join([lathe([(0, 0), (.013, 0), (.018, .10), (.011, .20), (0, .20)], 16).at(RX(90)), sphere(.020, 20)]), 'gun')
            s.add(q + 'b', join([lathe([(0, 0), (.012, 0), (.014, .07), (.006, .25), (0, .25)], 16).at(RX(90)), sphere(.016, 20), sphere(.011, 16).at(T(0, -.25, 0)), box(.02, .012, .05, .003).at(T(0, -.255, .018))]), 'brass')

def build(s):
    s.sky(sky_studio(panels=((-70, 35, 50, 5.), (150, 50, 40, 1.5)), base=.14))
    s.material('brass', metal('brass', size=.35, stain=.35)); s.material('steel', metal('steel', size=.3)); s.material('gun', metal('gunmetal', size=.3, wear=1.2)); s.material('copper', metal('copper', size=.2))
    s.material('enamel', enamel('#0d4a44', size=.5, wear=1.1, stain=.1, scratches=.5)); s.material('glass', glass(frost=.25, scratches=.3)); s.material('filament', glow(WARM)); s.material('eye', glow('#ffb45e', core=True))
    s.material('table', wood('#5a3d28', repeat=.55, rough=.42, layer=dust(.28), size=1.)); s.material('wall', stone('#3b3a3c', size=2.)); s.material('iron', metal('iron', size=.5, layer=dust(.35))); s.material('dustybrass', metal('brass', size=.5, stain=.6, layer=dust(.45))); s.material('mote', flake((.9, .85, .75)))
    s.add('world', box(16, .2, 16, .03), 'table', T(0, -.1, 0)); s.add('world', box(16, 7, .2), 'wall', [T(0, 3, -6), T(0, 3, 6.5), T(-5, 3, 0) @ RY(90)])
    # clockwork left lying around
    for k, (x, z, r, n, m) in enumerate(((-.62, .32, .20, 22, 'dustybrass'), (.72, -.28, .27, 30, 'iron'), (-1.5, -.9, .34, 36, 'dustybrass'), (.35, -1.35, .22, 24, 'iron'), (1.35, -1.25, .30, 28, 'dustybrass'), (-.75, -1.9, .4, 40, 'iron'), (-.15, .78, .17, 20, 'dustybrass'), (1.25, .95, .26, 28, 'iron'), (-1.9, 1.35, .3, 30, 'dustybrass'), (.85, 2.5, .24, 26, 'iron'))):
        g = gear(n, r, .045, hole=r * .16, bevel=0) + tube(r * .30, r * .16, -.045, .045, 32, .005) + ring(cyl(r * .10, -.024, .024, 20), 5, r * .58); s.add('world', g, m, T(x, .0235 + .022 * (k % 2), z) @ RX(-90 + 4 * (k % 2)) @ RZ(17 * k))
    s.add('world', gear(26, .33, .05, hole=.05, bevel=0) + tube(.1, .05, -.06, .06, 32, .005), 'dustybrass', [T(-2.1, .31, -.9) @ RY(65) @ RX(-14), T(-.7, .31, 3.35) @ RY(170) @ RX(-12)])
    s.add('world', coil(.10, .012, 0, .42, 9), 'iron', T(1.05, .11, .10) @ RY(62)); s.add('world', bolt(.05) + cyl(.026, -.22, 0, 20, .003), 'iron', [T(-1.05, .05, .25) @ RY(30) @ RX(8), T(.30, .05, -.72) @ RY(-70), T(1.6, .05, -.5) @ RY(140)])
    for b in range(len(OTHERS) + 1): beetle_parts(s, 'abcdefgh'[b])

# ---------------------------------------------------------------- movement
def pose(f, b, place, wind=0., open_=0., lamp=0., eyes=0., nod=0., turn=0., lift=0.):
    """One beetle. The feet stay where they are, the body moves, the legs follow."""
    body = place @ T(0, H + lift, 0) @ RX(-3 - 4 * open_); f.move(b + 'body', body); f.move(b + 'lamp', body); f.move(b + 'key', body @ T(0, .165, .055) @ RX(-90 - 6) @ RZ(wind))
    head = body @ T(0, .02, .285) @ RY(turn) @ RX(nod); f.move(b + 'head', head); f.move(b + 'eyes', head)
    for x in (-1, 1):
        f.move(f'{b}feeler{x:+d}', head @ T(.035 * x, .085, .035) @ RY(20 * x) @ RX(-48 + 5 * wobble(f.t, ord(b) + x, 2.2) - 12 * open_)); h = V(x * .05, .15, -.03); f.move(f'{b}wing{x:+d}', body @ T(*h) @ RY(-x * 46 * open_) @ RX(30 * open_) @ RZ(-x * 14 * open_) @ T(*-h))
        for k in range(3):
            z = (.12, .0, -.10)[k]; hip = point(body, x * .13, -.06, z); foot = point(place, x * (.36, .42, .37)[k], .012, (.33, -.02, -.40)[k]); knee = ik(hip, foot, .20, .25, (x * .5, 1, 0)); f.move(f'{b}leg{x:+d}{k}a', between(hip, knee)); f.move(f'{b}leg{x:+d}{k}b', between(knee, foot, direction(place, x * .8, 0, .5)))
    f.glow(b + 'lamp', 95 * lamp, None); f.glow(b + 'eyes', 26 * eyes)

def steps(u, start, rate, size):
    """Turn in clicks, like a ratchet."""
    n = max(0., (u - start) * rate); return size * (floor(n) + snap(0, .55, n - floor(n)))

def animate(f):
    a = np.eye(4); u = f.u; f.sky(.34, tint=MOON); f.light('window', (-3.2, 3.4, .6), 26, MOON, .6, aim=(0, 0, -.6), focus=3); f.light('fill', (3.0, 1.6, 3.2), 9, MOON, 1.); f.fog(.10, height=2., noise=.9, reach=9)
    f.particles('dust', *drift(f.t, 1100, (-1.6, 0, -2.2), (1.6, 1.8, 1.4), (.02, -.012, .01), .05, .0016), 'mote')
    if f.shot == 'key':
        w = steps(u, .55, 4.2, 38); pose(f, 'a', a, wind=w, nod=14, eyes=0, lift=-.012)
        for b, (x, z, r) in zip('bcdefgh', OTHERS): pose(f, b, T(x, 0, z) @ RY(r), nod=17, lift=-.02)
        k = ease(-.3, 2.9, u); f.camera(mix(V(.66, .82, .74), V(.52, .72, .60), k), mix(V(0, .50, .0), V(0, .53, .04), k), lens=70, focus=(0, .56, .06), fstop=5.6, shake=.5); f.look(exposure=2.6)
    if f.shot == 'light':
        w = steps(u, -.2, 4.2, 38) if u < 1.0 else steps(1.0, -.2, 4.2, 38); on = ease_in(.75, .95, u) * (flicker(u, 4) if u < 1.45 else 1.) * mix(.55, 1., ease(1.4, 2.2, u)); o = .13 * snap(.35, .75, u) + .87 * ease(1.25, 2.15, u)
        pose(f, 'a', a, wind=w, open_=o, lamp=on, eyes=ease(1.55, 1.75, u) * (1 - pulse(2.45, 2.5, 2.54, 2.62, u)), nod=14 - 30 * ease(1.6, 2.5, u), turn=44 * ease(2.2, 2.9, u), lift=-.012 + .035 * ease(1.5, 2.3, u))
        for b, (x, z, r) in zip('bcdefgh', OTHERS): pose(f, b, T(x, 0, z) @ RY(r), nod=17, lift=-.02)
        k = ease(-.4, 3.8, u); f.camera(mix(V(1.62, .40, .86), V(1.40, .47, .86), k), mix(V(0, .38, -.14), V(0, .41, -.12), k), lens=52, focus=f.where('ahead', .05, 0, .05), fstop=8, shake=.5); f.look(exposure=mix(2.1, 1.5, ease(.8, 2., u)))
    if f.shot == 'shelf':
        pose(f, 'a', a, open_=1., lamp=1., eyes=1 - pulse(3.55, 3.6, 3.64, 3.72, u), nod=-14 + 6 * ease(.5, 1.2, u), turn=20 - 44 * ease(.2, .9, u) + 52 * ease(1.5, 2.3, u) - 24 * ease(3.0, 3.6, u), lift=.023)
        for j, (b, (x, z, r)) in enumerate(zip('bcdefgh', OTHERS)):
            t = .75 + .40 * j; on = ease_in(t, t + .15, u) * (flicker(u, j + 11) if u < t + .55 else 1.); o = ease(t + .4, t + 1.2, u); pose(f, b, T(x, 0, z) @ RY(r), open_=.85 * o, lamp=on, eyes=ease(t + .6, t + .8, u), nod=17 - 28 * ease(t + .6, t + 1.4, u), lift=-.02 + .04 * o)
        k = ease(-.5, 5., u); f.camera(mix(V(.72, .56, -1.12), V(1.10, .98, -1.72), k), mix(V(-.16, .32, .55), V(-.02, .22, .95), k), lens=35, focus=mix(1.25, 3.1, ease(.5, 1.6, u)), fstop=5.6, shake=.5); f.look(exposure=1.35)

# ---------------------------------------------------------------- sound
def sound(m):
    a = snd; m.hall = 1.6; m.add(a.room(m.dur), 0, .10, room=0); m.add(a.clock(m.dur, 96), 0, .035, -.6, .5); K = m.at('key', .55)
    for k in range(9): m.add(a.click(1750 + 60 * (k % 3)), K + k / 4.2, .34 * (1 if k < 8 else .6), .1, .3); m.add(a.scrape(.12, 900, 4200, 40, k), K + k / 4.2 + .03, .05, .1)
    L = m.at('light'); m.add(a.click(900, .15), L + .36, .3, 0, .3); m.add(a.servo(.9, 210, 330), L + 1.25, .16, 0, .3); m.add(a.power_up(.7, 80, 300), L + .78, .12, 0, .3); m.add(a.hum(m.dur - L - .8, 100) * a.env(m.dur - L - .8, .5, .8), L + .8, .05, 0, .1)
    for t in (.78, .97, 1.12, 1.3): m.add(a.click(3200, .05), L + t, .14, 0, .4)
    m.add(a.servo(.7, 300, 380), L + 1.65, .09); m.add(a.click(2900), L + 2.48, .12); S_ = m.at('shelf')
    for j, (x, z, r) in enumerate(OTHERS): t = S_ + .75 + .40 * j; m.add(a.click(3000 + 130 * j, .05), t, .16, x / 2.5, .6); m.add(a.power_up(.5, 90, 320 + 30 * j), t + .05, .07, x / 2.5, .5); m.add(a.servo(.7, 200 + 20 * j, 300 + 25 * j), t + .4, .07, x / 2.5, .5)
    for t, n, g in ((.6, 74, .5), (1.65, 77, .5)): m.add(a.music_box(n), t, .10 * g, 0, .8)
    for t, n in ((.95, 69), (1.6, 74), (2.1, 77), (2.6, 81)): m.add(a.music_box(n), L + t, .15, 0, .8)
    m.add(a.pad((50, 57, 62), 3.4, 1.4, 1.4), L + .9, .22, 0, .5); m.add(a.pad((46, 53, 58, 65), 2.4, .6, .9), S_, .30, 0, .5); m.add(a.pad((50, 57, 62, 66, 69), 2.9, .6, 1.2, 8), S_ + 1.8, .36, 0, .5)
    for j, n in enumerate((74, 77, 81, 84, 86, 89)): m.add(a.music_box(n), S_ + .77 + .40 * j, .17, -.4 + .2 * j, .8)
    m.add(a.bell(93, 2.), S_ + 3.6, .07, 0, .9)
