// Compare decoded GLB geometry while retaining the original meshes and materials.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

export const meshNodes = doc => doc.getRoot().listNodes().filter(node => node.getMesh());

export function digest(mesh) {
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

export function snapshot(doc, exclude) {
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

export function remove(doc, names) {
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
