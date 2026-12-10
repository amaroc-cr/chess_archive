import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { Chess } from 'chess.js';

// ---------- scene ----------
const view = document.getElementById('view');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
view.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#ecebe7');
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.55;

const camera = new THREE.PerspectiveCamera(38, innerWidth / innerHeight, 0.1, 100);
camera.position.set(0, 9.5, 9.5);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 0, 0.3);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.46;
controls.minDistance = 6; controls.maxDistance = 22;

// Key light high, behind and to the left, so each piece casts a short shadow
// forward onto its square where the player can see it (grounds the pieces).
const sun = new THREE.DirectionalLight('#fff6ea', 2.0);
sun.position.set(-3, 10, -4);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -8.5, right: 8.5, top: 8.5, bottom: -8.5, near: 1, far: 30 });
sun.shadow.bias = -0.0002; sun.shadow.normalBias = 0.01;
scene.add(sun, new THREE.HemisphereLight('#ffffff', '#b8b0a4', 0.55));

// Ambient occlusion: darkens the board right where a piece meets it, and the
// creases of the pieces themselves, so nothing looks pasted on.
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const ao = new GTAOPass(scene, camera, innerWidth, innerHeight);
ao.updateGtaoMaterial({ radius: 0.35, distanceExponent: 1.5, thickness: 1, scale: 1.2, samples: 16 });
ao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16 });
ao.blendIntensity = 1.0;
composer.addPass(ao);
composer.addPass(new OutputPass());

function fitCamera() {
  const halfW = 6.0, vt = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const need = Math.max(13.2, halfW / (vt * camera.aspect) * 1.05);
  const dir = camera.position.clone().sub(controls.target);
  if (dir.length() < need) camera.position.copy(controls.target).add(dir.setLength(need));
  controls.maxDistance = Math.max(22, need + 4);
}
fitCamera();
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); fitCamera();
  renderer.setSize(innerWidth, innerHeight);
  composer.setSize(innerWidth, innerHeight);
});

// ---------- wood ----------
// Procedural grain: long wavy lines running along the texture's V axis, so after
// box projection the grain runs up the sides of each piece like turned/cut stock.
const woodCache = new Map();
function woodTexture({ base, grain, rings = 8, seed = 1, wave = 0.2 }) {
  const key = JSON.stringify([base, grain, rings, seed, wave]);
  if (woodCache.has(key)) return woodCache.get(key);
  const N = 512, cv = document.createElement('canvas'); cv.width = cv.height = N;
  const ctx = cv.getContext('2d'), img = ctx.createImageData(N, N), d = img.data;
  const a = new THREE.Color(base), b = new THREE.Color(grain);
  let s = seed * 9301 + 49297; const rnd = () => (s = (s * 9301 + 49297) % 233280) / 233280;
  const ph = Array.from({ length: 6 }, () => rnd() * 6.283);
  const fine = Float32Array.from({ length: N }, () => rnd());
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N;
    // wobble the grain lines; frequencies are whole numbers so the texture tiles
    const w = wave * (0.035 * Math.sin(6.283 * (1 * v) + ph[0] + 3 * u) + 0.02 * Math.sin(6.283 * (2 * v) + ph[1])
            + 0.012 * Math.sin(6.283 * (3 * u + 3 * v) + ph[2]));
    let t = (u + w) * rings; t -= Math.floor(t);
    let g = Math.pow(Math.abs(Math.sin(t * Math.PI)), 10) * 0.6;     // soft ring lines
    g += fine[(x + Math.floor(Math.sin(v * 6.283 + ph[3]) * 2) + N) % N] * 0.4; // straight fine pores
    g += 0.12 * Math.sin(6.283 * (u * 2) + ph[4]);                   // broad tonal drift
    g = Math.min(1, Math.max(0, g));
    const i = (y * N + x) * 4;
    d[i] = (a.r + (b.r - a.r) * g) * 255; d[i + 1] = (a.g + (b.g - a.g) * g) * 255; d[i + 2] = (a.b + (b.b - a.b) * g) * 255; d[i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  woodCache.set(key, tex);
  return tex;
}
// Image textures (e.g. Poly Haven): { map, roughnessMap, normalMap, repeat, tint, normalScale }
const texLoader = new THREE.TextureLoader();
let texPending = [];
function loadTex(url, repeat, srgb, onLoad) {
  let done; texPending.push(new Promise(r => (done = r)));
  const t = texLoader.load(url, (tx) => { onLoad?.(tx); done(); }, undefined, done);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(repeat, repeat);
  t.anisotropy = renderer.capabilities.getMaxAnisotropy();
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
function makeMaterial(def) {
  if (typeof def === 'string') return new THREE.MeshStandardMaterial({ color: def, roughness: 0.7 });
  if (def.texture) {
    const { map, roughnessMap, normalMap, repeat = 1, tint = '#ffffff', normalScale = 0.6, roughness = 1, grain = 1 } = def.texture;
    const meanU = { value: new THREE.Vector3(0.5, 0.5, 0.5) };
    const averageColour = (tx) => {     // mean texel colour, in linear space
      const c = document.createElement('canvas'); c.width = c.height = 16;
      const g = c.getContext('2d'); g.drawImage(tx.image, 0, 0, 16, 16);
      const d = g.getImageData(0, 0, 16, 16).data; let r = 0, gg = 0, b = 0;
      for (let i = 0; i < d.length; i += 4) { r += d[i]; gg += d[i + 1]; b += d[i + 2]; }
      const col = new THREE.Color().setRGB(r / 256 / 255, gg / 256 / 255, b / 256 / 255, THREE.SRGBColorSpace);
      meanU.value.set(col.r, col.g, col.b);
    };
    const m = new THREE.MeshStandardMaterial({ color: tint, roughness, normalScale: new THREE.Vector2(normalScale, normalScale) });
    if (map) m.map = loadTex(map, repeat, true, averageColour);
    if (roughnessMap) m.roughnessMap = loadTex(roughnessMap, repeat);
    if (normalMap) m.normalMap = loadTex(normalMap, repeat);
    if (grain < 1) {
      // soften the grain: pull each texel toward the wood's average colour
      m.onBeforeCompile = (sh) => {
        sh.uniforms.grainAmt = { value: grain };
        sh.uniforms.grainMean = meanU;
        sh.fragmentShader = 'uniform float grainAmt; uniform vec3 grainMean;\n' + sh.fragmentShader.replace(
          '#include <map_fragment>',
          '#include <map_fragment>\n#ifdef USE_MAP\n diffuseColor.rgb = mix(grainMean * diffuse, diffuseColor.rgb, grainAmt);\n#endif');
      };
      m.customProgramCacheKey = () => 'grain' + grain;
    }
    return m;
  }
  const { wood, physical, vertexMaterial, ...rest } = def;
  const Mat = physical ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial;   // physical: clearcoat / glassy tops
  const m = new Mat({ roughness: 0.6, ...rest, ...(wood ? { map: woodTexture(wood), color: '#ffffff' } : {}) });
  if (vertexMaterial) {
    // models can tag each part with a "_mat" kind: 0 matt paint, 1 gloss enamel/plastic, 2 chrome, 3 fabric, 4 wood
    m.onBeforeCompile = (sh) => {
      sh.vertexShader = 'attribute float _mat;\nvarying float vMat;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvMat = _mat;');
      sh.fragmentShader = 'varying float vMat;\n' + sh.fragmentShader.replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
        if (vMat > 0.5 && vMat < 1.5) { roughnessFactor = 0.28; }
        else if (vMat > 1.5 && vMat < 2.5) { roughnessFactor = 0.2; metalnessFactor = 1.0; }
        else if (vMat > 2.5 && vMat < 3.5) { roughnessFactor = 0.95; }
        else if (vMat > 3.5) { roughnessFactor = 0.45; }`);
    };
    m.customProgramCacheKey = () => 'vertexMaterial';
  }
  return m;
}
// Box-project UVs from (offset) positions: sides get vertical grain, tops get cross grain.
function boxUV(geo, scale = 1.6, off = new THREE.Vector3()) {
  geo = geo.clone();
  if (!geo.attributes.normal) geo.computeVertexNormals();
  const p = geo.attributes.position, n = geo.attributes.normal, uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i) + off.x, y = p.getY(i) + off.y, z = p.getZ(i) + off.z;
    const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i)), az = Math.abs(n.getZ(i));
    let u, v;
    if (ay >= ax && ay >= az) { u = x; v = z; } else if (ax >= az) { u = z; v = y; } else { u = x; v = y; }
    uv[i * 2] = u * scale + off.x * 0.37; uv[i * 2 + 1] = v * scale;
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  return geo;
}

// ---------- board ----------
const sqPos = (sq) => new THREE.Vector3(sq.charCodeAt(0) - 97 - 3.5, 0, 3.5 - (+sq[1] - 1));
const boardGroup = new THREE.Group(); scene.add(boardGroup);
let boardSize = { outer: 4.2, T: 0.3 };
const squareMeshes = [];

// Printed card board, like the original folding board: aged paper, thin grey rules,
// coordinates pencilled into each square.
function paperBoardTexture(c) {
  const S = 256, N = S * 8, cv = document.createElement('canvas'); cv.width = cv.height = N;
  const ctx = cv.getContext('2d');
  for (let f = 0; f < 8; f++) for (let r = 0; r < 8; r++) {
    ctx.fillStyle = (f + r) % 2 ? c.light : c.dark;
    ctx.fillRect(f * S, (7 - r) * S, S, S);
  }
  // paper fibre + mottling
  const img = ctx.getImageData(0, 0, N, N), d = img.data;
  let s = 7; const rnd = () => (s = (s * 9301 + 49297) % 233280) / 233280;
  const blot = Array.from({ length: 40 }, () => [rnd() * N, rnd() * N, 40 + rnd() * 220, rnd() * 0.06]);
  const K = new Float32Array(N * N);
  for (let i = 0; i < K.length; i++) K[i] = (rnd() - 0.5) * 0.07;
  for (const [bx, by, br, bs] of blot) {
    for (let y = Math.max(0, by - br | 0); y < Math.min(N, by + br); y++)
      for (let x = Math.max(0, bx - br | 0); x < Math.min(N, bx + br); x++) {
        const q = ((x - bx) ** 2 + (y - by) ** 2) / (br * br); if (q < 1) K[y * N + x] -= bs * (1 - q);
      }
  }
  for (let p = 0; p < K.length; p++) {
    const k = K[p], i = p * 4;
    d[i] *= 1 + k; d[i + 1] *= 1 + k * 1.1; d[i + 2] *= 1 + k * 1.3;
  }
  ctx.putImageData(img, 0, 0);
  // rules
  ctx.strokeStyle = c.line || '#8f8a82'; ctx.lineWidth = 3; ctx.globalAlpha = 0.7;
  for (let i = 0; i <= 8; i++) {
    ctx.beginPath(); ctx.moveTo(i * S, 0); ctx.lineTo(i * S, N); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, i * S); ctx.lineTo(N, i * S); ctx.stroke();
  }
  // pencilled coordinates
  if (c.labels) {
    ctx.font = 'italic 34px Georgia, serif'; ctx.fillStyle = '#5c5750'; ctx.globalAlpha = 0.42;
    for (let f = 0; f < 8; f++) for (let r = 0; r < 8; r++) {
      ctx.save();
      ctx.translate(f * S + 22 + rnd() * 10, (7 - r) * S + S - 24 - rnd() * 8);
      ctx.rotate((rnd() - 0.5) * 0.12);
      ctx.fillText(String.fromCharCode(97 + f) + (r + 1), 0, 0);
      ctx.restore();
    }
  }
  ctx.globalAlpha = 1;
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return tex;
}

// Whiteread-style board: every square a different offcut of lino or carpet.
// Whiteread-style board: every square a different offcut of lino or carpet.
// Dark squares are carpet (pile, patterns), light squares lino (smooth, marbled).
function patchworkMaterial(c) {
  const S = 160, N = S * 8;
  const mk = () => { const cv = document.createElement('canvas'); cv.width = cv.height = N; return [cv, cv.getContext('2d')]; };
  const [colCv, g] = mk(), [bumpCv, bg] = mk(), [roughCv, rg] = mk();
  let seed = c.seed || 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const pick = (a) => a[Math.floor(rnd() * a.length)];
  const LINO = c.lino || ['#e2ddd2', '#9cc2ca', '#78a99f', '#cdbb9c', '#a7b4cf', '#e3d6bb', '#55687a', '#c98378', '#93b293', '#bccbd6', '#d8b9a6', '#e9e5dc', '#d2665c'];
  const CARPET = c.carpet || ['#a2393a', '#56688a', '#6f7d52', '#7e5436', '#bf9b44', '#467f7b', '#85817c', '#946629', '#3a5672', '#8c2c36', '#646f78', '#a9946e', '#c0473f'];
  const kinds = [];
  for (let f = 0; f < 8; f++) for (let r = 0; r < 8; r++) {
    const x = f * S, y = (7 - r) * S, carpet = (f + r) % 2 === 0;
    kinds.push([x, y, carpet]);
    g.save(); g.beginPath(); g.rect(x, y, S, S); g.clip();
    if (!carpet) {
      const base = pick(LINO); g.fillStyle = base; g.fillRect(x, y, S, S);
      // marbling: soft streaks a little lighter and darker than the base
      for (let i = 0; i < 14; i++) {
        g.strokeStyle = rnd() < 0.5 ? 'rgba(255,255,255,0.07)' : 'rgba(0,0,0,0.04)';
        g.lineWidth = 1 + rnd() * 6; g.beginPath();
        g.moveTo(x + rnd() * S, y + rnd() * S);
        g.bezierCurveTo(x + rnd() * S, y + rnd() * S, x + rnd() * S, y + rnd() * S, x + rnd() * S, y + rnd() * S); g.stroke();
      }
      if (rnd() < 0.4) {   // worn patch / old glue mark
        g.fillStyle = 'rgba(120,100,70,0.12)'; g.beginPath();
        g.ellipse(x + S * (0.3 + rnd() * 0.4), y + S * (0.3 + rnd() * 0.4), 8 + rnd() * 26, 6 + rnd() * 18, rnd() * 3, 0, 7); g.fill();
      }
    } else {
      const base = pick(CARPET), acc = pick(CARPET), acc2 = pick(['#d9ccb0', '#3a3230', '#c9a85a', '#bdb3a6']);
      g.fillStyle = base; g.fillRect(x, y, S, S);
      const kind = Math.floor(rnd() * 5);
      if (kind === 0) {          // floral
        for (let i = 0; i < 11; i++) {
          const cx = x + rnd() * S, cy = y + rnd() * S, rr = 5 + rnd() * 10;
          g.fillStyle = acc2; for (let k = 0; k < 6; k++) { const a = k * Math.PI / 3; g.beginPath(); g.ellipse(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr, rr * 0.6, rr * 0.35, a, 0, 7); g.fill(); }
          g.fillStyle = acc; g.beginPath(); g.arc(cx, cy, rr * 0.45, 0, 7); g.fill();
        }
      } else if (kind === 1) {   // tweed speckle
        for (let i = 0; i < 2600; i++) { g.fillStyle = rnd() < 0.5 ? acc : acc2; g.globalAlpha = 0.55; g.fillRect(x + rnd() * S, y + rnd() * S, 2, 2); }
        g.globalAlpha = 1;
      } else if (kind === 2) {   // swirls
        g.strokeStyle = acc2; g.lineWidth = 3; g.globalAlpha = 0.7;
        for (let i = 0; i < 6; i++) { const cx = x + rnd() * S, cy = y + rnd() * S; for (let k = 1; k < 4; k++) { g.beginPath(); g.arc(cx, cy, k * 6, rnd() * 3, rnd() * 3 + 3.5); g.stroke(); } }
        g.globalAlpha = 1;
      } else if (kind === 3) {   // corded stripes
        g.strokeStyle = acc; g.globalAlpha = 0.5; g.lineWidth = 3;
        for (let i = 0; i < S; i += 7) { g.beginPath(); g.moveTo(x, y + i); g.lineTo(x + S, y + i + (rnd() - 0.5) * 3); g.stroke(); }
        g.globalAlpha = 1;
      } else {                   // damask blotches
        g.fillStyle = acc; g.globalAlpha = 0.65;
        for (let i = 0; i < 9; i++) { g.beginPath(); g.ellipse(x + rnd() * S, y + rnd() * S, 6 + rnd() * 22, 5 + rnd() * 14, rnd() * 3, 0, 7); g.fill(); }
        g.globalAlpha = 1;
      }
    }
    g.restore();
  }
  // pile and grain: carpet gets strong per-pixel noise and bump, lino almost none
  const img = g.getImageData(0, 0, N, N), d = img.data;
  const bimg = bg.createImageData(N, N), bd = bimg.data, rimg = rg.createImageData(N, N), rd = rimg.data;
  for (const [x0, y0, carpet] of kinds) {
    for (let y = y0; y < y0 + S; y++) for (let x = x0; x < x0 + S; x++) {
      const i = (y * N + x) * 4, edge = x - x0 < 2 || y - y0 < 2 || x0 + S - x <= 2 || y0 + S - y <= 2;
      const n = carpet ? (rnd() - 0.5) * 0.32 : (rnd() - 0.5) * 0.03;
      const k = edge ? 0.55 : 1 + n;
      d[i] *= k; d[i + 1] *= k; d[i + 2] *= k;
      const b = edge ? 40 : carpet ? 150 + rnd() * 105 : 120;
      bd[i] = bd[i + 1] = bd[i + 2] = b; bd[i + 3] = 255;
      rd[i] = rd[i + 1] = rd[i + 2] = carpet ? 255 : 95; rd[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0); bg.putImageData(bimg, 0, 0); rg.putImageData(rimg, 0, 0);
  const tex = (cv, srgb) => { const t = new THREE.CanvasTexture(cv); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy(); return t; };
  return new THREE.MeshStandardMaterial({ map: tex(colCv, true), bumpMap: tex(bumpCv), bumpScale: c.bumpScale ?? 1.2, roughnessMap: tex(roughCv), roughness: 1 });
}

// Light squares are lino offcuts: plain flat colour with only a faint stain or mark. Dark squares
// are carpet offcuts in a few simple kinds read off the photographs: plain plush, fine fleck,
// faded florals that read as a few soft blotches, the odd spiral, cord and sisal. A tufted pile
// softens all of it. Returns one 8 x 8 texture atlas plus bump and roughness maps.
function patchworkAtlas(c) {
  const S = 256, N = S * 8;
  const mk = () => { const cv = document.createElement('canvas'); cv.width = cv.height = N; return [cv, cv.getContext('2d', { willReadFrequently: true })]; };
  const [colCv, g] = mk(), [bumpCv, bg] = mk(), [roughCv, rg] = mk();
  let seed = c.seed || 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const pick = (a) => a[Math.floor(rnd() * a.length)];
  const shuffled = (a) => { const b = [...a]; for (let i = b.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [b[i], b[j]] = [b[j], b[i]]; } return b; };
  const shade = (hex, k) => {   // k > 0 lightens towards white, k < 0 darkens
    const n = parseInt(hex.slice(1), 16), ch = [n >> 16, (n >> 8) & 255, n & 255].map(v => Math.round(k > 0 ? v + (255 - v) * k : v * (1 + k)));
    return `rgb(${ch[0]},${ch[1]},${ch[2]})`;
  };
  const W = (k) => k * S;      // sizes relative to one square
  // lino colours from the photographs
  const LINO = c.lino || ['#efece4', '#ece0c4', '#b4cfe4', '#86b0da', '#6a7f98', '#d9776a', '#e2aaa0', '#62b0a8', '#a6d8c8', '#a8b8a0',
    '#e8d25e', '#f0cc9c', '#c2bce0', '#a8aaa8', '#9fb0dc', '#f2d2b0', '#5c8cc8', '#8fd0d0', '#efece4', '#e4e8ea', '#c8605a', '#f4eee0',
    '#b8dcd4', '#e9b8b0', '#cfd8e8', '#d8c8a8', '#7ab8b0', '#ecd890', '#f0e6d2', '#94a8c4', '#e0a888', '#c4d4bc'];
  // carpets: [kind, ground, ...other colours]. 0 plain plush, 1 fleck, 2 faded floral blotches, 3 spiral, 4 cord / sisal
  const CARPETS = c.carpets || [
    [0, '#b8302c'], [0, '#3f8f8a'], [0, '#9a9a98'], [0, '#7f2a26'], [0, '#9fc8bc'], [0, '#2f5f5a'], [0, '#c9c6c0'], [0, '#8a9a7a'], [0, '#a8463a'],
    [1, '#5a7ab0', '#e8ecf0', '#2e4a80'], [1, '#b04a3a', '#e8d8c0', '#6a2a24'], [1, '#8a8682', '#d8d4cc', '#4a4644'], [1, '#c0503a', '#6a8a4a', '#efe2c8'],
    [1, '#b48a6a', '#e8dcc8', '#5a3a2a'], [1, '#7a7270', '#c8b8a8', '#3a3432'], [1, '#4a6a5a', '#c8d0c0', '#2a3a32'],
    [2, '#b42e2e', '#e89a96'], [2, '#d8c8a8', '#7a4a2a', '#a8784a'], [2, '#3e5a8a', '#d8ccb0', '#1e2e50'], [2, '#2a2420', '#c8a050', '#8a2a20'],
    [2, '#c8b478', '#6a4a28'], [2, '#6a4a30', '#d8b878', '#3a2a1a'], [2, '#e8a090', '#f6d0c4'], [2, '#d8d0c0', '#3a6a9a', '#1e3a6a'],
    [3, '#e2d8c0', '#6a4a30'], [3, '#d89080', '#f4c8bc'],
    [4, '#b08a2a', '#7a5a18'], [4, '#8a5a2a', '#5a3818'], [4, '#c09a5a', '#7a5a30'], [4, '#c8b03a', '#8a7a20'],
    [0, '#5a3a5a'], [1, '#a06aa0', '#e8d0e0', '#5a3a5a'],
  ];
  const lino = shuffled(LINO), carpets = shuffled(CARPETS);
  const cells = [];
  const blob = (cx, cy, r) => {   // an irregular soft-edged blob, like a faded flower or leaf
    const n = 9, pts = [];
    for (let k = 0; k < n; k++) { const a = k * Math.PI * 2 / n, rr = r * (0.6 + rnd() * 0.6); pts.push([cx + Math.cos(a) * rr, cy + Math.sin(a) * rr * (0.6 + rnd() * 0.5)]); }
    g.beginPath(); g.moveTo((pts[0][0] + pts[n - 1][0]) / 2, (pts[0][1] + pts[n - 1][1]) / 2);
    for (let k = 0; k < n; k++) { const p = pts[k], q = pts[(k + 1) % n]; g.quadraticCurveTo(p[0], p[1], (p[0] + q[0]) / 2, (p[1] + q[1]) / 2); }
    g.fill();
  };

  for (let f = 0; f < 8; f++) for (let r = 0; r < 8; r++) {
    // a set may map every square by hand: ['l', colour, mark] for lino, ['c', kind, ground, accent, accent2, mark] for carpet
    const spec = c.squares?.[String.fromCharCode(97 + f) + (r + 1)];
    const x = f * S, y = (7 - r) * S, carpet = spec ? spec[0] === 'c' : (f + r) % 2 === 0;
    const cell = { f, r, x, y, carpet, kind: -1 };
    cells.push(cell);
    g.save(); g.beginPath(); g.rect(x, y, S, S); g.clip();
    const R = () => x + (rnd() * 1.4 - 0.2) * S, Ry = () => y + (rnd() * 1.4 - 0.2) * S;   // positions may fall off the offcut
    if (!carpet) {
      const base = spec?.[1] || lino.pop() || pick(LINO);
      g.fillStyle = base; g.fillRect(x, y, S, S);
      g.filter = 'blur(12px)';                  // barely-there clouding
      for (let i = 0; i < 8; i++) { g.globalAlpha = 0.08; g.fillStyle = shade(base, rnd() < 0.5 ? 0.3 : -0.12); g.beginPath(); g.arc(R(), Ry(), W(0.1 + rnd() * 0.2), 0, 7); g.fill(); }
      g.filter = 'blur(1.5px)';
      const m = spec ? ({ stain: 0.1, ghost: 0.3, spots: 0.5, ring: 2 }[spec[2]] ?? 1) : rnd();
      if (m === 2) { g.globalAlpha = 0.22; g.strokeStyle = shade(base, -0.45); g.lineWidth = W(0.012); g.beginPath(); g.arc(x + W(0.3 + rnd() * 0.4), y + W(0.3 + rnd() * 0.4), W(0.07 + rnd() * 0.06), 0, 7); g.stroke(); }
      if (m < 0.25) {                           // a faint stain where glue or a spill sat
        g.globalAlpha = 0.14; g.fillStyle = shade(base, -0.4);
        for (let i = 0; i < 3; i++) { g.beginPath(); g.ellipse(x + W(0.3 + rnd() * 0.4), y + W(0.3 + rnd() * 0.4), W(0.03 + rnd() * 0.07), W(0.02 + rnd() * 0.05), rnd() * 3, 0, 7); g.fill(); }
      } else if (m < 0.4) {                     // a ghost outline of whatever stood there before
        g.globalAlpha = 0.16; g.strokeStyle = shade(base, -0.35); g.lineWidth = 1.5;
        g.strokeRect(x + W(0.2 + rnd() * 0.15), y + W(0.25 + rnd() * 0.15), W(0.35 + rnd() * 0.2), W(0.3 + rnd() * 0.2));
      } else if (m < 0.55) {                    // a few pale spots
        g.globalAlpha = 0.35; g.fillStyle = shade(base, 0.5);
        for (let i = 0; i < 4; i++) { g.beginPath(); g.arc(x + W(0.15 + rnd() * 0.7), y + W(0.15 + rnd() * 0.7), W(0.01 + rnd() * 0.02), 0, 7); g.fill(); }
      }
      g.filter = 'none';
      g.globalAlpha = 0.1; g.strokeStyle = 'rgb(60,45,30)'; g.lineWidth = 3; g.strokeRect(x + 1, y + 1, S - 2, S - 2);   // cut edge
      g.globalAlpha = 1;
    } else {
      const [kind, ground, a = shade(ground, 0.3), b = shade(ground, -0.3), mark] = spec ? spec.slice(1) : (carpets.pop() || pick(CARPETS));
      cell.kind = kind;
      g.fillStyle = ground; g.fillRect(x, y, S, S);
      if (kind === 0) {                         // plain plush: only the nap shading changes
        g.filter = 'blur(14px)';
        for (let i = 0; i < 6; i++) { g.globalAlpha = 0.18; g.fillStyle = shade(ground, rnd() < 0.5 ? 0.12 : -0.15); g.beginPath(); g.arc(R(), Ry(), W(0.15 + rnd() * 0.25), 0, 7); g.fill(); }
      } else if (kind === 1) {                  // fleck: fine dots of two or three yarns
        for (let i = 0; i < 7000; i++) { g.globalAlpha = 0.85; g.fillStyle = i % 3 === 2 ? b : a; if (i % 3 === 1 && rnd() < 0.5) continue; g.fillRect(x + rnd() * S, y + rnd() * S, 2, 2); }
      } else if (kind === 2) {                  // faded floral: a few large soft blotches
        g.filter = 'blur(2px)';
        for (let i = 0, n = 2 + Math.floor(rnd() * 2); i < n; i++) {     // a flower: a ring of petal blotches round a dark heart
          const cx = x + W(0.1 + rnd() * 0.8), cy = y + W(0.1 + rnd() * 0.8), rr = W(0.26 + rnd() * 0.12), k0 = rnd() * 6;
          g.fillStyle = a; for (let k = 0; k < 5; k++) blob(cx + Math.cos(k0 + k * 1.26) * rr * 0.62, cy + Math.sin(k0 + k * 1.26) * rr * 0.62, rr * 0.5);
          g.fillStyle = b; blob(cx, cy, rr * 0.35);
        }
        for (let i = 0, n = 4 + Math.floor(rnd() * 3); i < n; i++) {     // leaves and sprays between
          g.fillStyle = rnd() < 0.6 ? a : b; g.save(); const lx = R(), ly = Ry(); g.translate(lx, ly); g.rotate(rnd() * 6.3); g.scale(1, 0.4); blob(0, 0, W(0.18 + rnd() * 0.1)); g.restore();
        }
      } else if (kind === 3) {                  // spirals in a broad stroke
        g.strokeStyle = b; g.lineCap = 'round'; g.lineWidth = W(0.065);
        const ox = rnd() * W(0.2);
        for (let i = -1; i < 3; i++) for (let j = -1; j < 3; j++) {       // big interlocking spirals on a grid, cropped
          const cx = x + ox + W(0.55) * i + (j % 2 ? W(0.27) : 0), cy = y + W(0.5) * j + W(0.25), sgn = (i + j) % 2 ? 1 : -1;
          g.beginPath();
          for (let t = 0.5; t < 3.2 * Math.PI; t += 0.1) { const rr = W(0.024) * t; const px = cx + Math.cos(sgn * t) * rr, py = cy + Math.sin(sgn * t) * rr; t < 0.55 ? g.moveTo(px, py) : g.lineTo(px, py); }
          g.stroke();
        }
        g.lineCap = 'butt';
      } else if (kind === 5) {                  // patterned rug with a border band along one edge
        g.filter = 'blur(2px)';
        for (let i = 0; i < 5; i++) { g.fillStyle = i % 2 ? b : a; g.save(); g.translate(R(), y + W(rnd() * 0.65)); g.rotate(rnd() * 6.3); g.scale(1, 0.5); blob(0, 0, W(0.14 + rnd() * 0.1)); g.restore(); }
        g.filter = 'none'; g.fillStyle = a; g.fillRect(x, y + W(0.72), S, W(0.2));
        g.fillStyle = b; for (let k = 0; k < 9; k++) { g.beginPath(); g.arc(x + W(0.06 + k * 0.11), y + W(0.82), W(0.035), 0, 7); g.fill(); }
        g.fillStyle = ground; g.fillRect(x, y + W(0.92), S, W(0.08));
      } else if (kind === 6) {                  // loop pile: little rows of loops
        for (let j = 0; j < S; j += 6) for (let i = (j / 6) % 2 * 3; i < S; i += 6) { g.globalAlpha = 0.55; g.fillStyle = b; g.fillRect(x + i, y + j, 3, 3); }
      } else {                                  // cord / sisal: close ribs
        for (let i = 0; i < S; i += 8) { g.fillStyle = b; g.globalAlpha = 0.6; g.fillRect(x, y + i, S, 3); }
      }
      g.filter = 'none'; g.globalAlpha = 1;
      if (mark === 'x') {
        g.strokeStyle = 'rgb(60,30,20)'; g.lineCap = 'round'; g.lineWidth = W(0.035); g.globalAlpha = 0.75;
        g.beginPath(); g.moveTo(x + W(0.3), y + W(0.3)); g.lineTo(x + W(0.68), y + W(0.62)); g.moveTo(x + W(0.66), y + W(0.28)); g.lineTo(x + W(0.36), y + W(0.66)); g.stroke();
        g.beginPath(); g.arc(x + W(0.72), y + W(0.7), W(0.035), 0, 7); g.fillStyle = 'rgb(60,30,20)'; g.fill(); g.lineCap = 'butt'; g.globalAlpha = 1;
      } else if (mark === 'dent') {
        g.strokeStyle = 'rgb(90,85,95)'; g.lineWidth = W(0.03); g.globalAlpha = 0.55; g.filter = 'blur(2px)';
        g.beginPath(); g.arc(x + W(0.5), y + W(0.55), W(0.2), Math.PI * 1.05, Math.PI * 1.95); g.stroke(); g.filter = 'none'; g.globalAlpha = 1;
      }
    }
    g.restore();
  }

  // tufting: pull every carpet pixel from a jittered neighbour (fuzzy edges) and shade it by tuft
  const img = g.getImageData(0, 0, N, N), src = new Uint8ClampedArray(img.data), d = img.data;
  const bimg = bg.createImageData(N, N), bd = bimg.data, rimg = rg.createImageData(N, N), rd = rimg.data;
  const T = 3, TS = Math.ceil(S / T) + 1, tufts = new Float32Array(TS * TS);
  for (const { x: x0, y: y0, carpet, kind } of cells) {
    const jit = carpet ? (kind === 0 ? 3 : 2) : 0;
    for (let i = 0; i < tufts.length; i++) tufts[i] = rnd();
    for (let y = y0; y < y0 + S; y++) for (let x = x0; x < x0 + S; x++) {
      const i = (y * N + x) * 4;
      if (carpet) {
        const sx = Math.min(x0 + S - 1, Math.max(x0, x + Math.round((rnd() - 0.5) * 2 * jit)));
        const sy = Math.min(y0 + S - 1, Math.max(y0, y + Math.round((rnd() - 0.5) * 2 * jit)));
        const j = (sy * N + sx) * 4;
        const t = tufts[Math.floor((y - y0) / T) * TS + Math.floor((x - x0) / T)];
        const k = 0.88 + t * 0.22 + (rnd() - 0.5) * 0.1;
        d[i] = src[j] * k; d[i + 1] = src[j + 1] * k; d[i + 2] = src[j + 2] * k;
        bd[i] = bd[i + 1] = bd[i + 2] = 70 + t * 150 + rnd() * 35; rd[i] = rd[i + 1] = rd[i + 2] = 255;
      } else {
        const n = 1 + (rnd() - 0.5) * 0.03;
        d[i] *= n; d[i + 1] *= n; d[i + 2] *= n;
        bd[i] = bd[i + 1] = bd[i + 2] = 128; rd[i] = rd[i + 1] = rd[i + 2] = 92 + rnd() * 20;   // lino: a soft sheen
      }
      bd[i + 3] = rd[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0); bg.putImageData(bimg, 0, 0); rg.putImageData(rimg, 0, 0);
  const tex = (cv, srgb) => { const t = new THREE.CanvasTexture(cv); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy(); return t; };
  const mat = new THREE.MeshStandardMaterial({ map: tex(colCv, true), bumpMap: tex(bumpCv), bumpScale: c.bumpScale ?? 1.5, roughnessMap: tex(roughCv), roughness: 1, color: c.tint || '#c4c4c4' });
  return { mat, cells };
}

// One solid slab with real thickness; squares are inlaid flush in its top. Options:
//   thickness, border (flat margin around the squares), edge (slab material),
//   frame: { material, width, lip } (a raised rim the squares sit inside),
//   style: 'paper' prints the squares on card instead of inlaying tiles; 'patchwork' prints lino and carpet
//   offcuts flat; 'offcuts' lays them as separate tiles (carpet proud of lino), optionally with a fold.
let boardToken = 0;
function buildBoard(c) {
  boardGroup.clear(); squareMeshes.length = 0;
  const token = ++boardToken;
  const T = c.thickness ?? 0.3, B = c.border ?? 0.2, F = c.frame;
  const inner = 4 + B, outer = inner + (F ? F.width : 0);
  boardSize = { outer, T };
  const edgeMat = makeMaterial(c.edge || '#4a3a2e');

  if (!c.model) {
    const slab = new THREE.Mesh(boxUV(new RoundedBoxGeometry(outer * 2, T, outer * 2, 4, Math.min(0.04, T / 4)), 0.35), edgeMat);
    slab.position.y = -T / 2 - 0.002; slab.castShadow = slab.receiveShadow = true; boardGroup.add(slab);
  }

  if (F && !c.model) {   // raised rim: two long rails and two short ones between them
    const fm = makeMaterial(F.material), h = T + F.lip, y = F.lip - h / 2;
    const rail = (w, d, x, z) => {
      const m = new THREE.Mesh(boxUV(new RoundedBoxGeometry(w, h, d, 3, 0.02), 0.5), fm);
      m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; boardGroup.add(m);
    };
    rail(outer * 2, F.width, 0, inner + F.width / 2); rail(outer * 2, F.width, 0, -inner - F.width / 2);
    rail(F.width, inner * 2, inner + F.width / 2, 0); rail(F.width, inner * 2, -inner - F.width / 2, 0);
    if (c.fold) {   // a folding board: a seam across the middle and brass hinges on both sides
      const seam = new THREE.MeshStandardMaterial({ color: '#140a06', roughness: 0.9 });
      const brass = new THREE.MeshStandardMaterial({ color: '#c9a050', metalness: 1, roughness: 0.32 });
      const s1 = new THREE.Mesh(new THREE.BoxGeometry(outer * 2 + 0.004, h + 0.004, 0.012), seam);
      s1.position.y = y; boardGroup.add(s1);
      for (const sx of [-1, 1]) {
        const hg = new THREE.Mesh(new RoundedBoxGeometry(0.02, Math.min(0.16, h * 0.7), 0.7, 2, 0.006), brass);
        hg.position.set(sx * (outer + 0.006), y, 0); hg.castShadow = true; boardGroup.add(hg);
        const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.72, 10).rotateX(Math.PI / 2), brass);
        pin.position.set(sx * (outer + 0.016), y, 0); boardGroup.add(pin);
      }
    }
  }

  if (c.model) {
    // the board modelled in Blender (tiles, tray, hinges); invisible boxes catch clicks on the squares
    texPending.push(loader.loadAsync(c.model).then(g => {
      if (token !== boardToken) return;
      g.scene.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; o.raycast = () => {}; } });
      boardGroup.add(g.scene);
    }));
    const hit = new THREE.BoxGeometry(1, 0.03, 1), none = new THREE.MeshBasicMaterial({ visible: false });
    for (let f = 0; f < 8; f++) for (let r = 0; r < 8; r++) {
      const sq = String.fromCharCode(97 + f) + (r + 1), m = new THREE.Mesh(hit, none);
      m.position.copy(sqPos(sq)); m.userData.square = sq; boardGroup.add(m); squareMeshes.push(m);
    }
  } else if (c.style === 'offcuts') {
    // separate offcuts: carpet stands a little proud of the lino, as in the original
    const { mat, cells } = patchworkAtlas(c);
    for (const { f, r, carpet } of cells) {
      const top = carpet ? (c.pile ?? 0.022) : 0.006, h = top + 0.002;
      const geo = new THREE.BoxGeometry(0.994, h, 0.994), uv = geo.attributes.uv;
      for (let i = 0; i < uv.count; i++) uv.setXY(i, (f + 0.01 + uv.getX(i) * 0.98) / 8, (r + 0.01 + uv.getY(i) * 0.98) / 8);
      const sq = String.fromCharCode(97 + f) + (r + 1), m = new THREE.Mesh(geo, mat);
      m.position.copy(sqPos(sq)); m.position.y = top - h / 2;
      m.receiveShadow = true; m.castShadow = carpet; m.userData.square = sq;
      boardGroup.add(m); squareMeshes.push(m);
    }
  } else if (c.style === 'paper' || c.style === 'patchwork') {
    const top = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), c.style === 'paper'
      ? new THREE.MeshStandardMaterial({ map: paperBoardTexture(c), roughness: 0.9 }) : patchworkMaterial(c));
    top.rotation.x = -Math.PI / 2; top.receiveShadow = true; boardGroup.add(top);
    const hit = new THREE.BoxGeometry(1, 0.02, 1), none = new THREE.MeshBasicMaterial({ visible: false });
    for (let f = 0; f < 8; f++) for (let r = 0; r < 8; r++) {
      const sq = String.fromCharCode(97 + f) + (r + 1), m = new THREE.Mesh(hit, none);
      m.position.copy(sqPos(sq)); m.userData.square = sq; boardGroup.add(m); squareMeshes.push(m);
    }
  } else {
    const gap = c.gap || 0;
    const tile = new THREE.PlaneGeometry(1 - gap, 1 - gap).rotateX(-Math.PI / 2);
    if (gap) {   // the grid lines between squares
      const under = new THREE.Mesh(new THREE.PlaneGeometry(8, 8).rotateX(-Math.PI / 2), makeMaterial(c.gapMaterial || '#999'));
      under.position.y = -0.001; under.receiveShadow = true; boardGroup.add(under);
    }
    const light = makeMaterial(c.light), dark = makeMaterial(c.dark);
    for (let f = 0; f < 8; f++) for (let r = 0; r < 8; r++) {
      const sq = String.fromCharCode(97 + f) + (r + 1), pos = sqPos(sq);
      // each square gets its own slice of the grain, as if cut from one plank
      const m = new THREE.Mesh(boxUV(tile, 0.5, pos), (f + r) % 2 ? light : dark);
      m.position.copy(pos); m.receiveShadow = true; m.userData.square = sq;
      boardGroup.add(m); squareMeshes.push(m);
    }
  }

  // the table it rests on: only the shadow shows
  const ground = new THREE.Mesh(new THREE.CircleGeometry(40, 64), new THREE.ShadowMaterial({ opacity: 0.2 }));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -T - 0.002; ground.receiveShadow = true;
  boardGroup.add(ground);
}

// ---------- pieces ----------
const loader = new GLTFLoader();
const TYPE = { p: 'pawn', r: 'rook', n: 'knight', b: 'bishop', q: 'queen', k: 'king' };
let set = null, protos = {}, mats = {};
const pieceGroup = new THREE.Group(); scene.add(pieceGroup);
let pieceAt = {}; // square -> mesh

async function loadSet(def) {
  const gltf = await loader.loadAsync(def.file);
  protos = {};
  // each piece mesh is named after its type; an optional "<type>_inner" mesh sits inside it (e.g. an insect in amber)
  // a set may instead give every piece its own model, named by colour and start square ("w_e1", "b_a7")
  const names = Object.values(TYPE).flatMap(n => [n, n + '_inner']);
  gltf.scene.traverse(o => {
    if (!o.isMesh || !(names.includes(o.name) || /^[wb]_[a-h][1-8]$/.test(o.name))) return;
    const g = o.geometry;
    // Blender writes a blank white COLOR_0 next to the painted layer; keep the painted one
    if (g.attributes.color_1) { g.setAttribute('color', g.attributes.color_1); g.deleteAttribute('color_1'); }
    protos[o.name] = boxUV(g, 1.6);
  });
  mats = {};
  for (const c of ['w', 'b']) mats[c] = makeMaterial(def.materials[c]);
  mats.inner = def.materials.inner ? makeMaterial(def.materials.inner) : null;
  set = def;
  buildBoard(def.board);
  document.getElementById('set-name').textContent = def.name;
  document.getElementById('set-meta').textContent = [def.designer, def.year || def.edition].filter(Boolean).join(', ');
  document.getElementById('set-note').textContent = def.note || '';
  syncPieces();
  const pending = texPending; texPending = [];
  await Promise.all(pending);
  buildLegend();
}

// ---------- pieces tab: rendered pieces, lettered K Q R B Kt P ----------
// Every piece is drawn in its own tile at one shared scale and on one shared baseline, so sizes
// compare honestly. A set can pick the angle (legendView) and wrap the six into rows (legendColumns).
let lineRenderer = null, legendEnv = null;
function buildLegend() {
  const order = [['k', 'K'], ['q', 'Q'], ['r', 'R'], ['b', 'B'], ['n', 'Kt'], ['p', 'P']];
  // sets with one model per piece have two different families: Black's row sits above White's
  const sides = protos.b_e8 ? ['b', 'w'] : ['w'];
  const cols = set.legendColumns || 6, typeRows = Math.ceil(order.length / cols);
  const W = 840, LABEL_H = 80, PAD = 0.05;
  if (!lineRenderer) {
    lineRenderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    lineRenderer.toneMapping = THREE.ACESFilmicToneMapping;
    lineRenderer.setPixelRatio(1);
    // environment maps are tied to the renderer that made them, so this one needs its own
    legendEnv = new THREE.PMREMGenerator(lineRenderer).fromScene(new RoomEnvironment(), 0.04).texture;
  }
  lineRenderer.setClearColor(0x000000, 0);

  // default: oblique view from front-right-above, like the reference drawing
  const view = (set.legendView ? new THREE.Vector3(...set.legendView) : new THREE.Vector3(0.9, 1.0, 3.2)).normalize();
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 50);
  cam.position.copy(view).multiplyScalar(10); cam.lookAt(0, 0, 0); cam.updateMatrixWorld();
  const inv = cam.matrixWorldInverse, v = new THREE.Vector3();

  const s = new THREE.Scene();
  s.environment = legendEnv; s.environmentIntensity = 0.8;
  const key = new THREE.DirectionalLight('#fff6ea', 2.2); key.position.copy(cam.position).add(new THREE.Vector3(3, 6, 0));
  s.add(key, new THREE.HemisphereLight('#ffffff', '#b8b0a4', 0.6));

  // build every piece at the origin and measure it in camera space
  const items = [];
  const all = new THREE.Box3();
  for (const side of sides) order.forEach(([type, label], i) => {
    const start = set.legend?.[side + type] || HOME[side][type];
    const m = new THREE.Mesh(protoFor(side, type, start), mats[side]);
    addInner(m, TYPE[type]);
    m.scale.setScalar(set.scale || 1);
    m.rotation.y = THREE.MathUtils.degToRad(set.rotate?.[TYPE[type]] || 0);
    m.updateMatrixWorld(true);
    const b = new THREE.Box3(), p = m.geometry.attributes.position;
    for (let k = 0; k < p.count; k++) b.expandByPoint(v.fromBufferAttribute(p, k).applyMatrix4(m.matrixWorld).applyMatrix4(inv));
    all.union(b); items.push({ m, b, side, i, label });
  });
  const tileW = Math.max(...items.map(t => t.b.max.x - t.b.min.x)) + PAD * 2;
  const tileH = all.max.y - all.min.y + PAD * 2, cy = (all.min.y + all.max.y) / 2;
  const TW = Math.floor(W / cols), TH = Math.round(TW * tileH / tileW);
  const bandH = sides.length * TH + LABEL_H;

  const out = document.createElement('canvas'); out.width = W; out.height = typeRows * bandH;
  const g = out.getContext('2d');
  g.fillStyle = '#1b1b1b'; g.font = '40px Helvetica, Arial, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
  lineRenderer.setSize(TW, TH, false);
  for (const t of items) {
    const cx = (t.b.min.x + t.b.max.x) / 2;
    Object.assign(cam, { left: cx - tileW / 2, right: cx + tileW / 2, top: cy + tileH / 2, bottom: cy - tileH / 2,
                         near: -all.max.z - 0.05, far: -all.min.z + 0.05 });
    cam.updateProjectionMatrix();
    s.add(t.m); lineRenderer.render(s, cam); s.remove(t.m);
    const col = t.i % cols, band = Math.floor(t.i / cols), x = col * TW, y = band * bandH + sides.indexOf(t.side) * TH;
    g.drawImage(lineRenderer.domElement, x, y);
    if (t.side === sides[sides.length - 1]) g.fillText(t.label, x + TW / 2, band * bandH + sides.length * TH + LABEL_H / 2);
  }
  const box = document.getElementById('legend');
  box.innerHTML = `<img alt="Pieces: King, Queen, Rook, Bishop, Knight, Pawn" src="${out.toDataURL()}">`;
}

for (const [tab, pane] of [['tab-game', 'pane-game'], ['tab-pieces', 'pane-pieces']]) {
  document.getElementById(tab).onclick = () => {
    for (const t of ['tab-game', 'tab-pieces']) document.getElementById(t).setAttribute('aria-selected', t === tab);
    for (const p of ['pane-game', 'pane-pieces']) document.getElementById(p).hidden = p !== pane;
  };
}

function addInner(m, name) {
  const g = protos[name + '_inner'];
  if (!g || !mats.inner) return;
  const inner = new THREE.Mesh(g, mats.inner);
  inner.castShadow = true;
  inner.raycast = () => {};            // clicks go to the piece itself
  m.add(inner);
}

// Where each piece started, so a set with one model per piece keeps the right one as it moves.
const HOME = { w: { k: 'e1', q: 'd1', r: 'a1', b: 'c1', n: 'b1', p: 'e2' }, b: { k: 'e8', q: 'd8', r: 'a8', b: 'c8', n: 'b8', p: 'e7' } };
function startSquares() {
  const ids = {}, taken = [];
  for (const f of 'abcdefgh') for (const r of '1278') ids[f + r] = f + r;
  for (const m of game.history({ verbose: true })) {
    if (m.captured) {
      const sq = m.flags.includes('e') ? m.to[0] + m.from[1] : m.to;
      taken.push({ color: m.color === 'w' ? 'b' : 'w', type: m.captured, start: ids[sq] });
    }
    if (m.flags.includes('e')) delete ids[m.to[0] + m.from[1]];
    ids[m.to] = m.promotion ? null : ids[m.from]; delete ids[m.from];
    const rk = m.from[1];
    if (m.flags.includes('k')) { ids['f' + rk] = ids['h' + rk]; delete ids['h' + rk]; }
    if (m.flags.includes('q')) { ids['d' + rk] = ids['a' + rk]; delete ids['a' + rk]; }
  }
  return { ids, taken };
}
function protoFor(color, type, start) {
  return protos[`${color}_${start}`] || protos[`${color}_${HOME[color][type]}`] || protos[TYPE[type]];
}

function makePiece(p, start) {
  const name = TYPE[p.type];
  const m = new THREE.Mesh(protoFor(p.color, p.type, start), mats[p.color]);
  addInner(m, name);
  m.scale.setScalar(set.scale || 1);
  // pieces face their own player unless the set has them face the opponent across the board
  const rot = THREE.MathUtils.degToRad(set.rotate?.[name] || 0) + (set.faceOpponent ? Math.PI : 0);
  m.rotation.y = p.color === 'w' ? rot : rot + Math.PI;
  m.castShadow = true; m.receiveShadow = true;
  m.userData.piece = p;
  return m;
}

function syncPieces() {
  pieceGroup.clear(); pieceAt = {};
  const { ids: starts, taken } = startSquares();
  for (const row of game.board()) for (const p of row) {
    if (!p) continue;
    const m = makePiece(p, starts[p.square]);
    m.position.copy(sqPos(p.square)); m.userData.square = p.square;
    pieceGroup.add(m); pieceAt[p.square] = m;
  }
  layoutTaken(taken);
}

// Captured pieces stand on the table beside the board, in the order they fell:
// Black's losses on White's right, starting nearest White; White's on the far left, starting nearest Black.
const takenGroup = new THREE.Group(); scene.add(takenGroup);
function layoutTaken(taken) {
  takenGroup.clear();
  const gap = 0.12, colLen = 8.4, colW = 1.0 * (set.scale || 1);
  for (const color of ['w', 'b']) {
    const side = color === 'b' ? 1 : -1;      // x direction away from the board
    const along = color === 'b' ? -1 : 1;     // z direction the row grows in
    let col = 0, run = 0;
    for (const t of taken.filter(t => t.color === color)) {
      const m = makePiece({ color, type: t.type }, t.start);
      m.userData = {}; m.raycast = () => {};
      const box = new THREE.Box3().setFromObject(m), depth = box.max.z - box.min.z;
      if (run + depth > colLen && run > 0) { col++; run = 0; }
      const x = side * (boardSize.outer + 0.55 * (set.scale || 1) + col * colW);
      const z = -along * 4 + along * (run + depth / 2);
      m.position.set(x, -boardSize.T - 0.002, z);
      run += depth + gap;
      takenGroup.add(m);
    }
  }
}

// ---------- highlights ----------
const hlGroup = new THREE.Group(); scene.add(hlGroup);
const dotGeo = new THREE.CylinderGeometry(0.13, 0.13, 0.01, 32);
const ringGeo = new THREE.RingGeometry(0.38, 0.47, 48);
const hlMat = new THREE.MeshBasicMaterial({ color: '#c8102e', transparent: true, opacity: 0.75 });
const selMat = new THREE.MeshBasicMaterial({ color: '#1f5fbf', transparent: true, opacity: 0.55, side: THREE.DoubleSide });
const lastMat = new THREE.MeshBasicMaterial({ color: '#e0b000', transparent: true, opacity: 0.35, side: THREE.DoubleSide });
const squareFill = new THREE.PlaneGeometry(1, 1);

function drawHighlights() {
  hlGroup.clear();
  const last = game.history({ verbose: true }).at(-1);
  if (last) for (const s of [last.from, last.to]) {
    const q = new THREE.Mesh(squareFill, lastMat); q.rotation.x = -Math.PI / 2;
    q.position.copy(sqPos(s)); q.position.y = 0.003; hlGroup.add(q);
  }
  if (!selected) return;
  const s = new THREE.Mesh(ringGeo, selMat); s.rotation.x = -Math.PI / 2;
  s.position.copy(sqPos(selected)); s.position.y = 0.005; hlGroup.add(s);
  for (const mv of legal) {
    const capture = !!game.get(mv.to);
    const d = new THREE.Mesh(capture ? ringGeo : dotGeo, capture ? selMat.clone() : hlMat);
    if (capture) { d.rotation.x = -Math.PI / 2; d.material.color.set('#c8102e'); }
    d.position.copy(sqPos(mv.to)); d.position.y = 0.006; hlGroup.add(d);
  }
}

// ---------- game ----------
const game = new Chess();
if (new URLSearchParams(location.search).has("debug")) window.__chess = { game, scene, sync: () => { syncPieces(); status(); }, play: (from, to) => play({ from, to }) };   // for testing positions from the console
let selected = null, legal = [], busy = false;
const modeSel = document.getElementById('mode');

function status() {
  const el = document.getElementById('status');
  const side = game.turn() === 'w' ? 'White' : 'Black';
  if (game.isCheckmate()) el.innerHTML = `<span class="accent">Checkmate.</span> ${side === 'White' ? 'Black' : 'White'} wins`;
  else if (game.isDraw()) el.textContent = game.isStalemate() ? 'Stalemate: draw' : 'Draw';
  else {
    const who = modeSel.value === 'online' ? (game.turn() === net.color ? 'Your move' : "Opponent's move") : `${side} to move`;
    el.innerHTML = `${who}${game.inCheck() ? ' <span class="accent">(check)</span>' : ''}`;
  }
  const h = game.history(); let s = '';
  for (let i = 0; i < h.length; i += 2) s += `${i / 2 + 1}. ${h[i]} ${h[i + 1] || ''}  `;
  const mv = document.getElementById('moves'); mv.textContent = s; mv.scrollTop = mv.scrollHeight;
  const netLine = modeSel.value === 'online' ? `You play ${net.color === 'w' ? 'White' : 'Black'} · ${net.text || 'Connecting…'}` : '';
  document.getElementById('net-status').textContent = netLine;
  document.getElementById('mini-status').innerHTML = el.innerHTML + (netLine ? `<div class="net">${netLine}</div>` : '');
}

// ---------- menu folding: tucks away once a game starts, reopens on New game ----------
const panel = document.getElementById('panel'), foldBtn = document.getElementById('fold');
function setFolded(f) {
  panel.classList.toggle('folded', f);
  foldBtn.setAttribute('aria-expanded', String(!f));
  foldBtn.title = f ? 'Show menu' : 'Hide menu';
}
foldBtn.onclick = () => setFolded(!panel.classList.contains('folded'));

function animateMove(mesh, to) {
  if (document.hidden) return Promise.resolve();   // background tab gets no frames: just place the piece
  return new Promise(res => {
    const from = mesh.position.clone(), end = sqPos(to);
    const knight = mesh.userData.piece.type === 'n';
    const dur = 320, t0 = performance.now();
    (function step(now) {
      const t = Math.min(1, (now - t0) / dur), e = t < .5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
      mesh.position.lerpVectors(from, end, e);
      mesh.position.y = knight ? Math.sin(t * Math.PI) * 0.6 : Math.sin(t * Math.PI) * 0.08;
      t < 1 ? requestAnimationFrame(step) : res();
    })(t0);
  });
}

async function play(mv, remote = false) {
  let res;
  try { res = game.move({ from: mv.from, to: mv.to, promotion: 'q' }); }
  catch { if (remote) sendSync(); return null; }          // an out-of-step move from the other player: compare notes
  game.undo();
  busy = true; selected = null; legal = [];
  const mesh = pieceAt[mv.from];
  game.move({ from: mv.from, to: mv.to, promotion: 'q' });
  if (modeSel.value === 'online') { if (!remote) send({ t: 'move', from: mv.from, to: mv.to, ply: game.history().length - 1 }); saveRoom(); }
  if (game.history().length === 1) setFolded(true);   // first move of a game: get the menu out of the way
  const victim = pieceAt[mv.to];
  if (victim && victim !== mesh) pieceGroup.remove(victim);
  if (mesh) await animateMove(mesh, mv.to);
  syncPieces(); drawHighlights(); status();
  busy = false;
  if (modeSel.value === 'ai' && game.turn() === 'b' && !game.isGameOver()) setTimeout(aiMove, 150);
  return res;
}

// ---------- simple computer opponent (alpha-beta, depth 3) ----------
const VAL = { p: 100, n: 320, b: 330, r: 500, q: 900, k: 0 };
function evaluate() {
  let s = 0;
  const b = game.board();
  for (let r = 0; r < 8; r++) for (let f = 0; f < 8; f++) {
    const p = b[r][f]; if (!p) continue;
    const centre = 3.5 - Math.max(Math.abs(3.5 - r), Math.abs(3.5 - f));
    let v = VAL[p.type] + (p.type === 'k' ? 0 : centre * (p.type === 'p' ? 4 : 8));
    if (p.type === 'p') v += (p.color === 'w' ? 6 - r : r - 1) * 6;
    s += p.color === 'w' ? v : -v;
  }
  return s;
}
function order(moves) { return moves.sort((a, b) => (b.captured ? VAL[b.captured] : 0) - (a.captured ? VAL[a.captured] : 0)); }
function search(depth, alpha, beta, max) {
  if (game.isCheckmate()) return max ? -1e6 - depth : 1e6 + depth;
  if (game.isDraw()) return 0;
  if (depth === 0) return evaluate();
  for (const m of order(game.moves({ verbose: true }))) {
    game.move(m); const v = search(depth - 1, alpha, beta, !max); game.undo();
    if (max) { if (v > alpha) alpha = v; } else { if (v < beta) beta = v; }
    if (alpha >= beta) break;
  }
  return max ? alpha : beta;
}
function aiMove() {
  const max = game.turn() === 'w';
  let best = null, bestV = max ? -Infinity : Infinity;
  const moves = order(game.moves({ verbose: true }));
  for (const m of moves) {
    game.move(m); const v = search(2, -Infinity, Infinity, !max) + Math.random() * 4; game.undo();
    if (max ? v > bestV : v < bestV) { bestV = v; best = m; }
  }
  if (best) play(best);
}

// ---------- input ----------
const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
let downAt = null;
renderer.domElement.addEventListener('pointerdown', e => { downAt = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', e => {
  if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 6) return; // was a drag
  if (busy || game.isGameOver()) return;
  if (modeSel.value === 'ai' && game.turn() === 'b') return;
  if (modeSel.value === 'online' && (game.turn() !== net.color || !net.open)) return;
  ptr.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  ray.setFromCamera(ptr, camera);
  const hit = ray.intersectObjects([...pieceGroup.children, ...squareMeshes])[0];
  if (!hit) return;
  const sq = hit.object.userData.square;
  const target = legal.find(m => m.to === sq);
  if (selected && target) { play(target); return; }
  const p = game.get(sq);
  if (p && p.color === game.turn()) { selected = sq; legal = game.moves({ square: sq, verbose: true }); }
  else { selected = null; legal = []; }
  drawHighlights();
});

function newGame(remote = false) {
  game.reset(); selected = null; legal = []; syncPieces(); drawHighlights(); status(); setFolded(false);
  if (modeSel.value === 'online') { if (!remote) send({ t: 'new' }); saveRoom(); }
}
document.getElementById('new').onclick = () => { if (!busy) newGame(); };
document.getElementById('undo').onclick = () => {
  if (busy) return;
  game.undo();
  if (modeSel.value === 'ai' && game.turn() === 'b') game.undo();
  selected = null; legal = []; syncPieces(); drawHighlights(); status();
};
modeSel.onchange = () => {
  if (modeSel.value === 'online') { if (!net.peer) goOnline('host'); }
  else if (net.peer) leaveOnline();
  document.getElementById('undo').disabled = modeSel.value === 'online';
  if (modeSel.value === 'ai' && game.turn() === 'b' && !busy) aiMove();
  status();
};

// ---------- online 1v1: two browsers connected peer-to-peer (PeerJS / WebRTC) ----------
// The host plays White and gets a link (?join=<room>); the guest opens it and plays Black.
// Moves go straight between the browsers. Each side also keeps the game in localStorage, and on
// every (re)connection both send their move list: the longer one wins, and if they disagree the host's does.
const net = { peer: null, conn: null, open: false, role: null, room: null, color: 'w', text: '', retry: null, Peer: null };
let moveQueue = Promise.resolve();
const roomKey = () => `chess-archive:${net.room}`;
function saveRoom() { if (net.room) localStorage.setItem(roomKey(), JSON.stringify({ moves: game.history(), set: setSel.value })); }
function send(msg) { if (net.conn && net.open) net.conn.send(msg); }
function sendSync() { send({ t: 'sync', moves: game.history(), set: setSel.value }); }
function netStatus(text) { net.text = text; status(); }
function faceSide(color) {
  const z = color === 'b' ? -1 : 1;
  controls.target.set(0, 0, 0.3 * z); camera.position.set(0, 9.5, 9.5 * z); fitCamera(); controls.update();
}
function restore(moves) {
  game.reset();
  for (const m of moves) { try { game.move(m); } catch { break; } }
  selected = null; legal = []; syncPieces(); drawHighlights(); status(); saveRoom();
  if (moves.length) setFolded(true);
}
function pickSet(id, remote = false) {
  const def = sets.find(s => s.id === id); if (!def) return;
  setSel.value = id; loadSet(def);
  if (modeSel.value === 'online') { if (!remote) send({ t: 'set', id }); saveRoom(); }
}
async function goOnline(role, room) {
  modeSel.value = 'online'; document.getElementById('undo').disabled = true;
  net.role = role; net.color = role === 'host' ? 'w' : 'b';
  net.room = room || 'chessarchive-' + Math.random().toString(36).slice(2, 10);
  history.replaceState(null, '', `?${role === 'host' ? 'host' : 'join'}=${net.room}`);
  const saved = JSON.parse(localStorage.getItem(roomKey()) || 'null');
  if (saved?.set && saved.set !== setSel.value) pickSet(saved.set, true);
  restore(saved?.moves || []);
  faceSide(net.color);
  document.getElementById('online').hidden = false;
  document.getElementById('invite-row').hidden = role !== 'host';
  document.getElementById('invite').value = `${location.origin}${location.pathname}?join=${net.room}`;
  netStatus('Connecting…');
  try { const m = await import('https://cdn.jsdelivr.net/npm/peerjs@1.5.4/+esm'); net.Peer = m.Peer || m.default; }
  catch { netStatus('Could not load the connection library'); return; }
  openPeer();
}
function openPeer() {
  const peer = net.peer = new net.Peer(net.role === 'host' ? net.room : undefined);
  peer.on('open', () => { if (net.role === 'host') netStatus(net.open ? 'Connected' : 'Waiting for your opponent to open the link'); else connect(); });
  peer.on('connection', c => { if (net.role === 'host') attach(c); });
  peer.on('disconnected', () => { if (net.peer === peer && !peer.destroyed) setTimeout(() => !peer.destroyed && peer.reconnect(), 1500); });
  peer.on('error', e => {
    if (net.peer !== peer) return;
    if (e.type === 'unavailable-id') { netStatus('Reopening the game…'); peer.destroy(); net.retry = setTimeout(openPeer, 4000); }   // after a reload the old id is held for a moment
    else if (e.type === 'peer-unavailable') { netStatus('Waiting for the host to be online'); retryLater(); }
    else netStatus(`Connection problem (${e.type}), retrying…`), retryLater();
  });
}
function connect() { if (net.peer && !net.peer.destroyed && net.peer.open) attach(net.peer.connect(net.room, { reliable: true })); }
function retryLater() { clearTimeout(net.retry); if (net.role === 'guest') net.retry = setTimeout(connect, 3000); }
function attach(c) {
  if (net.conn && net.conn !== c) net.conn.close();
  net.conn = c;
  c.on('open', () => { if (net.conn !== c) return; net.open = true; netStatus('Connected'); sendSync(); });
  c.on('data', m => { if (net.conn === c) onData(m); });
  c.on('close', () => {
    if (net.conn !== c) return;
    net.open = false; netStatus('Opponent disconnected, waiting for them to come back'); retryLater();
  });
}
function onData(m) {
  if (!m || typeof m !== 'object') return;
  if (m.t === 'move') moveQueue = moveQueue.then(() => m.ply === game.history().length ? play(m, true) : sendSync());
  else if (m.t === 'sync' && Array.isArray(m.moves)) moveQueue = moveQueue.then(() => reconcile(m.moves.map(String), m.set));
  else if (m.t === 'new') moveQueue = moveQueue.then(() => newGame(true));
  else if (m.t === 'set') pickSet(String(m.id), true);
}
function reconcile(theirs, theirSet) {
  const mine = game.history();
  const startsWith = (a, b) => b.every((s, i) => a[i] === s);   // a begins with b
  if (theirs.length > mine.length && startsWith(theirs, mine)) restore(theirs);
  else if (!startsWith(mine, theirs) && !startsWith(theirs, mine) && net.role === 'guest') restore(theirs);
  if (net.role === 'guest' && theirSet && theirSet !== setSel.value) pickSet(theirSet, true);
  const now = game.history();
  if (now.length !== theirs.length || !startsWith(now, theirs)) sendSync();   // they are behind: send ours back
}
function leaveOnline() {
  clearTimeout(net.retry);
  net.peer?.destroy(); net.conn = null; net.peer = null; net.open = false; net.room = null; net.color = 'w'; net.text = '';
  document.getElementById('online').hidden = true;
  history.replaceState(null, '', location.pathname);
  faceSide('w');
}
document.getElementById('copy').onclick = async () => {
  const inp = document.getElementById('invite');
  try { await navigator.clipboard.writeText(inp.value); } catch { inp.select(); document.execCommand('copy'); }
  document.getElementById('copy').textContent = 'Copied';
  setTimeout(() => document.getElementById('copy').textContent = 'Copy', 1500);
};

// ---------- boot ----------
const { sets } = await (await fetch('sets/sets.json', { cache: 'no-cache' })).json();
const setSel = document.getElementById('set');
for (const s of sets) setSel.add(new Option(s.year ? `${s.name}: ${s.designer} (${s.year})` : s.name, s.id));
setSel.onchange = () => pickSet(setSel.value);
await loadSet(sets[0]);
status();
{
  const q = new URLSearchParams(location.search);
  if (q.get('host')) goOnline('host', q.get('host'));
  else if (q.get('join')) goOnline('guest', q.get('join'));
}

renderer.setAnimationLoop(() => { controls.update(); composer.render(); });
