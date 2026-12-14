import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { copyFile,mkdir,mkdtemp,rm,stat,writeFile } from 'node:fs/promises';
import { basename,join } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [out,solid,production,prior,bounded,proxyMap,proxyPack] = process.argv.slice(2);
assert(proxyPack,'Usage: node scripts/review-v11.0d-moulding-normals.mjs OUTPUT V11.0C_WEB V10.9E_WEB PRIOR_DISPLAY BOUNDED_DISPLAY PROXY_MAP PROXY_PACK');
const files = new Map(Object.entries({solid,production,prior,bounded,'proxy-map':proxyMap,'proxy-pack':proxyPack}));
await mkdir('viewer/generated',{recursive:true});
await mkdir(out,{recursive:true});
const temp = await mkdtemp('viewer/generated/normal-review-');
const port = 4296;
const viewport = {width:980,height:620};
const results = [];
let server,browser;
try {
  await writeFile(join(temp,'index.html'),'<meta charset="UTF-8"><title>Moulding normals review</title><link rel="icon" href="data:,"><style>body{margin:0;background:#f6f1e7}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas><script type="module" src="./review.js"></script>');
  await copyFile(new URL('./moulding-normals-review.js',import.meta.url),join(temp,'review.js'));
  server = await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'moulding-normal-review',
    configureServer(vite) {
      vite.middlewares.use('/normal-review-asset',async(req,res) => {
        const path = files.get(new URL(req.url,'http://localhost').searchParams.get('name'));
        if (!path) { res.statusCode=404;res.end();return; }
        res.setHeader('Content-Type',path.endsWith('.json')?'application/json':'model/gltf-binary');
        res.setHeader('Content-Length',(await stat(path)).size);
        createReadStream(path).pipe(res);
      });
    },
  }]});
  await server.listen();
  browser = await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const page = await browser.newPage({viewport,deviceScaleFactor:1});
  await page.goto('http://127.0.0.1:'+port+'/generated/'+basename(temp)+'/');
  await page.waitForFunction(()=>Boolean(window.inspectMouldings));
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',message=>{ if (message.type()==='error') errors.push(message.text()); });
  async function inspect(name,options,{capture=true}={}) {
    const result = await page.evaluate(options=>window.inspectMouldings(options),options);
    assert(result.calls>0 && result.triangles>0,name);
    const image = capture ? name+'.png' : undefined;
    if (image) await page.locator('canvas').screenshot({path:join(out,image)});
    results.push({name,options,image,...result});
    return result;
  }
  for (const display of ['solid','prior','bounded']) {
    for (const view of ['ground','return','soffit','ledge']) {
      const result = await inspect(display+'-'+view,{display,view});
      assert.equal(result.appliedDisplay,display==='solid'?null:display);
    }
  }
  for (const material of ['clay','fresh','basalt']) {
    await inspect('bounded-'+material,{material});
  }
  const visual = await inspect('bounded-perspective-plain',{});
  assert.equal(visual.maps,2);
  const ortho = await inspect('bounded-orthographic-plain',{orthographic:true});
  assert.equal(ortho.orthographic,true);
  assert(ortho.supportsStoneOcclusion,'This review fixture needs floating-point colour targets');
  for (const orthographic of [false,true]) {
    for (const [label,shadows,ambientOcclusion] of [['shadow',true,false],['ao',false,true],['both',true,true]]) {
      const result = await inspect((orthographic?'orthographic-':'perspective-')+label,{
        orthographic,shadows,ambientOcclusion,
      });
      assert.equal(result.orthographic,orthographic);
      assert.equal(result.maps,2);
    }
  }
  const analysis = await inspect('section-closed',{section:true,shadows:true,ambientOcclusion:true});
  assert.equal(analysis.appliedDisplay,null);
  assert.equal(analysis.clipping,true);
  const comparison = await inspect('comparison-closed',{comparison:true,ambientOcclusion:true});
  assert.equal(comparison.appliedDisplay,null);
  assert.equal(comparison.orthographic,true);
  assert.equal(visual.proxyLoads,0);
  const far = await inspect('adaptive-proxy',{adaptive:true,far:true});
  assert.equal(far.sourceName,'production');
  assert.equal(far.appliedDisplay,null);
  assert.equal(far.mode,'proxy');
  for (const field of ['section','comparison']) {
    const saved = await inspect('adaptive-'+field,{adaptive:true,far:true,[field]:true},{capture:false});
    assert.equal(saved.sourceSHA256,far.sourceSHA256);
    assert.equal(saved.mode,'original');
    assert.equal(saved.appliedDisplay,null);
    if (field==='section') assert(saved.triangles>far.triangles,[saved,far].map(v=>v.triangles).join('/'));
  }
  const again = await inspect('adaptive-proxy-return',{adaptive:true,far:true},{capture:false});
  assert.equal(again.mode,'proxy');
  assert.equal(again.proxyLoads,1);
  const closed = await inspect('adaptive-off',{display:'solid'},{capture:false});
  assert.equal(closed.appliedDisplay,null);
  assert.equal(closed.mode,'original');
  assert.deepEqual(errors,[]);
  await writeFile(join(out,'normal-browser.json'),JSON.stringify({browser:browser.version(),viewport,results},null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
