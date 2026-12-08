import { mkdir, stat, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { prune, reorder, simplifyPrimitive, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import { hypotheses } from '../viewer/model-catalog.js';

const path = (relative) => fileURLToPath(new URL(relative, import.meta.url));
const generated = path('../viewer/generated/');
const io = new NodeIO()
  .registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

function triangles(document) {
  let total = 0;
  for (const node of document.getRoot().listNodes()) {
    for (const primitive of node.getMesh()?.listPrimitives() ?? []) {
      total += (primitive.getIndices() ?? primitive.getAttribute('POSITION')).getCount() / 3;
    }
  }
  return total;
}

const sources = {
  'v10.0': path('../viewer/models/bijamandal_v10_0_access.glb'),
  'v10.1': generated + 'bijamandal_v10_1.glb',
  ...Object.fromEntries(hypotheses.map(({ id }) =>
    [id, generated + `bijamandal_${id.replace('.', '_')}.glb`])),
};
const versions = process.argv.slice(2);
await MeshoptSimplifier.ready;
await mkdir(generated, { recursive: true });
for (const version of versions.length ? versions : Object.keys(sources)) {
  const input = sources[version];
  if (!Object.hasOwn(sources, version)) {
    throw new Error(`Unknown model "${version}". Choose ${Object.keys(sources).join(', ')}.`);
  }
  const output = generated + version + '.glb';
  const sourceSize = (await stat(input)).size;
  if (sourceSize < 200) throw new Error('The archive is a Git LFS pointer. Run git lfs pull.');
  const document = await io.read(input);
  const baseline = triangles(document);
  await document.transform(weld());
  for (const mesh of document.getRoot().listMeshes()) {
    // Preserve thin masonry courses and the new relief exactly. The repeating
    // carvings and dense tower backings account for most of the triangle load.
    if (/^(access_|bhadra_|kutastambha_|cornice$)/.test(mesh.getName())) continue;
    for (const primitive of mesh.listPrimitives()) {
      if (primitive.getIndices().getCount() < 3000) continue;
      simplifyPrimitive(primitive, {
        simplifier: MeshoptSimplifier, ratio: 0.32, error: 0.003, lockBorder: true,
      });
    }
  }
  await document.transform(prune(), reorder({ encoder: MeshoptEncoder, target: 'size' }));
  // Keep float positions to avoid opening seams between neighboring courses
  // that would otherwise be rounded on different per-mesh grids.
  document.createExtension(EXTMeshoptCompression).setRequired(true);
  const optimized = triangles(document);
  const binary = await io.writeBinary(document);
  if (optimized >= baseline || binary.byteLength >= sourceSize) {
    throw new Error(`Optimization did not reduce both triangle count and bytes for ${version}.`);
  }
  await writeFile(output, binary);
  console.log(`${version}: ${sourceSize.toLocaleString()} → ${binary.byteLength.toLocaleString()} bytes, ` +
    `${baseline.toLocaleString()} → ${optimized.toLocaleString()} instanced triangles`);
}
