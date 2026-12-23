# Intermediate: spec panel beside a wireframe

A curved panel drawn from `templates/hud-panel.json` next to a barycentric wireframe. The scene refuses to
render if the label cap height at 1080 lines is under 14 px or a row value is outside 0 to 1.

```bash
node scripts/render_web.mjs --scene examples/intermediate/scene.mjs --modules examples/node_modules --out out/intermediate --time 2
```

Expected: `out/intermediate/frame_0050.png` with bars filled and numbers settled (they animate over the
first 1.2 s). Add `--params "{\"bright\":true}"` for the same shot on a light plate: the panel gets a
`backing` that dims the plate behind the type, the wires occlude, and bloom is almost off (sixth panel of
`assets/previews/web-stills.jpg`).

Status: Tested. three 0.188.0, playwright-core 1.66.1, Chrome headless with SwiftShader, Windows 11.
