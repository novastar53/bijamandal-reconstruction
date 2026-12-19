/** Enforce the approved proxy archive independently of the active GLB ledger. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, readdir } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const local = filename => new URL('../'+filename,import.meta.url);

export async function verifiedLODAssets(directory) {
  const catalogue = JSON.parse(await readFile(local('viewer/adaptive-lod-catalogue.json')));
  const archive = JSON.parse(await readFile(local('docs/v10.9e-adaptive-lod-release.json')));
  const approval = await readFile(local('docs/v11.1c-rc.1-production-models.sha256'),'utf8');
  const models = new Map(approval.trim().split('\n').map(line=>{
    const [sha,path] = line.trim().split(/\s+/);
    return [path,sha];
  }));
  for (const [source,record] of Object.entries(archive.models)) {
    for (const version of ['v11.0f','v11.1c-rc.1']) {
      const target=source.replace('v10.9e-', version+'-');
      const spec=catalogue[target];
      assert.equal(spec.worldErrorM,catalogue[source].worldErrorM);
      const mapping=await readFile(local('geometry/verification/'+version+'/lod/'+target+'.json'));
      archive.models[target]={
        approved_sha256:models.get('generated/'+target+'.glb'),
        sampled_surface_sha256:record.sampled_surface_sha256,
        asset_records:{
          glb:{...record.asset_records.glb,asset:target+'.glb'},
          json:{asset:target+'.json',bytes:mapping.length,sha256:digest(mapping)}
        }
      };
    }
  }
  assert.deepEqual(Object.keys(archive.models).sort(),Object.keys(catalogue).sort());
  const checked = new Map();
  for (const [id,spec] of Object.entries(catalogue)) {
    const recorded = archive.models[id];
    assert.equal(spec.approvedSHA256,models.get('generated/'+id+'.glb'),id);
    assert.equal(recorded.approved_sha256,spec.approvedSHA256,id);
    assert.equal(recorded.sampled_surface_sha256,spec.sampledSurfaceSHA256,id);
    for (const [ext,sha] of [['glb',spec.packSHA256],['json',spec.manifestSHA256]]) {
      const filename=id+'.'+ext;
      const bytes=await readFile(join(directory,filename));
      assert.deepEqual(recorded.asset_records[ext],{asset:filename,bytes:bytes.length,sha256:sha});
      assert.equal(digest(bytes),sha,'Wrong adaptive LOD checksum for '+filename);
      if (ext==='glb') {
        assert.equal(bytes.toString('ascii',0,4),'glTF',filename);
        assert.equal(bytes.length,spec.packBytes,filename);
      } else {
        const mapping=JSON.parse(bytes);
        assert.equal(mapping.approvedSHA256,spec.approvedSHA256,filename);
        assert.equal(mapping.pack.sha256,spec.packSHA256,filename);
        assert.equal(mapping.pack.bytes,spec.packBytes,filename);
      }
      checked.set(filename,bytes);
    }
  }
  assert.deepEqual((await readdir(directory)).sort(),[...checked.keys()].sort());
  return checked;
}

if (process.argv[1] && import.meta.url===pathToFileURL(resolve(process.argv[1])).href) {
  const directory=process.argv[2];
  assert(directory,'Usage: node scripts/verify-adaptive-lod-assets.mjs DIRECTORY');
  const assets=await verifiedLODAssets(directory);
  console.log('Verified '+assets.size+' adaptive LOD assets and their approved source associations.');
}
