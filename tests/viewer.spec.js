import { existsSync } from 'node:fs';
import { expect, test } from '@playwright/test';

const hasModels = existsSync('dist/generated/v10.1.glb');
const archive = 'viewer/models/bijamandal_v10_0_access.glb';

test('interface loads under the Pages project path and rejects an invalid file', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('./');
  await expect(page.getByRole('heading', { name: 'Bijamaṇḍal' })).toBeVisible();
  if (!hasModels) {
    await expect(page.getByRole('status')).toHaveText('Open a local GLB to explore the model.');
    await expect(page.getByLabel('Model version')).toBeHidden();
    expect((await page.request.get('./generated/v10.1.glb')).status()).toBe(404);
    expect((await page.request.get('./poster.png')).status()).toBe(404);
  }
  await page.getByLabel('Open local GLB').setInputFiles({
    name: 'invalid.glb', mimeType: 'model/gltf-binary', buffer: Buffer.from('invalid'),
  });
  await expect(page.getByRole('alert')).toContainText('Choose a valid GLB file.');
  expect(errors).toEqual([]);
});

test('v10.1 renders, stops drawing when idle, and supports annotations, layers and cross-sections', async ({ page }, info) => {
  test.skip(!hasModels, 'Run npm run build:models for the model-inclusive build.');
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text());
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
  test.skip(hasModels, 'Validated against the asset-free build.');
  const outbound = [];
  await page.route('**/*', (route) => {
    if (route.request().url().startsWith('http://localhost:4173/')) return route.continue();
    outbound.push(route.request().url());
    return route.abort();
  });
  await page.goto('./');
  await page.getByLabel('Open local GLB').setInputFiles(archive);
  await expect(page.getByRole('heading', { name: 'bijamandal_v10_0_access.glb' })).toBeVisible();
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await expect(page.locator('#annotation-panel')).toBeHidden();
  await expect(page.getByRole('alert')).toBeHidden();
  expect(outbound).toEqual([]);
});
