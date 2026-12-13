/** Verify that the experimental H3 pack can use the frozen v10.9e source. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { MeshoptDecoder } from 'meshoptimizer';

const [older, current, study, output] = process.argv.slice(2);
assert(output,'Usage: node scripts/repin-h3-lod-v10.9e.mjs V108D_H3 V109E_H3 ESTABLISHED_STUDY OUTPUT');
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.decoder':MeshoptDecoder });
const sha = data => createHash('sha256').update(data).digest('hex');
const pack = JSON.parse(await readFile(join(study,'pack.json'),'utf8'));
const approved = '82e9f8ff9c607944dba43a725ef4dd210a388f887d3865506995270d5b5f240a';
const [a,b] = await Promise.all([readFile(older),readFile(current)]);
assert.equal(sha(a),pack.approvedSHA256);
assert.equal(sha(b),approved,'Use the exact approved v10.9e H3 web GLB');

const [before,after] = await Promise.all([io.readBinary(a),io.readBinary(b)]);
const nodeMap = doc => new Map(doc.getRoot().listNodes().filter(node=>node.getMesh()).map(node=>[node.getName(),node]));
const oldNodes=nodeMap(before), newNodes=nodeMap(after);
const inventory = (map,mesh) => [...map].filter(([,node])=>node.getMesh()===mesh).map(([key])=>key).sort();

function canonicalIndices(array) {
  const values=array.slice();
  for(let i=0;i<values.length;i+=3) {
    const [a,b,c]=values.subarray(i,i+3);
    if(b<a && b<=c) values.set([b,c,a],i);
    if(c<a && c<b) values.set([c,a,b],i);
  }
  return values;
}

function checkAccessor(before,after,triangleIndices=false) {
  assert.equal(before.getType(),after.getType());
  assert.equal(before.getComponentType(),after.getComponentType());
  assert.equal(before.getNormalized(),after.getNormalized());
  const a=before.getArray();
  const b=after.getArray();
  assert.deepEqual(triangleIndices?canonicalIndices(a):a,triangleIndices?canonicalIndices(b):b);
}

const uniqueNames=new Set();
for(const {names,source,sourceTriangles} of pack.meshes) {
  const from=oldNodes.get(source).getMesh();
  const to=newNodes.get(source).getMesh();
  assert.deepEqual(inventory(oldNodes,from),[...names].sort());
  assert.deepEqual(inventory(newNodes,to),[...names].sort());
  assert.equal(from.listPrimitives().length,1);
  assert.equal(to.listPrimitives().length,1);
  const [left]=from.listPrimitives(), [right]=to.listPrimitives();
  assert.equal(left.getMode(),4);
  assert.equal(right.getMode(),4);
  assert.equal(left.getIndices().getCount()/3,sourceTriangles);
  assert.deepEqual(left.listSemantics().sort(),right.listSemantics().sort());
  for (const semantic of left.listSemantics()) checkAccessor(left.getAttribute(semantic),right.getAttribute(semantic));
  checkAccessor(left.getIndices(),right.getIndices(),true);
  for (const name of names) {
    assert(!uniqueNames.has(name),name);
    uniqueNames.add(name);
    assert.deepEqual(newNodes.get(name).getWorldMatrix(),oldNodes.get(name).getWorldMatrix(),name);
  }
}
const sourceFiles=[
  ['proxy-pack.glb',pack.pack.sha256],
  ['full-samples.glb',pack.fullSamples.sha256],
  ['proxy-samples.glb',pack.proxySamples.sha256],
];
const verified=Object.fromEntries(await Promise.all(sourceFiles.map(async([name,digest])=>{
  const file=join(study,name);
  assert.equal(sha(await readFile(file)),digest,name);
  return [name,digest];
})));
const surface='surface-distance.json';
verified[surface]=sha(await readFile(join(study,surface)));
await mkdir(output,{recursive:true});
for(const name of Object.keys(verified)) await copyFile(join(study,name),join(output,name));
await writeFile(join(output,'pack.json'),JSON.stringify({...pack,approvedSHA256:approved,earlierBaselineSHA256:pack.approvedSHA256},null,2)+'\n');
const result={baseline:'v10.9e-h3',approvedSHA256:approved,previousBaselineSHA256:pack.approvedSHA256,
  retainedTemplates:pack.meshes.length,retainedTemplatePlacements:uniqueNames.size,
  exactAccessorTopologyAndPlacements:true,assetSHA256:verified,experimentalOnly:true};
await writeFile(join(output,'v10.9e-lod-compatibility.json'),JSON.stringify(result,null,2)+'\n');
console.log(result);
