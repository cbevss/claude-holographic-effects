# Basic: a solid hologram

One torus knot with rim light, world-space scanlines, a slow sweep band and a depth prepass, so only the
front shell is lit.

From the skill root, after `npm install` in `examples/`:

```bash
node scripts/render_web.mjs --scene examples/basic/scene.mjs --modules examples/node_modules --out out/basic --time 0.4
```

Expected: `out/basic/frame_0010.png`, 960 x 540, a cyan knot with bright edges and dim faces. Add
`--params "{\"prepass\":false}"` to see the interior pile-up the prepass prevents (second panel of
`assets/previews/web-stills.jpg`), or
`--params "{\"preset\":\"bright-plate\",\"background\":\"#d8dadd\",\"bloom\":0.1,\"bloomThreshold\":1}"` for the
light studio version (fifth panel).

Status: Tested. three 0.188.0, playwright-core 1.66.1, Chrome headless with SwiftShader, Windows 11.
