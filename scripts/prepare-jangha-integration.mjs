// Add reviewed jaṅghā templates while preserving every retained accessor and transform.
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression } from '@gltf-transform/extensions';
import { copyToDocument, reorder, unpartition } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const generated = fileURLToPath(new URL('../viewer/generated/', import.meta.url));
const study = path.join(generated, 'v10.6e-study');
const plan = JSON.parse(await readFile(path.join(study, 'plan.json'), 'utf8'));
const io = new NodeIO().registerExtensions([EXTMeshoptCompression])
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);

function raw(hash, accessor) {
  const array = accessor.getArray();
  hash.update(Buffer.from(array.buffer, array.byteOffset, array.byteLength));
}

function fingerprint(mesh) {
  const hash = createHash('sha256');
  for (const p of mesh.listPrimitives()) {
    for (const semantic of p.listSemantics().sort()) {
      hash.update(semantic);
      raw(hash, p.getAttribute(semantic));
    }
    if (p.getIndices()) raw(hash, p.getIndices());
  }
  return hash.digest('hex');
}

function nodesState(root, exclude) {
  const meshHashes = new Map();
  return Object.fromEntries(root.listNodes().filter(node => node.getMesh() && !exclude.has(node.getName()))
    .map(node => {
      const mesh = node.getMesh();
      if (!meshHashes.has(mesh)) meshHashes.set(mesh, fingerprint(mesh));
      return [node.getName(), [meshHashes.get(mesh), node.getWorldMatrix()]];
    }).sort(([a], [b]) => a.localeCompare(b)));
}

function orientedTriangles(mesh, mirror = false) {
  const signatures = [];
  for (const p of mesh.listPrimitives()) {
    const attributes = p.listSemantics().sort().map(name => [name, p.getAttribute(name)]);
    const points = Array.from({ length: attributes[0][1].getCount() }, (_, index) =>
      attributes.map(([name, attribute]) => {
        const values = attribute.getElement(index, []);
        if (mirror && ['POSITION', 'NORMAL'].includes(name)) values[0] *= -1;
        return values.join(',');
      }).join('|'));
    const indices = p.getIndices().getArray();
    for (let k = 0; k < indices.length; k += 3) {
      const [a, b, c] = [points[indices[k]], points[indices[k + (mirror ? 2 : 1)]], points[indices[k + (mirror ? 1 : 2)]]];
      signatures.push([`${a};${b};${c}`, `${b};${c};${a}`, `${c};${a};${b}`].sort()[0]);
    }
  }
  return createHash('sha256').update(signatures.sort().join('\n')).digest('hex');
}

function removeTrim(root, stale) {
  const old = root.listNodes().filter(node => stale.has(node.getName()) && node.getMesh());
  if (old.length !== stale.size) throw new Error('Wrong superseded jaṅghā roster.');
  const oldMeshes = new Set(old.map(node => node.getMesh()));
  for (const node of old) node.dispose();
  for (const mesh of oldMeshes) {
    if (mesh.listParents().some(parent => parent.propertyType !== 'Root')) continue;
    const accessors = new Set(mesh.listPrimitives().flatMap(p => [p.getIndices(), ...p.listAttributes()]));
    mesh.dispose();
    for (const accessor of accessors) {
      if (accessor?.listParents().every(parent => parent.propertyType === 'Root')) accessor.dispose();
    }
  }
}

function reflectTemplates(roots) {
  const reflected = new Set();
  for (const node of roots) {
    for (const part of node.getMesh().listPrimitives()) {
      for (const semantic of ['POSITION', 'NORMAL']) {
        const attribute = part.getAttribute(semantic);
        if (!attribute || reflected.has(attribute)) continue;
        const data = attribute.getArray();
        for (let offset = 0; offset < data.length; offset += 3) data[offset] *= -1;
        if (semantic === 'POSITION') attribute.setArray(data);
        reflected.add(attribute);
      }
      const index = part.getIndices();
      if (reflected.has(index)) continue;
      const data = index.getArray();
      for (let offset = 0; offset < data.length; offset += 3) {
        [data[offset + 1], data[offset + 2]] = [data[offset + 2], data[offset + 1]];
      }
      reflected.add(index);
    }
  }
}

async function templateDocument(optimized) {
  const source = await io.read(path.join(study, 'approved-template-parts.glb'));
  const roots = source.getRoot().listNodes().filter(node => node.getMesh());
  const triangles = new Map(roots.map(node => [node.getName(), orientedTriangles(node.getMesh(), true)]));
  // The inherited seats are left-handed. Reflect and rewind each shared template
  // once, so its placement can use a positive determinant for WebGL instancing.
  reflectTemplates(roots);
  if (optimized) await source.transform(reorder({ encoder: MeshoptEncoder, target: 'size' }));
  for (const node of roots) {
    if (triangles.get(node.getName()) !== orientedTriangles(node.getMesh())) throw new Error('Template topology changed.');
  }
  return { source, roots, triangles };
}

const stale = new Set(plan.removed);
const requested = process.argv.slice(2);
const cases = requested.length ? requested : ['h1', 'h2', 'h3'];
for (const optimized of [false, true]) {
  const { source, roots, triangles } = await templateDocument(optimized);
  for (const id of cases) {
    if (!plan.heights_m[id]) throw new Error(`Unknown hypothesis ${id}.`);
    const baselinePath = optimized ? path.join(generated, `v10.5d-${id}.glb`)
      : path.join(generated, 'v10.5d-study', `bijamandal_v10_5d-${id}.glb`);
    const doc = await io.read(baselinePath);
    const root = doc.getRoot();
    const scene = root.getDefaultScene() ?? root.listScenes()[0];
    const expected = nodesState(root, stale);
    removeTrim(root, stale);
    const attachments = new Map();
    const transfer = copyToDocument(doc, source, roots.map(node => node.getMesh()));
    const groups = new Map();
    for (const node of roots) {
      const [template, part] = node.getName().split('--');
      if (!groups.has(template)) groups.set(template, new Map());
      groups.get(template).set(part, transfer.get(node.getMesh()));
    }
    const byName = new Map(root.listNodes().map(node => [node.getName(), node]));
    for (const [bay, record] of Object.entries(plan.faces)) {
      const shaft = byName.get(record.shaft);
      if (!shaft?.getMesh()) throw new Error(`Missing structural shaft ${record.shaft}.`);
      const matrix = shaft.getWorldMatrix().map((value, column) => column < 4 ? -value : value);
      for (const [part, mesh] of groups.get(record.template)) {
        const name = `jangha_v10_6e_${bay}--${part}`;
        scene.addChild(doc.createNode(name).setMesh(mesh).setMatrix(matrix));
        attachments.set(name, { matrix, template: record.template + '--' + part });
      }
    }
    await doc.transform(unpartition());
    if (optimized) doc.createExtension(EXTMeshoptCompression).setRequired(true);
    const bytes = await io.writeBinary(doc);
    const decoded = await io.readBinary(bytes);
    const actual = decoded.getRoot();
    const newNodes = actual.listNodes().filter(node => node.getName().startsWith('jangha_v10_6e_'));
    if (newNodes.length !== 520 || new Set(newNodes.map(n => n.getMesh())).size !== 39) throw new Error('Bad revised roster.');
    const verified = new Map();
    for (const node of newNodes) {
      const match = attachments.get(node.getName());
      if (!match || node.getWorldMatrix().some((m, k) => Math.abs(m - match.matrix[k]) > 1e-7)) {
        throw new Error(`Placement differs at ${node.getName()}.`);
      }
      const mesh = node.getMesh();
      if (!verified.has(mesh)) verified.set(mesh, orientedTriangles(mesh));
      if (triangles.get(match.template) !== verified.get(mesh)) throw new Error(`Template differs at ${node.getName()}.`);
    }
    const retained = nodesState(actual, new Set(attachments.keys()));
    if (actual.listNodes().some(node => stale.has(node.getName())) ||
        Object.keys(retained).length !== Object.keys(expected).length) {
      throw new Error(`Retained node roster changed in ${id}.`);
    }
    let maxTransformDelta = 0;
    for (const [name, [geometry, matrix]] of Object.entries(expected)) {
      const observed = retained[name];
      if (observed?.[0] !== geometry) throw new Error(`Retained accessors changed at ${name} in ${id}.`);
      const delta = Math.max(...matrix.map((value, k) => Math.abs(value - observed[1][k])));
      if (delta > 1e-7) throw new Error(`Retained transform moved at ${name} in ${id} by ${delta}.`);
      maxTransformDelta = Math.max(delta, maxTransformDelta);
    }
    const file = optimized ? path.join(generated, `v10.6e-${id}.glb`)
      : path.join(study, `full-v10.6e-${id}.glb`);
    await writeFile(file, bytes);
    if (optimized) {
      actual.listExtensionsUsed().find(ext => ext.extensionName === 'EXT_meshopt_compression').dispose();
      await io.write(path.join(study, `decoded-v10.6e-${id}.glb`), decoded);
    }
    const summary = { bytes: bytes.byteLength, retained_mesh_nodes: Object.keys(expected).length,
      new_detail_nodes: newNodes.length, shared_meshes: verified.size, superseded_trim_nodes: stale.size,
      bounds_and_geometry_checked_in_python: path.basename(file),
      retained_accessors_identical: true, retained_maximum_transform_delta: maxTransformDelta,
      templates_oriented_triangles_identical: true,
      baseline_sha256: createHash('sha256').update(await readFile(baselinePath)).digest('hex'),
      output_sha256: createHash('sha256').update(bytes).digest('hex') };
    await writeFile(path.join(study, `${optimized ? 'web' : 'full'}-${id}.json`), JSON.stringify(summary, null, 2) + '\n');
    console.log(`${id} ${optimized ? 'web' : 'full'}: ${newNodes.length} detail nodes, ${verified.size} shared meshes, ${bytes.byteLength} bytes`);
  }
}
