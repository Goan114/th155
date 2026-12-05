# Third-party notices

## Squirrel and zlib

Squirrel's MIT terms are in [reference/SQUIRREL3/COPYRIGHT](reference/SQUIRREL3/COPYRIGHT).
The squiroll notice is in [LICENSES/squiroll-MIT.txt](LICENSES/squiroll-MIT.txt).
zlib 1.2.8's license is in [LICENSES/zlib-1.2.8.txt](LICENSES/zlib-1.2.8.txt).

## 135tk

The path dictionary in `reference/135tk` comes from [135tk](https://github.com/brliron/135tk) under the [Unlicense](LICENSES/135tk-Unlicense.txt).

## Bullet collision and dynamics

The native contact helpers and World2D backend use unmodified Bullet 2.83.7
sources pinned to commit `2fb92bc40c16e4da5a9018479d4a8e1899702ab8`.
Collision/math and dynamics are vendored as separate subsets in
`reference/bullet-2.83.7` and `reference/bullet-dynamics-2.83.7`.

Source: https://github.com/bulletphysics/bullet3/tree/2fb92bc40c16e4da5a9018479d4a8e1899702ab8

The upstream zlib license is retained in [LICENSES/BULLET-LICENSE.txt](LICENSES/BULLET-LICENSE.txt)
and in the fetched source files. Project-specific world ownership and VM
bindings are in `src/native_world.h` and `src/native_world_vm.h`.

Matching object layouts and selected original-world parameters does not prove
all original physics trajectories or library functions are identical.

## Mesa clipping and interpolation arithmetic

The capture-backend compatibility arithmetic in `src/native_ui_geometry.h`
is adapted from Mesa 22.3.6 `src/gallium/auxiliary/draw/draw_pipe_clip.c` and
`src/gallium/drivers/llvmpipe/lp_state_setup.c` and `lp_setup_tri.c`. It preserves the measured
operation order used by the isolated original-game renderer.

Source: https://gitlab.freedesktop.org/mesa/mesa/-/tree/mesa-22.3.6

Copyright 2007 VMware, Inc.
Copyright 2010 VMware.
All Rights Reserved.

Permission is hereby granted, free of charge, to any person obtaining a
copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sub license, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice (including the
next paragraph) shall be included in all copies or substantial portions
of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NON-INFRINGEMENT.
IN NO EVENT SHALL VMWARE AND/OR ITS SUPPLIERS BE LIABLE FOR
ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
