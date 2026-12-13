import { LoadingManager, Vector3 } from 'three';
import { annotationsFor, layers } from './architecture.js';
import { activeModelCatalog, archivedModelCatalog, archiveReleases, defaultModel } from './model-catalog.js';
import { createStage, disposeScene } from './scene.js';
import { daylight } from './stone-lighting.js';
import { stonePresets } from './stone-materials.js';
import { certifiedBytes, createAdaptiveLOD, sha256 } from './adaptive-lod.js';
import adaptiveCatalogue from './adaptive-lod-catalogue.json';

const $ = (id) => document.getElementById(id);
const canvas = $('canvas');
const status = $('status');
const error = $('stage-error');
const views = [...document.querySelectorAll('[data-view]')];
const position = new Vector3();
const projected = new Vector3();
const modelCatalog = __ARCHIVE_REVIEW__ ? [...activeModelCatalog, ...archivedModelCatalog] : activeModelCatalog;
const comparisonHeight = Math.max(...modelCatalog.map((model) => model.targetHeightM));
const fractions = new Map([[0.25, '¼'], [0.375, '⅜'], [1.125, '1⅛'], [1.5, '1½'], [2, '2']]);
let stage;
let bounds;
let modelKind;
let modelBytes;
let activeLoad;
let surfaceRequest = 0;
let currentSurface = 'clay';
const lodMessages = {
  original: 'Full detail',
  loading: 'Loading distance detail…',
  proxy: 'Reduced detail at distance',
  unavailable: 'Distance detail unavailable. Full detail is active.',
};
const geometryLOD = __ADAPTIVE_LOD__ ? createAdaptiveLOD({
  load: loadAdaptiveProxy,
  resetControl: () => { $('adaptive-lod').checked = false; },
  invalidate: () => stage.invalidate(),
  report(mode) {
    const message = $('adaptive-lod-status');
    message.dataset.mode = mode;
    message.textContent = lodMessages[mode];
  },
}) : undefined;

async function loadAdaptiveProxy(spec, signal) {
  const [manifestBytes, binary] = await Promise.all([
    certifiedBytes(spec.url + '.json', spec.manifestSHA256, signal),
    certifiedBytes(spec.url + '.glb', spec.packSHA256, signal),
  ]);
  if (signal.aborted) throw signal.reason;
  const manifest = JSON.parse(new TextDecoder().decode(manifestBytes));
  if (manifest.approvedSHA256 !== spec.approvedSHA256) throw new Error('Mismatched distance detail source.');
  const {scene} = await parseGLB(binary);
  try {
    const mapping = new Map(manifest.meshes.map(row => [row.id,row.names]));
    const geometries = new Set();
    const proxies = new Map();
    const materials = new Set();
    scene.traverse(mesh => {
      if (!mesh.isMesh) return;
      const names = mapping.get(mesh.name);
      if (!names) throw new Error('Unknown distance detail template.');
      for (const name of names) proxies.set(name,mesh.geometry);
      geometries.add(mesh.geometry);
      materials.add(mesh.material);
      mapping.delete(mesh.name);
    });
    if (mapping.size || signal.aborted) throw new Error('Incomplete distance detail asset.');
    for (const material of materials) material.dispose();
    return {geometries,proxies};
  } catch (issue) {
    disposeScene(scene);
    throw issue;
  }
}

function bindDaylight() {
  const profile = $('daylight-profile');
  const azimuth = $('sun-azimuth');
  const elevation = $('sun-elevation');
  const quality = $('stone-quality');
  const shadows = $('stone-shadows');
  const ambient = $('stone-occlusion');
  let sunPointer;
  ambient.disabled = !stage.supportsStoneOcclusion;
  $('stone-occlusion-note').hidden = !ambient.disabled;

  function update() {
    $('sun-azimuth-value').value = `${azimuth.value.replace('-', '−')}°`;
    $('sun-elevation-value').value = `${elevation.value}°`;
    stage.setLighting(profile.value, azimuth.valueAsNumber, elevation.valueAsNumber, {
      shadows: shadows.checked, ambientOcclusion: ambient.checked, preview: sunPointer !== undefined,
    });
  }
  profile.addEventListener('change', () => {
    azimuth.value = daylight[profile.value].azimuth;
    elevation.value = daylight[profile.value].elevation;
    update();
  });
  for (const slider of [azimuth, elevation]) {
    slider.addEventListener('pointerdown', event => {
      if (event.isPrimary && event.button === 0) sunPointer = event.pointerId;
    });
    slider.addEventListener('input', update);
  }
  function finishDrag(event) {
    if (sunPointer === undefined || (event.type !== 'blur' && event.pointerId !== sunPointer)) return;
    sunPointer = undefined;
    update();
  }
  for (const type of ['pointerup', 'pointercancel', 'blur']) window.addEventListener(type, finishDrag);
  quality.addEventListener('change', () => {
    shadows.checked = quality.value === 'high';
    ambient.checked = shadows.checked && !ambient.disabled;
    update();
  });
  for (const toggle of [shadows, ambient]) toggle.addEventListener('change', () => {
    if (!shadows.checked && !ambient.checked) quality.value = 'standard';
    else if (shadows.checked && (ambient.checked || ambient.disabled)) quality.value = 'high';
    else quality.value = 'custom';
    update();
  });
}
let loader;
let comparing = false;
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
  if (comparing && (view !== 'front' || reverse)) setComparison(false);
  stage.setView(view, reverse);
  for (const button of views) button.setAttribute('aria-pressed', button.dataset.view === view && !reverse);
}

function setComparison(active) {
  comparing = active;
  $('compare-elevations').setAttribute('aria-pressed', active);
  $('scale-bar').hidden = !active;
  document.querySelector('.hint').hidden = active;
  $('ortho').disabled = $('spin').disabled = active;
  if (active) {
    $('spin').checked = false;
    $('section-axis').value = '';
    setSection();
  }
  stage.setComparison(active ? comparisonHeight : 0);
  if (active) selectView('front');
  else stage.setOrthographic($('ortho').checked);
}

function updateFrame(camera, renderInfo, plane) {
  const { width, height } = canvas.getBoundingClientRect();
  if (comparing) $('scale-bar').style.width = `${10 * height / (camera.top - camera.bottom)}px`;
  const showMarkers = $('labels').checked;
  for (const { note, marker } of markers) {
    position.fromArray(note.at);
    if (note.id === 'crown') position.y += bounds.max.y - 82.49;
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

function makeAnnotations(version) {
  $('annotations').replaceChildren();
  $('markers').replaceChildren();
  $('annotation-detail').hidden = true;
  markers = [];
  if (!version) return;
  for (const annotation of annotationsFor(version)) {
    const note = annotation.id === 'mahanasi' && visible.has('mahanasi')
      ? { ...annotation, layer: 'mahanasi' } : annotation;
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
    const labelText = key === 'relief' && visible.has('mahanasi') ? 'Latā spine, rails & seats' : title;
    label.append(input, document.createTextNode(labelText));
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
    const approvedDistance = geometryLOD && adaptiveCatalogue[version];
    const check = approvedDistance && globalThis.crypto?.subtle ? sha256(buffer).catch(() => '') : '';
    const [gltf,digest] = await Promise.all([parseGLB(buffer), check]);
    if (request.signal.aborted) {
      disposeScene(gltf.scene);
      return;
    }
    const distanceSpec = approvedDistance && digest === approvedDistance.approvedSHA256
      ? {...approvedDistance, url: './adaptive-lod/' + version }
      : undefined;
    if (distanceSpec) gltf.scene.traverse(mesh => {
      const index = gltf.parser.associations.get(mesh)?.nodes;
      if (index !== undefined) mesh.userData.studyNodeName = gltf.parser.json.nodes[index].name;
    });
    const model = stage.setModel(gltf.scene, Boolean(version), distanceSpec);
    $('adaptive-lod-control').hidden = !distanceSpec;
    bounds = model.bounds;
    modelKind = version;
    modelBytes = buffer.byteLength;
    const record = modelCatalog.find(({ id }) => id === version);
    makeLayers(model.keys);
    makeAnnotations(version);
    $('model-title').textContent = version ? 'Reconstruction' : name;
    $('height').textContent = `${(bounds.max.y - bounds.min.y).toFixed(2)} m`;
    for (const id of ['metrics', 'section-panel', 'layer-panel', 'material-panel', 'display-panel']) $(id).hidden = false;
    for (const element of document.querySelectorAll('[data-canonical]')) element.hidden = !version;
    $('annotation-panel').hidden = !version;
    $('comparison-options').hidden = !version;
    $('bhumi-count').textContent = record?.bhumis ?? '';
    $('hypothesis-metrics').hidden = !record?.diminution;
    if (record?.diminution) {
      $('diminution').textContent = fractions.get(record.diminution) + ' bhāga';
      $('vedi-units').textContent = fractions.get(record.vedi) + (record.vedi === 2 ? ' bhāgas' : ' bhāga');
    }
    $('section-axis').value = '';
    $('section-offset').value = 50;
    $('section-flip').checked = false;
    setSection();
    $('version').value = version || '';
    setComparison(Boolean(version) && comparing);
    if (!comparing) selectView('orbit');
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
  if (!modelCatalog.some(({ id }) => id === version)) return;
  loadModel(version, version, async (signal) => {
    const response = await fetch(`./generated/${version}.glb`, { signal });
    if (!response.ok || response.headers.get('content-type')?.includes('text/html')) {
      throw new Error(`The ${version} web model is unavailable.`);
    }
    return response.arrayBuffer();
  });
}

function populateArchive() {
  for (const { version, assets, tag } of archiveReleases) {
    const release = document.createElement('li');
    const releaseLink = document.createElement('a');
    releaseLink.href = new URL('../../tag/' + tag, assets[0].url).href;
    releaseLink.textContent = version + ' release and source records';
    release.append(releaseLink);

    const downloads = document.createElement('ul');
    for (const asset of assets) {
      const item = document.createElement('li');
      const download = document.createElement('a');
      download.href = asset.url;
      download.textContent = [
        [version, asset.hypothesis].filter(Boolean).join(' '),
        'GLB',
        (asset.bytes / 1e6).toFixed(1) + ' MB',
      ].join(' · ');
      item.append(download);
      downloads.append(item);
    }
    release.append(downloads);
    $('archive-releases').append(release);
  }
}

function initialize() {
  const preferCompressed = new URLSearchParams(window.location.search).get('stoneTextures') !== 'webp';
  stage = createStage(canvas, updateFrame, { preferCompressed, geometryLOD });
  bindDaylight();
  $('model-picker').hidden = !__MODEL_BUNDLE__;
  const groups = new Map();
  for (const model of modelCatalog) {
    const option = new Option(model.label, model.id);
    if (!model.group) {
      $('version').append(option);
      continue;
    }
    if (!groups.has(model.group)) {
      const group = document.createElement('optgroup');
      group.label = model.group;
      $('version').append(group);
      groups.set(model.group, group);
    }
    groups.get(model.group).append(option);
  }
  $('compare-elevations').addEventListener('click', () => {
    setComparison(!comparing);
    if (!comparing) selectView('orbit');
  });
  $('version').addEventListener('change', () => loadVersion($('version').value));
  $('file').addEventListener('change', (event) => {
    const [file] = event.target.files;
    if (file) loadModel(file.name, undefined, () => file.arrayBuffer());
    event.target.value = '';
  });
  if (geometryLOD) $('adaptive-lod').addEventListener('change', event => {
    geometryLOD.setEnabled(event.target.checked);
  });
  $('ortho').addEventListener('change', () => stage.setOrthographic($('ortho').checked));
  $('spin').addEventListener('change', () => {
    stage.controls.autoRotate = $('spin').checked;
    stage.invalidate();
  });
  $('clay').addEventListener('change', () => stage.setStone($('clay').checked));
  const material = $('surface-material');
  for (const [id, preset] of Object.entries(stonePresets)) material.add(new Option(preset.label, id));
  material.addEventListener('change', async () => {
    const desired = material.value;
    const request = ++surfaceRequest;
    const note = $('surface-note');
    const contextualNote = stonePresets[desired].note ?? '';
    note.hidden = false;
    note.textContent = desired === 'clay' ? '' : `Loading stone maps… ${contextualNote}`.trim();
    $('clay').disabled = desired !== 'clay';
    try {
      const applied = await stage.setSurface(desired);
      if (!applied || request !== surfaceRequest) return;
      currentSurface = desired;
      $('stone-daylight').hidden = desired === 'clay';
      note.textContent = contextualNote;
      note.hidden = !contextualNote;
    } catch {
      if (request !== surfaceRequest) return;
      material.value = currentSurface;
      $('clay').disabled = currentSurface !== 'clay';
      note.textContent = `The selected maps could not be loaded. ${stonePresets[currentSurface].note ?? ''}`.trim();
    }
  });
  $('labels').addEventListener('change', stage.invalidate);
  $('section-axis').addEventListener('change', () => {
    if (comparing && $('section-axis').value) setComparison(false);
    setSection(true);
  });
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
    if (bounds && action && !comparing) {
      event.preventDefault();
      action();
    }
  });
  if (__MODEL_BUNDLE__) {
    $('version').value = defaultModel;
    loadVersion(defaultModel);
  }
  else status.textContent = 'Open a local GLB to explore the model.';
}

populateArchive();
try {
  initialize();
} catch {
  status.textContent = '';
  error.textContent = 'This viewer needs a browser with WebGL 2 enabled.';
  error.hidden = false;
  $('file').disabled = true;
}
