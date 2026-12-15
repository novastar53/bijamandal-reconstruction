/** Preserve every retained primitive while replacing the verified wall shell. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { NodeIO, Document } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, prune, reorder, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { digest, meshNodes, snapshot } from './glb-integration.mjs';

const [archive, output, production, proxyRoot] = process.argv.slice(2);
assert(proxyRoot,'Usage: node scripts/export-v11.0d-complete-wall.mjs APPROVED_V110C STUDY CERTIFIED_V109E PROXY_DIRECTORY');
const shell = 'access_wall_shell_openings';
const empty = new Set();
const ignored = new Set([shell]);
const read = async path => JSON.parse(await readFile(path));
const sha = data => createHash('sha256').update(data).digest('hex');
const layout = await read(join(output,'complete-wall-layout.json'));
const guarded = new Set(Object.keys(layout.protected_nodes));
const ledger = await read(new URL('../geometry/verification/v11.0c/complete-base-exports.json',import.meta.url));
const catalogue = await read(new URL('../viewer/adaptive-lod-catalogue.json',import.meta.url));
await Promise.all([MeshoptEncoder.ready,MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({'meshopt.encoder':MeshoptEncoder,'meshopt.decoder':MeshoptDecoder});
const rawIO = new NodeIO();

async function certified(path,expected) {
  const file = await readFile(path);
  assert.equal(sha(file),expected,path);
  return file;
}

function oriented(mesh) {
  const [part] = mesh.listPrimitives();
  assert.equal(part.getMode(),4);
  const p = part.getAttribute('POSITION').getArray();
  const idx = part.getIndices().getArray();
  const result=[];
  for (let i=0;i<idx.length;i+=3) {
    const corners = [idx[i],idx[i+1],idx[i+2]].map(j=>String(p.slice(j*3,j*3+3)));
    const first = corners.indexOf([...corners].sort()[0]);
    result.push(corners.slice(first).concat(corners.slice(0,first)).join('/'));
  }
  return result.sort();
}

const raw = await rawIO.readBinary(await certified(join(output,'complete-wall-shell.glb'),layout.complete_wall_shell_sha256));
const [newShell] = meshNodes(raw);
assert.equal(meshNodes(raw).length,1);
assert.equal(newShell.getName(),shell);
const expectedSurface = oriented(newShell.getMesh());
const encoded = new Document();
const mesh = copyToDocument(encoded,raw,[newShell.getMesh()]).get(newShell.getMesh());
encoded.createScene().addChild(encoded.createNode(shell).setMesh(mesh));
await encoded.transform(reorder({encoder:MeshoptEncoder,target:'size'}),unpartition());

async function sourceLOD(h,retained) {
  const key = 'v10.9e-'+h;
  const certifiedEntry = catalogue[key];
  const [map,pack,productionGLB] = await Promise.all([
    certified(join(proxyRoot,key+'.json'),certifiedEntry.manifestSHA256),
    certified(join(proxyRoot,key+'.glb'),certifiedEntry.packSHA256),
    certified(join(production,key+'.glb'),certifiedEntry.approvedSHA256),
  ]);
  assert.equal(pack.length,certifiedEntry.packBytes);
  const mapping = JSON.parse(map);
  assert.equal(mapping.approvedSHA256,certifiedEntry.approvedSHA256);
  const names = mapping.meshes.flatMap(r=>r.names);
  const official = snapshot(await io.readBinary(productionGLB),empty);
  assert.equal(names.length,new Set(names).size);
  for (const name of names) {
    assert.notEqual(name,shell);
    assert.deepEqual(retained.get(name),official.get(name),name);
  }
  return {original:certifiedEntry.approvedSHA256,proxyMap:certifiedEntry.manifestSHA256,
    pack:certifiedEntry.packSHA256,exactMappedPlacements:names.length};
}

const fixtureRoster = new Map();
const reports=[];
let rawReference;
for (const record of ledger) {
  const {h,format,target,sha256} = record;
  const pinned = await certified(join(archive,target),sha256);
  const doc = await io.readBinary(pinned);
  const nodes=meshNodes(doc);
  const existing=nodes.find(node=>node.getName()===shell);
  assert(existing);
  assert(existing.getWorldMatrix().every((v,i)=>Math.abs(v-newShell.getWorldMatrix()[i])<1e-9));
  const verify = snapshot(doc,empty);
  const guardNames=[shell,...guarded];
  const protect=guardNames.map(name=> {
    assert(verify.has(name),name);
    return verify.get(name);
  });
  const fingerprint=sha(JSON.stringify(protect));
  const auditKey=format+'-'+h;
  if (auditKey==='full-h1') rawReference=fingerprint;
  if (!fixtureRoster.has(fingerprint)) {
    const report={audit_key:auditKey,applies_to:[auditKey]};
    if (fingerprint!==rawReference) {
      // An uncompressed excerpt lets the geometric audit resection actual
      // decoded guard and wall triangles without a second approximation.
      const fixture=new Document();
      const scene=fixture.createScene();
      const filter=new Set(guardNames);
      const from=nodes.filter(node=>filter.has(node.getName()));
      const meshes=copyToDocument(fixture,doc,[...new Set(from.map(node=>node.getMesh()))]);
      for (const node of from) scene.addChild(fixture.createNode(node.getName())
        .setMatrix(node.getWorldMatrix()).setMesh(meshes.get(node.getMesh())));
      const file=await rawIO.writeBinary(fixture);
      const readback=snapshot(await rawIO.readBinary(file),empty);
      for (const name of guardNames) {
        assert.equal(readback.get(name)[0],verify.get(name)[0]);
        assert(readback.get(name)[1].every((v,i)=>Math.abs(v-verify.get(name)[1][i])<1e-10));
      }
      report.file='decoded-wall-guards-'+auditKey+'.glb';
      await writeFile(join(output,report.file),file);
      report.sha256=sha(file);
    }
    fixtureRoster.set(fingerprint,report);
  } else {
    fixtureRoster.get(fingerprint).applies_to.push(auditKey);
  }
  verify.delete(shell);
  const proxy=format==='web'?await sourceLOD(h,verify):null;
  const graft=format==='full'?newShell.getMesh():mesh;
  existing.setMesh(copyToDocument(doc,format==='full'?raw:encoded,[graft]).get(graft));
  await doc.transform(prune({keepLeaves:true}),unpartition());
  const bytes=await io.writeBinary(doc);
  const reopened=await io.readBinary(bytes);
  const reread=meshNodes(reopened).find(node=>node.getName()===shell);
  assert.deepEqual(reread.getWorldMatrix(),existing.getWorldMatrix());
  assert.deepEqual(oriented(reread.getMesh()),expectedSurface);
  const retained=snapshot(reopened,ignored);
  assert.deepEqual(retained,verify);
  const base=[...retained.keys()].filter(name=>name.startsWith('access_base_'));
  assert.equal(base.length,9);
  const result=format+'-v11.0d-'+h+'-complete-wall.glb';
  await writeFile(join(output,result),bytes);
  const triangles=meshNodes(reopened).reduce((sum,node)=>sum+node.getMesh().listPrimitives()
    .reduce((n,p)=>n+(p.getIndices()?.getCount()??p.getAttribute('POSITION').getCount())/3,0),0);
  reports.push({format,h,audit_key:fixtureRoster.get(fingerprint).audit_key,source:target,source_sha256:sha256,
    file:result,sha256:sha(bytes),bytes:bytes.length,retained_placements:retained.size,base_placements_exact:base.length,
    changed_nodes:[shell],replacement_oriented_surface_exact:true,triangles,source_LOD:proxy});
  console.log(auditKey,retained.size,'retained placements,',triangles,'triangles');
}
const groups=[...fixtureRoster.values()];
await writeFile(join(output,'complete-wall-exports.json'),JSON.stringify({
  reports,geometry_audit_groups:groups,
  guard_fixtures:groups.filter(g=>g.file),
  proxy_policy:'Original source-model and pack checksums remain authoritative. The research GLBs use original detail and have no pack registration.',
},null,2)+'\n');
