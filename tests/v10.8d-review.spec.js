import { existsSync } from 'node:fs';
import { expect, test } from '@playwright/test';

test('v10.8d review renders all three hypotheses with independent layers and sections', async ({ page }) => {
  test.skip(Boolean(process.env.BIJAMANDAL_VIEWER_URL) || !existsSync('dist/generated/v10.8d-h1.glb'),
    'Requires the local v10.8d review build.');
  const failures = [];
  page.on('pageerror', error => failures.push(error.message));
  await page.goto('./');
  const choice = page.getByLabel('Model version');
  const stats = page.locator('#stats');
  await expect(choice).toHaveValue('v10.6e-h1');
  await expect(choice.getByRole('option')).toHaveCount(12);
  const canvas = page.locator('#canvas');
  const cut = page.getByLabel('Cut plane');
  const independent = ['Gavākṣa jāla', 'Mahānāsī', 'Jaṅghā detail', 'Wall & portals', 'Platform & stairs'];
  const tower = page.getByRole('checkbox', { name: 'Bhūmis & miniature shrines', exact: true });
  const crown = page.getByRole('checkbox', { name: 'Crown', exact: true });

  for (const [id, height] of [['h1', '82.49'], ['h2', '85.76'], ['h3', '96.29']]) {
    const response = page.waitForResponse(res => res.ok() && res.url().endsWith(`/v10.8d-${id}.glb`));
    await choice.selectOption(`v10.8d-${id}`);
    await response;
    await expect(page.getByLabel('Surface material').getByRole('option')).toHaveCount(4);
    await expect(page.locator('#status')).toBeEmpty();
    await expect(page.locator('#height')).toHaveText(`${height} m`);
    await expect(stats).toContainText('draw calls');
    await page.getByRole('button', { name: 'Front', exact: true }).click();
    await expect(canvas).toBeVisible();
    const drawing = await stats.textContent();
    await crown.uncheck();
    await expect(stats).not.toHaveText(drawing);
    await expect(tower).toBeChecked();
    for (const name of independent) {
      await expect(page.getByRole('checkbox', { name, exact: true })).toBeChecked();
    }
    await crown.check();
    await expect(stats).toHaveText(drawing);
    await tower.uncheck();
    await expect(stats).not.toHaveText(drawing);
    await expect(crown).toBeChecked();
    await tower.check();
    await cut.selectOption('x');
    await expect(page.locator('#section-options')).toBeVisible();
    await page.locator('#section-offset').press('ArrowRight');
    await expect(page.locator('#section-value')).toContainText('m');
    await cut.selectOption('');
    await page.getByRole('button', { name: 'Orbit', exact: true }).click();
    await expect(page.getByRole('alert')).toBeHidden();
  }
  const material = page.getByLabel('Surface material');
  await material.selectOption('weathered');
  await expect(page.locator('#surface-note')).toContainText('informed by photographs');
  await expect(page.locator('#height')).toHaveText('96.29 m');
  await material.selectOption('clay');
  await expect(page.locator('#stone-daylight')).toBeHidden();
  expect(failures).toEqual([]);
});
