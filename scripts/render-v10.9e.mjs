/** Render matched v10.8d and v10.9e views through the reconstruction's Three.js stage. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [oldModels, candidates, output] = process.argv.slice(2);
assert(output,'Usage: node scripts/render-v10.9e.mjs V108D_EXPORTS V109E_EXPORTS OUTPUT');
const axes = [[0,1],[1,0],[0,-1],[-1,0]];
const facades = ['south','east','north','west'];
const views = {
  temple:{target:[0,46.9,0], direction:[0,0,1], height:109, bearing:-30},
  oblique:{target:[0,46.9,0], direction:[.60,.12,1], height:109, bearing:-25},
};
for (const [q,face] of facades.entries()) {
  const [x,z] = axes[q];
  views[face] = {target:[x*18.75,12.1,z*18.75],direction:[x,0,z],height:17.0,bearing:90*q-32};
  views[face+'-oblique'] = {target:[x*18.75,12.1,z*18.75],
    direction:[x+.47*z,.115,z-.47*x],height:17.0,bearing:90*q-30};
}
const jobs = [];
const files = new Map();
for (const hypothesis of ['h1','h2','h3']) {
  for (const version of ['v10.8d','v10.9e']) {
    const model = version+'-'+hypothesis;
    const format = 'export-web-'+hypothesis+'.json';
    const audit = JSON.parse(await readFile(version==='v10.8d'
      ? new URL('../geometry/verification/v10.8d/'+format, import.meta.url) : join(candidates,format),'utf8'));
    const path = join(version==='v10.8d' ? oldModels : candidates,audit.file);
    const hash = createHash('sha256');
    for await (const chunk of createReadStream(path)) hash.update(chunk);
    assert.equal(hash.digest('hex'),audit.sha256);
    files.set(model,path);
    for (const view of ['temple','oblique']) jobs.push({model,view,material:'clay'});
    if (hypothesis==='h1') {
      for (const face of facades) jobs.push({model,view:face,material:'weathered'});
      for (const face of ['south','west']) jobs.push({model,view:face+'-oblique',material:'weathered'});
    }
  }
}

const study = "<!doctype html><meta charset=\"utf-8\"><title>v10.9e cardinal integration</title><style>body{margin:0;background:#f4eee3}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas><script type=\"module\" src=\"./study.js\"></script>";
const client = String.raw`
import { Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage } from '/scene.js';

const views = REVIEW_VIEWS;
const canvas = document.querySelector('canvas');
let onFrame;
const stage = createStage(canvas,(_camera,{calls,triangles}) => {
  onFrame?.({calls,triangles});
  onFrame = null;
});
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
let active, loaded;
window.review = async ({model, view, material}) => {
  if (active!==model) {
    const {scene,parser} = await loader.loadAsync('/cardinal-review-asset?model='+model);
    const figures=[];
    const portals=[0,0,0,0], niches=[0,0,0,0];
    scene.traverse(node => {
      if (!node.isMesh) return;
      const name = parser.json.nodes[parser.associations.get(node)?.nodes]?.name ?? node.name;
      if (name.includes('_figures_')) figures.push(node);
      const portal = name.match(/^portal_([0-3])_v10_9e_/);
      if (portal) portals[Number(portal[1])]++;
      const niche = name.match(/^bhadra_devakostha_(south|east|north|west)_/);
      if (niche) niches[['south','east','north','west'].indexOf(niche[1])]++;
    });
    for (const figure of figures) figure.removeFromParent();
    const state=stage.setModel(scene,true);
    loaded={bounds:[state.bounds.min.toArray(),state.bounds.max.toArray()],hiddenFigures:figures.length,portals,niches};
    active=model;
  }
  const {target,direction,height,bearing} = views[view];
  stage.setStone(true);
  await stage.setSurface(material);
  stage.setLighting('oblique',bearing,38,{shadows:material==='weathered',ambientOcclusion:false});
  stage.setOrthographic(true);
  const camera=stage.controls.object;
  stage.controls.target.set(...target);
  camera.position.copy(stage.controls.target).addScaledVector(new Vector3(...direction).normalize(),230);
  camera.zoom=(camera.top-camera.bottom)/height;
  camera.updateProjectionMatrix();
  stage.controls.update();
  const drawn=new Promise(resolve => {onFrame=resolve;});
  stage.invalidate();
  return {...await drawn,...loaded};
};
`;
await mkdir(output,{recursive:true});
await mkdir('viewer/generated',{recursive:true});
const temporary = await mkdtemp('viewer/generated/v10.9e-review-');
const port = Number(process.env.BIJAMANDAL_CARDINAL_PORT ?? 4252);
let server,browser;
try {
  await writeFile(join(temporary,'index.html'),study);
  await writeFile(join(temporary,'study.js'),client.replace('REVIEW_VIEWS',JSON.stringify(views)));
  server = await createServer({
    server:{host:'127.0.0.1',port,strictPort:true},
    plugins:[{
      name:'cardinal-review-assets',
      configureServer(vite) {
        vite.middlewares.use('/cardinal-review-asset',async(req,res) => {
          const path = files.get(new URL(req.url,'http://localhost').searchParams.get('model'));
          if (!path) { res.writeHead(404).end(); return; }
          res.setHeader('Content-Type','model/gltf-binary');
          res.setHeader('Content-Length',(await stat(path)).size);
          createReadStream(path).pipe(res);
        });
      },
    }],
  });
  await server.listen();
  browser = await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const page = await browser.newPage({viewport:{width:860,height:820},deviceScaleFactor:1});
  const errors = [];
  page.on('pageerror',error => errors.push(error.message));
  await page.goto('http://127.0.0.1:'+port+'/generated/'+basename(temporary)+'/');
  await page.waitForFunction(() => Boolean(window.review));
  const captures=[];
  for (const job of jobs) {
    const facts = await page.evaluate(options => window.review(options),job);
    const file = [job.model,job.material,job.view].join('-')+'.png';
    assert(facts.triangles>0 && facts.calls>0);
    if (job.model.startsWith('v10.9e')) {
      assert.deepEqual(facts.portals,[19,19,19,19]);
      assert.deepEqual(facts.niches,[10,10,10,10]);
      assert.equal(facts.hiddenFigures,0);
    } else {
      assert.equal(facts.hiddenFigures,24);
    }
    await page.locator('canvas').screenshot({path:join(output,file)});
    captures.push({...job,file,...facts});
  }
  for (const hypothesis of ['h1','h2','h3']) {
    const pair = ['v10.8d','v10.9e'].map(version => captures.find(row => row.model===version+'-'+hypothesis));
    assert.deepEqual(pair[0].bounds,pair[1].bounds);
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(output,'capture-checks.json'),JSON.stringify({browser:browser.version(),views,captures},null,2)+'\n');
  console.log(captures.length+' matched architectural captures verified.');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temporary,{recursive:true,force:true});
}
