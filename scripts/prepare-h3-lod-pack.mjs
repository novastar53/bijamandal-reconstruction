// Extract only the accepted experimental proxy geometries for the single-scene handoff.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, prune, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const [fullPath, derivativePath, directory] = process.argv.slice(2);
assert(fullPath && derivativePath && directory,
  'Usage: node scripts/prepare-h3-lod-pack.mjs APPROVED_H3 ACCEPTED_PROXY OUTPUT_DIRECTORY');
await mkdir(directory, { recursive: true });
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const geometry = JSON.parse(await readFile(new URL('../geometry/verification/geometry-lod/geometry.json', import.meta.url)));
const approved = await readFile(fullPath);
assert.equal(digest(approved), geometry.approvedSHA256);
const experimental = await readFile(derivativePath);
const experimentalSHA256 = digest(experimental);
assert.equal(experimentalSHA256, '570a6d5ed9e7a36d8ef0b690269ca023e76c85de974e6e5343d44c3fd12c43f0');
const [source, derivative] = await Promise.all([io.readBinary(approved), io.readBinary(experimental)]);
const nodes = doc => new Map(doc.getRoot().listNodes().filter(node => node.getMesh()).map(node => [node.getName(), node]));
const originals = nodes(source);
const proxies = nodes(derivative);
assert.equal(originals.size, proxies.size);
const namesByMesh = new Map();
for (const [name, node] of originals) {
  const names = namesByMesh.get(node.getMesh()) ?? [];
  names.push(name);
  namesByMesh.set(node.getMesh(), names);
}
const cases = [];
for (const record of geometry.perMesh.filter(row => row.acceptedToTrial)) {
  const full = originals.get(record.sample).getMesh();
  const proxy = proxies.get(record.sample).getMesh();
  const names = namesByMesh.get(full);
  assert.equal(names.length, record.instances);
  assert(names.every(name => proxies.get(name)?.getMesh() === proxy), `Inconsistent replacements for ${record.sample}`);
  assert.equal(full.listPrimitives().length, 1);
  assert.equal(proxy.listPrimitives().length, 1);
  const fullPart = full.listPrimitives()[0];
  const proxyPart = proxy.listPrimitives()[0];
  assert.deepEqual(fullPart.listSemantics().sort(), proxyPart.listSemantics().sort());
  assert.equal(fullPart.getIndices().getCount() / 3, record.sourceTriangles);
  assert.equal(proxyPart.getIndices().getCount() / 3, record.proxyTriangles);
  const worldScale = Math.max(...names.map(name => {
    const m = originals.get(name).getWorldMatrix();
    return Math.max(Math.hypot(...m.slice(0, 3)), Math.hypot(...m.slice(4, 7)), Math.hypot(...m.slice(8, 11)));
  }));
  cases.push({ id: `lod-${cases.length}`, names, full, proxy, worldScale,
    source: record.sample, sourceTriangles: record.sourceTriangles, proxyTriangles: record.proxyTriangles });
}
assert.equal(cases.length, geometry.acceptedMeshes);

async function makePack(document, key, file, compress = false) {
  const pack = new Document();
  const scene = pack.createScene('Geometry samples');
  const copies = copyToDocument(pack, document, cases.map(entry => entry[key]));
  for (const entry of cases) {
    const mesh = copies.get(entry[key]);
    for (const primitive of mesh.listPrimitives()) primitive.setMaterial(null);
    scene.addChild(pack.createNode(entry.id).setMesh(mesh));
  }
  await pack.transform(prune({ keepLeaves: true }), unpartition());
  if (compress) pack.createExtension(EXTMeshoptCompression).setRequired(true);
  const bytes = await io.writeBinary(pack);
  await writeFile(join(directory, file), bytes);
  return { bytes: bytes.length, sha256: digest(bytes) };
}

const [fullSamples, proxySamples, pack] = await Promise.all([
  makePack(source, 'full', 'full-samples.glb'),
  makePack(derivative, 'proxy', 'proxy-samples.glb'),
  makePack(derivative, 'proxy', 'proxy-pack.glb', true),
]);
const records = cases.map(({ full, proxy, ...row }) => row);
await writeFile(join(directory, 'pack.json'), JSON.stringify({
  approvedSHA256: geometry.approvedSHA256, experimentalSHA256, pack, fullSamples, proxySamples, meshes: records,
}, null, 2) + '\n');
console.log({ replacements: cases.length, proxyPackBytes: pack.bytes });
