/** Place both full-precision backing tests in the same certified H1 context. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile,writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument,prune,unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder,MeshoptEncoder } from 'meshoptimizer';
import { meshNodes,snapshot,digest } from './glb-integration.mjs';

const [folder,approved,proxyDir]=process.argv.slice(2);
assert(proxyDir,'Usage: node scripts/export-v11.0e-context.mjs STUDY APPROVED_WEB_H1 PROXY_DIRECTORY');
const sha=input=>createHash('sha256').update(input).digest('hex');
const model=await readFile(approved);
const catalogue=JSON.parse(await readFile(new URL('../viewer/adaptive-lod-catalogue.json',import.meta.url)));
const pin=catalogue['v10.9e-h1'];
assert.equal(sha(model),pin.approvedSHA256);
const [mapping,pack]=await Promise.all([
  readFile(join(proxyDir,'v10.9e-h1.json')),readFile(join(proxyDir,'v10.9e-h1.glb')),
]);
assert.equal(sha(mapping),pin.manifestSHA256);
assert.equal(sha(pack),pin.packSHA256);
const association=JSON.parse(mapping);
assert.equal(association.approvedSHA256,pin.approvedSHA256);
const mapped=new Set(association.meshes.flatMap(r=>r.names));
const review=JSON.parse(await readFile(join(folder,'sikhara-study.json')));
await Promise.all([MeshoptDecoder.ready,MeshoptEncoder.ready]);
const io=new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const selected=new Set(['tier_backing','upper_backing']);
for (const name of selected) assert(!mapped.has(name));
const results=[];
for(const kind of ['retained','jointed']) {
  const input=kind+'-sikhara-backing.glb';
  const source=await readFile(join(folder,input));
  assert.equal(sha(source),review.exported_backing[input]);
  const original=await io.readBinary(model);
  const baseline=snapshot(original,selected);
  const donor=await io.readBinary(source);
  const outgoing=meshNodes(original).filter(n=>selected.has(n.getName()));
  const graft=meshNodes(donor);
  assert.equal(graft.length,outgoing.length);
  for(const replacement of graft) {
    const node=outgoing.find(n=>n.getName()===replacement.getName());
    assert(node && node.listChildren().length===0);
    const mesh=copyToDocument(original,donor,[replacement.getMesh()]).get(replacement.getMesh());
    const [scene]=original.getRoot().listScenes();
    scene.addChild(original.createNode(node.getName()).setMatrix(replacement.getWorldMatrix()).setMesh(mesh));
    node.dispose();
  }
  await original.transform(prune({keepLeaves:true}),unpartition());
  const bytes=await io.writeBinary(original);
  const readback=await io.readBinary(bytes);
  const retained=snapshot(readback,selected);
  assert.deepEqual(retained,baseline);
  for(const replacement of graft) {
    const node=meshNodes(readback).find(x=>x.getName()===replacement.getName());
    assert.equal(digest(node.getMesh()),digest(replacement.getMesh()));
    assert(node.getWorldMatrix().every((v,i)=>Math.abs(v-replacement.getWorldMatrix()[i])<1e-12));
  }
  const file='context-'+kind+'.glb';
  await writeFile(join(folder,file),bytes);
  results.push({variant:kind,file,bytes:bytes.length,sha256:sha(bytes),
    retained_placement_count:baseline.size,
    retained_mesh_templates:new Set(meshNodes(readback).filter(n=>!selected.has(n.getName())).map(n=>n.getMesh())).size});
}
await writeFile(join(folder,'sikhara-context-exports.json'),JSON.stringify({
  approved_web_context_sha256:sha(model),contextual_backings:[...selected],results,
  certified_pack_sha256:pin.packSHA256,certified_mapping_sha256:pin.manifestSHA256,
  certified_source_placements_retained:mapped.size,edited_proxy_placements:0,
  approved_pack_gate:'Context files stay outside the approved model and LOD catalogues.',
},null,2)+'\n');
