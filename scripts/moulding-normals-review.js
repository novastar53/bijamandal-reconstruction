import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { createStage, disposeScene } from '/scene.js';
import { certifiedBytes, createAdaptiveLOD, sha256 } from '/adaptive-lod.js';
import catalogue from '/adaptive-lod-catalogue.json';

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const files = new Map();
const request = name => '/normal-review-asset?name=' + encodeURIComponent(name);
async function input(name) {
  if (!files.has(name)) {
    const response = await fetch(request(name));
    if (!response.ok) throw new Error('Cannot load review asset ' + name);
    const buffer = await response.arrayBuffer();
    files.set(name,{buffer, digest:await sha256(buffer)});
  }
  return files.get(name);
}

let mode;
let proxyLoads = 0;
const spec = catalogue['v10.9e-h1'];
const geometryLOD = createAdaptiveLOD({
  async load(settings,signal) {
    proxyLoads++;
    const [manifestBytes,binary] = await Promise.all([
      certifiedBytes(request('proxy-map'),settings.manifestSHA256,signal),
      certifiedBytes(request('proxy-pack'),settings.packSHA256,signal),
    ]);
    const manifest = JSON.parse(new TextDecoder().decode(manifestBytes));
    if (manifest.approvedSHA256 !== settings.approvedSHA256) throw new Error('Proxy source changed');
    const { scene } = await loader.parseAsync(binary,'');
    const mapping = new Map(manifest.meshes.map(row => [row.id,row.names]));
    const proxies = new Map(), geometries = new Set();
    try {
      scene.traverse(mesh => {
        if (!mesh.isMesh) return;
        const names = mapping.get(mesh.name);
        if (!names) throw new Error('Unexpected proxy name ' + mesh.name);
        names.forEach(name => proxies.set(name,mesh.geometry));
        geometries.add(mesh.geometry);
        mapping.delete(mesh.name);
      });
      if (mapping.size || signal.aborted) throw new Error('Incomplete proxy');
      scene.traverse(mesh => mesh.material?.dispose());
      return {proxies,geometries};
    } catch (error) {
      disposeScene(scene);
      throw error;
    }
  },
  invalidate: () => stage.invalidate(),
  report: next => { mode = next; },
  resetControl() {},
});

const canvas = document.querySelector('canvas');
let report;
const stage = createStage(canvas, (camera, render, section) => {
  report = {orthographic:camera.isOrthographicCamera === true,clipping:Boolean(section),
    calls:render.calls,triangles:render.triangles};
}, { geometryLOD });
const poses = {
  ground: {eye:[19.,3.5,27.2],look:[12.1,2.55,19.6]},
  return: {eye:[11.2,5.95,17.4],look:[6.55,4.95,12.65]},
  soffit: {eye:[9.1,4.53,15.85],look:[6.09,5.94,13.55]},
  ledge: {eye:[7.8,7.6,15.4],look:[6.3,5.85,13.7]},
};
const afterDraw = () => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
let selection;
let sourceName;
let appliedDisplay;
let removedCount;
async function attach(display,analysis,adaptive) {
  const useClosedGeometry = analysis || adaptive || display === 'solid';
  const nextSource = adaptive ? 'production' : 'solid';
  const nextDisplay = useClosedGeometry ? null : display;
  const key = [nextSource,nextDisplay].join('/');
  if (selection === key) return;
  sourceName = nextSource;
  appliedDisplay = nextDisplay;
  const reference = await input(sourceName);
  const glb = await loader.parseAsync(reference.buffer,'');
  removedCount = 0;
  if (!useClosedGeometry) {
    const graft = await input(display);
    const { scene } = await loader.parseAsync(graft.buffer,'');
    const all = new Set();
    scene.traverse(mesh => { if (mesh.isMesh) all.add(mesh.name); });
    const drop = [];
    glb.scene.traverse(mesh => { if (mesh.isMesh && all.has(mesh.name)) drop.push(mesh); });
    if (drop.length !== all.size || !drop.length) throw new Error('Display geometry did not match study base nodes');
    for (const mesh of drop) {
      mesh.removeFromParent();
      mesh.geometry.dispose();
      mesh.material.dispose();
    }
    glb.scene.add(scene);
    removedCount = drop.length;
  }
  const distanceSpec = adaptive && reference.digest === spec.approvedSHA256 ? spec : undefined;
  if (adaptive && !distanceSpec) throw new Error('Production H1 is not checksum-approved');
  if (distanceSpec) glb.scene.traverse(mesh => {
    const index = glb.parser.associations.get(mesh)?.nodes;
    if (index !== undefined) mesh.userData.studyNodeName = glb.parser.json.nodes[index].name;
  });
  stage.setModel(glb.scene,true,distanceSpec);
  geometryLOD.setEnabled(adaptive);
  selection = key;
}

window.inspectMouldings = async ({display='bounded', view='ground', material='weathered',
  shadows=false, ambientOcclusion=false, orthographic=false, section=false,
  comparison=false, adaptive=false, far=false}={}) => {
  await attach(display,section||comparison,adaptive);
  await stage.setSurface(material);
  stage.setLighting('oblique',64,18,{shadows,ambientOcclusion});
  stage.setComparison(comparison?82.49:0);
  stage.setSection(section?'x':null,6.3,false);
  if (!comparison) {
    stage.setOrthographic(false);
    const pose = far ? {eye:[305,185,435],look:[0,43,0]} : poses[view];
    stage.controls.object.position.fromArray(pose.eye);
    stage.controls.target.fromArray(pose.look);
    stage.controls.update();
    stage.setOrthographic(orthographic);
  }
  stage.invalidate();
  await afterDraw();
  if (adaptive && far && !section && !comparison) {
    for (let i=0; i<300 && mode==='loading';i++) await afterDraw();
  }
  return {...report,sourceName,sourceSHA256:files.get(sourceName).digest,appliedDisplay,
    displaySHA256:appliedDisplay?files.get(appliedDisplay).digest:null,removedCount,
    mode, proxyLoads, supportsStoneOcclusion:stage.supportsStoneOcclusion,
    maps:stage.getSurfaceInfo().maps.length};
};
