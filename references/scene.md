# scene.py

A scene is one Python file with `SHOTS`, `LOOK`, `build(s)`, `animate(f)`, `sound(m)`. `from kit import *` gives you everything below. Units: metres, seconds, **degrees**. Y is up. Positive Z comes towards you, a camera at +Z looks towards -Z, X goes right. Optional: `SIZE = (1920, 1080)` (upright: `(1080, 1920)`), `FPS = 24`.

**Scale:** model the hero between 0.5 and 3 units, whatever it is in reality. For a beetle say "1 unit = 10 cm", for a ship "1 unit = 10 m". Then the default values for light, fog and focus fit.

## Placing things
`T(x,y,z)` move, `RX RY RZ(degrees)` turn, `S(k)` scale; combined with `@`, the right-most acts first. `aim(pos, target)` = stands at pos, own +Z looks at target. `between(a, b)` = limb from a to b (model it hanging down from the origin along -Y). `ik(a, c, l1, l2, pole)` = elbow or knee point. `blend(A, B, w)` = between two poses. `point(M, x,y,z)` = where a point of a part is.
**Parts of parts:** compute the parent first: `body = f.move("body", T(..) @ RY(..))`, then `f.move("head", body @ T(0,.4,0) @ RX(nod))`.

## build(s), called once
| | |
| --- | --- |
| `s.sky(...)` | `sky_gradient(top, horizon, ground, clouds=0..1)`, `sky_stars()`, `sky_studio(panels=((direction, height, width, brightness), ...))` for close-ups, `sky_photo("DaySkyHDRI069A")` real sky from ambientcg.com |
| `s.material(name, ...)` | see look.md |
| `s.add(part, mesh, material, at=None)` | all meshes of one part move together; `at` = matrix or a list of matrices (copies are nearly free: thousands of stones, screws, blades). `shadow=False`, `camera=False` (only visible in reflections), `panel=(0,0,1)` glowing part that shines one way |
| `s.deform(part, fn, material)` | shape that changes: `fn(f)` returns a mesh, always with the same number of triangles. Small shapes only |

## Shapes (all round shapes stand along their own Z axis; turn with `.at(RX(-90))` to make them stand up)
`lathe([(r,z),...], seg, bevel)` turned part, from the bottom centre outwards and up: the workhorse · `cyl(r,z0,z1,seg,bevel)` · `cone` · `tube(outer,inner,z0,z1)` · `sphere(r,seg,lat0,lat1)` · `capsule` · `torus(R,r)` · `box(x,y,z,bevel)` · `extrude([(x,y),...],depth,bevel)` plate from an outline · `round_corners(outline,r)` · `ngon` · `gear(teeth,r,depth,hole=)` · `sweep(path,r,rib=,rib_len=)` cable, pipe, hose, branch · `spline(points)` · `coil(r,wire,z0,z1,turns)` · `rivet(r)` `screw(r)` `bolt(r)` · `ring(mesh,n,r)` in a circle · `row(mesh,n,a,b)` · `mirror(mesh)` in X · `ground(x0,x1,z0,z1,step,height)` · `rock(size,seed,level)` · `sign(text,height)` needs its own material `decal(text)` with the same text; `font="file.ttf"` in both for another typeface · `load_model("file.glb",height=)`
All arguments with one line of explanation each: `kit/geo.py` (shapes), `kit/scene.py` (`f.` and `s.`), `kit/particles.py`, `kit/sound.py`. Partial rings: `torus` and `lathe` take `a0, a1` in degrees.
**Own meshes** (paper, cloth, ribbon, for `s.deform`): `Mesh(points, None, uv, None, None, triangles)`; normals are computed if you leave them out. A sheet is quickest as `box(x,y,thin,sub=20).deform(bend)`.
`mesh.at(M)` placed copy, `a + b` together, `mesh.deform(f)` bend, `mesh.push(f)` dents (needs many triangles).
**Organic:** `blob(f, lo, hi, res)` from distance formulas: `blob(lambda p: smin(d_ball(p,(0,.3,0),.2), d_limb(p,(0,.3,0),(0,.8,.1),.08,.03), .1), (-.4,0,-.4), (.4,1,.4), 100)`.
Always give edges a bevel (1-3 % of the size). No bevel = looks like a computer game.

## animate(f), called for every moment
`f.shot` name · `f.u` seconds in this shot · `f.k` 0..1 through this shot · `f.t` seconds since the film began · `f.dur`. It must give the same answer for the same moment: no counters, no random numbers except `rnd(number or word, ...)` and `wobble(t, seed)`.

| | |
| --- | --- |
| `f.move(part, M)`, `f.hide(part, ...)`, `f.where(part, x,y,z)` | |
| `f.glow(part, power, color=None)` | part with a `glow` material shines and lights its surroundings by itself |
| `f.light(name, pos, power, color, radius, aim=, focus=)` | invisible lamp. power 1 lights things 1 m away normally; twice the distance needs four times the power |
| `f.sun(power, direction, color, soft)`, `f.sky(power, turn, tint)` | sun or moon; sky from all sides |
| `f.fog(density, height, base)`, `f.puff(pos, size, density)` | haze makes light visible; clouds of steam or dust |
| `f.particles(name, pos, radius, material)` | with `drift(...)`, `snowfall(f.t)`, `burst(f.t, start, pos)` and material `flake()` |
| `f.camera(pos, look, lens, focus, fstop, roll, shake)` | |
| `f.look(exposure=..., fade=...)` | film look of this shot |

**Timing:** `ease(a,b,x)` soft (the normal way), `ease_out` pushed, `ease_in` falling, `snap(a,b,x)` springs and settles, `pulse(a,b,c,d,x)` up and down again, `flicker(t,seed)` failing lamp, `mix(p,q,w)`.
Nothing alive stands still: give the hero a little `wobble`. Heavy things start and stop slowly, small things quickly. Before a big movement comes a small one the other way. Parts follow one after the other, 0.1-0.2 s apart, never all at once.

## Traps
- Text or a label on a bent surface sinks in: bend both with the same function, the label .002 further out.
- Thin sheets that bend need many rows (`sub=40`), otherwise light that grazes them shows ripples.
- Something that crosses the picture in 3-4 pictures is only a smear. If the audience must see it, give it 6 or more, or let it rest at the end for a moment.
- A jump inside a shot: values of two shots mixed up. `Checks:` in the preview reports it.
- Hands and tools must really touch: compute the contact point with `point()` and set both parts to it.
- Feet that slide: keep the foot point fixed in the world and let the legs follow with `ik`.
- Glass around a lamp is fine. A lamp inside a closed solid part lights nothing.
- `from kit import *` brings short names (`S T V ring row ground noise band`): do not reuse them for your own variables if you still need them.
