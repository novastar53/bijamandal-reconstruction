// Assemble the approved doorway and devakoṣṭha on four retained cardinal fields.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { digest, meshNodes, remove, snapshot } from './glb-integration.mjs';

const [sourceDirectory, studies, output, decodedDirectory] = process.argv.slice(2);
assert(decodedDirectory, 'Usage: node scripts/prepare-v10.9e.mjs V108D_EXPORTS V109D_STUDIES OUTPUT DECODED_WEB');
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const json = async relative => JSON.parse(await readFile(new URL(relative, import.meta.url), 'utf8'));
const [approved, south, west] = await Promise.all([
  json('../geometry/verification/v10.9d/cardinal-integration-preflight.json'),
  json('../geometry/verification/v10.9d/south-complete-entrance-audit.json'),
  json('../geometry/verification/v10.9b/devakostha-audit.json'),
]);

const faces = ['south', 'east', 'north', 'west'];
const quarterTurns = [[1,0],[0,1],[-1,0],[0,-1]];
const doorwayTrim = [...south.superseded_foot_panels_from_v10_9c, ...south.superseded_study_trim];
const retiredFigures = south.archived_figural_nodes;
const westTrim = west.removed_from_west_previews_only;
const retired = new Set(faces.flatMap((_, q) => [
  ...[...doorwayTrim, ...retiredFigures].map(name => name.replace(/^portal_0_/, 'portal_'+q+'_')),
  ...westTrim.map(name => name.replace(/_3$/, '_'+q)),
]));
assert.equal(retired.size,100);

async function template(file, prefix, count, origin, portal) {
  const record = approved.local_review_assets.find(entry => entry.file === file);
  const data = await readFile(join(studies,file));
  assert.equal(sha(data),record.sha256,file);
  const document = await io.readBinary(data);
  const nodes = meshNodes(document);
  assert.equal(nodes.length,count,file);
  assert.equal(new Set(nodes.map(node => node.getMesh())).size,count,file);
  assert(nodes.every(node => node.getName().startsWith(prefix)),file);
  return {file, document, nodes, prefix, origin, portal};
}
const templates = await Promise.all([
  template('south-complete-surround.glb','south_complete_',11,0,true),
  template('south-jamb-feet.glb','south_',8,0,true),
  template('west-devakostha.glb','bhadra_devakostha_west_',10,3,false),
]);

function atFace(matrix, target, origin) {
  const [cos,sin] = quarterTurns[(target-origin+faces.length)%faces.length];
  return matrix.map((value,i) => {
    if (i%4 === 0) return cos*value + sin*matrix[i+2];
    if (i%4 === 2) return cos*value - sin*matrix[i-2];
    return value;
  });
}

function appendTemplates(doc, scene) {
  const placements = new Map();
  for (const {document,nodes,prefix,origin,portal} of templates) {
    const copies = copyToDocument(doc, document, nodes.map(node => node.getMesh()));
    for (const node of nodes) {
      const mesh = node.getMesh();
      const suffix = node.getName().slice(prefix.length);
      const geometryHash = digest(mesh);
      for (const [q,face] of faces.entries()) {
        const name = portal ? 'portal_'+q+'_v10_9e_'+suffix : 'bhadra_devakostha_'+face+'_'+suffix;
        assert(!placements.has(name),name);
        const transform = atFace(node.getWorldMatrix(),q,origin);
        scene.addChild(doc.createNode(name).setMesh(copies.get(mesh)).setMatrix(transform));
        placements.set(name,{geometryHash,transform,template:node.getName()});
      }
    }
  }
  return placements;
}

function compare(state, name, geometryHash, transform) {
  const item = state.get(name);
  assert.equal(item?.[0],geometryHash,'Decoded geometry changed at '+name);
  const delta = Math.max(...transform.map((value,i) => Math.abs(value-item[1][i])));
  assert(delta < 2e-7,'Unexpected transform at '+name+': '+delta);
  return delta;
}

function verifySharedMeshes(decoded, placements) {
  const shared = new Map();
  for (const node of meshNodes(decoded)) {
    const info = placements.get(node.getName());
    if (!info) continue;
    const used = shared.get(info.template) ?? [];
    used.push(node.getMesh());
    shared.set(info.template,used);
  }
  assert.equal(shared.size,29);
  for (const [name, instances] of shared) {
    assert.equal(instances.length,4,name);
    assert.equal(new Set(instances).size,1,name);
  }
  return shared.size;
}

await mkdir(output,{recursive:true});
await mkdir(decodedDirectory,{recursive:true});
for (const hypothesis of ['h1','h2','h3']) {
  for (const format of ['full','web']) {
    const web = format === 'web';
    const baseLedger = await json('../geometry/verification/v10.8d/export-'+format+'-'+hypothesis+'.json');
    const input = await readFile(join(sourceDirectory,baseLedger.file));
    assert.equal(sha(input),baseLedger.sha256,baseLedger.file);
    const doc = await io.readBinary(input);
    const originalNodes = meshNodes(doc).length;
    const prior = snapshot(doc,retired);
    const scene = doc.getRoot().getDefaultScene() ?? doc.getRoot().listScenes()[0];
    remove(doc,retired);
    const placements = appendTemplates(doc,scene);
    doc.getRoot().setExtras({
      ...doc.getRoot().getExtras(),
      architectural_hypothesis:'v10.9e sarvatobhadra study with four functional cardinal entrances',
      evidence_status:'Adopted reconstruction hypothesis. Original entrance count and function are uncertain.',
    });
    await doc.transform(unpartition());
    if (web) doc.createExtension(EXTMeshoptCompression).setRequired(true);
    const bytes = await io.writeBinary(doc);

    const decoded = await io.readBinary(bytes);
    const state = snapshot(decoded,new Set());
    assert.equal(state.size,prior.size+placements.size);
    assert.equal(prior.size,originalNodes-retired.size);
    assert([...retired].every(name => !state.has(name)));
    const controlTransforms = [...prior].map(([name,[hash,matrix]]) => compare(state,name,hash,matrix));
    const revisionTransforms = [...placements].map(([name,expected]) =>
      compare(state,name,expected.geometryHash,expected.transform));
    const sharedMeshes = verifySharedMeshes(decoded,placements);
    assert.equal(revisionTransforms.length,116);
    const filename = (web ? '' : 'full-')+'v10.9e-'+hypothesis+'.glb';
    await writeFile(join(output,filename),bytes);
    if (web) {
      decoded.getRoot().listExtensionsUsed().find(ext => ext.extensionName === 'EXT_meshopt_compression').dispose();
      await io.write(join(decodedDirectory,'decoded-v10.9e-'+hypothesis+'.glb'),decoded);
    }
    const report = {
      file:filename, bytes:bytes.length, sha256:sha(bytes),
      source_file:baseLedger.file, baseline_sha256:baseLedger.sha256, baseline_bytes:input.length,
      retained_mesh_nodes:prior.size, retained_decoded_accessors_and_oriented_triangles_unchanged:true,
      retained_transform_max_delta:Math.max(...controlTransforms),
      inserted_nodes:placements.size, shared_template_meshes:sharedMeshes,
      inserted_transform_max_delta:Math.max(...revisionTransforms),
      approved_template_accessors_match:true, removed_node_names:[...retired].sort(),
      inserted_node_names:[...placements.keys()].sort(),
    };
    await writeFile(join(output,'export-'+format+'-'+hypothesis+'.json'),JSON.stringify(report,null,2)+'\n');
    console.log(hypothesis,format,'retained',prior.size,'added',placements.size,sha(bytes));
  }
}
