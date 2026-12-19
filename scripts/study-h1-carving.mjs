// Incise three lozenges inside one plain south-facing kumbha triangle.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {NodeIO} from '@gltf-transform/core';
import {EXTMeshoptCompression} from '@gltf-transform/extensions';
import {MeshoptDecoder,MeshoptEncoder} from 'meshoptimizer';
import {ShapeUtils,Vector2,Vector3,Triangle} from 'three';
import {digest,meshNodes,snapshot} from './glb-integration.mjs';

const [source,output]=process.argv.slice(2);
const hashes={full:'3c6f14d5bfce5a27ea19d4f6efc3f868c360a794bafacaafff904cd8d3889a39',
  web:'07723eeaf0c342c71568a9caecda1f82bdb2a1cbabe754ec1d06a6d1ee532aba'};
const sha=b=>createHash('sha256').update(b).digest('hex');
await Promise.all([MeshoptEncoder.ready,MeshoptDecoder.ready]);
const io=new NodeIO().registerExtensions([EXTMeshoptCompression]).registerDependencies({
  'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const name='access_base_kumbha';
const report=[];
let expected;
for(const [format,hash] of Object.entries(hashes)){
  const bytes=await readFile(join(source,format+'-v11.1c-h1.glb'));
  assert.equal(sha(bytes),hash);
  const doc=await io.readBinary(bytes);
  const unchanged=snapshot(doc,new Set([name]));
  const node=meshNodes(doc).find(n=>n.getName()===name);
  const mesh=node.getMesh(), [part]=mesh.listPrimitives();
  assert.equal(mesh.listPrimitives().length,1);
  const matrix=node.getWorldMatrix();
  const pos=part.getAttribute('POSITION'), colors=part.getAttribute('COLOR_0'), idx=part.getIndices();
  const xyz=Array.from(pos.getArray()), indices=Array.from(idx.getArray());
  const vertices=[],faces=[];
  const at=i=>new Vector3().fromArray(xyz,3*i);
  // A source vertex and the three corners pin the patch independently of index ordering.
  const corners=[[9.86212158,-11.27957249,5.94552422],[11.27957249,-11.27957249,5.94552422],[11.23999977,-11.23999977,6.53846741]].map(p=>new Vector3(...p));
  const matches=[];
  for(let i=0;i<indices.length;i+=3){
    if(corners.every(c=>indices.slice(i,i+3).some(j=>at(j).distanceTo(c)<1e-7))) matches.push(i);
  }
  assert.equal(matches.length,1);
  const start=matches[0], host=indices.slice(start,start+3);
  const tri=new Triangle(...host.map(at)), normal=tri.getNormal(new Vector3());
  const origin=corners[0], horizontal=new Vector3(1,0,0), vertical=normal.clone().cross(horizontal);
  const uv=p=>new Vector2(p.x-origin.x,p.clone().sub(origin).dot(vertical));
  const outer=host.map(i=>uv(at(i))), rings=[], localIds=[...host];
  function add(p){const i=xyz.length/3;xyz.push(...p.toArray());vertices.push(p);return i;}
  for(const x of [10.53,10.78,11.03]){
    const center=origin.clone().addScaledVector(horizontal,x-origin.x).addScaledVector(vertical,.17);
    const rim=[[.07,0],[0,.035],[-.07,0],[0,-.035]].map(([u,v])=>center.clone().addScaledVector(horizontal,u).addScaledVector(vertical,v));
    const ids=rim.map(p=>{assert(tri.containsPoint(p));return add(p)});
    localIds.push(...ids);
    rings.push(rim.map(uv));
    const tip=add(center.clone().addScaledVector(normal,-.008));
    for(let j=0;j<4;j++)faces.push([ids[j],ids[(j+1)%4],tip]);
  }
  for(const face of ShapeUtils.triangulateShape(outer,rings))faces.push(face.map(i=>localIds[i]));
  for(const f of faces)assert(new Triangle(...f.map(at)).getNormal(new Vector3()).dot(normal)>0);
  indices.splice(start,3,...faces.flat());
  pos.setArray(Float32Array.from(xyz));idx.setArray(new (idx.getArray().constructor)(indices));
  const col=colors.getArray(),w=colors.getElementSize();
  assert(col.every((v,i)=>v===col[i%w]));
  const extended=new col.constructor(xyz.length/3*w);extended.set(col);
  for(let i=col.length;i<extended.length;i++)extended[i]=col[i%w];
  colors.setArray(extended);
  const target=digest(mesh);
  expected??=target;assert.equal(target,expected);
  const encoded=await io.writeBinary(doc), decoded=await io.readBinary(encoded);
  const checked=meshNodes(decoded).find(n=>n.getName()===name);
  assert.equal(digest(checked.getMesh()),target);assert.deepEqual(checked.getWorldMatrix(),matrix);
  assert.deepEqual(snapshot(decoded,new Set([name])),unchanged);
  const file=format+'-h1-carving.glb';
  await writeFile(join(output,file),encoded);
  report.push({file,sourceSHA256:hash,sha256:sha(encoded),bytes:encoded.length,unchangedPlacements:unchanged.size,
    removedFaces:1,addedFaces:faces.length,addedVertices:vertices.length,meshDigest:target});
}
await writeFile(join(output,'exports.json'),JSON.stringify(report,null,2)+'\n');
