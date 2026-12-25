# Making it look like film

## Materials
`paint("#8a2a18")` `enamel()` `metal("steel iron brass copper gold silver aluminium chrome bronze gunmetal")` `rubber() plastic(c) wood(c) stone(c) concrete() ceramic() earth() snow_ground() matte(c)` · `scan("Rock035", repeat=.7)` scanned surface from ambientcg.com (browse there, use the name) · `glass()` thin wall, `clear(ior, absorb)` solid lens or gem, `ice()`, `water()` · `thin(c)` leaf, paper, lamp shade · `glow(c, core=True)` · `decal("TEXT 07")` · `flake()`.
Options of all solid ones: `size` (size of the object in units, decides how fine the wear is; wrong size is the most common mistake), `wear`, `dirt`, `scratches`, `spots`, `stain`, `bump`, `rough`, `layer=snow(.6) dust(.4) moss() sand() ash()`, `tex="Metal049A"`, `repeat` (tiles per unit).
- Three to five materials for the hero: one main colour, one second colour, one bare metal, one dark, one light source.
- New and clean looks fake. Old looks real: wear .8-1.2, dirt .7, stain .2-.5. Large flat boxes seen from close need less (wear .2-.3), otherwise the edges look torn.
- Real blacks are not black (#1b1c1f), real whites not white (#e8e2d6).

## Light
1. **One idea:** where does the light come from, and why? Moon through a window, lamp in the hand, door that opens.
2. **Key from the side or from behind**, never from the camera. Shape comes from shadow.
3. **Warm against cold:** lamp #ffa850, moon and sky #9fc0ff. Tint the cold side once: a blue sky picture with a blue tint and a blue moon multiplies to ink.
4. The rest dark but not empty: a weak large `f.light(..., radius=1)` on the shadow side with a tenth of the key, or more sky.
5. Metal and glass live from what they reflect: `sky_studio` panels, or a glowing `box` with `camera=False` and `panel=`.
6. A light behind the hero draws a bright edge and separates it from a dark background.
7. Haze (`f.fog(.02-.1)`) gives depth and visible beams. Too much makes everything grey: the output line warns "no real black".

Rough values: moonlit night sky .2-.4, moon light 15-40 from 3-4 units away (film night is much brighter than real night; start at the upper end), lamp seen from close glow 30-100, overcast day sky .8, sun 3-6. Then set `exposure` per shot so that the hero's bright side is bright and only lamps burn out.

## Camera
- Eye level of the hero makes it a character, from below makes it big, from above makes it lost.
- lens 24-35 for places, 40-60 for the hero, 70-100 for faces and hands.
- Focus on what the shot is about (eyes, the grip). fstop 2.8-5.6 for a hero of one unit, 8-16 if it is too blurry. A blurred thing in the foreground gives depth.
- Hero not in the middle; leave room in the direction it looks.
- `shake=.5-1` always: a camera that is perfectly still or perfectly smooth looks computed.

## Film look (LOOK or f.look)
exposure 1 · contrast 1 (.8-1.2) · saturation 1 · warmth 0 (-1 cold .. 1 warm) · bloom 1 glow around lights · halation 1 red rim of real film · vignette 1 · grain 1 · black 0 (.03 = faded) · bars 0 (2.39 = black bars of a cinema picture) · fade 1 (0 = black) · sharpen 0 · shadows / highlights colour tints.

## Check every still at full size
1. Without explanation: what is it, where is it, what is it doing? Where does the eye go first?
2. Does anything float, cut into something else, or stand beside its shadow?
3. Do gripping parts really touch? Zoom into the contact point.
4. Is the hero sharp and brighter or darker than its background?
5. Is there a real black and one bright spot?
6. Do edges catch light, are surfaces uneven, is anything still a naked cylinder or box? Add seams, screws, cables, a rim.
7. Repeating patterns, straight horizon, empty corners?
8. Does the background help? Large simple shapes, less detail, less light than the hero.
9. Noise or blotches: `--quality best`, or fewer very small bright lights.
