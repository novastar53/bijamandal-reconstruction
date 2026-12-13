import { Vector3 } from 'three';

const enterPx = .18;
const leavePx = .30;

export async function sha256(buffer) {
  const digest = await crypto.subtle.digest('SHA-256',buffer);
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2,'0')).join('');
}

export async function certifiedBytes(url, expected, signal) {
  const response = await fetch(url,{signal});
  if (!response.ok) throw new Error('Distance detail fetch failed.');
  const bytes = await response.arrayBuffer();
  if (await sha256(bytes) !== expected) throw new Error('Distance detail checksum mismatch.');
  return bytes;
}

const attributes = geometry => [geometry.index,...Object.values(geometry.attributes)]
  .filter(Boolean).map(attribute => attribute.data ?? attribute);

function releaseInactive(root, outgoing) {
  const active = new Set();
  root.traverse(object => { if (object.geometry) active.add(object.geometry); });
  const liveAttributes = new Set([...active].flatMap(attributes));
  for (const geometry of outgoing) {
    if (!active.has(geometry) && !attributes(geometry).some(attribute => liveAttributes.has(attribute))) {
      geometry.dispose();
    }
  }
}

function makeSwaps(root, proxies) {
  const swaps = [];
  root.traverse(mesh => {
    const names = mesh.userData.studySources;
    if (!names) return;
    const candidates = new Set(names.map(name => proxies.get(name)));
    if (candidates.size !== 1 || candidates.has(undefined)) return;
    const [proxy] = candidates;
    const original = mesh.geometry;
    if (!original.boundingBox) original.computeBoundingBox();
    if (!original.boundingSphere) original.computeBoundingSphere();
    proxy.boundingBox = original.boundingBox.clone();
    proxy.boundingSphere = original.boundingSphere.clone();
    swaps.push({mesh, original, proxy});
  });
  if (!swaps.length) throw new Error('Distance detail assets did not match the temple batches.');
  return swaps;
}

function projectedError(camera, pixels, error, corners, scratch) {
  const focal = pixels * camera.projectionMatrix.elements[5] / 2;
  if (camera.isOrthographicCamera) return focal*error;
  camera.updateMatrixWorld();
  let depth = Infinity;
  let radial = 0;
  for (const corner of corners) {
    scratch.copy(corner).applyMatrix4(camera.matrixWorldInverse);
    depth = Math.min(depth,-scratch.z);
    radial = Math.max(radial,Math.hypot(scratch.x,scratch.y));
  }
  const near = depth-error;
  if (near <= 0) return Infinity;
  return focal*error/near*Math.hypot(1,(radial+error)/near);
}

/** Switch geometry on existing draws and retain the original CPU arrays for immediate return. */
export function createAdaptiveLOD({load, invalidate, report, resetControl}) {
  let enabled = false;
  let source;
  let lastStatus = '';
  const scratch = new Vector3();

  function announce(status) {
    if (lastStatus === status) return;
    lastStatus = status;
    report(status);
  }

  function restore(model) {
    for (const entry of model.swaps) entry.mesh.geometry = entry.original;
    model.mode = 'original';
  }

  function disposeProxy(model) {
    for (const geometry of model.geometries) geometry.dispose();
    model.geometries = new Set();
    model.swaps = [];
  }

  function cancel(model) {
    model.request?.abort();
    model.request = null;
  }

  async function requestProxy(model) {
    const request = new AbortController();
    model.request = request;
    announce('loading');
    let geometries;
    try {
      const asset = await load(model.spec, request.signal);
      geometries = asset.geometries;
      if (source !== model || request.signal.aborted) return;
      model.swaps = makeSwaps(model.root, asset.proxies);
      model.geometries = geometries;
      geometries = null;
    } catch {
      if (source === model && !request.signal.aborted) {
        model.failed = true;
        request.abort();
      }
    } finally {
      if (geometries) for (const geometry of geometries) geometry.dispose();
      if (source === model && model.request === request) {
        model.request = null;
        invalidate();
      }
    }
  }

  function setSource(spec, root, bounds) {
    if (source) {
      cancel(source);
      restore(source);
      disposeProxy(source);
    }
    source = undefined;
    if (spec) {
      const {min,max} = bounds;
      const corners = [min.x,max.x].flatMap(x =>
        [min.y,max.y].flatMap(y => [min.z,max.z].map(z => new Vector3(x,y,z))));
      source = {spec, root, corners, mode:'original', failed:false, request:null,
        swaps:[], geometries:new Set()};
    }
    announce('original');
  }

  function render(draw, {camera,pixels,requiresOriginal,shadowDirty}) {
    const model = source;
    if (!model) return draw();
    const wantsAdaptive = enabled && !requiresOriginal && !model.failed;
    const threshold = model.mode === 'proxy' ? leavePx : enterPx;
    const distant = wantsAdaptive &&
      projectedError(camera,pixels,model.spec.worldErrorM,model.corners,scratch) < threshold;
    if (distant && !model.swaps.length && !model.request) void requestProxy(model);
    const mode = distant && model.swaps.length ? 'proxy' : 'original';
    const outgoing = new Set();
    if (model.mode !== mode) {
      for (const entry of model.swaps) {
        outgoing.add(entry.mesh.geometry);
        entry.mesh.geometry = entry[mode];
      }
      model.mode = mode;
      shadowDirty();
    }
    try {
      draw();
    } catch (error) {
      if (mode !== 'proxy') throw error;
      restore(model);
      disposeProxy(model);
      model.failed = true;
      shadowDirty();
      draw();
    }
    if (!enabled && model.geometries.size) disposeProxy(model);
    else if (outgoing.size) releaseInactive(model.root,outgoing);
    announce(!enabled || requiresOriginal ? 'original' : model.failed ? 'unavailable'
      : model.mode === 'proxy' ? 'proxy' : model.request ? 'loading' : 'original');
  }

  return {
    setSource,
    render,
    onContextLost() {
      enabled = false;
      if (source) {
        cancel(source);
        restore(source);
        disposeProxy(source);
        source.failed = false;
      }
      resetControl();
      announce('original');
    },
    setEnabled(value) {
      enabled = value;
      if (!enabled && source) {
        cancel(source);
        source.failed = false;
      }
      invalidate();
    },
  };
}
