import { test, expect } from '@playwright/test';
import { revisedK2Catalog as models } from '../viewer/model-catalog.js';
import { existsSync } from 'node:fs';

test.skip(!existsSync('dist/generated/revised-k2/web-k2-h1.glb') && !process.env.BIJAMANDAL_VIEWER_URL,'Requires the K2 bundle');
test('K2 detail, entrances, original K and mobile', async ({page},info)=>{
  test.setTimeout(360000);
  const failures=[];
  page.on('pageerror',e=>failures.push(e.message));
  const pick=page.locator('#version'),canvas=page.locator('#canvas');
  await page.goto('./');
  await page.waitForFunction(()=>document.querySelector("#height").textContent||!document.querySelector("#stage-error").hidden);
  expect(await page.locator("#stage-error").textContent()).toBe("");
  const wait=async (q,x)=>expect(page.locator(q)).toHaveText(x,{timeout:60000});
  for (const [i,m] of models.entries()) {
    if(i)await pick.selectOption(m.id);
    await wait('#height',m.targetHeightM.toFixed(2)+' m');
    await expect(pick).toHaveValue(m.id);
    await wait('#paving-value','6.10 m');
    await expect(page.locator('#model-title')).toContainText('Revised K2');
    await expect(canvas).toHaveAttribute('data-relief','far');
    await expect(page.locator('#stats')).toContainText(m.distantTriangles.toLocaleString('en-US'));
    console.log(m.id,await page.locator('#stats').textContent());
    if(!i)await page.screenshot({path:info.outputPath('default.jpg')});
    for(const dir of ['south','east','north','west']){
      const b=page.locator('[data-view="'+dir+'"]');
      await b.click();
      await expect(b).toHaveAttribute('aria-pressed','true');
      await expect(canvas).toHaveAttribute('data-relief','near');
      if(!i&&dir==='south')await page.screenshot({path:info.outputPath('entrance.jpg')});
    }
    await page.locator('[data-view=orbit]').click();
    await expect(canvas).toHaveAttribute('data-relief','far');
  }
  await page.locator('#k-highlight').check();
  await page.locator('#layer-through').uncheck();
  await expect(page.locator('#k-highlight')).not.toBeChecked();
  await page.locator('#layer-through').check();
  await page.locator('#display-panel summary').click();
  await page.locator('#k2-auto').uncheck({timeout:10000});
  await expect(canvas).toHaveAttribute('data-relief','near');
  await page.locator('#k2-auto').check();
  await page.locator('#section-axis').selectOption('x');
  await expect(canvas).toHaveAttribute('data-relief','near');
  await page.locator('#section-axis').selectOption('');
  await page.locator('#jagati-toggle').click();
  await page.locator('#jagati-view').selectOption('terrace');
  await expect(page.locator('.jagati-tag:visible')).toHaveCount(12,{timeout:20000});
  await page.screenshot({path:info.outputPath('courses.jpg')});
  await page.locator('#jagati-toggle').click();
  await page.locator('#compare-elevations').click();
  await expect(page.locator('#scale-bar')).toBeVisible();
  await pick.selectOption('revised-k-h1');
  await wait('#height','82.49 m');
  await wait('#paving-value','5.14 m');
  await page.setViewportSize({width:390,height:844});
  await pick.selectOption(models[0].id);
  await wait('#height','83.45 m');
  await expect(page.locator('#stage-error')).toBeHidden();
  await page.screenshot({path:info.outputPath('mobile.jpg')});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  expect(failures).toEqual([]);
});

test('reject a corrupted K2 download and retain the loaded model', async ({page}) => {
  await page.goto('./?model=revised-k-h1');
  await expect(page.locator('#height')).toHaveText('82.49 m');
  await page.route('**/web-k2-h1.glb', async route => {
    const response = await route.fetch();
    const data = await response.body();
    data[data.length - 1] ^= 1;
    await route.fulfill({response,body:data});
  });
  await page.locator('#version').selectOption(models[0].id);
  await expect(page.locator('#stage-error')).toContainText('checksum mismatch');
  await expect(page.locator('#version')).toHaveValue('revised-k-h1');
  await expect(page.locator('#height')).toHaveText('82.49 m');
});
