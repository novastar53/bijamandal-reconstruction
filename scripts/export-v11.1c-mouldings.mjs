/** Replace the eight mouldings, retaining each source node's transform and material. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {NodeIO} from '@gltf-transform/core';
import {EXTMeshoptCompression} from '@gltf-transform/extensions';
import {prune,unpartition} from '@gltf-transform/functions';
import {MeshoptDecoder,MeshoptEncoder} from 'meshoptimizer';
import {meshNodes,snapshot,digest} from './glb-integration.mjs';

const [archive,bands,output,h]=process.argv.slice(2);
assert(['h1','h2','h3'].includes(h));
const ledger=JSON.parse(await readFile(new URL('../geometry/verification/v11.0f/masonry-exports.json',import.meta.url)));
const sha=data=>createHash('sha256').update(data).digest('hex');
await Promise.all([MeshoptDecoder.ready,MeshoptEncoder.ready]);
const io=new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const names='jadyakumbha karnaka pattika antarapatra kapotali khura kumbha kalasa'.split(' ');
const excludes=new Set(names.map(n=>'access_base_'+n));
for(const row of ledger.reports.filter(r=>r.h===h)){
  const bytes=await readFile(join(archive,row.file));
  assert.equal(sha(bytes),row.sha256);
  const doc=await io.readBinary(bytes);
  const saved=snapshot(doc,excludes);
  const updates=new Map();
  for(const band of names){
    const node=meshNodes(doc).find(n=>n.getName()==='access_base_'+band);
    const source=meshNodes(await io.read(join(bands,band+'.glb')))[0];
    assert(node.getWorldMatrix().every((v,i)=>Math.abs(v-source.getWorldMatrix()[i])<1e-6),band);
    const part=node.getMesh().listPrimitives()[0];
    assert.equal(node.getMesh().listPrimitives().length,1);
    const geometry=source.getMesh().listPrimitives()[0];
    const positions=geometry.getAttribute('POSITION');
    const buffer=doc.getRoot().listBuffers()[0];
    const accessor=(type,array,normalized=false)=>doc.createAccessor().setBuffer(buffer).setType(type).setArray(array).setNormalized(normalized);
    const color=part.getAttribute('COLOR_0');
    if(color){
      const width=color.getElementSize(),values=color.getArray(),first=values.slice(0,width);
      assert(values.every((v,i)=>v===first[i%width]),band);
      const colors=new values.constructor(positions.getCount()*width);
      for(let i=0;i<colors.length;i+=width) colors.set(first,i);
      part.setAttribute('COLOR_0',accessor(color.getType(),colors,color.getNormalized()));
    }
    assert(part.listSemantics().every(s=>['POSITION','COLOR_0'].includes(s)));
    part.setAttribute('POSITION',accessor('VEC3',positions.getArray()));
    part.setIndices(accessor('SCALAR',geometry.getIndices().getArray()));
    updates.set(node.getName(),[digest(node.getMesh()),node.getWorldMatrix()]);
  }
  await doc.transform(prune({keepLeaves:true}),unpartition());
  const result=await io.writeBinary(doc);
  const decoded=await io.readBinary(result);
  assert.deepEqual(snapshot(decoded,excludes),saved);
  for(const n of meshNodes(decoded)) if(updates.has(n.getName()))
    assert.deepEqual([digest(n.getMesh()),n.getWorldMatrix()],updates.get(n.getName()));
  const file=row.format+'-v11.1c-'+h+'.glb';
  await writeFile(join(output,file),result);
  await writeFile(join(output,file+'.json'),JSON.stringify({file,bytes:result.byteLength,sha256:sha(result),
    source:row.file,sourceSHA256:row.sha256,retainedNodes:saved.size,updatedNodes:[...updates.keys()]},null,2)+'\n');
}
