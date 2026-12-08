// Combine the accepted curved ornament with the separately preserved v10.3 web scenes.
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, reorder, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const assets = new URL('../viewer/generated/', import.meta.url);
const study = new URL('v10.4c-density-review/', assets);
const checks = new URL('../geometry/verification/v10.4c-integration/', import.meta.url);
const { default: parameters } = await import('../geometry/bijamandal_v10_2_hypotheses.json', { with: { type: 'json' } });
const selection = JSON.parse(await readFile(new URL('integration-checks.json', checks), 'utf8'));
const stale = /^lata_\d+_\d+_/;
const faces = ['east', 'north', 'west', 'south'];
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);

function fingerprints(root) {
  const bytes = new Map();
  return Object.fromEntries(root.listNodes().filter((node) => node.getMesh() && !stale.test(node.getName()))
    .map((node) => {
      const mesh = node.getMesh();
      if (!bytes.has(mesh)) {
        const hash = createHash('sha256');
        for (const primitive of mesh.listPrimitives()) {
          for (const accessor of [primitive.getIndices(), ...primitive.listAttributes()]) {
            const array = accessor.getArray();
            hash.update(Buffer.from(array.buffer, array.byteOffset, array.byteLength));
          }
        }
        bytes.set(mesh, hash.digest('hex'));
      }
      return [node.getName(), { mesh: bytes.get(mesh), matrix: node.getWorldMatrix() }];
    }).sort(([a], [b]) => a.localeCompare(b)));
}

const report = {};
for (const spec of parameters.hypotheses) {
  const id = spec.id.split('-').at(-1);
  const repeats = selection[id].selection.repeats;
  const baseline = await io.read(fileURLToPath(new URL(`v10.3-${id}.glb`, assets)));
  const ornament = await io.read(fileURLToPath(new URL(`${id}-${repeats}-east.glb`, study)));
  const root = baseline.getRoot();
  const scene = root.getDefaultScene() ?? root.listScenes()[0];
  const expected = fingerprints(root);
  const legacyNodes = root.listNodes().filter((node) => stale.test(node.getName()));
  const legacyMeshes = new Set(legacyNodes.map((node) => node.getMesh()));
  for (const node of legacyNodes) node.dispose();
  for (const mesh of legacyMeshes) {
    const accessors = new Set(mesh.listPrimitives().flatMap((primitive) => [primitive.getIndices(), ...primitive.listAttributes()]));
    mesh.dispose();
    for (const accessor of accessors) {
      if (accessor.listParents().every((parent) => parent.propertyType === 'Root')) accessor.dispose();
    }
  }
  await ornament.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
  const source = ornament.getRoot().listMeshes()[0];
  const shared = copyToDocument(baseline, ornament, [source]).get(source);
  const matrices = new Map();
  for (const [index, face] of faces.entries()) {
    const rail = root.listNodes().find((node) => node.getName() === `lata_spine_${index}`);
    if (!rail) throw new Error(`Missing retained spine ${index} in ${id}.`);
    const name = `gavaksha_jala_${face}`;
    const matrix = rail.getWorldMatrix();
    matrices.set(name, matrix);
    scene.addChild(baseline.createNode(name).setMesh(shared).setMatrix(matrix));
  }
  await baseline.transform(unpartition());
  baseline.createExtension(EXTMeshoptCompression).setRequired(true);
  const binary = await io.writeBinary(baseline);
  const roundTrip = (await io.readBinary(binary)).getRoot();
  const instances = roundTrip.listNodes().filter((node) => node.getName().startsWith('gavaksha_jala_'));
  if (instances.length !== 4 || new Set(instances.map((node) => node.getMesh())).size !== 1 ||
      roundTrip.listNodes().some((node) => stale.test(node.getName()))) {
    throw new Error(`Wrong ornament roster in ${id}.`);
  }
  for (const node of instances) {
    if (node.getWorldMatrix().some((n, i) => Math.abs(n - matrices.get(node.getName())[i]) > 1e-7)) {
      throw new Error(`Ornament instance moved at ${node.getName()}.`);
    }
  }
  for (const node of instances) node.dispose();
  if (JSON.stringify(fingerprints(roundTrip)) !== JSON.stringify(expected)) {
    throw new Error(`Preserved web geometry or placement changed in ${id}.`);
  }
  await writeFile(new URL(`v10.4c-${id}.glb`, assets), binary);
  report[id] = { repeats_per_face: repeats, compressed_glb_bytes: binary.byteLength,
    removed_legacy_nodes: legacyNodes.length, retained_mesh_nodes: Object.keys(expected).length,
    instances: 4, shared_ornament_meshes: 1, preserved_web_geometry_hashes_and_transforms_verified: true };
  console.log(`${id}: ${binary.byteLength.toLocaleString()} bytes · four instances and retained mesh hashes verified`);
}
await writeFile(new URL('web-integration.json', checks), `${JSON.stringify(report, null, 2)}\n`);
