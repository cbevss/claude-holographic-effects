---
name: holographic-effects
description: "Builds holograms and HUD projections in Three.js or Blender: Fresnel rim, scanlines, additive blending and depth, seeded flicker and glitch, chroma split, wireframe, point cloud, projector beam, spec panels. Use for holograms that look like a blue filter, shimmer, vanish in EEVEE, wash out or ignore foreground objects. Not for arcs or energy beams (electrical-energy-effects), shader basics (shader-development) or UI animation (ui-motion-design)."
license: MIT
compatibility: "Scripts need Python 3.10+. Web rendering needs Node.js, three 0.188.0, playwright-core and Chrome or Edge. Blender script tested on 5.3.1. flash_check.py needs numpy and Pillow, plus FFmpeg for video input."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: vfx
---

# Holographic effects

A convincing hologram is engineered as light leaving a device: it has a source, it adds light and cannot
paint black, real objects pass in front of it, it lights its surroundings, and its faults are brief and
motivated. A blue tint with stripes does none of that. Build in that order and add surface detail last.

## Settle first

Read the project before asking. Find the renderer (WebGLRenderer, WebGPURenderer, Cycles, EEVEE), the
view transform or tone mapping, the delivery resolution and frame rate, and what the plate looks like.
Ask only what the files do not answer:

1. What projects it? (puck, lens, wrist, table, nothing visible)
2. How bright is the plate behind it? Over bright plates pure additive light disappears.
3. Must anything real pass in front of it?
4. Is there text that has to be read, and for how long?

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Hologram of a solid object | Rim + scanline shell with a depth prepass | Raw additive mesh: interior faces pile into a white knot |
| X-ray or schematic view | Same shader, no prepass, low base | Prepass, which hides the internals |
| Structure, "being scanned" | Barycentric wireframe; seeded surface points | `linewidth` on lines: WebGL draws 1 px |
| Source of the light | Open cone shell + point light driven by the same intensity | A volume render for a short beam |
| Readable data | Bent panel, canvas art, shallow screen-space scanlines | Glitching while copy is being read |
| Bright background | Darken the plate, or preset `bright-plate` (saturated edges, `occlusion` 0.9), panel `backing` 0.8, bloom at most 0.1 with its threshold above the plate | Raising intensity until it clips; pale edges on a pale plate |
| Blender stills or film | Emission + Transparent, Blended, Cycles | EEVEE Dithered: the hologram renders as nothing |
| Over live footage | Render on black, composite with screen or add | Alpha-over of a matte that was never authored |

## Workflow

1. **Frame and source.** Block the camera, projector and hologram with plain materials.
   Exit: the silhouette reads against the plate in a greyscale still.
2. **Plan sampling.** `plan_hologram.py` for line frequency and drift at the smallest delivery size.
   Exit: exit code 0 (pitch at least 4 px, at most 0.25 cycles per frame).
3. **Shell.** Rim, base, scanline, one slow band. Depth prepass for solid objects.
   Exit: front-on faces are dim, edges bright, no interior pile-up, no clipped white areas.
4. **Depth.** Add a holdout for every real object that can cross in front.
   Exit: render one frame with an object in front; it covers the hologram.
5. **Structure and source.** Wireframe, points, beam, panel; spill light tied to intensity.
   Exit: each element appears at its own moment; muting the beam makes the image worse.
6. **Time.** Generate the timeline with `flicker.py`; keep reading windows `--quiet`.
   Exit: the printed events land where the shot wants them (change `--seed` if not, or if there are none).
7. **Check pixels.** `flash_check.py` on the rendered frames, then watch at delivery size.
   Exit: check passes; lines do not crawl backwards or shimmer after encoding.

## Rules and reasons

- **One blend equation: ONE, ONE_MINUS_SRC_ALPHA.** Alpha 0 is pure light; raising it dims the plate.
  One dial covers dark and bright backgrounds.
- **Holograms never write depth, but they test it.** Real objects occlude them; they do not occlude each other.
- **The prepass stays in the transparent list.** As an opaque object it would cut holes in scenery behind.
- **Keep the interior near black** (base 0.04 to 0.08 linear). Contrast between face and edge is the look.
- **Composite in linear light.** Three.js drawing straight to the canvas blends after the sRGB transfer;
  render through targets and `OutputPass` as `HologramStage` does.
- **Use a hue-keeping view.** Neutral tone mapping or Blender's Standard view. AgX turns the cyan grey-white.
- **Lines are sampled twice**, in space and in time. Pitch below 4 px shimmers; drift near half a cycle
  per frame stalls or reverses.
- **Chroma split is at least 2 px or zero.** 4:2:0 video stores colour at half resolution.
- **Glitches are events, not texture:** 2 to 6 frames, clusters of slices, then clean.
- **Never exceed three flashes in a second** over more than a quarter of any 10 degree field.
  `flicker.py` limits intensity swings; only `flash_check.py` sees the pixels.

## Failure, cause, fix

| Failure | Cause | Fix |
|---|---|---|
| Looks like a blue filter | No rim contrast, no source, no spill | Lower base, add beam and matching point light |
| White blob | Additive self-overlap plus bloom | Depth prepass; bloom threshold 0.75 or higher |
| Invisible in EEVEE | Dithered render method | `surface_render_method = "BLENDED"` |
| Black patch behind hologram in Cycles | More layers than `transparent_max_bounces` (8) | Set 64 |
| Draws over the foreground object | Object lives in another render pass | Holdout (`addHoldout`) |
| `'PI' : undeclared identifier` | ShaderMaterial does not include the common chunk | Define it yourself |
| Type or edges vanish over a white set | Additive light on an already bright plate | `bright-plate` preset, panel `backing`, bloom near zero |
| Build starts with a floating disc | `uRevealRange` does not bracket the object in world Y | Set range from the bounding box |
| Lines crawl backwards | Over 0.5 cycle per frame | Slow the drift; see `plan_hologram.py` |

## Acceptance criteria

- Line pitch at least 4 px and drift at most 0.25 cycles per frame at delivery size.
- A foreground object visibly covers the projection in any shot where they overlap.
- Panel label cap height at least 14 px at 1080 lines (`validatePanel`), held still and glitch-free 1.5 s or more.
- `flash_check.py` passes on the final encode at its native frame rate.
- Same seed gives the same timeline; same frame index gives the same image.
- The set near the projector changes brightness with the hologram.

## Scripts

Planning and checks:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/plan_hologram.py" --height 1080 --distance 4.6 --fov 35 --fps 25 --pitch 8 --speed 2
python "${CLAUDE_SKILL_DIR}/scripts/flicker.py" --seed 7 --seconds 5 --fps 25 --boot 0.4 --quiet 2.6:4.2 --out timeline.json
python "${CLAUDE_SKILL_DIR}/scripts/flash_check.py" frames_folder --fps 25
python "${CLAUDE_SKILL_DIR}/scripts/flash_check.py" final.mp4
python "${CLAUDE_SKILL_DIR}/scripts/make_preview.py" loop frames_folder loop.webp --width 480 --step 2
```

Web rendering (run in the project that has `three` and `playwright-core` installed; `--root` is the
folder holding the scene and its assets; `/templates/...` falls back to this skill's templates, and
`--timeline` sets the frame rate):

```bash
node "${CLAUDE_SKILL_DIR}/scripts/render_web.mjs" --root "${CLAUDE_SKILL_DIR}" --modules node_modules --scene "${CLAUDE_SKILL_DIR}/examples/basic/scene.mjs" --out out/basic --time 0.4
```

`scripts/hologram-material.mjs` is the material and stage library; `scripts/hud-panel.mjs` draws and
validates panels; `scripts/holo_math.py` holds the shared formulas. Copy the two `.mjs` files into an
app that bundles its own Three.js.

Blender (builds the demo set, or `--object Name` in your own file):

```bash
blender -b -t 4 --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_hologram.py" -- --out holo.png --timeline timeline.json --frame 86
```

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | Choosing numbers: blending, rim, line sampling, flash limits |
| `references/workflows.md` | Running a shot end to end in Three.js, Blender or over footage |
| `references/advanced-techniques.md` | The result is correct but does not look expensive |
| `references/compatibility.md` | Another Blender or Three.js version, WebGPU, EEVEE |
| `references/troubleshooting.md` | Something renders wrong |
| `references/quality-control.md` | Before sign-off |
| `references/sources.md` | Checking where a claim comes from |
| `examples/basic/scene.mjs` | Smallest solid hologram |
| `examples/intermediate/scene.mjs` | Spec panel beside a wireframe |
| `examples/advanced/scene.mjs` | Product-film beat with holdout, spill and timeline |
| `templates/hologram-presets.json` | Colour and strength presets shared by both renderers |
| `templates/hud-panel.json` | Panel content |
| `templates/hologram-brief.md` | Briefing a shot |

## Related skills

- `electrical-energy-effects`: arcs, lightning, plasma beams, restrikes.
- `shader-development`: stages, uniforms, colour space, debugging shaders.
- `advanced-glsl-shaders`: raymarched volumes, multi-pass and feedback.
- `procedural-vfx`: dissolves, shockwaves, layering effects.
- `ui-motion-design`: animating real product interfaces.

If one is not installed, say where the boundary lies and continue with the basics here.
