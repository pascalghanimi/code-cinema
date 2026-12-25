# code-cinema

Short cinema clips made from code. You describe an idea, Claude Code writes the scene, your own graphics card renders it. No Blender, no AI video generator, no programming on your side.

An example is included: `examples/firefly`, a wind-up brass beetle that finds its light and wakes the others.

![A picture of the example, rendered by this kit](examples/firefly/picture.jpg)

## What you need
- **A graphics card with ray tracing:** NVIDIA RTX (20 series or newer), AMD RX 6000 or newer, or Intel Arc. 8 GB of graphics memory recommended. Without such a card it does not work.
- **Windows 10/11 or Linux**, an up-to-date graphics driver, about 10 GB of free disk space.
- **A paid Claude plan.** Claude Code is not part of the free plan. Current prices: https://claude.com/pricing
- The Claude desktop app: https://claude.com/download

**Tested so far only on Linux with an RTX 5060 Ti (16 GB).** It is built to run on Windows, but nobody has confirmed that yet. macOS is untested.

## Start
1. Download `code-cinema.zip` from the [latest release](https://github.com/pascalghanimi/code-cinema/releases/latest) and unzip it, for example into your documents.
2. Open the Claude desktop app, sign in, click the **Code** tab.
3. Choose **Local**, then **Open folder**, and pick the unzipped folder `code-cinema` (the one with this file in it).
4. Set the mode to **Auto**, otherwise Claude asks you before every step.
5. Type your idea in one sentence, for example:

> I want a short cinema clip: an old diving helmet on the sea floor opens, and a tiny light swims out.

The first time, Claude prepares your computer on its own before it answers with a plan: it installs what is missing (about 0.3 GB), checks your card and shows you a test picture. That takes some minutes and happens only once. If you want to do only that first, type `Set this up on my computer.`

## How it goes
You say yes three times, cheap things first:
1. **The plan:** which shots, what happens, how long.
2. **The grey preview:** movement, camera and cuts, without real light. Change everything about movement here.
3. **The real pictures:** one finished picture per shot. Change colours, light and materials here.

Then the computer renders the whole film, and Claude adds sound and the film look. Afterwards you can still ask for changes, for example `Make the red paint blue.` Colours, lamps and film look do not need a new render.

If something goes wrong, drop a screenshot of the message into the chat and write: `I got this error. Please fix it.`

## What it costs
- **Money:** your Claude plan and electricity. The other tools are free of charge.
- **Usage:** building a clip is a long conversation with many pictures. On a small plan you may reach your limit and have to continue later.
- **Time:** measured on an RTX 5060 Ti that was shared with other programs: a grey preview takes 2 to 7 minutes, the 11-second example 5 to 25 minutes, a very detailed 20-second film about an hour. Where the movement is calm, Claude lets a small program draw every second picture instead of rendering it, which saves about a third of that. A slower card can take several times as long. The computer has to stay awake; you can stop and continue at any time.

## What it is good and bad at
- **Good:** machines, metal, glass, lamps, stone, close-ups, exact camera moves, darkness with one warm light, haze, dust and falling snow.
- **Bad:** people, fur, cloth, splashing water, believable walking, crowds, big living landscapes.
- It is not done with one prompt. Expect several rounds.
- Claude cannot hear the sound it makes. You have to judge it.

## Use it from any folder (optional)
Copy the folder to `.claude/skills/code-cinema` in your user folder. Claude Code then finds it by itself.

## Remove it
Delete the folder. Outside of it only `uv` (the tool that fetches Python) and its download cache remain; `uv cache clean` empties that.

## Licence
Own code: MIT, see LICENSE. Everything it downloads: see THIRD-PARTY.md.
