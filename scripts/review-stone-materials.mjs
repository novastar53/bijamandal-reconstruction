// Capture and time the released H3 geometry using the viewer's actual stage.
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, devices } from '@playwright/test';
import { createServer } from 'vite';

const root = fileURLToPath(new URL('../', import.meta.url));
const folder = join(root, 'viewer/generated/stone-material-study');
const shots = join(folder, 'captures');
await mkdir(shots, { recursive: true });
await writeFile(join(folder, 'render.html'), `<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stone material study</title><link rel="icon" href="data:,"><style>html,body{margin:0;background:#f2eee7;overflow:hidden}
canvas{display:block;width:100vw;height:100vh}</style><canvas id="canvas"></canvas>
<script type="module" src="./render-runtime.js"></script>`);
await writeFile(join(folder, 'render-runtime.js'), `
import { Box3, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage } from '/scene.js';
import { daylight } from '/stone-lighting.js';
import { stonePresets } from '/stone-materials.js';

const canvas = document.querySelector('canvas');
const parameters = new URLSearchParams(location.search);
for (const preset of Object.values(stonePresets)) {
  if (preset.tile) preset.tile *= Number(parameters.get('scale') ?? 1);
}
let draws;
let frame = 0;
let measuredQueries;
const stage = createStage(canvas, (camera, render) => {
  draws = { calls: render.calls, triangles: render.triangles };
  frame++;
}, {
  preferCompressed: parameters.get('stoneTextures') !== 'webp',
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
const { scene } = await loader.loadAsync('/generated/v10.5d-h3.glb');
const shrine = scene.getObjectByName('kutastambha_b3_S1-2');
if (!shrine) throw new Error('Could not find the named H3 miniature shrine.');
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
  temple: { target: [0, 48.0, 0], direction: [1, .25, .64], span: 116 },
  mahanasi: { target: [16.9, 26.25, 0], direction: [1, .14, .17], span: 6.9 },
  jala: { target: [15.3, 35.0, 0], direction: [1, .06, .20], span: 4.1 },
  kutastambha: { target: centre, direction: [1, .13, -.40], span: 5.6 },
  jangha: { target: [13.7, 12.7, 3.7], direction: [1, .06, .20], span: 8.6 },
  scale: { target: [15.3, 35.0, 0], direction: [1, .06, .20], span: 1.85 },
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
window.stoneLight = async ({ profile, shadows, ambientOcclusion }) => {
  const { azimuth, elevation } = daylight[profile];
  stage.setLighting(profile, azimuth, elevation, { shadows, ambientOcclusion });
  await settled();
};
window.stoneOrbit = async ({ movingSun = false, shadows = false, ambientOcclusion = false } = {}) => {
  const times = [];
  const queries = [];
  for (let i = 0; i < 12; i++) {
    const before = frame;
    const start = performance.now();
    if (i > 2) measuredQueries = queries;
    if (movingSun) {
      stage.setLighting('oblique', daylight.oblique.azimuth + (i % 2 ? 2 : 0),
        daylight.oblique.elevation, { shadows, ambientOcclusion });
    } else {
      stage.controls.rotateLeft(i % 2 ? .035 : -.035);
      stage.controls.update();
    }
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
  return { times, gpuTimes, ...draws, cssViewport: [innerWidth, innerHeight],
    drawingBuffer: [gl.drawingBufferWidth, gl.drawingBufferHeight],
    renderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER) };
};
await window.stoneView('temple');
window.stoneReady = true;
`);

const server = await createServer({ configFile: join(root, 'vite.config.js'), server: { host: '127.0.0.1', port: 4204, strictPort: true } });
await server.listen();
let browser;
const report = [];
const formats = [];
const errors = [];
const viewport = { width: 940, height: 732 };
const presets = ['clay', 'basalt', 'weathered', 'fresh'];
const subjects = ['temple', 'mahanasi', 'jala', 'kutastambha', 'jangha'];
const effects = {
  standard: { shadows: false, ambientOcclusion: false },
  shadows: { shadows: true, ambientOcclusion: false },
  occlusion: { shadows: false, ambientOcclusion: true },
  high: { shadows: true, ambientOcclusion: true },
};

const seed = 5121;
let randomState = seed;
function shuffle(items) {
  const order = items.slice();
  for (let i = order.length - 1; i > 0; i--) {
    randomState = (Math.imul(1664525, randomState) + 1013904223) >>> 0;
    const next = Math.floor(randomState / 4294967296 * (i + 1));
    [order[i], order[next]] = [order[next], order[i]];
  }
  return order;
}

async function open(options, query = '') {
  const page = await browser.newPage(options);
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto(`http://127.0.0.1:4204/generated/stone-material-study/render.html?${query}`);
  await page.waitForFunction(() => window.stoneReady);
  return page;
}

async function capture(page, view, name) {
  await page.evaluate(view => window.stoneView(view), view);
  await page.locator('canvas').screenshot({ path: join(shots, `${name}.png`) });
}

async function runTrials(page, device, cases) {
  for (let trial = 1; trial <= 3; trial++) {
    const order = shuffle(cases);
    console.log(`${device} trial ${trial}: ${order.map(test => test.join('/')).join(' ')}`);
    for (const [preset, effect, view, movement = 'orbit'] of order) {
      const selected = await page.evaluate(preset => window.stoneSelect(preset), preset);
      await page.evaluate(preset => window.stoneLight({ profile: 'oblique', ...preset }), effects[effect]);
      await page.evaluate(view => window.stoneView(view), view);
      const sample = await page.evaluate(options => window.stoneOrbit(options),
        { ...effects[effect], movingSun: movement === 'sun' });
      report.push({ device, trial, preset, effect, view, movement, ...selected, ...sample });
    }
  }
}

try {
  browser = await chromium.launch({ executablePath: process.env.BIJAMANDAL_CHROMIUM, args: ['--enable-gpu'] });
  const desktop = { viewport, deviceScaleFactor: 1 };
  const page = await open(desktop);
  for (const profile of ['diffuse', 'oblique']) {
    await page.evaluate(options => window.stoneLight(options),
      { profile, ...effects[profile === 'oblique' ? 'high' : 'standard'] });
    for (const preset of presets) {
      const info = await page.evaluate(id => window.stoneSelect(id), preset);
      if (profile === 'diffuse') formats.push({ transport: 'auto', preset, ...info });
      for (const view of subjects) await capture(page, view, `${view}-${preset}-${profile}`);
      if (profile === 'diffuse' && preset !== 'clay') await capture(page, 'scale', `scale-${preset}-selected`);
    }
  }
  for (const [effect, options] of Object.entries(effects)) {
    await page.evaluate(options => window.stoneLight({ profile: 'oblique', ...options }), options);
    await page.evaluate(() => window.stoneSelect('fresh'));
    await capture(page, 'mahanasi', `effects-mahanasi-${effect}`);
    await capture(page, 'jangha', `effects-jangha-${effect}`);
  }
  if (!process.env.BIJAMANDAL_CAPTURE_ONLY) {
    const desktopCases = ['temple', 'mahanasi'].flatMap(view => [
      ...presets.map(preset => [preset, 'standard', view]),
      ...['shadows', 'occlusion', 'high'].map(effect => ['fresh', effect, view]),
    ]);
    desktopCases.push(['fresh', 'standard', 'temple', 'sun'], ['fresh', 'shadows', 'temple', 'sun']);
    await runTrials(page, 'desktop', desktopCases);
    const mobile = await open(devices['Pixel 7']);
    // A phone viewport and touch input on the host GPU, not phone hardware.
    await runTrials(mobile, 'Pixel 7 emulation', [
      ...presets.map(preset => [preset, 'standard', 'temple']),
      ['fresh', 'shadows', 'temple'], ['fresh', 'occlusion', 'temple'], ['fresh', 'high', 'temple'],
    ]);
    await mobile.close();
  }
  await page.close();
  for (const [variant, scale] of [['finer', .55], ['coarser', 1.7]]) {
    const scaled = await open(desktop, `scale=${scale}`);
    for (const preset of presets.slice(1)) {
      await scaled.evaluate(id => window.stoneSelect(id), preset);
      await capture(scaled, 'scale', `scale-${preset}-${variant}`);
    }
    await scaled.close();
  }
  const fallback = await open(desktop, 'stoneTextures=webp');
  for (const preset of presets.slice(1)) {
    const info = await fallback.evaluate(id => window.stoneSelect(id), preset);
    formats.push({ transport: 'webp', preset, ...info });
  }
  await capture(fallback, 'scale', 'scale-fresh-webp');
  await fallback.close();
  if (errors.length) throw new Error(errors.join('\n'));
} finally {
  await writeFile(join(folder, 'refinement-benchmark.json'), JSON.stringify({
    browser: browser?.version(), viewport, emulatedDevice: devices['Pixel 7'],
    samplingSeed: seed, model: 'v10.5d-h3', report, formats, errors,
  }, null, 2) + '\n');
  await browser?.close();
  await server.close();
}
