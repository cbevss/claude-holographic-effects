# Workflows

## Contents

- Three.js shot
- Blender shot
- Hologram layer over live footage
- Panels and HUD
- Multiple aspect ratios

## Three.js shot

1. Keep two scenes: `plate` (lit, opaque) and `holo`. Give both the same camera.
2. Create one `createShared()` and pass it to every material, so one timeline record moves all of them.
3. Set `shared.uRevealRange` to the hologram's world-space bottom and top (from a `Box3`), and
   `shared.uViewportHeight` to the drawing-buffer height.
4. Run `plan_hologram.py`; pass `uScanFreq` as `scanFreq` and `uScanSpeed` as `scanSpeed`.
5. Build: shell (`createHologramMaterial`, `addDepthPrepass`), wire (`toBarycentric`,
   `createWireMaterial`), points (`createPointCloud`), beam (`createProjectionCone`), panel
   (`createCurvedPanel`, `createPanelMaterial`).
6. For each plate object that can cross in front: `addHoldout(holo, object)` after its transform is final.
   It returns the stand-in. For a moving object set `holdout.matrixAutoUpdate = false` once, then each
   frame `object.updateWorldMatrix(true, false); holdout.matrix.copy(object.matrixWorld)`.
7. `new HologramStage(renderer, plate, holo, camera, {width, height})`; per frame set `uTime`, call
   `applyRecord(shared, record)` then `stage.render(record)`. Sizes are drawing-buffer pixels. On resize
   call `stage.setSize(w, h)` and update `uViewportHeight`; call `stage.dispose()` when unmounting.
8. Drive time from the frame index (`frame / fps`), never from a clock, so renders repeat.

Order of appearance that reads as cause and effect: lens, beam, points, shell, structure, data. One new
element about every half second.

Light plate: use the `bright-plate` preset, `backing: 0.8` and a near-white `color` on the panel,
`occlusion: 0.9` on wires, and `bloom: 0.1, bloomThreshold: 1` on the stage
(`examples/intermediate` with `bright: true`).

## Blender shot

1. `blender -b -t 4 --python-exit-code 1 --python blender_hologram.py -- --save demo.blend` to get a
   starting file, or `blender -b yours.blend ... -- --object Name --save holo.blend`.
2. Get `--scan-freq` from `plan_hologram.py` (`uScanFreq`). Blender shader nodes expose no screen derivatives:
   anti-aliasing comes from samples, so keep the pitch at 5 px or more and use 64 samples.
3. Cycles: `transparent_max_bounces` 64. The default 8 turned the background black behind 12 layers in a
   test here.
4. EEVEE: material render method Blended on every additive material. For points use instances (the
   script does this for `--engine eevee`).
5. View transform Standard for the hologram hue. If the rest of the film is graded through AgX, render
   the hologram as its own view layer with the holdout collection, and add it in the compositor in
   linear light.
6. Objects with hologram materials: turn off shadow visibility. Add a point light of the same colour at
   the projection for spill, and key it from the same timeline if it should flicker.
7. `--timeline timeline.json --frame N` keys intensity, scan and band phase, glitch, slice seed, reveal
   height and sideways jitter (on `delta_location`, along the camera's right axis). Record 0 lands on Blender
   frame 1, so web frame 85 is Blender frame 86. Render the sequence from the saved file with
   `blender -b holo.blend -o //frames/frame_#### -a`. With `--object`, the saved file keeps your engine,
   size, view transform and compositor; those flags only affect the `--out` test still.
8. The Blender material hides back faces but has no depth prepass: a concave shape (a mug, a torus knot)
   still shows front faces lying behind other front faces. Split it, or accept the X-ray look.

## Hologram layer over live footage

1. Match camera: lens, height, tilt. Track if the camera moves.
2. Build holdout geometry for hands, products and set pieces that cross the projection, or roto them.
3. Render the hologram over black. Black adds nothing, so no alpha channel is needed for pure light.
4. Composite in RGB, not YUV. With FFmpeg, both inputs in `gbrp`, `blend=all_mode=screen` (soft, never
   clips) or `addition` (stronger, clips):

```bash
ffmpeg -i plate.mp4 -framerate 25 -i holo/frame_%04d.png -filter_complex "[0:v]format=gbrp[p];[1:v]format=gbrp[h];[p][h]blend=all_mode=screen:shortest=1,format=yuv420p[v]" -map "[v]" -c:v libx264 -crf 18 out.mp4
```

   This works on encoded values. For a linear-light comp use a compositor (Blender, Nuke, Fusion) with the
   hologram as an EXR or a linear layer.
5. Darken the plate slightly behind the hologram and add a soft coloured wash on nearby surfaces (a
   tracked, feathered mask with a gain in the hologram hue), driven by the same intensity curve.
6. Match grain last, over everything.

## Panels and HUD

- Draw the art at twice the on-screen size, white on transparent; tint in the shader.
- Cap height at least 14 px at 1080 lines; hold each value at least 1.5 s after it settles.
- Six rows at most. Big number, short label.
- Bend radius 2 to 4 panel widths. More curvature hurts legibility.
- Put the panel nearer the camera than the object it annotates, and offset it, so it never crosses type
  through bright edges.
- Flicker the panel less than the projection, or not at all while it is being read (`--quiet`).

## Multiple aspect ratios

Plan line pitch against the smallest delivery, then re-render each frame size rather than cropping and
scaling: scaling a lined image creates moire. For 9:16 stack the panel above or below the projection.
