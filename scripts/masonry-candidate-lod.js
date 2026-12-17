import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {createStage,disposeScene} from '/scene.js';
import {certifiedBytes,createAdaptiveLOD} from '/adaptive-lod.js';

const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const request=name=>'/refinement-assets?name='+encodeURIComponent(name);
const catalogue=await fetch(request('lod-catalogue')).then(response=>response.json());
let mode, draws, loadCount=0, selection;
const lod=createAdaptiveLOD({
  invalidate:()=>stage.invalidate(),
  report:value=>{mode=value;},
  resetControl(){},
  async load(spec,signal) {
    loadCount++;
    const [mapping,pack]=await Promise.all([
      certifiedBytes(request(spec.id+'.json'),spec.manifestSHA256,signal),
      certifiedBytes(request(spec.id+'.glb'),spec.packSHA256,signal),
    ]);
    const known=JSON.parse(new TextDecoder().decode(mapping));
    if(known.approvedSHA256!==spec.approvedSHA256) throw new Error('Mixed source association');
    const templates=new Map(known.meshes.map(row=>[row.id,row.names]));
    const proxies=new Map(),geometries=new Set();
    const {scene}=await loader.parseAsync(pack,'');
    try {
      scene.traverse(mesh=>{
        if(!mesh.isMesh) return;
        const set=templates.get(mesh.name);
        if(!set) throw new Error('Unexpected mapping patch');
        for(const name of set) proxies.set(name,mesh.geometry);
        templates.delete(mesh.name);
        geometries.add(mesh.geometry);
        mesh.material?.dispose();
      });
      if(templates.size||signal.aborted) throw new Error('Incomplete mapping');
      return {proxies,geometries};
    } catch(err) {
      disposeScene(scene);
      throw err;
    }
  },
});
const stage=createStage(document.querySelector('canvas'),(_camera,render,section)=>{
  draws={triangles:render.triangles,calls:render.calls,section:Boolean(section)};
},{geometryLOD:lod});
const settle=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));

window.inspectMasonryLOD=async({id,section=false,comparison=false,enabled=true})=>{
  const spec=catalogue[id];
  if(selection!==id) {
    const bytes=await certifiedBytes(request(id+'-source'),spec.approvedSHA256);
    const gltf=await loader.parseAsync(bytes,'');
    gltf.scene.traverse(mesh=>{
      const index=gltf.parser.associations.get(mesh)?.nodes;
      if(index!==undefined) mesh.userData.studyNodeName=gltf.parser.json.nodes[index].name;
    });
    stage.setModel(gltf.scene,true,spec);
    selection=id;
    loadCount=0;
  }
  lod.setEnabled(enabled);
  stage.setComparison(comparison?96.29:0);
  stage.setSection(section?'x':null,5.,false);
  if(!comparison) {
    stage.setOrthographic(false);
    stage.controls.target.set(0,43,0);
    stage.controls.object.position.set(305,185,435);
    stage.controls.update();
  }
  stage.invalidate();
  await settle();
  for(let n=0;n<300&&mode==='loading';n++) await settle();
  return {id,mode,loadCount,...draws,sourceSHA256:spec.approvedSHA256};
};
