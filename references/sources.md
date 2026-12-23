# Sources

| Source | URL | Version or date of the source | Used for | Checked |
|---|---|---|---|---|
| WCAG 2.2 Understanding 2.3.1 Three Flashes or Below Threshold | https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html | WCAG 2.2 | Flash definitions, limits, safe area | 2026-12-22 |
| Three.js ShaderMaterial | https://threejs.org/docs/pages/ShaderMaterial.html | r188 era docs | WebGLRenderer-only, uniforms | 2026-12-22 |
| Three.js Material | https://threejs.org/docs/pages/Material.html | r188 era docs | Blending, depthWrite, forceSinglePass, toneMapped | 2026-12-22 |
| Three.js UnrealBloomPass | https://threejs.org/docs/pages/UnrealBloomPass.html | r188 era docs | Parameters, tone mapping requirement | 2026-12-22 |
| Three.js PointsNodeMaterial source | https://github.com/mrdoob/three.js/blob/r188/src/materials/nodes/PointsNodeMaterial.js | r188, read from the 0.188.0 package | WebGPU draws point primitives at one pixel | 2026-12-22 |
| Three.js LineBasicMaterial | https://threejs.org/docs/pages/LineBasicMaterial.html | r188 era docs | Line width ignored in WebGL | 2026-12-22 |
| Blender Manual source, EEVEE material settings | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/render/eevee/material_settings.rst | main branch | Dithered and Blended render methods | 2026-12-22 |
| Blender Manual source, Layer Weight node | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/render/shader_nodes/input/layer_weight.rst | main branch | Outputs; the Facing convention was then measured | 2026-12-22 |
| Blender Manual source, Cycles light paths | https://projects.blender.org/blender/blender-manual/raw/branch/main/manual/render/cycles/render_settings/light_paths.rst | main branch | Transparent bounce limit | 2026-12-22 |
| OpenGL reference page, fwidth | https://registry.khronos.org/OpenGL-Refpages/gl4/html/fwidth.xhtml | GLSL 4.60 reference | Definition of fwidth | 2026-12-22 |
| MDN WebGL best practices | https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices | page as served | Point size range that can be assumed | 2026-12-22 |
| FFmpeg filters, blend | https://ffmpeg.org/ffmpeg-filters.html#blend-1 | page as served; filter help checked in 9.1 | addition and screen modes | 2026-12-22 |
| Schlick's approximation | https://en.wikipedia.org/wiki/Schlick%27s_approximation | page as served | Reflectance formula | 2026-12-22 |
| Pepper's ghost | https://en.wikipedia.org/wiki/Pepper%27s_ghost | page as served | Stage "holograms" are reflections | 2026-12-22 |
| Chroma subsampling | https://en.wikipedia.org/wiki/Chroma_subsampling | page as served | 4:2:0 colour resolution | 2026-12-22 |

Blender node names, socket identifiers, material properties and the behaviour listed in
`compatibility.md` were read from and measured in Blender 5.3.1. Three.js blend factors and tone-mapping
behaviour were also read in the 0.188.0 package source. Look and timing values (rim powers, glitch
lengths, brightness levels) are craft recommendations tested by eye on the examples, not standards.
