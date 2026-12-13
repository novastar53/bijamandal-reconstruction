/** Build geometry-only review packs from the checksum-verified v10.9e GLBs. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, prune, reorder, simplify, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';

const [hypothesis, input, output] = process.argv.slice(2);
assert(['h1','h2'].includes(hypothesis) && input && output,
  'Usage: node scripts/prepare-v109e-lod.mjs h1|h2 APPROVED_GLB OUTPUT_DIRECTORY');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const approved = JSON.parse(await readFile(new URL(
  '../geometry/verification/v10.9e/export-web-' + hypothesis + '.json', import.meta.url)));
const raw = await readFile(input);
assert.equal(hash(raw), approved.sha256);
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const original = await io.readBinary(raw);
const roles = new Map();
for (const node of original.getRoot().listNodes()) {
  const mesh = node.getMesh();
  if (!mesh) continue;
  const placements = roles.get(mesh) ?? [];
  placements.push(node);
  roles.set(mesh, placements);
}

const eligible = [...roles].filter(([mesh, placements]) => {
  const [part, second] = mesh.listPrimitives();
  return !second && part.getMode() === 4 && part.getIndices()?.getCount() >= 6000 &&
    placements.every(node => /^(kutastambha_|jangha_v10_6e_)/.test(node.getName()));
});
const simplified = new Document();
const copies = copyToDocument(simplified, original, eligible.map(([mesh]) => mesh));
await simplified.transform(simplify({simplifier: MeshoptSimplifier, ratio: .48, error: .003, lockBorder: true}));
await simplified.transform(reorder({encoder: MeshoptEncoder, target: 'size'}));

function sameBounds(a, b) {
  const attr = part => part.getAttribute('POSITION');
  return ['getMin', 'getMax'].every(method =>
    attr(a)[method]([]).every((value, axis) => Math.abs(value - attr(b)[method]([])[axis]) <= 1e-5));
}

function scale(node) {
  const matrix = node.getWorldMatrix();
  const x = matrix.slice(0,3), y = matrix.slice(4,7), z = matrix.slice(8,11);
  const dot = (a,b) => a.reduce((v,c,i) => v+c*b[i], 0);
  assert(Math.abs(dot(x,y)) + Math.abs(dot(y,z)) + Math.abs(dot(x,z)) < 1e-8,
    'The per-placement scale assumes orthogonal transform columns.');
  return Math.max(Math.hypot(...x), Math.hypot(...y), Math.hypot(...z));
}

const cases = [];
for (const [full, nodes] of eligible) {
  const proxy = copies.get(full);
  const [before] = full.listPrimitives();
  const [after] = proxy.listPrimitives();
  const sourceTriangles = before.getIndices().getCount()/3;
  const proxyTriangles = after.getIndices().getCount()/3;
  if (proxyTriangles >= sourceTriangles || !sameBounds(before,after)) continue;
  assert.deepEqual(before.listSemantics().sort(),after.listSemantics().sort());
  const names = nodes.map(node => node.getName());
  cases.push({id:'lod-'+cases.length, full, proxy, names, source:names[0],
    sourceTriangles, proxyTriangles, worldScale:Math.max(...nodes.map(scale))});
}
assert(cases.length > 0);
assert.equal(new Set(cases.flatMap(row => row.names)).size, cases.reduce((sum, row) => sum+row.names.length,0));

async function exportPack(document, type, filename, compress = false) {
  const pack = new Document();
  const scene = pack.createScene('Adaptive LOD templates');
  const transfer = copyToDocument(pack, document, cases.map(row => row[type]));
  for (const row of cases) {
    const mesh = transfer.get(row[type]);
    mesh.listPrimitives()[0].setMaterial(null);
    scene.addChild(pack.createNode(row.id).setMesh(mesh));
  }
  await pack.transform(prune({keepLeaves:true}), unpartition());
  if (compress) pack.createExtension(EXTMeshoptCompression).setRequired(true);
  const bytes = await io.writeBinary(pack);
  const reloaded = await io.readBinary(bytes);
  assert.equal(reloaded.getRoot().listNodes().length,cases.length);
  await writeFile(join(output,filename),bytes);
  return {bytes:bytes.length,sha256:hash(bytes)};
}

await mkdir(output,{recursive:true});
const [fullSamples, proxySamples, pack] = await Promise.all([
  exportPack(original,'full','full-samples.glb'),
  exportPack(simplified,'proxy','proxy-samples.glb'),
  exportPack(simplified,'proxy','proxy-pack.glb',true),
]);
assert.equal(hash(await readFile(input)),approved.sha256);
await writeFile(join(output,'pack.json'),JSON.stringify({
  approvedSHA256:approved.sha256, pack, fullSamples, proxySamples,
  meshes:cases.map(({full,proxy,...row}) => row),
},null,2)+'\n');
console.log(hypothesis, cases.length, 'templates', pack.bytes, 'bytes');
