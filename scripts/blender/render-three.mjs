/** Render the full-detail H1 reference through the released Three.js stage. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { basename, join, resolve } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [source, out] = process.argv.slice(2).map(value => resolve(value));
assert(out, 'Pass the approved full-detail H1 GLB and an output directory.');
const here = new URL('./', import.meta.url);
const configuration = JSON.parse(await readFile(new URL('comparison.json', here)));
const approved = JSON.parse(await readFile('geometry/verification/v10.8d/export-full-h1.json'));
const digest = createHash('sha256');
for await (const buffer of createReadStream(source)) digest.update(buffer);
assert.equal(digest.digest('hex'), approved.sha256);
await mkdir(join(out,'three'),{recursive:true});
await mkdir('viewer/generated',{recursive:true});
const scratch = await mkdtemp('viewer/generated/cycles-comparison-');
const html = '<!doctype html><html lang="en"><meta charset="utf-8"><title>H1 matching cameras</title><link rel="icon" href="data:,"><style>body{margin:0}canvas{display:block;width:100vw;height:100vh}</style><canvas aria-label="Full-detail H1 comparison"></canvas><script type="module" src="./study.js"></script>';
const runtime = `
import { Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createStage } from '/scene.js';
import { stonePresets } from '/stone-materials.js';

const settings = CONFIGURATION;
document.body.style.background=settings.frame.background;
const canvas=document.querySelector('canvas');
let pending;
const stage=createStage(canvas, (_camera, stats) => {
  if (pending) {
    pending({draws:stats.calls, triangles:stats.triangles});
    pending=undefined;
  }
}, {preferCompressed:false});
const {scene}=await new GLTFLoader().loadAsync('/cycles-approved-h1.glb');
const model=stage.setModel(scene,true);
const gl=canvas.getContext('webgl2');
window.ready={
  bounds:[model.bounds.min.toArray(),model.bounds.max.toArray()],
  presets:stonePresets,
  renderer:gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER),
};
window.paint=async (viewId, material)=>{
  const shot=settings.cameras.find(shot=>shot.id===viewId);
  const {daylight,frame}=settings;
  if (shot.subject && !scene.getObjectByName(shot.subject)) throw new Error('Missing study landmark '+shot.subject);
  stage.setOrthographic(shot.projection==='orthographic');
  await stage.setSurface(material);
  stage.setLighting(daylight.profile,daylight.azimuth,daylight.elevation,{shadows:material!=='clay',ambientOcclusion:false});
  const camera=stage.controls.object;
  camera.position.set(...shot.position);
  camera.up.set(0,1,0);
  stage.controls.target.set(...shot.target);
  camera.near=frame.near;
  camera.far=frame.far;
  if(camera.isOrthographicCamera)camera.zoom=(camera.top-camera.bottom)/shot.vertical_span_m;
  else {camera.fov=shot.vertical_fov_degrees;camera.aspect=frame.width/frame.height;}
  camera.updateProjectionMatrix();
  stage.controls.update();
  camera.updateMatrixWorld();
  const rendered=new Promise(resolve=>{pending=resolve;});
  stage.invalidate();
  const stats=await rendered;
  gl.finish();
  if(gl.getError()!==gl.NO_ERROR)throw new Error('WebGL comparison draw failed');
  return {
    ...stats,eye:camera.position.toArray(),target:stage.controls.target.toArray(),
    landmarks:settings.landmarks.map(p=>{
      const v=new Vector3(...p).project(camera);
      return [v.x*.5+.5,v.y*.5+.5];
    }),
    maps:stage.getSurfaceInfo().maps,
  };
};
`;
const port=Number(process.env.BIJAMANDAL_CYCLES_PORT??4231);
let server;
let browser;
try {
  await writeFile(join(scratch,'index.html'),html);
  await writeFile(join(scratch,'study.js'),runtime.replace('CONFIGURATION',JSON.stringify(configuration)));
  server=await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'local-approved-h1',
    configureServer(vite){
      vite.middlewares.use('/cycles-approved-h1.glb',async(_req,response)=>{
        response.setHeader('Content-Type','model/gltf-binary');
        response.setHeader('Content-Length',(await stat(source)).size);
        createReadStream(source).pipe(response);
      });
    },
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const {width,height}=configuration.frame;
  const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1});
  const errors=[];
  page.on('pageerror', error=>errors.push(error.message));
  await page.goto('http://127.0.0.1:'+port+'/generated/'+basename(scratch)+'/index.html');
  await page.waitForFunction(()=>Boolean(window.ready),undefined,{timeout:90_000});
  const baseline=await page.evaluate(()=>window.ready);
  for(const [name,preset] of Object.entries(configuration.presets)){
    for(const [key,value] of Object.entries(preset))assert.deepEqual(baseline.presets[name][key],value, name+' '+key);
  }
  assert(Math.abs(baseline.bounds[1][1]-baseline.bounds[0][1]-82.49)<1e-4);
  const records=[];
  for(const material of Object.keys(configuration.presets)){
    for(const shot of configuration.cameras){
      const stats=await page.evaluate(([id,name])=>window.paint(id,name),[shot.id,material]);
      assert(stats.draws>0&&stats.triangles>0);
      assert(stats.eye.every((value,index)=>Math.abs(value-shot.position[index])<1e-9));
      assert(stats.target.every((value,index)=>Math.abs(value-shot.target[index])<1e-9));
      const file=shot.id+'-'+material+'.png';
      await page.locator('canvas').screenshot({path:join(out,'three',file)});
      records.push({shot:shot.id,material,file,...stats});
    }
    console.log('Three.js captured',material);
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(out,'three-render-audit.json'),
    JSON.stringify({sourceSha256:approved.sha256,chrome:browser.version(),...baseline,records},null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(scratch,{recursive:true,force:true});
}
