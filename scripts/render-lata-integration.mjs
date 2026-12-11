// Render the density comparisons against the v10.3 scene without altering its GLB.
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const root = fileURLToPath(new URL('../', import.meta.url));
const stage = process.argv[2];
const study = {
  mahanasi: 'v10.5d-study', jangha: 'v10.6e-study',
}[stage] ?? 'v10.4c-density-review';
const review = join(root, 'viewer/generated', study);
const checks = join(root, 'geometry/verification/v10.4c-integration');
const directory = resolve(process.argv[3] ?? join(review, 'captures'));
if (!['density', 'full', 'mahanasi', 'jangha'].includes(stage)) throw new Error('Choose density, full, mahanasi or jangha.');
await mkdir(directory, { recursive: true });
await writeFile(join(review, 'render.html'), `<!doctype html><meta charset="utf-8"><title>Latā renders</title>
<style>html,body{margin:0;background:#f4efe5}canvas{display:block}</style><script type="module" src="./render-runtime.js"></script>`);
await writeFile(join(review, 'render-runtime.js'), `
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
const renderer = new THREE.WebGLRenderer({antialias:true, preserveDrawingBuffer:true});
renderer.setPixelRatio(1);
renderer.setClearColor('#f4efe5');
renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.append(renderer.domElement);
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const scene = new THREE.Scene();
const key = new THREE.DirectionalLight('#fff3df', 2.35);
key.position.set(3, 7, 5);
const fill = new THREE.DirectionalLight('#fff5e4', .44);
fill.position.set(-4, 1, -3);
scene.add(key, fill, new THREE.HemisphereLight('#f0e9df', '#826652', 1.53));
const stone = new THREE.MeshStandardMaterial({ color: '#b89472', roughness: .88, side: THREE.DoubleSide });
let context, relief;
function dispose(group) {
  if (!group) return;
  scene.remove(group);
  const geometry = new Set(), materials = new Set();
  group.traverse(o => { if(o.isMesh) {geometry.add(o.geometry); if (o.material !== stone) materials.add(o.material);} });
  geometry.forEach(o => o.dispose());materials.forEach(o => o.dispose());
}
async function load(url) {
  const gltf = await loader.loadAsync(url);
  const group = gltf.scene;
  group.traverse(o => { if(o.isMesh) {o.material.dispose();o.material=stone;} });
  scene.add(group);
  return group;
}
window.contextModel = async (url, hideEast) => {
  dispose(relief); relief = null;
  dispose(context); context = await load(url);
  if (hideEast) {
    let removed = 0;
    context.traverse(o => { if (o.isMesh && /^lata_\\d+_\\d+_.*_0$/.test(o.name)) {o.visible=false; removed++;} });
    if (!removed) throw new Error('Could not isolate the east face');
  }
};
window.overlay = async url => {dispose(relief); relief = await load(url);};
window.frame = ({center,direction,span,width,height}) => {
  renderer.setSize(width,height);
  const wide = span * width / height;
  const camera = new THREE.OrthographicCamera(-wide/2,wide/2,span/2,-span/2,1,450);
  const target = new THREE.Vector3(...center);
  camera.position.copy(target).add(new THREE.Vector3(...direction).normalize().multiplyScalar(165));
  camera.lookAt(target);
  renderer.render(scene,camera);
};
`);

const server = await createServer({ root: join(root, 'viewer'), configFile: join(root, 'vite.config.js'), server: { host: '127.0.0.1', port: 4196, strictPort: true } });
await server.listen();
let browser;
try {
  browser = await chromium.launch({ executablePath: process.env.BIJAMANDAL_CHROMIUM,
    args: stage === 'jangha' ? ['--enable-gpu']
      : ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'], });
  const page = await browser.newPage({ viewport: { width: 690, height: 770 } });
  await page.goto(`http://127.0.0.1:4196/generated/${study}/render.html`);
  await page.waitForFunction(() => typeof window.frame === 'function');
  const fullElevation = { center: [0, 48.25, 0], direction: [1, 0, 0], span: 102, width: 467, height: 572 };
  const fullOblique = { ...fullElevation, direction: [1, .24, .73], span: 108 };
  async function shot(name, config) {
    await page.evaluate(config => window.frame(config), config);
    await page.locator('canvas').screenshot({path: join(directory, `${name}.png`)});
  }
  if (stage === 'density') {
    const rows = (await readFile(join(checks, 'density-trials.csv'), 'utf8')).trim().split('\n').slice(1);
    const prototypes = JSON.parse(await readFile(join(checks, '..', 'v10.4c-review', 'prototype-checks.json'), 'utf8'));
    const tops = Object.fromEntries(['h1', 'h2', 'h3'].map(id => [id, prototypes[`${id}-diminishing`].tier_boundaries_m.at(-1)]));
    for (const id of Object.keys(tops)) {
      await page.evaluate(url => window.contextModel(url, true), `/generated/v10.3-${id}.glb`);
      for (const line of rows.filter(line => line.startsWith(id.toUpperCase()))) {
        const repeats = line.split(',')[1];
        const label = `${id}-${repeats}`;
        await page.evaluate(url => window.overlay(url), `/generated/v10.4c-density-review/${label}-east.glb`);
        await shot(`${label}-elevation`, { ...fullElevation, width: 627 });
        const detail = { direction:[1,.075,.13], width:627, height:414 };
        await shot(`${label}-lower`, { ...detail, center:[15.83,31.39,0], span:7.35 });
        await shot(`${label}-upper`, { ...detail, center:[9.70,tops[id]-2.08,0], span:5.25 });
        console.log(`Rendered actual ${label} context`);
      }
    }
  } else if (stage === 'jangha') {
    const bay = { center: [10.7, 15.2, -9.8], direction: [1, .06, -.83], span: 13,
      width: 690, height: 572 };
    for (const id of ['h1', 'h2', 'h3']) {
      for (const version of ['v10.5d', 'v10.6e']) {
        const label = `${version}-${id}`;
        await page.evaluate(url => window.contextModel(url, false), `/generated/${label}.glb`);
        await shot(`${label}-elevation`, fullElevation);
        await shot(`${label}-oblique`, fullOblique);
        await shot(`${label}-wall`, bay);
        console.log(`Rendered ${label} elevation, oblique and wall`);
      }
    }
  } else if (stage === 'full') {
    for (const id of ['h1','h2','h3']) {
      for (const version of ['v10.3','v10.4c']) {
        const label = `${version}-${id}`;
        await page.evaluate(url => window.contextModel(url, false), `/generated/${label}.glb`);
        await shot(`${label}-elevation`, { ...fullElevation, width: 627 });
        await shot(`${label}-oblique`, fullOblique);
        console.log(`Rendered ${label} elevation and oblique`);
      }
    }
  } else {
    for (const id of ['h1', 'h2', 'h3']) {
      for (const version of ['v10.4c', 'v10.5d']) {
        const label = `${version}-${id}`;
        await page.evaluate(url => window.contextModel(url, false), `/generated/${label}.glb`);
        await shot(`${label}-elevation`, fullElevation);
        await shot(`${label}-oblique`, fullOblique);
        console.log(`Rendered ${label} elevation and oblique`);
      }
    }
  }
} finally {
  await browser?.close();
  await server.close();
}
