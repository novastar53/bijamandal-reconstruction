import { Box3, MathUtils, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage } from '../scene.js';
import { bufferTracker, decodedBytes, gpuTimer } from './lod-measurement.js';

const canvas = document.querySelector('canvas');
const tracking = bufferTracker();
const gl = canvas.getContext('webgl2', { alpha:true, antialias:true, depth:true });
if (!gl) throw new Error('WebGL2 required for the LOD study');
tracking.attach(gl);
const timer = gpuTimer(gl);
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const description = { absoluteErrorGuard:1.1, enterProxyPx:.18, leaveProxyPx:.30 };
const directions = { front:[0,0,1], oblique:[.56,.19,1] };
let current = 'original', requested = 'auto', sceneKind = 'original';
let initialBounds;
let row;
let pose;
let canvasState;
let previousMs = NaN;
let last;
let pending;
let measured;
let trace;
let swaps;
let originalGeometry;
let proxyGeometries;
let worldError = 0;
let manifest;
let rootCount;
let transition;
let coverage;

function corners(bounds) {
  const {min,max}=bounds;
  return [min.x,max.x].flatMap(x=>[min.y,max.y].flatMap(y=>[min.z,max.z].map(z=>new Vector3(x,y,z))));
}

function projectedError(camera, pixels) {
  const focal = pixels * camera.projectionMatrix.elements[5] / 2;
  if (camera.isOrthographicCamera) return focal*worldError;
  camera.updateMatrixWorld();
  const box = corners(initialBounds).map(point=>point.applyMatrix4(camera.matrixWorldInverse));
  const near = Math.min(...box.map(point=>-point.z))-worldError;
  if (near <= 0) return Infinity;
  const maxRadial = Math.max(...box.map(point=>Math.hypot(point.x,point.y)))+worldError;
  // Perspective translation also changes image scale for off-axis points.
  return focal*worldError/near*Math.hypot(1,maxRadial/near);
}

function targetMode(error, force) {
  if (force) return 'original';
  if (requested !== 'auto') return requested;
  if (current==='proxy') return error<=description.leaveProxyPx ? 'proxy' : 'original';
  return error<description.enterProxyPx ? 'proxy' : 'original';
}

function prepare(root) {
  swaps = [];
  root.traverse(mesh=>{
    if(!mesh.geometry) return;
    const names = mesh.userData.studySources;
    const candidates = new Set(names.map(name=>proxyGeometries.get(name)));
    if(candidates.size!==1 || candidates.has(undefined)) return;
    const [candidate] = candidates;
    const baseline=mesh.geometry;
    if(!baseline.boundingBox) baseline.computeBoundingBox();
    if(!baseline.boundingSphere) baseline.computeBoundingSphere();
    // The anatomical bounds and the existing instanced culling groups stay fixed.
    candidate.boundingBox=baseline.boundingBox.clone();
    candidate.boundingSphere=baseline.boundingSphere.clone();
    swaps.push({mesh,original:baseline,proxy:candidate});
  });
  const ids = new Set(swaps.flatMap(({mesh})=>mesh.userData.studySources));
  const expected = new Set(manifest.meshes.flatMap(item=>item.names));
  const withheld = [...expected].filter(name=>!ids.has(name));
  if (!ids.size) throw new Error('No proxy geometry matched the retained batches');
  coverage = {
    expectedPlacements:expected.size,
    swappedPlacements:ids.size,
    swappedBatches:swaps.length,
    withheld,
  };
}

function geometryAttributes(geometry) {
  return [geometry.index,...Object.values(geometry.attributes)]
    .filter(Boolean).map(attribute=>attribute.data??attribute);
}

function measureTransition(root, target, draw, shadowDirty) {
  if (swaps === undefined) prepare(root);
  const from=current;
  const previous = new Set(swaps.map(({mesh})=>mesh.geometry));
  const before=tracking.snapshot();
  tracking.resetPeak();
  for (const entry of swaps) entry.mesh.geometry=entry[target];
  current=target;
  shadowDirty();
  draw();
  const simultaneous=tracking.snapshot();
  const active = new Set();
  root.traverse(object=>{if(object.geometry) active.add(object.geometry);});
  const inUse=new Set([...active].flatMap(geometryAttributes));
  let protectedSharedGeometries=0;
  for (const geometry of previous) {
    if (active.has(geometry)) continue;
    if (geometryAttributes(geometry).some(attribute=>inUse.has(attribute))) {
      protectedSharedGeometries++;
    } else geometry.dispose();
  }
  transition = {from,to:target,before,simultaneous,after:tracking.snapshot(),peak:tracking.peak(),
    protectedSharedGeometries};

}

function countBatches(root) {
  const census = [];
  root.traverse(object=>{
    if(!object.geometry) return;
    const item = {
      layer:object.parent.name,
      names:[...object.userData.studySources].sort(),
      count:object.isInstancedMesh ? object.count : 1,
      rendered:0,
    };
    census.push(item);
    object.onBeforeRender=()=>{item.rendered++;};
  });
  return census;
}

const stage = createStage(canvas, (_, rendering, section) => {
  const t=performance.now();
  if(pose && measured) {
    Object.assign(row,{frameMs:t-previousMs,calls:rendering.calls,triangles:rendering.triangles});
    measured.push(row);
  }
  previousMs=t;
  last={calls:rendering.calls,triangles:rendering.triangles, section:Boolean(section), ...canvasState};
  if(pending) {
    pending(last);
    pending=null;
  }
}, { profileFrame(draw,{root,camera,pixels,requiresOriginal,shadowDirty,textures}) {
  row=pose && measured ? {} : null;
  const wrapped=()=>row ? timer.draw(draw,row) : draw();
  const error=initialBounds && proxyGeometries ? projectedError(camera,pixels) : null;
  const mode=sceneKind==='legacy' ? 'legacy' : proxyGeometries ? targetMode(error,requiresOriginal) : 'original';
  canvasState={mode, errorPx:Number.isFinite(error) ? error : null, forced:requiresOriginal,textures, camera:camera.type};
  if(root&&trace?.waiting){
    trace.waiting=false;
    trace.census=countBatches(root);
  }
  if (root&&proxyGeometries&&mode!==current) measureTransition(root,mode,wrapped,shadowDirty);
  else wrapped();
  if (trace?.census) root.traverse(object=>{if(object.geometry)object.onBeforeRender=()=>{};});
}});

async function next(mutator=()=>{}) {
  const frame=new Promise(resolve=>{pending=resolve;});
  mutator();
  stage.invalidate();
  return frame;
}

async function getFile(variant) {
  const response=await fetch('/h3-study-geometry?variant='+encodeURIComponent(variant));
  if(!response.ok) throw Error(response.statusText);
  return response.arrayBuffer();
}

function applyPose(config) {
  const {projection='orthographic', view='front', span=145, center=[0,48,0], bearing=0}=config;
  stage.setOrthographic(projection==='orthographic');
  stage.setView(view==='front' ? 'front' : 'orbit');
  const camera=stage.controls.object;
  const offset=new Vector3(...directions[view]).normalize().applyAxisAngle(new Vector3(0,1,0),bearing);
  stage.controls.target.set(...center);
  const distance=projection==='orthographic' ? 190 : .5*span/Math.tan(MathUtils.degToRad(camera.fov*.5));
  camera.position.copy(stage.controls.target).addScaledVector(offset,distance);
  if (projection==='orthographic') camera.zoom=(camera.top-camera.bottom)/span;
  camera.updateProjectionMatrix();
  stage.controls.update();
}

window.LODStudy = {
  async load(variant='original'){
    sceneKind=variant;
    requested='original';
    const start=performance.now();
    const raw=await getFile(variant);
    const received=performance.now();
    const {scene,parser}=await loader.parseAsync(raw,'');
    originalGeometry=new Set();
    scene.traverse(mesh=>{
      if(!mesh.geometry) return;
      const index=parser.associations.get(mesh)?.nodes;
      if(index!==undefined) mesh.userData.studyNodeName=parser.json.nodes[index].name;
      originalGeometry.add(mesh.geometry);
    });
    const model=stage.setModel(scene,true);
    initialBounds=new Box3().copy(model.bounds);
    rootCount=scene.children.length;
    stage.setStone(true);
    const frame=await next();
    const debug=gl.getExtension('WEBGL_debug_renderer_info');
    return {...frame,requestMs:received-start,firstFrameMs:performance.now()-start,bytes:raw.byteLength,
            bounds:[model.bounds.min.toArray(),model.bounds.max.toArray()],childCount:rootCount, groups:model.keys,
            gpuTimer:timer.supported,renderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)};
  },
  async addProxy(){
    const [raw,m,s] = await Promise.all([getFile('pack'),fetch('/h3-study-geometry?variant=manifest').then(res=>res.json()),
      fetch('/h3-study-geometry?variant=surface').then(res=>res.json())]);
    manifest=m;
    const {scene}=await loader.parseAsync(raw,'');
    worldError=description.absoluteErrorGuard*Math.max(s.full_to_proxy.max_m,s.proxy_to_full.max_m);
    const mapping=new Map(m.meshes.map(item=>[item.id,item.names]));
    proxyGeometries=new Map();
    scene.traverse(mesh=>{
      if(!mesh.isMesh) return;
      const names=mapping.get(mesh.name);
      if(!names) throw Error('Unexpected proxy geometry '+mesh.name);
      for(const name of names) proxyGeometries.set(name,mesh.geometry);
    });
    return { meshCount:new Set(proxyGeometries.values()).size, requestedPackBytes:raw.byteLength,
      originalAndPackDecodedArrayBytes:decodedBytes(new Set([...originalGeometry,...proxyGeometries.values()])),
      originalDecodedArrayBytes:decodedBytes(originalGeometry), worldErrorM:worldError, ...description };
  },
  async capture(config, mode='auto'){
    requested=mode;
    const snapshot=await next(()=>applyPose(config));
    return {...snapshot,memory:tracking.snapshot(),transition,coverage};
  },
  async surface(preset, shadows=false){
    await stage.setSurface(preset);
    stage.setLighting('oblique',37,27,{shadows,ambientOcclusion:false});
    return next();
  },
  async layer(name,enabled){return next(()=>stage.setLayer(name,enabled));},
  async cut(enabled){return next(()=>stage.setSection(enabled?'x':'',0,false));},
  async research(enabled){return next(()=>stage.setComparison(enabled?96.29:0));},
  async census(){
    trace={waiting:true};
    const state=await next(()=>applyPose({projection:'perspective',view:'oblique',span:159}));
    const records=trace.census;
    trace=undefined;
    return {calls:state.calls,batches:records};
  },
  async measure({mode,frames,warm,direction,startAngle}){
    requested=mode;
    pose={projection:'perspective',view:'oblique',span:159};
    for(let index=0;index<warm;index++){
      await next(()=>applyPose({...pose,bearing:startAngle+direction*index*.043}));
    }
    measured=[];
    const oldDisjoint=timer.disjoint;
    for(let index=0;index<frames;index++){
      await next(()=>applyPose({...pose,bearing:startAngle+direction*(index+warm)*.043}));
    }
    const rows=measured;
    measured=null;
    pose=null;
    const unresolved=await timer.drain();
    return { frames:rows, unresolved, disjoint:timer.disjoint-oldDisjoint, memory:tracking.snapshot() };
  },
};
