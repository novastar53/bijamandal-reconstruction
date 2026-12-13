/** Capture the isolated masonry comparison under the existing stone presets. */
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { copyFile, mkdir, mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [directory] = process.argv.slice(2);
assert(directory,'Usage: node scripts/render-v11.0a-masonry.mjs STUDY_OUTPUT');
const recordPath = join(directory,'masonry-geometry-audit.json');
const {panels} = JSON.parse(await readFile(recordPath,'utf8'));
const files = new Map([['masonry-geometry-audit.json',recordPath]]);
for (const panel of Object.values(panels)) {
  for (const {file} of Object.values(panel.derivatives)) files.set(file,join(directory,file));
}
await mkdir('viewer/generated',{recursive:true});
const temporary = await mkdtemp('viewer/generated/masonry-study-');
const captures = join(directory,'captures');
await mkdir(captures,{recursive:true});
const html = '<!doctype html><meta charset="UTF-8"><title>v11.0a masonry study</title><link rel="icon" href="data:,"><style>body{margin:0}canvas{display:block}</style><canvas></canvas><script type="module" src="./masonry.js"></script>';
const port = 4285;
let browser,server;
try {
  await writeFile(join(temporary,'index.html'),html);
  await copyFile(new URL('./v11.0a-masonry-browser.js',import.meta.url),join(temporary,'masonry.js'));
  server = await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'local-masonry-study-assets',
    configureServer(vite) {
      vite.middlewares.use('/masonry-study',async(req,res) => {
        const file = files.get(new URL(req.url,'http://localhost').searchParams.get('file'));
        if (!file) { res.statusCode=404; res.end(); return; }
        res.setHeader('Content-Length',(await stat(file)).size);
        res.setHeader('Content-Type',file.endsWith('.json')?'application/json':'model/gltf-binary');
        createReadStream(file).pipe(res);
      });
    },
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const page=await browser.newPage({viewport:{width:752,height:525},deviceScaleFactor:1});
  const errors=[];
  page.on('pageerror',event=>errors.push(event.message));
  page.on('console',event=>{if(event.type()==='error') errors.push(event.text());});
  await page.goto('http://127.0.0.1:'+port+'/generated/'+basename(temporary)+'/');
  await page.waitForFunction(()=>Boolean(window.runMasonry));
  const rows=[];
  for (const [panel,{derivatives}] of Object.entries(panels)) {
    for (const material of ['clay','fresh','weathered']) {
      for (const mode of ['plain','shader','groove','blocks']) {
        const settings={panel,material,mode};
        const result=await page.evaluate(settings=>window.runMasonry(settings),settings);
        assert.equal(result.triangles,derivatives[mode].triangles);
        assert(result.drawCalls>0 && result.residentBufferBytes>0);
        assert(result.finishMs.length>=16);
        const file=[panel,material,mode].join('-')+'.png';
        await page.locator('canvas').screenshot({path:join(captures,file)});
        rows.push({...settings,file,...result});
      }
    }
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(directory,'masonry-browser-audit.json'),JSON.stringify({browser:browser.version(),rows},null,2)+'\n');
  console.log('Rendered and timed '+rows.length+' matched study views.');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temporary,{recursive:true,force:true});
}
