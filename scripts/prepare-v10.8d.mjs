// Integrate the accepted roof and summit studies without modifying retained geometry.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { digest, meshNodes, remove, snapshot } from './glb-integration.mjs';

const [working, baseline, crownDirectory] = process.argv.slice(2);
assert(working && baseline && crownDirectory,
  'Usage: node scripts/prepare-v10.8d.mjs WORKING BASELINE_GENERATED PREPARED_CROWNS');
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const sourceRoofs = await io.read(path.join(working, 'roof-templates.glb'));
const roofNodes = meshNodes(sourceRoofs);
assert.equal(roofNodes.length, 10);

function rotate(matrix, quadrant) {
  const [cos, sin] = [[0, 1], [-1, 0], [0, -1], [1, 0]][quadrant - 1];
  const output = matrix.slice();
  for (let k = 0; k < 16; k += 4) {
    output[k] = cos * matrix[k] + sin * matrix[k + 2];
    output[k + 2] = -sin * matrix[k] + cos * matrix[k + 2];
  }
  return output;
}

for (const hypothesis of ['h1', 'h2', 'h3']) {
  for (const optimized of [false, true]) {
    const sourceCrown = await io.read(path.join(crownDirectory, `prepared-summit-${hypothesis}-stone${optimized ? '-web' : ''}.glb`));
    const crownNodes = meshNodes(sourceCrown).filter(node => node.getName() !== 'retained_vedi');
    assert.equal(crownNodes.length, 8);
    const additions = [
      ...roofNodes.flatMap(node => node.getName() === 'cornice' ?
        [{ name: 'cornice', node, matrix: node.getWorldMatrix() }] :
        [1, 2, 3, 4].map(quadrant => ({
          name: node.getName().replace('4-', `${quadrant}-`),
          node, matrix: rotate(node.getWorldMatrix(), quadrant),
        }))),
      ...crownNodes.map(node => ({ name: `crown_${node.getName()}`, node, matrix: node.getWorldMatrix() })),
    ];
    const stale = new Set(additions.map(({ name }) => name));
    assert.equal(stale.size, 45);

    const baseFile = path.join(baseline, optimized ? `v10.6e-${hypothesis}.glb`
      : `v10.6e-study/full-v10.6e-${hypothesis}.glb`);
    const baseBytes = await readFile(baseFile);
    const doc = await io.readBinary(baseBytes);
    const oldState = snapshot(doc, stale);
    const scene = doc.getRoot().getDefaultScene() ?? doc.getRoot().listScenes()[0];
    remove(doc, stale);
    const roofCopy = copyToDocument(doc, sourceRoofs, roofNodes.map(node => node.getMesh()));
    const crownCopy = copyToDocument(doc, sourceCrown, crownNodes.map(node => node.getMesh()));
    const expectedMeshes = new Map();
    for (const { name, node, matrix } of additions) {
      const mesh = node.getMesh();
      scene.addChild(doc.createNode(name).setMesh(roofCopy.get(mesh) ?? crownCopy.get(mesh)).setMatrix(matrix));
      if (!expectedMeshes.has(mesh)) expectedMeshes.set(mesh, digest(mesh));
    }
    await doc.transform(unpartition());
    if (optimized) doc.createExtension(EXTMeshoptCompression).setRequired(true);

    const bytes = await io.writeBinary(doc);
    const decoded = await io.readBinary(bytes);
    const kept = snapshot(decoded, stale);
    const newState = snapshot(decoded, new Set(oldState.keys()));
    assert.equal(kept.size, oldState.size);
    assert.equal(newState.size, additions.length);
    let maxTransformDelta = 0;
    function compare(name, observed, [expectedHash, expectedMatrix]) {
      assert.equal(observed?.[0], expectedHash, `Accessor bytes changed at ${name}`);
      const delta = Math.max(...expectedMatrix.map((value, i) => Math.abs(value - observed[1][i])));
      assert(delta < 1e-7, `Unexpected transform at ${name}: ${delta}`);
      maxTransformDelta = Math.max(maxTransformDelta, delta);
    }
    for (const [name, state] of oldState) compare(name, kept.get(name), state);
    for (const { name, node, matrix } of additions) {
      compare(name, newState.get(name), [expectedMeshes.get(node.getMesh()), matrix]);
    }
    const exportFile = optimized ? `v10.8d-${hypothesis}.glb` : `full-v10.8d-${hypothesis}.glb`;
    await writeFile(path.join(working, exportFile), bytes);
    if (optimized) {
      decoded.getRoot().listExtensionsUsed().find(ext => ext.extensionName === 'EXT_meshopt_compression').dispose();
      await io.write(path.join(working, `decoded-v10.8d-${hypothesis}.glb`), decoded);
    }
    const report = {
      file: exportFile, bytes: bytes.length, sha256: sha256(bytes),
      baseline_sha256: sha256(baseBytes), retained_mesh_nodes: kept.size,
      retained_vertex_bytes_and_oriented_triangles_unchanged: true, replacement_geometry_matches_templates: true,
      transform_max_delta: maxTransformDelta, replacement_nodes: stale.size,
      principal_roofs: 20, nandi_roofs: 16, shared_roof_meshes: roofNodes.length - 1, crown_courses: 8,
    };
    await writeFile(path.join(working, `export-${optimized ? 'web' : 'full'}-${hypothesis}.json`),
      JSON.stringify(report, null, 2) + '\n');
    console.log(hypothesis, report);
  }
}
