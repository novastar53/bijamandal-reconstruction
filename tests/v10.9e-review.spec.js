import { existsSync } from 'node:fs';
import { hasK, productionStart } from './build.js';
import { basename, join } from 'node:path';
import manifest from '../viewer/model-archive.json' with { type: 'json' };
import { expect, test } from '@playwright/test';

test('v11.1c-rc.1 review renders the four-entrance models with independent architectural controls', async ({ page }) => {
  const isLive = Boolean(process.env.BIJAMANDAL_VIEWER_URL);
  test.skip(!isLive && !existsSync('dist/generated/v11.1c-rc.1-h1.glb'),'Requires the v11.1c-rc.1 model bundle.');
  test.skip(!isLive && existsSync('dist/generated/v10.0.glb'),'This check exercises the twelve-model production selector.');
  test.setTimeout(180_000);
  const errors=[];
  page.on('pageerror',error => errors.push(error.message));
  await page.goto(productionStart);
  const model=page.getByLabel('Model version');
  const stats=page.locator('#stats');
  const initial=['v11.1c-rc.1','v11.0f','v10.9e','v10.8d'].flatMap(version =>
    ['h1','h2','h3'].map(hypothesis => version+'-'+hypothesis));
  if (hasK) initial.unshift('revised-k2-h1','revised-k2-h2','revised-k2-h3','revised-k-h1','revised-k-h2','revised-k-h3');
  await expect(model).toHaveValue('v11.1c-rc.1-h1');
  expect(await model.locator('option').evaluateAll(options => options.map(option => option.value))).toEqual(initial);

  const controls=Object.fromEntries(['Wall & portals','Cardinal bhadras','Platform & stairs','Jaṅghā detail',
    'Mahānāsī','Gavākṣa jāla','Crown'].map(name => [name,page.getByRole('checkbox',{name,exact:true})]));
  const section=page.getByLabel('Cut plane');
  for (const [id,height] of [['h1','82.49'],['h2','85.76'],['h3','96.29']]) {
    if (await model.inputValue()!=='v11.1c-rc.1-'+id) await model.selectOption('v11.1c-rc.1-'+id);
    await expect(page.locator('#status')).toBeEmpty({timeout:60_000});
    await expect(page.locator('#height')).toHaveText(height+' m');
    await expect(page.getByRole('alert')).toBeHidden();
    await expect(stats).toContainText('draw calls');
    await page.getByRole('button',{name:'Front',exact:true}).click();
    for (const name of ['Wall & portals','Cardinal bhadras']) {
      const before=await stats.textContent();
      await controls[name].uncheck();
      await expect(stats).not.toHaveText(before);
      for (const [other, control] of Object.entries(controls)) {
        if (other!==name) await expect(control).toBeChecked();
      }
      await controls[name].check();
      await expect(stats).toHaveText(before);
    }
    for (const axis of ['x','z']) {
      await section.selectOption(axis);
      await expect(page.locator('#section-options')).toBeVisible();
      await page.locator('#section-offset').press('ArrowRight');
      await expect(page.locator('#section-value')).toContainText('m');
    }
    await section.selectOption('');
  }
  const annotations=page.locator('#annotations');
  const panel=page.locator('#annotation-panel');
  const openAnnotations=async () => {
    if (await panel.getAttribute('open') === null) await panel.locator('summary').click();
  };
  await openAnnotations();
  await annotations.getByRole('button',{name:'Cardinal portal',exact:true}).click();
  await expect(page.locator('#annotation-kind')).toHaveText('Adopted reconstruction hypothesis');
  await expect(page.locator('#annotation-text')).toContainText('original number of sanctum entrances remains uncertain');
  await annotations.getByRole('button',{name:'Cardinal devakoṣṭha',exact:true}).click();
  await expect(page.locator('#annotation-text')).toContainText('unfigured');

  const materials=page.getByLabel('Surface material');
  await expect(materials.getByRole('option')).toHaveCount(4);
  for (const material of ['basalt','weathered','fresh','clay']) {
    await materials.selectOption(material);
    await expect(materials).toHaveValue(material);
    await expect(page.locator('#height')).toHaveText('96.29 m');
    await expect(page.getByRole('alert')).toBeHidden();
  }
  await model.selectOption('v10.8d-h1');
  await expect(page.locator('#status')).toBeEmpty();
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await openAnnotations();
  await annotations.getByRole('button',{name:'Cardinal portal',exact:true}).click();
  await expect(page.locator('#annotation-kind')).toHaveText('Conjecture');
  expect(errors).toEqual([]);
});


test('all restored permanent archive GLBs render in the current viewer', async ({ page }) => {
  const directory = process.env.BIJAMANDAL_ARCHIVE_RESTORE_DIR;
  test.skip(!directory, 'Supply the directory of independently verified archive GLBs.');
  test.setTimeout(240_000);
  const assets = manifest.releases.flatMap(release => release.assets);
  expect(assets).toHaveLength(17);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('./');
  const fileInput = page.getByLabel('Open local GLB');
  for (const asset of assets) {
    const file = basename(new URL(asset.url).pathname);
    await fileInput.setInputFiles(join(directory,file));
    await expect(page.getByRole('heading',{name:file,exact:true})).toBeVisible();
    await expect(page.locator('#height')).toHaveText(asset.heightM.toFixed(2)+' m');
    await expect(page.locator('#stats')).toContainText('draw calls');
    await expect(page.locator('#adaptive-lod-control')).toBeHidden();
    await expect(page.getByRole('alert')).toBeHidden();
  }
  expect(errors).toEqual([]);
});
