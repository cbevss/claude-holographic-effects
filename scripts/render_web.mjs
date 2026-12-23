#!/usr/bin/env node
// Render a Three.js hologram scene to PNG frames in headless Chrome, one deterministic frame at a time.
//
//   node render_web.mjs --scene examples/basic/scene.mjs --modules examples/node_modules --out out/basic
//
// The scene module default-exports  async setup({ canvas, width, height, fps, timeline, params })
// and returns { renderFrame(index, seconds, record) }. It may import 'three', 'three/addons/...'
// and 'hologram/...' (this scripts folder). /templates/... falls back to the templates beside this
// folder when --root has no such file, so a scene in another project can fetch the presets.
import { createServer } from 'node:http';
import { mkdirSync, readFileSync, writeFileSync, existsSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, extname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

const HELP = `usage: node render_web.mjs --scene FILE --out DIR [options]
  --scene FILE      scene module (inside --root)
  --out DIR         folder for frame_0000.png ...
  --root DIR        folder served to the page (default: current directory)
  --modules DIR     node_modules holding three and playwright-core (default: ROOT/node_modules)
  --width N         default 960
  --height N        default 540
  --fps N           default: the rate of --timeline, else 25
  --frames A:B      half-open frame range (default 0:1)
  --time S          render one frame at S seconds instead of --frames
  --timeline FILE   JSON from flicker.py
  --params JSON     passed to the scene
  --channel NAME    browser channel: chrome (default) or msedge
  --gpu             use the real GPU (default: SwiftShader, slower but repeatable)
`;

const options = {
  scene: { type: 'string' }, out: { type: 'string' }, root: { type: 'string', default: '.' },
  modules: { type: 'string' }, width: { type: 'string', default: '960' },
  height: { type: 'string', default: '540' }, fps: { type: 'string' },
  frames: { type: 'string', default: '0:1' }, time: { type: 'string' }, timeline: { type: 'string' },
  params: { type: 'string', default: '{}' }, channel: { type: 'string', default: 'chrome' },
  gpu: { type: 'boolean', default: false }, help: { type: 'boolean', default: false },
};
let a;
try { a = parseArgs({ options }).values; } catch (error) { console.error(error.message); process.exit(2); }

if (a.help) { process.stdout.write(HELP); process.exit(0); }
const die = (message) => { console.error(message); process.exit(2); };
if (!a.scene || !a.out) die(HELP);

const root = resolve(a.root);
const modules = resolve(a.modules ?? join(root, 'node_modules'));
const scripts = dirname(fileURLToPath(import.meta.url));
const skill = dirname(scripts);
const scene = resolve(a.scene);
if (!existsSync(scene)) die(`scene not found: ${a.scene}`);
const sceneUrl = relative(root, scene).split(sep).join('/');
if (sceneUrl.startsWith('..')) die('--scene must be inside --root');
if (!existsSync(join(modules, 'three'))) die(`three is not installed in ${modules}; run npm install, or pass --modules`);

const require = createRequire(pathToFileURL(join(modules, 'noop.js')));
let chromium;
try { ({ chromium } = require('playwright-core')); } catch { die(`playwright-core is not installed in ${modules}`); }

const timeline = a.timeline ? JSON.parse(readFileSync(a.timeline, 'utf8')) : null;
const fps = Number(a.fps ?? timeline?.fps ?? 25), width = Number(a.width), height = Number(a.height);
if (!(fps > 0 && width > 0 && height > 0)) die('--fps, --width and --height must be positive numbers');
if (timeline && Math.abs(timeline.fps - fps) > 1e-3) {
  die(`the timeline is ${timeline.fps} fps but --fps is ${fps}: regenerate it with flicker.py --fps ${fps}`);
}
let [first, last] = a.frames.split(':').map(Number);
if (a.time !== undefined) { first = Math.round(Number(a.time) * fps); last = first + 1; }
if (!(last > first)) die('--frames must be A:B with B greater than A');

const page_html = `<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#000}</style>
<canvas id="c" width="${width}" height="${height}"></canvas>
<script type="importmap">{"imports":{"three":"/__modules/three/build/three.module.js",
"three/addons/":"/__modules/three/examples/jsm/","hologram/":"/__scripts/"}}</script>
<script type="module">
import setup from '/${sceneUrl}';
const canvas = document.getElementById('c');
const timeline = ${JSON.stringify(timeline)};
const api = await setup({ canvas, width: ${width}, height: ${height}, fps: ${fps}, timeline, params: ${a.params} });
window.renderFrame = async (i) => {
  const record = timeline ? timeline.frames[Math.min(i, timeline.frames.length - 1)] : null;
  await api.renderFrame(i, i / ${fps}, record);
  return canvas.toDataURL('image/png');
};
</script>`;

const TYPES = { '.mjs': 'text/javascript', '.js': 'text/javascript', '.json': 'application/json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary' };
const inside = (base, path) => {
  const full = resolve(base, '.' + path);
  return full.startsWith(base + sep) && existsSync(full) && statSync(full).isFile() ? full : null;
};
const server = createServer((request, response) => {
  const path = decodeURIComponent(new URL(request.url, 'http://x').pathname);
  if (path === '/__page') { response.writeHead(200, { 'content-type': 'text/html' }); return response.end(page_html); }
  if (path === '/favicon.ico') { response.writeHead(204); return response.end(); }
  const file = path.startsWith('/__modules/') ? inside(modules, path.slice('/__modules'.length))
    : path.startsWith('/__scripts/') ? inside(scripts, path.slice('/__scripts'.length))
      : inside(root, path) ?? (path.startsWith('/templates/') ? inside(skill, path) : null);
  if (!file) { response.writeHead(404); return response.end('not found'); }
  response.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
  response.end(readFileSync(file));
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));

const args = a.gpu ? [] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
const browser = await chromium.launch({ channel: a.channel, headless: true, args });
let failed = false;
try {
  const page = await browser.newPage({ viewport: { width, height } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`http://127.0.0.1:${server.address().port}/__page`);
  await page.waitForFunction(() => typeof window.renderFrame === 'function', null, { timeout: 30000 })
    .catch(() => { throw new Error(errors.join('\n') || 'the scene did not finish setting up in 30 s'); });
  mkdirSync(a.out, { recursive: true });
  for (let i = first; i < last; i++) {
    const url = await page.evaluate((n) => window.renderFrame(n), i);
    writeFileSync(join(a.out, `frame_${String(i).padStart(4, '0')}.png`), Buffer.from(url.split(',')[1], 'base64'));
    if (errors.length) throw new Error(errors.join('\n'));
  }
  console.log(`rendered ${last - first} frame(s) to ${a.out}`);
} catch (error) {
  console.error(error.message);
  failed = true;
} finally {
  await browser.close();
  server.close();
}
process.exit(failed ? 1 : 0);
