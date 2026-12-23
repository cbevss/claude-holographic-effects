// A curved HUD panel beside a wireframe of the thing it describes. Type is the constraint: the panel
// is validated for on-screen cap height before anything is rendered.
import * as THREE from 'three';
import { HologramStage, applyRecord, createCurvedPanel, createPanelMaterial, createShared,
  createWireMaterial, toBarycentric } from 'hologram/hologram-material.mjs';
import { drawPanel, validatePanel } from 'hologram/hud-panel.mjs';

export default async function setup({ canvas, width, height, params }) {
  const presets = await (await fetch('/templates/hologram-presets.json')).json();
  const spec = await (await fetch('/templates/hud-panel.json')).json();
  const preset = presets.presets[params.bright ? 'bright-plate' : 'product-cyan'];

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false });
  renderer.setSize(width, height, false);
  const camera = new THREE.PerspectiveCamera(30, width / height, 0.1, 50);
  camera.position.set(0, 0, 6);

  const panelW = 2.4, panelH = 1.8;
  // On-screen size of the panel at the delivery resolution of 1080 lines, not the preview size.
  const screenPx = panelH * 1080 / (2 * camera.position.z * Math.tan(THREE.MathUtils.degToRad(15)));
  const problems = validatePanel(spec, screenPx);
  if (problems.length) throw new Error(`panel: ${problems.join('; ')}`);

  const art = document.createElement('canvas');
  art.width = 1024;
  art.height = Math.round(1024 * panelH / panelW);
  const ctx = art.getContext('2d');
  const texture = new THREE.CanvasTexture(art);
  texture.anisotropy = 8;

  const plate = new THREE.Scene();
  plate.background = new THREE.Color(params.bright ? '#d8dadd' : '#05070b');
  const holo = new THREE.Scene();
  const shared = createShared();
  shared.uViewportHeight.value = height;
  shared.uRevealRange.value.set(-1, 1);

  const panel = new THREE.Mesh(createCurvedPanel(panelW, panelH, 5),
    createPanelMaterial(shared, preset, texture,
      params.bright ? { backing: 0.8, color: '#d8f3ff', gain: 1 } : {}));
  panel.position.set(0.95, 0, 0);
  panel.rotation.y = -0.2;
  holo.add(panel);

  const device = new THREE.Mesh(toBarycentric(new THREE.IcosahedronGeometry(0.72, 2)),
    createWireMaterial(shared, preset, { widthPx: 2, gain: params.bright ? 0.6 : 1.1, occlusion: params.bright ? 0.9 : 0 }));
  device.position.set(-1.45, 0, 0);
  holo.add(device);

  const stage = new HologramStage(renderer, plate, holo, camera,
    params.bright ? { width, height, bloom: 0.1, bloomThreshold: 1 } : { width, height, bloom: 0.35 });
  return {
    renderFrame(index, seconds, record) {
      shared.uTime.value = seconds;
      if (record) applyRecord(shared, record);
      drawPanel(ctx, art.width, art.height, spec, Math.min(1, seconds / 1.2));
      texture.needsUpdate = true;
      device.rotation.set(0.35, seconds * 0.5, 0);
      stage.render(record);
    },
  };
}
