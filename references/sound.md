# Sound

`def sound(m)` in scene.py. `m.add(sound, time, loudness, pan=-1..1, room=0..1)`. `m.at("shot", 1.2)` = 1.2 s after that shot starts. `m.dur` film length. `m.hall` seconds of echo (1 room, 3 canyon). The kit brings the result to -14 LUFS, so only the relation between the sounds matters. Listen with `uv run cinema.py sound NAME`.

Makers live in `snd`:
- **Places** (d = seconds): `wind room hum rain underwater fire clock`
- **Hits:** `click(f) clank(f) thunk(f) huge() glass_tap() crunch() splash() boom() ring_out([...])`
- **Movement:** `servo(d,f0,f1) scrape(d) ratchet(d,rate) whoosh(d) bubbles(d) flutter(d) power_up(d) power_down(d)`
- **Music** (60 = middle C): `bell(m) music_box(m) pad([m,m,m],d) horn(m,d) strings([..],d)`
- **Own ones:** `noise(d)`, `band(x,lo,hi)`, `env(d,in,out)`, `swept(f)`; everything is a numpy array at `snd.R` samples per second, so `a * snd.env(...)` works.

How to build it:
1. One place under everything, quiet (.1-.3).
2. Every visible contact gets a sound at exactly that moment. Take the times from animate(). Big contacts from two or three layers: click + thunk + clank.
3. Movements get a quiet servo, scrape or whoosh (.05-.2).
4. Room: close-ups dry (.1-.2), wide shots .4-.6.
5. Music last: one motif of 3-5 notes, one chord when the change happens. Silence just before it makes it bigger.
You cannot hear the result. `sound NAME` needs no graphics card and prints the loudness of every half second and the moments that stand out: every visible hit should be in that list. If one is missing, make the background (place, `pad`) quieter, not the hit louder. Then say that you cannot hear, and ask the person.
