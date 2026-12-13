/** Render the same lower-moulding view while changing one rendering variable. */
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { copyFile, mkdir, mkdtemp, rm, stat, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { chromium } from '@playwright/test';
import { Matrix4 } from 'three';
import { createServer } from 'vite';

const [directory,approved,quadrant] = process.argv.slice(2);
assert(directory && approved && quadrant,'Usage: node scripts/render-moulding-diagnosis.mjs OUTPUT APPROVED_WEB_H1 QUADRANT_BASE');
const mapping = {stock:join(directory,'stock.glb'),boundary:join(directory,'boundary.glb'),analytical:join(directory,'analytical-stock.glb'),approved,quadrant};
await mkdir('viewer/generated',{recursive:true});
const temp=await mkdtemp('viewer/generated/moulding-diagnosis-');
const html='<meta charset="UTF-8"><title>Moulding diagnosis</title><link rel="icon" href="data:,"><style>body{margin:0}</style><canvas></canvas><script type="module" src="./lab.js"></script>';
const port=4291;
let browser,server;
try {
  await writeFile(join(temp,'index.html'),html);
  await copyFile(new URL('./moulding-diagnostic-browser.js',import.meta.url),join(temp,'lab.js'));
  server=await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'local-moulding-geometry',
    configureServer(vite) {
      vite.middlewares.use('/moulding-asset',async(req,res)=>{
        const form=new URL(req.url,'http://localhost').searchParams.get('form');
        const file=mapping[form];
        if(!file){res.statusCode=404;res.end();return;}
        res.setHeader('Content-Type','model/gltf-binary');
        res.setHeader('Content-Length',(await stat(file)).size);
        createReadStream(file).pipe(res);
      });
    },
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const address='http://127.0.0.1:'+port+'/generated/'+basename(temp)+'/';
  const rows=[];
  for (const [depth,dpr] of [['log',1],['linear',1],['log',3]]) {
    const page=await browser.newPage({viewport:{width:1070,height:670}});
    const exceptions=[];
    page.on('pageerror',error=>exceptions.push(error.message));
    await page.goto(address+'?depth='+depth+'&dpr='+dpr);
    await page.waitForFunction(()=>Boolean(window.renderMoulding));
    const cases = depth==='linear' ? [
      ['stock','clay','default'],['stock','clay','tight'],['boundary','clay','tight'],
    ] : dpr===3 ? [
      ['stock','clay','default'],['approved','clay','default'],['quadrant','clay','default'],
      ['stock','clay','default',false,.008],
    ] : [
      ['stock','clay','default'],['stock','clay','default',true],
      ['stock','clay','default',false,.008],
      ['boundary','clay','default'],['stock','normals','default'],['boundary','normals','default'],
      ['stock','plain','default'],['boundary','plain','default'],
      ['stock','wires','default'],['boundary','ledges','default'],
      ['approved','clay','default'],['quadrant','clay','default'],['analytical','clay','default'],
    ];
    for (const [form,mode,clip,front=false,shift=0] of cases) {
      const {image,...metrics}=await page.evaluate(args=>window.renderMoulding(args),{form,mode,clip,front,shift});
      const name=[form,mode,depth,dpr,clip,front?'front':'double',shift?'shift':'static'].join('-')+'.png';
      await writeFile(join(directory,name),Buffer.from(image,'base64'));
      rows.push({form,mode,depth,dpr,clip,front,shift,name,...metrics});
    }
    assert.deepEqual(exceptions,[]);
    await page.close();
  }
  let liveComparison;
  if (process.env.BIJAMANDAL_DIAGNOSTIC_LIVE_URL) {
    const page=await browser.newPage({viewport:{width:1420,height:900},deviceScaleFactor:1});
    await page.goto(process.env.BIJAMANDAL_DIAGNOSTIC_LIVE_URL);
    await page.waitForFunction(()=>document.querySelector('#height')?.textContent==='82.49 m' &&
      /draw calls/.test(document.querySelector('#stats').textContent));
    await page.locator('[data-view=entrance]').click();
    await page.evaluate(() => { document.querySelector('#display-panel').open=true; });
    await page.locator('#clay').check();
    const canvas=await page.locator('#canvas').boundingBox();
    const x=canvas.x+canvas.width*.58, y=canvas.y+canvas.height*.62;
    await page.mouse.move(x,y);
    await page.mouse.down({button:'right'});
    await page.mouse.move(x-130,y-177,{steps:5});
    await page.mouse.up({button:'right'});
    await page.mouse.wheel(0,-1200);
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    await page.locator('#surface-material').selectOption('fresh');
    await page.waitForFunction(()=>!document.querySelector('#stone-daylight').hidden);
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    const probe=await page.evaluate(()=>{

      const canvas=document.querySelector('#canvas');
      const gl=canvas.getContext('webgl2');
      const program=gl.getParameter(gl.CURRENT_PROGRAM);
      const model=document.querySelector('#version').value;
      const uniforms=Object.fromEntries(['projectionMatrix','viewMatrix'].map(name=>{
        const location=gl.getUniformLocation(program,name);
        return [name,location && Array.from(gl.getUniform(program,location))];
      }));
      return {...uniforms,width:canvas.clientWidth,height:canvas.clientHeight,model};
    });
    assert(probe.projectionMatrix && probe.viewMatrix,probe);
    await page.locator('#surface-material').selectOption('clay');
    await page.waitForFunction(()=>document.querySelector('#stone-daylight').hidden);
    await page.locator('#canvas').screenshot({path:join(directory,'live-approved.png')});
    await page.close();
    const diagnostic=await browser.newPage({viewport:{width:1420,height:900}});
    await diagnostic.goto(address+'?depth=log&dpr=1');
    await diagnostic.waitForFunction(()=>Boolean(window.renderMoulding));
    const cameraData={width:probe.width,height:probe.height,projection:probe.projectionMatrix,
      world:new Matrix4().fromArray(probe.viewMatrix).invert().toArray()};
    const {image}=await diagnostic.evaluate(cameraData=>window.renderMoulding({
      form:'approved',mode:'clay',clip:'default',cameraData,
    }),cameraData);
    await writeFile(join(directory,'review-at-live-camera.png'),Buffer.from(image,'base64'));
    liveComparison={model:probe.model,...cameraData};
    await diagnostic.close();
  }
  await writeFile(join(directory,'rendered-cases.json'),JSON.stringify({
    browser:browser.version(), camera:[19,3.5,27.2],target:[12.1,2.55,19.6],rows,liveComparison,
  },null,2)+'\n');
  console.log('Rendered '+rows.length+' matched diagnostic views.');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
