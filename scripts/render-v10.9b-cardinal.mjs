/** Matched H1 elevations and details using the released viewer’s stone materials. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { readFile, mkdir, stat, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { basename, join, resolve } from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const [approved, insert, directory, feet] = process.argv.slice(2).map(input => resolve(input));
assert(directory, 'Pass the released H1 GLB, study insert and output directory. Pass the accepted feet for the south study.');
const south = Boolean(feet);
const ledger = JSON.parse(await readFile('geometry/verification/v10.8d/export-web-h1.json','utf8'));
const hash = path => new Promise((done, reject) => {
  const digest = createHash('sha256');
  createReadStream(path).on('data', bytes=>digest.update(bytes)).on('end',()=>done(digest.digest('hex'))).on('error', reject);
});
const sha256 = await hash(approved);
assert.equal(sha256,ledger.sha256,'Use the approved optimized v10.8d H1');
const audit = JSON.parse(await readFile(join(insert,'..',south ? 'south-complete-entrance-audit.json' : 'devakostha-audit.json'),'utf8'));
const insertHash = south ? audit.isolated_surround_sha256 : audit.isolated_devakostha_sha256;
assert.equal(await hash(insert),insertHash);
if (south) assert.equal(await hash(feet),audit.approved_jamb_feet_sha256);
const variants = south ? ['approved-feet','complete-surround'] : ['released','continuous-storey'];
const westViews = {
  templeFront:{target:[0,41.245,0],direction:[-1,0,0],height:94},
  templeOblique:{target:[0,41.245,0],direction:[-1,.15,.52],height:94},
  shrineFront:{target:[-18,17.82,0],direction:[-1,0,0],height:4.7},
  shrineOblique:{target:[-18,17.82,0],direction:[-1,.13,.57],height:4.7},
};
const southViews = {
  templeFront:{target:[0,41.245,0],direction:[0,0,1],height:94},
  templeOblique:{target:[0,41.245,0],direction:[.52,.15,1],height:94},
  shrineFront:{target:[0,9.52,18.75],direction:[0,0,1],height:10.7},
  shrineOblique:{target:[0,9.52,18.75],direction:[.50,.065,1],height:10.7},
  headOblique:{target:[0,11.32,19.11],direction:[.33,.045,1],height:6.9},
};
const configuration = {
  variants, views:south ? southViews : westViews,
  commonRetired:south ? audit.superseded_foot_panels_from_v10_9c : [],
  removed:south ? audit.superseded_study_trim : audit.removed_from_west_previews_only,
  hasFeet:south,
};
await mkdir(directory,{recursive:true});
await mkdir('viewer/generated',{recursive:true});
const temp = await mkdtemp('viewer/generated/v10.9b-');
const assets = {approved,insert,feet};
const port = Number(process.env.BIJAMANDAL_CARDINAL_PORT ?? 4217);
const html = '<!doctype html><meta charset="utf-8"><title>H1 cardinal study</title><style>body{margin:0;background:#f4eee3}canvas{display:block;width:100vw;height:100vh}</style><canvas></canvas><script type="module" src="./study.js"></script>';
const study = String.raw`
import { Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage } from '/scene.js';

const { variants, views, commonRetired, removed, hasFeet } = STUDY_CONFIGURATION;
const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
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
  if (!variants.includes(variant) || !views[view]) throw new Error('Unknown view');
  if (active !== variant) {
    const [{scene,parser},accepted,candidate] = await Promise.all([
      gltf.loadAsync('/cardinal-asset?file=approved'),
      hasFeet ? gltf.loadAsync('/cardinal-asset?file=feet') : null,
      variant===variants[1] ? gltf.loadAsync('/cardinal-asset?file=insert') : null,
    ]);
    const retired = [], figurative = [];
    let retained = 0, added = 0, feetCount = 0;
    scene.traverse(mesh=>{
      if (!mesh.isMesh) return;
      const index = parser.associations.get(mesh)?.nodes;
      const name = parser.json.nodes[index]?.name ?? mesh.name;
      if (name.includes('_figures_')) {
        figurative.push(mesh);
      } else if (commonRetired.includes(name) || candidate && removed.includes(name)) {
        retired.push(mesh);
      } else retained++;
    });
    const retiredNames = retired.map(mesh => parser.json.nodes[parser.associations.get(mesh)?.nodes]?.name ?? mesh.name);
    const expected = [...commonRetired,...(candidate ? removed : [])];
    if (retired.length !== expected.length || expected.some(name => !retiredNames.includes(name))) {
      throw new Error('Study replacement differs from its audited node list');
    }
    for (const mesh of [...retired,...figurative]) mesh.removeFromParent();
    if (accepted) {
      accepted.scene.traverse(mesh=>{if(mesh.isMesh) feetCount++;});
      scene.add(accepted.scene);
    }
    if(candidate) {
      candidate.scene.traverse(mesh=>{if(mesh.isMesh) added++;});
      scene.add(candidate.scene);
    }
    const bounds = stage.setModel(scene,true).bounds;
    checks[variant]={added, retained, hiddenInheritedDoorwayFigures:figurative.length,
      retired:retired.length,bounds:[bounds.min.toArray(),bounds.max.toArray()]};
    if (hasFeet) checks[variant].preservedFeet = feetCount;
    stage.setStone(true);
    active = variant;
  }
  await stage.setSurface(material);
  stage.setLighting('oblique',hasFeet ? -35 : -124,37,{shadows:material==='weathered',ambientOcclusion:false});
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
  await writeFile(join(temp,'study.js'),study.replace('STUDY_CONFIGURATION',JSON.stringify(configuration)));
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
  for (const variant of variants) {
    for (const material of ['clay','weathered']) {
      for (const view of Object.keys(configuration.views)) {
        const stats=await page.evaluate(options=>window.captureStudy(options),{variant,material,view});
        assert(stats.calls>0&&stats.triangles>0);
        const file=[variant,material,view].join('-')+'.png';
        await page.locator('canvas').screenshot({path:join(directory,file)});
        captures.push({file,variant,material,view,...stats});
      }
      console.log(variant,material);
    }
  }
  const first=captures.find(row=>row.variant===variants[0]);
  const next=captures.find(row=>row.variant===variants[1]);
  assert.equal(first.retained+first.retired,next.retained+next.retired);
  assert.equal(next.added,south ? Object.keys(audit.parts).length : audit.refinement_nodes_count);
  if (south) for (const capture of captures) {
    assert.equal(capture.preservedFeet,audit.preserved_feet_nodes.length);
  }
  assert.deepEqual(first.bounds,next.bounds);
  assert.equal(first.hiddenInheritedDoorwayFigures,next.hiddenInheritedDoorwayFigures);
  assert.deepEqual(errors,[]);
  const report = {approvedWebH1:sha256,studyInsert:insertHash,captures};
  if (south) report.approvedFeet = await hash(feet);
  await writeFile(join(directory,'capture-checks.json'),JSON.stringify(report,null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
