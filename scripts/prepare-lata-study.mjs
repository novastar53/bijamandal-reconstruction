// Compress separately sampled flat-shaded latā study assets without changing positions.
import { mkdir, readdir, stat, writeFile } from 'node:fs/promises';
import { basename, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { reorder } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const project = fileURLToPath(new URL('../', import.meta.url));
const source = resolve(process.argv[2] ?? `${project}/viewer/generated/v10.4c-review/web-source`);
const output = resolve(process.argv[3] ?? `${project}/viewer/generated/v10.4c-review/web`);
const report = resolve(process.argv[4] ?? `${project}/geometry/verification/v10.4c-review/web-delivery.json`);
if (source === output) throw new Error('Use a different directory for compressed study models.');

await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready, mkdir(output, { recursive: true })]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const items = await readdir(source);
const checks = {};

function meshRecord(document) {
  return document.getRoot().listMeshes().map((mesh) => {
    const primitives = mesh.listPrimitives();
    return {
      name: mesh.getName(),
      triangles: primitives.reduce((sum, primitive) => sum + primitive.getIndices().getCount() / 3, 0),
      bounds: primitives.map((primitive) => {
        const position = primitive.getAttribute('POSITION');
        return [position.getMin([0, 0, 0]), position.getMax([0, 0, 0])];
      }),
    };
  });
}

for (const filename of items.sort()) {
  if (extname(filename) !== '.glb') continue;
  const rawPath = resolve(source, filename);
  const document = await io.read(rawPath);
  const before = meshRecord(document);
  await document.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
  document.createExtension(EXTMeshoptCompression).setRequired(true);
  const result = await io.writeBinary(document);
  const after = meshRecord(await io.readBinary(result));
  const rawBytes = (await stat(rawPath)).size;
  if (JSON.stringify(after) !== JSON.stringify(before) || result.byteLength >= rawBytes) {
    throw new Error(`Unexpected geometry or compression result for ${filename}`);
  }
  await writeFile(resolve(output, filename), result);
  checks[basename(filename, '.glb')] = {
    raw_web_source_bytes: rawBytes,
    compressed_web_bytes: result.byteLength,
    mesh_count: before.length,
    scene_triangles: before.reduce((sum, mesh) => sum + mesh.triangles, 0),
    unchanged_mesh_bounds_and_triangle_counts_after_decode: true,
  };
}
if (Object.keys(checks).length === 0) throw new Error('No web-source GLBs found.');
await writeFile(report, `${JSON.stringify(checks, null, 2)}\n`);
console.log(`Verified ${Object.keys(checks).length} compressed standalone latā scenes.`);
