# Changing the finished film

## Without a new render
Write `clips/NAME/changes.json`, then `uv run cinema.py film NAME`. Look first with `uv run cinema.py still NAME shot@sec`.
```json
{
  "materials": { "enamel": "#7a1410" },
  "lights":    { "alamp": { "color": "#66d0ff", "power": 1.3 }, "window": { "power": 0.4 } },
  "sky":       { "power": 0.5, "color": "#ffd0a0" },
  "look":      { "all": { "exposure": 1.1, "grain": 1.4 }, "shelf": { "warmth": 0.4 } }
}
```
- `materials`: names from `s.material`. Only the colour of the material itself changes; rust, scratches, dirt and snow on it stay, and its reflection on the floor changes along.
- `lights`: names from `f.light`, `f.sun` ("sun") and the part names of glowing parts. `power` is a factor.
- `sky`: factor and tint.
- `look`: see look.md; "all" or a shot name. Only this and the sound: a minute.
How it works: the kit follows a small number of light paths once with the old and once with the new colours, and applies the difference to the finished pictures. That takes about a fifth of the render time. The original pictures stay; delete the entry and the old film is back.
Limits: a lamp that was off in the render can be weak and noisy when switched on. Making something ten times brighter shows noise. Then change scene.py instead.

`exposure`, `fade` and the other film look values and `sound(m)` can also be changed directly in scene.py; the finished pictures stay valid.

## With a partial render
The option `--fast` belongs to a shot: `render NAME SHOT --fast` or without it switches that shot, nothing is lost.
Movement, camera, shapes, wear, new objects: edit scene.py, `preview`, `still`, `render`, `film`. The kit compares every picture with what it was made from and computes only what differs. Hints:
- Changing one shot costs only that shot, as long as `build` stays the same. A new part that is hidden in the other shots (`f.hide`) leaves them untouched.
- Making a shot shorter at its end costs nothing if its movement uses `f.u` (seconds). With `f.k` everything shifts and the shot is computed again.
- Other shots that become shorter or change places: a shot keeps its pictures as long as it uses `f.u` and not `f.t` (film time), for particles and flicker too.

## Other footage
This kit changes films it has made itself, because it knows where everything is. It does not replace things in videos from a phone.
