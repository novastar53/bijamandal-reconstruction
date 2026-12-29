import {parse,hash,bounds} from './k2-mesh.mjs';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const [root,tmp]=process.argv.slice(2);
const manifest=JSON.parse(fs.readFileSync('docs/revised-k2/manifest.json'));
function sameFaces(a,b,offset=0){
 assert.equal(a.length,b.length);
 for(let j=0;j<a.length;j+=3){
  const i=a[j]+offset===b[j]?0:a[j]+offset===b[j+1]?1:2;
  if(a[j]+offset!==b[j+i]||a[j+1]+offset!==b[j+(i+1)%3]||a[j+2]+offset!==b[j+(i+2)%3])throw Error('Triangle changed at '+j/3);
 }
}
const bytes=a=>Buffer.from(a.buffer,a.byteOffset,a.byteLength);
const report=[];
function verify(entry){
 const h=entry.label.slice(0,2),file='viewer/generated/revised-k2/'+entry.file;
 const arch=parse(root+'/K-Revised-K2/models/Revised-K2-'+h+'.glb',entry.archiveSha256);
 const web=parse(file,entry.sha256);
 const {g}=web,expected=new Map(),surfaces=new Set(),lod=new Set();
 const signature=(j,n)=>j+':'+n.matrix.join(',');
 for(const n of arch.g.nodes.slice(0,4087)){
  const k=signature(n.mesh,n);expected.set(k,(expected.get(k)||0)+1);
 }
 let exact=0,changed=0,upper=0,tc=0,far=0;
 const upperMap=new Map(arch.g.nodes.slice(4087).map(n=>[n.name,n]));
 const done=new Set();
 for(const [i,n] of g.nodes.entries()){
  const q=g.meshes[n.mesh].primitives[0],cnt=g.accessors[q.indices].count/3;
  const proxy=i>=entry.placements;
  if(!proxy)tc+=cnt;
  if(proxy||!n.extras?.relief)far+=cnt;
  if(!n.name.startsWith('access_base_k_')){
   const original=upperMap.get(n.name);
   assert(original);
   assert.deepEqual({...n,mesh:original.mesh},original);
   upperMap.delete(n.name);upper++;
   const p=arch.g.meshes[original.mesh].primitives[0];
   assert.equal(p.material,q.material);
   assert.deepEqual(Object.keys(p.attributes),Object.keys(q.attributes));
   for(const key of Object.keys(p.attributes))assert(bytes(arch.attr(p.attributes[key])).equals(bytes(web.attr(q.attributes[key]))));
   sameFaces(arch.attr(p.indices),web.attr(q.indices));
   continue;
  }
  if(proxy)lod.add(n.extras.sourceNode);else if(n.extras.relief)surfaces.add(n.name);
  const list=g.meshes[n.mesh].extras.parts;
  if(!proxy)for(const [k] of list){
   const id=signature(k,n);assert(expected.get(id)>0);expected.set(id,expected.get(id)-1);
   if(n.extras.relief)changed++;else exact++;
  }
  if(done.has(n.mesh))continue;
  done.add(n.mesh);
  const {v,f}=web.mesh(n.mesh);
  assert(v.every(Number.isFinite));
  for(const [k,vi,vn,fi,fn] of list){
   const old=arch.mesh(k),p=v.subarray(vi*3,(vi+vn)*3),ix=f.subarray(fi*3,(fi+fn)*3);
   assert.deepEqual(bounds(old.v),bounds(p));
   assert(ix.every(x=>x>=vi&&x<vi+vn));
   if(!n.extras.relief){
    assert(bytes(old.v).equals(bytes(p)));sameFaces(old.f,ix,vi);
   }
   const key=(proxy?'far':'near')+k;
   const digest=hash(Buffer.concat([bytes(p),bytes(ix)]));
   if(h==='H1'){
    hashes.set(key,digest);
    if(n.extras.relief){
     const bin=Buffer.from(new Uint32Array([k,proxy?1:0,old.v.length/3,old.f.length/3,vn,fn]).buffer);
     for(const chunk of [bin,bytes(old.v),bytes(old.f),bytes(p),bytes(ix.map(j=>j-vi))])fs.writeFileSync(fd,chunk);
    }
   }else assert.equal(digest,hashes.get(key));
  }
 }
 assert([...expected.values()].every(x=>!x)&&!upperMap.size);
 assert.deepEqual(lod,surfaces);assert.deepEqual(g.materials,arch.g.materials);
 assert.equal(tc,entry.triangles);assert.equal(far,entry.distantTriangles);
 const row={h,upper,exact,changed,tc,far,portalPieces:g.nodes.filter(n=>/^(portal_|bhadra_portal_cap_)/.test(n.name)).length};
 assert.equal(row.portalPieces,108);report.push(row);console.log(row);
 // Decode the actual distributed buffers for independent section cuts and matched renders.
 if(h==='H1'){
  for(const kind of ['near','far']){
   const nodes=g.scenes[0].nodes.map(i=>g.nodes[i]).map(n=>kind==='far'&&n.extras?.relief?g.nodes.find(m=>m.extras?.sourceNode===n.name):n);
   const scene={...g,nodes,scenes:[{nodes:nodes.map((_,i)=>i)}],buffers:[],bufferViews:[]};
   delete scene.extensionsUsed;delete scene.extensionsRequired;
   let off=0;const blobs=[];
   for(const [i,a] of g.accessors.entries()){
    assert.equal(a.bufferView,i);
    const data=bytes(web.attr(i));scene.bufferViews.push({buffer:0,byteOffset:off,byteLength:data.length});blobs.push(data,Buffer.alloc((-data.length)&3));off+=data.length+((-data.length)&3);
   }
   scene.buffers=[{byteLength:off}];
   const j=Buffer.from(JSON.stringify(scene)),l=j.length+((-j.length)&3),head=Buffer.alloc(l+28,32);
   head.write('glTF');head.writeUInt32LE(2,4);head.writeUInt32LE(head.length+off,8);head.writeUInt32LE(l,12);head.write('JSON',16);j.copy(head,20);
   head.writeUInt32LE(off,l+20);head.write('BIN\0',l+24);
   fs.writeFileSync(tmp+'/'+kind+'-decoded.glb',Buffer.concat([head,...blobs]));
  }
 }
}
const hashes=new Map(),fd=fs.openSync(tmp+'/surface.bin','w');
for(const r of manifest.models)verify(r);
fs.closeSync(fd);
fs.writeFileSync(tmp+'/checks.json',JSON.stringify(report,null,2));
