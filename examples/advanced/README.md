# Advanced: a product-film beat

Five seconds for a fictional speaker: beam on, scan points assemble, the shell builds upwards, the panel
arrives, one glitch, shutdown. A rod in front of the projection is covered by a holdout, and a point light
on the set follows the flicker.

`timeline.json` is committed and was produced by:

```bash
python scripts/flicker.py --seed 7 --seconds 5 --fps 25 --boot 0.4 --shutdown 0.3 --quiet 2.6:4.2 --out examples/advanced/timeline.json
```

Render, check and preview:

```bash
node scripts/render_web.mjs --scene examples/advanced/scene.mjs --modules examples/node_modules --timeline examples/advanced/timeline.json --width 640 --height 360 --frames 0:125 --out out/advanced
python scripts/flash_check.py out/advanced --fps 25
python scripts/make_preview.py loop out/advanced out/advanced.webp --width 480 --step 2 --quality 62
```

The same beat in Blender, frame 86:

```bash
blender -b -t 4 --python-exit-code 1 --python scripts/blender_hologram.py -- --timeline examples/advanced/timeline.json --frame 86 --out out/blender.png
```

The Blender version has no panel and dims slices instead of displacing them.

Expected: 125 PNGs; the flash check reports `"pass": true`.

Status: Tested. three 0.188.0, Chrome headless with SwiftShader; Blender 5.3.1 Cycles CPU and EEVEE; Windows 11.
