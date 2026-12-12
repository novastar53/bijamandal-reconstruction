/** Render the roof studies with the released Three.js stone materials and daylight. */
import { mkdtemp, mkdir, rm, symlink, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { basename, join, resolve } from 'node:path';

const [checkout, geometry, output] = process.argv.slice(2).map(input => resolve(input));
if (!output) throw new Error('Pass the released viewer checkout, study GLB directory, and capture directory.');
const requireViewer = createRequire(join(checkout, 'package.json'));
const { createServer } = await import(requireViewer.resolve('vite'));
const { chromium } = requireViewer('@playwright/test');
const browserRoot = join(checkout, 'viewer');
const stages = ['reference', 'collar', 'ribbed'];
const subjects = ['principal', 'nandi', 'quadrant'];
const models = subjects.flatMap(subject => stages.map(stage => subject + '-' + stage));
await mkdir(join(browserRoot, 'generated'), { recursive: true });
const temp = await mkdtemp(join(browserRoot, 'generated', 'v10.8c-render-'));
const route = '/generated/' + basename(temp) + '/render.html';
let server;
let browser;
try {
  for (const model of models) await symlink(join(geometry, model + '.glb'), join(temp, model + '.glb'));
  await mkdir(output, { recursive: true });
  await writeFile(join(temp, 'render.html'), `<!doctype html><meta charset="utf-8">
    <link rel="icon" href="data:,"><style>body{margin:0;overflow:hidden}canvas{display:block}</style>
    <canvas></canvas><script type="module" src="./study.js"></script>`);
  await writeFile(join(temp, 'study.js'), `
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createStoneLibrary } from '/stone-materials.js';
import { daylight, placeSun } from '/stone-lighting.js';
import { disposeScene } from '/scene.js';

const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('canvas'), antialias: true });
renderer.setPixelRatio(1);
renderer.setSize(innerWidth, innerHeight);
renderer.setClearColor('#f4eee3', 1);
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
const stoneLibrary = createStoneLibrary(renderer, { preferCompressed: true, useEnvironment: true });
const clay = new THREE.MeshStandardMaterial({ color: '#be9678', roughness: .89, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide });
const loader = new GLTFLoader();
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, .05, 240);
let model, key;
let meshes;
let bounds;

async function load(id) {
  if (id === key) return;
  if (model) {
    scene.remove(model);
    for (const [mesh, material] of meshes) mesh.material = material;
    disposeScene(model);
  }
  model = (await loader.loadAsync('./' + id + '.glb')).scene;
  key = id;
  meshes = [];
  model.traverse(mesh => { if (mesh.isMesh) meshes.push([mesh, mesh.material]); });
  scene.add(model);
  bounds = new THREE.Box3().setFromObject(model);
}

window.renderRoof = async ({id, material, light, crest = false}) => {
  await load(id);
  const stone = material === 'weathered' ? await stoneLibrary.get('weathered') : null;
  const profile = daylight[light];
  scene.environment = stone?.environment ?? null;
  scene.environmentIntensity = profile.sky;
  sky.intensity = profile.bounce * (stone ? 1 : 1.22);
  sun.intensity = profile.intensity;
  sun.castShadow = light === 'oblique';
  for (const [mesh] of meshes) {
    mesh.castShadow = mesh.receiveShadow = sun.castShadow;
    mesh.material = stone ? (mesh.geometry.hasAttribute('normal') ? stone.smooth : stone.flat) : clay;
  }
  const quadrant = id.startsWith('quadrant-');
  const direction = quadrant ? new THREE.Vector3(1,.25,1) : new THREE.Vector3(.31,.11,-1);
  const centre = quadrant ? new THREE.Vector3(9.55,24.5,9.55)
    : new THREE.Vector3(0,crest ? 3.16 : 1.815,0);
  const half = quadrant ? 12.55 : crest ? .61 : 2.08;
  const bearing = Math.atan2(direction.x,direction.z)*180/Math.PI;
  placeSun(sun,bounds,bearing+profile.azimuth,profile.elevation);
  renderer.shadowMap.needsUpdate = true;
  camera.left = -half * innerWidth / innerHeight;
  camera.right = -camera.left;
  camera.top = half;
  camera.bottom = -half;
  camera.position.copy(centre).addScaledVector(direction.normalize(),35);
  camera.lookAt(centre);
  camera.updateProjectionMatrix();
  await renderer.compileAsync(scene,camera);
  await new Promise(requestAnimationFrame);
  renderer.render(scene,camera);
  await new Promise(requestAnimationFrame);
  renderer.getContext().finish();
  if (renderer.getContext().getError()) throw new Error('WebGL failed drawing ' + id);
};`);
  server = await createServer({
    configFile: false, root: browserRoot, publicDir: false,
    server: { host: '127.0.0.1', port: 4216, strictPort: true, fs: { allow: [checkout, geometry] } },
  });
  await server.listen();
  browser = await chromium.launch({
    executablePath: process.env.BIJAMANDAL_CHROMIUM, args: ['--enable-gpu'],
  });
  const page = await browser.newPage({ viewport: { width: 700, height: 615 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto('http://127.0.0.1:4216' + route);
  await page.waitForFunction(() => typeof window.renderRoof === 'function');
  for (const id of models) {
    for (const material of ['clay', 'weathered']) {
      for (const light of ['diffuse', 'oblique']) {
        await page.evaluate(options => window.renderRoof(options), { id, material, light });
        await page.locator('canvas').screenshot({ path: join(output, [id, material, light].join('-') + '.png') });
      }
    }
    if (!id.startsWith('quadrant-')) {
      for (const material of ['clay', 'weathered']) {
        await page.evaluate(options => window.renderRoof(options), { id, material, light: 'oblique', crest: true });
        await page.locator('canvas').screenshot({ path: join(output, 'crest-' + id + '-' + material + '.png') });
      }
    }
    console.log('Rendered ' + id);
  }
  if (errors.length) throw new Error(errors.join('\n'));
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp, { recursive: true, force: true });
}
