import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const query = new URLSearchParams(location.search);
const dpr = Number(query.get('dpr') ?? 1);
const log = query.get('depth') !== 'linear';
const canvas = document.querySelector('canvas');
const renderer = new THREE.WebGLRenderer({canvas,alpha:false,antialias:true,
  preserveDrawingBuffer:true,logarithmicDepthBuffer:log});
renderer.setPixelRatio(dpr);
renderer.setSize(1070,670);
renderer.setClearColor('#f6f1e7');
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const scene = new THREE.Scene();
const sun = new THREE.DirectionalLight('#fff0de',2.05);
sun.position.set(-1,2,1.2);
const fill = new THREE.DirectionalLight('#daebff',.65);
fill.position.set(2,1,-1.3);
scene.add(sun,fill,new THREE.HemisphereLight('#fff5e7','#8c7764',2.1),
  new THREE.AmbientLight('#fff1e4',.7));
const cached = {};
const material = {
  clay:new THREE.MeshStandardMaterial({color:'#b99674',roughness:.9,flatShading:true,side:THREE.DoubleSide}),
  normals:new THREE.MeshNormalMaterial({flatShading:true,side:THREE.DoubleSide}),
  plain:new THREE.MeshBasicMaterial({color:'#baa48b',side:THREE.DoubleSide}),
  wires:new THREE.MeshBasicMaterial({color:'#322c25',wireframe:true,side:THREE.DoubleSide}),
  ledges:new THREE.ShaderMaterial({
    side:THREE.DoubleSide,
    vertexShader: `varying vec3 p;
      void main() { p = (modelMatrix*vec4(position,1.0)).xyz;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
    fragmentShader: `varying vec3 p;
      void main() { vec3 n=normalize(cross(dFdx(p),dFdy(p)));
        gl_FragColor = abs(n.y)>.95 ? vec4(.75,.45,.29,1.) : vec4(.22,.29,.33,1.); }`,
  }),
};
let current;
function makeCamera(clip,shift) {
  const camera=new THREE.PerspectiveCamera(36,1070/670,clip==='tight' ? .9 : .250,
    clip==='tight' ? 42 : 2000);
  camera.position.set(19+shift,3.5,27.2);
  camera.lookAt(12.1+shift,2.55,19.6);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
  return camera;
}
window.renderMoulding = async ({form,mode,clip,front=false,shift=0, cameraData}) => {
  if (current) scene.remove(current);
  if (!cached[form]) {
    const model = await loader.loadAsync('/moulding-asset?form='+form);
    cached[form] = model.scene;
  }
  current=cached[form];
  const chosen=material[mode];
  chosen.side=front?THREE.FrontSide:THREE.DoubleSide;
  chosen.flatShading=form!=='analytical';
  chosen.needsUpdate=true;
  current.traverse(mesh => {
    if (!mesh.isMesh) return;
    mesh.visible = mesh.name.startsWith('access_base_') || form==='quadrant';
    mesh.material=chosen;
  });
  scene.add(current);
  let camera=makeCamera(clip,shift);
  if(cameraData) {
    renderer.setSize(cameraData.width,cameraData.height);
    camera.matrixWorld.fromArray(cameraData.world);
    camera.matrixWorld.decompose(camera.position,camera.quaternion,camera.scale);
    camera.projectionMatrix.fromArray(cameraData.projection);
  }
  renderer.render(scene,camera);
  return {image:canvas.toDataURL('image/png').split(',')[1],dpr,log,
    calls:renderer.info.render.calls,triangles:renderer.info.render.triangles,
    depthBits:renderer.getContext().getParameter(renderer.getContext().DEPTH_BITS)};
};
