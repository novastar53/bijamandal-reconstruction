import { writeFile } from 'node:fs/promises';
import { arch, cpus, platform, release } from 'node:os';
import { chromium, expect } from '@playwright/test';
import { preview } from 'vite';

const publicUrl = process.argv[2] === '-' ? null : process.argv[2];
const output = process.argv[3];
const versions = process.argv.length > 4 ? process.argv.slice(4) : ['v10.5d', 'v10.6e'];
const hypotheses = (process.env.BIJAMANDAL_BENCH_HYPOTHESES ?? 'h1,h2,h3').split(',');
const trials = Number(process.env.BIJAMANDAL_BENCH_TRIALS ?? 2);
if (!Number.isInteger(trials) || trials < 1) throw new Error('Choose a positive trial count.');
if (hypotheses.some(id => !['h1', 'h2', 'h3'].includes(id))) throw new Error('Choose the hypotheses from h1, h2 and h3.');
const viewport = { width: 1280, height: 900 };
const rendererArgs = process.env.BIJAMANDAL_BENCH_SOFTWARE === '1'
  ? ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']
  : ['--enable-gpu'];
const server = publicUrl ? null : await preview({ preview: { host: '127.0.0.1', port: 4195, strictPort: true } });
const baseUrl = publicUrl ?? 'http://127.0.0.1:4195/';
const browser = await chromium.launch({ executablePath: process.env.BIJAMANDAL_CHROMIUM, args: rendererArgs });
const results = [];
try {
  for (const id of hypotheses) {
    for (const version of versions) {
      const model = `${version}-${id}`;
      for (let trial = 1; trial <= trials; trial++) {
        const context = await browser.newContext({ viewport, deviceScaleFactor: 1 });
        const page = await context.newPage();
        const cdp = await context.newCDPSession(page);
        try {
          await cdp.send('Network.enable');
          await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
          await page.route('**/generated/*.glb', route => route.request().url().endsWith(`/${model}.glb`) ? route.continue() : route.abort());
          await page.addInitScript(() => {
            const frames = [];
            const data = [];
            const contexts = new WeakMap();
            const api = WebGL2RenderingContext.prototype;
            const requestFrame = window.requestAnimationFrame;
            let draws = 0;
            const originalBind = api.bindBuffer;
            const originalData = api.bufferData;
            const originalDelete = api.deleteBuffer;
            const bufferState = (gl) => {
              if (!contexts.has(gl)) contexts.set(gl, { bindings: new Map(), sizes: new Map(), total: 0 });
              return contexts.get(gl);
            };
            for (const command of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced']) {
              const draw = api[command];
              api[command] = function (...args) {
                if (this.canvas.id === 'canvas') draws += 1;
                return draw.apply(this, args);
              };
            }
            window.requestAnimationFrame = (callback) => requestFrame.call(window, (time) => {
              const before = draws;
              callback(time);
              if (draws > before && !document.querySelector('#metrics')?.hidden) frames.push(performance.now());
            });
            api.bindBuffer = function (target, buffer) {
              if (this.canvas.id === 'canvas') bufferState(this).bindings.set(target, buffer);
              return originalBind.call(this, target, buffer);
            };
            api.bufferData = function (target, source, ...rest) {
              if (this.canvas.id === 'canvas') {
                const state = bufferState(this);
                const buffer = state.bindings.get(target);
                if (buffer) {
                  const bytes = typeof source === 'number' ? source : source?.byteLength ?? 0;
                  state.total += bytes - (state.sizes.get(buffer) ?? 0);
                  state.sizes.set(buffer, bytes);
                  data[0] = state.total;
                }
              }
              return originalData.call(this, target, source, ...rest);
            };
            api.deleteBuffer = function (buffer) {
              if (this.canvas.id === 'canvas') {
                const state = bufferState(this);
                state.total -= state.sizes.get(buffer) ?? 0;
                state.sizes.delete(buffer);
                data[0] = state.total;
              }
              return originalDelete.call(this, buffer);
            };
            window.viewerBench = { frames, data, draws: () => draws };
          });
          await page.goto(baseUrl, { waitUntil: 'domcontentloaded' });
          const chooser = page.getByLabel('Model version');
          await expect(chooser.locator(`option[value="${model}"]`)).toHaveCount(1);
          if (await chooser.inputValue() !== model) await chooser.selectOption(model, { force: true });
          await expect(chooser).toHaveValue(model);
          await page.waitForFunction(id => document.querySelector('#status')?.textContent === '' &&
            document.querySelector('#stats')?.textContent.includes('draw calls') &&
            performance.getEntriesByType('resource').some(entry => entry.name.endsWith(`/${id}.glb`) && entry.responseEnd > 0), model,
          { timeout: 35_000 }).catch(async (error) => {
            const status = await page.locator('#status').textContent();
            const failure = await page.locator('#stage-error').textContent();
            throw new Error(`${model} trial ${trial} did not render. Status: ${status || 'empty'}. Error: ${failure || 'empty'}.`,
              { cause: error });
          });
          await expect(page.getByRole('alert')).toBeHidden();
          await expect(page.getByLabel('Gavākṣa jāla', { exact: true })).toHaveCount(version === 'v10.3' ? 0 : 1);
          await expect(page.getByRole('checkbox', { name: 'Mahānāsī', exact: true })).toHaveCount(['v10.5d', 'v10.6e', 'v10.8d', 'v10.9e', 'v11.0f','v11.1c-rc.1'].includes(version) ? 1 : 0);
          await expect(page.getByRole('checkbox', { name: 'Jaṅghā detail', exact: true })).toHaveCount(['v10.6e', 'v10.8d', 'v10.9e', 'v11.0f','v11.1c-rc.1'].includes(version) ? 1 : 0);
          const initial = await page.evaluate(id => {
            const row = performance.getEntriesByType('resource').find(item => item.name.endsWith(`/${id}.glb`));
            const frame = window.viewerBench.frames.find(t => t >= row.responseEnd);
            const gl = document.querySelector('#canvas').getContext('webgl2');
            const debug = gl.getExtension('WEBGL_debug_renderer_info');
            return { requestMs: row.duration, transferBytes: row.transferSize, payloadBytes: row.encodedBodySize,
              modelRequestToFirstFrameMs: frame - row.startTime, initialPageToModelFrameMs: frame,
              trackedGlBufferBytes: window.viewerBench.data[0] ?? 0,
              renderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
              firstFrameStats: document.querySelector('#stats').textContent };
          }, model);
          await cdp.send('HeapProfiler.collectGarbage');
          const heap = await cdp.send('Runtime.getHeapUsage');
          await page.getByLabel('Show markers on model').uncheck();
          const frameIntervals = await page.evaluate(async () => {
            const canvas = document.querySelector('#canvas');
            const gl = canvas.getContext('webgl2');
            const samples = [];
            for (let index = 0; index < 6; index++) {
              const start = performance.now();
              const before = window.viewerBench.draws();
              canvas.dispatchEvent(new KeyboardEvent('keydown', { key: index % 2 ? 'ArrowRight' : 'ArrowLeft', bubbles: true }));
              await new Promise(resolve => requestAnimationFrame(resolve));
              gl.finish();
              if (window.viewerBench.draws() <= before) throw new Error('Orbit did not draw a frame.');
              if (index > 0) samples.push(performance.now() - start);
            }
            return samples;
          });
          results.push({ model, trial, ...initial, heap, frameIntervalsMs: frameIntervals });
          const average = frameIntervals.reduce((sum, ms) => sum + ms, 0) / frameIntervals.length;
          console.log(`${model} trial ${trial}: ${Math.round(initial.modelRequestToFirstFrameMs)} ms to first model frame, ${Math.round(average)} ms per orbit frame`);
        } finally {
          await context.close();
        }
      }
    }
  }
} finally {
  const record = { url: baseUrl, browser: browser.version(), host: { platform: platform(), arch: arch(), release: release(), cpu: cpus()[0]?.model },
    viewport, rendererArgs, trials, results };
  if (output) await writeFile(output, `${JSON.stringify(record, null, 2)}\n`);
  else console.log(JSON.stringify(record, null, 2));
  await browser.close();
  if (server) await new Promise(resolve => server.httpServer.close(resolve));
}
