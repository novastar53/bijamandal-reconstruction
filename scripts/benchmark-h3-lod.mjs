// Compare H3 and the far-only proxy under the same viewer renderer, camera and clay lighting.
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [fullPath, proxyPath, out] = process.argv.slice(2);
assert(fullPath && proxyPath && out, 'Usage: node scripts/benchmark-h3-lod.mjs APPROVED_H3 PROXY OUTPUT_DIRECTORY');
const files = new Map([['full',fullPath],['proxy',proxyPath]]);
const server = await createServer({ server:{ host:'127.0.0.1', port:4198, strictPort:true },plugins:[{
  name:'study-assets',
  configureServer(server) {
    server.middlewares.use('/h3-study-geometry', async (req,res) => {
      const variant = new URL(req.url, 'http://localhost').searchParams.get('variant');
      const file = files.get(variant);
      if (!file) { res.statusCode=404; res.end(); return; }
      res.setHeader('Content-Length',(await stat(file)).size);
      res.setHeader('Content-Type','model/gltf-binary');
      res.setHeader('Cache-Control','no-store');
      createReadStream(file).pipe(res);
    });
  },
}]});
await server.listen();
const browser = await chromium.launch({ executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu'] });
const results=[];
try {
  for (const [trial, order] of [[1,['full','proxy']],[2,['proxy','full']]]) {
    for (const variant of order) {
      const context = await browser.newContext({ viewport:{ width:1280,height:900 },deviceScaleFactor:1 });
      try {
        const page = await context.newPage();
        await page.addInitScript(() => {
          const sizes = new Map();
          const gl = WebGL2RenderingContext.prototype;
          const bind = gl.bindBuffer;
          const store = gl.bufferData;
          const remove = gl.deleteBuffer;
          const active = new Map();
          gl.bindBuffer = function(target,buffer) {
            active.set(target,buffer);
            return bind.apply(this,arguments);
          };
          gl.bufferData = function(target,data) {
            const bound = active.get(target);
            if (bound) sizes.set(bound,typeof data==='number' ? data : data.byteLength);
            return store.apply(this,arguments);
          };
          gl.deleteBuffer = function(buffer) {
            sizes.delete(buffer);
            return remove.apply(this,arguments);
          };
          window.trackedLODBytes = () => [...sizes.values()].reduce((total,bytes)=>total+bytes,0);
        });
        await page.goto('http://127.0.0.1:4198/studies/h3-lod.html');
        await page.waitForFunction(() => Boolean(window.LODStudy));
        const initial = await page.evaluate(variant=>window.LODStudy.load(variant),variant);
        const trackedBuffers = await page.evaluate(() => window.trackedLODBytes());
        for (const [label,span,center] of [['distant',145,[0,48,0]],['close',25,[7,38,0]]]) {
          await page.evaluate(([span,center])=>window.LODStudy.capture(span,center),[span,center]);
          if(trial===1) await page.locator('canvas').screenshot({path:path.join(out,`${variant}-${label}.png`)});
        }
        const orbitMs = await page.evaluate(() => window.LODStudy.orbit());
        results.push({ variant,trial,trackedBuffers,...initial,orbitMs });
        console.log(variant,trial,Math.round(initial.firstFrameMs),initial.draws,initial.triangles,trackedBuffers);
      } finally {
        await context.close();
      }
    }
  }
  const baseline = results.find(r=>r.variant==='full');
  for (const row of results) {
    assert.deepEqual(row.bounds,baseline.bounds);
    assert.deepEqual(row.groups,baseline.groups);
  }
  await writeFile(path.join(out,'browser.json'),JSON.stringify({ browser:browser.version(),results },null,2)+'\n');
} finally {
  await browser.close();
  await server.close();
}
