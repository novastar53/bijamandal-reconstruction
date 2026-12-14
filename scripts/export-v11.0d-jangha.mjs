/** One-shell H1 export, with retained-primitive and adaptive pack checks. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { NodeIO, Document } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, prune, reorder, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { digest, meshNodes, snapshot } from './glb-integration.mjs';

const [inputs, output, released, mapFile] = process.argv.slice(2);
assert(inputs && output && released && mapFile,
  'Usage: node scripts/export-v11.0d-jangha.mjs V110C_INPUTS STUDY V109E_WEB_H1 H1_PROXY_MAPPING');
const root = new URL('../geometry/verification/v11.0c/complete-base-exports.json', import.meta.url);
const ledger = JSON.parse(await readFile(root, 'utf8')).filter(row => row.h === 'h1');
const schedule = JSON.parse(await readFile(join(output,'southeast-wall-sections.json'),'utf8'));
const hash = buffer => createHash('sha256').update(buffer).digest('hex');
await Promise.all([MeshoptEncoder.ready,MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({'meshopt.encoder':MeshoptEncoder,'meshopt.decoder':MeshoptDecoder});
const source = await readFile(join(output,'southeast-wall-shell.glb'));
assert.equal(hash(source),schedule.replacement_shell_sha256);
const raw = await io.readBinary(source);
const shell = 'access_wall_shell_openings';
const [newNode] = meshNodes(raw);
assert.equal(meshNodes(raw).length,1);
assert.equal(newNode.getName(),shell);
const web = new Document();
const mesh = copyToDocument(web,raw,[newNode.getMesh()]).get(newNode.getMesh());
web.createScene().addChild(web.createNode(shell).setMesh(mesh));
await web.transform(prune({keepLeaves:true}),reorder({encoder:MeshoptEncoder,target:'size'}),unpartition());
const mapping = JSON.parse(await readFile(mapFile));
const declaration = JSON.parse(await readFile(new URL('../viewer/adaptive-lod-catalogue.json',import.meta.url)));
assert.equal(hash(await readFile(mapFile)),declaration['v10.9e-h1'].manifestSHA256);
const baselineWeb = await readFile(released);
assert.equal(hash(baselineWeb),mapping.approvedSHA256);
const match = new Set(mapping.meshes.flatMap(row=>row.names));
assert.equal(match.size,308);
const originalLOD = snapshot(await io.readBinary(baselineWeb),new Set());
function trianglesByPosition(mesh) {
  const [primitive] = mesh.listPrimitives();
  assert.equal(primitive.getMode(),4);
  const points = primitive.getAttribute('POSITION').getArray();
  const indices = primitive.getIndices().getArray();
  const faces=[];
  for (let i=0;i<indices.length;i+=3) {
    const p=[indices[i],indices[i+1],indices[i+2]].map(j=>String(points.slice(3*j,3*j+3)));
    const first=p.indexOf([...p].sort()[0]);
    faces.push(p.slice(first).concat(p.slice(0,first)).join('/'));
  }
  return faces.sort();
}

const exactSurface = trianglesByPosition(newNode.getMesh());
const reports = [];
for (const {format, target, sha256} of ledger) {
  const pinned = await readFile(join(inputs,target));
  assert.equal(hash(pinned),sha256);
  const doc = await io.readBinary(pinned);
  const retained = snapshot(doc,new Set([shell]));
  const original = meshNodes(doc).find(node => node.getName() === shell);
  assert(original);
  assert(original.getWorldMatrix().every((v,i)=>Math.abs(v-newNode.getWorldMatrix()[i])<1e-9));
  const current = format==='full'?raw:web;
  const mesh = meshNodes(current)[0].getMesh();
  const copied = copyToDocument(doc,current,[mesh]).get(mesh);
  original.setMesh(copied);
  await doc.transform(prune({keepLeaves:true}),unpartition());
  const bytes = await io.writeBinary(doc);
  const restored = await io.readBinary(bytes);
  const after = snapshot(restored,new Set([shell]));
  assert.deepEqual(after,retained);
  const reread=meshNodes(restored).find(node=>node.getName()===shell);
  assert.deepEqual(reread.getWorldMatrix(),original.getWorldMatrix());
  assert.equal(digest(reread.getMesh()),digest(copied));
  assert.deepEqual(trianglesByPosition(reread.getMesh()),exactSurface);
  if (format === 'web') for (const node of match) assert.deepEqual(after.get(node),originalLOD.get(node),node);
  const outputName=format+'-v11.0d-h1-southeast.glb';
  await writeFile(join(output,outputName),bytes);
  const triangles=meshNodes(restored).reduce((sum,node)=>sum+node.getMesh().listPrimitives().reduce((n,primitive)=>
    n+(primitive.getIndices()?.getCount()??primitive.getAttribute('POSITION').getCount())/3,0),0);
  reports.push({format,source:target,approved_source_sha256:sha256,target:outputName,
    sha256:hash(bytes),bytes:bytes.length,retained_node_count:after.size,
    changed_geometry:shell,native_world_transform_verified:true,
    oriented_shell_triangles_match_measured_sections:true,triangles,
    base_nodes_retained:[...after.keys()].filter(name=>name.startsWith('access_base_')).length,
    adaptive_lod_placements_verified:format==='web'?match.size:0,
    production_LOD_enabled:false,
  });
  console.log(format,after.size,'retained mesh placements',triangles,'triangles');
}
await writeFile(join(output,'southeast-wall-exports.json'),JSON.stringify({
  geometry_unchanged_outside_trial_node:true,
  adaptive_lod_catalogue_behavior:'Review assets have different checksums. The certified production registrations stay unchanged.',
  reports,
},null,2)+'\n');
