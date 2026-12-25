# What this package uses

Nothing below is packed in this folder. It is downloaded from the official source during setup or when a clip needs it.

| Part | What for | Licence | Source |
| --- | --- | --- | --- |
| uv | fetches Python and the packages | Apache-2.0 or MIT | https://github.com/astral-sh/uv |
| Python | runs everything | PSF-2.0 | https://www.python.org (builds: https://github.com/astral-sh/python-build-standalone) |
| SlangPy (with the Slang compiler) | talks to the graphics card | Apache-2.0 (Slang: Apache-2.0 with LLVM exception) | https://github.com/shader-slang/slangpy |
| NumPy | mathematics | BSD-3-Clause and others | https://numpy.org |
| Pillow | reads and writes pictures | MIT-CMU | https://python-pillow.github.io |
| imageio-ffmpeg | brings FFmpeg along | BSD-2-Clause | https://github.com/imageio/imageio-ffmpeg |
| FFmpeg (separate program, called by the kit) | writes the video file | GPL (this build) | https://ffmpeg.org |
| Intel Open Image Denoise | removes noise, a small neural network | Apache-2.0 | https://github.com/RenderKit/oidn |
| RIFE (rife-ncnn-vulkan 20221029, network rife-v4.6; on Windows with Microsoft's vcomp140.dll from the same release) | draws the in-between pictures, only with `--fast` | MIT | https://github.com/nihui/rife-ncnn-vulkan, method: https://github.com/hzwer/ECCV2022-RIFE |
| ambientCG | scanned surfaces and skies, only if a scene asks for them | CC0 1.0 | https://ambientcg.com |

Everything in `kit/`, `examples/`, `template/` and `references/` is own work under the MIT licence (LICENSE).
