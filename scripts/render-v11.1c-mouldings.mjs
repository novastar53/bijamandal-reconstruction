/** Compare the unmodified and integrated full-scene web exports with the same camera. */
import assert from 'node:assert/strict';
import {createReadStream} from 'node:fs';
import {mkdir,mkdtemp,readFile,writeFile,rm,stat} from 'node:fs/promises';
import {join,basename} from 'node:path';
import {chromium} from '@playwright/test';
import {createServer} from 'vite';

const [archive,study,h,configFile]=process.argv.slice(2);
assert(['h1','h2','h3'].includes(h));
const custom=configFile ? JSON.parse(await readFile(configFile)) : null;
const views=custom?.views ?? {
  elevation:{eye:[0,46,184],focus:[0,46,0],orthographic:true},
  return:{eye:[16.5,7.8,17.1],focus:[10.6,5.8,11.1]},
  junction:{eye:[10.759,5.471,11.699],focus:[10.75783714,5.4705,11.65],closeUp:true},
};
const files=custom?.files ?? {retained:'web-v11.0f-'+h+'-masonry.glb',jointed:'web-v11.1c-'+h+'.glb'};
const models=new Map([[files.retained,join(archive,files.retained)],[files.jointed,join(study,files.jointed)]]);
const config={views:Object.fromEntries(Object.entries(views).map(([key,pose])=>[key,{pose,files}]))};
await mkdir('viewer/generated',{recursive:true});
const temp=await mkdtemp('viewer/generated/v111c-');
const captures=join(study,'captures');
await mkdir(captures,{recursive:true});
await writeFile(join(temp,'index.html'),'<style>*{margin:0}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas><script type="module" src="./review.js"></script>');
const renderer=await readFile(new URL('./masonry-refinement-render.js',import.meta.url),'utf8');
await writeFile(join(temp,'review.js'),renderer);
let server,browser;
const results=[];
try {
  server=await createServer({server:{host:'127.0.0.1',port:4321,strictPort:true},plugins:[{
    name:'moulding-assets',configureServer(vite){
      vite.middlewares.use('/refinement-assets',async(req,res)=>{
        const key=new URL(req.url,'http://localhost').searchParams.get('name');
        if(key==='config'){res.setHeader('Content-Type','application/json');res.end(JSON.stringify(config));return;}
        const file=models.get(key);
        if(!file){res.statusCode=404;res.end();return;}
        res.setHeader('Content-Type','model/gltf-binary');
        res.setHeader('Content-Length',(await stat(file)).size);
        createReadStream(file).pipe(res);
      });
    }
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  for(const variant of Object.keys(files)){
    const page=await browser.newPage({viewport:{width:1280,height:820},deviceScaleFactor:1});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto('http://127.0.0.1:4321/generated/'+basename(temp)+'/index.html?wall');
    await page.waitForFunction(()=>Boolean(window.captureMasonry));
    for(const [view,lighting] of [['elevation','diffuse'],['return','diffuse'],['return','rake'],['junction','rake']]){
      const input={variant,view,material:view==='elevation'?'clay':'weathered',lighting};
      const record=await page.evaluate(async x=>{
        const start=performance.now();
        const frame=await window.captureMasonry(x);
        const readyMs=performance.now()-start;
        const trial=await window.captureMasonry({...x,testFrames:10});
        return {...frame,readyMs,performance:trial.performance};
      },input);
      const file=[h,variant,view,lighting].join('-')+'.png';
      await page.locator('canvas').screenshot({path:join(captures,file)});
      results.push({...input,file,...record});
    }
    assert.deepEqual(errors,[]);
    await page.close();
  }
  await writeFile(join(study,h+'-browser.json'),JSON.stringify(results,null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
