// Refine the three v10.4c web scenes without rewriting their retained accessors.
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, reorder, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const assets = new URL('../viewer/generated/', import.meta.url);
const study = new URL('v10.5d-study/', assets);
const checks = new URL('../geometry/verification/v10.5d-integration/', import.meta.url);
const plan = JSON.parse(await readFile(new URL('integration-plan.json', study), 'utf8'));
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);

function accessorHash(mesh) {
  const hash = createHash('sha256');
  for (const primitive of mesh.listPrimitives()) {
    for (const attribute of primitive.listSemantics().sort()) {
      const array = primitive.getAttribute(attribute).getArray();
      hash.update(attribute).update(Buffer.from(array.buffer, array.byteOffset, array.byteLength));
    }
    const indices = primitive.getIndices()?.getArray();
    if (indices) hash.update(Buffer.from(indices.buffer, indices.byteOffset, indices.byteLength));
  }
  return hash.digest('hex');
}

function fingerprints(root, excluded) {
  const bytes = new Map();
  return Object.fromEntries(root.listNodes().filter((node) => node.getMesh() && !excluded.has(node.getName()))
    .map((node) => {
      const mesh = node.getMesh();
      if (!bytes.has(mesh)) bytes.set(mesh, accessorHash(mesh));
      return [node.getName(), { mesh: bytes.get(mesh), matrix: node.getWorldMatrix() }];
    }).sort(([a], [b]) => a.localeCompare(b)));
}

function triangleHash(mesh) {
  // Treat a cyclic permutation of a triangle as identical while retaining its winding.
  const faces = [];
  for (const primitive of mesh.listPrimitives()) {
    const indices = primitive.getIndices().getArray();
    const attributes = primitive.listSemantics().sort().map((key) => primitive.getAttribute(key));
    const keys = [];
    for (let i = 0; i < attributes[0].getCount(); i++) {
      keys.push(attributes.map((attribute) => attribute.getElement(i, []).join(',')).join('|'));
    }
    for (let i = 0; i < indices.length; i += 3) {
      const [a, b, c] = [keys[indices[i]], keys[indices[i + 1]], keys[indices[i + 2]]];
      faces.push([`${a};${b};${c}`, `${b};${c};${a}`, `${c};${a};${b}`].sort()[0]);
    }
  }
  return createHash('sha256').update(faces.sort().join('\n')).digest('hex');
}

const reference = await io.read(fileURLToPath(new URL('approved-east-carving.glb', study)));
const source = reference.getRoot().listMeshes()[0];
const referenceHash = triangleHash(source);
await reference.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
if (triangleHash(source) !== referenceHash) throw new Error('Vertex reordering changed approved triangles.');

const stale = new Set(plan.replaced_names);
const names = new Set(plan.cardinals.map((cardinal) => `${plan.prototype}_${cardinal}`));
const report = {};
const auditCopy = !process.argv.includes('--no-audit-copy');
const requested = process.argv.slice(2).filter((argument) => argument !== '--no-audit-copy');
const variants = requested.length ? requested : Object.keys(plan.repeats);
for (const id of variants) {
  if (!plan.repeats[id]) throw new Error(`Unknown hypothesis ${id}.`);
  const baseline = await io.read(fileURLToPath(new URL(`v10.4c-${id}.glb`, assets)));
  const root = baseline.getRoot();
  const scene = root.getDefaultScene() ?? root.listScenes()[0];
  const old = root.listNodes().filter((node) => node.getMesh() && node.getName().startsWith('mahanasi_')
    && !node.getName().startsWith('mahanasi_seat_'));
  if (old.length !== stale.size || old.some((node) => !stale.has(node.getName()))) {
    throw new Error(`Wrong superseded carving roster in ${id}.`);
  }
  const expected = fingerprints(root, stale);
  const oldMeshes = new Set(old.map((node) => node.getMesh()));
  for (const node of old) node.dispose();
  for (const mesh of oldMeshes) {
    const accessors = new Set(mesh.listPrimitives().flatMap((primitive) => [primitive.getIndices(), ...primitive.listAttributes()]));
    mesh.dispose();
    for (const accessor of accessors) {
      if (accessor.listParents().every((parent) => parent.propertyType === 'Root')) accessor.dispose();
    }
  }
  const shared = copyToDocument(baseline, reference, [source]).get(source);
  const matrices = new Map();
  for (const cardinal of plan.cardinals) {
    const rail = root.listNodes().find((node) => node.getName() === `gavaksha_jala_${cardinal}`);
    if (!rail) throw new Error(`Missing ${cardinal} jāla in ${id}.`);
    const name = `${plan.prototype}_${cardinal}`;
    const matrix = rail.getWorldMatrix();
    matrices.set(name, matrix);
    scene.addChild(baseline.createNode(name).setMesh(shared).setMatrix(matrix));
  }

  await baseline.transform(unpartition());
  baseline.createExtension(EXTMeshoptCompression).setRequired(true);
  const binary = await io.writeBinary(baseline);
  const decoded = await io.readBinary(binary);
  const roundTrip = decoded.getRoot();
  const instances = roundTrip.listNodes().filter((node) => names.has(node.getName()));
  if (instances.length !== 4 || new Set(instances.map((node) => node.getMesh())).size !== 1
      || roundTrip.listNodes().some((node) => stale.has(node.getName()))) {
    throw new Error(`Incorrect new carving instance roster in ${id}.`);
  }
  for (const node of instances) {
    if (node.getWorldMatrix().some((n, i) => Math.abs(n - matrices.get(node.getName())[i]) > 1e-7)) {
      throw new Error(`Instance moved at ${node.getName()}.`);
    }
  }
  if (triangleHash(instances[0].getMesh()) !== referenceHash
      || JSON.stringify(fingerprints(roundTrip, names)) !== JSON.stringify(expected)) {
    throw new Error(`Decoded triangles, retained assets or transforms changed in ${id}.`);
  }
  await writeFile(new URL(`v10.5d-${id}.glb`, assets), binary);
  // Uncompressed audit copy of this exact decoded web export for the Python sections.
  if (auditCopy) {
    roundTrip.listExtensionsUsed().find((extension) => extension.extensionName === 'EXT_meshopt_compression').dispose();
    await io.write(fileURLToPath(new URL(`decoded-v10.5d-${id}.glb`, study)), decoded);
  }
  report[id] = { compressed_glb_bytes: binary.byteLength, approved_oriented_triangle_sha256: referenceHash,
    removed_legacy_nodes: old.length, retained_mesh_nodes: Object.keys(expected).length, instances: 4,
    shared_mahanasi_meshes: 1, retained_accessors_and_transforms_identical: true, repeats_per_face: plan.repeats[id] };
  console.log(`${id}: ${binary.byteLength.toLocaleString()} bytes · shared carving and all retained geometry verified`);
}
for (const [id, record] of Object.entries(report)) {
  await writeFile(new URL(`${id}-web-export.json`, checks), `${JSON.stringify(record, null, 2)}\n`);
}
