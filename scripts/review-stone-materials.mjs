// Capture and time the released H1 geometry using the viewer's actual stage.
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const root = fileURLToPath(new URL('../', import.meta.url));
const folder = join(root, 'viewer/generated/stone-material-study');
const shots = join(folder, 'captures');
await mkdir(shots, { recursive: true });
await writeFile(join(folder, 'render.html'), `<!doctype html><meta charset="utf-8">
<title>Stone material study</title><link rel="icon" href="data:,"><style>html,body{margin:0;background:#f2eee7;overflow:hidden}
canvas{display:block;width:100vw;height:100vh}</style><canvas id="canvas"></canvas>
<script type="module" src="./render-runtime.js"></script>`);
await writeFile(join(folder, 'render-runtime.js'), `
import { Box3, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage } from '/scene.js';

const canvas = document.querySelector('canvas');
let draws;
let frame = 0;
let measuredQueries;
const stage = createStage(canvas, (camera, render) => {
  draws = { calls: render.calls, triangles: render.triangles };
  frame++;
}, {
  preferCompressed: new URLSearchParams(location.search).get('stoneTextures') !== 'webp',
  profileFrame(draw) {
    if (!measuredQueries || !timer) {
      draw();
      return;
    }
    const query = gl.createQuery();
    gl.beginQuery(timer.TIME_ELAPSED_EXT, query);
    try {
      draw();
    } finally {
      gl.endQuery(timer.TIME_ELAPSED_EXT);
    }
    measuredQueries.push(query);
  },
});
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const { scene } = await loader.loadAsync('/generated/v10.5d-h1.glb');
const shrine = scene.getObjectByName('kutastambha_b3_S1-2');
if (!shrine) throw new Error('Could not find the named H1 miniature shrine.');
const centre = new Box3().setFromObject(shrine).getCenter(new Vector3()).toArray();
stage.setModel(scene, true);
stage.setOrthographic(true);
const gl = canvas.getContext('webgl2');
const timer = gl.getExtension('EXT_disjoint_timer_query_webgl2');
const settled = async () => {
  await new Promise(requestAnimationFrame);
  await new Promise(requestAnimationFrame);
  gl.finish();
};
const views = {
  temple: { target: [0, 41.1, 0], direction: [.74, .28, 1], span: 102 },
  mahanasi: { target: [16.9, 26.25, 0], direction: [1, .14, .17], span: 6.9 },
  jala: { target: [15.3, 35.0, 0], direction: [1, .06, .20], span: 4.1 },
  kutastambha: { target: centre, direction: [1, .13, -.40], span: 5.6 },
};
window.stoneView = async name => {
  const { target, direction, span } = views[name];
  stage.controls.target.fromArray(target);
  const camera = stage.controls.object;
  camera.position.copy(stage.controls.target)
    .addScaledVector(new Vector3(...direction).normalize(), 135);
  camera.zoom = (camera.top - camera.bottom) / span;
  camera.updateProjectionMatrix();
  stage.controls.update();
  stage.invalidate();
  await settled();
};
window.stoneSelect = async id => {
  const start = performance.now();
  await stage.setSurface(id);
  await settled();
  return { selectionMs: performance.now() - start, ...stage.getSurfaceInfo() };
};
window.stoneOrbit = async () => {
  const times = [];
  const queries = [];
  for (let i = 0; i < 12; i++) {
    const before = frame;
    const start = performance.now();
    if (i > 2) measuredQueries = queries;
    stage.controls.rotateLeft(i % 2 ? .035 : -.035);
    stage.controls.update();
    await new Promise(requestAnimationFrame);
    gl.finish();
    if (before === frame) throw new Error('Orbit did not draw a frame.');
    if (i > 2) times.push(performance.now() - start);
  }
  measuredQueries = undefined;
  await new Promise(requestAnimationFrame);
  const gpuTimes = [];
  for (const query of queries) {
    if (!gl.getParameter(timer.GPU_DISJOINT_EXT) && gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) {
      gpuTimes.push(gl.getQueryParameter(query, gl.QUERY_RESULT) / 1e6);
    }
    gl.deleteQuery(query);
  }
  const debug = gl.getExtension('WEBGL_debug_renderer_info');
  return { times, gpuTimes, ...draws, renderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER) };
};
await window.stoneView('temple');
window.stoneReady = true;
`);

const server = await createServer({ configFile: join(root, 'vite.config.js'), server: { host: '127.0.0.1', port: 4204, strictPort: true } });
await server.listen();
let browser;
const report = [];
const errors = [];
try {
  browser = await chromium.launch({ executablePath: process.env.BIJAMANDAL_CHROMIUM, args: ['--enable-gpu'] });
  for (const transport of ['auto', 'webp']) {
    const page = await browser.newPage({ viewport: { width: 940, height: 732 }, deviceScaleFactor: 1 });
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    await page.goto(`http://127.0.0.1:4204/generated/stone-material-study/render.html?stoneTextures=${transport}`);
    await page.waitForFunction(() => window.stoneReady);
    for (const preset of ['clay', 'basalt', 'weathered', 'fresh']) {
      const selected = await page.evaluate(id => window.stoneSelect(id), preset);
      for (const view of ['temple', 'mahanasi', 'jala', 'kutastambha']) {
        await page.evaluate(view => window.stoneView(view), view);
        if (transport === 'auto') await page.locator('canvas').screenshot({ path: join(shots, `${view}-${preset}.png`) });
        else if (view === 'mahanasi' && preset === 'weathered') {
          await page.locator('canvas').screenshot({ path: join(shots, 'mahanasi-weathered-webp.png') });
        }
        if (view === 'temple' || view === 'mahanasi') {
          const runs = [];
          for (let repeat = 0; repeat < 3; repeat++) runs.push(await page.evaluate(() => window.stoneOrbit()));
          const { calls, triangles, renderer } = runs[0];
          report.push({ transport, preset, view, ...selected, calls, triangles, renderer,
            times: runs.flatMap(run => run.times), gpuTimes: runs.flatMap(run => run.gpuTimes) });
        }
      }
      console.log(`${transport}: ${preset} · ${selected.maps.map(map => map.compressed ? 'KTX2' : 'WebP').join(' / ')}`);
    }
    await page.close();
  }
  if (errors.length) throw new Error(errors.join('\n'));
} finally {
  await writeFile(join(folder, 'benchmark.json'), JSON.stringify({ browser: browser?.version(), viewport: [940, 732], report, errors }, null, 2) + '\n');
  await browser?.close();
  await server.close();
}
