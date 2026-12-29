import { expect, test } from '@playwright/test';
import { hasK } from './build.js';

test.skip(!hasK, 'Requires revised K.');

test('Jagatī labels follow the camera, entrances and visible masonry', async ({ page }) => {
  await page.goto('./?model=revised-k-h1');
  const toggle = page.locator('#jagati-toggle');
  const tags = page.locator('.jagati-tag:visible');
  await expect(toggle).toBeVisible();
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await toggle.click();
  await expect(tags).toHaveCount(10);
  const pin = page.locator('.jagati-line').first();
  const original = await pin.getAttribute('style');
  await page.locator('#canvas').press('ArrowLeft');
  await expect(pin).not.toHaveAttribute('style', original);
  await page.locator('#jagati-fit').click();
  await expect(pin).toHaveAttribute('style', original);
  for (const side of ['south', 'west', 'north', 'east']) {
    await page.locator('#jagati-side').selectOption(side);
    for (const [group, count] of Object.entries({ stair: 10, platform: 7, flank: 8, wall: 5, terrace: 12 })) {
      await page.locator('#jagati-view').selectOption(group);
      await expect(tags).toHaveCount(count);
    }
    await expect(tags.last()).toHaveText('T01 · First riser');
  }
  await page.locator('#layer-base').uncheck();
  await expect(tags).toHaveCount(1);
  await expect(tags).toHaveText('D · Top paving');
  await page.locator('#layer-base').check();
  await expect(tags).toHaveCount(12);
  await toggle.click();
  await expect(tags).toHaveCount(0);
  await expect(page.locator('#jagati-bar')).toBeHidden();
  await toggle.click();
  await page.locator('#reset').click();
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
});

test('Mobile deep link, reference sheets, zoom and return to model', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 760 });
  await page.goto('./?model=revised-k-h3&jagati=flank');
  await expect(page.locator('.jagati-tag:visible')).toHaveCount(8);
  await page.locator('#jagati-sheets').click();
  const dialog = page.locator('#jagati-dialog');
  const img = dialog.locator('img');
  for (const id of [5, 6, 7, 1, 2, 3, 4]) {
    await expect(dialog.locator('select')).toHaveValue(String(id));
    await img.evaluate(image => image.decode());
    expect(await img.evaluate(image => image.naturalWidth)).toBeGreaterThan(1500);
    await dialog.locator('[data-step="1"]').click();
  }
  await dialog.locator('[data-zoom]').click();
  expect((await img.boundingBox()).width).toBeGreaterThan(390);
  await dialog.locator('[data-zoom]').click();
  expect((await img.boundingBox()).width).toBeLessThan(390);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(page.locator('#jagati-view')).toHaveValue('flank');
  await page.locator('#jagati-toggle').click();
  await page.locator('#jagati-browse').click();
  await expect(dialog.locator('select')).toHaveValue('1');
  await dialog.getByText('Close').click();
  await expect(dialog).toBeHidden();
});
