import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createStoneLibrary } from '/stone-materials.js';

const url = file => '/masonry-study?file='+encodeURIComponent(file);
const {panels} = await (await fetch(url('masonry-geometry-audit.json'))).json();
const loader = new GLTFLoader();
const renderer = new THREE.WebGLRenderer({canvas:document.querySelector('canvas'),antialias:true,preserveDrawingBuffer:true});
renderer.setSize(752,525,false);
renderer.setPixelRatio(1);
const gl = renderer.getContext();
const timer = gl.getExtension('EXT_disjoint_timer_query_webgl2');
const debug = gl.getExtension('WEBGL_debug_renderer_info');
const adapter = debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
const library = createStoneLibrary(renderer,{preferCompressed:true,useEnvironment:true});
const scene = new THREE.Scene();
scene.background = new THREE.Color('#f6f1e7');
const key = new THREE.DirectionalLight('#fff0e2',2.65);
key.position.set(-3.6,4.5,2.4);
const fill = new THREE.HemisphereLight('#fff5e6','#a68e76',1.0);
scene.add(key,fill);
const camera = new THREE.OrthographicCamera(-2,2,2,-2,.05,100);
const measureBindings = new Map();
const measureSizes = new Map();
let residentBufferBytes=0;

const glBind=gl.bindBuffer.bind(gl);
gl.bindBuffer=(target,buffer)=>{
  measureBindings.set(target,buffer);
  glBind(target,buffer);
};
const glAllocate=gl.bufferData.bind(gl);
gl.bufferData=(target,data,...options)=>{
  const bound=measureBindings.get(target);
  if (bound) {
    const size=typeof data==='number' ? data : (data?.byteLength ?? 0);
    residentBufferBytes+=size-(measureSizes.get(bound) ?? 0);
    measureSizes.set(bound,size);
  }
  glAllocate(target,data,...options);
};
const glRelease=gl.deleteBuffer.bind(gl);
gl.deleteBuffer=buffer=>{
  residentBufferBytes-=measureSizes.get(buffer) ?? 0;
  measureSizes.delete(buffer);
  glRelease(buffer);
};

function seamSegments(panel) {
  const rows=panel.course_block_bounds_local_m;
  const [xmin,xmax]=[rows[0][2][0],rows[0][2].at(-1)];
  const segments=[],margins=[];
  for(const [index,[bottom,top,edges]] of rows.entries()){
    for(const x of edges.slice(1,-1)) {
      segments.push(new THREE.Vector4(x,bottom,x,top));
      margins.push(panel.tested_joint_dimensions_m.shader_head_width/2);
    }
    if(index) {
      segments.push(new THREE.Vector4(xmin+.022,bottom,xmax-.022,bottom));
      margins.push(panel.tested_joint_dimensions_m.shader_bed_width/2);
    }
  }
  return {segments,margins};
}

function withJoints(material,panel) {
  const copy=material.clone();
  const {segments,margins}=seamSegments(panel);
  copy.customProgramCacheKey=()=>material.customProgramCacheKey()+'|study-joints-'+segments.length;
  copy.onBeforeCompile=(shader,engine)=>{
    material.onBeforeCompile(shader,engine);
    shader.uniforms.jointSegment={value:segments};
    shader.uniforms.jointHalfWidth={value:margins};
    shader.vertexShader=shader.vertexShader
      .replace('#include <common>','#include <common>\nvarying vec2 studyMasonryPoint;')
      .replace('#include <begin_vertex>','#include <begin_vertex>\nstudyMasonryPoint = (modelMatrix * vec4(transformed, 1.0)).xy;');
    shader.fragmentShader=shader.fragmentShader.replace('#include <common>', '#include <common>\n'+JOINT_FIELDS
      .replaceAll('SEGMENT_COUNT',String(segments.length)).replace('LOOP_LIMIT',String(segments.length)));
    shader.fragmentShader=shader.fragmentShader.replace('#include <roughnessmap_fragment>',
      '#include <roughnessmap_fragment>\n'+JOINT_COLOUR);
    shader.fragmentShader=shader.fragmentShader.replace('#include <clearcoat_normal_fragment_begin>',
      JOINT_NORMAL+'\n#include <clearcoat_normal_fragment_begin>');
  };
  return copy;
}

const JOINT_FIELDS = String.raw`
  varying vec2 studyMasonryPoint;
  uniform vec4 jointSegment[SEGMENT_COUNT];
  uniform float jointHalfWidth[SEGMENT_COUNT];
  vec2 closestStudyJoint(vec2 pt) {
    vec2 nearest = vec2(9.0);
    for(int j=0;j<LOOP_LIMIT;j++) {
      vec2 start = jointSegment[j].xy;
      vec2 edge = jointSegment[j].zw - start;
      vec2 away = (pt - (start + edge * clamp(dot(pt-start,edge)/dot(edge,edge),0.0,1.0))) / jointHalfWidth[j];
      if(dot(away,away) < dot(nearest,nearest)) nearest = away;
    }
    return nearest;
  }`;
const JOINT_COLOUR = String.raw`
  vec2 jointOffset=closestStudyJoint(studyMasonryPoint);
  float jointD=length(jointOffset);
  float jointInk=1.0-smoothstep(.20,1.22,jointD);
  diffuseColor.rgb *= 1.0 - .42*jointInk;
  roughnessFactor = clamp(roughnessFactor + .09*jointInk,0.0,1.0);
`;
const JOINT_NORMAL = String.raw`
  vec2 jointSlope=jointOffset/max(jointD,.0001);
  float jointShoulder=(1.0-smoothstep(.33,1.38,jointD));
  normal=normalize(normal + mat3(viewMatrix)*vec3(jointSlope*.20*jointShoulder,0.));
`;

function setCamera(panelKey,bounds,turn=0) {
  const size=bounds.getSize(new THREE.Vector3());
  const target=bounds.getCenter(new THREE.Vector3());
  const half=Math.max((size.y + .27)*.55, size.x/(752/525)*.60);
  const w=half*752/525;
  camera.left=-w;
  camera.right=w;
  camera.top=half;
  camera.bottom=-half;
  camera.position.copy(target).add(new THREE.Vector3((panelKey==='jagati' ? .37 : .50)+turn,.16,1).normalize().multiplyScalar(9));
  camera.lookAt(target);
  camera.updateProjectionMatrix();
}

function uniqueBufferBytes(meshes) {
  const buffers=new Set();
  for(const mesh of meshes) {
    for(const attr of [mesh.geometry.index,...Object.values(mesh.geometry.attributes)]) {
      const arr=attr?.isInterleavedBufferAttribute ? attr.data.array : attr?.array;
      if(arr) buffers.add(arr);
    }
  }
  return [...buffers].reduce((sum,array)=>sum+array.byteLength,0);
}

async function timeSamples(panel,bounds) {
  const query=[];
  const finishMs=[];
  for(let sample=0;sample<20;sample++){
    setCamera(panel,bounds,.018*Math.sin(sample*.45));
    const id=timer ? gl.createQuery() : null;
    if(id) gl.beginQuery(timer.TIME_ELAPSED_EXT,id);
    const start=performance.now();
    renderer.render(scene,camera);
    if(id) gl.endQuery(timer.TIME_ELAPSED_EXT);
    gl.finish();
    finishMs.push(performance.now()-start);
    if(id) query.push(id);
  }
  const gpuMs=[];
  for(let tries=0;query.length&&tries<30;tries++){
    await new Promise(requestAnimationFrame);
    if(gl.getParameter(timer.GPU_DISJOINT_EXT)) break;
    for(let i=query.length-1;i>=0;i--){
      const id=query[i];
      if(gl.getQueryParameter(id,gl.QUERY_RESULT_AVAILABLE)){
        gpuMs.push(gl.getQueryParameter(id,gl.QUERY_RESULT)/1e6);
        gl.deleteQuery(id);
        query.splice(i,1);
      }
    }
  }
  for(const id of query) gl.deleteQuery(id);
  return {finishMs,gpuMs};
}

let current;
window.runMasonry=async({panel,mode,material})=>{
  if(current) {
    scene.remove(current.scene);
    for(const mesh of current.meshes) mesh.geometry.dispose();
    for(const mat of current.privateMaterials) mat.dispose();
  }
  const plate=panels[panel];
  const {scene:model}=await loader.loadAsync(url(plate.derivatives[mode].file));
  const stone=material==='clay' ? null : await library.get(material);
  const clay=new THREE.MeshStandardMaterial({color:'#ae8968',roughness:.87,flatShading:true});
  const base=stone?.flat ?? clay;
  const bed=base.clone();
  bed.onBeforeCompile=base.onBeforeCompile;
  bed.customProgramCacheKey=base.customProgramCacheKey;
  bed.color.multiplyScalar(.72);
  const use=mode==='shader' ? withJoints(base,plate) : base;
  const meshes=[];
  model.traverse(node=>{
    if(!node.isMesh) return;
    node.material.dispose();
    node.material=node.name.includes('recessed_bed') ? bed : use;
    meshes.push(node);
  });
  scene.environment=stone?.environment ?? null;
  scene.environmentRotation.y=.56;
  scene.environmentIntensity=stone?.sky ?? 1;
  renderer.toneMapping=stone ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping;
  scene.add(model);
  current={scene:model,meshes,privateMaterials:[clay,bed,...(mode==='shader'?[use]:[])]};
  const bounds=new THREE.Box3().setFromObject(model);
  setCamera(panel,bounds);
  // Warm the chosen pipeline before timing steady-state draws of the isolated face.
  for(let i=0;i<5;i++) renderer.render(scene,camera);
  gl.finish();
  const timings=await timeSamples(panel,bounds);
  setCamera(panel,bounds);
  renderer.render(scene,camera);
  return {
    ...timings, adapter, drawCalls:renderer.info.render.calls, triangles:renderer.info.render.triangles,
    residentBufferBytes, attributeArrayBytes:uniqueBufferBytes(meshes),
    sharedRendererTextures:renderer.info.memory.textures,
  };
};
