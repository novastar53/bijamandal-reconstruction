/** Export six review derivatives while proving that remaining primitives and transforms stay exact. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { NodeIO, Document } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, prune, reorder, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { digest, meshNodes, snapshot } from './glb-integration.mjs';

const [source,directory] = process.argv.slice(2);
assert(source && directory,'Usage: node scripts/export-v11.0c-complete-base.mjs SOURCE_DIRECTORY STUDY');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const base = await readFile(join(directory,'v11.0c-complete-base.glb'));
const proof = JSON.parse(await readFile(join(directory,'complete-base-geometry.json')));
assert.equal(hash(base),proof.base_sha256);
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
function totals(doc) {
  const nodes = meshNodes(doc);
  const triangleCount = mesh => mesh.listPrimitives().reduce((sum,part)=>sum+
    (part.getIndices()?.getCount() ?? part.getAttribute('POSITION').getCount())/3,0);
  return {placements:nodes.length,triangles:nodes.reduce((sum,node)=>sum+triangleCount(node.getMesh()),0)};
}

const stock = await io.readBinary(base);
const originalTemplates=meshNodes(stock);
assert.equal(originalTemplates.length,9);
const originalNames=new Set(originalTemplates.map(node=>node.getName().replace('masonry_','access_base_')));
const webStock = new Document();
const webScene=webStock.createScene();
const prepared=copyToDocument(webStock,stock,originalTemplates.map(node=>node.getMesh()));
for (const node of originalTemplates) {
  webScene.addChild(webStock.createNode(node.getName()).setMesh(prepared.get(node.getMesh())));
}
await webStock.transform(prune({keepLeaves:true}),reorder({encoder:MeshoptEncoder,target:'size'}),unpartition());

const report=[];
for (const h of ['h1','h2','h3']) for (const format of ['full','web']) {
  const filename=(format==='full'?'full-':'')+'v10.9e-'+h+'.glb';
  const bytes=await readFile(join(source,filename));
  const approval=JSON.parse(await readFile(new URL('../geometry/verification/v10.9e/export-'+format+'-'+h+'.json',import.meta.url)));
  assert.equal(hash(bytes),approval.sha256);
  const doc=await io.readBinary(bytes);
  const preserved=snapshot(doc,originalNames);
  const originalTotals=totals(doc);
  const replace=meshNodes(doc).filter(node=>originalNames.has(node.getName()));
  assert.equal(replace.length,9);
  const add=format==='full'?stock:webStock;
  const byName=new Map(meshNodes(add).map(node=>[node.getName().replace('masonry_','access_base_'),node.getMesh()]));
  const copies=copyToDocument(doc,add,[...byName.values()]);
  const certified=new Map();
  for (const node of replace) {
    const placement=originalTemplates.find(template=>template.getName().replace('masonry_','access_base_')===node.getName());
    assert(node.getWorldMatrix().every((v,i)=>Math.abs(v-placement.getWorldMatrix()[i])<1e-9),node.getName());
    const replacement=copies.get(byName.get(node.getName()));
    certified.set(node.getName(),digest(replacement));
    node.setMesh(replacement);
  }
  await doc.transform(prune({keepLeaves:true}),unpartition());
  const output=await io.writeBinary(doc);
  const decoded=await io.readBinary(output);
  assert.deepEqual(snapshot(decoded,originalNames),preserved,filename);
  for (const node of meshNodes(decoded)) {
    if (certified.has(node.getName())) assert.equal(digest(node.getMesh()),certified.get(node.getName()));
  }
  const target=format+'-v11.0c-'+h+'.glb';
  await writeFile(join(directory,target),output);
  const revisedTotals=totals(decoded);
  assert.equal(revisedTotals.placements,originalTotals.placements);
  report.push({h,format,source:filename,sourceSHA256:approval.sha256,target,
    sha256:hash(output),bytes:output.byteLength,unchangedPlacements:preserved.size,
    replacedBasePlacements:certified.size,originalTotals,revisedTotals});
  console.log(h,format,originalTotals.triangles,'→',revisedTotals.triangles, 'triangles');
}
await writeFile(join(directory,'complete-base-exports.json'),JSON.stringify(report,null,2)+'\n');
