import { LoadingManager, Vector3 } from 'three';
import { annotations, layers } from './architecture.js';
import { createStage, disposeScene } from './scene.js';

const $ = (id) => document.getElementById(id);
const canvas = $('canvas');
const status = $('status');
const error = $('stage-error');
const views = [...document.querySelectorAll('[data-view]')];
const position = new Vector3();
const projected = new Vector3();
let stage;
let bounds;
let modelKind;
let modelBytes;
let activeLoad;
let loader;
let markers = [];
let visible = new Set();

const localManager = new LoadingManager();
localManager.setURLModifier((url) => {
  if (/^(blob:|data:)/i.test(url)) return url;
  throw new Error('Choose a self-contained GLB with embedded resources.');
});
async function parseGLB(buffer) {
  if (!loader) {
    const [{ GLTFLoader }, { MeshoptDecoder }] = await Promise.all([
      import('three/addons/loaders/GLTFLoader.js'),
      import('three/addons/libs/meshopt_decoder.module.js'),
    ]);
    loader ??= new GLTFLoader(localManager).setMeshoptDecoder(MeshoptDecoder);
  }
  return loader.parseAsync(buffer, '');
}

function selectView(view, reverse = false) {
  stage.setView(view, reverse);
  for (const button of views) button.setAttribute('aria-pressed', button.dataset.view === view && !reverse);
}

function updateFrame(camera, renderInfo, plane) {
  const { width, height } = canvas.getBoundingClientRect();
  const showMarkers = $('labels').checked;
  for (const { note, marker } of markers) {
    position.fromArray(note.at);
    projected.copy(position).project(camera);
    const onSide = camera.position.z > 0 || Math.abs(position.z) < 9;
    marker.hidden = !showMarkers || !onSide || !visible.has(note.layer) ||
      (plane && plane.distanceToPoint(position) < 0) ||
      Math.abs(projected.x) > 0.91 || Math.abs(projected.y) > 0.91 || Math.abs(projected.z) > 1;
    if (!marker.hidden) {
      marker.style.left = `${(projected.x + 1) * width / 2}px`;
      marker.style.top = `${(1 - projected.y) * height / 2}px`;
    }
  }
  const stats = `${renderInfo.calls.toLocaleString()} draw calls · ` +
    `${renderInfo.triangles.toLocaleString()} submitted triangles · ${(modelBytes / 1e6).toFixed(1)} MB`;
  if ($('stats').textContent !== stats) $('stats').textContent = stats;
}

function button(text, onClick) {
  const element = document.createElement('button');
  element.type = 'button';
  element.textContent = text;
  element.addEventListener('click', onClick);
  return element;
}

function selectAnnotation(note) {
  if (!visible.has(note.layer)) {
    $('layer-' + note.layer).checked = true;
    setLayer(note.layer, true);
  }
  $('annotation-panel').open = true;
  $('annotation-detail').hidden = false;
  $('annotation-name').textContent = note.label;
  $('annotation-kind').textContent = note.kind;
  $('annotation-text').textContent = note.description;
  for (const choice of $('annotations').children) {
    choice.setAttribute('aria-pressed', choice.dataset.annotation === note.id);
  }
  selectView(note.view);
}

function makeAnnotations(canonical) {
  $('annotations').replaceChildren();
  $('markers').replaceChildren();
  $('annotation-detail').hidden = true;
  markers = [];
  if (!canonical) return;
  for (const note of annotations) {
    if (!visible.has(note.layer)) continue;
    const choice = button(note.label, () => selectAnnotation(note));
    choice.dataset.annotation = note.id;
    choice.setAttribute('aria-pressed', 'false');
    $('annotations').append(choice);

    const marker = button(note.label, () => selectAnnotation(note));
    marker.className = 'marker';
    marker.hidden = true;
    $('markers').append(marker);
    markers.push({ note, marker });
  }
}

function setLayer(key, enabled) {
  if (enabled) visible.add(key);
  else visible.delete(key);
  stage.setLayer(key, enabled);
}

function makeLayers(keys) {
  visible = new Set(keys);
  $('layers').replaceChildren();
  for (const [key, title] of Object.entries(layers)) {
    if (!visible.has(key)) continue;
    const label = document.createElement('label');
    label.className = 'toggle';
    const input = document.createElement('input');
    input.id = 'layer-' + key;
    input.type = 'checkbox';
    input.checked = true;
    input.addEventListener('change', () => setLayer(key, input.checked));
    label.append(input, document.createTextNode(title));
    $('layers').append(label);
  }
}

function setSection(reframe = false) {
  const axis = $('section-axis').value;
  $('section-options').hidden = !axis;
  if (!axis) {
    stage.setSection('', 0, false);
    return;
  }
  const fraction = $('section-offset').valueAsNumber / 100;
  const offset = bounds.min[axis] + (bounds.max[axis] - bounds.min[axis]) * fraction;
  const origin = axis === 'y' ? bounds.min.y : (bounds.min[axis] + bounds.max[axis]) / 2;
  const reversed = $('section-flip').checked;
  $('section-value').value = `${(offset - origin).toFixed(1)} m`;
  stage.setSection(axis, offset, !reversed);
  if (reframe) selectView({ x: 'side', y: 'top', z: 'front' }[axis], reversed);
}

async function loadModel(name, version, getBuffer) {
  activeLoad?.abort();
  const request = new AbortController();
  activeLoad = request;
  error.hidden = true;
  status.textContent = `Loading ${name}…`;
  try {
    const buffer = await getBuffer(request.signal);
    if (request.signal.aborted) return;
    status.textContent = 'Preparing geometry…';
    if (buffer.byteLength < 20 || new DataView(buffer).getUint32(0, true) !== 0x46546c67) {
      throw new Error('Choose a valid GLB file.');
    }
    const gltf = await parseGLB(buffer);
    if (request.signal.aborted) {
      disposeScene(gltf.scene);
      return;
    }
    const model = stage.setModel(gltf.scene, Boolean(version));
    bounds = model.bounds;
    modelKind = version;
    modelBytes = buffer.byteLength;
    makeLayers(model.keys);
    makeAnnotations(Boolean(version));
    $('model-title').textContent = version ? 'Reconstruction' : name;
    $('height').textContent = `${(bounds.max.y - bounds.min.y).toFixed(2)} m`;
    for (const id of ['metrics', 'section-panel', 'layer-panel', 'display-panel']) $(id).hidden = false;
    for (const element of document.querySelectorAll('[data-canonical]')) element.hidden = !version;
    $('annotation-panel').hidden = !version;
    $('section-axis').value = '';
    $('section-offset').value = 50;
    $('section-flip').checked = false;
    setSection();
    $('version').value = version || '';
    stage.setOrthographic($('ortho').checked);
    selectView('orbit');
    status.textContent = '';
  } catch (issue) {
    if (request.signal.aborted) return;
    status.textContent = '';
    error.textContent = `${issue.message} Use Open local GLB to choose a model.`;
    error.hidden = false;
    $('version').value = modelKind || '';
  }
}

function loadVersion(version) {
  if (!version) return;
  loadModel(version, version, async (signal) => {
    const response = await fetch(`./generated/${version}.glb`, { signal });
    if (!response.ok || response.headers.get('content-type')?.includes('text/html')) {
      throw new Error(`The ${version} web model is unavailable.`);
    }
    return response.arrayBuffer();
  });
}

function initialize() {
  stage = createStage(canvas, updateFrame);
  $('model-picker').hidden = !__MODEL_BUNDLE__;
  $('version').addEventListener('change', () => loadVersion($('version').value));
  $('file').addEventListener('change', (event) => {
    const [file] = event.target.files;
    if (file) loadModel(file.name, undefined, () => file.arrayBuffer());
    event.target.value = '';
  });
  $('ortho').addEventListener('change', () => stage.setOrthographic($('ortho').checked));
  $('spin').addEventListener('change', () => {
    stage.controls.autoRotate = $('spin').checked;
    stage.invalidate();
  });
  $('clay').addEventListener('change', () => stage.setStone($('clay').checked));
  $('labels').addEventListener('change', stage.invalidate);
  $('section-axis').addEventListener('change', () => setSection(true));
  $('section-offset').addEventListener('input', () => setSection());
  $('section-flip').addEventListener('change', () => setSection(true));
  for (const control of views) control.addEventListener('click', () => selectView(control.dataset.view));
  $('reset').addEventListener('click', () => selectView('orbit'));
  $('full').addEventListener('click', async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await $('stage').requestFullscreen();
    } catch {
      error.textContent = 'Fullscreen is unavailable in this browser.';
      error.hidden = false;
    }
  });
  document.addEventListener('fullscreenchange', () => {
    $('full').textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen';
  });
  $('full').hidden = !document.fullscreenEnabled;
  canvas.addEventListener('keydown', (event) => {
    const keys = {
      ArrowLeft: () => stage.controls.rotateLeft(0.12),
      ArrowRight: () => stage.controls.rotateLeft(-0.12),
      ArrowUp: () => stage.controls.rotateUp(-0.12),
      ArrowDown: () => stage.controls.rotateUp(0.12),
      '+': () => stage.controls.dollyIn(0.85),
      '=': () => stage.controls.dollyIn(0.85),
      '-': () => stage.controls.dollyOut(0.85),
      r: () => selectView('orbit'),
    };
    const action = keys[event.key];
    if (bounds && action) {
      event.preventDefault();
      action();
    }
  });
  if (__MODEL_BUNDLE__) loadVersion('v10.1');
  else status.textContent = 'Open a local GLB to explore the model.';
}

try {
  initialize();
} catch {
  status.textContent = '';
  error.textContent = 'This viewer needs a browser with WebGL 2 enabled.';
  error.hidden = false;
  $('file').disabled = true;
}
