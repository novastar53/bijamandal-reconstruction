import fs from 'node:fs';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import { MeshoptSimplifier as S, MeshoptEncoder as E, MeshoptDecoder as D } from 'meshoptimizer';
await Promise.all([S.ready,E.ready,D.ready]);
export const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
export const ext='EXT_meshopt_compression';
export function parse(file, pin){
 const b=fs.readFileSync(file);
 if(pin)assert.equal(hash(b),pin);
 assert.equal(b.readUInt32LE(8),b.length);
 const len=b.readUInt32LE(12),g=JSON.parse(b.toString('utf8',20,20+len)),bin=b.subarray(28+len);
 assert.equal(g.buffers[0].byteLength,bin.length);
 function attr(i){
  const a=g.accessors[i],v=g.bufferViews[a.bufferView],m=v.extensions?.[ext];
  const T={5126:Float32Array,5125:Uint32Array,5123:Uint16Array,5121:Uint8Array}[a.componentType];
  const n=a.count*({SCALAR:1,VEC3:3,VEC4:4})[a.type];
  assert.equal(n*T.BYTES_PER_ELEMENT,v.byteLength);
  if(!m)return new T(bin.buffer,bin.byteOffset+(v.byteOffset||0),n);
  const data=new T(n);
  D.decodeGltfBuffer(new Uint8Array(data.buffer),m.count,m.byteStride,bin.subarray(m.byteOffset,m.byteOffset+m.byteLength),m.mode);
  return data;
 }
 function mesh(i){
  const [q]=g.meshes[i].primitives;
  return {v:attr(q.attributes.POSITION),f:attr(q.indices)};
 }
 return {g,attr,mesh};
}
export function simplify(v,f,error){
 const lock=new Uint8Array(v.length/3);
 // Keep the extrema of every stone on its original bounding planes.
 for(let axis=0;axis<3;axis++){
  let a=axis,b=axis;
  for(let i=axis;i<v.length;i+=3){if(v[i]<v[a])a=i;if(v[i]>v[b])b=i;}
  lock[Math.floor(a/3)]=1;lock[Math.floor(b/3)]=1;
 }
 const [q,e]=S.simplifyWithAttributes(f,v,3,new Float32Array(0),0,[],lock,0,error,['ErrorAbsolute','LockBorder']);
 assert(q.length>0);
 const [idx,n]=E.reorderMesh(q,true,true);
 const p=new Float32Array(n*3);
 for(let i=0;i<idx.length;i++)if(idx[i]<n)p.set(v.subarray(i*3,i*3+3),3*idx[i]);
 return {v:p,f:q,e};
}
export function bounds(v){
 const min=[Infinity,Infinity,Infinity],max=min.map(x=>-x);
 for(let i=0;i<v.length;i++){const j=i%3;min[j]=Math.min(min[j],v[i]);max[j]=Math.max(max[j],v[i]);}
 return {min,max};
}
export function writer(){
 const g={asset:{version:'2.0'},scenes:[{nodes:[]}],scene:0,nodes:[],meshes:[],accessors:[],bufferViews:[],extensionsUsed:[ext],extensionsRequired:[ext]};
 let bytes=0,raw=0;
 const blobs=[];
 function attr(array,type,componentType,extra={}){
  const mode=type==='SCALAR'?'TRIANGLES':'ATTRIBUTES',n=array.length/({VEC3:3,VEC4:4,SCALAR:1})[type];
  const size=array.byteLength/n;
  const enc=E.encodeGltfBuffer(new Uint8Array(array.buffer,array.byteOffset,array.byteLength),n,size,mode);
  const c={buffer:0,byteOffset:bytes,byteLength:enc.length,byteStride:size,count:n,mode};
  const a={bufferView:g.bufferViews.length,count:n,type,componentType,...extra};
  g.bufferViews.push({buffer:1,byteOffset:raw,byteLength:array.byteLength,target:mode==='TRIANGLES'?34963:34962,extensions:{[ext]:c}});
  const pad=(-enc.length)&3;
  blobs.push(enc,Buffer.alloc(pad));bytes+=enc.length+pad;raw+=array.byteLength+((-array.byteLength)&3);
  return g.accessors.push(a)-1;
 }
 function node(n){g.scenes[0].nodes.push(g.nodes.push(n)-1)}
 function save(file){
  g.buffers=[{byteLength:bytes},{byteLength:raw,extensions:{[ext]:{fallback:true}}}];
  const str=Buffer.from(JSON.stringify(g)),len=str.length+((-str.length)&3),head=Buffer.alloc(28+len,32);
  head.write('glTF');head.writeUInt32LE(2,4);head.writeUInt32LE(head.length+bytes,8);head.writeUInt32LE(len,12);head.write('JSON',16);str.copy(head,20);
  head.writeUInt32LE(bytes,20+len);head.write('BIN\0',24+len);
  const b=Buffer.concat([head,...blobs]);fs.writeFileSync(file+'.tmp',b);fs.renameSync(file+'.tmp',file);
  let triangles=0;
  for(const n of g.nodes)triangles+=g.accessors[g.meshes[n.mesh].primitives[0].indices].count/3;
  return {bytes:b.length,sha256:hash(b),triangles,placements:g.nodes.length};
 }
 return {g,node,attr,save};
}
