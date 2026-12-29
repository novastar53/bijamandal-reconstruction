import {parse,writer} from './k2-mesh.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const [root,tmp]=process.argv.slice(2);
const folder=root+'/K-Revised-K2',audit=JSON.parse(fs.readFileSync(folder+'/output/audit.json'));
const near=parse(tmp+'/near.glb'),far=parse(tmp+'/far.glb');
const models=[];
for(const [h,rec] of Object.entries(audit.models)){
 const src=parse(folder+'/'+rec.model,rec.sha256);
 const {g,save,node,attr}=writer();
 g.asset=structuredClone(src.g.asset);
 g.asset.generator='Bijamandal • Revised K2 web • '+h;
 Object.assign(g.asset.extras,{status:'Conjectural reconstruction',archive_sha256:rec.sha256});
 g.scenes[0].name='Revised K2 '+h;
 g.materials=src.g.materials;
 function append(doc,nodes,proxy=false){
  const lookup=new Map();
  function take(i){
   const {type,componentType,normalized,min,max}=doc.g.accessors[i];
   return attr(doc.attr(i),type,componentType,{normalized,min,max});
  }
  for(const original of nodes){
   const n=structuredClone(original);
   if(!lookup.has(n.mesh)){
    const m=structuredClone(doc.g.meshes[n.mesh]);
    for(const q of m.primitives){
     q.indices=take(q.indices);
     for(const k in q.attributes)q.attributes[k]=take(q.attributes[k]);
    }
    lookup.set(n.mesh,g.meshes.push(m)-1);
   }
   n.mesh=lookup.get(n.mesh);
   if(proxy){
    n.extras.sourceNode=n.name;n.name+='_far';
    g.scenes[1].nodes.push(g.nodes.push(n)-1);
   }else node(n);
  }
 }
 append(near,near.g.nodes);
 append(src,src.g.nodes.slice(rec.platform_placements));
 // Separate non-default scene supplies the distant replacements only.
 g.scenes.push({name:'Distance reliefs',nodes:[]});append(far,far.g.nodes,true);
 const file='web-k2-'+h.toLowerCase()+'.glb',bhumis=h==='H3'?9:7;
 const info=save('viewer/generated/revised-k2/'+file);
 const sum=s=>s.nodes.reduce((v,i)=>v+g.accessors[g.meshes[g.nodes[i].mesh].primitives[0].indices].count/3,0);
 info.triangles=sum(g.scenes[0]);info.placements=g.scenes[0].nodes.length;
 info.distantTriangles=info.triangles+sum(g.scenes[1])-sum({nodes:g.scenes[0].nodes.filter(i=>g.nodes[i].extras?.relief)});
 models.push({id:'revised-k2-'+h.toLowerCase(),file,label:h+' · '+(bhumis===7?'Seven':'Nine')+' bhūmis',bhumis,targetHeightM:+rec.summit_m.toFixed(3),archiveSha256:rec.sha256,...info});
 console.log(h,info);
}
fs.writeFileSync('docs/revised-k2/manifest.json',JSON.stringify({tag:'revised-k2',status:'Conjectural reconstruction',units:'m',stairSpanM:71.5,walkM:2,pithaM:4.1,pavingM:6.1,sillRiseM:.2625,source24Y:audit.source_24Y,models},null,2)+'\n');
