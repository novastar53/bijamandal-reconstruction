/** Exercise the compiled review viewer against its actual geometry and WebGL allocation paths. */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from '@playwright/test';

const directory = process.argv[2];
assert(directory, 'Usage: node scripts/verify-adaptive-lod.mjs OUTPUT_DIRECTORY');
await mkdir(directory, {recursive:true});
const live = process.env.BIJAMANDAL_VIEWER_URL;
const server = live ? undefined : spawn(process.execPath,['tests/serve.mjs'],{stdio:['ignore','ignore','inherit']});
const url = live ?? 'http://localhost:4173/bijamandal-reconstruction/';
const tracker = (await readFile('viewer/studies/lod-measurement.js','utf8')).replaceAll('export function','function');
const init = tracker + `
  const track = bufferTracker();
  const makeContext = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function(type, options) {
    const gl = makeContext.call(this,type,options);
    if (type === 'webgl2' && gl && this.id === 'canvas' && !window.lodGPU) {
      track.attach(gl);
      const debug = gl.getExtension('WEBGL_debug_renderer_info');
      const renderer = debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
      window.lodGPU = {track,renderer,gl};
    }
    return gl;
  };
`;

let browser;
async function mode(page, expected) {
  await page.waitForFunction(value => document.querySelector('#adaptive-lod-status').dataset.mode === value,
    expected,{timeout:20000});
}
async function waitModel(page, version, height) {
  await page.waitForFunction(({version,height}) => document.querySelector('#version').value === version &&
    document.querySelector('#height').textContent === height && !document.querySelector('#status').textContent.trim() &&
    /draw calls/.test(document.querySelector('#stats').textContent),{version,height},{timeout:30000});
}
async function zoom(page, amount) {
  await page.locator('#canvas').hover();
  await page.mouse.wheel(0,amount);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}
const zoomOut = page => zoom(page,3600);
async function open(page, id) {
  await page.evaluate(id => { document.getElementById(id).open = true; }, id);
}

try {
  for (let retry=0;retry<60;retry++) {
    if (await fetch(url).then(r=>r.ok).catch(()=>false)) break;
    assert(retry<59,'The review build was not served.');
    await new Promise(resolve=>setTimeout(resolve,100));
  }
  browser = await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const page = await browser.newPage({viewport:{width:1280,height:900},deviceScaleFactor:1});
  const cdp=await page.context().newCDPSession(page);
  await cdp.send('Network.enable');
  await cdp.send('Network.setCacheDisabled',{cacheDisabled:true});
  await page.addInitScript({content:init});
  const pageErrors = [];
  const requests = [];
  page.on('pageerror',error=>pageErrors.push(error.message));
  page.on('request',request=>{
    if (request.url().includes('/adaptive-lod/') && request.url().endsWith('.glb')) {
      requests.push(new URL(request.url()).pathname.split('/').pop());
    }
  });
  await page.goto(url);
  const rows = [];
  const versions = [['h1','82.49 m'],['h2','85.76 m'],['h3','96.29 m']];
  const checkbox = page.locator('#adaptive-lod');
  const stats = async () => {
    const line = await page.locator('#stats').textContent();
    const numbers = [...line.matchAll(/[\d,]+/g)].map(value=>Number(value[0].replaceAll(',','')));
    const memory = await page.evaluate(() => window.lodGPU.track.snapshot());
    return {calls:numbers[0],triangles:numbers[1],memory};
  };
  for (const [id,height] of versions) {
    console.log('Testing '+id);
    const model = 'v11.1c-rc.1-'+id;
    if (id !== 'h1') await page.locator('#version').selectOption(model);
    await waitModel(page,model,height);
    await open(page,'display-panel');
    assert(!(await checkbox.isChecked()),'Full detail must remain the default.');
    const requestCount = requests.length;
    await zoomOut(page);
    const disabled = await stats();
    assert.equal(requests.length,requestCount);
    await page.locator('[data-view=entrance]').click();
    await zoom(page,-1000);
    await checkbox.check();
    await mode(page,'original');
    assert.equal(requests.length,requestCount,'No proxy request in the entrance close-up.');
    await page.locator('[data-view=orbit]').click();
    const requestStart = await page.evaluate(()=>performance.now());
    await zoomOut(page);
    await mode(page,'proxy');
    const network = await page.evaluate(model => performance.getEntriesByType('resource')
      .filter(item=>item.name.endsWith('/'+model+'.glb') || item.name.endsWith('/'+model+'.json'))
      .map(item=>({path:new URL(item.name).pathname,ms:item.duration,transferBytes:item.transferSize,
        encodedBytes:item.encodedBodySize,decodedBytes:item.decodedBodySize})),model);
    const activationMs = await page.evaluate(start=>performance.now()-start,requestStart);
    const reduced = await stats();
    assert.equal(requests.length,requestCount+1);
    assert(reduced.triangles<disabled.triangles && reduced.calls<=disabled.calls);
    const transitions = [];
    for (let index=0;index<5;index++) {
      await page.evaluate(()=>window.lodGPU.track.resetPeak());
      await page.locator('[data-view=entrance]').click();
      await zoom(page,-1000);
      await mode(page,'original');
      const near = await stats();
      const nearPeak = await page.evaluate(()=>window.lodGPU.track.peak());
      await page.evaluate(()=>window.lodGPU.track.resetPeak());
      await page.locator('[data-view=orbit]').click();
      await zoomOut(page);
      await mode(page,'proxy');
      transitions.push({near,nearPeak,far:await stats(),farPeak:await page.evaluate(()=>window.lodGPU.track.peak())});
    }
    assert.equal(requests.length,requestCount+1,'Transitions use decoded proxy buffers from one download.');
    const farBytes = transitions.map(row=>row.far.memory.bufferBytes);
    assert(Math.max(...farBytes)-Math.min(...farBytes)<65536,'Far buffers grew across repeated swaps.');

    await open(page,'section-panel');
    await page.locator('#section-axis').selectOption('x');
    await mode(page,'original');
    assert((await stats()).triangles>reduced.triangles);
    await page.locator('#section-axis').selectOption('');
    await page.locator('#compare-elevations').click();
    await mode(page,'original');
    await page.locator('#compare-elevations').click();
    await page.locator('#ortho').check();
    await zoomOut(page);
    await mode(page,'proxy');
    await page.locator('#ortho').uncheck();
    await checkbox.uncheck();
    await mode(page,'original');
    const restored = await stats();
    assert.equal(restored.triangles,disabled.triangles);
    assert(restored.memory.bufferBytes <= disabled.memory.bufferBytes+65536);
    rows.push({model,disabled,reduced,restored,transitions,network,activationMs,requests:requests.length-requestCount});
  }

  // Two independent failures. A later opt-in retries from the approved geometry.
  await page.locator('#version').selectOption('v11.1c-rc.1-h1');
  await waitModel(page,'v11.1c-rc.1-h1','82.49 m');
  const primary = '**/adaptive-lod/v11.1c-rc.1-h1.glb';
  const failures = [];
  for (const bad of [{status:503,body:'Unavailable'}, {status:200,body:'Corrupt GLB'}]) {
    await page.route(primary,route=>route.fulfill(bad),{times:1});
    await zoomOut(page);
    await checkbox.check();
    await mode(page,'unavailable');
    assert.equal((await stats()).triangles,rows[0].disabled.triangles);
    failures.push({response:bad.status,fellBack:true});
    await checkbox.uncheck();
    await mode(page,'original');
  }
  await checkbox.check();
  await mode(page,'proxy');

  // Hold an H2 proxy request open, then replace its source model.
  // A late reply must never attach to the H3 batches.
  let release;
  const held = new Promise(resolve=>{ release=resolve; });
  let started;
  const sawRequest = new Promise(resolve=>{ started=resolve; });
  await page.route('**/adaptive-lod/v11.1c-rc.1-h2.glb',async route => {
    started();
    await held;
    await route.continue().catch(()=>{});
  },{times:1});
  await page.locator('#version').selectOption('v11.1c-rc.1-h2');
  await waitModel(page,'v11.1c-rc.1-h2','85.76 m');
  await zoomOut(page);
  await Promise.race([sawRequest,new Promise((_,reject)=>setTimeout(()=>reject(new Error('H2 proxy was never requested.')),15000).unref())]);
  await page.locator('#version').selectOption('v11.1c-rc.1-h3');
  await waitModel(page,'v11.1c-rc.1-h3','96.29 m');
  release();
  await zoomOut(page);
  await mode(page,'proxy');
  assert.equal((await stats()).triangles,rows[2].reduced.triangles);

  await open(page,'material-panel');
  await page.locator('#surface-material').selectOption('weathered');
  await page.waitForFunction(()=>!document.querySelector('#stone-daylight').hidden);
  const settle = () => page.evaluate(() => new Promise(resolve =>
    requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await settle();
  const beforeShadow = await stats();
  await page.locator('#stone-shadows').check();
  await settle();
  await mode(page,'proxy');
  const withShadow = await stats();
  assert(withShadow.calls>beforeShadow.calls || withShadow.memory.imageBytes>beforeShadow.memory.imageBytes);
  await page.locator('#stone-shadows').uncheck();
  await open(page,'layer-panel');
  await settle();
  const jangha = page.getByRole('checkbox',{name:'Jaṅghā detail',exact:true});
  const beforeLayer = await stats();
  await jangha.uncheck();
  await settle();
  const withoutLayer = await stats();
  assert(withoutLayer.triangles<beforeLayer.triangles,{beforeLayer,withoutLayer});
  await jangha.check();
  await settle();
  assert.equal((await stats()).triangles,beforeLayer.triangles);
  await mode(page,'proxy');
  console.log('Testing real WebGL loss and restore');
  const loss = await page.evaluate(async () => {
    const {gl}=window.lodGPU;
    const extension=gl.getExtension('WEBGL_lose_context');
    if (!extension) return {available:false};
    const canvas=gl.canvas;
    const next=event=>new Promise((resolve,reject)=>{
      const failure=setTimeout(()=>reject(new Error('Missing '+event)),10000);
      canvas.addEventListener(event,()=>{clearTimeout(failure);resolve();},{once:true});
    });
    const lost=next('webglcontextlost');
    extension.loseContext();
    await lost;
    const checkboxOnAfterLoss=document.querySelector('#adaptive-lod').checked;
    const restored=next('webglcontextrestored');
    // Chrome makes the lost context restorable after dispatch and reset.
    await new Promise(resolve=>setTimeout(resolve,400));
    extension.restoreContext();
    await restored;
    return {available:true,checkboxOnAfterLoss};
  });
  assert(loss.available && !loss.checkboxOnAfterLoss);
  await settle();
  await mode(page,'original');
  assert.equal((await stats()).triangles,rows[2].disabled.triangles);
  await checkbox.check();
  await mode(page,'proxy');
  console.log('Testing three fallback and three baseline selections');
  const remaining=[['v10.8d-h1','82.49 m'],['v10.8d-h2','85.76 m'],['v10.8d-h3','96.29 m'],
    ['v10.9e-h1','82.49 m'],['v10.9e-h2','85.76 m'],['v10.9e-h3','96.29 m']];
  const beforeArchive = requests.length;
  for (const [id,height] of remaining) {
    await page.locator('#version').selectOption(id);
    await waitModel(page,id,height);
    assert.equal(await page.locator('#adaptive-lod-control').isHidden(),id.startsWith('v10.8d'));
  }
  assert.deepEqual(requests.slice(beforeArchive),['v10.9e-h1.glb','v10.9e-h2.glb','v10.9e-h3.glb']);
  console.log('Testing without GPU timer queries');
  const noTimer = await browser.newPage({viewport:{width:1280,height:900}});
  await noTimer.addInitScript({content: init + `
    const available=WebGL2RenderingContext.prototype.getExtension;
    WebGL2RenderingContext.prototype.getExtension=function(name) {
      return name==='EXT_disjoint_timer_query_webgl2'?null:available.call(this,name);
    };
  `});
  await noTimer.goto(url);
  await waitModel(noTimer,'v11.1c-rc.1-h1','82.49 m');
  assert(await noTimer.evaluate(()=>window.lodGPU.gl.getExtension('EXT_disjoint_timer_query_webgl2')===null));
  await open(noTimer,'display-panel');
  await zoomOut(noTimer);
  await noTimer.locator('#adaptive-lod').check();
  await mode(noTimer,'proxy');
  await noTimer.locator('#adaptive-lod').uncheck();
  await mode(noTimer,'original');
  await noTimer.close();
  assert.deepEqual(pageErrors,[]);
  const renderer = await page.evaluate(()=>window.lodGPU.renderer);
  await writeFile(join(directory,'adaptive-lod-browser.json'),JSON.stringify({
    browser:browser.version(),renderer,rows,failures,retryRecovered:true,lateReplyIgnored:true,
    sectionOriginal:true,comparisonOriginal:true,bothProjections:true,layerAndShadows:true,
    historicalModelControlHidden:true,physicalMobileTested:false,contextLoss:loss,
    modelHeightChecks:9,optionalGPUTimingUnavailablePassed:true,url,
  },null,2)+'\n');
  console.log('Verified all three optional LOD model routes, 15 repeated swaps and failure recovery.');
} finally {
  await browser?.close();
  server?.kill();
}
