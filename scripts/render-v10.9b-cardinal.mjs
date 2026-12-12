/** Matched H1 elevations and details using the released viewer’s stone materials. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { readFile, mkdir, stat, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { basename, join, resolve } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [approved, insert, directory] = process.argv.slice(2).map(input => resolve(input));
assert(directory, 'Pass the released H1 GLB, the west study insert and an output directory.');
const ledger = JSON.parse(await readFile('geometry/verification/v10.8d/export-web-h1.json','utf8'));
const hash = path => new Promise((done, reject) => {
  const digest = createHash('sha256');
  createReadStream(path).on('data', bytes=>digest.update(bytes)).on('end',()=>done(digest.digest('hex'))).on('error', reject);
});
const sha256 = await hash(approved);
assert.equal(sha256,ledger.sha256,'Use the approved optimized v10.8d H1');
const audit = JSON.parse(await readFile(join(insert,'..','devakostha-audit.json'),'utf8'));
assert.equal(await hash(insert),audit.isolated_devakostha_sha256);
await mkdir(directory,{recursive:true});
await mkdir('viewer/generated',{recursive:true});
const temp = await mkdtemp('viewer/generated/v10.9b-');
const assets = {approved,insert};
const port = Number(process.env.BIJAMANDAL_CARDINAL_PORT ?? 4217);
const removed = audit.removed_from_west_previews_only;
const html = '<!doctype html><meta charset="utf-8"><title>H1 cardinal study</title><style>body{margin:0;background:#f4eee3}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas><script type="module" src="./study.js"></script>';
const study = String.raw`
import { Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage } from '/scene.js';

const removed = REMOVED_NAMES;
const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const studies = ['released','continuous-storey'];
const views = {
  templeFront:{ target:[0,41.245,0], direction:[-1,0,0], height:94 },
  templeOblique:{ target:[0,41.245,0], direction:[-1,.15,.52], height:94 },
  shrineFront:{ target:[-18,17.82,0], direction:[-1,0,0], height:4.7 },
  shrineOblique:{ target:[-18,17.82,0], direction:[-1,.13,.57], height:4.7 },
};
const stage = createStage(document.querySelector('canvas'), (_camera,drawing) => {
  if (rendered) {
    rendered({ calls:drawing.calls, triangles:drawing.triangles });
    rendered = null;
  }
});
let rendered;
let active;
const checks = {};

window.captureStudy = async ({variant, view, material}) => {
  if (!studies.includes(variant) || !views[view]) throw new Error('Unknown view');
  if (active !== variant) {
    const [{scene,parser},candidate] = await Promise.all([
      gltf.loadAsync('/cardinal-asset?file=approved'),
      variant==='continuous-storey' ? gltf.loadAsync('/cardinal-asset?file=insert') : null,
    ]);
    const retired = [], figurative = [];
    let retained = 0, added = 0;
    scene.traverse(mesh=>{
      if (!mesh.isMesh) return;
      const index = parser.associations.get(mesh)?.nodes;
      const name = parser.json.nodes[index]?.name ?? mesh.name;
      if (name.includes('_figures_')) {
        figurative.push(mesh);
      } else if (candidate && removed.includes(name)) {
        retired.push(mesh);
      } else retained++;
    });
    if (retired.length !== (candidate ? removed.length : 0)) throw new Error('West-only replacement failed');
    for (const mesh of [...retired,...figurative]) mesh.removeFromParent();
    if(candidate) {
      candidate.scene.traverse(mesh=>{if(mesh.isMesh) added++;});
      scene.add(candidate.scene);
    }
    const bounds = stage.setModel(scene,true).bounds;
    checks[variant]={added, retained, hiddenInheritedDoorwayFigures:figurative.length,
      retired:retired.length,bounds:[bounds.min.toArray(),bounds.max.toArray()]};
    stage.setStone(true);
    active = variant;
  }
  await stage.setSurface(material);
  stage.setLighting('oblique',-124,37,{shadows:material==='weathered',ambientOcclusion:false});
  stage.setOrthographic(true);
  const {target,direction,height}=views[view];
  const camera=stage.controls.object;
  stage.controls.target.set(...target);
  camera.position.copy(stage.controls.target).addScaledVector(new Vector3(...direction).normalize(),220);
  camera.zoom=(camera.top-camera.bottom)/height;
  camera.updateProjectionMatrix();
  stage.controls.update();
  const drawn = new Promise(done=>{rendered=done;});
  stage.invalidate();
  const stats = await drawn;
  return {...stats, ...checks[variant]};
};
`;
const url = '/generated/'+basename(temp)+'/study.html';
let server;
let browser;
try {
  await writeFile(join(temp,'study.html'),html);
  await writeFile(join(temp,'study.js'),study.replace('REMOVED_NAMES',JSON.stringify(removed)));
  server = await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'cardinal-study-models',
    configureServer(vite){
      vite.middlewares.use('/cardinal-asset',async(req,res)=>{
        const key=new URL(req.url,'http://localhost').searchParams.get('file');
        const file=Object.hasOwn(assets,key) ? assets[key] : null;
        if(!file) {res.statusCode=404;res.end();return;}
        res.setHeader('Content-Length',(await stat(file)).size);
        res.setHeader('Content-Type','model/gltf-binary');
        createReadStream(file).pipe(res);
      });
    },
  }]});
  await server.listen();
  browser = await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  const page=await browser.newPage({viewport:{width:810,height:785},deviceScaleFactor:1});
  const errors=[];
  page.on('pageerror',event=>errors.push(event.message));
  await page.goto('http://127.0.0.1:'+port+url);
  await page.waitForFunction(()=>Boolean(window.captureStudy));
  const captures=[];
  for (const variant of ['released','continuous-storey']) {
    for (const material of ['clay','weathered']) {
      for (const view of ['templeFront','templeOblique','shrineFront','shrineOblique']) {
        const stats=await page.evaluate(options=>window.captureStudy(options),{variant,material,view});
        assert(stats.calls>0&&stats.triangles>0);
        const file=[variant,material,view].join('-')+'.png';
        await page.locator('canvas').screenshot({path:join(directory,file)});
        captures.push({file,variant,material,view,...stats});
      }
      console.log(variant,material);
    }
  }
  const first=captures.find(row=>row.variant==='released');
  const next=captures.find(row=>row.variant==='continuous-storey');
  assert.equal(first.retained,next.retained+next.retired);
  assert.equal(next.added,audit.refinement_nodes_count);
  assert.deepEqual(first.bounds,next.bounds);
  assert.equal(first.hiddenInheritedDoorwayFigures,next.hiddenInheritedDoorwayFigures);
  assert.deepEqual(errors,[]);
  await writeFile(join(directory,'capture-checks.json'),JSON.stringify({approvedWebH1:sha256,studyInsert:audit.isolated_devakostha_sha256,captures},null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
