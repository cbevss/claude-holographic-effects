<p align="center">
  <img src="assets/banner.svg" alt="Holographic Effects: Holograms and HUD projections that look engineered, not filtered" width="100%">
</p>

# Holographic Effects

> With this skill installed, Claude can build holograms and HUD projections in Three.js or Blender that have a source, sit behind real objects, glitch on a repeatable timeline and stay within flash limits.

[![Validate](https://github.com/cbevss/claude-holographic-effects/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-holographic-effects/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-holographic-effects?sort=semver)](https://github.com/cbevss/claude-holographic-effects/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

The usual "hologram" is a blue material with stripes. This skill treats it as projected light: one
premultiplied blend that only adds (or dims on purpose), a depth prepass, holdouts, a beam and spill from
a named source, scanlines planned against the delivery resolution, and faults that come from a seeded
timeline shared by both renderers.

![A projected speaker assembling above a projector, with a rod in front, a spec panel and one glitch](assets/previews/advanced-loop.webp)

`examples/advanced` rendered by `scripts/render_web.mjs` (three 0.188.0, headless Chrome with SwiftShader)
and assembled by `scripts/make_preview.py` (Pillow 13.0.0).

## What it does

- Three.js materials with documented uniforms: surface shell, wireframe, point cloud, projector beam,
  HUD panel, and a stage that composites the hologram layer with channel split and slice glitches.
- A Blender builder that produces the same look with Emission and Transparent shaders, for a demo set or
  your own mesh, and keys the timeline.
- `flicker.py`: seeded dips, stutters and glitch bursts with quiet windows and a flash-rate limit.
- `flash_check.py`: screens rendered frames or video for general flashes, using the WCAG limit of a quarter
  of any 10 degree field.
- `plan_hologram.py`: line frequency and drift that will not shimmer or run backwards.
- Guidance on source, depth, brightness hierarchy, type legibility and compositing over footage.

## Use cases

- A product film where a device is projected above a puck or a table, with specifications beside it.
- A software or hardware explainer that needs an exploded or scanned view of an object.
- HUD panels over a dark or bright plate that still have to be read.
- Adding a hologram over live footage with a hand or prop passing in front.
- Fixing an existing hologram that shimmers, washes out or disappears in EEVEE.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-holographic-effects --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-holographic-effects --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-holographic-effects.git ~/.claude/skills/holographic-effects
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-holographic-effects.git "$HOME\.claude\skills\holographic-effects"`. For a single project, clone into `.claude/skills/holographic-effects` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/holographic-effects`.

To update: `npx skills update holographic-effects --global`. To remove: `npx skills remove holographic-effects --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a request is about a hologram or projected interface, or you can type
`/holographic-effects` followed by the task.

```text
Make a hologram of this GLB hovering above the table puck in our Three.js scene.
Our hologram looks like a flat blue filter. Fix it.
Add a spec panel beside the projection; four values, readable on a phone.
Give the projection a few glitches, but keep seconds 2 to 4 clean for the voice-over.
Build the same hologram in Blender and render a still with Cycles.
The hologram is invisible in EEVEE. Why?
Check these frames for flashing before we deliver.
```

## Example output

Web renders from the three examples. The second panel is the basic example without its depth prepass; the last
two are the basic and intermediate scenes set up for a light studio plate.

![Six web renders: solid knot, the same without prepass, a spec panel with wireframe, the product beat, and two light-plate versions](assets/previews/web-stills.jpg)

The product beat built by `scripts/blender_hologram.py` in Blender 5.3.1: Cycles on CPU, EEVEE, the same
frame through AgX to show the hue loss, and a glitch frame.

![Four Blender renders comparing Cycles, EEVEE, AgX and a glitch frame](assets/previews/blender-stills.jpg)

The planner for a shot at 4.64 units with a 35 degree lens:

```text
$ python scripts/plan_hologram.py --distance 4.64 --fov 35 --pitch 8 --speed 2
uScanFreq 46.139, uScanSpeed 2, contrast_retained 0.974, scroll_px_per_frame 0.64, warnings []
```

(output abbreviated to the fields used by the shader).

## Compatibility

| Item | Status |
|---|---|
| Three.js 0.188.0, WebGLRenderer, headless Chrome with SwiftShader | Tested |
| Hardware GPU (Radeon, Windows), Microsoft Edge | Tested |
| Three.js WebGPURenderer | Documented, not tested (needs a TSL port) |
| Blender 5.3.1, Cycles CPU and EEVEE | Tested |
| Blender 4.2 LTS and 5.0 to 5.2 | Conceptual |
| Python 3.13, FFmpeg 9.1, Windows 11 | Tested |
| Linux, macOS | Documented, not tested |

Details and measured Blender behaviour are in [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: nothing beyond Claude Code.

To run the scripts:

- Python 3.10 or newer. `flash_check.py` and `make_preview.py` need numpy and Pillow; FFmpeg for video input.
- Web rendering: Node.js, `three` 0.188.0 and `playwright-core` 1.66.1 (`npm install` in `examples/`),
  and Chrome or Edge.
- Blender script: Blender 5.3.1 is what was tested.

## Repository structure

```text
SKILL.md                      the working manual Claude reads
references/                   numbers, workflows, craft, compatibility, fixes, QC, sources
scripts/
  hologram-material.mjs       Three.js materials, composite pass and stage
  hud-panel.mjs               panel drawing and legibility check
  render_web.mjs              deterministic headless frame renderer
  blender_hologram.py         Blender builder and renderer
  holo_math.py                shared formulas
  plan_hologram.py            scanline planner
  flicker.py                  seeded timeline
  flash_check.py              flash screening
  make_preview.py             loops and contact sheets
  validate.py                 repository checks
examples/                     basic, intermediate, advanced; package.json for web rendering
templates/                    presets, panel spec, shot brief
tests/                        pytest suite
assets/previews/              output of the code above
```

## Testing and validation

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

The tests cover the sampling and rim maths against known values, timeline determinism and the flash
limit over many seeds, the flash screen on synthetic strobes, preview and template formats, every
command line, a deterministic headless web render and a small Blender render. The last two run only when
their tools are present (`HOLO_NODE_MODULES`, `HOLO_BLENDER_RUNNER` or `blender` on PATH). CI runs the
validator and the tests on Ubuntu without three, Blender or FFmpeg, so it does not exercise either
renderer.

Local run on Windows 11 with Python 3.13, FFmpeg 9.1, Node.js 26.15.1, three 0.188.0, Chrome 159 and
Blender 5.3.1: 60 passed, none skipped; validator 0 errors, 0 warnings. Without FFmpeg, three or Blender
those tests skip.

Not tested: GPUs other than one Radeon on Windows, WebGPU, Linux and macOS rendering, Blender versions other than 5.3.1,
compositing over real footage.

## Troubleshooting

| Problem | Fix |
|---|---|
| Invisible in Blender EEVEE | Material render method must be Blended, not Dithered |
| Black patch behind the hologram in Cycles | Raise transparent max bounces to 64 |
| Colour washes to white | Neutral tone mapping or Blender Standard view |
| `three is not installed` from the renderer | `npm install` in `examples/` and pass `--modules` |
| Draws over an object that should be in front | Add a holdout for that object |

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Can I use the materials in a React or bundled app?** Yes. Copy `hologram-material.mjs`; it imports
`three` and `three/addons`.

**Does it work on any mesh?** Static meshes. Skinned and instanced meshes need the matching shader chunks.

**Is the flash check enough for broadcast?** No. It screens general flashes only; use the analyser your
broadcaster specifies.

**Why not a volumetric render for the beam?** A shell with view-dependent falloff is stable, cheap and
enough for a short projector cone.

## Known limitations

- Blender has no channel split, slice displacement or HUD panel; glitches dim slices and shift the object.
- The Blender material hides back faces but has no depth prepass, so concave shapes show inner front faces.
- Over a white plate a hologram is a compromise: it only reads because it dims what is behind it.
- Blender scanlines rely on samples for anti-aliasing.
- The web wireframe shows triangle edges; designed line work needs your own edge geometry.
- The channel split is applied after the hologram layer is rendered, so a foreground edge can show a
  2 px colour fringe inside the holdout.
- Reveal height is world Y (Blender world Z) and must be set to the object's bounds.

## Related skills

- [electrical-energy-effects](https://github.com/cbevss/claude-electrical-energy-effects): arcs, lightning and energy beams.
- [shader-development](https://github.com/cbevss/claude-shader-development): shader fundamentals and debugging.
- [advanced-glsl-shaders](https://github.com/cbevss/claude-advanced-glsl-shaders): raymarching and multi-pass technique.
- [procedural-vfx](https://github.com/cbevss/claude-procedural-vfx): general effect building blocks.
- [ui-motion-design](https://github.com/cbevss/claude-ui-motion-design): animating product interfaces.

The collection hub is [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Corrections with a source or a reproduction are welcome.

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). No third-party assets are bundled; all preview imagery is generated by this code.
