/** Decode and patch the two backing placements in the approved complete-wall GLBs. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {Document,NodeIO} from '@gltf-transform/core';
import {EXTMeshoptCompression} from '@gltf-transform/extensions';
import {copyToDocument,prune,unpartition} from '@gltf-transform/functions';
import {MeshoptDecoder,MeshoptEncoder} from 'meshoptimizer';
import {meshNodes,snapshot,digest} from './glb-integration.mjs';

const [mode,archive,study,certifiedModels,proxies]=process.argv.slice(2);
assert(['prepare','export'].includes(mode)&&proxies,
  'Usage: node scripts/stage-v11.0f-masonry.mjs prepare|export APPROVED_COMPLETE_WALL STUDY V109E_WEB LOD_PACKS');
const sha=data=>createHash('sha256').update(data).digest('hex');
const json=async path=>JSON.parse(await readFile(path));
const backing=['tier_backing','upper_backing'];
const edited=new Set(backing);
const empty=new Set();
const bearing=/^(?:cornice$|crown_vedi|bhadra_transition|kutastambha_b[2-9]_|[SN][1-4]-[1-6]$|lata_|gavaksha_jala_|mahanasi)/;
const work=join(study,'working');
const trialPacks=join(study,'candidate-lod');
await mkdir(work,{recursive:true});
await mkdir(trialPacks,{recursive:true});
const sourceLedger=await json(new URL('../geometry/verification/v11.0d-complete/complete-wall-exports.json',import.meta.url));
const certifiedLOD=await json(new URL('../viewer/adaptive-lod-catalogue.json',import.meta.url));
await Promise.all([MeshoptDecoder.ready,MeshoptEncoder.ready]);
const io=new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const rawIO=new NodeIO();
const buffer=array=>Buffer.from(array.buffer,array.byteOffset,array.byteLength);
async function pinned(path,checksum) {
  const bytes=await readFile(path);
  assert.equal(sha(bytes),checksum,path);
  return bytes;
}
async function typed(path,Type) {
  const data=await readFile(path);
  return new Type(data.buffer.slice(data.byteOffset,data.byteOffset+data.length));
}
function onePrimitive(node) {
  const [primitive]=node.getMesh().listPrimitives();
  assert.equal(node.getMesh().listPrimitives().length,1);
  assert.equal(primitive.getMode(),4);
  assert.deepEqual(primitive.listSemantics().sort(),['COLOR_0','POSITION']);
  return primitive;
}
function nativeTransform(node) {
  const mat=node.getWorldMatrix();
  const expected=[1,0,0,0,0,0,-1,0,0,1,0,0,mat[12],mat[13],mat[14],1];
  assert(mat.every((x,i)=>Math.abs(x-expected[i])<1e-12),node.getName());
  return {translation:[mat[12],-mat[14],mat[13]],matrix:mat};
}
function geometryState(nodes) {
  return nodes.map(node=>[node.getName(),digest(node.getMesh()),node.getWorldMatrix()]);
}

async function prepare(doc,key) {
  const nodes=meshNodes(doc);
  const known=nodes.filter(node=>bearing.test(node.getName()));
  assert(known.length>280);
  const fixture=new Document();
  const scene=fixture.createScene();
  const copied=copyToDocument(fixture,doc,[...new Set(known.map(o=>o.getMesh()))]);
  for(const node of known) {
    scene.addChild(fixture.createNode(node.getName()).setMatrix(node.getWorldMatrix()).setMesh(copied.get(node.getMesh())));
  }
  const stock=await rawIO.writeBinary(fixture);
  const states=geometryState(known);
  const decoded=new Map(geometryState(meshNodes(await rawIO.readBinary(stock))).map(row=>[row[0],row.slice(1)]));
  for(const [name,d,m] of states) {
    const [readDigest,readMatrix]=decoded.get(name);
    assert.equal(d,readDigest);
    assert(m.every((x,i)=>Math.abs(x-readMatrix[i])<1e-10));
  }
  await writeFile(join(work,key+'-guards.glb'),stock);
  const metadata={guardSHA256:sha(stock),meshes:{}};
  for(const name of backing) {
    const node=nodes.find(n=>n.getName()===name);
    const part=onePrimitive(node);
    const pos=part.getAttribute('POSITION').getArray();
    assert(pos instanceof Float32Array);
    const idx=Uint32Array.from(part.getIndices().getArray());
    const t=nativeTransform(node);
    const stem=join(work,key+'-'+name);
    await writeFile(stem+'-original.f32',buffer(pos));
    await writeFile(stem+'-original.u32',buffer(idx));
    metadata.meshes[name]={...t,vertices:pos.length/3,triangles:idx.length/3,
      positionSHA256:sha(buffer(pos)),indexSHA256:sha(buffer(idx))};
  }
  await writeFile(join(work,key+'-input.json'),JSON.stringify(metadata,null,2)+'\n');
}

async function verifiedPack(h,original,final,finalSHA256) {
  const id='v10.9e-'+h;
  const previous=certifiedLOD[id];
  const [mapData,packData,source]=await Promise.all([
    pinned(join(proxies,id+'.json'),previous.manifestSHA256),
    pinned(join(proxies,id+'.glb'),previous.packSHA256),
    pinned(join(certifiedModels,id+'.glb'),previous.approvedSHA256),
  ]);
  const mapping=JSON.parse(mapData);
  assert.equal(mapping.approvedSHA256,previous.approvedSHA256);
  assert.equal(mapping.pack.sha256,previous.packSHA256);
  assert.equal(mapping.pack.bytes,packData.length);
  const names=mapping.meshes.flatMap(row=>row.names);
  assert.equal(names.length,new Set(names).size);
  const pack=await io.readBinary(packData);
  assert.deepEqual(meshNodes(pack).map(n=>n.getName()).sort(),mapping.meshes.map(r=>r.id).sort());
  const certified=snapshot(await io.readBinary(source),empty);
  for (const name of names) {
    assert(!edited.has(name),name);
    assert(original.has(name),name);
    assert.deepEqual(original.get(name),certified.get(name),name);
    assert.deepEqual(final.get(name),certified.get(name),name);
  }
  const candidateMap=Buffer.from(JSON.stringify({...mapping,approvedSHA256:finalSHA256},null,2)+'\n');
  const studyId='v11.0f-'+h;
  await writeFile(join(trialPacks,studyId+'.json'),candidateMap);
  await writeFile(join(trialPacks,studyId+'.glb'),packData);
  return {id:studyId,derivedFrom:id,originalModelSHA256:previous.approvedSHA256,
    approvedSHA256:finalSHA256,manifestSHA256:sha(candidateMap),packSHA256:previous.packSHA256,
    packBytes:packData.length,worldErrorM:previous.worldErrorM,mappedExactPlacements:names.length};
}

const reports=[];
const candidateLOD={};
for(const row of sourceLedger.reports) {
  const {format,h,file,sha256}=row;
  const key=format+'-'+h;
  const doc=await io.readBinary(await pinned(join(archive,file),sha256));
  if(mode==='prepare') {
    await prepare(doc,key);
    console.log(key,'local coordinate and guard inputs extracted');
    continue;
  }
  const audited=await json(join(study,'geometry-'+key+'.json'));
  assert.equal(audited.source_sha256,sha256);
  const previous=snapshot(doc,edited);
  const beforeNodes=meshNodes(doc);
  const changes=[];
  const canonical='full-'+h;
  assert.equal(audited.backing_coordinate_source,canonical);
  const replacement=new Map();
  for(const name of backing) {
    const node=beforeNodes.find(n=>n.getName()===name);
    const part=onePrimitive(node);
    const vertices=await typed(join(work,canonical+'-'+name+'-patched.f32'),Float32Array);
    const indices=await typed(join(work,canonical+'-'+name+'-patched.u32'),Uint32Array);
    const old=part.getAttribute('POSITION').getArray();
    const original=await typed(join(work,canonical+'-'+name+'-original.f32'),Float32Array);
    assert(buffer(vertices.subarray(0,original.length)).equals(buffer(original)));
    if(format==='full') assert(buffer(old).equals(buffer(original)));
    assert.equal(sha(buffer(vertices)),audited.meshes[name].authored_position_sha256);
    assert.equal(sha(buffer(indices)),audited.meshes[name].authored_index_sha256);
    assert(indices.every(i=>i<vertices.length/3));
    const colors=part.getAttribute('COLOR_0');
    const oldColors=colors.getArray();
    const stride=colors.getElementSize();
    assert(oldColors.every((x,i)=>x===oldColors[i%stride]));
    const color=new oldColors.constructor(vertices.length/3*stride);
    for(let i=0;i<color.length;i++) color[i]=oldColors[i%stride];
    const buffers=doc.getRoot().listBuffers();
    const store=buffers[0];
    const indexType=part.getIndices().getArray().constructor;
    const exportIndices=indexType===Uint16Array&&vertices.length/3>65535?indices:indexType.from(indices);
    part.setAttribute('POSITION',doc.createAccessor().setType('VEC3').setArray(vertices).setBuffer(store));
    part.setAttribute('COLOR_0',doc.createAccessor().setType(colors.getType()).setNormalized(colors.getNormalized()).setArray(color).setBuffer(store));
    part.setIndices(doc.createAccessor().setType('SCALAR').setArray(exportIndices).setBuffer(store));
    replacement.set(name,[digest(node.getMesh()),node.getWorldMatrix()]);
    changes.push({name,retained_full_source_local_position_count:original.length/3,triangles:indices.length/3,transform_preserved_exactly:true});
  }
  await doc.transform(prune({keepLeaves:true}),unpartition());
  const output=await io.writeBinary(doc);
  const reopened=await io.readBinary(output);
  const after=snapshot(reopened,edited);
  const complete=snapshot(reopened,empty);
  assert.deepEqual(after,previous);
  for(const [name,state] of replacement) assert.deepEqual(complete.get(name),state,name);
  const exactBase=[...after].filter(([name])=>name.startsWith('access_base_')).length;
  assert.equal(exactBase,9);
  assert(after.has('access_wall_shell_openings'));
  const fullHash=sha(output);
  const filename=format+'-v11.0f-'+h+'-masonry.glb';
  const triangles=meshNodes(reopened).reduce((sum,node)=>sum+node.getMesh().listPrimitives()
    .reduce((n,p)=>n+(p.getIndices()?.getCount()??p.getAttribute('POSITION').getCount())/3,0),0);
  await writeFile(join(study,filename),output);
  const lod=format==='web'?await verifiedPack(h,previous,complete,fullHash):null;
  if(lod) candidateLOD[lod.id]=lod;
  reports.push({h,format,approved_wall_source:file,approved_wall_sha256:sha256,file:filename,sha256:fullHash,
    bytes:output.length,triangles,added_triangles:triangles-row.triangles,changed_backings:changes,
    backing_policy:'Identical, full-precision local backing surface in both formats',
    exact_retained_placements:after.size,exact_base_placements:exactBase,exact_wall:true,study_only_LOD:lod});
  console.log(key,'verified retained placements',after.size,'new total triangles',triangles);
}
if(mode==='export') {
  await writeFile(join(study,'masonry-exports.json'),JSON.stringify({reports},null,2)+'\n');
  await writeFile(join(trialPacks,'catalogue.json'),JSON.stringify(candidateLOD,null,2)+'\n');
}
