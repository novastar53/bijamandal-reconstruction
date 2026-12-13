// Paired hardware trials and matched visual checks for the single-scene H3 study.
import assert from 'node:assert/strict';
import { createReadStream } from 'node:fs';
import { mkdir, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [original,legacy,directory] = process.argv.slice(2);
assert(original&&legacy&&directory,'Pass the approved H3 GLB, legacy proxy or - and follow-up output directory.');
const count = Number(process.env.BIJAMANDAL_LOD_PAIRS??10);
const frames = Number(process.env.BIJAMANDAL_LOD_FRAMES??180);
const port = Number(process.env.BIJAMANDAL_LOD_PORT ?? 4199);
const checksOnly = process.env.BIJAMANDAL_LOD_CHECKS_ONLY==='1';
assert(Number.isInteger(count)&&count>0&&Number.isInteger(frames)&&frames>=24);
await mkdir(path.join(directory,'captures'),{recursive:true});
const files=new Map([
  ['original',original],['legacy',legacy],['pack',path.join(directory,'proxy-pack.glb')],
  ['manifest',path.join(directory,'pack.json')],['surface',path.join(directory,'surface-distance.json')],
]);
const server=await createServer({
  server:{host:'127.0.0.1',port,strictPort:true,headers:{
    'Cross-Origin-Opener-Policy':'same-origin','Cross-Origin-Embedder-Policy':'require-corp',
  }},
  plugins:[{name:'study-assets',configureServer(server){
    server.middlewares.use('/h3-study-geometry',async(req,res)=>{
      const name=new URL(req.url,'http://localhost').searchParams.get('variant');
      const file=files.get(name);
      if(!file){res.statusCode=404;res.end();return;}
      res.setHeader('Content-Length',(await stat(file)).size);
      res.setHeader('Content-Type',file.endsWith('.json')?'application/json':'model/gltf-binary');
      res.setHeader('Cache-Control','no-store');
      createReadStream(file).pipe(res);
    });
  }}],
});
await server.listen();

const browser=await chromium.launch({
  executablePath:process.env.BIJAMANDAL_CHROMIUM,
  args:['--enable-gpu'],
});
const viewport={width:1280,height:900};
const cases = {
  far:{span:145,view:'front'}, middle:{span:27,view:'front'},
  near:{span:13,view:'front'}, perspectiveFar:{projection:'perspective',span:190,view:'oblique'},
  perspectiveNear:{projection:'perspective',span:28,view:'oblique'},
};

function key(row) {
  return [row.layer,row.names.join(',')].join(':');
}
function diffCensus(a,b) {
  const original=new Map(a.batches.map(row=>[key(row),row]));
  const derivative=new Map(b.batches.map(row=>[key(row),row]));
  return {
    originalCalls:a.calls, proxyCalls:b.calls, originalBatches:original.size, proxyBatches:derivative.size,
    removed:[...original].filter(([label])=>!derivative.has(label)).map(([,row])=>row),
    added:[...derivative].filter(([label])=>!original.has(label)).map(([,row])=>row),
    changedVisibility:[...original].filter(([label,row])=>derivative.has(label) && derivative.get(label).rendered!==row.rendered)
      .map(([label,row])=>({layer:row.layer,names:row.names,original:row.rendered,proxy:derivative.get(label).rendered})),
  };
}
function randomizer(seed) {
  let x=seed;
  return ()=>{x=(Math.imul(x,1664525)+1013904223)|0;return(x>>>0)/2**32;};
}
const random=randomizer(17939);
const order=Array.from({length:count},(_,i)=>i%2===0?['original','proxy']:['proxy','original']);
for(let i=order.length-1;i>0;i--){
  const j=Math.floor(random()*(i+1));
  [order[i],order[j]]=[order[j],order[i]];
}
const pairs=order.map((modes,index)=>({
  index:index+1,modes,direction:random()>.5?1:-1,startAngle:random()*2*Math.PI,
}));
const url='http://127.0.0.1:'+port+'/studies/h3-lod-followup.html';
const errors=[];
async function pageFor(context) {
  const page=await context.newPage();
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto(url);
  await page.waitForFunction(()=>Boolean(window.LODStudy));
  return page;
}
const call = (page,name,...args) => page.evaluate(([method,parameters])=>window.LODStudy[method](...parameters),[name,args]);
const context=await browser.newContext({viewport,deviceScaleFactor:1});
try {
  const page=await pageFor(context);
  const originalInit=await call(page,'load');
  assert.equal(originalInit.mode,'original');
  const originalCensus=await call(page,'census');
  let legacyInit=null,legacyCensus=null,cause=null;
  if (files.get('legacy')!=='-') {
    const legacyPage=await pageFor(context);
    legacyInit=await call(legacyPage,'load','legacy');
    assert.deepEqual(legacyInit.bounds,originalInit.bounds);
    assert.deepEqual(legacyInit.groups,originalInit.groups);
    legacyCensus=await call(legacyPage,'census');
    await legacyPage.close();
    cause=diffCensus(originalCensus,legacyCensus);
  }

  const assets=await call(page,'addProxy');
  const states={};
  states.referenceFar=await call(page,'capture',cases.far,'original');
  states.far=await call(page,'capture',cases.far);
  assert.equal(states.far.mode,'proxy');
  states.hysteresisApproach=await call(page,'capture',cases.middle);
  assert.equal(states.hysteresisApproach.mode,'proxy');
  states.near=await call(page,'capture',cases.near);
  assert.equal(states.near.mode,'original');
  states.hysteresisRetreat=await call(page,'capture',cases.middle);
  assert.equal(states.hysteresisRetreat.mode,'original');
  states.perspectiveFar=await call(page,'capture',cases.perspectiveFar);
  assert.equal(states.perspectiveFar.mode,'proxy');
  states.perspectiveNear=await call(page,'capture',cases.perspectiveNear);
  assert.equal(states.perspectiveNear.mode,'original');

  await call(page,'capture',cases.far);
  states.section=await call(page,'cut',true);
  assert.equal(states.section.mode,'original');
  assert.equal(states.section.section,true);
  states.afterSection=await call(page,'cut',false);
  assert.equal(states.afterSection.mode,'proxy');
  states.research=await call(page,'research',true);
  assert.equal(states.research.mode,'original');
  assert.equal(states.research.forced,true);
  await call(page,'research',false);

  await call(page,'surface','weathered',true);
  states.shadowReferenceFar=await call(page,'capture',cases.far,'original');
  states.shadow=await call(page,'capture',cases.far);
  assert.equal(states.shadow.mode,'proxy');
  assert.equal(states.shadow.transition.to,'proxy');
  assert(states.shadow.memory.imageBytes>states.far.memory.imageBytes);
  for(const layer of ['jangha','refined']){
    states[layer+'Off']=await call(page,'layer',layer,false);
    states[layer+'On']=await call(page,'layer',layer,true);
    assert(states[layer+'Off'].calls < states[layer+'On'].calls);
    assert(states[layer+'Off'].triangles < states[layer+'On'].triangles);
    assert.equal(states[layer+'Off'].mode,'proxy');
  }
  await call(page,'surface','clay',false);

  await call(page,'capture',cases.far,'proxy');
  const sharedCensus=await call(page,'census');
  const sharedDifference=diffCensus(originalCensus,sharedCensus);
  assert.equal(sharedDifference.originalCalls,sharedDifference.proxyCalls);
  assert.deepEqual([...sharedDifference.removed,...sharedDifference.added,...sharedDifference.changedVisibility],[]);
  assert(states.far.coverage.swappedPlacements>0);
  await writeFile(path.join(directory,'runtime-checks.json'),JSON.stringify({
    viewport,originalInit,legacyInit,assets,states,
    originalCensus,legacyCensus,sharedCensus,
    legacyDrawCallDifference:cause,
    sharedDrawCallDifference:sharedDifference,
  },null,2)+'\n');

  for(const preset of ['clay','weathered','fresh','basalt']){
    await call(page,'surface',preset,false);
    for(const view of ['front','oblique']){
      for(const mode of ['original','proxy']){
        const result=await call(page,'capture',{view,span:145},mode);
        assert.equal(result.mode,mode);
        await page.locator('canvas').screenshot({path:path.join(directory,'captures',`${preset}-${view}-${mode}.png`)});
      }
    }
    console.log('Matched frontal and oblique',preset);
  }
  await call(page,'surface','clay',false);

  const trials=[];
  if (!checksOnly) {
    for(const pair of pairs){
      for(const mode of pair.modes){
        const result=await call(page,'measure',{mode,frames,warm:30,direction:pair.direction,startAngle:pair.startAngle});
        assert.equal(result.frames.length,frames);
        assert(result.frames.every(row=>row.triangles>0&&row.frameMs>0));
        if(originalInit.gpuTimer) assert(result.frames.some(row=>row.gpuMs>0),'Missing direct GPU samples');
        trials.push({pair:pair.index,mode,...result});
        console.log('Hardware trial',pair.index,mode, result.frames.length,
          'GPU samples',result.frames.filter(row=>row.gpuMs>0).length);
      }
    }
    await writeFile(path.join(directory,'timing-trials.json'),JSON.stringify({
      viewport,browser:browser.version(),renderer:originalInit.renderer,seed:17939,pairs,frames, trials,
    },null,2)+'\n');
  }
  assert.deepEqual(errors,[]);
} finally {
  await context.close();
  await browser.close();
  await server.close();
}
