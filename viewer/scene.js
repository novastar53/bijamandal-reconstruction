import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { layerOf } from './architecture.js';

const fov = 36;
const perspectiveSlope = Math.tan(THREE.MathUtils.degToRad(fov / 2));
const stone = new THREE.Color('#b99674');
const presets = {
  orbit: [0.56, 0.27, 1],
  front: [0, 0, 1],
  side: [1, 0, 0],
  top: [0, 1, 0.0001],
  entrance: [0, 0.06, 1],
};

export function disposeScene(root) {
  const geometries = new Set();
  const materials = new Set();
  const textures = new Set();
  root.traverse((object) => {
    if (object.geometry) geometries.add(object.geometry);
    for (const material of [object.material].flat().filter(Boolean)) {
      materials.add(material);
      for (const value of Object.values(material)) if (value?.isTexture) textures.add(value);
    }
    if (object.isInstancedMesh) object.dispose();
  });
  for (const resource of [...geometries, ...materials, ...textures]) resource.dispose();
}

function architectureGroups(source) {
  const root = new THREE.Group();
  const groups = new Map();
  const repeats = new Map();
  source.updateMatrixWorld(true);
  source.traverseVisible((mesh) => {
    if (!mesh.isMesh && !mesh.isLine && !mesh.isPoints) return;
    const key = layerOf(mesh.name);
    if (!groups.has(key)) {
      const group = new THREE.Group();
      group.name = key;
      groups.set(key, group);
      root.add(group);
    }
    const group = groups.get(key);
    if (mesh.isInstancedMesh) {
      const copy = mesh.clone(false);
      copy.matrix.copy(mesh.matrixWorld);
      copy.matrixAutoUpdate = false;
      group.add(copy);
      return;
    }
    const id = [key, mesh.geometry.id, mesh.material.id].join('/');
    const batchable = mesh.isMesh && mesh.matrixWorld.determinant() > 0 && !mesh.isSkinnedMesh &&
      !mesh.morphTargetInfluences && !Array.isArray(mesh.material);
    if (batchable && repeats.has(id)) {
      repeats.get(id).matrices.push(mesh.matrixWorld.clone());
    } else if (batchable) {
      repeats.set(id, { group, mesh, matrices: [mesh.matrixWorld.clone()] });
    } else {
      const copy = mesh.clone(false);
      copy.matrix.copy(mesh.matrixWorld);
      copy.matrixAutoUpdate = false;
      group.add(copy);
    }
  });
  for (const { group, mesh, matrices } of repeats.values()) {
    if (matrices.length === 1) {
      const copy = mesh.clone(false);
      copy.matrix.copy(matrices[0]);
      copy.matrixAutoUpdate = false;
      group.add(copy);
    } else {
      const instances = new THREE.InstancedMesh(mesh.geometry, mesh.material, matrices.length);
      matrices.forEach((matrix, index) => instances.setMatrixAt(index, matrix));
      instances.computeBoundingSphere();
      group.add(instances);
    }
  }
  return { root, groups };
}

export function createStage(canvas, onFrame) {
  const renderer = new THREE.WebGLRenderer({
    canvas, alpha: true, antialias: true, logarithmicDepthBuffer: true,
  });
  renderer.localClippingEnabled = true;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  const scene = new THREE.Scene();
  const perspective = new THREE.PerspectiveCamera(fov, 1, 0.05, 1000);
  const orthographic = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.05, 1000);
  let camera = perspective;
  const controls = new OrbitControls(camera, canvas);
  controls.screenSpacePanning = true;
  controls.autoRotateSpeed = 0.65;
  controls.touches.ONE = THREE.TOUCH.ROTATE;
  controls.touches.TWO = THREE.TOUCH.DOLLY_PAN;
  const sunlight = new THREE.DirectionalLight('#fff0de', 2.05);
  sunlight.position.set(-1, 2, 1.2);
  const fill = new THREE.DirectionalLight('#daebff', 0.65);
  fill.position.set(2, 1, -1.3);
  scene.add(sunlight, fill, new THREE.HemisphereLight('#fff5e7', '#8c7764', 2.1),
    new THREE.AmbientLight('#fff1e4', 0.7));

  let model;
  let bounds;
  let radius;
  let frame = null;
  let aspect = 1;
  let orthoHalfHeight = 1;
  let comparisonHeight = 0;
  let originalMaterials = new Map();
  const clippingPlane = new THREE.Plane();
  let clipping = false;
  let useStone = false;

  function resize() {
    const { clientWidth, clientHeight } = canvas;
    if (!clientWidth || !clientHeight) return;
    aspect = clientWidth / clientHeight;
    renderer.setSize(clientWidth, clientHeight, false);
    updateProjection();
    invalidate();
  }

  function updateProjection() {
    perspective.aspect = aspect;
    perspective.updateProjectionMatrix();
    const halfHeight = comparisonHeight ? Math.max(comparisonHeight * 0.57, 32 / aspect) : orthoHalfHeight;
    orthographic.left = -halfHeight * aspect;
    orthographic.right = halfHeight * aspect;
    orthographic.top = halfHeight;
    orthographic.bottom = -halfHeight;
    orthographic.updateProjectionMatrix();
  }

  function invalidate() {
    if (frame !== null) return;
    frame = requestAnimationFrame(() => {
      if (model && controls.autoRotate) controls.update();
      renderer.render(scene, camera);
      if (model) onFrame(camera, renderer.info.render, clipping ? clippingPlane : null);
      frame = null;
      if (model && controls.autoRotate) invalidate();
    });
  }

  function setView(name, reverse = false) {
    if (!bounds) return;
    const target = bounds.getCenter(new THREE.Vector3());
    const size = bounds.getSize(new THREE.Vector3());
    if (comparisonHeight) target.y = bounds.min.y + comparisonHeight / 2;
    if (name === 'entrance') {
      target.y = bounds.min.y + size.y * 0.19;
      target.z = bounds.min.z + size.z * 0.81;
    }
    const framing = name === 'entrance' ? radius * 0.32 : radius;
    const widthFactor = name === 'entrance' ? 1 : 0.75;
    const distance = framing / (perspectiveSlope * Math.min(aspect / widthFactor, 1));
    camera.position.copy(target).add(new THREE.Vector3(...presets[name]).normalize()
      .multiplyScalar(reverse ? -distance : distance));
    controls.target.copy(target);
    orthoHalfHeight = distance * perspectiveSlope;
    orthographic.zoom = 1;
    updateProjection();
    controls.update();
    invalidate();
  }

  function updateMaterials() {
    for (const [material, original] of originalMaterials) {
      material.clippingPlanes = clipping ? [clippingPlane] : [];
      material.side = clipping ? THREE.DoubleSide : original.side;
      if (material.color) material.color.copy(useStone ? stone : original.color);
      material.vertexColors = !useStone && original.vertexColors;
      material.needsUpdate = true;
    }
    invalidate();
  }

  function setModel(source, canonical) {
    const next = architectureGroups(source);
    const nextBounds = new THREE.Box3().setFromObject(next.root);
    if (nextBounds.isEmpty() || !Number.isFinite(nextBounds.getSize(new THREE.Vector3()).length())) {
      disposeScene(next.root);
      throw new Error('This GLB contains no visible geometry.');
    }
    if (model) {
      scene.remove(model.root);
      disposeScene(model.root);
    }
    model = next;
    scene.add(model.root);
    bounds = nextBounds;
    radius = bounds.getBoundingSphere(new THREE.Sphere()).radius || 1;
    perspective.near = orthographic.near = radius * 0.005;
    perspective.far = orthographic.far = radius * 40;
    controls.minDistance = radius * 0.035;
    controls.maxDistance = radius * 12;
    controls.minZoom = 0.08;
    controls.maxZoom = 24;
    originalMaterials = new Map();
    model.root.traverse((mesh) => {
      for (const material of [mesh.material].flat().filter(Boolean)) {
        if (!originalMaterials.has(material)) {
          originalMaterials.set(material, {
            color: material.color?.clone(),
            side: canonical ? THREE.DoubleSide : material.side,
            vertexColors: material.vertexColors,
          });
        }
      }
    });
    updateMaterials();
    setView('orbit');
    return { bounds, keys: [...model.groups.keys()] };
  }

  function setOrthographic(enabled) {
    if (!bounds || enabled === (camera === orthographic)) return;
    if (enabled) {
      orthographic.position.copy(perspective.position);
      orthoHalfHeight = perspective.position.distanceTo(controls.target) * perspectiveSlope;
      orthographic.zoom = 1;
    } else {
      const direction = perspective.position.subVectors(orthographic.position, controls.target).normalize();
      const distance = orthoHalfHeight / (orthographic.zoom * perspectiveSlope);
      direction.multiplyScalar(distance).add(controls.target);
    }
    camera = enabled ? orthographic : perspective;
    controls.object = camera;
    updateProjection();
    controls.update();
    invalidate();
  }

  controls.addEventListener('change', invalidate);
  new ResizeObserver(resize).observe(canvas);
  resize();

  return {
    controls,
    invalidate,
    setModel,
    setView,
    setOrthographic,
    setComparison(height) {
      comparisonHeight = height;
      controls.enabled = !height;
      if (height) {
        controls.autoRotate = false;
        setOrthographic(true);
        setView('front');
      }
    },
    setLayer(key, visible) {
      model.groups.get(key).visible = visible;
      invalidate();
    },
    setStone(enabled) {
      useStone = enabled;
      updateMaterials();
    },
    setSection(axis, offset, flip) {
      const wasClipping = clipping;
      clipping = Boolean(axis);
      if (clipping) {
        const sign = flip ? -1 : 1;
        clippingPlane.normal.set(0, 0, 0);
        clippingPlane.normal[axis] = sign;
        clippingPlane.constant = -offset * sign;
      }
      if (clipping !== wasClipping) updateMaterials();
      else invalidate();
    },
  };
}
