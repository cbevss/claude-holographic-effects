# Compatibility

Statuses: Tested, Documented, not tested, Conceptual. All tests ran on Windows 11.

| Item | Status | Notes |
|---|---|---|
| Three.js 0.188.0, WebGLRenderer, Chrome headless with SwiftShader | Tested | All three examples |
| Hardware GPU (`--gpu`), Radeon on Windows through ANGLE Direct3D 11 | Tested | Basic and bright-plate scenes; edge pixels differ from SwiftShader, so do not mix the two in one sequence |
| Microsoft Edge (`--channel msedge`), SwiftShader | Tested | Basic example, pixel-identical to Chrome |
| Android, iOS and macOS browsers | Documented, not tested | WebGL 2 is required |
| Three.js WebGPURenderer / TSL | Documented, not tested | `ShaderMaterial` is WebGLRenderer only; a port is needed |
| Other Three.js releases | Conceptual | Addon paths and colour handling change between releases; re-render and compare |
| Blender 5.3.1, Cycles CPU | Tested | Builder, timeline keys, compositor bloom, `--object`, `--save`, three frames played with `-a` |
| Blender 5.3.1, EEVEE (background) | Tested | Blended surfaces; instanced points |
| Blender 5.0 to 5.2 | Conceptual | Not run |
| Blender 4.2 LTS | Conceptual | Not run. The compositor assignment uses a 5.x property; try `--bloom 0` |
| Python 3.13 | Tested | Planner, flicker, flash check, previews |
| FFmpeg 9.1 | Tested | Video input for `flash_check.py`, screen composite |
| Linux, macOS | Documented, not tested | Paths are portable; CI runs the Python and Node-free tests on Ubuntu |

## Behaviour measured in Blender 5.3.1

| Test | Result |
|---|---|
| Three additive planes, EEVEE Blended | Correct sum over the background |
| Same, EEVEE Dithered | The emission is absent; only the background shows |
| Three planes, Cycles, 8 transparent bounces | Correct |
| Twelve planes, Cycles, 8 bounces | Background lost, only nine layers counted |
| Twelve planes, Cycles, 32 bounces | Correct |
| Layer Weight, Facing, plane head on / tilted 60 degrees | 0.0 / 0.5 |

Blender 5.3.1 warns that `Material.use_nodes`, `World.use_nodes` and `Scene.compositing_node_group` are
deprecated for 6.0. The script will need updating for Blender 6.
