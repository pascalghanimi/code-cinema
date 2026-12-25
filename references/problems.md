# When something goes wrong

| What you see | What to do |
| --- | --- |
| STOP: cannot do hardware ray tracing | Needed: NVIDIA RTX (20 series or newer), AMD RX 6000 or newer, Intel Arc. Older cards and most office laptops cannot. Tell the person now, there is no slow way around it that is worth it. |
| No graphics card with Vulkan found | Update the driver from nvidia.com, amd.com or intel.com, restart, try again. |
| Laptop picks the wrong card | Set `CINEMA_GPU` to a part of the right name: PowerShell `$env:CINEMA_GPU="RTX"`, then the command. |
| Device lost, driver was reset | Windows kills programs that block the card too long. The kit works in small portions; if it still happens: close games and other 3D programs, use `--scale 0.5` for stills, fewer triangles. |
| Out of memory | 6-8 GB cards: at most 10 million triangles, use lists of copies in `at=[...]` instead of joined meshes, textures 2K. Close the browser. |
| uv not found after installing | Open a new session, or use the full path. |
| Download fails | Company network or no internet. Textures: the kit goes on with the plain material and says so. |
| Picture black | No light reaches the subject, or the camera is inside something (`check`). Try `f.sky(1)` for a moment. |
| Everything blurred | focus point wrong, or the scene is modelled tiny: raise `fstop` or build larger. |
| Grey fog over everything | `f.fog` density too high for the distance: halve it. |
| A fast part smears or flickers in every second picture | That shot was rendered with `--fast`. `render NAME SHOT` without it computes the missing pictures. |
| RIFE could not be downloaded or stops | Render without `--fast`; finished pictures are kept. |
| Coloured blotches | Too little light paths: `--quality best`, or make small strong lamps larger (`radius`). |
| Very slow | Fog, glass in front of glass and many small lights cost most. Look at one shot with `time`. |
