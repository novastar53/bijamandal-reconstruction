// Integrate the accepted roof and summit studies without modifying retained geometry.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const [working, baseline, crownDirectory] = process.argv.slice(2);
assert(working && baseline && crownDirectory,
  'Usage: node scripts/prepare-v10.8d.mjs WORKING BASELINE_GENERATED PREPARED_CROWNS');
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const meshNodes = doc => doc.getRoot().listNodes().filter(node => node.getMesh());
const sourceRoofs = await io.read(path.join(working, 'roof-templates.glb'));
const roofNodes = meshNodes(sourceRoofs);
assert.equal(roofNodes.length, 10);

function digest(mesh) {
  const hash = createHash('sha256');
  for (const primitive of mesh.listPrimitives()) {
    const semantics = primitive.listSemantics().sort();
    hash.update(JSON.stringify([primitive.getMode(), ...semantics]));
    for (const accessor of [...semantics.map(s => primitive.getAttribute(s)), primitive.getIndices()]) {
      if (!accessor) continue;
      let data = accessor.getArray();
      if (accessor === primitive.getIndices() && primitive.getMode() === 4) {
        // Meshopt may rotate each triangle's starting index while preserving its winding.
        data = data.slice();
        for (let i = 0; i < data.length; i += 3) {
          const [a, b, c] = [data[i], data[i + 1], data[i + 2]];
          if (b < a && b <= c) [data[i], data[i + 1], data[i + 2]] = [b, c, a];
          if (c < a && c < b) [data[i], data[i + 1], data[i + 2]] = [c, a, b];
        }
      }
      hash.update(JSON.stringify([accessor.getType(), accessor.getComponentType(), accessor.getNormalized(), data.length]));
      hash.update(Buffer.from(data.buffer, data.byteOffset, data.byteLength));
    }
  }
  return hash.digest('hex');
}

function snapshot(doc, exclude) {
  const hashes = new Map();
  const states = new Map();
  for (const node of meshNodes(doc)) {
    if (exclude.has(node.getName())) continue;
    const mesh = node.getMesh();
    if (!hashes.has(mesh)) hashes.set(mesh, digest(mesh));
    assert(!states.has(node.getName()), `Duplicate mesh node ${node.getName()}`);
    states.set(node.getName(), [hashes.get(mesh), node.getWorldMatrix()]);
  }
  return states;
}

function remove(doc, names) {
  const selected = meshNodes(doc).filter(node => names.has(node.getName()));
  assert.equal(selected.length, names.size, 'Unexpected superseded node roster');
  const meshes = new Set(selected.map(node => node.getMesh()));
  for (const node of selected) node.dispose();
  for (const mesh of meshes) {
    if (mesh.listParents().some(parent => parent.propertyType !== 'Root')) continue;
    const accessors = new Set(mesh.listPrimitives().flatMap(part => [part.getIndices(), ...part.listAttributes()]));
    mesh.dispose();
    for (const accessor of accessors) {
      if (accessor?.listParents().every(parent => parent.propertyType === 'Root')) accessor.dispose();
    }
  }
}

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
