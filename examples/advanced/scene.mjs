// Product-film beat for a fictional speaker, "Orra One": a projector puck, a beam, scan points that
// assemble into a shell, a wireframe, a spec panel, a real foreground object in front of the
// projection, and light from the hologram falling on the set. Glitch timing comes from flicker.py.
import * as THREE from 'three';
import { HologramStage, addDepthPrepass, addHoldout, applyRecord, createCurvedPanel,
  createHologramMaterial, createPanelMaterial, createPointCloud, createProjectionCone,
  createShared, createWireMaterial, toBarycentric } from 'hologram/hologram-material.mjs';
import { drawPanel } from 'hologram/hud-panel.mjs';

const smooth = (a, b, x) => THREE.MathUtils.smoothstep(x, a, b);

// Profile of a squat cylindrical speaker: [radius, height] pairs revolved around Y. Densified so
// that per-vertex slice glitches have vertices to move.
function speakerGeometry() {
  const corners = [[0.001, -0.6], [0.34, -0.6], [0.42, -0.57], [0.46, -0.5], [0.46, -0.16],
    [0.43, -0.13], [0.46, -0.1], [0.46, 0.42], [0.43, 0.52], [0.34, 0.57], [0.3, 0.57], [0.28, 0.53],
    [0.001, 0.53]].map(([r, y]) => new THREE.Vector2(r, y));
  const profile = [corners[0]];
  for (let i = 1; i < corners.length; i++) {
    const steps = Math.max(1, Math.ceil(corners[i].distanceTo(corners[i - 1]) / 0.02));
    for (let k = 1; k <= steps; k++) profile.push(corners[i - 1].clone().lerp(corners[i], k / steps));
  }
  return new THREE.LatheGeometry(profile, 96);
}

export default async function setup({ canvas, width, height, timeline }) {
  const presets = await (await fetch('/templates/hologram-presets.json')).json();
  const spec = await (await fetch('/templates/hud-panel.json')).json();
  const preset = presets.presets['product-cyan'];

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false });
  renderer.setSize(width, height, false);
  const camera = new THREE.PerspectiveCamera(32, width / height, 0.1, 50);
  camera.position.set(0.15, 0.75, 6.2);
  camera.lookAt(0.15, 0.05, 0);

  // Plate: the real set. It is lit by a weak key and by the hologram itself.
  const plate = new THREE.Scene();
  plate.background = new THREE.Color('#05070b');
  plate.fog = new THREE.Fog('#05070b', 6.5, 12);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40),
    new THREE.MeshStandardMaterial({ color: '#5a616d', roughness: 0.6 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -1.62;
  const puck = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.58, 0.22, 96),
    new THREE.MeshStandardMaterial({ color: '#3b424d', metalness: 0.6, roughness: 0.35 }));
  puck.position.set(-0.55, -1.51, 0);
  const lens = new THREE.Mesh(new THREE.CircleGeometry(0.24, 64),
    new THREE.MeshBasicMaterial({ color: preset.rimColor }));
  lens.rotation.x = -Math.PI / 2;
  lens.position.set(-0.55, -1.398, 0);
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 3, 32),
    new THREE.MeshStandardMaterial({ color: '#b9a58a', metalness: 0.7, roughness: 0.35 }));
  stem.position.set(-0.86, -0.6, 1.1);
  stem.rotation.z = -0.22;
  const key = new THREE.DirectionalLight('#ffe9d0', 1.4);
  key.position.set(-3, 3, 4);
  const spill = new THREE.PointLight(preset.color, 0, 8, 2);
  spill.position.set(-0.55, -0.55, 0.35);
  plate.add(floor, puck, lens, stem, key, spill, new THREE.HemisphereLight('#1a2230', '#050505', 0.6));

  const holo = new THREE.Scene();
  addHoldout(holo, puck);
  addHoldout(holo, stem); // without this the projection would draw over the object in front of it

  const shared = createShared();
  shared.uViewportHeight.value = height;
  shared.uRevealRange.value.set(-0.71, 0.5); // world Y: must bracket the object
  const projected = new THREE.Group();
  projected.position.set(-0.55, -0.1, 0);
  const geometry = speakerGeometry();
  const shell = new THREE.Mesh(geometry, createHologramMaterial(shared, preset,
    { scanFreq: 34, scanSpeed: 2, glitchShift: 0.1 }));
  addDepthPrepass(shell);
  // Grille rings and the top dial give the shell a product silhouette and interior structure.
  const ringMaterial = createHologramMaterial(shared, preset,
    { scanFreq: 34, scanSpeed: 2, glitchShift: 0.1, opacity: 0.7 });
  const rings = [-0.45, -0.38, -0.31, -0.24, 0.585].map((y) => {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(y > 0 ? 0.2 : 0.465, 0.008, 8, 128), ringMaterial);
    ring.rotation.x = Math.PI / 2;
    ring.position.y = y;
    return ring;
  });
  const wire = new THREE.Mesh(toBarycentric(new THREE.IcosahedronGeometry(0.86, 1)),
    createWireMaterial(shared, preset, { widthPx: 1.4, gain: 0.16 }));
  const points = createPointCloud(shared, preset, geometry, { count: 2600, seed: 11, size: 0.012, gain: 0.5 });
  projected.add(shell, ...rings, wire, points);
  const cone = createProjectionCone(shared, preset,
    { radiusBottom: 0.22, radiusTop: 0.6, height: 0.9, gain: 0.3 });
  cone.position.set(-0.55, -0.95, 0);
  holo.add(projected, cone);

  const art = document.createElement('canvas');
  art.width = 1024;
  art.height = 768;
  const ctx = art.getContext('2d');
  const texture = new THREE.CanvasTexture(art);
  texture.anisotropy = 8;
  const panel = new THREE.Mesh(createCurvedPanel(1.7, 1.275, 4),
    createPanelMaterial(shared, preset, texture, { gain: 1.15 }));
  panel.position.set(1.4, 0.05, 0.1);
  panel.rotation.y = -0.28;
  holo.add(panel);

  const stage = new HologramStage(renderer, plate, holo, camera,
    { width, height, bloom: 0.5, bloomThreshold: 0.75 });

  return {
    renderFrame(index, seconds, record) {
      shared.uTime.value = seconds;
      if (record) applyRecord(shared, record);
      // Build order: beam, points, shell, then data. One new thing at a time.
      const on = timeline ? record.reveal : 1;
      cone.visible = seconds > 0.1;
      points.material.uniforms.uAssemble.value = smooth(0.2, 1.4, seconds);
      const built = smooth(1.0, 2.0, seconds);
      shared.uReveal.value = built * on;
      rings.forEach((ring) => { ring.visible = shared.uReveal.value > 0.5; });
      // Scan points hand over to the shell; left at full strength they bury its form.
      points.material.uniforms.uGain.value = 0.55 - 0.4 * built;
      wire.visible = seconds > 1.5;
      points.visible = on > 0.02;
      panel.visible = seconds > 1.9;
      drawPanel(ctx, art.width, art.height, spec, smooth(1.9, 3.0, seconds));
      texture.needsUpdate = true;
      projected.rotation.y = seconds * 0.45;
      wire.rotation.y = -seconds * 0.7;
      // Spill light and lens follow the flicker, or the set and the projection feel unrelated.
      const energy = shared.uIntensity.value * smooth(0.1, 0.9, seconds) * (0.35 + 0.65 * on);
      spill.intensity = 5 * energy;
      lens.material.color.set(preset.rimColor).multiplyScalar(0.15 + 1.6 * energy);
      stage.render(record);
    },
  };
}
