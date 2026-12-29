import { Box3, Matrix4, Ray, Vector3 } from 'three';

// Avoid a ray test against millions of relief triangles per label on every frame.
// The meshopt index order clusters nearby faces. Cull whole clusters in local space.
const cache = new WeakMap();
const stride = 3 * 384;
function boxes(geometry) {
  if (cache.has(geometry)) return cache.get(geometry);
  const result = [], pos = geometry.attributes.position, index = geometry.index.array;
  const point = new Vector3();
  for (let i = 0; i < index.length; i += stride) {
    const box = new Box3();
    const stop = Math.min(index.length, i + stride);
    for (let j = i; j < stop; j++) box.expandByPoint(point.fromBufferAttribute(pos, index[j]));
    result.push(box);
  }
  cache.set(geometry, result);
  return result;
}
const inverse = new Matrix4(), local = new Ray();
const a = new Vector3(), b = new Vector3(), c = new Vector3(), hit = new Vector3();

export function obscures(mesh, ray) {
  const geometry = mesh.geometry, pos = geometry.attributes.position, ix = geometry.index.array;
  const blocks = boxes(geometry);
  for (let i = 0; i < (mesh.isInstancedMesh ? mesh.count : 1); i++) {
    if (mesh.isInstancedMesh) {
      mesh.getMatrixAt(i, inverse);
      inverse.premultiply(mesh.matrixWorld);
    } else inverse.copy(mesh.matrixWorld);
    // Platform instances are rigid quarter-turns, so the ray length is unchanged.
    local.copy(ray.ray).applyMatrix4(inverse.invert());
    for (let j = 0; j < blocks.length; j++) {
      if (!local.intersectsBox(blocks[j]) || blocks[j].distanceToPoint(local.origin) > ray.far) continue;
      const stop = Math.min(ix.length, (j + 1) * stride);
      for (let k = j * stride; k < stop; k += 3) {
        a.fromBufferAttribute(pos, ix[k]);
        b.fromBufferAttribute(pos, ix[k + 1]);
        c.fromBufferAttribute(pos, ix[k + 2]);
        if (local.intersectTriangle(a, b, c, false, hit) && hit.distanceTo(local.origin) < ray.far) return true;
      }
    }
  }
  return false;
}
