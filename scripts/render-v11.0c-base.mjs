/** Capture the whole-base review on all three checksum-pinned architectures. */
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { copyFile, mkdir, mkdtemp, rm, stat, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [directory, approved] = process.argv.slice(2);
assert(directory && approved,'Usage: node scripts/render-v11.0c-base.mjs STUDY APPROVED_ASSET_DIR');
const files=new Map([['config',join(directory,'complete-base-geometry.json')]]);
for(const h of ['h1','h2','h3']) {
  files.set('v10.9e-'+h+'.glb',join(approved,'v10.9e-'+h+'.glb'));
  files.set('web-v11.0c-'+h+'.glb',join(directory,'web-v11.0c-'+h+'.glb'));
}
for (const correction of ['retained','jointed']) {
  files.set('display-'+correction+'.glb', join(directory,'display-'+correction+'.glb'));
}
await mkdir('viewer/generated',{recursive:true});
const temporary=await mkdtemp('viewer/generated/whole-base-review-');
await mkdir(join(directory,'captures'),{recursive:true});
const viewport={width:1070,height:670};
const html='<meta charset="UTF-8"><title>Complete base study</title><link rel="icon" href="data:,"><style>body{margin:0;background:#f6f1e7}canvas{width:100vw;height:100vh;display:block}</style><canvas></canvas><script type="module" src="./review.js"></script>';
const port=4293;
let browser,server;
try {
  await writeFile(join(temporary,'index.html'),html);
  await copyFile(new URL('./masonry-refinement-render.js',import.meta.url),join(temporary,'review.js'));
  server=await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'local-complete-masonry-review',
    configureServer(vite) {
      vite.middlewares.use('/refinement-assets',async(req,res)=>{
        const file=files.get(new URL(req.url,'http://localhost').searchParams.get('name'));
        if(!file){res.statusCode=404;res.end();return;}
        res.setHeader('Content-Type',file.endsWith('.json')?'application/json':'model/gltf-binary');
        res.setHeader('Content-Length',(await stat(file)).size);
        createReadStream(file).pipe(res);
      });
    },
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const page=await browser.newPage({viewport,deviceScaleFactor:1});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',event=>{if(event.type()==='error') errors.push(event.text());});
  await page.goto('http://127.0.0.1:'+port+'/generated/'+basename(temporary)+'/?complete');
  await page.waitForFunction(()=>Boolean(window.captureMasonry));
  const screenshots=[];
  const bench=[];
  for (const h of ['h1','h2','h3']) {
    for(const view of h==='h1'?['ground','corner','opposite','full']:['full']) {
      for(const material of ['clay','fresh','weathered']) for(const variant of ['retained','jointed']) {
        const input={h,view,material,variant,lighting:view==='corner'?'rake':'diffuse',profileNormals:true};
        const result=await page.evaluate(input=>window.captureMasonry(input),input);
        const file=[h,view,material,variant].join('-')+'.png';
        await page.locator('canvas').screenshot({path:join(directory,'captures',file)});
        screenshots.push({...input,file,...result});
      }
    }
    for(const material of ['clay','weathered']) for(let pair=0;pair<2;pair++) {
      for(const variant of pair?['jointed','retained']:['retained','jointed']) {
        const input={h,view:'full',material,variant,lighting:'diffuse',profileNormals:false,testFrames:24};
        const result=await page.evaluate(input=>window.captureMasonry(input),input);
        assert(result.performance.gpuMs.length===24);
        bench.push({...input,pair,...result});
      }
    }
    console.log(h,'captured and timed');
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(directory,'complete-base-browser.json'),JSON.stringify({
    browser:browser.version(),viewport,screenshots,bench,
  },null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temporary,{recursive:true,force:true});
}
