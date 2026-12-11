/** Render local jaṅghā study meshes with the released viewer's stone library. */
import { mkdir, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

const viewer = process.argv[2];
if (!viewer) throw new Error('Pass the path to a checkout of the released viewer.');
const root = path.resolve(viewer);
const require = createRequire(path.join(root, 'package.json'));
const { createServer } = await import(require.resolve('vite'));
const { chromium } = require('@playwright/test');
const integrated = process.argv.includes('--v10.6d');
const study = integrated ? 'v10.6d' : 'v10.6c';
const entry = '/generated/' + study + '-study';
const scratch = path.join(root, 'viewer', entry);
const matchedArchives = {
  'karna-v106c': '../v10.6c-study/karna-55.glb',
  'pratiratha-v106c': '../v10.6c-study/pratiratha-35.glb',
  'quadrant-v106c': '../v10.6c-study/quadrant-trial.glb',
};
const captures = path.join(scratch, 'captures');
await mkdir(captures, { recursive: true });
await writeFile(path.join(scratch, 'render.html'), `<!doctype html><meta charset="utf-8">
<link rel="icon" href="data:,"><title>${study} pilaster study</title>
<style>html,body{margin:0;background:#eee9df;overflow:hidden}canvas{display:block}</style>
<canvas></canvas><script type="module" src="./render.js"></script>`);
await writeFile(path.join(scratch, 'render.js'), `
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createStoneLibrary } from '/stone-materials.js';
import { daylight, placeSun } from '/stone-lighting.js';
import { disposeScene } from '/scene.js';

const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('canvas'), antialias: true });
renderer.setPixelRatio(1);
renderer.setSize(innerWidth, innerHeight);
renderer.setClearColor('#eee9df', 1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.autoUpdate = false;
const sky = new THREE.HemisphereLight('#e9f3ff', '#92785e', 1);
const sun = new THREE.DirectionalLight('#fff4e4', 1);
sun.shadow.mapSize.setScalar(2048);
sun.shadow.bias = -.00017;
sun.shadow.radius = 2.4;
const scene = new THREE.Scene();
scene.add(sky, sun, sun.target);
scene.environmentRotation.y = .56;
const library = createStoneLibrary(renderer, { preferCompressed: true, useEnvironment: true });
const clay = new THREE.MeshStandardMaterial({
  color: '#be9678', roughness: .89, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide,
});
const loader = new GLTFLoader();
const poses = await fetch('./views.json').then(response => response.json());
const matchedArchives = ${JSON.stringify(matchedArchives)};
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, .05, 300);
const normal = v => new THREE.Vector3(...v);
let model;
let current;
let meshes;
let bounds;

async function load(id) {
  if (current === id) return;
  if (model) {
    scene.remove(model);
    for (const [node, original] of meshes) node.material = original;
    disposeScene(model);
  }
  model = (await loader.loadAsync(matchedArchives[id] ?? './' + id + '.glb')).scene;
  current = id;
  meshes = [];
  model.traverse(node => { if (node.isMesh) meshes.push([node, node.material]); });
  scene.add(model);
  bounds = new THREE.Box3().setFromObject(model);
}

window.captureBay = async ({ model: id, role, view, material, light }) => {
  await load(id);
  const stone = material === 'weathered' ? await library.get('weathered') : null;
  scene.environment = stone?.environment ?? null;
  const profile = daylight[light];
  sky.intensity = profile.bounce * (stone ? 1 : 1.22);
  sun.intensity = profile.intensity;
  scene.environmentIntensity = profile.sky;
  sun.castShadow = light === 'oblique';
  const north = view === 'quadrant-north';
  const fullOblique = ${integrated} && view === 'quadrant-oblique';
  const basis = normal(poses[role]?.normal ?? (north ? [0, 0, -1] : fullOblique ? [1, 0, -.82] : [1, 0, 0]));
  const across = normal(poses[role]?.across ?? [0, 0, 1]);
  for (const [node] of meshes) {
    node.castShadow = node.receiveShadow = sun.castShadow;
    node.material = stone ? (node.geometry.hasAttribute('normal') ? stone.smooth : stone.flat) : clay;
  }
  // Keep the light fixed relative to each chosen face so both bays read comparably.
  const bearing = Math.atan2(basis.x, basis.z) * 180 / Math.PI;
  placeSun(sun, bounds, bearing + profile.azimuth, profile.elevation);
  renderer.shadowMap.needsUpdate = true;
  let centre;
  let direction;
  let span;
  if (view.startsWith('quadrant')) {
    centre = new THREE.Vector3(8.9, 16.7, -8.9);
    direction = view.endsWith('east') ? new THREE.Vector3(1, 0, 0)
      : view.endsWith('north') ? new THREE.Vector3(0, 0, -1) : new THREE.Vector3(1, .30, -.82);
    span = ${integrated ? 22 : 20};
  } else if (view.startsWith('recess')) {
    centre = normal(poses[role].centre);
    centre.y -= 1.85;
    direction = basis.clone();
    if (view.endsWith('oblique')) direction.addScaledVector(across, .48).y = .09;
    span = 3.2;
  } else if (view === 'waist') {
    centre = normal(poses[role].waist);
    direction = basis;
    span = 1.65;
  } else if (id.endsWith('-niche')) {
    centre = bounds.getCenter(new THREE.Vector3());
    direction = basis.clone();
    if (view === 'oblique') direction.addScaledVector(across, .52).y = .12;
    span = 4.95;
  } else {
    centre = normal(poses[role].centre);
    direction = basis.clone();
    if (view === 'oblique') direction.addScaledVector(across, .48).y = .10;
    span = 10.0;
  }
  const half = span / 2;
  camera.left = -half * innerWidth / innerHeight;
  camera.right = -camera.left;
  camera.top = half;
  camera.bottom = -half;
  camera.position.copy(centre).addScaledVector(direction.normalize(), 33);
  camera.lookAt(centre);
  camera.updateProjectionMatrix();
  await renderer.compileAsync(scene, camera);
  await new Promise(requestAnimationFrame);
  renderer.render(scene, camera);
  await new Promise(requestAnimationFrame);
  renderer.getContext().finish();
  if (renderer.getContext().getError()) throw new Error('WebGL error drawing ' + id);
};
`);
const server = await createServer({
  configFile: path.join(root, 'vite.config.js'),
  server: { host: '127.0.0.1', port: 4206, strictPort: true },
});
await server.listen();
let browser;
const errors = [];
try {
  browser = await chromium.launch({ executablePath: process.env.BIJAMANDAL_CHROMIUM, args: ['--enable-gpu'] });
  const page = await browser.newPage({ viewport: { width: 900, height: 720 }, deviceScaleFactor: 1 });
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text());
  });
  await page.goto('http://127.0.0.1:4206' + entry + '/render.html');
  await page.waitForFunction(() => typeof window.captureBay === 'function');
  async function record(model, role, view, material, light) {
    const name = [model, view, material, light].join('-');
    await page.evaluate(options => window.captureBay(options), { model, role, view, material, light });
    await page.locator('canvas').screenshot({ path: path.join(captures, name + '.png') });
  }
  if (integrated) {
    for (const role of ['karna', 'pratiratha']) {
      for (const model of ['v106c', 'deeper']) {
        for (const view of ['front', 'oblique']) await record(role + '-' + model, role, view, 'clay', 'diffuse');
      }
      for (const model of ['standard', 'deeper']) {
        for (const material of ['clay', 'weathered']) {
          await record(role + '-' + model, role, 'recess-oblique', material, 'oblique');
        }
        await record(role + '-' + model, role, 'recess-front', 'clay', 'diffuse');
      }
    }
    for (const model of ['quadrant-v106c', 'quadrant-v106d']) {
      for (const view of ['quadrant-east', 'quadrant-north', 'quadrant-oblique']) {
        await record(model, null, view, 'clay', 'diffuse');
      }
    }
    for (const material of ['clay', 'weathered']) {
      for (const light of ['diffuse', 'oblique']) {
        await record('quadrant-v106d', null, 'quadrant-oblique', material, light);
      }
    }
  } else {
    for (const [role, selected] of [['karna', 55], ['pratiratha', 35]]) {
      for (const width of [35, 55, 75]) await record(role + '-' + width, role, 'waist', 'clay', 'oblique');
      for (const view of ['front', 'oblique']) {
        await record(role + '-' + selected, role, view, 'clay', 'diffuse');
        await record(role + '-niche', role, view, 'clay', 'diffuse');
      }
      for (const material of ['clay', 'weathered']) {
        for (const light of ['diffuse', 'oblique']) await record(role + '-niche', role, 'oblique', material, light);
      }
    }
    for (const model of ['quadrant-retained', 'quadrant-trial']) {
      for (const view of ['quadrant-east', 'quadrant-oblique']) await record(model, null, view, 'clay', 'diffuse');
    }
    for (const material of ['clay', 'weathered']) {
      for (const light of ['diffuse', 'oblique']) await record('quadrant-trial', null, 'quadrant-oblique', material, light);
    }
  }
  if (errors.length) throw new Error(errors.join('\n'));
} finally {
  await browser?.close();
  await server.close();
}
