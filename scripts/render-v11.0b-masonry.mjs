/** Run matched material, daylight and contextual views for the masonry review. */
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { copyFile, mkdir, mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [directory, context, only] = process.argv.slice(2);
assert(directory && context,'Usage: node scripts/render-v11.0b-masonry.mjs STUDY_ROOT APPROVED_H1_WEB [joints|quadrant]');
const config = join(directory,'joints/v-joint-geometry.json');
const {panels} = JSON.parse(await readFile(config,'utf8'));
const files = new Map([['config',config],['context.glb',context]]);
for(const {derivatives} of Object.values(panels)) {
  for(const {file} of Object.values(derivatives)) files.set(file,join(directory,'joints',file));
}
for (const file of ['h1-southeast-base-v6-4.glb','quadrant-only-retained.glb','quadrant-only-jointed.glb']) {
  files.set(file,join(directory,'quadrant',file));
}
await mkdir('viewer/generated',{recursive:true});
const temporary = await mkdtemp('viewer/generated/masonry-refinement-');
const captures = join(directory,'captures');
await mkdir(captures,{recursive:true});
const viewport = {width:1070,height:670};
const html = '<!doctype html><meta charset="UTF-8"><title>Masonry design review</title><link rel="icon" href="data:,"><style>body{margin:0;background:#f6f1e7}canvas{width:100vw;height:100vh;display:block}</style><canvas></canvas><script type="module" src="./review.js"></script>';
let server,browser;
try {
  await writeFile(join(temporary,'index.html'),html);
  await copyFile(new URL('./masonry-refinement-render.js',import.meta.url),join(temporary,'review.js'));
  const port=Number(process.env.BIJAMANDAL_MASONRY_PORT ?? 4286);
  server=await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'local-approved-and-study-geometry',
    configureServer(vite) {
      vite.middlewares.use('/refinement-assets',async(req,res) => {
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
  const address='http://127.0.0.1:'+port+'/generated/'+basename(temporary)+'/';
  for (const study of ['joints','quadrant']) {
    if (only && only!==study && !(only==='mapping' && study==='joints') && !(only==='benchmark' && study==='quadrant')) continue;
    const page=await browser.newPage({viewport,deviceScaleFactor:1});
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',event=>{if(event.type()==='error') errors.push(event.text());});
    await page.goto(address+(study==='joints'?'?joints':''));
    await page.waitForFunction(()=>Boolean(window.captureMasonry));
    const rows=[];
    async function render(settings) {
      const result=await page.evaluate(settings=>window.captureMasonry(settings),settings);
      const label=[settings.panel ?? settings.view, settings.material, settings.lighting,
        settings.variant, settings.diagnostic].filter(Boolean).join('-')+'.png';
      await page.locator('canvas').screenshot({path:join(captures,label)});
      assert(result.calls>0 && result.triangles>0);
      rows.push({...settings,file:label,...result});
    }
    const materials=['clay','fresh','weathered'];
    if (only==='benchmark') {
      for (const material of materials) for (let trial=0;trial<4;trial++) {
        for (const variant of trial%2?['jointed','retained']:['retained','jointed']) {
          const input={view:'quadrant',lighting:'diffuse',material,variant,testFrames:24};
          const result=await page.evaluate(settings=>window.captureMasonry(settings),input);
          rows.push({...input,trial,...result});
        }
      }
    } else if (study==='joints') {
      for (const panel of Object.keys(panels)) {
        if (only!=='mapping') for (const material of materials) for (const lighting of ['diffuse','rake']) {
          for (const variant of ['retained','existing','v3-2','v6-4','v10-6']) await render({panel,material,lighting,variant});
        }
        for (const material of ['fresh','weathered']) {
          for (const diagnostic of only==='mapping'?['fixed-map']:['self-shadow','sky-only','fixed-map']) {
            for (const variant of ['retained','existing','v6-4']) {
              await render({panel,material,lighting:'rake',variant,diagnostic});
            }
          }
        }
      }
    } else {
      for (const view of ['ground','full']) for (const material of materials) {
        for (const lighting of material==='clay'?['diffuse']:['diffuse','rake']) {
          for (const variant of ['retained','jointed']) {
            await render({view,material,lighting,variant,testFrames:lighting==='diffuse'?12:0});
          }
        }
      }
      for (const material of materials) for (const variant of ['retained','jointed']) {
        await render({view:'quadrant',material,lighting:'diffuse',variant,testFrames:20});
      }
      for (const variant of ['retained','jointed']) {
        await render({view:'corner',material:'weathered',lighting:'rake',variant});
      }
    }
    assert.deepEqual(errors,[]);
    const recordFile=join(directory,study,only==='benchmark'?'paired-geometry-benchmark.json':study+'-render-audit.json');
    const previous = only==='mapping' ? JSON.parse(await readFile(recordFile,'utf8')).rows
      .filter(row=>row.diagnostic!=='fixed-map') : [];
    await writeFile(recordFile,JSON.stringify({
      browser:browser.version(),viewport,rows:[...previous,...rows],
    },null,2)+'\n');
    console.log(study,rows.length,only==='benchmark'?'paired trial records':'matched renders');
    await page.close();
  }
} finally {
  await browser?.close();
  await server?.close();
  await rm(temporary,{recursive:true,force:true});
}
