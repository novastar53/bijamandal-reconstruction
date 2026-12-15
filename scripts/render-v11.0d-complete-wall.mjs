/** Capture the complete-wall research models with the existing viewer stage. */
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { copyFile, mkdir, mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [output, archive, alternatives] = process.argv.slice(2);
assert(archive,'Usage: node scripts/render-v11.0d-complete-wall.mjs OUTPUT V11.0C_MODELS [--skip-perf]');
const exports=JSON.parse(await readFile(join(output,'complete-wall-exports.json')));
const views={}, files=new Map();
function view(id,h,pose) {
  const row=exports.reports.find(r=>r.h===h && r.format==='web');
  const sources={retained:row.source,jointed:row.file};
  files.set(row.source,join(archive,row.source));
  files.set(row.file,join(output,row.file));
  views[id]={pose,files:sources};
}
const front={eye:[0,45,198],focus:[0,45,0],orthographic:true};
const oblique={eye:[125,76,148],focus:[0,44,0]};
const detail={eye:[34,17,37],focus:[8.9,13.8,9.2]};
for (const h of ['h1','h2','h3']) {
  view(h+'-front',h,front);
  view(h+'-oblique',h,oblique);
}
for (const [id,q] of Object.entries({se:0,sw:1,nw:2,ne:3})) {
  const t=q*Math.PI/2;
  const turn=([x,y,z])=>[Math.cos(t)*x-Math.sin(t)*z,y,Math.sin(t)*x+Math.cos(t)*z];
  view('h1-wall-'+id,'h1',{eye:turn(detail.eye),focus:turn(detail.focus)});
}
const captures=join(output,'captures');
await mkdir(captures,{recursive:true});
await mkdir('viewer/generated',{recursive:true});
const temp=await mkdtemp('viewer/generated/complete-wall-review-');
const config=join(temp,'config.json');
await writeFile(config,JSON.stringify({views}));
files.set('config',config);
const url='http://127.0.0.1:4299/generated/'+basename(temp)+'/?wall';
let server,browser;
try {
  await writeFile(join(temp,'index.html'),'<meta charset="UTF-8"><title>Complete jaṅghā masonry</title><link rel="icon" href="data:,"><style>body{margin:0;background:#f6f1e7}canvas{width:100vw;height:100vh;display:block}</style><canvas></canvas><script type="module" src="./review.js"></script>');
  await copyFile(new URL('./masonry-refinement-render.js',import.meta.url),join(temp,'review.js'));
  server=await createServer({server:{host:'127.0.0.1',port:4299,strictPort:true},plugins:[{
    name:'verified-complete-wall-review',
    configureServer(vite) {
      vite.middlewares.use('/refinement-assets',async(req,res)=>{
        const path=files.get(new URL(req.url,'http://localhost').searchParams.get('name'));
        if(!path){res.statusCode=404;res.end();return;}
        res.setHeader('Content-Type',path.endsWith('.json')?'application/json':'model/gltf-binary');
        res.setHeader('Content-Length',(await stat(path)).size);
        createReadStream(path).pipe(res);
      });
    },
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const errors=[],capturesReport=[],timing=[];
  async function pageFor(viewport) {
    const page=await browser.newPage({viewport,deviceScaleFactor:1});
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',entry=>{if(entry.type()==='error') errors.push(entry.text());});
    await page.goto(url);
    await page.waitForFunction(()=>Boolean(window.captureMasonry));
    return page;
  }
  const viewport={width:1280,height:820};
  const preview=await pageFor(viewport);
  for (const id of Object.keys(views)) {
    const materials=id.includes('-wall-')?['clay','weathered']:['clay'];
    for (const material of materials) for (const variant of ['retained','jointed']) {
      const input={view:id,variant,material,lighting:'diffuse'};
      const report=await preview.evaluate(x=>window.captureMasonry(x),input);
      const file=id+'-'+material+'-'+variant+'.png';
      await preview.locator('canvas').screenshot({path:join(captures,file)});
      capturesReport.push({...input,...report,file});
    }
  }
  await preview.close();

  if (alternatives!=='--skip-perf') {
    const matrix=[];
    for (const view of ['h1-oblique','h1-wall-se']) {
      for (const material of ['clay','fresh','weathered']) for (const variant of ['retained','jointed']) {
        matrix.push({view,material,variant,lighting:'diffuse',testFrames:18});
      }
    }
    for (const n of [1,.5]) {
      const size=Object.fromEntries(Object.entries(viewport).map(([k,v])=>[k,v*n]));
      const page=await pageFor(size);
      for (let trial=0;trial<2;trial++) {
        // A fixed shuffle lets other researchers replay the trial order.
        let seed=109 + trial*7 + n*40;
        const order=[...matrix];
        for(let i=order.length-1;i>0;i--) {
          seed=(Math.imul(seed,1664525)+1013904223)>>>0;
          const j=seed%(i+1);
          [order[i],order[j]]=[order[j],order[i]];
        }
        for(const input of order) {
          const row=await page.evaluate(x=>window.captureMasonry(x),input);
          assert.equal(row.performance.gpuMs.length,input.testFrames);
          timing.push({...input,...row,viewport:size,trial});
        }
      }
      await page.close();
    }
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(output,'complete-wall-browser.json'),JSON.stringify({
    browser:browser.version(),viewport,captures:capturesReport,direct_GPU_timing:timing,
  },null,2)+'\n');
  console.log(capturesReport.length,'matched captures,',timing.length,'GPU trials');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
