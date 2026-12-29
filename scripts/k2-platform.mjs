import {parse,writer,bounds,simplify} from './k2-mesh.mjs';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const [root,out]=process.argv.slice(2);
const y=parse(root+'/K-S2-south24Y/output/Jagati-24Y.glb','84d2b9347911fe057485c566da932a7b58c86baf94dbb23a9ace66d6a882e8ff');
function layer(n){
 const name=n.name.split(' | ').slice(1).join(' | ');
 if(/^(Approach|Stair) /.test(name))return 'stairs';
 if(/^(Paver |Centre \| centre|(?:A|B|Terrace) \| Paving)/.test(name))return 'deck';
 return 'base';
}
const sets=y.g.meshes.map(()=>[]),batches=new Map();
for(const n of y.g.nodes)sets[n.mesh].push(n);
for(const [i,nodes] of sets.entries()){
 const sides=nodes.map(n=>n.name.split(' | ')[0].toLowerCase());
 const [n]=nodes,q=y.g.meshes[i].primitives[0];
 const relief=layer(n)==='base'&&y.g.accessors[q.indices].count>18000&&!n.name.includes('Recess')&&!/24Y \| T0[1-7]| \| Terrace \|| \| Centre \|/.test(n.name);
 const key=[layer(n),relief,...sides].join('-');
 if(!batches.has(key))batches.set(key,{nodes,ids:[],relief});
 batches.get(key).ids.push(i);
}
function degenerate({v,f}) {
 for(let i=0;i<f.length;i+=3){
  const a=3*f[i],b=3*f[i+1],c=3*f[i+2];
  const x=v[b]-v[a],y=v[b+1]-v[a+1],z=v[b+2]-v[a+2];
  const u=v[c]-v[a],w=v[c+1]-v[a+1],t=v[c+2]-v[a+2];
  if(x*w===y*u && y*t===z*w && z*u===x*t)return true;
 }
 return false;
}
const log=[];
for(const [kind,error] of [['near',.0018],['far',.005]]){
 const {g,attr,node,save}=writer();g.materials=y.g.materials;
 let id=0;
 for(const [key,group] of batches){
  const serial=id++;
  if(kind==='far'&&!group.relief)continue;
  let nv=0,nf=0;const vv=[],ff=[],parts=[];
  for(const index of group.ids){
   let {v,f}=y.mesh(index);const count=f.length/3;
   if(group.relief){
    // Thin returns and small projecting figures are particularly sensitive to collapse.
    const name=y.g.meshes[index].name;
    const tolerance=name.includes('Soffit') ? Math.min(error,.002)
      : /Upper |Slope |T08 |T10 |Crest |Carved lip/.test(name) ? error*.7 : error;
    let a=simplify(v,f,tolerance);
    // Some collapsed triangles have collinear endpoints. Retry rather than punching holes.
    for(const factor of [.8,.58,.4,.25,.12,0]){
     if(!degenerate(a))break;
     a=factor?simplify(v,f,tolerance*factor):{v,f,e:0};
    }
    assert(!degenerate(a));
    log.push({index,kind,count,after:a.f.length/3,error:a.e});
    assert.deepEqual(bounds(v),bounds(a.v));v=a.v;f=a.f;
   }
   parts.push([index,nv,v.length/3,nf,f.length/3]);
   vv.push(v);ff.push(Uint32Array.from(f,x=>x+nv));nv+=v.length/3;nf+=f.length/3;
  }
  const v=new Float32Array(nv*3),f=new Uint32Array(nf*3);
  vv.forEach((x,i)=>v.set(x,3*parts[i][1]));ff.forEach((x,i)=>f.set(x,3*parts[i][3]));
  const q={attributes:{POSITION:attr(v,'VEC3',5126,bounds(v))},indices:attr(f,'SCALAR',5125),material:0};
  const idx=g.meshes.push({name:key,extras:{parts},primitives:[q]})-1;
  for(const n of group.nodes){
   const side=n.name.split(' | ')[0].toLowerCase(),layerId=layer(n);
   node({mesh:idx,name:'access_base_k_'+side+'_'+layerId+'_24Y_'+serial,matrix:n.matrix,extras:{layer:layerId,side,relief:group.relief}});
  }
  if(nf>30000)console.log(kind,key,nf);
 }
 console.log(kind,save(out+'/'+kind+'.glb'));
}
fs.writeFileSync(out+'/mesh-log.json',JSON.stringify(log,null,2));
