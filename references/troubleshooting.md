# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Three.js: `'PI' : undeclared identifier` | `ShaderMaterial` does not include the `common` chunk | `#define PI` yourself |
| Colours differ between direct render and composer | Blending on sRGB values in one path, linear in the other | Always composer with `OutputPass` |
| Saturated cyan turns white | AgX or ACES tone mapping, or clipped intensity | Neutral tone mapping / Standard view; lower gain |
| Bloom pass has no visible effect or looks wrong | Threshold above content, or tone mapping off | Threshold 0.75 to 0.85; enable tone mapping |
| Interior faces show through as a white knot | No depth prepass | `addDepthPrepass` |
| Hole cut in scenery behind the hologram | Prepass material is opaque, drawn before the scenery | Keep it `transparent: true` with `renderOrder` below the hologram |
| Rim looks faceted or banded in blocks | Flat shading gives one normal per face | Shade smooth (Blender `mesh.shade_smooth()`, Three.js smooth normals) |
| Glitch does not move a low-polygon mesh | Vertex shader needs vertices to move | Subdivide, or rely on the post-pass slices |
| Skinned or instanced mesh stays in bind pose | These shaders do not include skinning or instancing chunks | Add the chunks or bake the pose |
| Disc or bright ring before anything appears | Reveal range does not bracket the object | Set `uRevealRange` from its bounding box |
| Scanlines sparkle at grazing angles | Frequency above the pixel rate without filtering | Keep the `fwidth` sinc term; raise pitch |
| Lines appear to run the wrong way | More than 0.5 cycle per frame | Reduce drift |
| Fringes vanish after encoding | 4:2:0 chroma | Offset at least 2 px at delivery size, or deliver 4:4:4 |
| Points invisible in three WebGPURenderer | WebGPU point primitives are one pixel; `ShaderMaterial` unsupported | Use WebGLRenderer, or rewrite in TSL with sprites |
| `render_web.mjs`: "three is not installed" | Wrong `--modules` | `npm install` in `examples/`, pass that `node_modules` |
| `render_web.mjs`: browser not found | Chrome absent | `--channel msedge` |
| Blender: hologram absent in EEVEE | Dithered render method | Blended |
| Blender EEVEE: point cloud looks like streaks | Observed with point clouds in 5.3.1 | Instance icospheres (`--engine eevee` does) |
| Blender Cycles: black area behind the hologram | Transparent bounce limit | `transparent_max_bounces = 64` |
| Blender: Layer Weight "Facing" gives an inverted mask | The output is 0 facing the camera and 0.5 at 60 degrees in 5.3.1 | Use it as `1 - |N.I|`, or compute with Vector Math as the script does |
| Blender script "succeeds" after a Python error | Missing `--python-exit-code 1` | Add it |
| Black dots or a dashed ring along an edge | `pow` of a slightly negative value: MSAA extrapolates varyings past their range | `max(x, 0.0)` before `pow` |
| Panel type unreadable on a light plate | Light added to a plate that is already near white | `backing` 0.7 to 0.85, near-white `color`, bloom at most 0.1 |
| `render_web.mjs`: "the timeline is 25 fps but..." | Timeline and render rates differ, so events would slip | Regenerate with `flicker.py --fps` |
| `flash_check.py` fails | Too many large swings, often strobing dropouts | Lower dip depth, use `calm`, lengthen gaps |
