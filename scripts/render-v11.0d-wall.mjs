/** Matched full-context and isolated jaṅghā views with original viewer materials. */
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { copyFile,mkdir,mkdtemp,readFile,rm,stat,writeFile } from 'node:fs/promises';
import { basename,join } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';
const [out,approved,flag]=process.argv.slice(2);
assert(out&&approved,'Usage: node scripts/render-v11.0d-wall.mjs STUDY APPROVED_V110C_H1_WEB');
const config=join(out,'wall-review-views.json');
const {views}=JSON.parse(await readFile(config));
const files=new Map([['config',config]]);
for(const entry of Object.values(views)) {
  for(const file of Object.values(entry.files)) files.set(file,file==='approved-v11.0c-h1.glb'?approved:join(out,file));
}
await mkdir('viewer/generated',{recursive:true});
const temp=await mkdtemp('viewer/generated/jangha-wall-review-');
const captures=join(out,'captures');
await mkdir(captures,{recursive:true});
const viewport={width:1080,height:700};
const content='<meta charset="UTF-8"><title>H1 southeast masonry</title><link rel="icon" href="data:,"><style>body{margin:0;background:#f6f1e7}canvas{width:100vw;height:100vh;display:block}</style><canvas></canvas><script type="module" src="./review.js"></script>';
const port=4295;
let server,browser;
try {
  await writeFile(join(temp,'index.html'),content);
  await copyFile(new URL('./masonry-refinement-render.js',import.meta.url),join(temp,'review.js'));
  server=await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'approved-jangha-masonry-review',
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
  const page=await browser.newPage({viewport,deviceScaleFactor:1});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',entry=>{if(entry.type()==='error') errors.push(entry.text());});
  await page.goto('http://127.0.0.1:'+port+'/generated/'+basename(temp)+'/?wall');
  await page.waitForFunction(()=>Boolean(window.captureMasonry));
  const rows=[];
  const timings=[];
  for(const view of Object.keys(views)) {
    for(const variant of ['retained','jointed']) for(const material of ['clay','fresh','weathered']) {
      for (const lighting of view==='southeast'||view==='ground'||material==='weathered'?['diffuse','rake']:['diffuse']) {
        const input={view,variant,material,lighting};
        const info=await page.evaluate(input=>window.captureMasonry(input),input);
        const file=[view,material,lighting,variant].join('-')+'.png';
        await page.locator('canvas').screenshot({path:join(captures,file)});
        rows.push({...input,...info,file});
      }
    }
    console.log(view,'captured');
  }
  if (flag!=='--pictures') for (const material of ['clay','weathered']) for(let pair=0;pair<3;pair++) {
    for (const variant of pair%2?['jointed','retained']:['retained','jointed']) {
      const input={view:'southeast',variant,material,lighting:'diffuse',testFrames:24};
      const result=await page.evaluate(input=>window.captureMasonry(input),input);
      assert.equal(result.performance.gpuMs.length,24);
      timings.push({...input,...result,pair});
    }
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(out,'wall-browser.json'),JSON.stringify({
    browser:browser.version(),viewport,rows,timings,
  },null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
