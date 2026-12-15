/** Compare shader work at fixed geometry and test adaptive orbit resolution independently. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';
import {copyFile,mkdir,mkdtemp,readFile,rm,stat,writeFile} from 'node:fs/promises';
import {basename,join} from 'node:path';
import {chromium} from '@playwright/test';
import {createServer} from 'vite';
import {createOrbitResolution} from './sandstone-orbit-resolution.mjs';

const [out,certified]=process.argv.slice(2);
assert(certified,'Usage: node scripts/run-sandstone-study.mjs OUTPUT V109E_H1_WEB');
const bytes=await readFile(certified);
const sourceHash=createHash('sha256').update(bytes).digest('hex');
assert.equal(sourceHash,'3c8e35e063466b1036f86bc5bc013ed65f80b5137cf3fd472c2972e3ce05995e');
await mkdir(out,{recursive:true});
const captures=join(out,'captures');
await mkdir(captures,{recursive:true});
await mkdir('viewer/generated',{recursive:true});
const temp=await mkdtemp('viewer/generated/sandstone-study-');
const config=join(temp,'config.json');
const poses={
  overview:{eye:[125,76,148],focus:[0,44,0]},
  close:{eye:[34,17,37],focus:[8.9,13.8,9.2]},
  cardinal:{eye:[11.1,20.4,31.0],focus:[1.2,21.7,14.3]},
};
for(let i=0;i<5;i++) {
  const t=i*.006;
  const camera=poses.close.eye;
  poses['orbit-'+i]={eye:[camera[0]*Math.cos(t)-camera[2]*Math.sin(t),camera[1],
    camera[0]*Math.sin(t)+camera[2]*Math.cos(t)],focus:poses.close.focus};
}
const views=Object.fromEntries(Object.entries(poses).map(([name,pose])=>[
  name,{pose,files:{retained:'source.glb',jointed:'source.glb'}},
]));
await writeFile(config,JSON.stringify({views}));
const routes=new Map([['source.glb',certified],['config',config]]);
const port=4303;
const viewport={width:1280,height:820};
const results=[];
const adaptive=[];
const comparisons=[];
const errors=[];
let server,browser;
try {
  await writeFile(join(temp,'index.html'),'<meta charset="UTF-8"><title>Sandstone GPU comparison</title><link rel="icon" href="data:,"><style>body{margin:0;background:#f6f1e7}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas><script type="module" src="./study.js"></script>');
  await copyFile(new URL('./sandstone-study-render.js',import.meta.url),join(temp,'study.js'));
  server=await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'sandstone-gpu-research',
    configureServer(vite) {
      vite.middlewares.use('/refinement-assets',async(req,res)=>{
        const file=routes.get(new URL(req.url,'http://localhost').searchParams.get('name'));
        if(!file){res.statusCode=404;res.end();return;}
        res.setHeader('Content-Type',file.endsWith('.json')?'application/json':'model/gltf-binary');
        res.setHeader('Content-Length',(await stat(file)).size);
        createReadStream(file).pipe(res);
      });
    },
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  async function open(shader) {
    const page=await browser.newPage({viewport,deviceScaleFactor:1});
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',e=>{if(e.type()==='error') errors.push(e.text());});
    await page.goto('http://127.0.0.1:'+port+'/generated/'+basename(temp)+'/?wall&shader='+shader);
    await page.waitForFunction(()=>Boolean(window.captureMasonry));
    return page;
  }
  async function capture(page,options,file) {
    const input={variant:'retained',lighting:'diffuse',...options};
    const data=await page.evaluate(x=>window.captureMasonry(x),input);
    if(input.testFrames) assert.equal(data.performance.gpuMs.length,input.testFrames);
    if(file) await page.locator('canvas').screenshot({path:join(captures,file)});
    return {...input,...data, ...(file?{file}:{})};
  }
  // Balance order across two independent trials with a fresh page per program.
  for(let trial=0;trial<2;trial++) {
    for(const shader of (trial?['axisBudget','albedoOnly','reference']:['reference','albedoOnly','axisBudget'])) {
      const page=await open(shader);
      for(const material of (trial?['fresh','weathered']:['weathered','fresh'])) {
        for(const view of (trial?['cardinal','close','overview']:['overview','close','cardinal'])) {
          const file=trial===0?shader+'-'+view+'-'+material+'.png':undefined;
          results.push({shader,trial,...await capture(page,{view,material,testFrames:16},file)});
        }
      }
      await page.close();
      console.log(shader,'trial',trial+1,'completed');
    }
  }
  const reference=await open('reference');
  const orbit=createOrbitResolution();
  const fresh=await capture(reference,{view:'close',material:'weathered'},'before-interaction.png');
  let scale=orbit.orbit(true);
  for(let step=0;step<5;step++) {
    const report=await capture(reference,{view:'orbit-'+step,material:'weathered',testFrames:7,resolution:scale});
    const next=orbit.samples(report.performance.gpuMs);
    adaptive.push({step,scale,next,...report});
    scale=next;
  }
  assert(Math.min(...adaptive.map(r=>r.scale))<1);
  const settled=await capture(reference,{view:'close',material:'weathered',resolution:orbit.orbit(false)},'after-interaction.png');
  assert.deepEqual(fresh.drawingBuffer,settled.drawingBuffer);
  assert.deepEqual(fresh.bounds,settled.bounds);
  assert.equal(fresh.triangles,settled.triangles);
  assert((await readFile(join(captures,'before-interaction.png'))).equals(await readFile(join(captures,'after-interaction.png'))));
  for(const scale of [.67,.5]) {
    comparisons.push(await capture(reference,{view:'close',material:'weathered',testFrames:16,resolution:scale},
      'reference-close-weathered-'+scale+'.png'));
  }
  await reference.close();
  for(const row of results) {
    const control=results.find(x=>x.shader==='reference'&&x.view===row.view&&x.material===row.material);
    assert.equal(row.triangles,control.triangles);
    assert.equal(row.calls,control.calls);
    assert.deepEqual(row.bounds,control.bounds);
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(out,'sandstone-browser.json'),JSON.stringify({sourceHash,viewport,browser:browser.version(),
    results,adaptive,comparisons,settled_image_identical:true},null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
