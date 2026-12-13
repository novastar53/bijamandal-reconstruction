// Build an experimental far-distance derivative from the frozen H3 web asset.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, prune, reorder, simplify, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';

const [input, directory] = process.argv.slice(2);
assert(input && directory, 'Usage: node scripts/study-h3-geometry-lod.mjs APPROVED_H3 OUTPUT_DIRECTORY');
await mkdir(directory, { recursive: true });
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);

const sourceBytes = await readFile(input);
const approved = JSON.parse(await readFile(new URL('../geometry/verification/v10.8d/export-web-h3.json', import.meta.url)));
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
assert.equal(sha256(sourceBytes), approved.sha256);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.readBinary(sourceBytes);

function submitted(mesh) {
  return mesh.listPrimitives().reduce((sum, p) => sum + (p.getIndices()?.getCount() ?? p.getAttribute('POSITION').getCount()) / 3, 0);
}

function extents(mesh) {
  const bounds = [[Infinity, Infinity, Infinity], [-Infinity, -Infinity, -Infinity]];
  for (const part of mesh.listPrimitives()) {
    const position = part.getAttribute('POSITION');
    const values = position.getArray();
    for (let i = 0; i < values.length; i++) {
      const axis = i % 3;
      bounds[0][axis] = Math.min(bounds[0][axis], values[i]);
      bounds[1][axis] = Math.max(bounds[1][axis], values[i]);
    }
  }
  return bounds.flat();
}

const nodes = doc.getRoot().listNodes().filter(n => n.getMesh());
const roles = new Map();
for (const node of nodes) {
  const mesh = node.getMesh();
  if (!roles.has(mesh)) roles.set(mesh, []);
  roles.get(mesh).push(node);
}
// Start with repeated miniature shrine and wall ornament. Keep the wall,
// whole cardinal assemblies, roof-to-roof seats and crown as approved.
const eligible = [...roles.entries()].filter(([mesh, placements]) =>
  submitted(mesh) >= 2000 && placements.every(n => /^(?:kutastambha_|jangha_v10_6e_)/.test(n.getName())));
const trial = new Document();
const copies = copyToDocument(trial, doc, eligible.map(([mesh]) => mesh));
await trial.transform(simplify({ simplifier: MeshoptSimplifier, ratio: .48, error: .003, lockBorder: true }));
const selected = [];
const cases = [];
for (const [mesh, placements] of eligible) {
  const candidate = copies.get(mesh);
  const before = extents(mesh);
  const after = extents(candidate);
  const boxDeviation = Math.max(...before.map((value, k) => Math.abs(value - after[k])));
  const kept = boxDeviation <= 1e-5 && submitted(candidate) < submitted(mesh);
  cases.push({ sample: placements[0].getName(), instances: placements.length, sourceTriangles: submitted(mesh),
    proxyTriangles: submitted(candidate), localBoundsDeviationM: boxDeviation, acceptedToTrial: kept });
  if (kept) selected.push({ mesh, candidate, placements });
}
assert(selected.length > 0);
await trial.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
const transfer = copyToDocument(doc, trial, selected.map(({ candidate }) => candidate));
let reduction = 0;
const initial = nodes.reduce((sum, node) => sum + submitted(node.getMesh()), 0);
for (const { mesh, candidate, placements } of selected) {
  const replacement = transfer.get(candidate);
  for (const node of placements) node.setMesh(replacement);
  reduction += (submitted(mesh) - submitted(replacement)) * placements.length;
}
await doc.transform(prune({ keepLeaves: true }), unpartition());
const output = path.join(directory, 'h3-far-proxy.glb');
assert.notEqual(path.resolve(output), path.resolve(input));
const bytes = await io.writeBinary(doc);
await writeFile(output, bytes);
const reloaded = await io.readBinary(bytes);
const roundTrip = reloaded.getRoot().listNodes().filter(n => n.getMesh());
assert.equal(roundTrip.length, nodes.length);
assert.equal(roundTrip.reduce((sum,n)=>sum+submitted(n.getMesh()),0), initial-reduction);
assert.equal(sha256(await readFile(input)), approved.sha256);
const report = { approvedSHA256: approved.sha256, sourceSize: sourceBytes.length, proxySize: bytes.length,
  sourceTriangles: initial, proxyTriangles: initial-reduction, acceptedMeshes: selected.length, perMesh: cases };
await writeFile(path.join(directory, 'geometry.json'), JSON.stringify(report, null, 2) + '\n');
console.log({ sourceMB: sourceBytes.length/1e6, proxyMB: bytes.length/1e6, initial, reduction, acceptedMeshes: selected.length });
