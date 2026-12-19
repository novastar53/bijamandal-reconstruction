import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {NodeIO} from '@gltf-transform/core';
import {EXTMeshoptCompression} from '@gltf-transform/extensions';
import {MeshoptDecoder} from 'meshoptimizer';
import {digest,meshNodes} from './glb-integration.mjs';

const [directory,...hypotheses]=process.argv.slice(2);
await MeshoptDecoder.ready;
const io=new NodeIO().registerExtensions([EXTMeshoptCompression]).registerDependencies({'meshopt.decoder':MeshoptDecoder});
let reference;
const contexts=new Map();
for(const h of hypotheses) for(const format of ['full','web']){
  const file=join(directory,format+'-v11.1c-'+h+'.glb');
  const manifest=JSON.parse(await readFile(file+'.json'));
  const bytes=await readFile(file);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),manifest.sha256);
  const doc=await io.readBinary(bytes);
  const bands=meshNodes(doc).filter(n=>manifest.updatedNodes.includes(n.getName()));
  const state=new Map(bands.map(n=>[n.getName(),[digest(n.getMesh()),n.getWorldMatrix()]]));
  assert.equal(state.size,8);
  reference??=state;
  assert.deepEqual(state,reference);
  const entrances=meshNodes(doc).filter(n=>/^(access_|portal_[0-3]_)/.test(n.getName()));
  const context=new Map(entrances.map(n=>[n.getName(),[digest(n.getMesh()),n.getWorldMatrix()]]));
  if(contexts.has(format)) assert.deepEqual(context,contexts.get(format));
  else contexts.set(format,context);
  console.log(context.size,'matching base and entrance nodes');
  console.log(format,h,'matched eight H1 meshes and transforms');
}
