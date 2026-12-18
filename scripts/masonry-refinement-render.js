import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage } from '/scene.js';
import { placeSun } from '/stone-lighting.js';
import { createStoneLibrary } from '/stone-materials.js';

const canvas = document.querySelector('canvas');
const gl = canvas.getContext('webgl2',{alpha:true, antialias:true, depth:true});
const query = gl.getExtension('EXT_disjoint_timer_query_webgl2');
const debug = gl.getExtension('WEBGL_debug_renderer_info');
const adapter = debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const fetchAsset = name => '/refinement-assets?name='+encodeURIComponent(name);
const asset = name => loader.loadAsync(fetchAsset(name)).then(result=>result.scene);
const setup = await fetch(fetchAsset('config')).then(response=>response.json());
const mode = new URLSearchParams(location.search);
const isolated = mode.has('joints');
const complete = mode.has('complete');
const wall = mode.has('wall');
const width = canvas.clientWidth;
const height = canvas.clientHeight;
const aspect = width/height;

const bound = new Map(), allocations = new Map();
const bind = gl.bindBuffer.bind(gl), allocate = gl.bufferData.bind(gl), release = gl.deleteBuffer.bind(gl);
gl.bindBuffer = (type,resource) => { bound.set(type,resource); bind(type,resource); };
gl.bufferData = (type,data,...rest) => {
  const resource = bound.get(type);
  if (resource) allocations.set(resource,typeof data === 'number' ? data : (data?.byteLength ?? 0));
  allocate(type,data,...rest);
};
gl.deleteBuffer = resource => { allocations.delete(resource); release(resource); };
const bytes = () => [...allocations.values()].reduce((sum,n)=>sum+n,0);

async function measure(draw,count) {
  const queries = [], finishMs = [];
  const submitMs = [];
  for (let frame=0;frame<count;frame++) {
    const token = query && gl.createQuery();
    let submittedAt;
    await draw(() => {
      submittedAt = performance.now();
      if (token) gl.beginQuery(query.TIME_ELAPSED_EXT,token);
    }, () => {
      if (token) gl.endQuery(query.TIME_ELAPSED_EXT);
      submitMs.push(performance.now()-submittedAt);
    });
    gl.finish();
    finishMs.push(performance.now()-submittedAt);
    if (token) queries.push(token);
  }
  const gpuMs = [];
  for (let tries=0;queries.length && tries<60;tries++) {
    await new Promise(requestAnimationFrame);
    if (gl.getParameter(query.GPU_DISJOINT_EXT)) break;
    while (queries.length && gl.getQueryParameter(queries[0],gl.QUERY_RESULT_AVAILABLE)) {
      const token = queries.shift();
      gpuMs.push(gl.getQueryParameter(token,gl.QUERY_RESULT)/1e6);
      gl.deleteQuery(token);
    }
  }
  for (const token of queries) gl.deleteQuery(token);
  return {gpuMs,submitMs,finishMs};
}

const stone = '#b99674';
if (isolated) {
  const renderer = new THREE.WebGLRenderer({canvas,context:gl,antialias:true});
  renderer.setSize(width,height,false);
  const library = createStoneLibrary(renderer,{preferCompressed:true,useEnvironment:true});
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#f6f1e7');
  const sun = new THREE.DirectionalLight('#fff0de');
  const sky = new THREE.HemisphereLight('#ebf2ff','#ab9276');
  sun.shadow.mapSize.setScalar(4096);
  sun.shadow.normalBias = .00006;
  sun.shadow.bias = -.000018;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  scene.add(sun,sky,sun.target);
  const clay = new THREE.MeshStandardMaterial({color:stone,roughness:.91,flatShading:true});
  const camera = new THREE.PerspectiveCamera(30,aspect,.04,40);
  const fixtures = new Map();
  const faceMapped = new Map();
  function fixedMapping(surface) {
    const standard = surface.flat;
    if (!faceMapped.has(standard)) {
      const diagnostic = standard.clone();
      diagnostic.customProgramCacheKey = () => standard.customProgramCacheKey()+'/masonry-axis-check';
      diagnostic.onBeforeCompile = (shader, engine) => {
        standard.onBeforeCompile(shader, engine);
        shader.fragmentShader = shader.fragmentShader.replace(
          'vec3 blend = pow(abs(stoneNormal), vec3(5.0));',
          'vec3 blend = vec3(0.0, 0.0, 1.0);'
        );
      };
      faceMapped.set(standard,diagnostic);
    }
    return faceMapped.get(standard);
  }
  let previous;
  window.captureMasonry = async ({panel,variant,material,lighting,diagnostic}) => {
    if (previous) scene.remove(previous);
    const filename = setup.panels[panel].derivatives[variant].file;
    if (!fixtures.has(filename)) {
      const root = await asset(filename);
      root.traverse(mesh=> { if(mesh.isMesh) mesh.material.dispose(); });
      fixtures.set(filename,root);
    }
    const root = fixtures.get(filename);
    const surface = material==='clay' ? undefined : await library.get(material);
    const shadows = diagnostic === 'self-shadow';
    root.traverse(mesh => {
      if (!mesh.isMesh) return;
      mesh.material = diagnostic==='fixed-map' && surface ? fixedMapping(surface) : surface?.flat ?? clay;
      mesh.castShadow = mesh.receiveShadow = shadows;
    });
    scene.add(root);
    previous = root;
    const bounds = new THREE.Box3().setFromObject(root);
    const target = bounds.getCenter(new THREE.Vector3());
    const size = bounds.getSize(new THREE.Vector3());
    const span = Math.max(size.y+.19,size.x/aspect*1.10);
    camera.position.copy(target).addScaledVector(new THREE.Vector3(.26,.10,1).normalize(),
      span/2/Math.tan(THREE.MathUtils.degToRad(15)));
    camera.lookAt(target);
    const rake = lighting === 'rake';
    placeSun(sun,bounds,rake ? 63 : -29,rake ? 17 : 46);
    // A tight local frustum resolves the sub-centimetre groove for the diagnostic.
    sun.shadow.normalBias = .00006;
    sun.intensity = diagnostic === 'sky-only' ? 0 : rake ? 2.75 : 1.10;
    sky.intensity = rake ? .73 : 1.22;
    scene.environment = surface?.environment ?? null;
    scene.environmentIntensity = (surface?.sky ?? 1)*(rake ? .70 : .92);
    scene.environmentRotation.y = .56;
    renderer.toneMapping = surface ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping;
    renderer.shadowMap.enabled = sun.castShadow = shadows;
    renderer.render(scene,camera);
    renderer.render(scene,camera);
    return {triangles:renderer.info.render.triangles,calls:renderer.info.render.calls,adapter};
  };
} else {
  let pending, benchmark;
  const stage = createStage(canvas, (_camera,info) => {
    if (pending) {
      const finish = pending;
      pending = null;
      finish({calls:info.calls,triangles:info.triangles,bufferBytes:bytes(),adapter});
    }
  },{profileFrame(draw) {
    benchmark?.[0]();
    draw();
    benchmark?.[1]();
  }});
  const full = complete || wall ? null : await asset('context.glb');
  const assets = new Map();
  const useAsset = name => {
    if (!assets.has(name)) assets.set(name,asset(name));
    return assets.get(name);
  };
  async function baseDraws(file) {
    const model = await useAsset(file);
    const draws = new Map();
    model.traverse(mesh => {
      if (mesh.isMesh) draws.set(mesh.name.replace('masonry_','access_base_'),mesh.geometry);
    });
    return draws;
  }
  const trialDraws = complete || wall ? null : await baseDraws('h1-southeast-base-v6-4.glb');
  function applyBaseDraws(root, changed, profileNormals) {
    let replaced=0;
    root.traverse(node=>{
      if (!changed.has(node.name)) return;
      node.geometry=changed.get(node.name);
      if (profileNormals) {
        node.material=node.material.clone();
        node.material.flatShading=false;
      }
      replaced++;
    });
    if (replaced!==9 || changed.size!==9) throw new Error('Retained H1 base replacements: '+replaced+' of '+changed.size+' templates.');
  }
  let last;
  let bounds;
  const poses = {
    ground: { eye:[44,8,47], focus:[10.6,4.9,13.3] },
    full: { eye:[109,68,126], focus:[0,39,0] },
    quadrant: { eye:[39,21,43], focus:[12,3.85,13] },
    corner: { eye:[19,3.5,27.2], focus:[12.1,2.55,19.6] },
    opposite: { eye:[-44,8,-47], focus:[-10.6,4.9,-13.3] },
  };
  function frame(steps) {
    return new Promise(resolve=>{
      pending=resolve;
      steps?.();
      stage.invalidate();
    });
  }
  function setPose(view) {
    const {eye,focus,orthographic} = wall ? setup.views[view].pose : poses[view];
    stage.setOrthographic(false);
    if (wall && setup.views[view].pose.closeUp) {
      stage.controls.minDistance = .01;
      stage.controls.object.near = .001;
      stage.controls.object.updateProjectionMatrix();
    }
    stage.controls.target.fromArray(focus);
    stage.controls.object.position.fromArray(eye);
    stage.controls.update();
    if (orthographic) stage.setOrthographic(true);
  }
  window.captureMasonry = async ({h,variant,material,lighting,view,testFrames,profileNormals}) => {
    const crop = view==='quadrant';
    const selectedWallFile = wall ? setup.views[view].files[variant] : undefined;
    const selection = [h,variant,crop,profileNormals,selectedWallFile].join('/');
    if (last !== selection) {
      // Keep only the current hypothesis/representation resident during this
      // measurement. Repeated materials and camera views share its geometry.
      for (const name of assets.keys()) if (name.startsWith('v10.9e-') || name.startsWith('web-v11.0c-') || wall) assets.delete(name);
      const root = wall ? (await useAsset(selectedWallFile)).clone(true)
        : complete ? (await useAsset((variant==='jointed'?'web-v11.0c-':'v10.9e-')+h+'.glb')).clone(true)
        : crop ? await asset('quadrant-only-'+variant+'.glb') : full.clone(true);
      if (complete && profileNormals) applyBaseDraws(root,await baseDraws('display-'+variant+'.glb'),true);
      if (!complete && !wall && !crop && variant==='jointed') applyBaseDraws(root,trialDraws,false);
      bounds = stage.setModel(root,true).bounds;
      stage.setStone(true);
      last = selection;
    }
    await stage.setSurface(material);
    const rake = lighting==='rake';
    await frame(()=> {
      stage.setLighting(rake ? 'oblique' : 'diffuse',rake ? 64 : -27,rake ? 18 : 48,
        {shadows:false,ambientOcclusion:false});
      setPose(view);
    });
    for(let warm=0;warm<(testFrames?5:0);warm++) await frame();
    const performance = testFrames ? await measure(async(before,after) => {
      benchmark=[before,after];
      await frame();
      benchmark=undefined;
    },testFrames) : null;
    return {...await frame(),performance,bounds:[bounds.min.toArray(),bounds.max.toArray()]};
  };
}
