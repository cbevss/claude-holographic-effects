// Smallest useful hologram: one solid-shelled mesh with rim light and world-space scanlines.
import * as THREE from 'three';
import { HologramStage, addDepthPrepass, applyRecord, createHologramMaterial, createShared }
  from 'hologram/hologram-material.mjs';

export default async function setup({ canvas, width, height, params }) {
  const presets = await (await fetch('/templates/hologram-presets.json')).json();
  const preset = presets.presets[params.preset ?? 'product-cyan'];

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false });
  renderer.setSize(width, height, false);
  const camera = new THREE.PerspectiveCamera(35, width / height, 0.1, 50);
  camera.position.set(0, 0.6, 4.6);
  camera.lookAt(0, 0, 0);

  const plate = new THREE.Scene();
  plate.background = new THREE.Color(params.background ?? '#04070d');
  const holo = new THREE.Scene();

  const shared = createShared();
  shared.uViewportHeight.value = height;
  shared.uRevealRange.value.set(-1.1, 1.1);
  // 30 lines per unit is a 12 px pitch at 1080 lines (6 px at 540): plan_hologram.py --distance 4.64 --fov 35 --pitch 12
  const material = createHologramMaterial(shared, preset,
    { scanFreq: params.scanFreq ?? 30, scanSpeed: 2 });
  const mesh = new THREE.Mesh(new THREE.TorusKnotGeometry(0.68, 0.22, 360, 64), material);
  if (params.prepass !== false) addDepthPrepass(mesh);
  holo.add(mesh);

  const stage = new HologramStage(renderer, plate, holo, camera,
    { width, height, bloom: params.bloom ?? 0.45, bloomThreshold: params.bloomThreshold ?? 0.8 });
  return {
    renderFrame(index, seconds, record) {
      shared.uTime.value = seconds;
      if (record) applyRecord(shared, record);
      mesh.rotation.y = 0.5 + seconds * 0.6;
      stage.render(record);
    },
  };
}
