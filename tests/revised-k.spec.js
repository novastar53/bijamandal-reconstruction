import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { activeModelCatalog, defaultModel, revisedKCatalog } from '../viewer/model-catalog.js';
import { revisedKLayer, revisedKLayers, entranceDirections } from '../viewer/revised-k.js';

import { hasK, live } from './build.js';

const combined = live || existsSync('dist/generated/' + defaultModel + '.glb');
test.skip(!hasK, 'Requires the revised K viewer.');

test('each bundled GLB matches the ledger and groups all four portal assemblies', async () => {
  test.setTimeout(240_000);
  for (const entry of revisedKCatalog) {
    let buffer;
    if (live) {
      const response = await fetch(new URL(entry.path, process.env.BIJAMANDAL_VIEWER_URL));
      expect(response.status).toBe(200);
      buffer = Buffer.from(await response.arrayBuffer());
    } else {
      buffer = readFileSync('dist/' + entry.path);
    }
    expect(buffer.length).toBe(entry.bytes);
    expect(createHash('sha256').update(buffer).digest('hex')).toBe(entry.sha256);
    const { scene, parser } = await new GLTFLoader().parseAsync(buffer.buffer, '');
    const counts = {};
    const entrances = Array.from({ length: 4 }, () => []);
    let triangles = 0;
    scene.traverse(mesh => {
      if (!mesh.isMesh) return;
      const name = parser.json.nodes[parser.associations.get(mesh).nodes].name;
      const key = revisedKLayer(name);
      counts[key] = (counts[key] ?? 0) + 1;
      triangles += mesh.geometry.index.count / 3;
      if (['sill', 'portal', 'through'].includes(key)) {
        const [, side] = name.match(/^(?:portal_|bhadra_portal_cap_)([0-3])/);
        entrances[side].push(name);
      }
    });
    expect(counts).toEqual({
      stairs: 44, base: 140, deck: 40, kumbha: 1, kalasa: 1, wall: 1, cornice: 1,
      tower: entry.bhumis, crown: 9, portal: 76, through: 20, sill: 12,
    });
    expect(Object.values(counts).reduce((a, b) => a + b)).toBe(entry.placements);
    expect(triangles).toBe(entry.triangles);
    entrances.forEach((names, side) => {
      expect(new Set(names).size).toBe(27);
      expect(names).toContain('bhadra_portal_cap_' + side);
      for (let t = 1; t <= 5; t++) expect(names).toContain(`portal_${side}_T${t}`);
    });
  }
});

test('inspect the four entrances, sections, materials and same-scale elevations', async ({ page }, info) => {
  test.setTimeout(240_000);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  const picker = page.locator('#version');
  const stage = page.locator('#stage');
  const stats = page.locator('#stats');
  const capture = async name => page.screenshot({ path: info.outputPath(name + '.png') });
  const select = async model => {
    await picker.selectOption(model.id);
    await expect(page.locator('#height')).toHaveText(model.targetHeightM.toFixed(2) + ' m');
    await expect(page.locator('#bhumi-count')).toHaveText(String(model.bhumis));
    await expect(page.locator('#adaptive-lod-control')).toBeHidden();
    await expect(page.locator('#stage-error')).toBeHidden();
  };
  await page.goto('./?model=revised-k-h1');
  await expect(picker).toHaveValue('revised-k-h1');
  await expect(picker.locator('option')).toHaveCount(combined ? activeModelCatalog.length + 6 : 6);
  await expect(page.locator('#platform-size')).toHaveText('71.50 m');
  await expect(page.locator('#paving-label')).toHaveText('Paving');
  await expect(page.locator('#k-note')).toContainText('Conjectural');
  await expect(page.locator('#layers input')).toHaveCount(Object.keys(revisedKLayers).length);
  await expect(stats).toContainText('2,713,882');
  await capture('orbit');
  await page.locator('#labels').uncheck();
  for (const side of Object.keys(entranceDirections)) {
    const button = page.locator(`[data-view="${side}"]`);
    await button.click();
    await expect(button).toHaveAttribute('aria-pressed', 'true');
    await expect(stats).toContainText('submitted triangles');
  }
  await stage.getByText('Entrance', { exact: true }).click();
  await expect(page.locator('[data-view="south"]')).toHaveAttribute('aria-pressed', 'true');
  await page.locator('#k-highlight').check();
  await capture('blocks');
  const withStones = await stats.textContent();
  await page.locator('#layer-through').uncheck();
  await expect(stats).not.toHaveText(withStones);
  await expect(page.locator('#k-highlight')).not.toBeChecked();
  await page.locator('#layer-through').check();
  await expect(stats).toHaveText(withStones);
  await page.locator('#surface-material').selectOption('basalt');
  await expect(page.locator('#stone-daylight')).toBeVisible();
  await expect(page.locator('#surface-note')).toContainText('present in the surviving architectural remains');
  await page.locator('#daylight-profile').selectOption('oblique');
  await page.locator('aside').evaluate(el => el.scrollTop = 0);
  await capture('portal');
  await page.locator('#surface-material').selectOption('clay');
  await page.locator('#section-axis').selectOption('x');
  await expect(page.locator('#section-value')).toHaveText('0.0 m');
  await page.locator('#compare-elevations').click();
  await expect(page.locator('#section-axis')).toHaveValue('');
  const width = async () => (await page.locator('#scale-bar').boundingBox()).width;
  await expect.poll(width).toBeGreaterThan(30);
  const scale = await width();
  for (const entry of revisedKCatalog.slice(1)) {
    await select(entry);
    await expect(stats).toContainText(entry.triangles.toLocaleString('en-US'));
    expect(await width()).toBeCloseTo(scale, 1);
  }
  await capture('comparison');
  await page.setViewportSize({ width: 390, height: 844 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await capture('mobile');
  if (combined) {
    await picker.selectOption(defaultModel);
    await expect(page.locator('#adaptive-lod-control')).not.toHaveAttribute('hidden', '');
    await expect(page.locator('#platform-size')).toHaveText('51 m');
    await expect(page.locator('#k-entrances')).toBeHidden();
    await expect(page.locator('#layer-through')).toHaveCount(0);
    await page.locator('#compare-elevations').click();
    await page.locator('#display-panel summary').click();
    await page.locator('#adaptive-lod').check();
    await expect(page.locator('#adaptive-lod-status')).toHaveAttribute('data-mode', 'proxy');
    await select(revisedKCatalog[2]);
    await expect(page.locator('#adaptive-lod-status')).toHaveAttribute('data-mode', 'original');
    await expect(stats).toContainText('2,930,380');
    await expect(page.locator('#adaptive-lod-control')).toHaveAttribute('hidden', '');
  }
  expect(errors).toEqual([]);
});

test('each K tower renders all four entrances and their five upper stones', async ({ page }, info) => {
  test.setTimeout(300_000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const stats = page.locator('#stats');
  const canvas = page.locator('canvas');
  await page.goto('./?model=revised-k-h1');
  await expect(page.locator('#k-note')).toContainText('v10.9e', { timeout: 90_000 });
  await page.locator('#labels').uncheck();
  for (const model of revisedKCatalog) {
    if (model !== revisedKCatalog[0]) await page.locator('#version').selectOption(model.id);
    await expect(page.locator('#version')).toHaveValue(model.id);
    await expect(page.locator('#height')).toHaveText(model.targetHeightM.toFixed(2) + ' m', { timeout: 90_000 });
    await expect(page.locator('#bhumi-count')).toHaveText(String(model.bhumis));
    await expect(page.locator('#stage-error')).toBeHidden();
    await expect(page.locator('#adaptive-lod-control')).toHaveAttribute('hidden', '');
    await page.locator('[data-view="front"]').click();
    await expect(stats).toContainText(model.triangles.toLocaleString('en-US'));
    const elevation = await canvas.screenshot({ path: info.outputPath(model.id + '-front.png') });
    for (const side of Object.keys(entranceDirections)) {
      const button = page.locator(`[data-view="${side}"]`);
      await button.click();
      await expect(button).toHaveAttribute('aria-pressed', 'true');
      await page.locator('#k-highlight').check();
      const full = await canvas.screenshot({ path: info.outputPath(model.id + '-' + side + '.png') });
      expect(full.equals(elevation)).toBe(false);
      const withStones = await stats.textContent();
      await page.locator('#layer-through').uncheck();
      await expect(stats).not.toHaveText(withStones);
      expect((await canvas.screenshot()).equals(full)).toBe(false);
      await page.locator('#layer-through').check();
      await expect(stats).toHaveText(withStones);
    }
  }
  expect(errors).toEqual([]);
});

test('refuse a mismatched review model and keep the previous assembly available', async ({ page }) => {
  test.skip(live, 'The corrupted response and local file checks run only on a local build.');
  await page.goto('./?model=revised-k-h2');
  await expect(page.locator('#height')).toHaveText('85.76 m');
  await page.route('**/revised-k/H1.glb', route => {
    const body = readFileSync('dist/' + revisedKCatalog[0].path);
    body[body.length - 1] ^= 1;
    return route.fulfill({ contentType: 'model/gltf-binary', body });
  });
  await page.locator('#version').selectOption('revised-k-h1');
  await expect(page.locator('#stage-error')).toContainText('checksum mismatch');
  await expect(page.locator('#version')).toHaveValue('revised-k-h2');
  await expect(page.locator('#height')).toHaveText('85.76 m');
  await page.locator('#file').setInputFiles('dist/' + revisedKCatalog[2].path);
  await expect(page.locator('#version')).toHaveValue('revised-k-h3');
  await expect(page.locator('#k-entrances')).toBeVisible();
  await expect(page.locator('#stage-error')).toBeHidden();
});
