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

const [source,output,placement="corner",h="h1"]=process.argv.slice(2);
assert(['corner','centred'].includes(placement));
assert(['h1','h2','h3'].includes(h));
assert(h==='h1' || placement==='centred');
const sha=b=>createHash('sha256').update(b).digest('hex');
await Promise.all([MeshoptEncoder.ready,MeshoptDecoder.ready]);
const io=new NodeIO().registerExtensions([EXTMeshoptCompression]).registerDependencies({
  'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const name='access_base_kumbha';
const report=[];
let expected;
for(const format of ['full','web']){
  const fileName=format+'-v11.1c-'+h+'.glb';
  const manifest=new URL('../docs/research/v11.1c/topology-correction/'+fileName+'.json',import.meta.url);
  const {sha256:hash}=JSON.parse(await readFile(manifest));
  const bytes=await readFile(join(source,fileName));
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
  const origin=placement==='corner' ? corners[0] : at(host.find(i=>at(i).distanceTo(corners[0])<1e-7));
  const horizontal=new Vector3(1,0,0), vertical=normal.clone().cross(horizontal);
  const uv=p=>new Vector2(p.x-origin.x,p.clone().sub(origin).dot(vertical));
  const boundary=[...host];
  let height=.17, centreX=10.78;
  if(placement==='centred'){
    // Merge the two coplanar triangles so their diagonal cannot constrain placement.
    const diagonal=[corners[0],corners[2]].map(p=>host.find(i=>at(i).distanceTo(p)<1e-7));
    const neighbours=[];
    for(let i=0;i<indices.length;i+=3){
      if(i!==start && diagonal.every(j=>indices.slice(i,i+3).includes(j))) neighbours.push(i);
    }
    assert.equal(neighbours.length,1);
    const other=indices.slice(neighbours[0],neighbours[0]+3);
    const fourth=other.find(i=>!diagonal.includes(i));
    assert(Math.abs(at(fourth).clone().sub(origin).dot(normal))<1e-6);
    boundary.splice(0,boundary.length,...corners.map(p=>host.find(i=>at(i).distanceTo(p)<1e-7)),fourth);
    height=uv(at(boundary[2])).y/2;
    centreX=boundary.reduce((sum,i)=>sum+at(i).x/4,0);
    matches.push(neighbours[0]);
  }
  const outer=boundary.map(i=>uv(at(i))), rings=[], localIds=[...boundary];
  function add(p){const i=xyz.length/3;xyz.push(...p.toArray());vertices.push(p);return i;}
  for(const x of [centreX-.25,centreX,centreX+.25]){
    const center=origin.clone().addScaledVector(horizontal,x-origin.x).addScaledVector(vertical,height);
    const rim=[[.07,0],[0,.035],[-.07,0],[0,-.035]].map(([u,v])=>center.clone().addScaledVector(horizontal,u).addScaledVector(vertical,v));
    const ids=rim.map(p=>{assert(tri.containsPoint(p) || (placement==="centred" && new Triangle(...[boundary[0],boundary[2],boundary[3]].map(at)).containsPoint(p)));return add(p)});
    localIds.push(...ids);
    rings.push(rim.map(uv));
    const tip=add(center.clone().addScaledVector(normal,-.008));
    for(let j=0;j<4;j++)faces.push([ids[j],ids[(j+1)%4],tip]);
  }
  for(const face of ShapeUtils.triangulateShape(outer,rings))faces.push(face.map(i=>localIds[i]));
  for(const f of faces)assert(new Triangle(...f.map(at)).getNormal(new Vector3()).dot(normal)>0);
  for(const offset of matches.sort((a,b)=>b-a)) indices.splice(offset,3,...(offset===start ? faces.flat() : []));
  pos.setArray(Float32Array.from(xyz));idx.setArray(new (idx.getArray().constructor)(indices));
  const col=colors.getArray(),w=colors.getElementSize();
  assert(col.every((v,i)=>v===col[i%w]));
  const extended=new col.constructor(xyz.length/3*w);extended.set(col);
  for(let i=col.length;i<extended.length;i++)extended[i]=col[i%w];
  colors.setArray(extended);
  const target=digest(mesh);
  if(h!=='h1'){
    const approved=new URL('../docs/research/h1-carving/centred/exports.json',import.meta.url);
    const [reference]=JSON.parse(await readFile(approved));
    assert.equal(target,reference.meshDigest,'Propagated band differs from the accepted H1 mesh');
  }
  expected??=target;assert.equal(target,expected);
  const encoded=await io.writeBinary(doc), decoded=await io.readBinary(encoded);
  const checked=meshNodes(decoded).find(n=>n.getName()===name);
  assert.equal(digest(checked.getMesh()),target);assert.deepEqual(checked.getWorldMatrix(),matrix);
  assert.deepEqual(snapshot(decoded,new Set([name])),unchanged);
  const file=format+'-'+h+'-carving.glb';
  await writeFile(join(output,file),encoded);
  report.push({file,sourceSHA256:hash,sha256:sha(encoded),bytes:encoded.length,unchangedPlacements:unchanged.size,
    removedFaces:matches.length,addedFaces:faces.length,addedVertices:vertices.length,meshDigest:target});
}
await writeFile(join(output,'exports.json'),JSON.stringify(report,null,2)+'\n');
