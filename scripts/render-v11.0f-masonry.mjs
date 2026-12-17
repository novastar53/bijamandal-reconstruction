/** Compare approved complete-wall files with consolidated masonry and test the study-only LOD catalogue. */
import assert from 'node:assert/strict';
import {createReadStream} from 'node:fs';
import {copyFile,mkdir,mkdtemp,readFile,rm,stat,writeFile} from 'node:fs/promises';
import {basename,join} from 'node:path';
import {chromium} from '@playwright/test';
import {createServer} from 'vite';

const [study,archive]=process.argv.slice(2);
assert(archive,'Usage: node scripts/render-v11.0f-masonry.mjs STUDY APPROVED_COMPLETE_WALL');
const manifest=JSON.parse(await readFile(join(study,'masonry-exports.json')));
const web=manifest.reports.filter(r=>r.format==='web');
const views={};
const files=new Map();
function view(id,h,pose,detail=false) {
  const f=web.find(r=>r.h===h);
  const original=f.approved_wall_source;
  views[id]={pose,detail,files:{retained:original,jointed:f.file}};
  files.set(original,join(archive,original));
  files.set(f.file,join(study,f.file));
  const label='v11.0f-'+h;
  files.set(label+'-source',join(study,f.file));
  for(const ext of ['.json','.glb']) files.set(label+ext,join(study,'candidate-lod',label+ext));
}
const heights={h1:82.49,h2:85.76,h3:96.29};
for (const h of Object.keys(heights)) {
  view(h+'-elevation',h,{eye:[0,46,184],focus:[0,46,0],orthographic:true});
  view(h+'-oblique',h,{eye:[113,75,139],focus:[0,45,0]});
}
view('h1-lower','h1',{eye:[23,32,36],focus:[8.3,28.9,9.6]},true);
view('h1-cardinal','h1',{eye:[7.6,26.,27.3],focus:[3.0,25.8,14.2]},true);
view('h2-middle','h2',{eye:[26,48,35],focus:[6.7,45.,7.4]},true);
view('h3-upper','h3',{eye:[18.3,68.,29.8],focus:[4.9,66.8,6.3]},true);
for(const [h,head] of [['h1','SE-H01-26'],['h2','SE-H05-31'],['h3','SE-H09-31']]) {
  const schedule=JSON.parse(await readFile(join(study,'course-schedule-'+h+'.json')));
  const row=schedule.planned_seams.find(entry=>entry.seam.label===head);
  const {u0,u1,z0,z1}=row.seam;
  const [tx,ty]=row.tangent;
  const u=(u0+u1)/2;
  const focus=[row.xy[0]+u*tx,(z0+z1)/2,-row.xy[1]-u*ty];
  const eye=[focus[0]+2.3*ty+.10*tx,focus[1]+.04,focus[2]+2.3*tx-.10*ty];
  view(h+'-joints',h,{eye,focus},'joints');
}
files.set('lod-catalogue',join(study,'candidate-lod','catalogue.json'));
const captures=join(study,'captures');
await mkdir(captures,{recursive:true});
await mkdir('viewer/generated',{recursive:true});
const temp=await mkdtemp('viewer/generated/complete-masonry-review-');
const config=join(temp,'config.json');
await writeFile(config,JSON.stringify({views}));
files.set('config',config);
const port=4304;
const url='http://127.0.0.1:'+port+'/generated/'+basename(temp)+'/';
const html=source=>'<meta charset="UTF-8"><title>Masonry research</title><link rel="icon" href="data:,"><style>body{margin:0;background:#f6f1e7}canvas{width:100vw;height:100vh;display:block}</style><canvas></canvas><script type="module" src="./'+source+'"></script>';
const viewport={width:1280,height:820};
const observations=[],lodTrials=[],errors=[];
let server,browser;
try {
  await writeFile(join(temp,'index.html'),html('review.js'));
  await writeFile(join(temp,'lod.html'),html('lod.js'));
  await copyFile(new URL('./masonry-refinement-render.js',import.meta.url),join(temp,'review.js'));
  await copyFile(new URL('./masonry-candidate-lod.js',import.meta.url),join(temp,'lod.js'));
  server=await createServer({server:{host:'127.0.0.1',port,strictPort:true},plugins:[{
    name:'consolidated-masonry-review',
    configureServer(vite) {
      vite.middlewares.use('/refinement-assets',async(req,res)=>{
        const source=files.get(new URL(req.url,'http://localhost').searchParams.get('name'));
        if(!source){res.statusCode=404;res.end();return;}
        res.setHeader('Content-Type',source.endsWith('.json')?'application/json':'model/gltf-binary');
        res.setHeader('Content-Length',(await stat(source)).size);
        createReadStream(source).pipe(res);
      });
    }
  }]});
  await server.listen();
  browser=await chromium.launch({executablePath:process.env.BIJAMANDAL_CHROMIUM,args:['--enable-gpu']});
  async function pageFor(path,size,globalName) {
    const page=await browser.newPage({viewport:size,deviceScaleFactor:1});
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',entry=>{if(entry.type()==='error') errors.push(entry.text());});
    await page.goto(url+path);
    await page.waitForFunction(key=>Boolean(window[key]),globalName);
    return page;
  }
  const page=await pageFor('?wall',viewport,'captureMasonry');
  for(const [id,meta] of Object.entries(views)) {
    const treatments=meta.detail==='joints'?[['weathered','rake']]
      :meta.detail?[['clay','diffuse'],['weathered','diffuse'],['weathered','rake']]:[['clay','diffuse']];
    for(const [material,lighting] of treatments) for(const variant of ['retained','jointed']) {
      const input={view:id,variant,material,lighting};
      const record=await page.evaluate(x=>window.captureMasonry(x),input);
      assert(record.triangles>0 && record.calls>0);
      const file=[id,material,lighting,variant].join('-')+'.png';
      await page.locator('canvas').screenshot({path:join(captures,file)});
      observations.push({...input,pose:meta.pose,...record,file});
    }
    console.log(id,'captured');
  }
  for(const [h,height] of Object.entries(heights)) {
    const [a,b]=observations.filter(row=>row.view===h+'-elevation');
    assert.deepEqual(a.bounds,b.bounds);
    assert.equal(+(b.bounds[1][1]-b.bounds[0][1]).toFixed(2),height);
  }
  await page.close();

  const experiment=await pageFor('lod.html',{width:980,height:620},'inspectMasonryLOD');
  for(const h of Object.keys(heights)) {
    const id='v11.0f-'+h;
    const step=options=>experiment.evaluate(input=>window.inspectMasonryLOD(input),{id,...options});
    const original=await step({enabled:false});
    const proxy=await step({});
    assert.equal(proxy.mode,'proxy');
    assert(proxy.triangles<original.triangles);
    const section=await step({section:true});
    assert.equal(section.mode,'original');
    assert.equal(section.section,true);
    assert.equal(section.triangles,original.triangles);
    const comparison=await step({comparison:true});
    assert.equal(comparison.mode,'original');
    const resumed=await step({});
    assert.equal(resumed.mode,'proxy');
    assert.equal(resumed.loadCount,1);
    lodTrials.push({original,proxy,section,comparison,resumed});
  }
  assert.deepEqual(errors,[]);
  await writeFile(join(study,'masonry-browser.json'),JSON.stringify({
    browser:browser.version(),viewport,observations,lodTrials,
  },null,2)+'\n');
} finally {
  await browser?.close();
  await server?.close();
  await rm(temp,{recursive:true,force:true});
}
