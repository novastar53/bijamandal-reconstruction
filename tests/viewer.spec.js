import { existsSync } from 'node:fs';
import { expect, test } from '@playwright/test';

import { hasK, productionStart } from './build.js';
import { activeModelCatalog, catalogFor, defaultModel } from '../viewer/model-catalog.js';
import modelArchive from '../viewer/model-archive.json' with { type: 'json' };

const live = Boolean(process.env.BIJAMANDAL_VIEWER_URL);
const hasModels = live || existsSync('dist/generated/' + defaultModel + '.glb');
const hasReviewModels = !live && existsSync('dist/generated/v10.1.glb');
const archive = process.env.BIJAMANDAL_ARCHIVE_GLB || 'viewer/models/bijamandal_v10_0_access.glb';

test('interface loads under the Pages project path and rejects an invalid file', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('./');
  await expect(page.getByRole('heading', { name: 'Bijamaṇḍal' })).toBeVisible();
  if (!hasModels && !hasK) {
    await expect(page.getByRole('status')).toHaveText('Open a local GLB to explore the model.');
    await expect(page.getByLabel('Model version')).toBeHidden();
    expect((await page.request.get('./generated/v10.1.glb')).status()).toBe(404);
    expect((await page.request.get('./generated/v10.3-h3.glb')).status()).toBe(404);
    expect((await page.request.get('./generated/v10.4c-h1.glb')).status()).toBe(404);
    expect((await page.request.get('./generated/v10.6e-h1.glb')).status()).toBe(404);
    expect((await page.request.get('./poster.png')).status()).toBe(404);
  }
  await page.getByLabel('Open local GLB').setInputFiles({
    name: 'invalid.glb', mimeType: 'model/gltf-binary', buffer: Buffer.from('invalid'),
  });
  await expect(page.getByRole('alert')).toContainText('Choose a valid GLB file.');
  expect(errors).toEqual([]);
});

test('compares each refined hypothesis with its v10.2 baseline at the same orthographic scale', async ({ page }, info) => {
  test.skip(!hasReviewModels, 'Run npm run build:review with the restored archive.');
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('./');
  const choice = page.getByLabel('Model version');
  const compare = page.getByRole('button', { name: 'Compare at same scale' });
  const scale = page.locator('#scale-bar');
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await expect(choice).toHaveValue(defaultModel);
  await choice.selectOption('v10.3-h1');
  await expect(page.getByLabel('Gavākṣa jāla')).toHaveCount(0);
  await page.getByLabel('Show markers on model').uncheck();
  await compare.click();
  await expect(page.getByRole('button', { name: 'Front', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(scale).toBeVisible();
  await expect.poll(async () => (await scale.boundingBox())?.width ?? 0).toBeGreaterThan(40);
  const width = (await scale.boundingBox()).width;
  await page.addStyleTag({ content: '.stage-top, #scale-bar { visibility: hidden }' });
  const canvas = page.locator('canvas');
  for (const [id, height, tiers, rule, vedi] of [
    ['h1', '82.49 m', '7', '⅜ bhāga', '1⅛ bhāga'],
    ['h2', '85.76 m', '7', '¼ bhāga', '1½ bhāga'],
    ['h3', '96.29 m', '9', '¼ bhāga', '2 bhāgas'],
  ]) {
    const refined = page.getByLabel('Refined kūṭastambhas');
    await choice.selectOption('v10.2-' + id);
    await expect(refined).toHaveCount(0);
    await expect(page.locator('#height')).toHaveText(height);
    const baseline = await canvas.screenshot({ path: info.outputPath('v10.2-' + id + '.png') });
    await choice.selectOption('v10.3-' + id);
    await expect(refined).toBeChecked();
    await expect(page.locator('#hypothesis-metrics')).toBeVisible();
    await expect(page.locator('#height')).toHaveText(height);
    await expect(page.locator('#bhumi-count')).toHaveText(tiers);
    await expect(page.locator('#diminution')).toHaveText(rule);
    await expect(page.locator('#vedi-units')).toHaveText(vedi);
    await expect(compare).toHaveAttribute('aria-pressed', 'true');
    expect((await scale.boundingBox()).width).toBeCloseTo(width, 2);
    const render = await canvas.screenshot({ path: info.outputPath('v10.3-' + id + '.png') });
    expect(render.equals(baseline)).toBe(false);
    if (id === 'h1') {
      await refined.uncheck();
      expect((await canvas.screenshot()).equals(render)).toBe(false);
      await refined.check();
    }
  }
  await expect(page.getByRole('alert')).toBeHidden();
  expect(errors).toEqual([]);
});

test('v10.1 renders, stops drawing when idle, and supports annotations, layers and cross-sections', async ({ page }, info) => {
  test.skip(!hasReviewModels, 'Run npm run build:review with the restored archive.');
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    const url = message.location().url;
    if (message.type() === 'error' && !url.endsWith('/favicon.ico')) errors.push({ message: message.text(), url });
  });
  await page.addInitScript(() => {
    window.draws = 0;
    for (const name of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced']) {
      const native = WebGL2RenderingContext.prototype[name];
      WebGL2RenderingContext.prototype[name] = function (...args) {
        window.draws++;
        return native.apply(this, args);
      };
    }
  });
  await page.goto('./');
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await page.getByLabel('Model version').selectOption('v10.1');
  await expect(page.getByLabel('Refined kūṭastambhas')).toHaveCount(0);
  await page.getByText('Display', { exact: true }).click();
  await expect(page.locator('#stats')).toContainText(/draw calls.*triangles.*MB/);
  const draws = await page.evaluate(() => window.draws);
  expect(draws).toBeGreaterThan(50);
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  expect(await page.evaluate(() => window.draws)).toBe(draws);

  await page.locator('#annotations').getByRole('button', { name: 'Cardinal bhadra' }).click();
  await expect(page.locator('#annotation-kind')).toHaveText('v10.1 conjecture');
  await expect(page.getByRole('button', { name: 'Entrance' })).toHaveAttribute('aria-pressed', 'true');
  await page.screenshot({ path: info.outputPath('entrance.png') });
  await page.getByLabel('Show markers on model').uncheck();
  const canvas = page.locator('canvas');
  const entrance = await canvas.screenshot();
  await page.getByLabel('Cardinal bhadras').uncheck();
  expect(await canvas.screenshot()).not.toEqual(entrance);
  await page.getByLabel('Cardinal bhadras').check();
  await page.getByRole('button', { name: 'Front', exact: true }).click();
  await page.getByLabel('Orthographic camera').check();
  const elevation = await canvas.screenshot();
  await page.getByLabel('Cut plane').selectOption('z');
  await expect(page.locator('#section-value')).toHaveText('0.0 m');
  expect(await canvas.screenshot()).not.toEqual(elevation);
  await page.locator('#section-offset').press('ArrowRight');
  await expect(page.locator('#section-value')).toHaveText('0.3 m');
  await page.getByLabel('Reverse cut').check();
  await page.screenshot({ path: info.outputPath('section.png') });

  await page.getByLabel('Model version').selectOption('v10.0');
  await expect(page.getByLabel('Cardinal bhadras')).toHaveCount(0);
  await expect(page.getByLabel('Cut plane')).toHaveValue('');
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await expect(page.getByRole('alert')).toBeHidden();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Orbit', exact: true }).click();
  await page.screenshot({ path: info.outputPath('mobile.png') });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  expect(errors).toEqual([]);
});

test('opens the original archival GLB locally without network upload', async ({ page }) => {
  test.skip(hasModels || hasK, 'Validated against the asset-free build.');
  const outbound = [];
  await page.route('**/*', (route) => {
    if (route.request().url().startsWith('http://localhost:4173/')) return route.continue();
    outbound.push(route.request().url());
    return route.abort();
  });
  await page.goto('./');
  await page.getByLabel('Open local GLB').setInputFiles(archive);
  await expect(page.getByRole('heading', { name: archive.split('/').at(-1), exact: true })).toBeVisible();
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await expect(page.locator('#annotation-panel')).toBeHidden();
  await expect(page.getByRole('alert')).toBeHidden();
  expect(outbound).toEqual([]);
});

test('archive links work from the keyboard and retired models are separate from the production picker', async ({ page }) => {
  test.skip(hasReviewModels, 'The review build intentionally bundles restored archives.');
  await page.goto('./');
  const archivePanel = page.locator('#model-archive');
  const summary = archivePanel.locator('summary');
  await summary.focus();
  await expect(summary).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(archivePanel).toHaveAttribute('open', '');
  const manifestLink = archivePanel.getByRole('link', { name: 'Archive manifest and SHA-256 checksums' });
  await expect(manifestLink).toBeVisible();
  const response = await page.request.get(await manifestLink.getAttribute('href'));
  expect(await response.json()).toEqual(modelArchive);
  for (const release of modelArchive.releases) {
    const records = archivePanel.getByRole('link', { name: release.version + ' release and source records' });
    await expect(records).toHaveAttribute('href', 'https://github.com/' + modelArchive.repository + '/releases/tag/' + release.tag);
    for (const asset of release.assets) {
      await expect(archivePanel.locator('a').filter({ hasText: 'GLB' })
        .and(archivePanel.locator('a[href="' + asset.url + '"]'))).toBeVisible();
      const name = asset.url.split('/').at(-1);
      await expect(page.getByLabel('Model version').locator('option[value="' + name.replace(/\.glb$/, '') + '"]')).toHaveCount(0);
      const oldPath = await page.request.get('./generated/' + name);
      expect(oldPath.status()).toBe(404);
    }
  }
});

test('renders v10.4c with its independent instanced gavākṣa jāla toggle', async ({ page }) => {
  test.skip(!hasReviewModels, 'Run npm run build:review with the restored v10.4c archive.');
  test.setTimeout(150_000);
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('./');
  const choice = page.getByLabel('Model version');
  const stats = page.locator('#stats');
  const jala = page.getByLabel('Gavākṣa jāla', { exact: true });
  const spine = page.getByLabel('Mahānāsīs & latās', { exact: true });
  await expect(choice).toHaveValue(defaultModel);
  await page.getByText('Display', { exact: true }).click();
  const drawCalls = async () => Number((await stats.textContent()).match(/\d+(?= draw calls)/)?.[0] ?? 0);
  for (const [id, height] of [['h1', '82.49 m'], ['h2', '85.76 m'], ['h3', '96.29 m']]) {
    const version = `v10.4c-${id}`;
    if (await choice.inputValue() !== version) await choice.selectOption(version);
    await expect(page.locator('#status')).toBeEmpty();
    await expect(jala).toBeChecked();
    await expect(page.locator('#height')).toHaveText(height);
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const withOrnament = await drawCalls();
    expect(withOrnament).toBeGreaterThan(1);
    await jala.uncheck();
    await expect(spine).toBeChecked();
    await expect.poll(drawCalls).toBe(withOrnament - 1);
    await jala.check();
    await expect.poll(drawCalls).toBe(withOrnament);
  }
  await expect(page.getByRole('alert')).toBeHidden();
  expect(errors).toEqual([]);
});

test('production loads three heights, independently toggles ornament and opens all active models', async ({ page }) => {
  test.skip(!hasModels, 'Run npm run build:models for the model-inclusive build.');
  test.setTimeout(300_000);
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.setViewportSize({ width: 960, height: 700 });
  await page.goto(productionStart);
  const choice = page.getByLabel('Model version');
  const mahanasi = page.getByRole('checkbox', { name: 'Mahānāsī', exact: true });
  const jala = page.getByRole('checkbox', { name: 'Gavākṣa jāla', exact: true });
  const supports = page.getByRole('checkbox', { name: 'Latā spine, rails & seats', exact: true });
  const section = page.getByLabel('Cut plane');
  const calls = async () => Number((await page.locator('#stats').textContent()).match(/\d+(?= draw calls)/)?.[0] ?? 0);
  await expect(choice).toHaveValue(defaultModel);
  const expectedModels = catalogFor(hasK ? 'revised-k-comparison' : hasReviewModels ? 'review' : 'reconstruction');
  expect(await choice.locator('option').evaluateAll(options => options.map(o => o.value)))
    .toEqual(expectedModels.map(model => model.id));
  const currentRelease = defaultModel.slice(0, -3);
  for (const [id, height] of [['h1', '82.49 m'], ['h2', '85.76 m'], ['h3', '96.29 m']]) {
    const version = currentRelease + '-' + id;
    if (await choice.inputValue() !== version) await choice.selectOption(version);
    await expect(mahanasi).toBeChecked();
    await expect(page.locator('#height')).toHaveText(height);
    await page.getByRole('button', { name: 'Side', exact: true }).click();
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const all = await calls();
    expect(all).toBeGreaterThan(2);
    await mahanasi.uncheck({ force: true });
    await expect.poll(calls).toBe(all - 1);
    await expect(jala).toBeChecked();
    await expect(supports).toBeChecked();
    await jala.uncheck({ force: true });
    await expect.poll(calls).toBe(all - 2);
    await mahanasi.check({ force: true });
    await expect.poll(calls).toBe(all - 1);
    await jala.check({ force: true });
    await expect.poll(calls).toBe(all);
    await section.selectOption('x');
    await expect(page.locator('#section-options')).toBeVisible();
    await page.getByLabel('Position').press('ArrowRight');
    await expect(page.locator('#section-value')).toHaveText('0.3 m');
    await page.getByLabel('Position').press('ArrowLeft');
    await page.getByLabel('Reverse cut').check({ force: true });
    await expect(page.locator('#section-value')).toHaveText('0.0 m');
    await section.selectOption('');
  }
  for (const { id: version, targetHeightM } of activeModelCatalog.slice(3)) {
    const height = targetHeightM.toFixed(2) + ' m';
    await choice.selectOption(version);
    await expect(page.locator('#status')).toBeEmpty({ timeout: 60_000 });
    await expect(choice).toHaveValue(version);
    await expect(page.locator('#height')).toHaveText(height);
    await expect(mahanasi).toHaveCount(1);
    await expect(page.getByRole('alert')).toBeHidden();
  }
  await expect(page.getByRole('alert')).toBeHidden();
  expect(errors).toEqual([]);
});

test('PBR presets change the surface while keeping model dimensions, layers and sections', async ({ page }) => {
  test.skip(!hasModels, 'Run npm run build:models for the material-study viewer.');
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1000, height: 740 });
  const errors = [];
  const glbs = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' && message.text().includes('THREE.WebGLProgram')) errors.push(message.text());
  });
  page.on('request', request => {
    if (request.url().endsWith('.glb')) glbs.push(request.url());
  });
  await page.goto(productionStart);
  const material = page.getByLabel('Surface material');
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await expect(material).toHaveValue('clay');
  await expect(material.getByRole('option')).toHaveCount(4);
  const canvas = page.locator('canvas');
  const clay = await canvas.screenshot();
  await expect(page.locator('#stone-daylight')).toBeHidden();
  await material.selectOption('basalt');
  await expect(page.locator('#surface-note')).toHaveText('Black basalt is present in the surviving architectural remains at Bijamaṇḍal.', { timeout: 30_000 });
  expect((await canvas.screenshot()).equals(clay)).toBe(false);
  await material.selectOption('weathered');
  await expect(page.locator('#surface-note')).toHaveText('Colour and patina informed by photographs of the Bijamaṇḍal remains.', { timeout: 30_000 });
  await material.selectOption('fresh');
  await expect(page.locator('#surface-note')).toBeHidden({ timeout: 30_000 });
  const standard = await canvas.screenshot();
  const quality = page.getByLabel('Rendering quality');
  const shadows = page.getByRole('checkbox', { name: 'Soft directional shadows' });
  const occlusion = page.getByRole('checkbox', { name: 'Ambient occlusion' });
  await page.getByLabel('Daylight', { exact: true }).selectOption('oblique');
  await expect(page.locator('#sun-elevation-value')).toHaveText('22°');
  await page.getByLabel('Sun direction').press('ArrowRight');
  await expect(page.locator('#sun-azimuth-value')).toHaveText('25°');
  await quality.selectOption('high');
  await expect(shadows).toBeChecked();
  const high = await canvas.screenshot();
  expect(high.equals(standard)).toBe(false);
  if (await occlusion.isEnabled()) {
    await expect(occlusion).toBeChecked();
    await shadows.uncheck();
    await expect(quality).toHaveValue('custom');
    expect((await canvas.screenshot()).equals(high)).toBe(false);
    await shadows.check();
  }
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await page.getByRole('checkbox', { name: 'Mahānāsī', exact: true }).uncheck();
  await expect(page.getByRole('checkbox', { name: 'Gavākṣa jāla', exact: true })).toBeChecked();
  await page.getByLabel('Cut plane').selectOption('x');
  await page.getByLabel('Position').press('ArrowRight');
  await expect(page.locator('#section-value')).toHaveText('0.3 m');
  await material.selectOption('clay');
  await expect(page.locator('#stone-daylight')).toBeHidden();
  await expect(page.getByLabel('Cut plane')).toHaveValue('x');
  await expect(page.getByRole('checkbox', { name: 'Mahānāsī', exact: true })).not.toBeChecked();
  expect(glbs).toHaveLength(1);
  await material.selectOption('basalt');
  await expect(page.locator('#surface-note')).toHaveText('Black basalt is present in the surviving architectural remains at Bijamaṇḍal.');
  await page.getByLabel('Model version').selectOption('v10.8d-h1');
  await expect(page.locator('#status')).toBeEmpty();
  await expect(material).toHaveValue('basalt');
  await expect(quality).toHaveValue('high');
  await expect(page.getByRole('checkbox', { name: 'Latā spine, rails & seats', exact: true })).toBeChecked();
  await expect(page.getByRole('alert')).toBeHidden();
  expect(errors).toEqual([]);
});

test('stone release shares lazy maps across rapid surface changes and repeated model loads', async ({ page }) => {
  test.skip(!hasModels, 'Run against the model-inclusive build.');
  test.setTimeout(180_000);
  const assets = [];
  page.on('request', request => {
    const url = new URL(request.url());
    if (/\.(webp|ktx2|hdr)$/.test(url.pathname)) assets.push(url.pathname);
  });
  let releaseFresh;
  const freshGate = new Promise(resolve => { releaseFresh = resolve; });
  await page.route(/fresh-albedo-.*\.webp$/, async route => {
    await freshGate;
    await route.continue();
  });
  try {
    await page.goto(productionStart + (hasK ? '&' : '?') + 'stoneTextures=webp');
    const material = page.getByLabel('Surface material');
    const quality = page.getByLabel('Rendering quality');
    const choice = page.getByLabel('Model version');
    await expect(page.locator('#height')).toHaveText('82.49 m');
    await expect(material).toHaveValue('clay');
    await expect(page.locator('#stone-daylight')).toBeHidden();
    expect(assets).toEqual([]);
    await material.selectOption('fresh');
    await expect(page.locator('#surface-note')).toContainText('Loading stone maps');
    await material.selectOption('basalt');
    await expect(page.locator('#surface-note')).toContainText('Black basalt is present');
    await expect(quality).toHaveValue('standard');
    const freshResponse = page.waitForResponse(/fresh-albedo-.*\.webp$/);
    releaseFresh();
    await freshResponse;
    const canvas = page.locator('canvas');
    const basalt = await canvas.screenshot();
    await material.selectOption('weathered');
    await expect(page.locator('#surface-note')).toContainText('Colour and patina');
    await material.selectOption('fresh');
    await expect(page.locator('#surface-note')).toBeHidden();
    expect((await canvas.screenshot()).equals(basalt)).toBe(false);
    for (const [id, height] of [['v10.8d-h3', '96.29 m'], ['v10.9e-h1', '82.49 m'], ['v10.8d-h3', '96.29 m']]) {
      await choice.selectOption(id);
      await expect(page.locator('#status')).toBeEmpty({ timeout: 60_000 });
      await expect(choice).toHaveValue(id);
      await expect(page.locator('#height')).toHaveText(height);
      await expect(material).toHaveValue('fresh');
    }
    await material.selectOption('clay');
    await material.selectOption('weathered');
    await expect(page.locator('#surface-note')).toContainText('Colour and patina');
    expect(assets).toHaveLength(6);
    expect(new Set(assets).size).toBe(6);
    expect(assets.filter(url => url.includes('sandstone-surface'))).toHaveLength(1);
    expect(assets.filter(url => url.endsWith('.hdr'))).toHaveLength(1);
  } finally {
    releaseFresh();
  }
});

test('stone release recovers from texture errors and supports unavailable floating-point targets', async ({ page }) => {
  test.skip(!hasModels, 'Run against the model-inclusive build.');
  const hdrRequests = [];
  const graphicsErrors = [];
  page.on('request', request => {
    if (request.url().endsWith('.hdr')) hdrRequests.push(request.url());
  });
  page.on('console', message => {
    if (/GL_INVALID|Framebuffer is incomplete/.test(message.text())) graphicsErrors.push(message.text());
  });
  // Keep compressed texture detection real and remove only floating-point target support.
  await page.addInitScript(() => {
    const gl = WebGL2RenderingContext.prototype;
    const original = gl.getExtension;
    gl.getExtension = function (name) {
      return /^EXT_color_buffer_(half_)?float$/.test(name) ? null : original.call(this, name);
    };
  });
  let failWebP = true;
  await page.route(/\.ktx2$/, route => route.abort());
  await page.route(/basalt-albedo-.*\.webp$/, route => failWebP ? route.abort() : route.continue());
  await page.goto(productionStart);
  await expect(page.locator('#height')).toHaveText('82.49 m');
  const material = page.getByLabel('Surface material');
  const canvas = page.locator('canvas');
  const clay = await canvas.screenshot();
  await material.selectOption('basalt');
  await expect(page.locator('#surface-note')).toContainText('The selected maps could not be loaded');
  await expect(material).toHaveValue('clay');
  expect((await canvas.screenshot()).equals(clay)).toBe(true);
  failWebP = false;
  const fallback = page.waitForResponse(/basalt-albedo-.*\.webp$/);
  await material.selectOption('basalt');
  expect((await fallback).ok()).toBe(true);
  await expect(page.locator('#surface-note')).toContainText('Black basalt is present');
  await expect(page.locator('#stone-occlusion-note')).toBeVisible();
  await page.getByLabel('Rendering quality').selectOption('high');
  await expect(page.getByRole('checkbox', { name: 'Ambient occlusion' })).toBeDisabled();
  await expect(page.getByRole('checkbox', { name: 'Soft directional shadows' })).toBeChecked();
  expect((await canvas.screenshot()).equals(clay)).toBe(false);
  const glError = await canvas.evaluate(element => element.getContext('webgl2').getError());
  expect(glError).toBe(0);
  expect(graphicsErrors).toEqual([]);
  expect(hdrRequests).toEqual([]);
});

test('stone release draws AO in both projections and regenerates shadows once on slider release', async ({ page }) => {
  test.skip(!hasModels, 'Run against the model-inclusive build.');
  await page.setViewportSize({ width: 1200, height: 900 });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' && /THREE|WebGL/.test(message.text())) errors.push(message.text());
  });
  await page.goto(productionStart);
  await expect(page.locator('#height')).toHaveText('82.49 m');
  const choice = page.getByLabel('Model version');
  await choice.selectOption('v10.8d-h3');
  await expect(page.locator('#height')).toHaveText('96.29 m');
  await page.getByLabel('Surface material').selectOption('fresh');
  await expect(page.locator('#stone-daylight')).toBeVisible();
  await page.getByLabel('Daylight', { exact: true }).selectOption('oblique');
  const canvas = page.locator('canvas');
  const shadows = page.getByRole('checkbox', { name: 'Soft directional shadows' });
  const occlusion = page.getByRole('checkbox', { name: 'Ambient occlusion' });
  await page.getByText('Display', { exact: true }).click();
  const ortho = page.locator('#ortho');
  if (await occlusion.isEnabled()) {
    for (const orthographic of [false, true]) {
      await ortho.setChecked(orthographic);
      await page.getByRole('button', { name: 'Entrance', exact: true }).click();
      await canvas.hover();
      await page.mouse.wheel(0, -220);
      await page.waitForFunction(() => document.querySelector('#status').textContent === '');
      const plain = await canvas.screenshot();
      await occlusion.check();
      expect((await canvas.screenshot()).equals(plain)).toBe(false);
      await page.getByLabel('Cut plane').selectOption('x');
      const section = await canvas.screenshot();
      await page.getByLabel('Position').press('ArrowRight');
      await page.getByRole('checkbox', { name: 'Mahānāsī', exact: true }).uncheck();
      expect((await canvas.screenshot()).equals(section)).toBe(false);
      await page.getByRole('checkbox', { name: 'Mahānāsī', exact: true }).check();
      await page.getByLabel('Cut plane').selectOption('');
      await occlusion.uncheck();
    }
  }
  await page.getByRole('button', { name: 'Orbit', exact: true }).click();
  await shadows.check();
  const calls = async () => Number((await page.locator('#stats').textContent()).split(' draw calls')[0].replace(/\D/g, ''));
  const slider = page.locator('#sun-azimuth');
  await slider.scrollIntoViewIfNeeded();
  const bounds = await slider.boundingBox();
  const x = bounds.x + bounds.width * .6;
  const y = bounds.y + bounds.height / 2;
  await page.mouse.move(x, y);
  const originalAngle = await slider.inputValue();
  await page.mouse.down();
  await page.mouse.move(x + bounds.width * .12, y, { steps: 4 });
  const waitForFrame = () => page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await waitForFrame();
  const dragging = await calls();
  expect(dragging).toBeGreaterThan(1);
  await expect(slider).not.toHaveValue(originalAngle);
  expect(dragging).toBeLessThan(1000);
  await page.mouse.up();
  await expect.poll(calls).toBeGreaterThan(dragging);
  const released = await canvas.screenshot();
  await canvas.hover();
  await page.mouse.wheel(0, -50);
  await expect.poll(calls).toBeLessThanOrEqual(dragging);
  expect((await canvas.screenshot()).equals(released)).toBe(false);
  await expect(shadows).toBeChecked();
  expect(errors).toEqual([]);
});

test('production jaṅghā toggles separately from its structural wall on all three models', async ({ page }) => {
  test.skip(!hasModels, 'Run npm run build:models for the model-inclusive build.');
  test.setTimeout(240_000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(productionStart);
  const choice = page.getByLabel('Model version');
  const jangha = page.getByRole('checkbox', { name: 'Jaṅghā detail', exact: true });
  const wall = page.getByRole('checkbox', { name: 'Wall & portals', exact: true });
  const jala = page.getByRole('checkbox', { name: 'Gavākṣa jāla', exact: true });
  const mahanasi = page.getByRole('checkbox', { name: 'Mahānāsī', exact: true });
  const calls = async () => {
    const stats = await page.locator('#stats').textContent();
    return Number(stats.split(' draw calls')[0].replace(/\D/g, ''));
  };
  await expect(choice).toHaveValue(defaultModel);
  await expect(choice.locator('option[value^="v11.0f-"]')).toHaveCount(3);
  for (const [id, height] of [['h1', '82.49 m'], ['h2', '85.76 m'], ['h3', '96.29 m']]) {
    await choice.selectOption(`v11.0f-${id}`);
    await expect(page.locator('#status')).toBeEmpty({ timeout: 60_000 });
    await expect(page.locator('#height')).toHaveText(height);
    await expect(jangha).toBeChecked();
    await page.getByRole('button', { name: 'Side', exact: true }).click();
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const all = await calls();
    await jangha.uncheck({ force: true });
    await expect.poll(calls).toBeLessThan(all);
    // The 39 reusable meshes are the upper bound after instancing; culling
    // and GLTFLoader's primitive cache can reduce the visible draw count.
    expect(all - await calls()).toBeLessThanOrEqual(39);
    for (const layer of [wall, jala, mahanasi]) await expect(layer).toBeChecked();
    const detailsOff = await calls();
    await wall.uncheck({ force: true });
    await expect.poll(calls).toBeLessThan(detailsOff);
    await wall.check({ force: true });
    await jangha.check({ force: true });
    await expect.poll(calls).toBe(all);
    await page.getByLabel('Cut plane').selectOption('y');
    await expect(page.locator('#section-options')).toBeVisible();
    await page.getByLabel('Cut plane').selectOption('');
    await expect(page.getByRole('alert')).toBeHidden();
  }
  const material = page.getByLabel('Surface material');
  await material.selectOption('weathered');
  await expect(page.locator('#surface-note')).toContainText('Colour and patina informed by photographs');
  await expect(jangha).toBeChecked();
  await material.selectOption('clay');
  if (hasReviewModels) {
    await choice.selectOption('v10.5d-h1');
    await expect(page.locator('#status')).toBeEmpty();
    await expect(jangha).toHaveCount(0);
    await expect(wall).toBeChecked();
  }
  expect(errors).toEqual([]);
});
