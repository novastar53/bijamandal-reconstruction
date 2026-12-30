import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { entranceDirections, revisedKLayer } from './revised-k.js';
import { layerOf } from './architecture.js';
import { createStoneLibrary } from './stone-materials.js';
import { createStoneOcclusion, daylight, placeSun } from './stone-lighting.js';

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

function architectureGroups(source, study, revisedK, reliefs) {
  const detail = [];
  const root = new THREE.Group();
  const groups = new Map();
  const repeats = new Map();
  function record(batch, names) {
    if (study) batch.userData.studySources = names;
    const proxy = reliefs.get(batch.userData.studyNodeName);
    if (proxy) detail.push({ batch, near: batch.geometry, far: proxy });
  }
  source.updateMatrixWorld(true);
  source.traverseVisible((mesh) => {
    if (!mesh.isMesh && !mesh.isLine && !mesh.isPoints) return;
    const name = study ? mesh.userData.studyNodeName ?? mesh.name : mesh.name;
    const key = revisedK ? revisedKLayer(mesh.userData.studyNodeName) : layerOf(mesh.name);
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
      record(copy, [name]);
      group.add(copy);
      return;
    }
    const id = [key, mesh.geometry.id, mesh.material.id].join('/');
    const batchable = mesh.isMesh && mesh.matrixWorld.determinant() > 0 && !mesh.isSkinnedMesh &&
      !mesh.morphTargetInfluences && !Array.isArray(mesh.material);
    if (batchable && repeats.has(id)) {
      const entry = repeats.get(id);
      entry.matrices.push(mesh.matrixWorld.clone());
      if (study) entry.names.push(name);
    } else if (batchable) {
      repeats.set(id, { group, mesh, matrices: [mesh.matrixWorld.clone()], names: study ? [name] : null });
    } else {
      const copy = mesh.clone(false);
      copy.matrix.copy(mesh.matrixWorld);
      copy.matrixAutoUpdate = false;
      record(copy, [name]);
      group.add(copy);
    }
  });
  for (const { group, mesh, matrices, names } of repeats.values()) {
    if (matrices.length === 1) {
      const copy = mesh.clone(false);
      copy.matrix.copy(matrices[0]);
      copy.matrixAutoUpdate = false;
      record(copy, names);
      group.add(copy);
    } else {
      const instances = new THREE.InstancedMesh(mesh.geometry, mesh.material, matrices.length);
      instances.userData.studyNodeName = mesh.userData.studyNodeName;
      matrices.forEach((matrix, index) => instances.setMatrixAt(index, matrix));
      if (group.name === 'through') {
        // Each of the five blocks has four quarter-turned instances.
        instances.userData.block = Number(mesh.userData.studyNodeName.slice(-1));
      }
      instances.computeBoundingSphere();
      record(instances, names);
      group.add(instances);
    }
  }
  return { root, groups, revisedK, detail, k2: Boolean(reliefs.size) };
}

export function createStage(canvas, onFrame, { preferCompressed = true, profileFrame, geometryLOD, shaderStudy = 'reference' } = {}) {
  const renderer = new THREE.WebGLRenderer({
    canvas, alpha: true, antialias: true, logarithmicDepthBuffer: true,
  });
  renderer.localClippingEnabled = true;
  const nativeRatio = Math.min(window.devicePixelRatio, 1.5);
  let studyRatio = 1;
  renderer.setPixelRatio(nativeRatio);
  const occlusion = createStoneOcclusion(renderer);
  // Filtering the HDR sky requires the same float colour target as occlusion.
  const stoneLibrary = createStoneLibrary(renderer, { preferCompressed, useEnvironment: Boolean(occlusion), shaderStudy });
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
  const ambient = new THREE.AmbientLight('#fff1e4', 0.7);
  const hemisphere = new THREE.HemisphereLight('#fff5e7', '#8c7764', 2.1);
  const stoneSun = new THREE.DirectionalLight('#fff4e4', 2.35);
  stoneSun.shadow.mapSize.setScalar(Math.min(2048, renderer.capabilities.maxTextureSize));
  stoneSun.shadow.radius = 2.4;
  stoneSun.shadow.bias = -.00017;
  renderer.shadowMap.autoUpdate = false;
  const stoneBounce = new THREE.HemisphereLight('#e9f3ff', '#92785e', .86);
  const clayLights = [sunlight, fill, hemisphere, ambient];
  const daylightLights = [stoneSun, stoneBounce];
  scene.add(...clayLights, ...daylightLights, stoneSun.target);
  daylightLights.forEach(light => light.visible = false);

  let model;
  let bounds;
  let radius;
  let frame = null;
  let contextLost = false;
  let aspect = 1;
  let orthoHalfHeight = 1;
  let comparisonHeight = 0;
  let comparisonHalfWidth = 32;
  let originalMaterials = new Map();
  let originalMeshes = new Map();
  const clippingPlane = new THREE.Plane();
  let clipping = false;
  let useStone = false;
  let surface;
  let surfaceRequest = 0;
  let lighting = { profile: 'diffuse', ...daylight.diffuse, shadows: false, ambientOcclusion: false };
  const draw = () => {
    if (surface && lighting.ambientOcclusion && occlusion) occlusion.render(scene, camera);
    else renderer.render(scene, camera);
  };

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
    const halfHeight = comparisonHeight ? Math.max(comparisonHeight * 0.57, comparisonHalfWidth / aspect) : orthoHalfHeight;
    orthographic.left = -halfHeight * aspect;
    orthographic.right = halfHeight * aspect;
    orthographic.top = halfHeight;
    orthographic.bottom = -halfHeight;
    orthographic.updateProjectionMatrix();
  }

  function invalidate() {
    if (frame !== null || contextLost) return;
    frame = requestAnimationFrame(() => {
      if (model && controls.autoRotate) controls.update();
      const frameState = {
        root: model?.root, camera, pixels: canvas.height,
        requiresOriginal: clipping || Boolean(comparisonHeight),
        shadowDirty: updateShadow, textures: renderer.info.memory.textures,
      };
      if (model?.k2) {
        const distance = camera.position.distanceTo(new THREE.Vector3(0, 3, 0));
        const span = camera.isOrthographic ? (camera.top - camera.bottom) / camera.zoom
          : 2 * perspectiveSlope * Math.max(0, distance - 36);
        const far = document.getElementById('k2-auto').checked && !frameState.requiresOriginal &&
          span > (model.distant ? 47 : 55);
        if (model.distant !== far) {
          for (const item of model.detail) item.batch.geometry = far ? item.far : item.near;
          model.distant = far;
          canvas.dataset.relief = far ? 'far' : 'near';
          document.getElementById('k2-status').textContent = far ? 'Distance reliefs' : 'Close reliefs';
          updateShadow();
        }
      }
      if (profileFrame) profileFrame(draw, frameState);
      else if (geometryLOD) geometryLOD.render(draw, frameState);
      else draw();
      if (model) onFrame(camera, renderer.info.render, clipping ? clippingPlane : null, model.groups);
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
    const doorway = model.revisedK && entranceDirections[name];
    if (doorway) target.set(18 * doorway[0], model.k2 ? 10.66 : 9.7, 18 * doorway[1]);
    const direction = doorway ? [doorway[0], 0.023, doorway[1]] : presets[name];
    const framing = doorway ? 6.4 : name === 'entrance' ? radius * 0.32 : radius;
    const widthFactor = doorway ? 0.86 : name === 'entrance' ? 1 : 0.75;
    const distance = framing / (perspectiveSlope * Math.min(aspect / widthFactor, 1));
    camera.position.copy(target).add(new THREE.Vector3(...direction).normalize()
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
      // The vertex-coloured portal GLB inherits the glTF metallic default.
      if (model.revisedK && material.isMeshStandardMaterial) {
        material.metalness = useStone ? 0 : original.metalness;
        material.roughness = useStone ? 0.94 : original.roughness;
      }
      material.vertexColors = !useStone && original.vertexColors;
      material.needsUpdate = true;
    }
    if (surface) {
      for (const material of [surface.flat, surface.smooth]) {
        material.clippingPlanes = clipping ? [clippingPlane] : [];
        material.needsUpdate = true;
      }
    }
    invalidate();
  }

  function applySurface() {
    for (const [mesh, original] of originalMeshes) {
      if (!surface) mesh.material = original;
      else {
        const forOriginal = material => !mesh.geometry.hasAttribute('normal') || material.flatShading
          ? surface.flat : surface.smooth;
        mesh.material = Array.isArray(original) ? original.map(forOriginal) : forOriginal(original);
      }
    }
    scene.environment = surface?.environment ?? null;
    scene.environmentRotation.y = .56;
    clayLights.forEach(light => light.visible = !surface);
    daylightLights.forEach(light => light.visible = Boolean(surface));
    renderer.toneMapping = surface ? THREE.ACESFilmicToneMapping : THREE.NoToneMapping;
    applyLighting();
    updateMaterials();
  }

  function updateShadow() {
    if (stoneSun.castShadow && !lighting.preview) renderer.shadowMap.needsUpdate = true;
  }

  function applyLighting() {
    const shadows = Boolean(surface && lighting.shadows);
    stoneSun.castShadow = renderer.shadowMap.enabled = shadows;
    // Keep the shadow program and map ready while the slider previews direct light.
    if (lighting.preview) renderer.shadowMap.needsUpdate = false;
    stoneSun.shadow.intensity = lighting.preview ? 0 : 1;
    for (const mesh of originalMeshes.keys()) mesh.castShadow = mesh.receiveShadow = shadows;
    if (bounds && surface) placeSun(stoneSun, bounds, lighting.azimuth, lighting.elevation);
    stoneSun.intensity = lighting.intensity;
    stoneBounce.intensity = lighting.bounce * (surface?.sky ?? 1);
    scene.environmentIntensity = lighting.sky * (surface?.sky ?? 1);
    if (!shadows && stoneSun.shadow.map) {
      stoneSun.shadow.map.dispose();
      stoneSun.shadow.map = null;
    }
    if (!surface || !lighting.ambientOcclusion) occlusion?.release();
    updateShadow();
    invalidate();
  }

  function setModel(source, canonical, distanceSpec, revisedK = false, reliefs = new Map()) {
    const next = architectureGroups(source, Boolean(profileFrame || distanceSpec), revisedK, reliefs);
    const nextBounds = new THREE.Box3().setFromObject(next.root);
    if (nextBounds.isEmpty() || !Number.isFinite(nextBounds.getSize(new THREE.Vector3()).length())) {
      disposeScene(next.root);
      throw new Error('This GLB contains no visible geometry.');
    }
    geometryLOD?.setSource(distanceSpec, next.root, nextBounds);
    if (model) {
      for (const {batch, near, far} of model.detail) {
        batch.geometry = near;
        far.dispose();
      }
      scene.remove(model.root);
      for (const [mesh, original] of originalMeshes) mesh.material = original;
      disposeScene(model.root);
    }
    delete canvas.dataset.relief;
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
    originalMeshes = new Map();
    model.root.traverse((mesh) => {
      if (mesh.isMesh && mesh.material) originalMeshes.set(mesh, mesh.material);
      for (const material of [mesh.material].flat().filter(Boolean)) {
        if (!originalMaterials.has(material)) {
          originalMaterials.set(material, {
            color: material.color?.clone(),
            side: canonical ? THREE.DoubleSide : material.side,
            vertexColors: material.vertexColors,
            metalness: material.metalness,
            roughness: material.roughness,
          });
        }
      }
    });
    applySurface();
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

  if (geometryLOD) {
    canvas.addEventListener('webglcontextlost', () => {
      contextLost = true;
      if (frame !== null) cancelAnimationFrame(frame);
      frame = null;
      geometryLOD.onContextLost();
    });
    canvas.addEventListener('webglcontextrestored', () => {
      contextLost = false;
      updateShadow();
      invalidate();
    });
  }
  controls.addEventListener('change', invalidate);
  new ResizeObserver(resize).observe(canvas);
  resize();

  return {
    controls,
    invalidate,
    setStudyResolution(factor) {
      if (!(factor >= .5 && factor <= 1)) throw new RangeError('Study scale must be .5–1');
      if (studyRatio === factor) return;
      studyRatio = factor;
      renderer.setPixelRatio(nativeRatio * factor);
      resize();
    },
    setModel,
    setView,
    setOrthographic,
    frameDetail(target, direction, [width, height]) {
      orthoHalfHeight = Math.max(width / aspect, height) / 2;
      controls.target.fromArray(target);
      camera.position.fromArray(direction).normalize()
        .multiplyScalar(orthoHalfHeight / perspectiveSlope).add(controls.target);
      orthographic.zoom = 1;
      updateProjection();
      controls.update();
      invalidate();
    },
    setComparison(height, halfWidth = 32) {
      comparisonHeight = height;
      comparisonHalfWidth = halfWidth;
      controls.enabled = !height;
      if (height) {
        controls.autoRotate = false;
        setOrthographic(true);
        setView('front');
      }
    },
    setLayer(key, visible) {
      model.groups.get(key).visible = visible;
      updateShadow();
      invalidate();
    },
    highlightBlocks(enabled) {
      const colours = [0x63bedd, 0xffad60, 0x80d3ad, 0xf28c78, 0xa7acf4];
      for (const batch of model.groups.get('through').children) {
        const tint = new THREE.Color(enabled ? colours[batch.userData.block - 1] : 0xffffff);
        for (let i = 0; i < batch.count; i++) batch.setColorAt(i, tint);
        batch.instanceColor.needsUpdate = true;
      }
      invalidate();
    },
    setStone(enabled) {
      useStone = enabled;
      updateMaterials();
    },
    async setSurface(id) {
      const request = ++surfaceRequest;
      const next = id === 'clay' ? undefined : await stoneLibrary.get(id);
      if (request !== surfaceRequest) return false;
      surface = next;
      applySurface();
      return true;
    },
    setLighting(profile, azimuth, elevation, { shadows, ambientOcclusion, preview = false }) {
      lighting = { ...daylight[profile], azimuth, elevation, shadows, ambientOcclusion, preview };
      applyLighting();
    },
    supportsStoneOcclusion: Boolean(occlusion),
    getSurfaceInfo() {
      return {
        rendererTextures: renderer.info.memory.textures,
        maps: surface?.maps.map(texture => ({
          compressed: Boolean(texture.isCompressedTexture),
          width: texture.image.width,
          height: texture.image.height,
          mipBytes: texture.mipmaps.reduce((total, level) => total + (level.data?.byteLength ?? 0), 0),
        })) ?? [],
      };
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
      updateShadow();
      if (clipping !== wasClipping) updateMaterials();
      else invalidate();
    },
  };
}
