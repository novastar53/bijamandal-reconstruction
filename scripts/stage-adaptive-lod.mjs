/** Stage checked proxy assets and a small review declaration. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile, copyFile } from 'node:fs/promises';
import { join } from 'node:path';

const [source, output, declaration] = process.argv.slice(2);
assert(source && output && declaration,
  'Usage: node scripts/stage-adaptive-lod.mjs STUDY_ROOT GENERATED_LOD_DIR DECLARATION_JSON');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const models = {};
await mkdir(output,{recursive:true});
for (const h of ['h1','h2','h3']) {
  const key = 'v10.9e-'+h;
  const directory = join(source,h);
  const manifest = await readFile(join(directory,'pack.json'));
  const pack = JSON.parse(manifest);
  const distanceFile = await readFile(join(directory,'surface-distance.json'));
  const surface = JSON.parse(distanceFile);
  const approved = JSON.parse(await readFile(new URL(
    '../geometry/verification/v10.9e/export-web-'+h+'.json', import.meta.url)));
  assert.equal(pack.approvedSHA256, approved.sha256);
  assert.equal(surface.templates, pack.meshes.length);
  assert.equal(surface.instances, pack.meshes.flatMap(row=>row.names).length);
  assert.equal(hash(await readFile(join(directory,'proxy-pack.glb'))), pack.pack.sha256);
  const worldErrorM = 1.1*Math.max(surface.full_to_proxy.max_m,surface.proxy_to_full.max_m);
  assert(worldErrorM > 0 && worldErrorM < .007);
  models[key] = {approvedSHA256:approved.sha256,manifestSHA256:hash(manifest),
    packSHA256:pack.pack.sha256,packBytes:pack.pack.bytes,worldErrorM,
    sampledSurfaceSHA256:hash(distanceFile)};
  await copyFile(join(directory,'proxy-pack.glb'),join(output,key+'.glb'));
  await writeFile(join(output,key+'.json'),manifest);
}
await writeFile(declaration,JSON.stringify(models,null,2)+'\n');
