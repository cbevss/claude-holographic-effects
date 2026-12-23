// Hologram materials and stage for Three.js r188 with WebGLRenderer (WebGL 2).
// ShaderMaterial does not run on WebGPURenderer; port to TSL for that renderer.
//
// Blending: every material outputs premultiplied light and uses ONE, ONE_MINUS_SRC_ALPHA.
// With alpha 0 that is pure additive light; raising uOcclusion lets the hologram dim what is behind
// it, which is the only way it can stay readable over a bright plate.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

export const REFERENCE_HEIGHT = 1080; // pixel quantities below are given at this frame height

/** Uniform objects shared by every hologram material, so one update moves them all. */
export function createShared() {
  return {
    uTime: { value: 0 },
    uIntensity: { value: 1 },
    uGlitch: { value: 0 },
    uGlitchSeed: { value: 0 },
    uReveal: { value: 1 },
    uRevealRange: { value: new THREE.Vector2(-1, 1) }, // world Y where the build starts and ends
    uViewportHeight: { value: REFERENCE_HEIGHT },
  };
}

/** Copy one record of a flicker.py timeline into the shared uniforms. */
export function applyRecord(shared, record) {
  shared.uIntensity.value = record.intensity;
  shared.uGlitch.value = record.glitch;
  shared.uGlitchSeed.value = record.seed;
  shared.uReveal.value = record.reveal;
}

const COMMON = /* glsl */ `
  #ifndef PI
  #define PI 3.141592653589793
  #endif
  #define TAU 6.283185307179586
  // Integer hash: identical on every GPU, unlike fract(sin(x) * 43758.5453).
  float hash11(float a, float b) {
    uint x = uint(int(a) + 32768) * 1597334677u ^ uint(int(b) + 32768) * 3812015801u;
    x = (x ^ (x >> 16u)) * 2246822519u;
    return float(x ^ (x >> 13u)) / 4294967295.0;
  }
`;

const REVEAL = /* glsl */ `
  uniform float uReveal;
  uniform vec2 uRevealRange;
  // x: visibility, y: bright leading edge
  vec2 revealAt(float y) {
    if (uReveal >= 1.0) return vec2(1.0, 0.0);
    float span = uRevealRange.y - uRevealRange.x;
    float d = (uRevealRange.x + span * uReveal - y) / span;
    return vec2(step(0.0, d), step(0.0, d) * (1.0 - smoothstep(0.0, 0.04, d)));
  }
`;

const SURFACE_VERTEX = /* glsl */ `
  uniform float uGlitch, uGlitchSeed, uGlitchShift, uSliceFreq;
  varying vec3 vWorld;
  varying vec3 vView;
  varying vec3 vNormalView;
  ${COMMON}
  void main() {
    vec4 world = modelMatrix * vec4(position, 1.0);
    vWorld = world.xyz;
    vec4 view = viewMatrix * world;
    if (uGlitch > 0.0) {
      float slice = floor(world.y * uSliceFreq);
      if (hash11(slice, uGlitchSeed) > 1.0 - 0.35 * uGlitch) {
        view.x += (hash11(slice + 101.0, uGlitchSeed) * 2.0 - 1.0) * uGlitchShift * uGlitch;
      }
    }
    vView = view.xyz;
    vNormalView = normalMatrix * normal;
    gl_Position = projectionMatrix * view;
  }
`;

const SURFACE_FRAGMENT = /* glsl */ `
  uniform vec3 uColor, uRimColor, uScanAxis;
  uniform float uTime, uIntensity, uBase, uRim, uRimPower, uScanFreq, uScanSpeed, uScanDepth;
  uniform float uBandFreq, uBandSpeed, uBandGain, uOcclusion, uOpacity;
  varying vec3 vWorld;
  varying vec3 vView;
  varying vec3 vNormalView;
  ${COMMON}
  ${REVEAL}
  void main() {
    vec2 rev = revealAt(vWorld.y);
    if (rev.x == 0.0) discard;

    vec3 n = normalize(vNormalView) * (gl_FrontFacing ? 1.0 : -1.0);
    vec3 v = isOrthographic ? vec3(0.0, 0.0, 1.0) : normalize(-vView);
    float rim = pow(1.0 - min(abs(dot(n, v)), 1.0), uRimPower);

    // World-space scanlines with the exact box filter of a sine: sin(pi w) / (pi w).
    float cycles = dot(vWorld, uScanAxis) * uScanFreq;
    float w = fwidth(cycles);
    float gain = w < 1e-4 ? 1.0 : (w < 1.0 ? sin(PI * w) / (PI * w) : 0.0);
    float wave = 0.5 + 0.5 * gain * sin(TAU * fract(cycles - uTime * uScanSpeed));
    float scan = 1.0 - uScanDepth * (1.0 - wave);

    // A slow wide band reads as a refresh sweep and survives video encoding.
    float p = fract(vWorld.y * uBandFreq - uTime * uBandSpeed);
    float band = smoothstep(0.0, 0.06, p) * (1.0 - smoothstep(0.06, 0.3, p)) * uBandGain;

    vec3 light = uColor * (uBase + band * 0.4) + uRimColor * (rim * uRim + rev.y * 2.0);
    light *= scan * uIntensity * uOpacity;
    float alpha = clamp(uOcclusion * (0.35 + rim) * uOpacity, 0.0, 1.0);
    gl_FragColor = vec4(light, alpha);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

function premultipliedOver(material) {
  material.transparent = true;
  material.depthWrite = false;
  material.blending = THREE.CustomBlending;
  material.blendSrc = THREE.OneFactor;
  material.blendDst = THREE.OneMinusSrcAlphaFactor;
  material.blendSrcAlpha = THREE.OneFactor;
  material.blendDstAlpha = THREE.OneMinusSrcAlphaFactor;
  return material;
}

/**
 * Surface shell. preset is one entry of templates/hologram-presets.json.
 * scanFreq is in cycles per world unit: get it from plan_hologram.py.
 */
export function createHologramMaterial(shared, preset, options = {}) {
  const o = { scanFreq: 30, scanSpeed: 2, bandFreq: 0.45, bandSpeed: 0.5, sliceFreq: 14,
    glitchShift: 0.12, opacity: 1, side: THREE.DoubleSide, ...options };
  return premultipliedOver(new THREE.ShaderMaterial({
    name: 'HologramSurface',
    uniforms: {
      ...shared,
      uColor: { value: new THREE.Color(preset.color) },
      uRimColor: { value: new THREE.Color(preset.rimColor) },
      uBase: { value: preset.base },
      uRim: { value: preset.rim },
      uRimPower: { value: preset.rimPower },
      uScanDepth: { value: preset.scanDepth },
      uBandGain: { value: preset.bandGain },
      uOcclusion: { value: preset.occlusion },
      uOpacity: { value: o.opacity },
      uScanAxis: { value: new THREE.Vector3(0, 1, 0) },
      uScanFreq: { value: o.scanFreq },
      uScanSpeed: { value: o.scanSpeed },
      uBandFreq: { value: o.bandFreq },
      uBandSpeed: { value: o.bandSpeed },
      uSliceFreq: { value: o.sliceFreq },
      uGlitchShift: { value: o.glitchShift },
    },
    vertexShader: SURFACE_VERTEX,
    fragmentShader: SURFACE_FRAGMENT,
    side: o.side,
    forceSinglePass: true, // additive light is order independent, so one draw call is enough
  }));
}

/**
 * Depth-only copy of a mesh so that only its front shell is lit. It stays in the transparent list
 * (renderOrder 1, hologram at 2): in the opaque list it would punch holes in opaque objects behind.
 */
export function addDepthPrepass(mesh) {
  const material = mesh.material.clone();
  material.uniforms = mesh.material.uniforms;
  Object.assign(material, { colorWrite: false, depthWrite: true, blending: THREE.NoBlending });
  const prepass = new THREE.Mesh(mesh.geometry, material);
  prepass.renderOrder = 1;
  mesh.renderOrder = 2;
  mesh.add(prepass);
  return prepass;
}

/** Non-indexed copy with a barycentric attribute, for wireframes with a real pixel width. */
export function toBarycentric(geometry) {
  const flat = geometry.index ? geometry.toNonIndexed() : geometry.clone();
  const count = flat.attributes.position.count;
  const bary = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) bary[i * 3 + (i % 3)] = 1;
  flat.setAttribute('aBary', new THREE.BufferAttribute(bary, 3));
  return flat;
}

export function createWireMaterial(shared, preset, { widthPx = 1.5, gain = 0.8, occlusion = 0 } = {}) {
  return premultipliedOver(new THREE.ShaderMaterial({
    name: 'HologramWire',
    uniforms: { ...shared, uColor: { value: new THREE.Color(preset.color) },
      uWidth: { value: widthPx }, uGain: { value: gain }, uOcclusion: { value: occlusion } },
    vertexShader: /* glsl */ `
      attribute vec3 aBary;
      varying vec3 vBary;
      varying float vY;
      void main() {
        vBary = aBary;
        vec4 world = modelMatrix * vec4(position, 1.0);
        vY = world.y;
        gl_Position = projectionMatrix * viewMatrix * world;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform float uIntensity, uWidth, uGain, uOcclusion, uViewportHeight;
      varying vec3 vBary;
      varying float vY;
      ${REVEAL}
      void main() {
        vec2 rev = revealAt(vY);
        float width = uWidth * uViewportHeight / ${REFERENCE_HEIGHT}.0;
        vec3 d = fwidth(vBary);
        vec3 a = smoothstep(d * max(width - 0.5, 0.0), d * (width + 0.5), vBary);
        float line = 1.0 - min(min(a.x, a.y), a.z);
        if (line * rev.x <= 0.0) discard;
        gl_FragColor = vec4(uColor * line * uGain * uIntensity * (1.0 + rev.y * 3.0), uOcclusion * line);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    side: THREE.DoubleSide,
    forceSinglePass: true,
  }));
}

export function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Area-weighted, seeded surface sampling: the same scan points on every run. */
export function sampleSurface(geometry, count, seed = 1) {
  const flat = geometry.index ? geometry.toNonIndexed() : geometry;
  const p = flat.attributes.position;
  const triangles = p.count / 3;
  const cumulative = new Float64Array(triangles);
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const tri = new THREE.Triangle(a, b, c);
  let total = 0;
  for (let t = 0; t < triangles; t++) {
    a.fromBufferAttribute(p, t * 3);
    b.fromBufferAttribute(p, t * 3 + 1);
    c.fromBufferAttribute(p, t * 3 + 2);
    total += tri.getArea();
    cumulative[t] = total;
  }
  const random = mulberry32(seed);
  const positions = new Float32Array(count * 3);
  const randoms = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    const target = random() * total;
    let lo = 0, hi = triangles - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (cumulative[mid] < target) lo = mid + 1; else hi = mid;
    }
    a.fromBufferAttribute(p, lo * 3);
    b.fromBufferAttribute(p, lo * 3 + 1);
    c.fromBufferAttribute(p, lo * 3 + 2);
    const root = Math.sqrt(random()), v = random();
    const wa = 1 - root, wb = root * (1 - v), wc = root * v;
    positions[i * 3] = a.x * wa + b.x * wb + c.x * wc;
    positions[i * 3 + 1] = a.y * wa + b.y * wb + c.y * wc;
    positions[i * 3 + 2] = a.z * wa + b.z * wb + c.z * wc;
    randoms[i] = random();
  }
  return { positions, randoms };
}

/** size is the point diameter in world units; points under one pixel dim instead of popping. */
export function createPointCloud(shared, preset, geometry, { count = 6000, seed = 1, size = 0.012,
  gain = 0.9, scatter = 0.6 } = {}) {
  const sample = sampleSurface(geometry, count, seed);
  const cloud = new THREE.BufferGeometry();
  cloud.setAttribute('position', new THREE.BufferAttribute(sample.positions, 3));
  cloud.setAttribute('aRandom', new THREE.BufferAttribute(sample.randoms, 1));
  const material = premultipliedOver(new THREE.ShaderMaterial({
    name: 'HologramPoints',
    uniforms: { ...shared, uColor: { value: new THREE.Color(preset.rimColor) },
      uSize: { value: size }, uGain: { value: gain }, uScatter: { value: scatter },
      uAssemble: { value: 1 } },
    vertexShader: /* glsl */ `
      uniform float uSize, uScatter, uAssemble, uViewportHeight, uTime;
      attribute float aRandom;
      varying float vGain;
      varying float vY;
      void main() {
        // Points arrive at different times; before arrival they sit outwards and below.
        float t = clamp((uAssemble * 1.6 - aRandom * 0.6), 0.0, 1.0);
        t = t * t * (3.0 - 2.0 * t);
        vec3 away = position * (1.0 + uScatter * aRandom) - vec3(0.0, uScatter, 0.0);
        vec4 world = modelMatrix * vec4(mix(away, position, t), 1.0);
        vY = world.y;
        vec4 view = viewMatrix * world;
        gl_Position = projectionMatrix * view;
        float px = uSize * projectionMatrix[1][1] * uViewportHeight * 0.5 / -view.z;
        gl_PointSize = max(px, 1.0);
        float twinkle = 0.75 + 0.25 * sin(uTime * 3.0 + aRandom * 40.0);
        vGain = min(px * px, 1.0) * t * twinkle;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform float uIntensity, uGain;
      varying float vGain;
      varying float vY;
      ${REVEAL}
      void main() {
        vec2 rev = revealAt(vY);
        float disc = 1.0 - smoothstep(0.3, 0.5, length(gl_PointCoord - 0.5));
        if (disc * rev.x <= 0.0) discard;
        gl_FragColor = vec4(uColor * disc * vGain * uGain * uIntensity, 0.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  }));
  const points = new THREE.Points(cloud, material);
  points.frustumCulled = false; // the scattered state leaves the bounding sphere
  return points;
}

/** Projector beam as a shell: brightest through its middle, fading out at the silhouette and top. */
export function createProjectionCone(shared, preset, { radiusBottom = 0.25, radiusTop = 1.1,
  height = 1.8, gain = 0.22 } = {}) {
  const geometry = new THREE.CylinderGeometry(radiusTop, radiusBottom, height, 96, 1, true);
  const material = premultipliedOver(new THREE.ShaderMaterial({
    name: 'HologramCone',
    uniforms: { ...shared, uColor: { value: new THREE.Color(preset.color) }, uGain: { value: gain } },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      varying vec3 vView;
      varying vec3 vNormalView;
      void main() {
        vUv = uv;
        vec4 view = modelViewMatrix * vec4(position, 1.0);
        vView = view.xyz;
        vNormalView = normalMatrix * normal;
        gl_Position = projectionMatrix * view;
      }`,
    fragmentShader: /* glsl */ `
      #define TAU 6.283185307179586
      uniform vec3 uColor;
      uniform float uTime, uIntensity, uGain, uReveal;
      varying vec2 vUv;
      varying vec3 vView;
      varying vec3 vNormalView;
      void main() {
        float facing = abs(dot(normalize(vNormalView), normalize(-vView)));
        // Whole numbers of streaks around the cone keep the seam invisible.
        float streak = 0.75 + 0.15 * sin(TAU * (vUv.x * 23.0 + uTime * 0.25))
                            + 0.10 * sin(TAU * (vUv.x * 41.0 - uTime * 0.5));
        // MSAA can extrapolate vUv.y past 1 at the rim; pow of a negative is NaN and draws black dots.
        float a = pow(facing, 2.0) * pow(max(1.0 - vUv.y, 0.0), 1.6) * streak;
        gl_FragColor = vec4(uColor * a * uGain * uIntensity * min(uReveal * 4.0, 1.0), 0.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    side: THREE.DoubleSide,
    forceSinglePass: true,
  }));
  return new THREE.Mesh(geometry, material);
}

/** Flat interface panel bent around the viewer. */
export function createCurvedPanel(width, height, radius, segments = 64) {
  const geometry = new THREE.PlaneGeometry(width, height, segments, 1);
  const p = geometry.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const angle = p.getX(i) / radius;
    p.setXYZ(i, Math.sin(angle) * radius, p.getY(i), radius * (1 - Math.cos(angle)));
  }
  geometry.computeVertexNormals();
  return geometry;
}

/**
 * Panel art (white and grey on transparent) tinted and lit as a hologram. Scanlines are in screen
 * pixels and shallow, because type has to stay readable. occlusion dims the plate behind the drawn
 * strokes only; backing dims it behind the whole panel, which type over a bright plate needs (0.7 to 0.85).
 */
export function createPanelMaterial(shared, preset, texture, { pitchPx = 6, depth = 0.16,
  gain = 1.25, occlusion = 0.35, backing = 0, color = preset.rimColor } = {}) {
  return premultipliedOver(new THREE.ShaderMaterial({
    name: 'HologramPanel',
    uniforms: { ...shared, uMap: { value: texture }, uColor: { value: new THREE.Color(color) },
      uPitch: { value: pitchPx }, uDepth: { value: depth }, uGain: { value: gain },
      uOcclusion: { value: occlusion }, uBacking: { value: backing } },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform sampler2D uMap;
      uniform vec3 uColor;
      uniform float uTime, uIntensity, uReveal, uPitch, uDepth, uGain, uOcclusion, uBacking, uViewportHeight;
      varying vec2 vUv;
      void main() {
        if (vUv.y > uReveal) discard;
        vec4 art = texture2D(uMap, vUv);
        float pitch = max(uPitch * uViewportHeight / ${REFERENCE_HEIGHT}.0, 3.0);
        float scan = 1.0 - uDepth * (0.5 - 0.5 * sin(6.2831853 * (gl_FragCoord.y / pitch - uTime * 2.0)));
        vec3 light = art.rgb * art.a * uColor * uGain * scan * uIntensity;
        gl_FragColor = vec4(light, max(uOcclusion * art.a, uBacking));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    side: THREE.DoubleSide,
    forceSinglePass: true,
  }));
}

const COMPOSITE = {
  name: 'HologramComposite',
  uniforms: {
    tBase: { value: null }, tHolo: { value: null }, uResolution: { value: new THREE.Vector2() },
    uChromaPx: { value: 0 }, uGlitch: { value: 0 }, uGlitchSeed: { value: 0 },
    uSlicePx: { value: 14 }, uShiftPx: { value: 40 }, uJitterPx: { value: new THREE.Vector2() },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
  fragmentShader: /* glsl */ `
    uniform sampler2D tBase, tHolo;
    uniform vec2 uResolution, uJitterPx;
    uniform float uChromaPx, uGlitch, uGlitchSeed, uSlicePx, uShiftPx;
    varying vec2 vUv;
    ${COMMON}
    void main() {
      vec2 uv = vUv - uJitterPx / uResolution;
      if (uGlitch > 0.0) {
        float slice = floor(gl_FragCoord.y / uSlicePx);
        if (hash11(slice, uGlitchSeed) > 1.0 - 0.3 * uGlitch) {
          uv.x += (hash11(slice + 101.0, uGlitchSeed) * 2.0 - 1.0) * uShiftPx * uGlitch / uResolution.x;
        }
      }
      vec2 split = vec2(uChromaPx / uResolution.x, 0.0);
      vec4 holo = texture2D(tHolo, uv);
      holo.r = texture2D(tHolo, uv + split).r;
      holo.b = texture2D(tHolo, uv - split).b;
      vec3 base = texture2D(tBase, vUv).rgb;
      gl_FragColor = vec4(base * (1.0 - holo.a) + holo.rgb, 1.0);
    }`,
};

/**
 * Plate and hologram are rendered to separate linear half-float targets, so chroma split and slice
 * glitches touch only the hologram. Put a holdout (see addHoldout) in holoScene for every opaque
 * object that can pass in front of it. Bloom runs after the composite, then OutputPass applies
 * tone mapping and the sRGB transfer. width and height are drawing-buffer pixels: with a device pixel
 * ratio, pass renderer.getDrawingBufferSize(), not CSS pixels. Sets renderer.toneMapping.
 */
export class HologramStage {
  constructor(renderer, plateScene, holoScene, camera, { width, height, bloom = 0.45,
    bloomRadius = 0.35, bloomThreshold = 0.8 }) {
    Object.assign(this, { renderer, plateScene, holoScene, camera, height });
    const target = () => new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, samples: 4 });
    this.plate = target();
    this.holo = target();
    renderer.toneMapping = THREE.NeutralToneMapping; // keeps saturated hues that AgX and ACES pull towards white
    this.composer = new EffectComposer(renderer);
    this.composer.setPixelRatio(1);
    this.composer.setSize(width, height);
    this.composite = new ShaderPass(COMPOSITE, 'unused');
    this.composite.uniforms.tBase.value = this.plate.texture;
    this.composite.uniforms.tHolo.value = this.holo.texture;
    this.composite.uniforms.uResolution.value.set(width, height);
    this.composer.addPass(this.composite);
    if (bloom > 0) {
      this.composer.addPass(new UnrealBloomPass(new THREE.Vector2(width, height), bloom, bloomRadius, bloomThreshold));
    }
    this.composer.addPass(new OutputPass());
  }

  /** Call on resize, in drawing-buffer pixels; also update shared.uViewportHeight and the camera. */
  setSize(width, height) {
    this.height = height;
    this.plate.setSize(width, height);
    this.holo.setSize(width, height);
    this.composer.setSize(width, height);
    this.composite.uniforms.uResolution.value.set(width, height);
  }

  dispose() {
    this.plate.dispose();
    this.holo.dispose();
    for (const pass of this.composer.passes) pass.dispose();
    this.composer.dispose();
  }

  render(record = null) {
    const k = this.height / REFERENCE_HEIGHT;
    const u = this.composite.uniforms;
    u.uChromaPx.value = (record ? record.chroma_px : 2) * k;
    u.uGlitch.value = record ? record.glitch : 0;
    u.uGlitchSeed.value = record ? record.seed : 0;
    u.uJitterPx.value.set((record ? record.jitter_x : 0) * k, (record ? record.jitter_y : 0) * k);
    u.uSlicePx.value = Math.max(2, 14 * k);
    u.uShiftPx.value = 40 * k;

    const r = this.renderer;
    r.setRenderTarget(this.plate);
    r.render(this.plateScene, this.camera);
    const color = r.getClearColor(new THREE.Color()), alpha = r.getClearAlpha();
    r.setClearColor(0x000000, 0);
    r.setRenderTarget(this.holo);
    r.render(this.holoScene, this.camera);
    r.setClearColor(color, alpha);
    r.setRenderTarget(null);
    this.composer.render();
  }
}

/** Depth-only stand-in for a plate object, drawn before the hologram. */
export function addHoldout(holoScene, mesh) {
  const holdout = new THREE.Mesh(mesh.geometry, new THREE.MeshBasicMaterial({ colorWrite: false }));
  mesh.updateWorldMatrix(true, false);
  holdout.applyMatrix4(mesh.matrixWorld);
  holoScene.add(holdout);
  return holdout;
}
